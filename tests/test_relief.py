"""Relief-1 and Quality-1 regression with offline agent replies."""

import math

import numpy as np
import pytest
import shapely as sh

from wb.common import Invalid, digest
from wb.parametric.kit import World
from wb.scene import SceneCheck
from wb.tasks import Scheduler
from wb.urban import civil, layout, observer, quality, relief
from wb.urban.flow import STREET_SIZE

PLAN = dict(
    size=[540, 400, 108],
    night=True,
    landmarks=[
        dict(name="东塔", size=[22, 18, 92], count=1, zone="east", type="building")
    ],
    lotM=23,
    coverage=0.4,
)
LAND = dict(
    axis="y",
    surface="grass",
    spine=[45, 54, 43, 55, 49],
    waterM=30,
    hills=[[12, 84, 68, 34], [86, 80, 76, 42]],
)
DS = [
    dict(center=[23, 50], plot=1, heightM=[30, 50]),
    dict(center=[75, 45], plot=0.9, heightM=[30, 50]),
]
ROAD = dict(
    along=[[15, 7], [34, 8], [66, 10], [83, 7]],
    across=[
        [15, 18, 6, 12],
        [31, 38, 7, -7],
        [52, 50, 12, 12],
        [72, 77, 10, -9],
        [89, 86, 6, 5],
    ],
    fly=3,
    liftM=8,
)


def test_grade_and_irregular_sites():
    data = relief.solve(
        PLAN, relief.validate(LAND, PLAN, "南北向河道和山坡"), ROAD, "高架立交"
    )
    net, g, fixed, lots = relief.allot(PLAN, DS, data)
    assert g["ramps"] == 2 and g["gradeSeparated"] == 4 and g["riverCrossings"] == 5
    nodes = g["nodesM"]
    assert sum(nodes[a][2] != nodes[b][2] for a, b, _ in g["edges"]) == 2
    for ramp in net["ramps"]:
        assert (
            ramp["grade"] <= 0.167
            and ramp["path"][0][2] == 8
            and ramp["path"][-1][2] == 0
        )
    assert net["hills"] and len(net["bearingRad"]) == len(lots) > 30
    assert len(set(round(n, 2) for n in net["bearingRad"])) > 5
    for (x, y, w, d, _), angle in zip(lots, net["bearingRad"]):
        u, v = math.cos(angle), math.sin(angle)
        pad = sh.Polygon(
            [
                (x + a * w * u / 2 - b * d * v / 2, y + a * w * v / 2 + b * d * u / 2)
                for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
        )
        assert data[2].buffer(0.001).covers(pad)

    def heights(scale):
        return [
            b[5]
            for b in layout.buildings(
                PLAN, DS, fixed, lots, dict(focusScale=scale, fill=1, front=1), 5
            )
        ]

    before, after = heights(1), heights(0.5)
    assert before[0] == after[0] == 92 and sum(after) < sum(before)
    w = World("test", PLAN["size"], "x")
    w.namespace = "compose"
    civil.assemble(
        w,
        PLAN,
        net,
        dict(
            mark="ivory",
            pavement="slate",
            kit=["lamp", "car", "tree", "bench"],
            spacingM=16,
            accent="neon_rose",
        ),
        fixed,
        5,
        {},
        STREET_SIZE,
        dict(deck="road", rail="brass", spacingM=3, markings=True),
    )
    assert SceneCheck().run(w.scene())["collision"] == "pass"


def test_horizontal_and_dry_valleys():
    land = dict(LAND, axis="x")
    with pytest.raises(Invalid, match="南北"):
        relief.validate(land, PLAN, "南北向河道")
    with pytest.raises(Invalid, match="排除"):
        relief.solve(PLAN, land, ROAD, "不要高架")
    flat = dict(ROAD, fly=0, liftM=0)
    for width in (18, 0):
        net, g, _, _, _ = relief.solve(PLAN, dict(land, waterM=width), flat, "不要高架")
        assert not g["gradeSeparated"] and not net["ramps"]
        assert g["riverCrossings"] == (5 if width else 0)
        assert net["centerM"][-1][0] == 540


def test_direct_review_and_consent():
    class Model:
        ready = True
        vision = False

        def request(self, role, action, guide, ctx, rec, *, images):
            assert role == "Q" and action == "assess"
            assert (
                [digest(b) for b in images] == rec["imageHashes"] == ctx["imageHashes"]
            )
            if "correction" not in ctx:
                return {}
            return dict(
                beauty=70,
                replan=True,
                spatial=80,
                observations=["山坡在北", "高架醒目", "地标被挡"],
                priority="塔楼遮挡",
                revision="降低邻楼",
                planting=1.2,
                railLight=0.4,
                focusScale=0.6,
                bankScale=0.8,
            )

    run = Scheduler(Model(), {})
    frames = {
        k: observer.png(np.full((3, 4, 3), i, dtype=np.uint8))
        for i, k in enumerate(("plan", "perspective", "reverse"))
    }
    assert quality.assess(run, "夜城", 1, frames)["mode"] == "metrics" and not run.calls
    run.model.vision = True
    with pytest.raises(Invalid, match="授权"):
        run.ask("B", "propose", "", {}, images=list(frames.values()))
    result = quality.assess(run, "夜城", 1, frames)
    assert (
        result["mode"] == "vision"
        and len(run.calls) == 2
        and result["focusScale"] == 0.6
    )
    assert "base64" not in str(run.calls)
    rows = [
        dict(step=1, pixelLoss=0.02, quality=result),
        dict(step=2, pixelLoss=0.04, quality=dict(result, beauty=95)),
    ]
    assert quality.rank(rows) == 1
    rows.append(dict(step=3, pixelLoss=0.03, quality=dict(mode="metrics")))
    assert quality.rank(rows) == 0 and rows[0]["loss"] == 0.02


def test_curve_relaxation_and_compass():
    with pytest.raises(Invalid, match="西北"):
        relief.validate(
            dict(LAND, hills=[[20, 14, 60, 18]]), PLAN, "西北和东北有绿色山坡"
        )
    request = dict(
        along=[[12, 7], [24, 9], [36, 8], [48, 10], [60, 9], [72, 8], [84, 7]],
        across=[
            [10, 18, 8, 22],
            [24, 34, 10, -26],
            [40, 52, 12, 28],
            [56, 68, 9, -24],
            [72, 84, 8, 20],
        ],
        fly=3,
        liftM=10,
    )
    s = Scheduler(None, {})
    text = "高架匝道连接两岸"
    with pytest.raises(Invalid, match="间距"):
        relief.solve(PLAN, LAND, request, text)
    roads, (net, graph, _, _) = relief.fit_network(s, PLAN, DS, LAND, request, text)
    assert len(net["roads"]) == 12 and graph["ramps"] == 2
    assert s.events[-1]["event"] == "curve_fit" and roads["liftM"] == 10
    assert [r[2] for r in roads["across"]] == [r[2] for r in request["across"]]
    for r in net["ramps"]:
        deck = sh.LineString(net["roads"][net["fly"]]["pointsM"])
        assert all(
            deck.distance(sh.Point(x, y)) > 8 or z == 10 for x, y, z in r["path"]
        )


def test_revise_preserves_terrain_and_recalculates_plots():
    class Model:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            if role == "B":
                return dict(spine=[34, 52, 43, 59, 51])
            assert role == "D" and ctx["terrain"]["spine"][0] == 34
            return ROAD

    source = dict(plan=PLAN, relief=dict(terrain=LAND), roads=ROAD, districts=DS)
    _, (net, graph, _, lots) = relief.revise(
        Scheduler(Model(), {}),
        source,
        "高架",
        dict(priority="岸线过直", revision="增加弯度"),
    )
    assert net["terrain"]["waterM"] == 30 and LAND["spine"][0] == 45
    assert net["terrain"]["spine"][0] == 34 and graph["ramps"] and lots


def test_repair_reversed_endpoints_and_bank_clearance():
    request = dict(
        ROAD,
        across=[
            [a, b[1], width, bow]
            for (a, _, width, bow), b in zip(ROAD["across"], reversed(ROAD["across"]))
        ],
    )
    run = Scheduler(None, {})
    aligned, (net, graph, _, _) = relief.fit_network(
        run, PLAN, DS, LAND, request, "高架"
    )
    assert aligned == ROAD and request != aligned and graph["ramps"] == 2
    assert any(e["event"] == "align_ports" for e in run.events)
    land = dict(
        LAND,
        axis="x",
        spine=[38, 46, 55, 63, 70],
        waterM=18,
        hills=[[18, 78, 95, 42], [82, 22, 90, 38]],
    )
    site = dict(PLAN, size=[430, 360, 100], landmarks=[])
    road = dict(
        along=[[12, 9], [24, 8], [38, 10], [52, 9], [66, 8], [80, 10], [91, 8]],
        across=[[20, 26, 8, 9], [52, 48, 8, -10], [75, 81, 8, 5]],
        fly=0,
        liftM=0,
    )
    shifted, _ = relief.fit_network(run, site, DS, land, road, "沿岸道路")
    assert (
        shifted["along"] != road["along"]
        and run.events[-1]["event"] == "bank_clearance"
    )


@pytest.mark.parametrize("kind", ["plain", "hills", "mountain", "coast"])
def test_site_seed_and_water(kind):
    import json

    from wb.urban import highland, site

    choice = dict(
        kind=kind, axis="y", side="low", river=kind == "plain", surface="grass"
    )
    t = site.choose(choice, PLAN, "", 278)
    assert t == site.choose(choice, PLAN, "", 278)
    assert t != site.choose(choice, PLAN, "", 113)
    road = dict(ROAD, fly=0, liftM=0)
    data = relief.solve(PLAN, t, road, "")
    net, _, fixed, lots = relief.allot(PLAN, DS, data)
    saved = json.loads(json.dumps(net))
    land = sh.box(0, 0, *PLAN["size"][:2])
    water = civil.river(saved, land)
    assert lots and water.symmetric_difference(data[3]).area < 1e-6
    assert data[2].intersection(water).area == 0
    if kind == "coast":
        assert water.covers(sh.Point(0, 200))
        assert all(sh.LineString(r["pointsM"]).disjoint(water) for r in net["roads"])

    def grid(n):
        surf = highland.Surface(PLAN["size"], n["terrain"], n["centerM"])
        surf.fit(n, PLAN["size"], fixed)
        return surf.grid

    assert np.ptp(grid(net)) > 0 and np.array_equal(grid(net), grid(saved))


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize("side", ["low", "high"])
def test_inland_ridges_can_coexist_with_coastal_water(axis, side):
    from wb.urban import site

    choice = dict(kind="coast", axis=axis, side=side, river=False, surface="grass")
    traits = dict(shore="海湾", upland="高处")
    text = "临海湾，高处有村落"
    with pytest.raises(Invalid, match="开阔水岸"):
        site.choose(dict(choice, kind="hills"), PLAN, text, 25, traits=traits)
    t = site.choose(choice, PLAN, text, 25, traits=traits)
    assert t == site.choose(choice, PLAN, text, 25, traits=traits)
    w, d, _ = PLAN["size"]
    sea = site.sea(t, w, d)
    assert t["hills"] and sea.area > 0 and not t["waterM"]
    for x, y, radius, _ in t["hills"]:
        assert sea.distance(sh.Point(x * w / 100, y * d / 100)) >= radius - 0.01
    assert site.choose(choice, PLAN, "海岸有山坡", 25)["hills"]
    assert not site.choose(choice, PLAN, "海岸无山坡", 25)["hills"]


@pytest.mark.parametrize(
    "direction,axis,side",
    [("东", "y", "high"), ("西", "y", "low"), ("南", "x", "low"), ("北", "x", "high")],
)
def test_site_river_coast(direction, axis, side):
    from wb.urban import site

    intent = direction + "侧临海的港口，有河道"
    choice = dict(kind="coast", axis=axis, side=side, river=True, surface="grass")
    with pytest.raises(Invalid):
        site.choose(dict(choice, axis="x" if axis == "y" else "y"), PLAN, intent, 278)
    terrain = site.choose(choice, PLAN, intent, 278)
    coast = site.sea(terrain, *PLAN["size"][:2])
    net, graph, usable, water, _ = relief.solve(
        PLAN, terrain, dict(ROAD, fly=0, liftM=0), intent
    )
    assert water.area > coast.area > 0 and usable.disjoint(water)
    for road in net["roads"]:
        assert sh.LineString(road["pointsM"]).distance(coast) > road["widthM"] / 2
