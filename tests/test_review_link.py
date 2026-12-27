"""ReviewLink-1. No model, filesystem project or application settings required."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from wb import (
    assembly,
    content_trials,
    design_review,
    fixture_review,
    floor_review,
    handoff,
    lighting_trials,
    nature_trials,
    sight,
)
from wb.common import Invalid
from wb.tasks import Scheduler


def owner():
    model = NS(
        ready=True,
        art_review=True,
        vision=True,
        lighting_review=True,
        room_handoff=True,
        portable_design=True,
        responsibility_review=True,
        residual_handoff=True,
        nature_trials=True,
    )
    run = Scheduler(model, "test")
    task = run.delegate(None, "test", {"item", "world"}, "layout")
    return run, task


def test_optional_dispatch_obeys_live_scope_image_authorization_and_quotas():
    run, t = owner()

    def ok():
        return design_review.allowed(run, t, "item", "art_review", images=True)

    assert ok()
    run.model.vision = False
    assert not ok()
    run.model.vision = True
    run.approved_changes = {"x": 1}
    assert not ok()
    run.approved_changes = None
    t.delegated.add("item")
    assert not ok()
    t.delegated.clear()
    run.repairs = run.retry_limit
    assert not ok()
    assert not run.calls
    run.cancel()
    with pytest.raises(Invalid):
        ok()


def test_nature_forwards_authoritative_parameters_and_same_trial_captures(monkeypatch):
    import numpy as np

    run, t = owner()
    output = ([{"changed": True}], "new mesh", {"areas": 1})
    frames = {}
    run.capture = lambda key, values: frames.update(values)

    def build(run, task, text, plan, shape, areas, seed, capture):
        capture("A", "person", np.zeros((3, 4, 3), dtype=np.uint8))
        return output

    monkeypatch.setattr(nature_trials, "build", build)
    assert design_review.land(run, t, "text", {}, {}, [], 2) is output
    assert frames["person"].startswith(b"\x89PNG")


def test_lighting_cannot_forward_old_floor_evidence_or_swallow_auth(monkeypatch):
    run, t = owner()
    old = ({}, (NS(id="A"), []))
    new = ({}, (NS(id="B"), []))
    flow = NS(run=run, builder=None)

    def review(run, task, owner, text, result, builder, locked):
        assert locked == ["g"]
        return new

    run.log("layout_trial", stage="checkpoint", task=t.id, groups=["g"])
    monkeypatch.setattr(lighting_trials, "review", review)
    assert design_review.finishes(flow, t, "item", "x", old) is new
    run.log("floor_evidence", task=t.id, assetHash="A")
    assert design_review.finishes(flow, t, "item", "x", old) is old

    def auth(*args, **kwargs):
        run.calls.append(dict(task=t.id, error="鉴权失败"))
        return old

    monkeypatch.setattr(lighting_trials, "review", auth)
    with pytest.raises(Invalid, match="鉴权失败"):
        design_review.finishes(flow, t, "item", "x", old)


def test_relook_requires_same_proof_and_bound_hit_without_overwriting_original():
    run, t = owner()
    fresh = dict(observed="右侧连接遮挡", unknown="底面不清")
    extra = dict(
        status="observed", view="left", hash="xyz", blind=fresh, targetFeatureBound=True
    )
    proof = dict(
        assetHash="a",
        cellsHash="b",
        blind=dict(observed="原稿", unknown="背面不清"),
        vision=dict(relook=extra),
        visionSelection=dict(candidates=dict(left=dict(hash="xyz"))),
    )
    draft = dict(result=deepcopy(proof))
    edit = dict(key="A", evidence="右侧连接")
    result = content_trials.revision_input(run, t, edit, draft, proof)
    assert result["result"]["blind"] == fresh
    assert draft["result"]["blind"]["observed"] == "原稿"
    assert run.events[-1]["imageHash"] == "xyz"
    assert (
        content_trials.revision_input(run, t, dict(edit, evidence="别处"), draft, proof)
        is draft
    )
    extra["hash"] = "stale"
    with pytest.raises(Invalid):
        content_trials.revision_input(run, t, edit, draft, proof)


def test_only_malformed_room_ids_can_request_a_single_format_repair():
    run, t = owner()
    veto = dict(id="r", observed="无法判断用途")
    replies = iter([dict(uses=[veto, veto]), dict(uses=[veto])])
    run.ask = lambda *args: next(replies)
    assert floor_review.recognize(run, t, [dict(id="r")]) == [veto]
    assert [e.get("decision") for e in run.events][-2:] == [
        "recognition_format",
        "recognition",
    ]
    run.ask = lambda *args: dict(uses=[])
    with pytest.raises(Invalid):
        floor_review.recognize(run, t, [dict(id="r")])


@pytest.mark.parametrize("cross,action", [(False, "add"), (True, "add"), (True, "use")])
def test_explicit_support_never_falls_back_to_wall_site(monkeypatch, cross, action):
    run, t = owner()
    room = "level1/r"
    group = ("level1/other" if cross else room) + "/g1"
    support = dict(group=group, support=group + "/top", quote="在表面", assetHash="a")
    check = dict(id=room, status="uncertain", activity="使用", reason="未证实")
    summary = dict(
        query=dict(target=room, quote="在表面"), assessment=dict(checks=[check])
    )
    ctx = dict(intent="在表面", rooms=[dict(id=room)], supportQuestion=support)
    built = (NS(subdivision={"level1": ctx["rooms"]}), NS(id="a"))
    monkeypatch.setattr(assembly, "sites", lambda *_: [dict(wall="north")])
    monkeypatch.setattr(assembly, "reusable", lambda *_: [])
    monkeypatch.setattr(
        fixture_review,
        "inspect",
        lambda *args: dict(
            choice=dict(path=room + "/g1", quote="在表面"),
            assetHash="a",
            verdict=dict(status="match", corePaths=[room + "/g1/body"]),
        ),
    )
    monkeypatch.setattr(fixture_review, "compact", lambda p: p)
    monkeypatch.setattr(
        assembly, "attempt", lambda *args, **kw: pytest.fail("floor trial")
    )

    from wb import handoff_support

    monkeypatch.setattr(
        handoff_support,
        "binding",
        lambda *_: dict(support, touch=[group + "/subject"]),
    )

    def ask(role, verb, guide, request, task):
        assert request["goal"]["supportQuestion"] == support
        assert request["sites"] == [] and not request["reusable"]
        return dict(mode=action, source="", reason="未找到所需物件")

    run.ask = ask
    selected, updated, verified = fixture_review.review(
        NS(run=run), t, "item", ctx, built, summary
    )
    assert selected is built and verified is None
    assert updated["assessment"]["decision"] == "uncertain"
    assert any(e["event"] == "fixture_return_support" for e in run.events)


def test_residual_exchange_preserves_unresolved_local_request(monkeypatch):
    run, t = owner()
    ctx = dict(rooms=[dict(id="a"), dict(id="b")], intent="原文")
    local = dict(
        query=dict(target="a", quote="原文"),
        assessment=dict(decision="uncertain", reason="缺件"),
    )
    built = (object(), NS(id="current"))
    monkeypatch.setattr(sight, "inventory", lambda c: ctx["rooms"])
    monkeypatch.setattr(
        floor_review,
        "room_checks",
        lambda *args: ({"assessment": {"decision": "keep"}}, ["review"]),
    )

    def exchange(*args, early):
        assert early and args[5] is built and args[7] == ["review"]
        return built, dict(args[6], handoff=dict(adopted=True))

    monkeypatch.setattr(handoff, "review", exchange)
    retained, report = floor_review.after_targeted(
        NS(run=run), t, "item", ctx, {}, built, local
    )
    assert retained is built and report["handoff"]["adopted"]
    assert report["assessment"]["decision"] == "uncertain"
    assert report["localPending"]["reason"] == "缺件"


def test_final_review_retains_pending_scope_and_valid_veto():
    from wb import study

    run, _ = owner()
    calls = []
    case = dict(confirmedAlternatives=["另一区已完成"], pendingReviews=["台面仍缺件"])

    def ask(role, action, guide, context):
        calls.append(role)
        assert context["pendingReviews"] == case["pendingReviews"]
        assert "未解决" in context["pendingScope"]
        return {"pass": False, "issues": ["台面仍缺件"]}

    run.ask = ask
    with pytest.raises(Invalid, match="台面仍缺件"):
        study.review(run, case)
    assert calls == ["F"] and "pendingScope" not in case
