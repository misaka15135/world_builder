"""C2.33 planting and room constraints. Static WIR-C2, ENU metres."""

import random
from copy import deepcopy

import numpy as np
import pytest

from tests.test_spatial_land import area
from wb import (
    furniture_brief,
    interior_design,
    occupancy,
    open_land,
    planting,
    terraced_land,
)
from wb.common import Invalid
from wb.parametric.kit import Mesh, World
from wb.scene import SceneCheck
from wb.urban import plan, vernacular


@pytest.mark.parametrize("use", ["crop", "orchard"])
@pytest.mark.parametrize(
    ("habit", "key"),
    [
        ("bush", "cropBushes"),
        ("cordon", "trainedVines"),
        ("climber", "climbingPlants"),
        ("tree", "trees"),
        ("row", "fields"),
    ],
)
def test_habit_controls_geometry_across_field_categories(use, habit, key):
    a = area(use)
    a["detail"].update(habit=habit, heightM=2, irrigation=True, trees="broad")
    planting.validate(a["detail"], use)
    m, stats = open_land.district(a, 31, 24, 20)
    assert stats[key] > 0 and stats["pathSpanM"] == 24 and stats["channelLengthM"] > 0
    assert bool(stats.get("trees")) == (habit == "tree")
    assert bool(stats.get("trellisPosts")) == (habit in planting.TRAINED)
    if habit in planting.TRAINED:
        assert stats["trellisLengthM"] > 10
        assert any(
            v[:, 2].max() == pytest.approx(2.07) for v, _, _ in m.blocks["walnut"]
        )
    w = World("用地", [24, 20, 10], "室外")
    w.define("land", m)
    w.put("land", [12, 10, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())


def test_training_on_slopes_keeps_beds_and_channels():
    pts = [
        (12 * i + j, 11 * j, 2 + 4 * i + 0.2 * j) for j in range(3) for i in range(3)
    ]
    a = area("orchard")
    a["detail"].update(habit="cordon", heightM=1.9, irrigation=True)

    def build(a):
        m = Mesh()
        stats, levels = terraced_land.terrace(
            m, random.Random(9), pts, a, open_land.plant
        )
        return m, stats, levels

    m, s, levels = build(a)
    assert len(levels) > 1 and s["trainedVines"] > 0 and not s["trees"]
    for vertices, _, _ in m.blocks["walnut"]:
        assert min(abs(vertices[:, 2].min() - z - 0.08) for z in levels) < 1e-5
    a["detail"].update(habit="bush", heightM=0.9)
    other, t, heights = build(a)
    assert levels == heights and t["cropBushes"] and "walnut" not in other.blocks
    assert s["channelLengthM"] == t["channelLengthM"]
    for color in ["water", "sand", "burr"]:
        assert len(m.blocks[color]) == len(other.blocks[color])
        for before, after in zip(m.blocks[color], other.blocks[color]):
            np.testing.assert_array_equal(before[0], after[0])


@pytest.mark.parametrize(
    "bad",
    [
        {},
        dict(habit="cordon", heightM=0.7),
        dict(habit="climber", heightM=True),
        dict(habit="bush", heightM=10),
    ],
)
def test_growth_needs_valid_height(bad):
    with pytest.raises(Invalid):
        planting.validate(bad, "orchard")


def test_separate_decisions_for_scale_and_buildable_zones():
    obj = dict(quote="三户", homes=3, clusters=1, pattern="scattered")
    assert vernacular.settlement(dict(rural=obj), "只有三户人家") == obj
    assert vernacular.settlement(dict(rural=None), "城市") is None
    with pytest.raises(Invalid):
        vernacular.settlement(dict(rural=obj), "密集的城镇")
    p = dict(rural=obj, openAreas=[dict(name="种植区")], size=[180, 200, 30])
    d = dict(name="住宅组团", center=[48, 60], heightM=[5, 9], plot=1)
    assert plan.districts(dict(districts=[d]), p) == [d]
    with pytest.raises(Invalid):
        plan.districts(dict(districts=[dict(d, name="种植区")]), p)
    with pytest.raises(Invalid):
        plan.districts(dict(districts=[d]), {})


def station(side, n, width, depth):
    return dict(
        fixture="workbench",
        suite=["locker"],
        quantities=[n, 1],
        boundsM=[0, 0, width, depth],
        northDoor=False,
        opening="open",
        arrangement="paired",
        anchors=[["workbench", side]] * n,
        singleRow=["workbench"],
    )


@pytest.mark.parametrize(
    ("side", "n", "w", "h", "turn"),
    [("north", 4, 6.5, 7, 0), ("west", 5, 8, 7, 1), ("east", 3, 7, 9, -1)],
)
def test_wall_row_precedes_ancillary_furniture(side, n, w, h, turn):
    room = station(side, n, w, h)
    interior_design.fit_service(room)
    slots = interior_design.placements(room, 16)
    assert len(slots) == n + 1 and slots[-1][0] == "locker"
    assert {r[3] for r in slots[:n]} == {turn}
    assert not interior_design.line_misses(room, slots)
    assert room.get("shortTop", False) == (n == 5)
    assert room.get("compactBench", False) == (n > 3)


def test_row_cannot_consume_door_or_hide_alignment_failure():
    room = station("south", 3, 7, 7)
    assert not interior_design.fit_line(room)
    units = [
        dict(path="level1/room1/workbench" + str(i), centerM=pos)
        for i, pos in enumerate([(1, 1), (3, 1), (5, 1)])
    ]
    assert furniture_brief.in_line(units)
    moved = deepcopy(units)
    moved[-1]["centerM"] = (5, 3)
    assert not furniture_brief.in_line(moved)
    moved = deepcopy(units)
    moved[-1]["path"] = "level1/room2/workbench3"
    assert not furniture_brief.in_line(moved)
    row = dict(
        quote="三人并排",
        number="三",
        unit="people",
        level=1,
        room="",
        kit="workbench",
        singleRow=True,
    )
    assert occupancy.parse(dict(needs=[row]), row["quote"], 1, {"workbench"})[0][
        "singleRow"
    ]


def test_large_request_preserves_validated_prefix_and_original_rows():
    from wb import furnishing

    item = dict(kind="single", color="oak", side="free", count=13)
    rows = furnishing.expand([item])
    assert len(rows) == 13 and item["count"] == 13 and "count" not in rows[0]
    assert rows[1] is not rows[2]
    room = dict(id="level1/room1")
    furnishing.extend(room, rows)
    assert len(room["extras"]) == 13
    calls = []

    def build(subset):
        calls.append(len(subset))
        if len(subset) > 5:
            raise Invalid("空间不足")
        return tuple(v["kind"] for v in subset)

    assert furnishing.best_prefix(rows, 0, build) == (5, ("single",) * 5)
    assert len(calls) <= 4
    rows[6]["side"] = "north"
    assert furnishing.best_prefix(rows, 0, build, "north") is None
    assert furnishing.best_prefix(rows, 5, build) is None


@pytest.mark.parametrize("count", [33, -1, 0, True, 2.5])
def test_do_not_silently_truncate_invalid_multiplicity(count):
    from wb import furnishing

    with pytest.raises(Invalid):
        furnishing.expand([dict(kind="chair", color="oak", side="free", count=count)])


@pytest.mark.parametrize("north", [True, False])
def test_new_free_seats_reserve_aisle_without_redirecting_explicit_additions(north):
    from wb import furnishing

    room = dict(
        id="level1/room1",
        boundsM=[-3.25, 0, 3.25, 7],
        northDoor=north,
        placement="Interior-2",
    )
    row = dict(kind="chair", side="free", color="oak")
    furnishing.extend(room, [row] * 12)
    assert all(v["seatRows"] for v in room["extras"])
    points = list(furnishing.seat_candidates(room))
    assert len(points) >= 12 and len(set(points)) == len(points)
    assert all(0.6 < abs(x) - 0.28 and abs(x) + 0.28 < 3.25 for x, y in points)
    assert points[0][1] == pytest.approx(1.12 if north else 7 - 1.12)
    assert len({y for _, y in points[:12]}) == 3
    furnishing.extend(room, [dict(row, side="east")] * 3, "east")
    assert all("seatRows" not in v and v["wall"] for v in room["extras"][-3:])
    assert "seatRows" not in row


@pytest.mark.parametrize(
    ("text", "expected"), [("加三把椅子", "dark_oak"), ("增加三把同色椅子", "oak")]
)
def test_new_room_seat_tone_survives_restore(text, expected):
    from tests.test_furniture_brief import setup
    from wb import components, furnishing, interiors
    from wb.component_edit import preflight

    recipe = setup([])
    recipe["plan"]["floor"] = "oak"
    room = recipe["subdivision"]["level1"][0]
    furnishing.extend(room, [dict(kind="chair", side="free", color="oak")] * 3)
    interiors.contrast(room["extras"], "oak", text)
    c = components.restore(recipe)
    preflight(c)
    tops = [
        v[2] for k, v in zip(c.index.paths, c.cells) if "/extra" in k and v[1] == "top"
    ]
    assert tops == [expected] * 3
