"""Urban-1 + Landmark-1. Offline planning, metric ENU geometry and actual street frontage."""

from copy import deepcopy

import pytest
import shapely as sh

from tests.test_urban import PLAN, CityModel
from wb import landmark, static_building
from wb.creation import CreationFlow
from wb.library import Library
from wb.project import Project
from wb.scene import SceneCheck
from wb.tasks import Scheduler
from wb.urban import civil, landmarks, layout, relief, site, terraces

SHOP = "在街区设计一个大型商场，其一层是奢侈品、超市，二层是服装，3层是餐厅，4层是电影院、台球厅，要融入周围街道区域。"
LIBRARY = "在街区规划一座大型公共图书馆，一层借还和儿童阅览，二层藏书和自习，三层报告厅"
MUSEUM = "在城镇中心建一座大型博物馆"
STREETS = dict(
    along=[[14, 7], [34, 8], [55, 9], [77, 8]],
    across=[[15, 13, 8, 4], [36, 34, 7, -4], [56, 59, 7, 3], [79, 80, 8, -3]],
    fly=0,
    liftM=0,
)
PLAIN = dict(kind="plain", axis="y", river=False, side="low", surface="grass")


def district(name):
    p = deepcopy(PLAN)
    p.update(
        name="街区",
        style="步行友好，街道两侧配置住宅与店铺",
        night=False,
        size=[165, 148, 44],
        lotM=23,
        civic=dict(roundWall=False, dense=False, river=False, preindustrial=False),
    )
    p["landmarks"][0].update(name=name, size=[15, 12, 8], zone="center", finish="stone")
    return p


class DistrictModel(CityModel):
    """The fixture intentionally proposes a tiny site and roads cutting through the landmark."""

    terrain_protocol = "Site-1"

    def __init__(self, name):
        self.name = name

    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            if "initial" in ctx:
                return dict(landmarks=deepcopy(ctx["initial"]["landmarks"]))
            return district(self.name)
        if role == "B" and "terrain" not in ctx:
            return deepcopy(PLAIN)
        if role == "D":
            return deepcopy(STREETS)
        if role == "E" and "routes" in ctx:
            return dict(deck="stone", rail="steel", spacingM=3, markings=True)
        return super().request(role, action, guide, ctx, rec)


@pytest.mark.parametrize(
    "text,name", [(SHOP, "商场"), (LIBRARY, "公共图书馆"), (MUSEUM, "博物馆")]
)
def test_district_anchor_area_survives_road_repair(text, name):
    hint = landmark.brief(text)
    candidate = district(name)
    candidate["landmarks"].append(
        dict(candidate["landmarks"][0], name="住宅", count=2, zone="free")
    )
    p = landmarks.reserve(candidate, text, hint)
    picked, program = landmarks.confirmed(p, text, hint, None)
    assert list(picked) == [name]
    if hint["interior"]:
        assert program["buildings"][0]["levels"] == hint["levels"]
    else:
        assert program is None
    p["anchorNames"] = list(picked)
    assert p["landmarks"][0]["size"] == hint["sizeM"]
    assert p["landmarks"][1]["size"] == [15, 12, 8]
    terrain = site.generate(PLAIN, p, 17)
    ds = [dict(name="街坊", center=[50, 50], plot=1.1)]
    run = Scheduler(None, {})
    new, (net, graph, fixed, lots) = relief.fit_network(
        run, p, ds, terrain, STREETS, text
    )
    assert new != STREETS and graph["junctions"] and lots
    a, x, y, _ = next(row for row in fixed if row[0]["name"] == name)
    w, d, h = hint["sizeM"]
    assert a["size"] == [w, d, h]
    building = sh.box(x - w / 2, y - d / 2, x + w / 2, y + d / 2)
    assert building.area == pytest.approx(w * d)
    [access] = net["approaches"]
    walk = landmarks.mask([access])
    assert walk.intersects(building)
    street = net["roads"][access["road"]]
    assert (
        walk.distance(sh.LineString(street["pointsM"])) <= street["widthM"] / 2 + 0.01
    )
    for (cx, cy, a, b, _), yaw in zip(lots, net["bearingRad"], strict=True):
        lot = sh.Polygon(terraces.pad(cx, cy, yaw, a, b))
        assert lot.disjoint(building) and lot.disjoint(walk)
    assert all(
        building.distance(sh.LineString(road["pointsM"])) > road["widthM"] / 2
        for road in net["roads"]
    )


def test_explicit_dimensions_and_approved_site_override_inferred_size():
    p = district("大型博物馆")
    text = "在165×148米的街区中央建设一座大型博物馆，建筑尺寸45×38米"
    hint = landmark.brief(text)
    result = landmarks.reserve(p, text, hint)
    assert result["size"] == p["size"]
    assert result["landmarks"][0]["size"][:2] == [45, 38]


def test_river_and_forecourt_remain_clear_after_realigning_the_streets():
    p = district("商场")
    p["civic"]["river"] = True
    hint = landmark.brief(SHOP)
    p = landmarks.reserve(p, SHOP, hint)
    p["anchorNames"] = ["商场"]
    terrain = site.generate(dict(PLAIN, river=True), p, 17)
    ds = [dict(name="街区", center=[50, 50], plot=1)]
    _, (net, _, fixed, _) = relief.fit_network(
        Scheduler(None, {}), p, ds, terrain, STREETS, SHOP
    )
    [(anchor, x, y, _)] = fixed
    assert anchor["size"] == hint["sizeM"]
    w, d, _ = anchor["size"]
    water = civil.river(net, sh.box(0, 0, *p["size"][:2]))
    assert not water.is_empty
    assert water.disjoint(sh.box(x - w / 2, y - d / 2, x + w / 2, y + d / 2))
    assert net["approaches"] and water.disjoint(landmarks.mask(net["approaches"]))


def test_single_crossing_keeps_a_south_entrance_free_of_other_lots():
    p = landmarks.reserve(district("商场"), SHOP, landmark.brief(SHOP))
    p["anchorNames"] = ["商场"]
    _, blocks, fixed, space = layout.fit_roads(dict(x=[[50, 8]], y=[[50, 8]]), p)
    [access] = landmarks.flat_access(p, fixed, blocks)
    assert access["distanceM"] == pytest.approx(8)
    assert all(landmarks.mask([access]).disjoint(sh.box(*r)) for r in space)


def test_a_locked_street_network_cannot_be_moved_to_fit_the_landmark():
    p = landmarks.reserve(district("商场"), SHOP, landmark.brief(SHOP))
    p["anchorNames"] = ["商场"]
    ds = [dict(name="街区", center=[50, 50], plot=1)]
    with pytest.raises(relief.LandmarkSpace):
        relief.fit_network(
            Scheduler(None, {}),
            p,
            ds,
            site.generate(PLAIN, p, 17),
            STREETS,
            "保留原有路网",
        )


def build_district(path, text=MUSEUM, name="博物馆", *, model=None, builder=None):
    project = Project(path, True)
    engine = CreationFlow(
        project,
        Library(project),
        model or DistrictModel(name),
        builder,
        confirm=lambda _: True,
    )
    engine.run.site_seed = 17
    cid = engine.execute(text)
    return project, cid


def test_district_shell_uses_real_extent_and_paved_threshold(tmp_path):
    p, cid = build_district(tmp_path / "WIR")
    p.accept(cid, p.base)
    scene = Project(tmp_path / "WIR").value
    SceneCheck().run(scene)
    cfg = scene.data["settings"]["parametric"]
    [building] = [o for o in scene.data["objects"] if o["kind"] == "item_landmark"]
    [access] = cfg["relief"]["approaches"]
    assert access["landingHeightM"] == building["transform"]["translationM"][2]
    program = cfg["landmarkPrograms"][building["id"]]
    assert program["sizeM"] == landmark.brief(MUSEUM)["sizeM"]
    size, _, _ = static_building.envelope(
        scene.data, building, scene.assets[building["assetRef"]]
    )
    assert size == pytest.approx(program["sizeM"], abs=0.01)
