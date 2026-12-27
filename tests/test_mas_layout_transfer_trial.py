"""LayoutTransferTrial-1. Scripted choices on isolated WIR-C2 assemblies, ENU m."""

from types import SimpleNamespace as NS

import pytest

from tests.test_use_routes import mixed
from wb import (
    access,
    architecture,
    components,
    geometry,
    layout_transfer,
    layout_trials,
)
from wb import layout_transfer_trial as trial
from wb.common import canonical

TEXT = "从一室桌面取样，走到二室桌面。"
START = "level1/room1/desk1/top1"
END = "level1/room2/desk1/top1"
PANEL = "level1/room1/divider1"


@pytest.fixture(scope="module")
def assembled():
    if not geometry.detect():
        pytest.skip("Blender needed to test retained station meshes")
    floors, build = mixed()
    room, other = floors["level1"]
    room["stations"]["poses"][2][2] = 0.25
    other["fixture"] = "desk"
    builder = geometry.BlenderBuilder(geometry.detect())
    cache = {}

    def realize(branch):
        key = canonical(branch)
        if key not in cache:
            c = build(branch)
            cache[key] = (c, *architecture.realize(c, builder, lambda: True))
        return cache[key]

    return realize(floors), realize


def exercise(assembled, case):
    built, realize = assembled
    source = canonical(built[0].subdivision)
    events, calls, attempts = [], [], []
    allowed = {PANEL, "level1/room1/workbench1"}
    locked = {"level1/room1/workbench1"}
    if case == "protected":
        locked.add(PANEL + "/panel1")
    if case == "noRights":
        allowed.clear()

    def ask(role, action, guide, ctx, *args, **kwargs):
        calls.append(role)
        if guide == layout_transfer.GUIDE:
            return dict(
                sourceRef=ctx["sourceRef"],
                start=START,
                end=END,
                basis="quoted",
                quote=TEXT,
                terms=["一室桌面", "走到", "二室桌面"],
                widthM=0.6 if case == "clear" else 0.9,
                reason="核查两张桌面的行走。",
            )
        if guide == trial.SELECT:
            if case in ("protected", "noRights", "clear"):
                assert not ctx["writable"]
                return dict(choice=PANEL, owner="", reason="越权移动尝试")
            assert ctx["writable"] == [PANEL]
            assert [e["status"] for e in ctx["base"]["ends"]] == ["blocked", "reached"]
            if case == "refer":
                return dict(choice="refer", owner="b", reason="请复核通行条件。")
            return dict(choice=PANEL, owner="", reason="隔断影响站位。")
        if role == "E":
            assert guide == layout_trials.REPAIR
            assert {v["group"] for v in ctx["tools"].values()} == {PANEL}
            if case == "revoked":
                allowed.clear()
            key = next(k for k, v in ctx["tools"].items() if v["northM"] == -0.7)
            return dict(pick=key, idea="向南移隔断，保留双桌。")
        if role == "Q":
            assert "intent" not in ctx and ctx["widthM"] == 0.6
            return dict(
                entry="入口",
                room="室内",
                use="站位",
                peer="邻组",
                risk="物件未验",
                safe=case != "veto",
            )
        assert guide == trial.DECIDE
        old, new = ctx["base"], ctx["B"]
        assert not old["walkingVerified"] and new["walkingVerified"]
        assert not new["activityVerified"]
        assert new["request"] == dict(
            old["request"], sourceRef=new["request"]["sourceRef"]
        )
        assert old["request"]["sourceRef"] != new["request"]["sourceRef"]
        assert all(d["stationConfirmed"] for d in ctx["stations"].values())
        assert all(d["leafPx"]["use"] > 0 for d in ctx["stations"].values())
        answer = dict(
            choice="base" if case == "keep" else "B",
            owner="",
            reason="保留取物未验项。",
        )
        if case == "substitute":
            answer.update(widthM=0.6, end=START)
        return answer

    def build(branch):
        attempts.append(branch)
        return realize(branch)

    run = NS(
        ask=ask,
        model=NS(vision=False),
        check=lambda: None,
        log=lambda ev, **data: events.append(data),
    )
    result, proof = trial.rehearse(
        run,
        NS(id="b"),
        TEXT,
        built,
        study={},
        writable=allowed,
        protected=locked,
        owners={"building": "b"},
        realize=build,
        guard=lambda old, new: case != "guard",
    )
    assert canonical(built[0].subdivision) == source
    assert proof["assetHash"] == result[1].id
    return result, proof, events, calls, attempts


def test_one_movable_panel_restores_same_width_without_losing_any_of_seven_stations(
    assembled,
):
    built, _ = assembled
    draft, proof, events, calls, attempts = exercise(assembled, "adopt")
    assert calls == ["D", "D", "E", "Q", "Q", "D"] and len(attempts) == 1
    assert (
        draft is not built
        and proof["walkingVerified"]
        and proof["request"]["widthM"] == 0.9
    )
    assert [e["surface"] for e in proof["ends"]] == [START, END]
    assert events[-1]["retained"] == draft[1].id
    changed = components.difference(built[0], draft[0])
    assert changed and all(p.rpartition("/")[0] == PANEL for p in changed)
    original = access.shared_state(built, 0.6)["neighbors"]
    assert len(original) == 7 and all(original.values())
    comparison = next(event for event in events if event.get("stage") == "comparison")
    assert comparison["stationWidthM"] == 0.6
    assert comparison["neighbors"] == {"base": original, "B": original}
    assert access.shared_state(draft, 0.6)["neighbors"] == original
    point = dict(
        proof["request"], widthM=0.6, sourceRef=layout_transfer.source(TEXT, built)
    )
    assert layout_transfer.measure(TEXT, built, point)["walkingVerified"]


@pytest.mark.parametrize("case", ["keep", "veto", "guard", "substitute"])
def test_improvement_cannot_override_rejection_or_change_target(assembled, case):
    retained, proof, events, calls, attempts = exercise(assembled, case)
    assert (
        retained is assembled[0] and not proof["walkingVerified"] and len(attempts) == 1
    )
    assert events[-1]["stage"] == ("decision" if case == "keep" else "declined")
    if case == "keep":
        assert events[-1]["retained"] == retained[1].id
    if case == "guard":
        assert "Q" not in calls


@pytest.mark.parametrize("case", ["protected", "noRights", "revoked", "refer", "clear"])
def test_no_build_on_no_authority_referral_or_already_clear_walk(assembled, case):
    retained, proof, events, calls, attempts = exercise(assembled, case)
    assert retained is assembled[0] and not attempts
    assert ("E" in calls) == (case == "revoked")
    if case == "refer":
        assert (
            proof["handoff"]["owner"] == "b"
            and proof["handoff"]["status"] == "requested"
        )
    else:
        assert events[-1]["stage"] == "declined"
    if case == "clear":
        assert proof["walkingVerified"] and not proof["activityVerified"]
