"""ReviewLink-4. Current evidence only. Local ENU metres."""

import pytest

from tests import test_mas_handoff_protocol as protocol
from tests.test_review_link import owner
from wb import fixture_review, model, review_signals
from wb.common import Invalid, canonical, digest

counters = protocol.counters
offline = protocol.offline


@pytest.mark.parametrize("wrapped", [True, False])
def test_disposition_through_real_scheduler(offline, wrapped):
    run, sent, _ = offline
    task = next(iter(run.tasks.values()))
    args = dict(mode="defer", source="", reason="缺少原承载关系")
    model.http.client.HTTPSConnection.answer = (
        dict(action="propose", arguments=args) if wrapped else args
    )
    reply = run.ask("E", "propose", fixture_review.CHOOSE, {}, task)
    choice = fixture_review.disposition(reply)
    assert (
        len(sent) == 1
        and fixture_review.action(choice, "missing", [], [], "") == "defer"
    )
    assert not task.delegated and task.state == "active"
    with pytest.raises(Invalid):
        fixture_review.disposition(dict(reply, action="add"))
    with pytest.raises(Invalid):
        fixture_review.disposition(choice)


def test_retain_exact_trail_counts_separate_bank_from_other_paths():
    run, task = owner()
    src = dict(plan={}, shape={}, areas=[], seed=4)
    h = digest(canonical(list(src.values())))
    gaps = [[0, 1, None, 2, 70.5529], [1, 1, 2, None, 4.2]]
    groups = dict(toBank=[0], betweenRoutes=[1])
    run.log("nature_result", task=task.id, choice="B", source="base", result=h)
    run.log(
        "nature_path_survey",
        task=task.id,
        source="base",
        report=dict(status="measured", components=2, gaps=gaps, gapIds=groups),
    )
    for variant, count in [("A", 0), ("B", 11)]:
        probe = dict(
            version="TrailProbe-1",
            intervalM=0.3,
            centerHits=6,
            unsupported=7,
            hitCount=count,
            hits=[[0, 2, 1.8]],
            missing=[[1, 0, 7]],
            receipt="test",
        )
        run.log(
            "nature_observation",
            task=task.id,
            source="base",
            variant=variant,
            report=dict(overhead=probe),
        )
    run.log(
        "nature_path_request",
        task=task.id,
        source="base",
        variant="A",
        proposal={"gap": 0},
    )
    review_signals.trail(
        run,
        task,
        dict(assetRef="asset"),
        dict(measurements=dict(regions=[dict(trailSegments=3)])),
        src,
    )
    res = run.events[-1]["receipt"]
    assert (
        res["gapIds"] == groups
        and res["gaps"] == gaps
        and res["passage"] == "unverified"
    )
    assert "requests" not in res and "起中终" not in res["limit"]
    assert res["samples"] == dict(probe, witnessRows=1)


def test_pending_bound_to_original_requirement_and_target_only():
    report = dict(
        query=dict(quote="实物", tool="parts", target="level1/room1"),
        blindGaps=dict(unresolved=["level1/room2"]),
    )
    gaps = review_signals.floor_gaps
    assert not gaps(report, "明确实物")
    report["blindGaps"]["objections"] = [dict(id="level1/room1", status="uncertain")]
    assert not gaps(report, "其他原文")
    assert gaps(report, "明确实物")
    report["query"].update(tool="unbound")
    assert gaps(report, "明确实物")
    assert not gaps(
        dict(
            query=dict(tool="parts", quote="原文"),
            journey=dict(routeStatus="notRequired"),
        ),
        "原文",
    )
    assert gaps(dict(journeyIncomplete="未提取"), "原文")


def test_prototype_order_preserves_oriented_triangles_and_current_layer_hashes():
    from copy import deepcopy
    from types import SimpleNamespace

    from tests.test_mas_art_review import floor
    from wb import architecture, geometry

    builder = geometry.BlenderBuilder(geometry.detect())
    c = floor()
    result = builder.architecture(c, lambda: True)
    original = deepcopy(result)
    replay = SimpleNamespace(architecture=lambda *_: result)
    a, slots, report = architecture.realize(c, replay, lambda: True)
    assert original == result
    for _, _, faces in result["prototypes"]:
        faces.reverse()
    b, materials, check = architecture.realize(c, replay, lambda: True)
    assert a.id == b.id and a.mesh == b.mesh and slots == materials
    assert report["layers"] == check["layers"]
    result["prototypes"][0][2][0].reverse()
    try:
        changed, _, other = architecture.realize(c, replay, lambda: True)
    except Invalid:
        return
    assert changed.id != a.id and other["layers"] != report["layers"]


@pytest.mark.parametrize("mode", ["live", "stale", "unauthorized", "none"])
def test_transfer_uses_retained_mesh_without_prior_review(monkeypatch, mode):
    from types import SimpleNamespace as NS

    from wb import design_review, layout_transfer

    run, task = owner()
    run.model.layout_trials = True
    if mode == "unauthorized":
        run.approved_changes = {"new": True}
    built = NS(index=NS(paths=[]), cells=[], subdivision={"level1": []}), NS(id="final")
    seen = []

    def inspect(run, task, text, built):
        seen.append(True)
        return dict(
            assetHash="other" if mode == "stale" else "final",
            request=dict(sourceRef=layout_transfer.source(text, built)),
            activityVerified=False,
        )

    monkeypatch.setattr(layout_transfer, "inspect", inspect)
    review = None if mode == "none" else dict(assessment=dict(decision="uncertain"))
    result = design_review.transfer(run, task, "item", "原话", built, review)
    assert bool(seen) == (mode != "unauthorized")
    if mode in ("stale", "unauthorized"):
        assert result is review
    else:
        assert not result["transfer"]["activityVerified"]
        assert result.get("assessment") == (review or {}).get("assessment")
