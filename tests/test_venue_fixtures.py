"""Venue-1. Check measured kit geometry, replay and WIR component ownership."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_architecture import BASE
from wb import (
    components,
    furniture_brief,
    interior_design,
    interiors,
    occupancy,
    venue_fixtures,
)
from wb.architecture import realize
from wb.component_edit import preflight
from wb.geometry import BlenderBuilder, detect
from wb.parametric.kit import COLORS, surface


@pytest.mark.parametrize("kind", venue_fixtures.KITS)
def test_built_envelope_and_contacts(kind):
    w, d = interior_design.SIZES[kind]
    cells = []
    venue_fixtures.furnish(lambda *v: cells.append(v), kind, "walnut")
    assert 6 < len(cells) <= 56
    for tool, mat, *_ in cells:
        assert tool in components.NAMES
        if tool == "glazing":
            assert mat == "display_glass" and 0 < surface(mat)["baseColor"][3] < 1
        else:
            assert mat in COLORS
        assert tool not in components.STAIRS
    boxes = np.array([v[2:] for v in cells])
    low = boxes[:, :3] - boxes[:, 3:] * [0.5, 0.5, 0]
    high = low + boxes[:, 3:]
    assert (low >= [-w / 2, -d / 2, 0]).all()
    assert (high <= [w / 2, d / 2, 2.25]).all()
    # Every solid must reach a floor contact through nonzero shared faces.
    shared = np.minimum(high, high[:, None]) - np.maximum(low, low[:, None])
    assert np.array_equal((shared > 1e-6).all(axis=-1), np.eye(len(cells)))
    contacts = (shared >= -1e-6).all(axis=-1) & ((shared > 1e-6).sum(axis=-1) >= 2)
    supported = low[:, 2] == 0
    while not supported.all():
        additional = contacts[supported].any(axis=0)
        if np.array_equal(additional, supported):
            pytest.fail(str([cells[i] for i in np.flatnonzero(~supported)]))
        supported = additional


def bath_recipe():
    size = [18, 16, 4.5]
    spec = dict(
        level=1,
        north=[
            ["温水池", 6, "limestone", "axial", ["bathPool"]],
            ["冷浴", 4, "slate", "axial", ["plungePool"]],
            ["蒸浴", 3, "walnut", "perimeter", ["steamBench"]],
        ],
        south=[
            ["更衣", 4, "oak", "perimeter", ["changingBench"], [2], "door"],
            ["冲洗", 4, "marble", "perimeter", ["rinseStation"]],
        ],
    )
    rooms = interiors.divide(
        1,
        "城邦公共浴场",
        spec,
        interiors.space(size, "east", 1),
        dict(technology="traditional"),
    )
    return dict(
        plan=dict(BASE, levels=1, roof="flat", rooms=["hall"]),
        sizeM=size,
        subdivision=dict(level1=rooms),
    )


def test_baths_have_accessible_fittings_and_editable_pool():
    recipe = bath_recipe()
    c = components.restore(recipe)
    preflight(c)
    assert c.cells == components.restore(deepcopy(recipe)).cells
    report = interiors.audit(c)["level1"]
    assert not any(room["missing"] for room in report["spaces"])
    assert report["groups"] == dict(
        bathPool=1, plungePool=1, changingBench=2, steamBench=1, rinseStation=1
    )
    path = "level1/room1/bathPool1"
    parts = [c.cells[i][1] for i in c.index.members(path)]
    assert {"waterSurface", "poolRim", "poolRail", "waterJet"} <= set(parts)
    assert parts.count("poolStep") == parts.count("submergedStep") == 3
    assert c.index.nodes[path]["name"].startswith("公共浴池")


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_native_pool_mesh_ownership():
    c = components.restore(bath_recipe())
    asset, _, report = realize(c, BlenderBuilder(detect()), lambda: True)
    assert not report["blocked"] and not report["overlaps"]
    tree = components.binding(c, asset.mesh)
    components.validate(tree, len(asset.mesh["indices"]))
    assert "level1/room1/bathPool1/waterSurface1" in tree["spans"]


def test_gallery_store_and_prayer_space():
    recipe = bath_recipe()
    spec = dict(
        level=1,
        north=[
            ["展陈厅", 4, "walnut", "axial", ["displayCase"], [2]],
            ["仓库", 3, "steel", "perimeter", ["storageRack"], [2]],
            ["礼拜室", 4, "wine", "axial", ["prayerRug"], [2]],
        ],
        south=[],
    )
    recipe["subdivision"]["level1"] = interiors.divide(
        1,
        "公共设施",
        spec,
        interiors.space(recipe["sizeM"], "east", 1),
        dict(technology="traditional"),
    )
    c = components.restore(recipe)
    preflight(c)
    report = interiors.audit(c)["level1"]
    assert report["groups"] == dict(displayCase=2, storageRack=2, prayerRug=2)
    assert sum(v[2] == "display_glass" for v in c.cells) == 10
    assert sum(v[1] == "stockCrate" for v in c.cells) == 18
    assert sum(v[1] == "rugField" for v in c.cells) == 2
    assert c.cells == components.restore(deepcopy(recipe)).cells
    if detect():
        mesh = realize(c, BlenderBuilder(detect()), lambda: True)[0].mesh
        tree = components.binding(c, mesh)
        components.validate(tree, len(mesh["indices"]))
        assert "level1/room1/displayCase1/glazing1" in tree["spans"]


@pytest.mark.parametrize("north", [True, False])
@pytest.mark.parametrize(
    "focus,seat", [("stage", "audienceRow"), ("shrine", "pew"), ("chalkboard", "desk")]
)
def test_focal_room_banks_with_central_passage(focus, seat, north):
    room = dict(
        fixture=seat,
        suite=[focus],
        quantities=[8, 1],
        northDoor=north,
        boundsM=[1, -5, 15, 8],
        arrangement="paired",
        relations=[[seat, "near", focus, ""]],
    )
    rows = interior_design.placements(room, 16)
    assert len(rows) == 9
    assert rows[0][0] == focus and rows[0][1] == 8 and rows[0][3] == 0
    assert all(k == seat and turn == 2 for k, _, _, turn in rows[1:])
    for k, x, y, turn in rows[1:]:
        assert abs(x - 8) - interior_design.SIZES[k][0] / 2 >= 0.899
        assert (y > rows[0][2]) == north
    assert len(interior_design.placements(room, 4)) <= 4
    explicit = dict(room, anchors=[[focus, "west"]])
    assert (
        next(t for k, _, _, t in interior_design.placements(explicit, 16) if k == focus)
        == 1
    )


@pytest.mark.parametrize(
    "kit,count",
    [
        ("pew", 3),
        ("waitingBench", 3),
        ("audienceRow", 4),
        ("examBed", 1),
        ("changingBench", 3),
        ("rinseStation", 2),
    ],
)
def test_places_in_realized_venue(kit, count):
    recipe = bath_recipe()
    rooms = interiors.divide(
        1,
        "活动空间",
        dict(level=1, north=[[kit, 1, "oak", "axial", [kit], [2]]], south=[]),
        interiors.space(recipe["sizeM"], "east", 1),
        dict(technology="traditional"),
    )
    recipe["subdivision"]["level1"] = rooms
    c = components.restore(recipe)
    preflight(c)
    needs = [dict(unit="people", level=1, kit=kit, amount=count * 2, room=kit)]
    checks = occupancy.audit(c, needs, list(furniture_brief.units(c)))
    assert checks[0]["passed"] and checks[0]["actual"] == count * 2
