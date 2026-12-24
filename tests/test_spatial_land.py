"""C2.26. Local ENU metres, no network or external assets."""

from types import SimpleNamespace

import numpy as np
import pytest
import shapely as sh

from wb import open_land, room_relations
from wb.common import Invalid
from wb.intent import decide
from wb.interior_design import accessible, placements
from wb.interiors import check_room_names
from wb.parametric.kit import World
from wb.scene import SceneCheck


def area(use, zone="free", share=1):
    return dict(
        name=use,
        use=use,
        zone=zone,
        share=share,
        detail=dict(trees="pine", density=0.6, rocks=0.24, rows=6, path=True),
    )


def test_landscape_scope_does_not_turn_into_housing():
    args = dict(
        scope="landscape",
        network="forbidden",
        interior=False,
        links=[],
        special="none",
        quote="",
    )
    assert decide(args, "无房屋的山谷")["route"] == "landscape"
    with pytest.raises(Invalid):
        decide(dict(args, interior=True), "无房屋的山谷")
    with pytest.raises(Invalid):
        open_land.check_areas(
            [dict(area("park", share=0.2), quote="中央公园")], "只有居民区"
        )


@pytest.mark.parametrize("axis", ["x", "y"])
def test_stream_is_horizontal_winding_and_seeded(axis):
    p = dict(size=[155, 180, 80], axis=axis, form="valley", water="stream")
    shape = dict(width=0.085, bend=0.32, rise=0.72)

    def generate(seed):
        mesh, report = open_land.landscape(p, shape, [area("meadow")], seed)
        water = np.concatenate([row[0] for row in mesh.blocks["water"]])
        assert report["waterCells"] == 48 and report["reliefM"] > 30
        assert report["roads"] == report["buildings"] == 0
        assert set(water[:, 2]) == {0, 0.32}
        assert np.ptp(water[:, int(axis == "x")]) > 25
        return water

    np.testing.assert_array_equal(generate(7), generate(7))
    assert not np.array_equal(generate(7), generate(9))


@pytest.mark.parametrize("use", ["park", "wild", "paddy", "crop", "rock"])
def test_district_solids_stay_inside_reserved_land(use):
    w = World("用地", [90, 66, 8], "室外")
    m, receipt = open_land.district(area(use), 55, 90, 66)
    w.define("open", m)
    w.put("open", [45, 33, 0], "world", kind="item_land")
    SceneCheck().run(w.scene())
    if use == "park":
        assert receipt["pathSpanM"] == 66 and receipt["crossings"] == 2
    if use == "paddy":
        assert receipt["fields"] == 8 and receipt["channelLengthM"] > 90
    if use == "crop":
        assert "water" not in m.blocks


def test_open_land_precedes_parcels_and_excludes_landmarks():
    size = [420, 360, 18]
    areas = [area("paddy", "west", 0.35), area("wild", "north", 0.17)]
    space = sh.box(0, 0, *size[:2]).difference(sh.box(180, 120, 245, 195))
    banks, free = open_land.blocks(space, dict(size=size, openAreas=areas))
    a, b = map(lambda bounds: sh.box(*bounds), banks)
    assert all(space.covers(x) and not x.intersects(free) for x in (a, b))
    assert a.centroid.x < 210 and b.centroid.y > 180 and a.disjoint(b)
    lots = [(i * 35, j * 30, 26, 23, 0) for i in range(1, 12) for j in range(1, 12)]
    result = open_land.reserve(lots, size, areas)
    assert set(result.values()) == {0, 1} and len(result) < len(lots)


@pytest.mark.parametrize("north", [True, False])
def test_relative_search_preserves_access_and_locked_wall(north):
    bounds = (0, 0, 10, 9)
    rows = (("locker", 8.75, 4.5, -1), ("desk", 1.5, 4, 0))
    anchors = (("locker", "east"),)
    links = (("desk", "near", "locker", "相邻"),)
    solved = room_relations.solve(bounds, north, "axial", rows, anchors, links)
    assert solved[0] == rows[0] and len(solved) == 2
    actual = [
        room_relations.footprint((k, x, 9 - y if north else y, t))
        for k, x, y, t in solved
    ]
    assert accessible(10, 9, actual)
    assert room_relations.measure("near", *actual)[0]


def test_furniture_relations_follow_realized_groups():
    room = dict(
        name="教室",
        id="level1/room1",
        boundsM=[0, 0, 9, 10],
        northDoor=False,
        arrangement="axial",
        fixture="stage",
        suite=["reading"],
        relations=[["stage", "face", "reading", "朝向"]],
    )
    rows = placements(room, 16)

    def physical(k, x, y, t):
        (l, f, r, u), _, _ = room_relations.footprint((k, x, y, t))
        return dict(
            path=room["id"] + "/" + k + "1",
            gaps=dict(west=l, east=9 - r, north=10 - u, south=f),
        )

    built = [physical(*r) for r in rows]
    c = SimpleNamespace(subdivision={"level1": [room]}, repeat_limits={})
    assert room_relations.audit(c, built)[0]["passed"]
    assert not room_relations.audit(c, built[:1])[0]["passed"]
    with pytest.raises(Invalid):
        check_room_names([dict(name="柜子")], [dict(noun="柜子")])
