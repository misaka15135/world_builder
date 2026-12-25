"""C2.53. Arrival-1 measured ground-floor space, ENU metres."""

from copy import deepcopy

import numpy as np
import pytest

from wb import (
    architecture,
    arrival,
    arrival_route,
    component_edit,
    components,
    geometry,
    interiors,
)
from wb.common import Invalid


def example():
    size = [22, 16, 7]
    plan = dict(
        levels=1,
        bays=5,
        sides=3,
        door=True,
        windows=True,
        wall="ivory",
        accent="teal",
        floor="oak",
        roofColor="slate",
        trim="classic",
        roof="parapet",
        stairs="east",
        rooms=["hall"],
    )
    spec = dict(
        level=1,
        north=[
            ["阅览", 3, "walnut", "paired", ["reading"], [1], "door"],
            ["会谈", 4, "teal", "axial", ["meeting"], [1], "door"],
        ],
        south=[["接待", 3, "oak", "perimeter", ["reception"], [1], "door"]],
    )
    rooms = interiors.divide(
        1,
        "首层",
        spec,
        interiors.space(size, "east", 1),
        dict(technology="modern", spaces=[]),
    )
    pockets = arrival.survey(size, plan, rooms)
    proposal = dict(
        portal="lantern",
        screen="grid",
        frame="oak",
        accent="cobalt",
        span=3,
        lites=4,
        runner="border",
        stations=[[1, "notice", "west"], [2, "bench", "north"], [3, "writing", "west"]],
        reason="入口导向、填表及等候",
    )
    return (
        dict(
            version=architecture.VERSION,
            sizeM=size,
            plan=plan,
            subdivision={"level1": rooms},
        ),
        pockets,
        proposal,
    )


def ready():
    recipe, pockets, spec = example()
    recipe["arrival"] = dict(arrival.check(spec, pockets, False, 5), setbackM=0.54)
    return recipe


def test_site_selection_uses_free_area_and_does_not_reuse_positions():
    recipe, pockets, spec = example()
    assert len(pockets) == 3 and all(x > 2 for _, x, y in pockets)
    rooms = recipe["subdivision"]["level1"]
    assert arrival.survey(recipe["sizeM"], recipe["plan"], rooms[:2]) == []
    assert not arrival.survey(recipe["sizeM"], recipe["plan"], rooms + [rooms[-1]])
    assert arrival.check({"omit": True}, pockets, False, 5) == {}
    for patch in [
        dict(stations=[[1, "bench", "east"], [1, "plant", "north"]]),
        dict(stations=[[4, "bench", "east"]]),
        dict(span=4),
        dict(lites=True),
        dict(accent="iron"),
        dict(portal="shed"),
    ]:
        with pytest.raises(Invalid):
            arrival.check(dict(spec, **patch), pockets, False, 5)
    with pytest.raises(Invalid):
        arrival.check(spec, pockets, True, 5)
    assert arrival.check(dict(spec, portal="timber"), pockets, True, 5)["traditional"]


@pytest.mark.parametrize("portal", ["band", "lantern", "timber"])
@pytest.mark.parametrize("screen", ["grid", "ribbon", "fins"])
def test_headroom_and_stationary_fixtures(portal, screen):
    recipe = ready()
    a = recipe["arrival"]
    a.update(portal=portal, screen=screen, traditional=portal == "timber")
    a["stations"] = [[1, "plant", "north"], [2, "folio", "east"], [3, "bench", "west"]]
    c = components.restore(recipe)
    boxes = component_edit.preflight(c)
    assert len(boxes) == len(c.cells)
    assert c.counts["waitingPlaces"] == 3 and c.counts["roomPlates"] == 3
    assert c.counts["fanlights"] == (5 if portal == "lantern" else 0)
    axis = np.array([[-0.7, -8, 0.18], [0.7, -1.4, 2.26]])
    for lo, hi in boxes.values():
        assert not np.all((lo < axis[1]) & (hi > axis[0]))
    if portal == "timber":
        assert not any(
            v[2] in ("work_light", "opal")
            for v in c.cells
            if v[1] in ("guideLine", "noticeFace")
        )


def test_station_leaf_patch_does_not_modify_neighbouring_fittings():
    recipe = ready()
    c = components.restore(recipe)
    path = "level1/foyer/station2/seatPad1"
    assert path in c.index.paths
    changed = deepcopy(recipe)
    component_edit.apply(changed, path, dict(color="wine"))
    rebuilt = components.restore(changed)
    component_edit.preflight(rebuilt)
    assert components.difference(c, rebuilt) == [path]
    changed["arrival"]["pockets"][0][1] += 1
    with pytest.raises(Invalid):
        components.restore(changed)


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_blender_rebuild_and_bind():
    recipe = ready()
    c = components.restore(recipe)
    asset, _, evidence = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    assert not evidence["blocked"] and not evidence["overlaps"]
    assert evidence["arrival"]["stations"] == 3
    assert len(
        components.binding(components.restore(recipe), asset.mesh)["spans"]
    ) == len(c.cells)


def test_room_and_fixture_with_same_name_require_explicit_dual_use():
    req = [dict(noun="前台", level=1, kit="reception")]
    spaces = [dict(name="前台", level=1, separate=True)]
    room = dict(name="前台", fixture="desk", suite=["reception"], opening="door")
    interiors.check_room_names([room], req, spaces=spaces, level=1)
    for proposal, floor, brief in [
        (room, 1, []),
        (room, 2, spaces),
        (dict(room, opening="open"), 1, spaces),
        (dict(room, suite=[]), 1, spaces),
    ]:
        with pytest.raises(Invalid):
            interiors.check_room_names([proposal], req, spaces=brief, level=floor)


@pytest.mark.parametrize("ceiling", ["boxes", "bars", "none"])
def test_route_is_tied_to_built_rooms_and_surveyed_slots(ceiling):
    recipe = ready()
    r = recipe["arrival"]
    rooms = recipe["subdivision"]["level1"]
    walls = arrival_route.wall_sites(rooms, -6.52)
    assert len(walls) >= 2
    spec = dict(
        destination=1,
        wall=1,
        ceiling=ceiling,
        edge="gallery",
        panels=[
            ["......", "...aa.", "...aa.", ".bbaa.", ".bbbb.", "......"],
            ["......", "..c...", ".ccc..", "..a...", "..a...", "......"],
        ],
        turns=[[1, "south"]],
        reason="标出阅览室",
    )
    panels = spec.pop("panels")
    for patch in [
        dict(destination=4),
        dict(wall=0),
        dict(turns=[[4, "south"]]),
        dict(turns=[[1, "west"], [1, "north"]]),
    ]:
        with pytest.raises(Invalid):
            arrival_route.check(dict(spec, **patch), walls, rooms, r)
    for i in range(len(walls)):
        r["route"] = arrival_route.check(dict(spec, wall=i + 1), walls, rooms, r)
        r["route"]["panels"] = panels
        c = components.restore(recipe)
        component_edit.preflight(c)
        assert c.counts["floorMaps"] == 1
        assert sum(v[1] == "mapRoom" for v in c.cells) == len(rooms)
    r["route"]["rooms"].reverse()
    with pytest.raises(Invalid):
        components.restore(recipe)


def test_gallery_requires_unique_two_colour_art_at_each_position():
    a = ["......", "...aa.", "...aa.", ".bbaa.", ".bbbb.", "......"]
    arrival_route.artwork([a], 1)
    assert arrival_route.decode_panels(
        {"panels": ["000000/000110/000110/022110/022220/000000"]}, 1
    ) == [a]
    for panels, n in [
        ([a, a], 2),
        ([a], 0),
        ([a[:-1]], 1),
        ([["......"] * 6], 1),
        ([[".xyz.."] * 6], 1),
    ]:
        with pytest.raises(Invalid):
            arrival_route.artwork(panels, n)


def test_arrival_camera_uses_manifest_target_for_isolation():
    from types import SimpleNamespace
    from unittest.mock import patch

    from tools import lit_views

    doc = dict(contentHash="ref", units="m", axes="ENU")
    m = dict(tool="ArrivalViews-1", sourceHash="ref", target="service", views={})
    for k in ["passage", "street"]:
        m["views"][k] = dict(
            isolated=k == "passage", eyeM=[0, 0, 1.65], aimM=[0, 1, 1.65], hfovDeg=90
        )
    scene = SimpleNamespace(
        data=dict(
            materials=[], objects=[dict(id="service", assetRef="mesh", geometry={})]
        ),
        assets={
            "mesh": SimpleNamespace(
                mesh=dict(positions=[0, 0, 0], indices=[], parts=[])
            )
        },
    )
    with patch.object(lit_views, "world", return_value={"service": np.eye(4)}):
        job = lit_views.prepare(doc, scene, m, ["passage", "street"])
        assert [v["only"] for v in job["settings"]["views"]] == ["service", None]
        with pytest.raises(Invalid):
            lit_views.prepare(doc, scene, dict(m, target="unknown"), ["passage"])
