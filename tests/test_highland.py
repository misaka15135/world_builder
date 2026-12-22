"""Relief-2. Geometry and vision regressions without remote model calls."""

import numpy as np
import pytest
from shapely import LineString, Point

from tests.test_relief import DS, LAND, PLAN, ROAD
from wb.common import Invalid, digest
from wb.tasks import Scheduler
from wb.urban import highland, quality, relief, terraces


def site():
    raw = relief.solve(PLAN, LAND, ROAD, "连续山地的三层立交")
    net, g, f, l = relief.allot(PLAN, DS, raw)
    src = dict(plan=PLAN, graph=g, relief=net)
    draped, s = highland.drape(src, f, {})
    return draped, s, src, l


def test_connected_stack_on_one_height_field():
    world, field, src, _ = site()
    net = world["relief"]
    assert net["version"] == "Relief-2"
    assert world["graph"]["levels"] == 3 and len(net["ramps"]) == 4
    assert net["metrics"]["deckOffsetsM"] == [0, 8, 15.5]
    assert net["metrics"]["reliefM"] > 15
    assert (
        net["metrics"]["maxRoadGrade"] <= 0.19
        and net["metrics"]["maxRampGrade"] <= 0.19
    )
    assert "metrics" not in src["relief"]
    assert max(r["pointsM"][0][2] for r in src["relief"]["roads"]) == 15.5
    for road in net["roads"]:
        pts = np.array(road["pointsM"])
        assert np.allclose(
            pts[:, 2], field(*pts[:, :2].T) + road["liftM"], atol=0.00001
        )
    for ramp in net["ramps"]:
        for k, pt in zip(ramp["join"], (ramp["path"][0], ramp["path"][-1])):
            road = net["roads"][k]
            assert LineString(road["pointsM"]).distance(Point(pt[:2])) < 0.001
            assert pt[2] == pytest.approx(road["liftM"] + field(*pt[:2]), abs=0.00001)
            assert (
                min(np.linalg.norm(np.array(n) - pt) for n in world["graph"]["nodesM"])
                < 0.001
            )
    top = net["roads"][-1]
    low = net["roads"][net["upperOver"]]
    assert np.allclose(
        np.array(top["pointsM"])[:, 2] - np.array(low["pointsM"])[:, 2], 15.5
    )
    assert not highland.stacked("普通高架桥")


def test_orientation_and_terraces_respect_cell():
    world, field, _, lots = site()
    net = world["relief"]
    levels = []
    turns = []
    for (x, y, w, d, i), yaw in zip(lots, net["bearingRad"]):
        a, u, v, delta = highland.orient(
            field, x, y, yaw, w - 0.99, d - 0.99, [x, y, w, d, i]
        )
        levels.append(terraces.foundation(field, x, y, u, v, a, 100))
        turns.append(delta)
        assert abs(u * np.cos(delta)) + abs(v * np.sin(delta)) + 0.54 < w
        assert abs(v * np.cos(delta)) + abs(u * np.sin(delta)) + 0.54 < d
    assert np.ptp(levels) > 9 and np.count_nonzero(turns) > 20
    for x, y, z in net["centerM"]:
        assert field(x, y) < 0.1


def test_issue_orders_and_blind_comparison():
    class Model:
        ready = vision = True

        def request(self, role, action, guide, ctx, rec, *, images):
            assert "order" not in ctx and "round" not in ctx
            assert len(images) == 3 and all(b.startswith(b"\x89PNG") for b in images)
            return dict(winner="A", evidence="上幅河岸更开阔", remaining="改善桥头照明")

    run = Scheduler(Model(), {})
    q = dict(mode="vision", spatial=65, beauty=66, priority="岸带拥挤")
    a = dict(
        step=1,
        layoutRef="left",
        quality=q,
        measurements=dict(hiddenLandmarks=[]),
        pixelLoss=0.08,
    )
    b = dict(a, step=2, layoutRef="right")
    blank = {
        k: np.full((10, 9, 3), n, dtype=np.uint8)
        for n, k in enumerate(("plan", "perspective", "reverse"))
    }
    match = quality.compare(
        run, "山镇", a, b, blank, {k: v + 5 for k, v in blank.items()}
    )
    assert match["preferred"] == match["order"][0]
    assert run.calls[0]["imageHashes"] == list(match["hashes"].values())
    assert all(h != digest(b"") for h in match["hashes"].values())
    assert quality.choose([a, dict(b, comparison=match)]) == match["preferred"] - 1
    assert (
        quality.choose([a, dict(b, quality=dict(mode="metrics"), comparison=match)])
        == 0
    )
    with pytest.raises(Invalid):
        quality.validate_orders(dict(design=[25] * 4, appeal=[26] * 4, orders=[]))
