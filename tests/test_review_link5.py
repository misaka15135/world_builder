"""ReviewLink-5. Offline choices and real WIR-C2 ENU metre meshes. No provider."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from tests import test_mas_layout_transfer_trial as route
from tests.test_content_trials import POINT, ROWS
from tests.test_layout_trials import fixture
from tests.test_review_link import owner
from wb import (
    architecture,
    components,
    design_review,
    geometry,
    handoff,
    handoff_pending,
    layout_transfer,
    layout_transfer_trial,
    layout_trials,
    review_signals,
    sight,
    support_review,
)
from wb import content_trials as t
from wb.common import Invalid, canonical, digest

assembled = route.assembled


@pytest.fixture(scope="module")
def referred():
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    text = "二室交付，第一室台上放样件"
    run, task = owner()
    run.model.content_trials = True
    flow = NS(run=run, builder=geometry.BlenderBuilder(exe))
    audit = {}

    def ask(role, action, guide, ctx, *args, **kwargs):
        if guide == t.SCOPE:
            return dict(
                mode="inspect",
                quote="台上放样件",
                content="样件",
                support=POINT,
                reason="查实物",
            )
        if guide == t.PICK:
            return dict(site="existing", reason="先查已有物件")
        if guide == t.ANGLE:
            return dict(view="right", reason="检查侧面")
        if guide == t.BLIND:
            return dict(observed="表面", unknown="物件无法确认")
        assert role == "E" and "baseline" in ctx
        return dict(site="refer", reason="请 D 确认这处需求")

    run.ask = ask
    assert t.rehearse(flow, task, text, "", floors, build, audit) is None
    assert support_review.referred(run, task, audit["handoff"]), run.warnings
    c = build(floors)
    built = (c, *architecture.realize(c, flow.builder, run.active))
    assert (
        handoff_pending.delivery_state(built, text, audit["handoff"]["delivery"])[
            "state"
        ]
        == "current"
    )
    return built, text, deepcopy(audit["handoff"]), deepcopy(run.events), flow.builder


def test_authorized_return_keeps_only_verified_local_addition(referred):
    initial, text, q, events, builder = referred
    original = canonical(q)
    run, task = owner()
    run.model.content_trials = True
    run.events = deepcopy(events)
    flow = NS(run=run, builder=builder)
    rooms = sight.inventory(initial[0])
    summary = dict(
        assessment=dict(
            checks=[
                dict(id=r["id"], status="uncertain", reason="未证", activity="复核")
                for r in rooms
            ]
        )
    )
    call = []

    def ask(role, action, guide, data, *args, **kw):
        call.append(role)
        if role == "D" and guide != t.DECIDE:
            return dict(
                main="level1/room2",
                aux="level1/room1",
                mainQuote="二室交付",
                auxQuote="台上放样件",
                gap="独立样件未确认",
                link="自拟交付",
            )
        if "sites" in data:
            assert "returnReview" in data and data["focus"]["support"] == POINT
            assert args[0] is task and not task.delegated
            return dict(
                site="6",
                evidence=data["baseline"]["blind"]["unknown"],
                reason="原叶独立空区",
            )
        if guide == t.ASSESS:
            return dict(mode="trial", reason="缺少实物")
        if guide == t.DESIGN:
            rows = deepcopy(ROWS)
            if data["other"]:
                rows.append(["extra", 2, "top", 0, 0, 0.04, 0.04, 0.03, "iron"])
            return dict(mounts=rows, reason="不同结构")
        if "moves" in data:
            entry = data["priorAttempts"][-1]
            assert entry["contacts"]["version"] == "AssemblyContact-1"
            assert entry["contacts"]["pairs"][0]["boxConflict"]
            return dict(select=["3-front"], reason="避开上方穿插")
        if guide == t.BLIND:
            assert "intent" not in data
            return dict(observed="物件", unknown="用途")
        if guide.startswith(t.REFINE):
            row = deepcopy(ROWS[2])
            row[5] = 0.16
            return dict(key="A", part=3, row=row, reason="加宽")
        if guide == t.DECIDE:
            assert set(data["trials"]) >= {"A", "B"}
            return dict(choice="A", reason="比较后保留")
        assert guide == t.CHECK and role == "F"
        return {"pass": True, "issues": []}

    run.ask = ask
    selected, report = handoff.review(
        flow,
        task,
        "item",
        text,
        dict(supportQuestion=q),
        initial,
        summary,
        [{}],
        early=True,
    )
    assert selected is not initial, report["handoff"]
    assert call.count("D") == 2 and call.count("F") == 1 and len(run.tasks) == 1
    assert canonical(q) == original and not report["handoff"]["activityVerified"]
    assert report["assessment"]["decision"] == "uncertain"
    assert not set(components.difference(initial[0], selected[0])).intersection(
        initial[0].index.paths
    )
    result = next(e for e in run.events if e["event"] == "support_result")
    assert result["delivery"]["status"] == "retained"
    assert (
        handoff_pending.delivery_state(selected, text, result["delivery"])["state"]
        == "current"
    )
    assert (
        handoff_pending.delivery_state(initial, text, result["delivery"])["state"]
        == "stale"
    )
    with pytest.raises(Invalid, match="已经回收"):
        support_review.referral(run, task, initial, q)


def test_provisional_delivery_remeasures_and_never_inherits_blind(referred):
    initial, text, q, events, builder = referred
    run, task = owner()
    old = canonical(q)
    trial = initial[0], NS(id="revised", mesh=initial[1].mesh), *initial[2:]
    data = support_review.provisional(
        run, task, text, dict(supportQuestion=q), initial, trial
    )
    packet = data["supportQuestion"]["delivery"]
    assert packet["status"] == "pending" and not packet["measurement"]["views"]
    assert handoff_pending.delivery_state(trial, text, packet)["state"] == "current"
    assert handoff_pending.delivery_state(initial, text, packet)["state"] == "stale"
    bad = deepcopy(q)
    bad["delivery"]["touch"].append("different")
    with pytest.raises(Invalid):
        support_review.provisional(
            run, task, text, dict(supportQuestion=bad), initial, trial
        )
    assert old == canonical(q)


def test_transfer_trial_then_pickup_on_attached_mesh(assembled):
    original, realize = assembled
    run, task = owner()
    run.model.layout_trials = True
    calls = []

    def ask(role, action, guide, data, *a, **kw):
        calls.append(role)
        if guide == layout_transfer.GUIDE:
            return dict(
                sourceRef=data["sourceRef"],
                start=route.START,
                end=route.END,
                basis="quoted",
                quote=route.TEXT,
                terms=["一室桌面", "走到", "二室桌面"],
                widthM=0.9,
                reason="原宽度",
            )
        if guide == layout_transfer_trial.SELECT:
            assert route.PANEL in data["writable"]
            return dict(choice=route.PANEL, owner="", reason="实测阻挡")
        if guide == layout_trials.REPAIR:
            pick = next(k for k, v in data["tools"].items() if v["northM"] == -0.7)
            return dict(pick=pick, idea="移隔断")
        if role == "Q":
            return dict(
                entry="入口",
                room="室内",
                use="站位",
                peer="邻组",
                risk="实物",
                safe=True,
            )
        if guide == layout_transfer_trial.DECIDE:
            return dict(choice="B", owner="", reason="保留通行")
        return dict(mode="reject", reason="无独立实物")

    run.ask = ask
    built, check = design_review.circulation(
        run, task, "item", route.TEXT, original, {}, realize
    )
    assert built is not original and check["protected"] == [route.PANEL]
    c, mesh, slots = built[:3]
    attached = (c, components.attach(c, mesh), slots)
    old = {"assessment": {"decision": "uncertain"}}
    final = design_review.transfer(
        run, task, "item", route.TEXT, attached, old, previous=check
    )
    assert calls.count("D") == 3 and final["transfer"]["walkingVerified"]
    assert final["transfer"]["assetHash"] == attached[1].id
    assert final["pickup"]["assetHash"] == attached[1].id
    assert not final["pickup"]["activityVerified"]
    assert final["assessment"] == old["assessment"]


@pytest.mark.parametrize("change", ["", "task", "source", "receipt", "variant"])
def test_route_study_never_claims_a_write_or_stale_referral(change):
    run, task = owner()
    src = dict(plan={}, shape={}, areas=[], seed=2)
    h = digest(canonical(list(src.values())))
    run.log("nature_result", task=task.id, choice="draft", source=h, result=h)
    params = dict(task=task.id, source=h, variant="draft")
    run.log(
        "nature_path_request",
        **params,
        proposal=dict(trial=0, evidence={"a": 1}, receipt="doc", applied=False),
    )
    if change and change != "receipt":
        params[change] = "stale"
    run.log(
        "nature_route_trial",
        **params,
        trial=0,
        request={"a": 1},
        report=dict(
            status="measured", receipt="other" if change == "receipt" else "doc"
        ),
    )
    review_signals.trail(
        run,
        task,
        {"assetRef": "terrain"},
        {"measurements": {"regions": [{"trailSegments": 1}]}},
        src,
    )
    outcome = run.events[-1]["receipt"]
    assert bool(outcome.get("requests")) == (not change)
    assert not outcome.get("applied") and outcome["passage"] == "unverified"


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {},
        {"site": "refer"},
        {"site": "refer", "reason": 0},
        {"site": "refer", "reason": " OK ", "other": True},
        {"site": "existing", "reason": "保留"},
    ],
)
def test_only_latest_complete_referral_can_return(referred, bad):
    initial, _, q, events, _ = referred
    run, task = owner()
    run.events = deepcopy(events)
    assert support_review.referred(run, task, q)
    old = next(r for r in run.events if r.get("stage") == "existing_choice")
    run.events.append(dict(old, reply=bad))
    assert not support_review.referred(run, task, q)
    with pytest.raises(Invalid):
        support_review.referral(run, task, initial, q)
    run.events[-1] = dict(old, source=dict(old["source"], assetHash="other"))
    assert not support_review.referred(run, task, q)


@pytest.mark.parametrize("kind", ["malformed", "stale", "miss", "valid"])
def test_optional_pair_never_implies_use(referred, kind):
    from wb import fixture_review

    initial, text, *_ = referred
    run, task = owner()
    run.model.fixture_review = True
    room = next(r for r in sight.inventory(initial[0]) if r["id"] == "level1/room1")
    target = POINT.rpartition("/")[0]

    def ask(role, action, guide, data, *args, **kw):
        assert role == "Q"
        if guide == fixture_review.PICK:
            return dict(
                path=target,
                tool="pair",
                side="front",
                quote="台上放样件",
                features="物件",
                observer="正面",
            )
        if guide.startswith(fixture_review.BLIND):
            assert "intent" not in data and "path" not in data
            ticket = data["relations"]["ticket"]
            pair = dict(ticket=ticket, part=1, reference=2)
            if kind == "malformed":
                pair = {}
            elif kind == "stale":
                pair["ticket"] = "old"
            elif kind == "miss":
                pair.update(view=1, xy=[-1, -1])
            return dict(observed="矩形桌面", unknown="用途", pair=pair)
        assert "relation" in data and data["blind"]["observed"] == "矩形桌面"
        return dict(status="match", core=[1], surface=1, reason="同图")

    run.ask = ask
    if kind == "stale":
        with pytest.raises(Invalid, match="过期"):
            fixture_review.inspect(run, task, initial, room, text, "核对")
        return
    report = fixture_review.inspect(run, task, initial, room, text, "核对")
    assert fixture_review.compact(report)["relation"] == report["relation"]
    if kind != "valid":
        assert report["verdict"]["status"] == "uncertain"
    else:
        assert report["relation"]["views"]


def test_unmeasured_trail_preserves_missing_region():
    run, task = owner()
    src = dict(plan={}, shape={}, areas=[], seed=12)
    h = digest(canonical(list(src.values())))
    run.log("nature_result", task=task.id, choice="draft", source=h, result=h)
    run.log(
        "nature_path_survey",
        task=task.id,
        source=h,
        report=dict(status="unverified", missing=["land3"]),
    )
    review_signals.trail(
        run,
        task,
        {"assetRef": "terrain"},
        {"measurements": {"regions": [{"trailSegments": 1}]}},
        src,
    )
    outcome = run.events[-1]["receipt"]
    assert outcome["status"] == outcome["passage"] == "unverified"
    assert (
        outcome["missing"] == ["land3"]
        and "samples" not in outcome
        and "gaps" not in outcome
    )


def test_pending_origin_survives_unrelated_art_change(referred):
    original, _, question, *_ = referred
    run, task = owner()
    trial = (original[0], NS(id="art"), *original[2:])
    assert support_review.keep_origin(run, task, question, original, trial) is original
    assert run.events[-1]["applied"] is False
    assert support_review.keep_origin(run, task, None, original, trial) is trial


def test_ordinary_review_losing_ownership_is_not_publishable():
    run, task = owner()

    def inspect(value):
        task.delegated.add("item")
        return value, {}

    with pytest.raises(Invalid, match="写域"):
        design_review.floor(
            NS(run=run), task, "item", "原话", {}, (), inspect, enabled=False, locked=()
        )


def test_already_open_walk_is_not_assumed_open_on_later_mesh(assembled):
    initial, realize = assembled
    run, task = owner()
    run.model.layout_trials = True
    branch = deepcopy(initial[0].subdivision)
    panel = branch["level1"][0]["stations"]["poses"][2]
    panel[2] -= 0.7
    clear = realize(branch)

    def ask(role, action, guide, data, *args, **kw):
        if guide == layout_transfer.GUIDE:
            return dict(
                sourceRef=data["sourceRef"],
                start=route.START,
                end=route.END,
                basis="quoted",
                quote=route.TEXT,
                terms=["一室桌面", "走到", "二室桌面"],
                widthM=0.9,
                reason="核查两端",
            )
        assert guide == layout_transfer_trial.SELECT and not data["writable"]
        return dict(choice="base", owner="", reason="原稿已通")

    run.ask = ask
    built, check = design_review.circulation(
        run, task, "item", route.TEXT, clear, {}, realize
    )
    assert (
        built is clear and not check["protected"] and check["proof"]["walkingVerified"]
    )
    assert not design_review.measured_again(run, task, route.TEXT, initial, check)[
        "walkingVerified"
    ]
