"""Access-1. Synthetic ENU metre geometry and bound WIR mesh regressions."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_activity import CHOICE, PATH, PLAN, ROOM, TASK, Replay
from tests.test_floor_review import floor
from wb import access, activity, architecture, geometry, sight
from wb.common import Invalid, canonical

SLAB = (-2, -3, 2, 3)
DOOR = dict(xM=[-0.6, 0.6], yM=[-3.1, -2.9], jambs=["left", "right"])
BAND = access.standing([-0.8, 1.8, 0.8, 2.3], "south", 0.3)


def test_visible_use_surface_beyond_low_barrier_is_not_reachable():
    def panel(name, y, width, height):
        a, b, c, d = (
            [-width, y, 0],
            [width, y, 0],
            [width, y, height],
            [-width, y, height],
        )
        return (
            dict(id=name),
            np.array([[a, b, c], [a, c, d]], float),
            np.zeros((2, 3), np.uint8),
        )

    meshes = [panel("surface", 1.8, 0.8, 2), panel("barrier", 0, 2, 0.86)]
    v, _ = sight.measure(meshes, "surface", ([0, -2.5, 1.65], [0, 1.8, 1.12], 80))
    assert v["visiblePx"] > 530
    walk = access.Walk(
        SLAB,
        DOOR,
        dict(barrier=[-2, -0.04, 2, 0.04], surface=[-0.8, 1.8, 0.8, 2.3]),
        0.6,
    )
    checked = walk.trace(BAND)
    assert checked["status"] == "blocked" and "barrier" in checked["blockers"]
    assert checked["bottleneckStage"] == "passage" and "standingM" not in checked
    assert checked["firstHit"]["obstacle"] == "barrier"
    assert checked["firstHit"]["centerM"][1] == pytest.approx(-0.34)


def test_swept_square_turns_through_offset_opening_and_checks_width():
    obstacles = {"west": (-2, -0.04, 0.42, 0.04), "east": (1.24, -0.04, 2, 0.04)}
    walk = access.Walk(SLAB, DOOR, obstacles, 0.6)
    r = walk.trace(BAND)
    assert r["status"] == "reached" and len(r["pathM"]) >= 5
    assert r["bottleneck"]["widthM"] >= 0.6
    for p, q in zip(r["pathM"], r["pathM"][1:]):
        assert p[0] == q[0] or p[1] == q[1]
        assert not walk.hits([*np.minimum(p, q), *np.maximum(p, q)])
    assert access.Walk(SLAB, DOOR, obstacles, 0.9).trace(BAND)["status"] == "blocked"
    tight = dict(DOOR, xM=[-0.25, 0.25])
    entry = access.Walk(SLAB, tight, obstacles, 0.6).trace(BAND)
    assert entry["bottleneckStage"] == "entry" and entry["blockers"] == tight["jambs"]


def test_grid_miss_and_missing_frame_do_not_assert_inaccessibility():
    walk = access.Walk(SLAB, DOOR, {}, 0.6)
    assert walk.trace([0.031, 1, 0.052, 1.2])["status"] == "unverified"
    c = floor()
    for r in c.subdivision["level1"]:
        r.pop("placement", None)
    fake = dict(path=PATH, surfacePaths=["use"])
    req = dict(tool="shared", surface="use", widthM=0.6, reason="到达")
    result = access.measure((c, SimpleNamespace(id="mesh")), dict(physical=fake), req)
    assert result["status"] == "unverified" and not result["routeVerified"]


def test_recheck_has_same_goal_width_and_never_loses_other_reachable_stations():
    before = dict(
        request=dict(tool="shared", surface="A", widthM=0.6),
        target="cell",
        neighbors=dict(A=True, B=False),
    )
    after = dict(before, routeVerified=True)
    access.check_access(before, after)
    for patch in (
        dict(target="other"),
        dict(routeVerified=False),
        dict(neighbors={"B": True}),
        dict(request=dict(before["request"], surface="B")),
        dict(request=dict(before["request"], widthM=0.75)),
    ):
        with pytest.raises(Invalid):
            access.check_access(before, dict(after, **patch))


def test_measured_shift_cannot_escape_group_or_room():
    c = floor()
    before = canonical(c.subdivision)
    allowed = access.movable(c, ROOM)
    req = dict(group=PATH, deltaM=[-0.1, 0], reason="平移")
    patch = access.shift(c, ROOM, req, allowed)
    assert patch == {PATH: dict(moveM=[-0.1, 0, 0])}
    for update in [
        dict(group=ROOM + "/fittings"),
        dict(group="level1/room1/desk1"),
        dict(deltaM=[3, 0]),
        dict(deltaM=[0, 0]),
        dict(deltaM=[False, 0]),
    ]:
        with pytest.raises(Invalid):
            access.shift(c, ROOM, dict(req, **update), allowed)
    assert canonical(c.subdivision) == before
    c.subdivision["level1"][2]["serviceSlots"] = []
    assert not access.movable(c, ROOM)


def test_no_entry_view_required_for_access_only():
    run = Replay(dict(PLAN, accessOnly=True))
    run.model = SimpleNamespace(access_review=True)
    assert activity.plan(run, TASK, PLAN["quote"])["accessOnly"]


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_real_mesh_keeps_same_contact_and_blocks_invalid_requests():
    c = floor()
    built = (
        c,
        *architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        ),
    )
    asset = built[1]
    catalog = activity.physical(c, asset, sight.inventory(c))
    focus = dict(selection=CHOICE, physical=activity.bind(CHOICE, catalog))
    request = dict(
        tool="shared",
        surface=focus["physical"]["surfacePaths"][0],
        widthM=0.6,
        reason="实测",
    )
    result = access.measure(built, focus, request)
    assert result["assetHash"] == asset.id and result["front"] == "south"
    assert ROOM in result["neighbors"] and result["portal"]["gapM"] > 0.6
    assert result["status"] == "blocked" and result["firstHit"]["obstacle"].startswith(
        PATH + "/"
    )
    for change in (
        dict(surface=ROOM + "/fittings/doorcase1"),
        dict(tool="outside"),
        dict(widthM=0.3),
    ):
        with pytest.raises(Invalid):
            access.measure(built, focus, dict(request, **change))


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
@pytest.mark.parametrize(
    "approve,interactive",
    [(True, False), (True, True), (False, True), (True, "continue")],
)
def test_access_only_feedback_rebuilds_one_connected_component_and_checks_neighbors(
    approve,
    interactive,
):
    from wb import components, floor_review
    from wb.tasks import Scheduler

    c = floor()
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, lambda: True))
    before = components.signatures(c)

    class Model:
        ready = True
        vision = False
        activity_review = True
        access_review = True
        movement_review = interactive

        def request(self, role, action, guide, ctx, rec, **kwargs):
            if role == "A":
                return dict(PLAN, quote="从门口走到操作面", accessOnly=True)
            if role == "Q":
                if guide == activity.BIND:
                    return CHOICE
                if guide == activity.BLIND:
                    return dict(observed="桌椅")
                if guide == activity.AUDIT:
                    return dict(eligible=True, reason="有操作面")
                if guide == access.REQUEST:
                    return dict(
                        tool="shared", surface=PATH + "/top1", widthM=0.6, reason="站位"
                    )
                assert ctx["access"]["status"] == "blocked"
                return dict(decision="repair", reason="操作面前放不下包络")
            if role == "E":
                key = PATH + "/backrest1"
                if interactive:
                    if interactive == "continue":
                        if not ctx["previous"]:
                            order = ctx["row"]
                            return dict(
                                tool="layout",
                                baseStep=0,
                                order=[order[1], order[0], order[2]],
                                arrangement="keep",
                                reason="重排",
                            )
                        assert (
                            ctx["previous"][0]["error"]
                            and ctx["bases"][1]["assetHash"] != initial[1].id
                        )
                        if not ctx["history"]:
                            return dict(
                                tool="layout", baseStep=0, **ctx["previous"][0]["edit"]
                            )
                        assert "重复布局" in ctx["history"][0]["result"]["error"]
                    base = ctx["bases"][0]
                    assert base["baseStep"] == 0 and base["assetHash"] == initial[1].id
                    assert base["movable"][key]["parent"] == PATH
                    history = ctx["history"][int(interactive == "continue") :]
                    req = dict(
                        baseStep=int(interactive == "continue"),
                        group=key,
                        reason="按测量检查",
                    )
                    if not history:
                        return dict(req, tool="range")
                    if len(history) == 1:
                        assert "axes" in history[-1]["result"]
                        return dict(req, tool="preview", deltaM=[0.01, 0])
                    if len(history) == 2:
                        assert "error" in history[-1]["result"]
                        return dict(req, tool="preview", deltaM=[-0.85, 0])
                    assert history[-1]["result"]["prediction"]["status"] == "reached"
                    return dict(
                        tool="build",
                        ref=history[-1]["result"]["buildRef"],
                        reason="试建",
                    )
                assert ctx["movable"][key]["leaves"] == [
                    key,
                    PATH + "/chair1",
                    PATH + "/seat1",
                ]
                assert ctx["review"]["access"]["blockers"]
                return dict(group=key, deltaM=[-0.85, 0], reason="向西平移")
            assert role == "F"
            assert "views" not in ctx and "beforeViews" not in ctx
            assert ctx["access"]["status"] == "reached"
            assert ctx["access"]["crossingsM"][ROOM]
            access.check_access(ctx["beforeAccess"], ctx["access"])
            return {"pass": approve, "issues": [] if approve else ["保留"]}

    run = Scheduler(Model(), "base")
    task = run.delegate(None, "设计", {"owner"}, "plan")
    chosen, review = floor_review.inspect(
        SimpleNamespace(run=run, builder=builder),
        task,
        "owner",
        "从门口走到操作面",
        dict(name="测试"),
        {},
        initial,
    )
    assert [v["role"] for v in run.calls] == list(
        "AQQQQQEEEEEEF"
        if interactive == "continue"
        else "AQQQQQEEEEF"
        if interactive
        else "AQQQQQEF"
    )
    assert components.signatures(c) == before
    assert (chosen is not initial) == approve
    assert review["access"]["routeVerified"] == approve
    if interactive == "continue":
        assert review["revision"] == 2
        assert chosen[0].subdivision["level1"][0]["id"] == "level1/room2"
        return
    if approve:
        from wb import movement

        pred = movement.predict_sight(
            initial,
            review["activityEvidence"],
            chosen[0].overrides,
            ["passage", "verify"],
        )
        assert pred["passage"] == review["views"]["passage"]
        assert components.difference(c, chosen[0]) == [
            PATH + "/" + k for k in ("backrest1", "chair1", "seat1")
        ]
        assert chosen[0].overrides.keys() == set(components.difference(c, chosen[0]))
        recovered = components.restore(
            dict(
                plan=c.p,
                sizeM=c.size,
                subdivision=c.subdivision,
                overrides=chosen[0].overrides,
            )
        )
        assert not components.difference(chosen[0], recovered)
        restored = access.measure(
            (recovered, chosen[1]),
            review["activityEvidence"],
            review["access"]["request"],
        )
        assert restored == review["access"]


def test_contact_clusters_preserve_vertical_support():
    groups = list(
        access.islands(
            {
                "a": [1, 1, 0, 2, 2, 1],
                "b": [1, 1, 1, 2, 2, 2],
                "c": [1, 1, 2.1, 2, 2, 3],
            }
        )
    )
    assert groups == [["a", "b"], ["c"]]


def test_legacy_structural_posts_do_not_create_phantom_room_groups():
    c = floor()
    first = c.subdivision["level1"][0]["id"]
    c.index.paths.append("structure/stairs/guards/level1/post1")
    c.cells.append(["level1", "post", "oak", 0, 0, 1, 0.1, 0.1, 1, 0.01, 1])
    c.room_parts[first].append(len(c.cells) - 1)
    groups = sight.inventory(c)[0]["groups"]
    assert groups and all(g["path"] in c.index.nodes for g in groups)
    assert all(g["path"].startswith(first + "/") for g in groups)


def test_only_tool_arguments_are_used_and_diagnostic_views_stay_in_logs():
    req = dict(tool="shared", surface=PATH + "/top1", widthM=0.6, reason="通行")
    forged = dict(
        req, routeVerified=True, shared=dict(standingM=[0, 0]), status="reached"
    )
    assert access.arguments(forged) == req
    record = dict(
        activityEvidence=dict(accessOnly=True, selection=CHOICE),
        query=dict(tool="scan", target=PATH),
        access=dict(request=req, status="blocked"),
        views={"west": 1},
        verification={"visiblePx": 0},
    )
    decision = access.decision_input(record)
    assert (
        decision["query"]["tool"] == "shared"
        and decision["access"]["status"] == "blocked"
    )
    assert "views" not in decision and "verification" not in decision
    assert (
        "views" in record
        and "verification" in record
        and record["query"]["tool"] == "scan"
    )
    record["activityEvidence"]["accessOnly"] = False
    assert access.decision_input(record) == record


def test_large_plate_keeps_ten_centimetre_steps_and_cannot_wrap_at_edges():
    slab = (-51, -38, 51, 38)
    door = dict(DOOR, yM=[-38.1, -37.9])
    wall = {"divider": [2, -38, 2.12, 38]}
    walk = access.Walk(slab, door, wall, 0.75)
    assert walk.dist.size > 700_000
    assert np.diff(walk.x) == pytest.approx(0.1)
    assert walk.prev.nbytes < 4_000_000
    assert walk.trace([0, 36.1, 1, 36.5])["status"] == "reached"
    assert walk.trace([49, 36.1, 50, 36.5])["status"] == "blocked"
    with pytest.raises(Invalid, match="抽样范围"):
        access.Walk((-500, -500, 500, 500), door, {}, 0.75)
