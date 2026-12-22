"""Settlement-1 contract, metres in WIR ENU coordinates."""

import math
from types import SimpleNamespace

import pytest
import shapely as sh

from wb.common import Invalid
from wb.scene import SceneCheck
from wb.urban import civic, civil, envelope, flow, plan, site, terraces


def brief(ring=True, river=True):
    return dict(
        name="河畔城",
        style="石木街巷",
        size=[320, 320, 54],
        lotM=16,
        coverage=0.2,
        night=False,
        civic=dict(preindustrial=True, roundWall=ring, river=river, dense=True),
        landmarks=[
            dict(
                name="教堂",
                type="building",
                size=[16, 18, 28],
                count=1,
                zone="north",
                finish="ivory",
            )
        ],
    )


def test_cross_district_requirements():
    p = brief()
    plan.brief(p)
    civic.check_brief(p, "圆形城墙，教堂")
    with pytest.raises(Invalid, match="商会"):
        civic.check_brief(p, "教堂和商会")
    p["landmarks"][0].update(name="外环城墙", size=[314, 10, 14])
    with pytest.raises(Invalid, match="跨区"):
        plan.brief(p)
    with pytest.raises(Invalid, match="布尔"):
        plan.brief(dict(brief(), civic=dict(brief()["civic"], river=1)))
    with pytest.raises(Invalid, match="圆形"):
        civic.check_brief(brief(False), "需要圆形城墙")
    with pytest.raises(Invalid):
        envelope.traditional([dict(roof="steel")])
    civic.check_brief(brief(False), "不要圆形城墙")


def layout(p, axis, kind, seed):
    ds = [
        dict(name="西", center=[25, 40], heightM=[6, 12]),
        dict(name="东", center=[75, 60], heightM=[5, 10]),
    ]
    t = site.generate(
        dict(
            kind=kind, axis=axis, river=p["civic"]["river"], side="low", surface="grass"
        ),
        p,
        seed,
    )
    r = dict(spokes=6, interval=3, mainM=6, laneM=3, bridges=3 if t["waterM"] else 0)
    return ds, civic.prepare(p, ds, t, r)[1]


@pytest.mark.parametrize(
    "ring,river,axis,kind",
    [
        (True, True, "y", "hills"),
        (True, False, "x", "plain"),
        (False, True, "x", "plain"),
        (False, False, "y", "coast"),
    ],
)
def test_network(ring, river, axis, kind):
    p = brief(ring, river)
    ds, (net, g, f, l) = layout(p, axis, kind, 17)
    assert len(l) == len(net["bearingRad"]) > 40
    assert net == layout(p, axis, kind, 17)[1][0]
    assert net["bearingRad"] != layout(p, axis, kind, 19)[1][0]["bearingRad"]
    water = civil.river(net, sh.box(0, 0, 320, 320))
    assert g["riverCrossings"] == len(net["bridges"]) == (3 if river else 0)
    for b in net["bridges"]:
        assert sh.LineString(b["ends"]).crosses(water)
    ways = sh.union_all(
        [sh.LineString(a["pointsM"]).buffer(a["widthM"] / 2) for a in net["roads"]]
    )
    for (x, y, w, d, _), yaw in zip(l, net["bearingRad"]):
        pad = sh.Polygon(terraces.pad(x, y, yaw, w, d))
        assert pad.disjoint(water) and pad.disjoint(ways)
        if ring:
            assert math.hypot(x - 160, y - 160) < net["radiusM"] - 7
    style = civic.street(
        dict(
            pavement="sand",
            wall="limestone",
            gateRoof="tile",
            wallHeightM=13,
            towers=22,
            bridge="oak",
            groves=1.0,
        )
    )
    if ring and river:
        house = dict(
            wings=[[50, 50, 90, 70, 68, "gable"], [50, 24, 26, 36, 100, "spire"]],
            roof="clay",
            detail="timber",
            bays=2,
        )
        source = dict(
            plan=p,
            districts=ds,
            settlement=net,
            focus=[],
            envelopes=[[house], [house], [dict(house, emblem="cross")]],
        )
        facade = civic.facade(dict(walls=["ivory", "cream"], pitchM=3, timber="oak"))
        scene = flow.build(
            SimpleNamespace(check=lambda: None, frame=None),
            source,
            f,
            l,
            [],
            [facade] * 2,
            style,
            dict(mix=0, fill=1, front=1, lights=1),
            17,
            {},
            True,
        )
        SceneCheck().run(scene)
        assert scene.data["settings"]["lighting"] == "day"
        assert scene.data["settings"]["parametric"]["landmarks"][0]["name"] == "教堂"
        assert all(s not in str(scene.data["materials"]) for s in ("neon", "asphalt"))
    else:
        civic.terrain(net, p["size"], style, 17)
    if ring:
        e = net["enclosure"]
        assert e["landGates"] == 2 and e["waterGates"] == (2 if river else 0)
        assert (
            e["segments"] > 100
            and len(e["gateStartsM"]) == e["landGates"] + e["waterGates"]
        )
    else:
        assert "enclosure" not in net and not net["radiusM"]
