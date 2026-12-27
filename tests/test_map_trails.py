"""MapTrails-1. Measured roadside clearance in WIR ENU metres."""

import math

import numpy as np
import pytest
import shapely as sh

from tests.test_map_props import _connected_to_ground
from tests.test_map_ridges import valley
from wb.game_map.ridges import build
from wb.game_map.trails import _MODELS, _prototype, decorate
from wb.geometry import validate_mesh
from wb.parametric.kit import COLORS
from wb.scene import solids


@pytest.mark.parametrize("kind", list(_MODELS))
def test_trail_kit_geometry(kind):
    m, size = _prototype(kind)
    asset, colors = m.pack("stop")
    assert set(colors) <= COLORS.keys()
    assert len(asset.mesh["indices"]) <= 3000
    xyz = validate_mesh(asset.mesh, len(colors))
    assert solids(asset.mesh, xyz)
    assert np.min(xyz[:, 2]) == 0
    np.testing.assert_allclose(np.ptp(xyz, axis=0), size, atol=2e-6)
    _connected_to_ground(m)


def test_stops_follow_existing_routes_and_mines():
    f = valley([1000, 1000], "river", 39)
    build(f)
    old = set(f.units)
    decorate(f)
    added = set(f.units) - old
    assert set(_MODELS) <= {f.units[k]["type"] for k in added}
    all_ids = list(f.units)
    tree = sh.STRtree([sh.box(*f.units[k]["bounds"]) for k in all_ids])
    for k in added:
        p = f.units[k]
        box = sh.box(*p["bounds"])
        assert not f.net.reserved.intersects(box)
        assert not any(path.intersects(box) for path in f.paths)
        assert [all_ids[i] for i in tree.query(box)] == [k]
        if p["type"] in _MODELS:
            assert f.net.roadbed.distance(box) < 30
        if p["type"] == "railCart":
            assert math.dist(f.centres["mine"], p["center"][:2]) < 200


def test_omit_frontier_details_on_other_themes():
    f = valley([420, 420], "dry", 187)
    f.plan["theme"] = "custom"
    old = set(f.units)
    decorate(f)
    assert set(f.units) == old
