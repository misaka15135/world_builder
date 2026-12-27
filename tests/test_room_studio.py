"""RoomStudio-1. World ENU m. Synthetic trials never count as production votes."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest
from shapely import box

from wb import primary_layout as layout
from wb import primary_pair as pair
from wb import room_evidence as eye
from wb import room_studio as studio
from wb.common import Invalid, canonical
from wb.primary_geometry import subjects
from wb.scene import SceneCheck, table

from .test_primary_assets import room


def subject(x, y, front="S", size=(1, 1, 1)):
    mid = np.array([x, y, size[2] / 2])
    radius = np.array(size) / 2
    return dict(
        front=front,
        sizeM=list(size),
        boundsM=[(mid - radius).tolist(), (mid + radius).tolist()],
        site=dict(zM=0, boundsXY_M=[0, 0, 8, 8]),
    )


def test_measured_aisle_to_approach_and_disconnected_negative():
    rows = {"a": subject(4, 6)}
    keep = dict(basis=eye.CLEAR, id="z", minM=[3.4, 0, 0], maxM=[4.6, 2, 2])
    start = eye.threshold(rows["a"]["site"], [keep])
    assert start and start["startM"] == [4, 0.31]
    assert eye.threshold(rows["a"]["site"], [keep, keep]) is None
    floor = box(0, 0, 8, 8)
    assert eye.access(floor, rows, [keep], None) is None
    barrier = dict(basis="fixed item envelope", minM=[0, 3, 0], maxM=[7.5, 3.2, 2])
    assert not eye.access(floor, rows, [keep, barrier], start)["standingM"]["a"]
    barrier["maxM"][0] = 7.3
    assert "S" in eye.access(floor, rows, [keep, barrier], start)["standingM"]["a"]
    barrier["maxM"] = [8, 3.2, 0.02]
    assert "S" in eye.access(floor, rows, [keep, barrier], start)["standingM"]["a"]


def test_position_does_not_select_neighbour_or_cross_keep_clear():
    rows = dict(a=subject(1, 1), b=subject(7, 5), c=subject(4, 4, size=(2, 2, 0.02)))
    plan = pair.measure(
        rows, [], dict(base="a", peer="b", facing="both", side="N", gapM=0.7)
    )
    plan["moves"] = []
    plan["target"] = studio.negotiate(rows, [], plan, [4, 4])
    zones = plan["target"]["relocate"]["c"]
    with pytest.raises(Invalid):
        studio.pick(rows, plan, dict(region="target"))
    chosen = next(iter(zones))
    placements = studio.pick(
        rows,
        plan,
        dict(region="target", relocate=dict(c=dict(region=chosen, uv=[0.25, 0.5]))),
    )
    lo, hi = np.array(zones[chosen])
    assert np.allclose(placements[-1]["xyM"], lo + (hi - lo) * [0.25, 0.5])
    assert not layout.conflict_report(rows, placements, [])
    plan["target"] = studio.negotiate(
        rows, [dict(minM=[3, 3, 0], maxM=[5, 5, 2])], plan, [4, 4]
    )
    with pytest.raises(Invalid):
        studio.pick(rows, plan, dict(region="target"))


def test_unverified_axis_and_ungrounded_quote():
    data = dict(
        a=dict(front="unknown", xyM=[1, 1], sizeM=[1] * 3),
        b=dict(front="S", xyM=[1, 3], sizeM=[1] * 3),
    )
    focus = studio.contract(
        data, dict(base="a", peer="b", facing="both", quote="invented"), "agent"
    )
    assert not focus["quote"]
    assert studio.check_relation(focus, data)[1]
    studio.cue(
        data,
        dict(
            faces=dict(
                a=dict(side="N", cue="opening"), b=dict(side="W", cue="suggested")
            )
        ),
    )
    assert not studio.check_relation(focus, data)[1]
    assert data["b"]["front"] == "S" and data["a"]["frontSource"] == "room-Q"


def test_retained_front_cannot_lose_access():
    one = dict(front="W", reachable=["W", "S"], gapM={"W": 0.8})
    other = dict(front="E", reachable=["S"], gapM={"E": 1.2})
    assert eye.regressions(dict(items={"a": one}), dict(items={"a": other}))
    other["reachable"].append("E")
    assert not eye.regressions(dict(items={"a": one}), dict(items={"a": other}))


def test_follow_and_insert_have_independent_turns():
    rows = dict(
        a=subject(3, 3),
        b=subject(3, 5),
        c=subject(1, 4, size=(1.2, 0.8, 0.02)),
        d=subject(4.4, 3, size=(0.4, 0.3, 0.5)),
    )
    op = dict(
        base="a",
        peer="b",
        side="E",
        facing="both",
        gapM=1.32,
        between="c",
        insertTurn=0,
        follow={"d": "a"},
    )
    poses = pair.measure(rows, [], op)["poses"]
    assert poses["c"]["turn"] == 0 and poses["d"]["turn"] == 90
    assert np.allclose(
        np.subtract(poses["d"]["relativeM"], poses["a"]["relativeM"]), [0, 1.4]
    )
    with pytest.raises(Invalid):
        pair.measure(rows, [], dict(op, follow={"c": "a"}))


def test_fixed_aisle_axes_are_unranked_and_agent_must_choose():
    rows = dict(a=subject(2, 3), b=subject(5, 4), c=subject(4, 4))
    reserved = [dict(minM=[3.6, 0, 0], maxM=[4.4, 2, 2])]
    choices = studio.domains(
        rows, reserved, dict(base="a", peer="b", facing="both", gapM=1), [], [4, 1]
    )
    assert {p["side"] for p in choices.values()} == set("ENWS")
    for proposal in choices.values():
        assert not layout.conflict_report(
            {k: rows[k] for k in ("a", "b")}, proposal["moves"], reserved
        )


def test_scoped_correction_can_move_a_stationary_blocker():
    rows = dict(a=subject(2, 3), b=subject(5, 4), c=subject(4, 4))
    moves = [dict(id="a", xyM=[4, 4], turn=0)]
    conflicts = layout.conflict_report(rows, moves, [])
    _, domains, options = studio.fixes(
        rows, moves, conflicts, [], dict(base="a", peer="b")
    )
    op = options["f1"]
    result = studio.apply_correction(moves, domains, dict(fixes={op["id"]: op["fix"]}))
    assert result[-1]["id"] == "c" and result[-1]["turn"] == 0
    assert not layout.conflict_report(rows, result, [])


def test_repair_needs_explicit_choice_and_holds_other_actions_fixed():
    rows = dict(a=subject(2, 2), b=subject(3, 5))
    moves = [dict(id="a", xyM=[0.4985, 2], turn=90), dict(id="b", xyM=[4, 6], turn=180)]
    conflict = layout.conflict_report(rows, moves, [])
    options = studio.movement_domains(moves, conflict)
    with pytest.raises(Invalid):
        studio.apply_correction(moves, options, dict(fixes=dict(b=dict(region="undo"))))
    after = studio.apply_correction(
        moves, options, dict(fixes=dict(a=dict(region="p1", at="nearest")))
    )
    assert not layout.conflict_report(rows, after, [])
    assert (
        moves[0]["xyM"][0] == 0.4985 and after[1] == moves[1] and after[0]["turn"] == 90
    )


def test_between_is_measured_after_rotation_and_never_guessed():
    rows = dict(
        a=subject(2, 2), b=subject(3, 5), c=subject(4, 4, size=(2.4, 1.2, 0.02))
    )
    op = dict(
        base="a", peer="b", side="E", facing="both", between="c", gapM=1.3, insertTurn=0
    )
    with pytest.raises(Invalid):
        pair.measure(rows, [], op)
    plan = pair.measure(rows, [], dict(op, insertTurn=90))
    moves = studio.position(plan, [4, 4])
    assert moves[2] == dict(id="c", xyM=[4, 4], turn=90)
    assert not layout.conflict_report(rows, moves, [])


def test_malformed_parts_repair_cannot_rewrite_other_lines():
    from wb.composition.flow import repair_lines

    valid = "box oak 50 50 50 80 80 40"
    lines = [valid, "box 50 50 30 50 50 20"]

    def ask(role, action, guide, context, task):
        assert set(context["failures"]) == {"2"}
        return dict(corrections={"2": "box iron 50 50 30 50 50 20"})

    run = SimpleNamespace(ask=ask, log=lambda *a, **k: None)
    t = SimpleNamespace(id="e")
    assert repair_lines(run, t, {}, lines)[0] == valid
    run.ask = lambda *a: dict(corrections={"1": valid})
    with pytest.raises(Invalid):
        repair_lines(run, t, {}, lines)


def test_axis_evidence_separates_more_distant_piece_from_blocker():
    rows = {
        k: dict(front="N", xyM=[2, y], sizeM=[1, 1, 1], gapM={"N": 1, "S": 0.17})
        for k, y in zip("abcd", [1, 3, 5, 7], strict=True)
    }
    rows["b"]["thinFloor"] = True
    eye.axes(rows)
    assert rows["a"]["firstAhead"] == "c"
    assert rows["a"]["useSide"] == dict(side="N", gapM=1, rear="S", rearGapM=0.17)
    pair_spec = dict(base="a", peer="c", facing="base")
    assert not studio.check_relation(pair_spec, rows)[1]
    assert studio.check_relation(dict(pair_spec, peer="d"), rows)[1]
    assert rows["d"]["firstAhead"] is None


def two():
    v = room()
    other = deepcopy(table(v.data["objects"])["desk"])
    other["id"] = "d2"
    other["transform"]["translationM"][0] -= 2
    v.data["objects"].append(other)
    v.data["settings"]["counts"][other["kind"]] += 1
    SceneCheck().run(v)
    return v


def test_slide_preserves_existing_use_gap_and_orientation():
    moves = [
        dict(id=k, xyM=[x, 1.3], turn=turn)
        for k, x, turn in [("a", 2.6, 90), ("b", 4.09, 270), ("c", 6.2, 0)]
    ]
    op = dict(slide=dict(ids=["a", "b"], deltaM=[-0.5, 0]))
    out = studio.revise_pose(moves, op)
    assert out[1]["xyM"] == [3.59, 1.3] and out[0]["xyM"] == [2.1, 1.3]
    assert (
        out[1]["turn"] == 270 and out[2] == moves[2] and moves[0]["xyM"] == [2.6, 1.3]
    )
    for extra in [
        dict(moves=[moves[0]]),
        dict(undo=["a"]),
        dict(slide=dict(ids=["d"], deltaM=[0, 1])),
    ]:
        with pytest.raises(Invalid):
            studio.revise_pose(moves, dict(op, **extra))


def test_nested_companions_follow_turn_and_reject_cycles():
    rows = dict(a=subject(2, 2), b=subject(5, 5), c=subject(3, 2), d=subject(4, 2))
    op = dict(base="a", peer="b", side="E", facing="both", gapM=1.1)
    poses = pair.measure(rows, [], dict(op, follow={"d": "c", "c": "a"}))["poses"]
    assert poses["d"]["turn"] == poses["c"]["turn"] == 90
    assert poses["d"]["anchor"] == "c"
    assert np.allclose(
        np.subtract(poses["d"]["relativeM"], poses["a"]["relativeM"]), [0, 2]
    )
    with pytest.raises(Invalid, match="成环"):
        pair.measure(rows, [], dict(op, follow={"d": "c", "c": "d"}))


@pytest.mark.parametrize("side", list("ENWS"))
def test_dock_uses_world_edge_after_rotation_and_does_not_choose_a_wall(side):
    rows = dict(a=subject(2, 2, size=(2, 1, 1)), b=subject(5, 5))
    plan = pair.measure(
        rows, [], dict(base="a", peer="b", side="E", facing="both", gapM=1)
    )
    center = studio.dock_center(rows, plan, [4, 4], dict(id="a", side=side, gapM=0.075))
    parts = studio.planned(rows, studio.position(plan, center))
    j = layout.SIDES.index(side)
    assert center[1 - j % 2] == 4
    assert parts["a"]["boundsM"][int(j < 2)][j % 2] == pytest.approx(
        7.925 if j < 2 else 0.075
    )
    with pytest.raises(Invalid):
        studio.dock_center(rows, plan, center, dict(id="a", gapM=0))


def test_lens_evidence_is_separate_from_which_feature_is_requested():
    v = two()
    rows = subjects(v, ["desk", "d2"])
    rows["m2"].update(front="S", frontSource="stock-axis")
    rows["m1"].update(front="S", frontSource="room-Q")

    def ask(role, action, guide, ctx, *args, **kw):
        if role == "Q":
            assert len(kw["images"]) == 3 and set(ctx) == {"byCamera"}
            return dict(views=dict(A="board", B="open", C="right", D="left"))
        assert (
            role == "E"
            and ctx["feature"] == "open"
            and "images" not in kw
            and "target" not in ctx
        )
        return dict(lens="B", reason="open")

    run = SimpleNamespace(ask=ask, log=lambda *args, **kw: None)
    s = studio.Studio(
        SimpleNamespace(run=run, text="open", parent=object()), v, rows, {}
    )
    s.before = eye.facts(v, s.rows, s.protected, s.camera)
    s.focus = dict(
        base="m1",
        peer="m2",
        facing="base",
        quote="open",
        features={"m1": "open", "m2": "panel"},
    )
    s.identify()
    assert set(s.scope["axisReview"]) == {"m1"}
    assert s.scope["axisReview"]["m1"]["prior"] == "S"
    assert s.rows["m1"]["front"] == "N" and s.rows["m2"]["front"] == "S"
    assert s.scope["primary"]["m1"]["useSide"]["side"] == "N"


def test_two_trials_edit_and_veto_bound_to_exact_scene():
    v = two()
    before = canonical(v.data)
    trace = []
    votes = iter([False, True])
    actions = iter(
        [
            dict(
                base="m1",
                peer="m2",
                facing="both",
                quote="paired",
                basis="request",
                features={"m1": "edge", "m2": "edge"},
            ),
            dict(
                designs=[
                    dict(side="N", gapM=0.75, centerM=[13, 3]),
                    dict(side="W", gapM=0.85, centerM=[15, 5]),
                ],
            ),
            dict(placements={k: dict(region="target", relocate={}) for k in "AB"}),
            dict(tool="edit", id="B", moves=[dict(id="m2", xyM=[14.25, 5])]),
            dict(tool="submit", id="R1"),
            dict(tool="submit", id="R1"),
            dict(tool="submit", id="A"),
        ]
    )

    def ask(role, action, guide, ctx, *args, **kw):
        assert bool(kw.get("images")) == (role == "Q")
        if role == "Q":
            return dict(observation="observed", improved=True)
        if role == "F":
            vote = next(votes)
            return {"pass": vote, "issues": [] if vote else ["veto"]}
        return next(actions)

    def log(event, **payload):
        trace.append((event, payload))

    run = SimpleNamespace(ask=ask, log=log, check=lambda: None, base="b")
    w = SimpleNamespace(
        run=run, text="paired", parent=object(), project=SimpleNamespace(base="b")
    )
    rows = subjects(v, ["desk", "d2"])
    for r in rows.values():
        r.update(front="S", frontSource="stock-axis")
    s = studio.Studio(w, v, rows, {})
    result, w.pair = s.run_trials()
    assert w.pair["accepted"] and w.pair["option"] == "A" and w.pair["built"] == 3
    assert len([e for e, p in trace if e == "room_review"]) == 2
    assert canonical(v.data) == before
    final = studio.final_check(w, result)
    assert final["relative"]["m2"]["aligned"] and not final["problems"]
    assert final["scene"] == w.pair["scene"]
    changed = deepcopy(result)
    changed.data["objects"][-1]["name"] = "new"
    assert studio.final_check(w, changed)["scene"] != w.pair["scene"]
    assert trace[-1][0] == "room_refresh"


def test_distinguish_missing_quote_from_deliberate_design():
    op = dict(base="a", peer="b", facing="base", features=dict(a="opening", b="handle"))
    rows = dict(a={}, b={})
    for bad in [
        {},
        dict(basis="request"),
        dict(basis="request", quote="wrong"),
        dict(basis="request", quote="face", features=dict(a="opening")),
    ]:
        with pytest.raises(Invalid):
            studio.bind_intent(rows, dict(op, **bad), "face")
    assert (
        studio.bind_intent(rows, dict(op, basis="request", quote="face"), "face")[
            "quote"
        ]
        == "face"
    )
    assert not studio.bind_intent(
        rows, dict(op, basis="design", reason="free"), "face"
    )["quote"]


def test_reopen_uses_current_wir_angle_without_double_rotating_installation():
    proof = dict(taggedSide="N", angle=180)
    assert pair.retained_side(proof, dict(yawRad=np.pi)) == "N"
    assert pair.retained_side(proof, dict(yawRad=0)) == "S"
    assert pair.retained_side(proof, dict(yawRad=1.5 * np.pi)) == "W"
    with pytest.raises(Invalid):
        pair.retained_side(proof, dict(yawRad=0.2))


def test_detached_companion_has_its_own_moved_anchor():
    rows = dict(a=subject(1, 1), b=subject(6, 6), c=subject(2, 2), d=subject(3, 2))
    op = dict(base="a", peer="b", follow=dict(d="c"))
    move = dict(id="c", turn=90, xyM=[4, 3])
    action, extra = studio.split_follow(rows, op, [move])
    assert not action["follow"] and extra[-1] == dict(id="d", xyM=[4, 4], turn=90)
    with pytest.raises(Invalid):
        studio.split_follow(rows, op, [])
