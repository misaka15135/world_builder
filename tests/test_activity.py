"""Activity-1. Local ENU metres, WIR-C2. No model or network."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_floor_review import floor
from wb import activity, activity_space, architecture, floor_review, geometry, sight
from wb.common import Invalid, canonical
from wb.tasks import Scheduler

TASK = SimpleNamespace(id="test")
ROOM = "level1/room3"
PATH = ROOM + "/meeting1"
CHOICE = dict(
    room=ROOM, path=PATH, core=["top", "leg"], surface="top", tool="scan", reason="桌面"
)
PLAN = dict(
    quote="门口见桌面",
    activity="使用桌面",
    observer="进门",
    alternatives=["桌面"],
    auxiliary=["附属物"],
    assumptions=[],
)


class Replay:
    model = SimpleNamespace(vision=False, activity_review=True)

    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []
        self.events = []

    def ask(self, role, action, guide, data, **kwargs):
        assert not kwargs.get("images")
        self.calls.append((guide, data))
        return next(self.replies)

    def log(self, name, **kw):
        self.events.append((name, kw))

    def check(self):
        pass


def test_plan_hard_quote_only_and_no_inference_without_view():
    assumption = dict(PLAN, assumptions="默认做法")
    run = Replay(assumption, {"quote": ""}, dict(PLAN, quote="虚构"))
    spec = activity.plan(run, TASK, "从门口见桌面")
    assert spec["hard"] == PLAN["quote"]
    assert spec["design"]["assumptions"] == ["默认做法"]
    assert assumption["assumptions"] == "默认做法"
    assert activity.plan(run, TASK, "做一个房间") is None
    with pytest.raises(Invalid):
        activity.plan(run, TASK, "门口见桌面")


def test_occluded_primary_and_contact_cannot_borrow_pixels():
    def layer(id, y, roles):
        tri = np.array([[[-1, y, -1], [1, y, -1], [0, y, 1]]], float)
        return (
            dict(id=id, target="obj", roles=roles, kind=id),
            tri,
            np.zeros((1, 3), np.uint8),
        )

    core = ["corePaths", "primaryPaths", "surfacePaths"]
    pose = ([0, 0, 0], [0, 1, 0], 90)
    for front in [[], ["corePaths"], ["corePaths", "primaryPaths"], ["surfacePaths"]]:
        seen, _ = sight.measure(
            [layer("real", 4, core), layer("screen", 2, front)], "obj", pose, 200
        )
        assert seen["groupPx"] > 530 and seen["projectedPx"] > 530
        assert not floor_review.sufficient({"passage": seen, "verify": seen}, "forward")
    ok, _ = sight.measure(
        [layer("real", 4, core), layer("other", 5, [])], "obj", pose, 200
    )
    assert ok["visiblePx"] == ok["surfacePx"] == ok["primaryPx"]
    covered, _ = sight.measure(
        [layer("real", 4, core), layer("other", 5, ["corePaths"])], "obj", pose, 200
    )
    assert covered["corePx"] == {"real": ok["primaryPx"], "other": 0}
    assert covered["projectedPx"] == covered["visiblePx"]
    assert not floor_review.direct(covered)
    reverse, _ = sight.measure(
        [layer("other", 5, ["corePaths"]), layer("real", 4, core)], "obj", pose, 200
    )
    assert reverse == covered
    assert floor_review.sufficient(dict(passage=ok, verify=ok), "forward")
    assert not floor_review.sufficient(
        dict(passage=ok, verify=dict(ok, surfacePx=0)), "forward"
    )


@pytest.fixture(scope="module")
def built():
    if not geometry.detect():
        pytest.skip("Blender required")
    c = floor()
    return (
        c,
        *architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        ),
    )


def test_leaf_masks_reject_cross_group_and_stale_binding(built):
    c, asset, slots, _ = built
    rooms = sight.inventory(c)
    catalog = activity.physical(c, asset, rooms)
    for patch in [
        dict(room=rooms[0]["id"]),
        dict(surface="no"),
        dict(core=["leg", "leg"]),
        dict(core=[]),
        dict(tool="run"),
    ]:
        with pytest.raises(Invalid):
            activity.bind(dict(CHOICE, **patch), catalog)
    focus = dict(selection=CHOICE, physical=activity.bind(CHOICE, catalog))
    refreshed = activity.refresh(built, focus)
    assert activity.masks(focus) == activity.masks(refreshed)
    assert refreshed["physical"]["surfaceCount"] == 1
    assert len(refreshed["physical"]["standingStrips"]) == 4
    stale = deepcopy(focus)
    stale["physical"]["surfacePaths"] = [
        catalog["level1/room1/desk1"]["kinds"]["top"][0]["path"]
    ]
    with pytest.raises(Invalid):
        activity.refresh(built, stale)
    with pytest.raises(Invalid):
        sight.partition(c, asset, slots, PATH, core=activity.masks(stale))


def test_supplement_reselects_with_private_blind_input(built):
    run = Replay(
        PLAN,
        dict(room=ROOM, missing="待测"),
        CHOICE,
        dict(observed="桌案"),
        dict(eligible=True, reason="确有桌面"),
    )
    spec = activity.plan(run, TASK, PLAN["quote"])
    question = dict(group=PATH, question="仍需核实用途")
    query, focus = activity.choose(
        run,
        TASK,
        built,
        dict(
            intent=PLAN["quote"],
            rooms=sight.inventory(built[0]),
            layoutQuestion=question,
        ),
        spec,
    )
    assert (
        query["target"] == PATH
        and focus["physical"]["primaryPaths"] == focus["physical"]["surfacePaths"]
    )
    assert "visiblePx" in run.calls[2][1]["observation"]
    assert (
        run.calls[1][1]["layoutQuestion"]
        == run.calls[2][1]["layoutQuestion"]
        == question
    )
    assert "layoutQuestion" not in run.calls[4][1]
    assert set(run.calls[3][1]) == {"components"}
    assert "observer" not in str(run.calls[4][1]) and "intent" not in run.calls[4][1]


def test_rejected_activity_keeps_original_with_warning_and_measurement(built):
    before = canonical(built[0].subdivision)
    run = Replay(
        PLAN,
        CHOICE,
        dict(observed="物件"),
        dict(eligible=False, reason="使用者不符"),
        dict(room=ROOM, missing="无法绑定"),
    )
    chosen, review = floor_review.inspect(
        SimpleNamespace(run=run),
        TASK,
        "owner",
        PLAN["quote"],
        dict(name="test"),
        {},
        built,
    )
    assert chosen is built and canonical(built[0].subdivision) == before
    assert (
        review["query"]["tool"] == "unbound"
        and review["assessment"]["decision"] == "uncertain"
    )
    assert "excludedViews" in run.calls[-1][1]
    assert [name for name, _ in run.events].count("activity_supplement") == 1
    assert not any(data.get("decision") == "adopt" for _, data in run.events)


def test_shared_boundaries_use_mesh_jambs_and_distinguish_planned_edges(built):
    c, asset = built[:2]
    catalog = activity.physical(c, asset, sight.inventory(c))
    focus = dict(selection=CHOICE, physical=activity.bind(CHOICE, catalog))
    context = activity_space.snapshot(c, asset, focus)
    assert context["assetHash"] == asset.id and not context["routeVerified"]
    assert context["plannedCrossPassage"] is None
    assert set(context["surfaceBoxesM"]) == set(focus["physical"]["surfacePaths"])
    measured = {p["owner"]: p for p in context["measuredPortals"]}
    assert measured["level1/room1"]["gapM"] == pytest.approx(1.04)
    assert ROOM not in measured
    assert (
        next(f for f in context["plannedFronts"] if f["room"] == ROOM)["opening"]
        == "open"
    )
    rows = [
        dict(id="a", boundsM=[-3, -5, -1, -0.8], northDoor=True),
        dict(id="b", boundsM=[-3, 1.3, 3, 6]),
    ]
    assert activity_space.cross_passage(rows)["gapM"] == pytest.approx(2.1)


def test_contact_sides_obey_depth_and_backface_culling():
    top = np.array([[[-1, 0, 0], [1, 0, 0], [0, 1, 0]]], float)
    tint = np.zeros((1, 3), np.uint8)
    plane = dict(id="selected", roles=["surfacePaths"])
    pose = ([0, -2, 2], [0, 0.5, 0], 72)
    hits = activity_space.face_counts([(plane, top, tint)], pose, 160)
    assert sum(hits.values()) == hits["up"] > 0
    underside = [(plane, top[:, ::-1, :], tint)]
    assert sum(activity_space.face_counts(underside, pose, 160).values()) == 0
    below = activity_space.face_counts(underside, ([0, -2, -2], pose[1], pose[2]), 160)
    assert sum(below.values()) == below["down"] > 0
    screen = (top + np.array(pose[0])) * 0.5
    occluded = activity_space.face_counts(
        [(plane, top, tint), (dict(id="front"), screen, tint)], pose, 160
    )
    assert sum(occluded.values()) == 0


@pytest.mark.parametrize("approve", [True, False])
def test_rework_remeasures_same_leaves_and_requires_f(built, approve):
    c = built[0]
    original = canonical(c.subdivision)

    class Model:
        ready = True
        activity_review = True
        vision = False

        def request(self, role, action, guide, ctx, rec, **kwargs):
            if role == "A":
                assert set(ctx) == {"intent", "base", "run_id"}
                return PLAN
            if role == "Q":
                if guide == activity.BIND:
                    return CHOICE
                if guide == activity.BLIND:
                    assert set(ctx) == {"components", "base", "run_id"}
                    return dict(observed="可用桌面")
                if guide == activity.AUDIT:
                    return dict(eligible=True, reason="有独立操作面")
                assert ctx["views"]["passage"]["surfacePx"] == 0
                return dict(decision="repair", reason="遮挡")
            if role == "E":
                assert ctx["review"]["activityEvidence"]["hard"] == PLAN["quote"]
                return dict(
                    order=ctx["moves"][1]["order"],
                    arrangement="keep",
                    reason="更改顺序",
                )
            assert role == "F"
            before = ctx["beforePhysical"]
            after = ctx["activityEvidence"]["physical"]
            assert before["surfacePaths"] == after["surfacePaths"]
            assert before["surfaceBoxesM"] != after["surfaceBoxesM"]
            assert floor_review.sufficient(ctx["views"], CHOICE["tool"])
            return {"pass": approve, "issues": [] if approve else ["复核未通过"]}

    run = Scheduler(Model(), "base")
    task = run.delegate(None, "设计", {"owner"}, "plan")
    flow = SimpleNamespace(run=run, builder=geometry.BlenderBuilder(geometry.detect()))
    chosen, review = floor_review.inspect(
        flow, task, "owner", PLAN["quote"], dict(name="实验"), {}, built
    )
    assert (chosen is not built) == approve
    assert bool(review["revision"]) == approve
    assert canonical(c.subdivision) == original
    focus = review["activityEvidence"]
    assert activity.refresh(chosen, focus)["physical"] == focus["physical"]
    assert [r["role"] for r in run.calls] == list("AQQQQEF")


def test_oversized_activity_input_cannot_disappear_as_success():
    run = Replay()
    initial = (floor(), None, None, {})
    with pytest.raises(Invalid, match="超出抽查预算"):
        floor_review.inspect(
            SimpleNamespace(run=run),
            TASK,
            "owner",
            "甲" * 8000,
            dict(name="示例"),
            {},
            initial,
        )
    assert not run.calls


def test_padded_empty_access_scope_does_not_discard_real_content():
    empty = dict(
        quote="",
        accessOnly=False,
        observer="",
        activity="",
        alternatives=[],
        auxiliary=[],
        assumptions=[],
    )
    run = Replay(empty, dict(empty, activity="找东西"))
    run.model = SimpleNamespace(access_review=True)
    assert activity.plan(run, TASK, "新建空间") is None
    assert run.events[0][0] == "activity_empty_fields"
    with pytest.raises(Invalid):
        activity.plan(run, TASK, "新建空间")
