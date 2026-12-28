"""CampusSite-1 proof. Static WIR-C2 positions, metres, right-handed ENU."""

import math

import pytest
import shapely as sh

from wb.composition import campus_paths, campus_site
from wb.parametric.kit import Mesh, World
from wb.scene import SceneCheck


def _model(**brief):
    p = dict(size=[158, 125, 18], aisle=[0, 0, 0])
    specs = {}
    positions = {}
    for key, size, x, y, yaw in [
        ("hall", [42, 16, 15], 79, 107, 0),
        ("west", [22, 15, 11], 26, 77, math.pi / 2),
        ("east", [32, 12, 10], 130, 94, -math.pi / 2),
        ("clinic", [24, 12, 7], 99, 34, math.pi),
        ("field", [50, 30, 1], 39, 27, 0),
        ("kiosk", [18, 18, 8], 79, 68, 0),
    ]:
        specs[key] = dict(
            size=size, features={"box" if key in ("field", "kiosk") else "building": 1}
        )
        positions[key] = [[x, y, 0, yaw]]
    guide = dict(main="hall", sports=["field"], **brief)
    w = World("综合园区", p["size"], "CampusSite-1")
    w.namespace = "compose"
    result = campus_site.add(w, p, dict(surface="tiles"), {}, specs, positions, guide)
    for key, row in positions.items():
        x, y, z, yaw = row[0]
        mesh = Mesh()
        size = specs[key]["size"]
        mesh.box("stone", (0, 0, size[-1] / 2), size)
        w.define(key, mesh)
        w.put(key, (x, y, z), "world", kind="item_" + key, yaw=yaw)
    scene = w.scene()
    SceneCheck().run(scene)
    shapes, fronts = campus_paths.footprints(specs, positions, guide)
    return result, fronts, shapes


def test_walks_reach_rotated_entrances_and_field_without_crossing_other_uses():
    result, fronts, boxes = _model(gateM=[79, 0])
    assert not result["missing"]
    assert result["gateM"] == [79, 0, 0]
    assert set(result["reached"]) == {f.ident for f in fronts}
    for front, path in zip(fronts, result["paths"]):
        assert path["pointsM"][0] == result["gateM"]
        assert path["pointsM"][-1][:2] == pytest.approx(front.door)
        way = sh.LineString([p[:2] for p in path["pointsM"]])
        assert all(not way.crosses(box) for box in boxes)
        for x in (79 - 4.95, 79 + 4.95):
            assert (
                way.distance(sh.box(x - 0.60, 0.81, x + 0.60, 3.69))
                > path["widthM"] / 2
            )
        assert path["lengthM"] == pytest.approx(way.length, abs=0.001)
    for kind in ("gate", "fence", "lamp", "bench", "oak", "scrub", "tree", "flowers"):
        assert result["counts"][kind] > 0


def test_choose_an_unobstructed_entrance_if_the_main_axis_is_blocked():
    result, fronts, boxes = _model()
    assert not result["missing"]
    assert result["gateM"][0] < 70 or result["gateM"][0] > 88
    assert result["paths"][0]["lengthM"] < 120


def test_network_and_scenery_can_be_omitted():
    result, _, _ = _model(boundary=False, green=False, network=False, furniture=False)
    assert result["counts"] == {}
    assert not result["paths"]


def test_landlocked_frontage_is_reported_instead_of_paving_through_the_wall():
    positions = {"main": [[40, 5, 0, 0]]}
    specs = {"main": dict(size=[20, 10, 8], features={"building": 1})}
    boxes, fronts = campus_paths.footprints(specs, positions, {})
    gate = campus_paths.entrance(80, 80, boxes[0], fronts, {})
    _, _, routes, missing = campus_paths.layout((80, 80, 8), boxes, fronts, gate)
    assert not routes and missing == ["item_main_0001"]


def test_a_fixed_gate_cannot_cross_an_obstacle_before_the_first_junction():
    positions = {"main": [[50, 60, 0, 0]]}
    specs = {"main": dict(size=[20, 20, 10], features={"building": 1})}
    boxes, fronts = campus_paths.footprints(specs, positions, {})
    boxes.append(sh.box(48, 0, 52, 1.1))
    _, _, routes, missing = campus_paths.layout((100, 80, 10), boxes, fronts, (50, 0))
    assert not routes and missing == ["item_main_0001"]


def test_shortcuts_weigh_the_entire_walk_from_the_gate():
    # A pitch separates a nearby intersection from the gate. Joining that
    # existing branch would take a visitor the long way around the pitch.
    gate = (10, 0)
    joins = [
        ((10, 8), [gate, (10, 8)]),
        ((88, 8), [gate, (10, 90), (88, 90), (88, 8)]),
    ]
    prefix, path = campus_paths._walk(
        (90, 8), joins, (100, 100), [sh.box(20, 15, 80, 85)], 1.52
    )
    assert prefix == [gate] and path[0] == (10, 8)
