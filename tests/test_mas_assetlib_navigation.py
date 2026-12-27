"""AssetNavigation-1. Real pages and a synthetic repeated-request sequence."""

import pytest

from wb.assetlib_navigation import Navigation
from wb.assetlib_scene import PlacementTools, _page, enrich
from wb.common import Invalid
from wb.project import Project

from .test_mas_assetlib_design import session
from .test_mas_assetlib_scene import _flow, scene


def test_coverage_is_independent_of_reason_and_presentation_defaults():
    history = Navigation()

    def show(offset, scene="start", **kw):
        order = dict(tool="leaves", target="a", offset=offset, **kw)
        return history.record(
            scene,
            order,
            _page(list(range(239)), offset),
            available={"scene_view", "search", "stop"},
        )

    assert show(0)["firstUnseenOffset"] == 20
    assert show(20, contains="")["firstUnseenOffset"] == 40
    for index in range(5):
        row = show(0, reason=str(index), **({"contains": ""} if index else {}))
        assert row["noProgress"] and row["firstUnseenOffset"] == 40
        assert row["visitsAtOffset"] == index + 2 and row["newCount"] == 0
        assert row["seenRangesHalfOpen"] == [[0, 40]] and len(row["options"]) == 5
    assert history.summary()["noProgressCount"] == 5
    assert show(30)["newCount"] == 10
    assert show(80)["seenRangesHalfOpen"] == [[0, 50], [80, 100]]
    assert show(0, "other")["newCount"] == 20
    assert show(0, contains="Part")["newCount"] == 20
    assert show(0, contains="part")["noProgress"]
    assert show(0, near_m=[1, 2, 3], radius_m=1)["newCount"] == 20
    assert show(0, near_m=[1.0, 2.0, 3.0], radius_m=1.0)["noProgress"]


def test_failed_and_repeated_pages_keep_reader_autonomous():
    reader = PlacementTools(None, scene(), (), None)
    params = dict(tool="leaves", target="desk")
    with pytest.raises(Invalid, match="reason"):
        reader.call(params)
    assert reader.navigation.summary()["recent"] == []
    first = reader.call(dict(params, reason="初查"))
    again = reader.call(dict(params, reason="复查", contains="", offset=0))
    assert first["items"] == again["items"] and len(reader.cache) == 1
    nav = again["navigation"]
    assert nav["noProgress"] and nav["firstUnseenOffset"] is None
    assert "search" not in str(nav["options"]) and "scene_view" not in str(
        nav["options"]
    )
    assert (
        reader.call(dict(params, reason="细查", contains="missing"))["navigation"][
            "total"
        ]
        == 0
    )
    assert (
        reader.call(dict(tool="surfaces", host="desk", reason="量测"))["navigation"][
            "newCount"
        ]
        > 0
    )
    again = reader.call(
        dict(tool="surfaces", host="desk", reason="核对", min_area_m2=0, contains="")
    )
    assert again["navigation"]["noProgress"]


def test_feedback_reaches_next_turn_without_changing_tool(tmp_path):
    d = session(tmp_path)
    flow = _flow(Project(d.catalog.root.parents[1]), [])
    steps = iter(
        [
            dict(tool="leaves", target="desk"),
            dict(tool="leaves", target="desk", reason="初查"),
            dict(tool="leaves", target="desk", reason="重看", contains=""),
            dict(tool="stop", reason="停止"),
        ]
    )
    seen = []

    def request(role, action, guide, ctx, rec, **kw):
        assert role == "E"
        seen.append(ctx)
        return next(steps)

    flow.run.model.request = request
    value = scene()
    out, result = enrich(flow, value, "离线", budget=4, catalog=d.catalog)
    assert out is value and not result["accepted"] and result["searchCount"] == 0
    assert (
        seen[1]["last"]["remainingAfter"] == 3 and "reason" in seen[1]["last"]["error"]
    )
    assert seen[2]["last"]["navigation"]["remainingAfter"] == 2
    assert seen[3]["last"]["navigation"]["remainingAfter"] == 1
    assert seen[3]["navigation"]["noProgressCount"] == 1
