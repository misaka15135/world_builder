"""Precinct approaches v1. ENU metres, static WIR-C2 path and support proof."""

import numpy as np
import pytest
import shapely as sh

from wb.game_map import ground
from wb.game_map.greenbelts import strips
from wb.game_map.network import Network
from wb.game_map.proof import CLEARANCE, TOLERANCE, Surface, sample
from wb.parametric.kit import Mesh, World
from wb.scene import SceneCheck


def precinct(
    water="river",
    setting="preindustrial",
    summit=True,
    side="center",
    w=600,
    d=600,
    width=8,
    block=76,
    layout="blocks",
    seed=39,
    viaduct=False,
):
    roles = ["zone1", "zone2", "zone3", "zone4"]
    plan = dict(
        theme="custom",
        layout=layout,
        setting=setting,
        water=water,
        size=[w, d],
        viaduct=viaduct,
        districts=[
            dict(role=r, name=r, siting=s)
            for r, s in zip(roles, ("southwest", "water", "northeast", side))
        ],
    )
    if summit:
        plan["summit"] = "zone4"
    site = dict(seed=seed, skew=1, wave=[-4, 4, -4, 4, -4, 4, -4], riseM=28)
    roads = dict(
        order=roles,
        avenueM=width,
        blockM=block,
        turn=0.95,
        loopName="环路",
        cutName="捷径",
        mode="drive",
        returnToStart=True,
        crossWater=[["zone1", "zone2"]] if water == "river" else [],
    )
    zones = dict(
        zone4=dict(precinct=dict(sizeM=[min(126, w * 0.30), min(144, d * 0.24)]))
    )
    return Network(plan, site, roads, zones)


def test_precinct_entry_and_crest():
    n = precinct()
    x, y = n.nodes[n.roles["zone4"]]
    a, b, c, f = n.precincts["zone4"]
    assert n.reserved.disjoint(sh.box(a, b, c, f))
    assert x == pytest.approx((a + c) / 2) and y + n.width / 2 < b
    assert n.height(y) == n.height(b) == n.height(f) > n.height(n.d)
    assert n.height(y) > n.height(0) + 17
    assert n.levels[1] >= n.water.bounds[3] + 13.99
    assert n.podium > 4 and n.ramp[2] < b
    assert n.precinct_clearance.contains(sh.Point(a - 1, b + 1))
    assert any(e["kind"] == "alley" for e in n.edges)
    assert any(len(n.graph[k]) == 3 for k in n.nodes if k not in n.ring)
    assert n.slope_band(b, f) == 0
    assert n.slope_band(n.levels[1] - 1, n.levels[1] + 1) == -1
    assert n.slope_band(n.levels[3] + 2, n.d) == 3
    assert n.nodes[n.roles["zone1"]][0] < n.w / 2
    assert n.nodes[n.roles["zone1"]][1] < n.river_y * n.d < n.nodes[n.roles["zone2"]][1]
    assert n.nodes[n.roles["zone3"]][0] > n.w / 2
    assert n.nodes[n.roles["zone3"]][1] > n.d / 2


def test_large_winding_itinerary_keeps_stops_and_sampling_budget():
    n = precinct(water="dry", w=1600, d=1600, width=7, block=40)
    sides = (
        "northwest",
        "southeast",
        "northwest",
        "southeast",
        "northeast",
        "southwest",
    )
    districts = [
        dict(name=f"P{i}", role=f"zone{i}", siting=s) for i, s in enumerate(sides, 1)
    ]
    plan = dict(n.plan, districts=districts)
    spec = dict(n.spec, order=[d["role"] for d in districts])
    new = Network(plan, n.site, spec, dict(zone4=dict(precinct=dict(sizeM=[126, 144]))))
    path = np.asarray(next(r for r in new.routes if r["id"] == "walk")["pointsM"])
    assert len(path) <= 580
    for key in spec["order"]:
        xy = new.nodes[new.roles[key]]
        assert np.linalg.norm(path[:, :2] - xy, axis=1).min() < 0.001


def test_managed_green_belts_avoid_buildings_and_respect_barren_terrain():
    n = precinct(water="coast", setting="contemporary", summit=False, layout="campus")
    assert not list(strips(n, dict(ground="sand")))
    assert not list(strips(n, dict(ground="snow")))
    world = World("园林", [n.w, n.d, 270], "Campus-1")
    ground.build(
        world, n, dict(accent="teal", ground="turf", surface="paving", trail="paving")
    )
    assert n.planting_belts
    plot = sh.box(*n.precincts["zone4"])
    for line, width in n.planting_belts:
        assert line.disjoint(plot) and line.disjoint(n.reserved)
        assert width >= 2
    colors = set(world.catalog["terrace0"].blocks)
    assert {"turf", "sward", "paving"} <= colors


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        dict(
            water="coast",
            layout="campus",
            side="northwest",
            w=320,
            d=320,
            width=4,
            block=160,
        ),
        dict(
            water="dry",
            setting="contemporary",
            summit=False,
            side="south",
            width=20,
            viaduct=True,
        ),
    ],
)
def test_precinct_road_surfaces(kwargs):
    n = precinct(**kwargs)
    world = World("地形", [n.w, n.d, 270], "PrecinctRoads-1")
    ground.build(world, n, dict(accent="teal", surface="turf", trail="asphalt"))
    if n.historic:
        for mesh in world.catalog.values():
            assert not {
                "asphalt",
                "white",
                "honey",
                "work_light",
                "steel",
            }.intersection(mesh.blocks)
        if n.river:
            bridges = [m for k, m in world.catalog.items() if k.startswith("crossing")]
            assert len(bridges) == 3
            assert all({"stone", "limestone"} <= m.blocks.keys() for m in bridges)
    marker = Mesh()
    marker.box("stone", (1, n.d - 1, 128), (0.21, 0.21, 0.21))
    world.define("marker", marker)
    world.put("marker", [0, 0, 0], "world", kind="item_marker")
    scene = world.scene()
    SceneCheck().run(scene)
    xyz = {
        o["id"]: np.reshape(scene.assets[o["assetRef"]].mesh["positions"], (-1, 3))
        for o in scene.data["objects"]
        if o["assetRef"]
    }
    surface = Surface(scene, xyz)
    if n.ramp:
        x, foot, head, _ = n.ramp
        z = n.height(foot)
        track = np.array(
            [
                [x, foot, z],
                [x, head, z + n.podium],
                [x, n.precincts["zone4"][1] + 9, z + n.podium],
            ]
        )
        assert 0 < n.podium / (head - foot) < 0.175
        assert surface.support(sample(track, 0.9, None)).max() <= TOLERANCE
    for route in n.routes:
        path = np.array(route["pointsM"])
        width, height = CLEARANCE[route["mode"]]
        profile = (
            None if route["id"] == "high" else [[t, n.height(t)] for t in n.levels]
        )
        assert surface.support(sample(path, width, profile)).max() <= TOLERANCE
        assert surface.clear(path, width, height) is None
