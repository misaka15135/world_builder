"""District-1. Offline geometry, visual feedback and preservation tests."""

import numpy as np
import shapely as sh

from tests.test_relief import DS, LAND, PLAN, ROAD
from wb.tasks import Scheduler
from wb.urban import density, highland, observer, quality, relief, terraces

INTENT = "高密度山城，双岸公园，三层复杂立交"


def test_infill_and_interchange():
    raw = relief.solve(PLAN, LAND, ROAD, INTENT)
    net, g, fixed, lots = relief.allot(PLAN, DS, raw)
    assert net["districtVersion"] == "District-1"
    assert net["parkM"] >= 10
    assert g["levels"] == 3 and 4 <= len(net["ramps"]) <= 6
    assert g["ramps"] == len(net["ramps"])
    footprints = [
        sh.Polygon(terraces.pad(x, y, yaw, w - 0.01, d - 0.01))
        for (x, y, w, d, _), yaw in zip(lots, net["bearingRad"])
    ]
    union = sh.union_all(footprints)
    assert raw[2].buffer(0.001).covers(union)
    assert union.distance(raw[3]) >= net["parkM"] - 0.05
    assert abs(sum(f.area for f in footprints) - union.area) < 0.001
    assert union.area > raw[2].area * 0.75
    assert len(set(round(w, 1) for _, _, w, _, _ in lots)) > len(lots) / 3
    src = dict(plan=PLAN, relief=net, graph=g, districts=DS, seed=99, roads=ROAD)
    r = Scheduler(None, {})
    adj = dict(fill=1.1)
    changed, placed, plots, _ = density.revise(
        r,
        src,
        INTENT,
        dict(coverage=0.3, minVisibility=0.47),
        adj,
        dict(urban=dict(pitch=1.2, park=18, clearance=0.4)),
        1,
        lots,
    )
    assert plots != lots and net["division"]["seed"] == 0
    assert (
        changed["relief"]["division"]["seed"] == 100
        and changed["relief"]["parkM"] == 18
    )
    assert adj["sight"] > 0.9 and placed[0][0] == fixed[0][0]
    assert not density.requested("低密山城", PLAN)
    assert density.requested("高密山城", dict(PLAN, coverage=0.29))


def test_extra_branches_and_grades():
    # The number of feasible forks depends on the real alignment.
    p = dict(PLAN, size=[640, 480, 130])
    net, g, fixed, _ = relief.allot(p, DS, relief.solve(p, LAND, ROAD, INTENT))
    lifted, _ = highland.drape(dict(relief=net, graph=g, plan=p), fixed, {})
    net = lifted["relief"]
    assert len(net["ramps"]) > 4
    for ramp in net["ramps"]:
        assert ramp["grade"] <= 0.19
        for i, pt in zip(ramp["join"], (ramp["path"][0], ramp["path"][-1])):
            assert (
                sh.LineString(net["roads"][i]["pointsM"]).distance(sh.Point(pt)) < 0.001
            )
            assert (
                min(np.linalg.norm(np.array(v) - pt) for v in lifted["graph"]["nodesM"])
                < 0.001
            )


def test_view_corridor_and_ranking():
    fixed = [(PLAN["landmarks"][0], 300, 220, 0)]

    def field(x, y):
        return 0

    def building(x, y, strength):
        return density.viewshed(
            x, y, 0, 14, 14, 90, fixed, field, PLAN["size"], strength
        )

    assert building(315, 175, 0.95) < building(315, 175, 0.1) < building(100, 175, 0.95)
    common = dict(
        coverage=0.39,
        hiddenLandmarks=[],
        emptyTiles=0,
        facadeLight=0.13,
        luminanceStd=0.2,
        brightShare=0.08,
        buildings=260,
        visibleForms=22,
        skylineVariation=0.28,
    )
    clear = observer.loss(PLAN, dict(common, bankGreen=0.91, minVisibility=0.94))
    blocked = observer.loss(PLAN, dict(common, bankGreen=0.64, minVisibility=0.36))
    assert blocked > clear + 0.16


def test_q_orders_from_measured_views():
    class Model:
        ready = vision = True

        def request(self, role, action, guide, ctx, rec, *, images):
            assert role == "Q" and ctx["measurements"]["coverage"] == 0.29
            assert len(images) == 3 and "pitch" in guide
            return dict(
                urban=dict(pitch=0.84, park=16, clearance=0.9),
                orders=[
                    dict(agent="E", zone="north", issue="塔前遮挡", change="降低近邻")
                ],
                design=[18, 17, 16, 18],
                appeal=[17, 18, 16, 15],
                observations=["北部密集", "西侧空旷", "地标可见"],
                priority="地标被挡",
                revision="调整分地",
                planting=1,
                railLight=0.45,
                focusScale=0.75,
                bankScale=0.8,
                replan=False,
            )

    frames = {
        k: observer.png(np.zeros((8, 8, 3), np.uint8))
        for k in ("plan", "perspective", "reverse")
    }
    result = quality.assess(
        Scheduler(Model(), {}),
        INTENT,
        1,
        frames,
        terrain=True,
        measurements={"coverage": 0.29},
    )
    assert result["urban"]["park"] == 16 and result["beauty"] == 66


def test_two_view_silhouette_and_true_blocker():
    from wb.parametric.kit import Mesh, World

    w = World("视廊", [160, 160, 90], "测试")
    w.namespace = "compose"
    g = w.group("group_district", "中心")
    body = Mesh()
    body.box("stone", (0, 0, 0.5), (1, 1, 1))
    w.define("tower", body)
    marker = w.put("tower", [70, 100, 0], g, scale=[15, 15, 70], kind="item_landmark")
    occluder = w.put("tower", [85, 60, 0], g, scale=[26, 20, 59], kind="item_tower")
    value = w.scene()
    value.data["settings"].update(
        lighting="night", parametric=dict(forms=dict(tower=["slab", "grid", "mast"]))
    )
    stats, _ = observer.inspect(value, lambda: None, {})
    aim = stats["sightlines"][0]
    assert aim["id"] == marker
    front, back = aim["views"]
    assert front["blockers"][0]["id"] == occluder
    assert front["projected"] > 100 and 0.2 < front["visible"] < 0.65
    assert back["visible"] == 1 and not back["blockers"]
    assert stats["minVisibility"] == front["visible"]


def test_preference_cannot_erase_landmark():
    def candidate(step, vis, coverage, beauty, spatial, loss):
        return dict(
            step=step,
            measurements=dict(
                coverage=coverage,
                densityTarget=0.38,
                minVisibility=vis,
                hiddenLandmarks=[],
            ),
            quality=dict(mode="vision", beauty=beauty, spatial=spatial),
            pixelLoss=loss,
            comparison=dict(preferred=step),
        )

    a = candidate(1, 0.9666, 0.3513, 84, 88, 0.0323)
    b = candidate(2, 0.8479, 0.365, 80, 86, 0.0277)
    assert quality.choose([a, b]) == 0
    b["measurements"]["minVisibility"] = 0.96
    assert quality.choose([a, b]) == 1
    b["measurements"]["minVisibility"] = 0.8479
    b["quality"]["beauty"] = 90
    assert quality.choose([a, b]) == 1


def test_city_collision_cache_key_uses_geometry_and_transform():
    from types import SimpleNamespace

    from wb.scene import city_geometry_key

    objects = {"block": dict(kind="item_tower", assetRef="same_id")}
    assets = {"same_id": SimpleNamespace(mesh=dict(positions=[0, 0, 0]))}
    local = {"block": np.eye(4)}
    key = city_geometry_key(objects, assets, local)
    local["block"][0, 3] = 0.01
    changed = city_geometry_key(objects, assets, local)
    assert changed != key
    assets["same_id"].mesh["positions"][0] = 10
    assert city_geometry_key(objects, assets, local) != changed
