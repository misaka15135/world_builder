"""MapGround-1. WIR surface and crossing checks, right-handed ENU metres."""

import numpy as np
import pytest
import shapely as sh

from wb.common import vector
from wb.game_map import ground, network
from wb.game_map.proof import CLEARANCE, TOLERANCE, Surface, sample
from wb.parametric.kit import Mesh, World
from wb.scene import SceneCheck


def _network(theme, water, w, d, avenue, block):
    wild = theme == "frontier"
    roles = ("town", "mine", "ranch") if wild else ("station", "market", "core")
    plan = dict(
        theme=theme,
        water=water,
        size=[w, d],
        viaduct=not wild,
        districts=[dict(name=k, role=k) for k in roles],
    )
    site = dict(
        seed=39, skew=1, wave=[-1, 2, -3, 1, 3.5, -2, 3], riseM=21 if wild else 7
    )
    roads = dict(
        order=roles,
        avenueM=avenue,
        blockM=block,
        turn=0.8,
        loopName="环路",
        cutName="捷径",
    )
    return network.Network(plan, site, roads)


def _ground_surface(world):
    # The proof sampler also consumes an obstacle tree. A fixed marker on the
    # unoccupied north edge supplies its sole entry in this terrain-only scene.
    marker = Mesh()
    marker.box("stone", (1, world.size[1] - 1, 24), (0.21, 0.21, 0.21))
    world.define("marker", marker)
    world.put("marker", [0, 0, 0], "world", kind="item_marker")
    value = world.scene()
    SceneCheck().run(value)
    xyz = {
        o["id"]: np.reshape(value.assets[o["assetRef"]].mesh["positions"], (-1, 3))
        for o in value.data["objects"]
        if o["assetRef"]
    }
    return Surface(value, xyz)


def _assert_access(surface, route, net):
    track = np.asarray(route["pointsM"], dtype=float)
    width, height = CLEARANCE[route["mode"]]
    profile = (
        None if route["id"] == "high" else [[t, net.height(t)] for t in net.levels]
    )
    points = sample(track, width, profile)
    assert surface.support(points).max() <= TOLERANCE
    assert surface.clear(track, width, height) is None


@pytest.mark.parametrize(
    "water,w,d,block",
    [
        ("dry", 320, 320, 68),
        ("coast", 600, 600, 104),
        ("river", 1600, 1600, 128),
        ("dry", 567.1234567, 435.67, 108),
    ],
)
def test_viaduct_cut_planes_and_route(water, w, d, block):
    net = _network("neon", water, w, d, 20, block)
    fly = net.fly
    assert fly["line"].length == w
    row = next(r for r in net.road_rows if r["kind"] == "viaduct")
    assert all(vector(pt) for pt in row["pointsM"])
    assert row["pointsM"] == [[0, fly["y"], fly["z"]], [w, fly["y"], fly["z"]]]
    world = World("地表", [w, d, 270], "MapGround-1")
    ground.overpass(world, net, "world", "neon_cyan")
    mesh = world.catalog["fly"]
    ranges = []
    for blocks in mesh.blocks.values():
        for xyz, _, _ in blocks:
            lo, hi = xyz.min(0), xyz.max(0)
            assert lo[0] >= 0 and hi[0] <= w + 1e-6
            assert fly["y"] - 6 <= lo[1] + 1e-6 and hi[1] <= fly["y"] + 6 + 1e-6
            if lo[2] == net.base:
                assert sh.box(*lo[:2], *hi[:2]).disjoint(net.roadbed)
                ranges.append((lo[0] + hi[0]) / 2)
    spans = np.sort(ranges)
    assert spans[0] < 4 and w - spans[-1] < 4 and np.diff(spans).max() < 45
    for material in ("asphalt", "iron", "neon_cyan", "white"):
        full = [
            xyz for xyz, _, _ in mesh.blocks[material] if np.ptp(xyz[:, 0]) >= w - 1e-6
        ]
        assert len(full) == (1 if material == "asphalt" else 2)
    route = next(r for r in net.routes if r["id"] == "high")
    assert abs(route["lengthM"] - w) < 0.01
    _assert_access(_ground_surface(world), route, net)


@pytest.mark.parametrize("theme,width", [("neon", 12), ("frontier", 5)])
def test_stream_crossings_are_supported_and_clear(theme, width):
    net = _network(theme, "river", 355, 344, width, 112)
    world = World("地表", [net.w, net.d, 270], "MapGround-1")
    ground.build(
        world, net, dict(accent="neon_cyan", surface="sand" if net.wild else "slate")
    )
    bridges = [m for key, m in world.catalog.items() if key.startswith("crossing")]
    assert len(bridges) == (2 if net.wild else 3)
    for mesh in bridges:
        xyz = np.vstack([p for blocks in mesh.blocks.values() for p, _, _ in blocks])
        assert xyz[:, 2].min() == net.water_z
        assert xyz[:, 2].max() >= net.base + 1.2
    if not net.wild:
        for i in range(3):
            blocks = world.catalog["terrace" + str(i)].blocks
            assert "honey" in blocks and "white" in blocks
    surface = _ground_surface(world)
    for route in net.routes:
        _assert_access(surface, route, net)
