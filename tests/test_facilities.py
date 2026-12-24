"""Inter-district facilities and isolated building retries. No network."""

import math

import pytest
import shapely as sh

from tests.test_architecture import BASE, SIZE
from tests.test_civic import brief
from tests.test_intent import TwoHalls, outline
from wb.architecture import Construction
from wb.common import Invalid
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect, validate_mesh
from wb.intent import decide
from wb.library import Library
from wb.project import Project
from wb.urban import aqueduct, civic, envelope, plan, site, terraces


def channel(start="北侧取水池"):
    return {"from": start, "to": "城内配水池", "mode": "aqueduct"}


def test_channel_is_a_route():
    p = outline("district", links=[channel()])
    assert decide(p, "一座有引水渠的古城")["route"] == "urban"
    with pytest.raises(Invalid):
        decide(dict(p, links=[channel(), channel()]), "两条水渠")
    with pytest.raises(Invalid):
        aqueduct.check_landmarks([{"name": "架空引水渠"}])
    aqueduct.check_landmarks([{"name": "引水渠管理所"}])
    p = brief()
    p["landmarks"][0]["name"] = "北部居民区"
    with pytest.raises(Invalid, match="分区"):
        plan.brief(p)


@pytest.mark.parametrize(
    "axis,start,sign", [("x", "西侧取水池", 1), ("y", "北侧取水池", -1)]
)
def test_corridor_and_supports(axis, start, sign):
    p = brief(False, False)
    p["landmarks"].append(
        dict(
            name="公共广场",
            size=[24, 24, 0.1],
            type="plaza",
            count=1,
            zone="south",
            finish="paving",
        )
    )
    plan.brief(p)
    ds = [dict(center=[30, 50]), dict(center=[70, 50])]
    t = site.generate(
        dict(kind="plain", axis=axis, river=False, side="low", surface="grass"), p, 17
    )
    roads = dict(spokes=6, interval=3, mainM=6, laneM=3, bridges=0)
    _, (net, graph, fixed, lots) = civic.prepare(p, ds, t, roads, channel(start))
    assert len(fixed) == 1 and len(net["plazas"]) == 2
    assert net["squares"] == [1]
    assert sh.box(*net["plazas"][1]).area == pytest.approx(24 * 24)
    a = net["aqueduct"]
    line = sh.LineString([a["startM"], a["endM"]])
    assert line.length == pytest.approx(a["piersM"][-1])
    assert a["piersM"][0] == 0 and a["crossings"] == graph["aqueductCrossings"] > 0
    assert (a["endM"][axis == "y"] - a["startM"][axis == "y"]) * sign > 0
    assert max(b - c for c, b in zip(a["piersM"], a["piersM"][1:])) <= 22.001
    ways = sh.union_all(
        [sh.LineString(r["pointsM"]).buffer(r["widthM"] / 2) for r in net["roads"]]
    )
    for i in a["piersM"]:
        assert line.interpolate(i).distance(ways) > 1.55
    for (x, y, w, d, _), yaw in zip(lots, net["bearingRad"]):
        assert line.distance(sh.Polygon(terraces.pad(x, y, yaw, w, d))) >= 3.59
    for rect in net["plazas"]:
        assert line.distance(sh.box(*rect)) >= 3.59
    asset, slots = aqueduct.mesh(a).pack("waterway", "compose")
    validate_mesh(asset.mesh, len(slots))
    assert "water" in slots
    assert max(asset.mesh["positions"][2::3]) <= p["size"][2]


def test_no_piers_on_impassable_site():
    land = sh.box(0, 0, 180, 160)
    with pytest.raises(Invalid, match="桥墩"):
        aqueduct.reserve([180, 160, 30], land, land, channel(), True)
    with pytest.raises(Invalid, match="方位"):
        aqueduct.reserve(
            [180, 160, 30], land, land, dict(channel(), to="东侧水池"), True
        )


def test_venue_is_open_and_landmark_only():
    item = dict(form="arena", bays=32, tiers=3, roof="stone")
    with pytest.raises(Invalid):
        envelope.validate(dict(variants=[item]), False)
    (row,) = envelope.validate(dict(variants=[item]), True)
    envelope.traditional([row])
    asset, slots = envelope.build(row, 2, False).pack("arena", "compose")
    validate_mesh(asset.mesh, len(slots))
    coords = asset.mesh["positions"]
    assert max(coords[2::3]) == 1
    assert all(
        math.hypot(x, y) > 0.41
        for x, y, z in zip(coords[::3], coords[1::3], coords[2::3])
        if z > 0.8
    )


def test_flat_roof_color():
    c = Construction(
        dict(BASE, roof="flat", roofColor="blue", accent="gray"), SIZE
    ).make()
    assert [cell[2] for cell in c.cells if cell[0] == "roof"] == ["gray", "blue"]


class Replanning(TwoHalls):
    plan_relations = True

    def request(self, role, action, guide, c, receipt):
        if role == "A":
            if "spatialPlan" not in c:
                return outline("site")
            if "failures" in c:
                assert c["building"]["id"] == "east" and len(c["failures"]) == 2
                return {
                    k: BASE[k]
                    for k in "levels roof bays sides wall accent roofColor floor".split()
                }
        result = super().request(role, action, guide, c, receipt)
        if role == "E" and action == "build" and c["building"]["id"] == "east":
            if "localPlan" not in c:
                result.update(levels=9)
            else:
                result.update(c["localPlan"])
        return result


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_only_failed_hall_replanned(tmp_path):
    p = Project(tmp_path / "world", True)
    model = Replanning(False)
    f = CreationFlow(p, Library(p), model, BlenderBuilder(detect()))
    cid = f.execute("建造两座双层会馆")
    assert model.built == ["house", "east", "east", "east"]
    assert sum(e["event"] == "building_replan" for e in f.run.events) == 1
    p.accept(cid, p.base)
    assert Project(tmp_path / "world").doc["revision"] == 1
