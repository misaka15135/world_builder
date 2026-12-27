"""UrbanScale-1. Offline proposals and WIR meshes in local ENU metres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest
import shapely as sh

from tests.test_civic import brief
from tests.test_civic import layout as settlement
from tests.test_urban import PLAN, CityModel
from wb import inherited, interiors, static_building, venue
from wb.creation import CreationFlow
from wb.library import Library
from wb.project import Project
from wb.scene import SceneCheck
from wb.urban import civic, flow, layout, scale, terraces


def test_public_bath_reserves_main_hall_and_keeps_actual_site_clear():
    p = brief(False, False)
    p["size"] = [180, 180, 50]
    p["landmarks"][0].update(
        name="城邦公共浴场", size=[8, 7, 5], zone="center", use="bath"
    )
    plan = scale.reserve(p, "以城邦公共浴场为中心的小镇", None)
    assert p["landmarks"][0]["size"] == [8, 7, 5]
    assert plan == scale.reserve(plan, "以城邦公共浴场为中心的小镇", None)
    ds, (net, _, fixed, lots) = settlement(plan, "y", "plain", 7)
    [(spec, cx, cy, _)] = fixed
    w, d, h = spec["size"]
    assert min(w * 0.93, d * 0.83) >= 11 and h * 0.38 >= 3.8
    box = sh.box(cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)
    for lane in net["roads"]:
        assert sh.LineString(lane["pointsM"]).distance(box) > lane["widthM"] / 2
    for (x, y, a, b, _), yaw in zip(lots, net["bearingRad"]):
        assert sh.Polygon(terraces.pad(x, y, yaw, a, b)).disjoint(box)
    house = dict(
        wings=[[50, 50, 100, 100, 100, "gable"]], roof="clay", detail="timber", bays=2
    )
    source = dict(
        plan=plan,
        districts=ds,
        settlement=net,
        focus=[],
        footprintGuide=scale.report(plan, None),
        envelopes=[[house], [house], [dict(use="bath", roof="tile", bays=4)]],
    )
    street = dict(
        pavement="sand",
        wall="limestone",
        gateRoof="tile",
        wallHeightM=12,
        towers=14,
        bridge="oak",
        groves=0.6,
    )
    facade = civic.facade(dict(walls=["ivory", "cream"], pitchM=3.2, timber="oak"))
    scene = flow.build(
        SimpleNamespace(check=lambda: None, frame=None),
        source,
        fixed,
        lots,
        [],
        [facade] * 2,
        street,
        dict(mix=0, fill=1, front=1, lights=1),
        7,
        {},
        True,
    )
    SceneCheck().run(scene)
    obj = next(o for o in scene.data["objects"] if o["kind"] == "item_landmark")
    asset = scene.assets[obj["assetRef"]]
    size, transform, _ = static_building.envelope(scene.data, obj, asset)
    retained, _ = inherited.carve(scene.data, obj, asset, transform)
    core = retained["coreM"]
    assert interiors.can_partition(core, 1)
    assert not scale.below(core, venue.brief(obj["name"])["minM"])
    stats = scale.measure(scene)
    assert stats["actual"][0]["sizeM"] == pytest.approx(size, abs=0.001)
    assert not stats["belowCompact"] and stats["ordinary"] == len(lots)


@pytest.mark.parametrize("text", ["浴场宽8米", "改建微缩城邦", "bathhouse 9x7m"])
def test_original_dimensions_take_priority(text):
    p = brief(False, False)
    p["landmarks"][0].update(name="浴场", size=[8, 7, 4])
    assert scale.reserve(p, text, None) == p
    guide = scale.report(p, None)["buildings"][0]
    assert scale.below(guide["sizeM"], guide["minEnvelopeM"])


@pytest.mark.parametrize(
    "text",
    [
        "在640×480米的城镇里规划一座公共浴场",
        "城镇尺寸为640米×480米，建设公共浴场",
        "城邦长640米、宽480米，中心设立公共浴场",
        "Plan a public bath in a 640 by 480 metre town.",
    ],
)
def test_city_extent_does_not_fix_the_bath_footprint(text):
    p = brief(False, False)
    p["size"] = [640, 480, 50]
    p["landmarks"][0].update(name="公共浴场", size=[8, 7, 4])
    adjusted = scale.reserve(p, text, None)
    assert adjusted["size"] == p["size"]
    assert adjusted["landmarks"][0]["size"][0] > 8
    site = dict(
        environment="outdoor",
        size=p["size"],
        items=[dict(name="公共浴场", features={"building": 1}, size=[8, 7, 4])],
    )
    assert not venue.reserve(dict(site, fixedSite=True), text)
    assert venue.reserve(site, text)
    assert site["size"] == [640, 480, 50]


@pytest.mark.parametrize(
    "text",
    [
        "在640×480米的城镇里规划8×7米的公共浴场",
        "城镇尺寸为640米×480米，浴场宽8m高4m",
        "在640×480米的城镇里按8×7米地块修建浴场",
        "规划8×7米的城镇公共浴场",
        "规划8×7米的城镇中心浴场",
        "Build a bathhouse 8 metres wide in a 640 by 480 metre town.",
        "在8×7米的城镇地块上建浴场",
        "在640×480米的城镇里设置浴场，地块尺寸固定",
        "固定场地边界，城镇尺寸640×480米，建设浴场",
    ],
)
def test_fixed_or_local_measurements_override_city_extent(text):
    assert venue.explicit_size(text)


def test_program_and_upper_floor_stair_allowance():
    p = deepcopy(PLAN)
    p["landmarks"][0].update(name="书馆", size=[8, 7, 4])
    program = dict(buildings=[dict(name="书馆", levels=2, rooms=list("123456789"))])
    proposed = scale.reserve(p, "建一片街区", program)
    w, d, h = proposed["landmarks"][0]["size"]
    assert w >= 3 * 3.4 + 4.45 and d >= 13 and h >= 2 * 2.8 + 0.28


def test_dome_and_spire_are_not_primary_floor_space():
    p = deepcopy(PLAN)
    p["landmarks"][0].update(name="市民浴场", size=[7, 9, 4])
    [target] = scale.reserve(p, "公共浴场", None)["landmarks"]
    assert target["size"][0] < target["size"][1]
    assert target["size"][2] * 0.62 >= 3.8 + 0.46
    low = dict(wings=[[50, 50, 100, 100, 32, "hip"], [12, 12, 15, 15, 100, "spire"]])
    assert "主跨" in scale.wing_issue(target, low)
    assert not scale.wing_issue(target, dict(wings=[[50, 50, 100, 100, 100, "dome"]]))


def test_parcel_reductions_have_a_floor_but_never_cross_setbacks():
    ds = [dict(name="住宅", center=[50, 50], heightM=[4, 7], plot=0.65)]
    p = dict(PLAN, lotM=14, size=[110, 110, 40], coverage=0.18)
    lots = layout.parcels([(0, 0, 28, 28)], p, ds)
    assert all(min(l[2:4]) >= scale.HOUSE_M + 1.1 for l in lots)
    lots.append((4, 4, 8, 8, 0))
    buildings = layout.buildings(p, ds, [], lots, dict(front=1, fill=0.75), 8)
    for lot, (_, _, _, w, d, *_rest) in zip(lots, buildings, strict=True):
        for span, length in zip((w, d), lot[2:4]):
            assert min(scale.HOUSE_M, length - 1.1) <= span <= length - 1.099
            assert min(scale.HOUSE_M, span) <= scale.compact(span, 0.35) <= span
    recipe = dict(wings=[[50, 50, 100, 100, 100, "hip"]])
    assert scale.storeys(recipe, 4.2, 3.3) == 1
    assert scale.storeys(recipe, 9, 3.3) == 2


def test_scale_reaches_review_agents_and_final_wir(tmp_path):
    observed = set()

    class BathCity(CityModel):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                assert ctx["scaleGuide"] == venue.compact_catalog()
                observed.add(role)
                if "initial" in ctx:
                    return dict(landmarks=ctx["initial"]["landmarks"])
                draft = deepcopy(PLAN)
                draft["landmarks"][0].update(name="街区公共浴场", size=[8, 7, 5])
                return draft
            if role in ("B", "D", "E"):
                row = ctx["footprintGuide"]["buildings"][0]
                assert row["use"] == "公共浴场" and "更衣" in row["flow"]
                observed.add(role)
            if role == "F":
                measurements = ctx["evidence"]["view"]["envelopeM"]
                assert measurements["actual"][0]["name"] == "街区公共浴场"
                observed.add(role)
            return super().request(role, action, guide, ctx, rec)

    project = Project(tmp_path / "WIR", True)
    engine = CreationFlow(
        project, Library(project), BathCity(), None, confirm=lambda _: True
    )
    engine.execute("建造一片以公共浴场为地标的街区")
    assert observed == set("ABDEF")
    cfg = project.candidate.value.data["settings"]["parametric"]
    [guide] = cfg["footprintGuide"]["buildings"]
    assert cfg["landmarks"][0]["size"] == guide["sizeM"]
    assert not scale.below(guide["sizeM"], guide["minEnvelopeM"])
