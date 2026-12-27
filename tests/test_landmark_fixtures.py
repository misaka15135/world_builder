"""Venue-2. Measured commercial and assembly fixtures in room-local ENU metres."""

from copy import deepcopy
from itertools import combinations

import pytest

from tests.test_architecture import BASE
from wb import (
    components,
    furniture_brief,
    interior_design,
    interiors,
    occupancy,
    room_relations,
)
from wb.architecture import realize
from wb.component_edit import preflight
from wb.geometry import BlenderBuilder, detect


def recipe(*groups, size=(31, 22, 5.8)):
    spec = dict(level=1, north=[], south=[])
    for i, group in enumerate(groups):
        spec["north"].append(
            [
                "大厅" + str(i + 1),
                5,
                "wine" if "cinemaScreen" in group else "oak",
                "paired",
                list(group),
                list(group.values()),
                "wide",
            ]
        )
    rooms = interiors.divide(
        1, "商业空间", spec, interiors.space(size, "east", 1), dict(technology="modern")
    )
    return dict(
        plan=dict(BASE, levels=1, roof="flat", rooms=["hall"]),
        sizeM=list(size),
        subdivision=dict(level1=rooms),
    )


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("kind,amount", [("audienceRow", 60), ("audienceBank", 120)])
def test_auditorium_gazes_and_places(reverse, kind, amount):
    r = recipe({kind: 15, "cinemaScreen": 1})
    room = r["subdivision"]["level1"][0]
    room["northDoor"] = reverse
    room["relations"] = [[kind, "face", "cinemaScreen", "朝向银幕"]]
    rows = interiors.groups(room, 16)
    focus = rows[0]
    assert len(rows) == 16 and focus[0] == "cinemaScreen"
    for k, x, y, turn in rows[1:]:
        assert k == kind and turn == 2
        assert abs(x - focus[1]) >= 0.899 + interior_design.SIZES[k][0] / 2
        assert (y > focus[2]) == reverse
    # Mirrored rows use the same solver, while the actual floor retains its
    # exterior door on the south side.
    if reverse:
        return
    c = components.restore(r)
    preflight(c)
    units = list(furniture_brief.units(c))
    need = dict(unit="people", kit=kind, amount=amount, level=1, room="大厅1")
    assert occupancy.audit(c, [need], units)[0]["actual"] == amount
    assert room_relations.audit(c, units)[0]["passed"]


def test_full_grocery_aisles_reachable_from_both_sides():
    room = dict(
        boundsM=[-20, -15, 20, 15],
        arrangement="paired",
        northDoor=False,
        fixture="retailAisle",
        suite=["checkout"],
        quantities=[14, 2],
    )
    rows = interior_design.placements(room, 16)
    footprints = [
        room_relations.footprint((k, x + 20, y + 15, t)) for k, x, y, t in rows
    ]
    racks = [rect for rect, kind, turn in footprints if kind == "retailAisle"]
    assert len(rows) == 16 and len(racks) == 14
    assert max(r[2] for r in racks) - min(r[0] for r in racks) >= 28
    assert max(r[3] for r in racks) - min(r[1] for r in racks) >= 21
    assert interior_design.accessible(40, 30, footprints)
    assert not interior_design.accessible(
        40, 30, [((2, 28.8, 10.04, 29.90), "retailAisle", 0)]
    )


def test_projection_adapts_to_clear_height_without_crossing_row():
    widths = []
    for height in (3.38, 5.78):
        r = recipe(dict(cinemaScreen=1, audienceBank=10), size=(24, 19, height))
        c = components.restore(r)
        preflight(c)
        screen = next(v for v in c.cells if v[1] == "projectionScreen")
        assert screen[6] / screen[8] == pytest.approx(2.35, abs=1e-5)
        widths.append(screen[6])
    assert widths[0] < 5 < 8 < widths[1]
    assert occupancy.count("一百二十") == 120
    assert occupancy.count("一百零四") == 104


def test_pool_hall_reserves_cue_strokes_in_both_axes():
    r = recipe(dict(billiardTable=12, waitingBench=2))
    c = components.restore(r)
    boxes = preflight(c)
    units = list(furniture_brief.units(c))
    need = dict(unit="people", kit="billiardTable", amount=24, level=1, room="大厅1")
    assert occupancy.audit(c, [need], units)[0]["passed"]
    bounds = r["subdivision"]["level1"][0]["boundsM"]
    areas = []
    for u in units:
        if u["kit"] not in ("billiardTable", "waitingBench"):
            continue
        pieces = [boxes[c.index.paths[i]] for i in c.index.members(u["path"])]
        l, f = [min(p[0][i] for p in pieces) for i in (0, 1)]
        right, back = [max(p[1][i] for p in pieces) for i in (0, 1)]
        if u["kit"] == "billiardTable":
            assert sorted((right - l, back - f)) == pytest.approx(
                [1.55, 2.82], abs=1e-5
            )
            l, f, right, back = l - 1.4, f - 1.4, right + 1.4, back + 1.4
        assert bounds[0] < l < right < bounds[2] and bounds[1] < f < back < bounds[3]
        areas.append((l, f, right, back))
    assert all(
        room_relations.clear(rect, [other]) for rect, other in combinations(areas, 2)
    )


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_new_public_kits_bind_to_native_solids():
    r = recipe(
        dict(cinemaScreen=1, audienceBank=4),
        dict(billiardTable=1, garmentRail=1, boutiqueDisplay=1),
        dict(retailAisle=1, merchandiseRack=1, foodCounter=1, boothDining=1),
        size=(47, 20, 5.8),
    )
    c = components.restore(r)
    preflight(c)
    assert c.cells == components.restore(deepcopy(r)).cells
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert not report["blocked"] and not report["overlaps"]
    evidence = report["interiorLevels"]["level1"]
    assert len(evidence["groups"]) == 9 and all(
        not s["missing"] for s in evidence["spaces"]
    )
    tree = components.binding(c, asset.mesh)
    components.validate(tree, len(asset.mesh["indices"]))
    units = list(furniture_brief.units(c))
    need = dict(unit="people", kit="boothDining", amount=4, level=1, room="大厅3")
    assert occupancy.audit(c, [need], units)[0]["passed"]
