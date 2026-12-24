"""Check the final geometry, not only the agents' design briefs."""

from types import SimpleNamespace

import pytest
import shapely as sh

from tests.test_civic import brief
from tests.test_intent import outline
from wb.common import Invalid
from wb.geometry import validate_mesh
from wb.intent import decide
from wb.scene import SceneCheck
from wb.urban import civic, flow, marine, observer, plan, site, terraces, vernacular


@pytest.mark.parametrize("use", vernacular.USES)
def test_unit_buildings(use):
    for count in (2, 5):
        a, slots = vernacular.build(use, "tile", count, 1).pack("building", "compose")
        validate_mesh(a.mesh, len(slots))
        v = a.mesh["positions"]
        assert min(v[2::3]) >= 0 and max(v[2::3]) <= 1
        assert all(max(map(abs, v[i::3])) <= 0.501 for i in (0, 1))


def test_grounding_and_era():
    with pytest.raises(Invalid):
        decide(outline("district", traits={"historic": "唐代"}), "新城区")
    with pytest.raises(Invalid):
        decide(outline("district", traits={"unknown": "唐代"}), "唐代")
    p = brief(False, False)
    # The activity alone must not mandate a shop or a particular mining technology.
    vernacular.check(p, {"activity": "采矿"})
    p["landmarks"][0].update(use="mine", nearby="shop")
    plan.brief(p)
    vernacular.check(p, {"activity": "采矿"})
    p["landmarks"].append(dict(p["landmarks"][0], use="shop"))
    with pytest.raises(Invalid, match="重复"):
        vernacular.check(p, {"activity": "采矿"})
    for row in p["landmarks"]:
        row.pop("nearby")
    plan.brief(p)
    vernacular.check(p, {"activity": "采矿"})
    p["civic"]["preindustrial"] = False
    with pytest.raises(Invalid):
        vernacular.check(p, {"historic": "19世纪"})
    with pytest.raises(Invalid):
        plan.brief(p)


def test_avoid_only_actual_occluders():
    v = dict(
        visible=0.3,
        blockers=[
            dict(id=k, pixels=40)
            for k in ("item_landmark_0002", "floor_0001", "item_tower_0003")
        ],
    )
    assert vernacular.sight_correction({"sightlines": [dict(views=[v, v])]}) == [
        "item_tower_0003"
    ]
    v.update(visible=0.95)
    assert not vernacular.sight_correction({"sightlines": [dict(views=[v])]})


def test_open_courts_and_lanes():
    p = brief(False, False)
    p.update(size=[180, 180, 45])
    ds = [
        dict(center=[25, 40], heightM=[5, 8], name="西区"),
        dict(center=[75, 60], heightM=[5, 10], name="东区"),
    ]
    traits = dict(court="内院", bends="曲巷")
    t = site.generate(
        dict(kind="plain", axis="y", river=False, side="low", surface="grass"), p, 17
    )
    _, (net, _, fixed, lots) = civic.prepare(
        p, ds, t, dict(spokes=4, interval=3, mainM=5, laneM=3, bridges=0), traits=traits
    )
    ways = sh.union_all(
        [sh.LineString(v["pointsM"]).buffer(v["widthM"] / 2) for v in net["roads"]]
    )
    for (x, y, w, d, _), yaw in zip(lots, net["bearingRad"]):
        assert sh.Polygon(terraces.pad(x, y, yaw, w, d)).disjoint(ways)
    street = dict(
        pavement="sand",
        wall="stone",
        gateRoof="tile",
        wallHeightM=10,
        towers=10,
        bridge="oak",
        groves=0.5,
    )
    facade = dict(walls=["cream", "stone"], timber="oak", pitchM=3)
    house = dict(
        wings=[[50, 50, 90, 70, 68, "gable"], [50, 24, 26, 36, 100, "spire"]],
        roof="clay",
        detail="timber",
        bays=2,
    )
    src = dict(
        plan=p,
        districts=ds,
        focus=[],
        settlement=net,
        traits=traits,
        street=street,
        envelopes=[[house]] * 3,
    )
    run = SimpleNamespace(check=lambda: None, frame=None)
    s = flow.build(
        run,
        src,
        fixed,
        lots,
        [],
        [facade] * 2,
        street,
        dict(fill=1, mix=0, front=1, lights=1),
        1,
        {},
        True,
    )
    SceneCheck().run(s)
    _, mask, _ = observer.render(s, True, run.check, {})
    stats = vernacular.inspect(s, mask)
    assert stats["windingRoutes"] >= 2
    assert stats["openCourtCenters"] == stats["functions"]["court"] > 10
    with pytest.raises(Invalid):
        vernacular.inspect(s, mask * 0)


def test_platform_reservation_and_access():
    p = brief(False, False)
    ds = [dict(center=[25, 50], plot=1), dict(center=[75, 50], plot=1)]
    request = dict(columns=3, rows=3, channelM=20, walkM=5)
    net, fixed, lots = marine.plan(p, ds, request)
    assert len(net["decksM"]) == 9 and len(net["links"]) == 12
    a, s = marine.mesh(net, p["size"]).pack("floating", "compose")
    validate_mesh(a.mesh, len(s))
    assert "water" in s and fixed
    objects = [
        dict(
            id=str(i),
            kind="item_tower",
            transform=dict(translationM=[x, y, 0], scale=[w, d, 6]),
        )
        for i, (x, y, w, d, _) in enumerate(lots)
    ]
    scene = SimpleNamespace(
        data=dict(settings=dict(parametric=dict(marine=net)), objects=objects)
    )
    assert marine.inspect(scene)["supportedBuildings"] == len(lots)
    objects[0]["transform"]["translationM"] = [0, 0, 0]
    with pytest.raises(Invalid, match="浮台内"):
        marine.inspect(scene)
    net["links"] = []
    with pytest.raises(Invalid, match="孤立"):
        marine.inspect(scene)
    with pytest.raises(Invalid):
        marine.plan(p, ds, dict(request, columns=5))
