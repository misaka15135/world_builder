"""Movement-1. ENU metre queries on synthetic clearances and trial frames."""

from types import SimpleNamespace

import pytest

from tests.test_activity import TASK, Replay
from wb import access, movement
from wb.common import Invalid


def fixture():
    c = SimpleNamespace(subdivision=dict(level1=[dict(id="R", boundsM=[-4, -3, 4, 3])]))
    groups = {
        "R/G": dict(boxM=[-1, 0, 1, 2], locked=False),
        "R/G/s": dict(
            parent="R/G", leaves=["R/G/s"], boxM=[-0.5, 0, 0.5, 0.5], locked=False
        ),
        "R/H": dict(boxM=[1.5, 0, 2.5, 1], locked=True),
    }
    boxes = {"R/G/s": [-0.5, 0, 0, 0.5, 0.5, 0.7], "R/G/f": [-1, 1, 0, 1, 2, 0.7]}
    route = dict(
        target="R/G",
        bottleneckStage="stand",
        standBandM=[-0.4, 0.5, 0.4, 0.65],
        request=dict(widthM=0.6),
        obstacleBoxesM={"R/G/s": boxes["R/G/s"]},
    )
    return c, groups, boxes, route


def test_invariant_requires_full_relative_coverage_and_respects_locks():
    c, groups, boxes, route = fixture()
    fixed = movement.invariant_blocks(route, groups)
    assert fixed == {"R/G": ["R/G/s"], "R/H": ["R/G/s"]}
    available = [dict(baseStep=0, movable=groups, invariantBlocks=fixed)]
    actions = movement.next_tools(available, set(), {}, [], 6)
    assert actions["range"] == [dict(baseStep=0, group="R/G/s")]
    assert movement.next_tools(available, {(0, "R/G/s")}, {2: {}}, [], 1) == dict(
        keep=True, build=[2]
    )
    assert not movement.invariant_blocks(
        dict(route, standBandM=[-0.4, 0.5, 0.4, 0.85]), groups
    )
    assert not movement.invariant_blocks(dict(route, bottleneckStage="passage"), groups)


def test_range_is_not_path_verification_and_has_both_sides_of_conflict():
    c, groups, boxes, route = fixture()
    a = movement.ranges(c, "R", "R/G/s", groups, boxes, route)
    assert a["movesSurface"] is False
    assert a["axes"]["north"]["excludedM"]["R/G/f"] == [0.5, 2]
    assert a["axes"]["north"]["allowedM"] == [[-1.8, 0.5], [2, 2.38]]
    assert a["axes"]["north"]["clearCenterM"] == [[-1.8, -0.225], [2, 2.38]]
    assert a["axes"]["east"]["allowedM"] == [[-3, 0.96]]
    assert "routeVerified" not in a
    for delta in [[1, 0], [0, -2], [0, 2.5]]:
        with pytest.raises(Invalid):
            access.shift(
                c, "R", dict(group="R/G/s", deltaM=delta, reason="检查"), groups
            )
    assert movement.subtract([[0, 1], [2, 3]], 0.25, 2.5) == [[0, 0.25], [2.5, 3]]


def test_invalid_access_request_has_one_correction_without_self_report(monkeypatch):
    monkeypatch.setattr(access, "geometry", lambda *_: {"x": [0, 0, 0, 1, 1, 1]})
    monkeypatch.setattr(access, "fronts", lambda *_: {"R/G": "north"})
    focus = dict(
        hard="到达",
        design=dict(activity="操作"),
        physical=dict(path="R/G", surfacePaths=["x"], components=[]),
    )
    req = dict(tool="shared", surface="x", reason="到达", widthM=0.6)
    bad = dict(req, reason="长" * 501)
    run = Replay(bad, dict(req, routeVerified=True))
    assert access.ask(run, TASK, (None, None), focus) == req
    assert [e[0] for e in run.events] == [
        "access_retry",
        "access_discard",
        "access_request",
    ]
    with pytest.raises(Invalid):
        access.ask(Replay(bad, bad), TASK, (None, None), focus)


def test_preview_keeps_access_and_observation_separate(monkeypatch):
    c, groups, boxes, route = fixture()
    route.update(front="north", neighbors={"R/H": True})
    action = dict(group="R/G/s", deltaM=[-0.9, 0], reason="预检")
    overrides = access.shift(c, "R", action, groups)
    basis = ((c,), {}, route, groups)
    forecast = dict(route, routeVerified=True, status="reached")
    monkeypatch.setattr(movement, "forecast", lambda *_: forecast)
    monkeypatch.setattr(
        movement,
        "predict_sight",
        lambda *args: {k: dict(visiblePx=0) for k in args[-1]},
    )
    result = {}
    with pytest.raises(Invalid, match="核心构件"):
        movement.preview(basis, "R", boxes, action, overrides, route, "scan", result)
    assert result["prediction"]["status"] == "reached"
    assert (
        result["sightPrediction"]["verify"]["visiblePx"] == 0
        and "buildRef" not in result
    )
    assert not result["movesSurface"] and result["movedRoots"] == ["R/G/s"]
    access_only = {}
    movement.preview(basis, "R", boxes, action, overrides, route, None, access_only)
    assert "sightPrediction" not in access_only
    forecast["neighbors"] = {"R/H": False}
    with pytest.raises(Invalid, match="损失原有通行"):
        movement.preview(basis, "R", boxes, action, overrides, route, None, {})
