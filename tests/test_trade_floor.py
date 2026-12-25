"""TradeFloor and StreetPath contracts, local ENU metres and radians."""

from types import SimpleNamespace

import numpy as np
import pytest

from tools.street_views import road_height, surfaces
from wb import architecture, components, geometry, street_life, trade_floor
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition import block, courts
from wb.parametric.kit import World
from wb.scene import SceneCheck


def design(steps, stock, size, side="left", mode="retail", screen=False):
    plan = dict(
        levels=1,
        bays=3,
        sides=2,
        door=True,
        windows=True,
        trim="simple",
        roof="flat",
        wall="cream",
        accent="stone",
        floor="oak",
        roofColor="tile",
        stairs="east",
        rooms=["hall"],
    )
    fit = trade_floor.validate(
        dict(
            use="craft",
            steps=steps,
            side=side,
            stock=stock,
            screen=screen,
            quote="单层制作间",
        ),
        trade_floor.capacity(size),
    )
    return dict(
        sizeM=list(size),
        plan=plan,
        streetFront=dict(
            version="Frontage-1",
            mode=mode,
            color="teal",
            goods="none",
            rearDoor=True,
            shade="cloth",
            fitout=fit,
        ),
    )


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize(
    "size", [(6.8, 5.5, 3.6), (7.8, 6.5, 4.2), (8, 7.9, 4), (10, 8.4, 4.1), (14, 13, 5)]
)
def test_equipment_and_clear_strip(side, size):
    cap = trade_floor.capacity(size)
    for i, step in enumerate(trade_floor.PROCESSES):
        r = design(
            [step] * cap["maxStations"],
            list(trade_floor.STOCK)[i % 4],
            size,
            side,
            ("retail", "work")[i % 2],
            cap["canScreen"],
        )
        c = components.restore(r)
        preflight(c)
        for k, v in zip(c.index.paths, c.cells):
            assert not k.startswith("structure/stairs/")
            if v[5] + v[8] / 2 > 0.16001 and v[5] - v[8] / 2 < 2.13:
                assert abs(v[3]) - v[6] / 2 >= 0.45 - 1e-6, k


@pytest.mark.parametrize(
    "steps,stock",
    [
        (["cut", "stitch"], "cloth"),
        (["draft", "paint"], "paper"),
        (["plane", "join"], "wood"),
        (["throw"], "clay"),
    ],
)
@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
def test_real_workbench_spans(steps, stock):
    r = design(steps, stock, (12, 8, 4.3), screen=stock == "cloth")
    c = components.restore(r)
    asset, _, report = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    m = components.attach(c, asset).mesh
    assert (
        components.binding(components.restore(r), m)["spans"]
        == m["components"]["spans"]
    )
    measured = street_life.measure(m, r["streetFront"])
    assert not report["blocked"] and measured["throughBandM"] == 0.9
    assert set(measured["operations"].values()) == set(steps)
    assert measured["finishing"] == 1 and measured["sampleWalls"] == 1
    assert measured["racks"] == 1 and measured["screens"] == int(stock == "cloth")
    if "stitch" in steps:
        del m["components"]["spans"]["level1/open/craftBench2/needleBar1"]
        assert street_life.measure(m, r["streetFront"])["units"] == 1


def test_reject_incompatible_kit_even_with_matching_quote():
    logs = []
    calls = []

    def review(role, action, guide, ctx):
        assert (role, action) == ("F", "check")
        calls.append(ctx["proposed"])
        return {"pass": False, "issues": ["不属于该行业"]}

    def propose(run, role, action, guide, ctx, check, task, **kw):
        with pytest.raises(Invalid, match="不属于该行业"):
            check(
                dict(
                    use="repair",
                    side="left",
                    quote="器皿造型",
                    line=2,
                    waiting=1,
                    pickup=False,
                )
            )
        return check(dict(use="none"))

    run = SimpleNamespace(
        model=SimpleNamespace(trade_floor=True),
        ask=review,
        log=lambda event, **data: logs.append((event, data)),
    )
    row = dict(id="test", sizeM=[8, 7, 4], mode="work", goods="none")
    street_life.select(run, None, row, dict(name="器皿造型", detail=""), "", propose)
    assert len(calls) == 1 and "fitout" not in row and not logs[0][1]["accepted"]
    with pytest.raises(Invalid):
        design(["paint"], "paper", (6.8, 5.5, 3.8), screen=True)
    with pytest.raises(Invalid):
        design(["cut", "paint"], "paper", (6.8, 5.5, 3.8))


@pytest.mark.parametrize("axis,drift", [("x", 9), ("y", -9), ("x", -20), ("y", 20)])
def test_skew_curb_gate_corridor_and_rear_lane(axis, drift):
    specs = dict(h=dict(count=4, size=[9, 9, 6], features={"building": 1}))
    street = dict(
        kind="street",
        widthM=5,
        corner=True,
        service=True,
        deck="stone",
        riseM=2,
        driftM=drift,
        planting="pine",
        sides={"h": "both"},
        axis=axis,
    )
    _, lines, props = block.distribute(street, specs, "")
    lots = [
        r
        for rows in lines.values()
        for r in block.decisions(
            dict(
                lots=[
                    [
                        item["id"],
                        "home",
                        "wall",
                        "none",
                        "left",
                        3,
                        "gable",
                        3,
                        "pine",
                        "none",
                        "none",
                    ]
                    for item in rows
                ]
            ),
            rows,
        )
    ]
    lots.pop()
    lots[-1]["pocket"] = "garden" if drift > 0 else "rest"
    specs["h"]["count"] = 3
    p = dict(size=[46, 46, 8], fixedSite=False)
    b, q, poses = block.fit(p, specs, street, lots, props)
    assert block.fit(dict(p, fixedSite=True), specs, street, lots, props) is None
    path = b["path"]
    assert abs(path["driftM"]) <= 0.24 * (b["alongM"] - 7) + 1e-6
    w = World("sample", q["size"], "skew")
    network = courts.add(w, b, dict(surface="grass"))
    assert b["pocket"]["objectId"] and b["pocket"]["use"] == lots[-1]["pocket"]
    assert network["path"] == path and network["riseM"] == 0.375
    val = w.scene()
    SceneCheck().run(val)
    meshes = list(surfaces(val))
    road = [r for r in meshes if r[0]["kind"] == "road"]
    for lot in b["lots"]:
        x, y, z, yaw = poses["h"][lot["index"]]
        assert z == pytest.approx(road_height(meshes, np.array([x, y])))
        u = x if axis == "x" else y
        v = b["centerM"] + block.offset(path, u)
        pos = np.array([u, v] if axis == "x" else [b["acrossM"] - v, u])
        # Sample may be in the recessed 12 mm mortar bed.
        assert z == pytest.approx(road_height(road, pos), abs=0.012001)
        direction = np.array([-np.sin(yaw), np.cos(yaw)])
        edge = pos + direction * (b["walkM"] + lot["apronM"])
        assert np.allclose(edge, lot["gatePose"][:2])
        back = np.array([x, y]) + direction * (4.5 + lot["rearDepthM"] + 2)
        assert z == pytest.approx(road_height(road, back))
        box = next(block.corridors(b, (pos - 0.1, pos + 0.1)))
        assert box[0] < pos[0] < box[3] and box[1] < pos[1] < box[4]
        assert box[4 if axis == "x" else 3] - box[1 if axis == "x" else 0] < 5.05


def test_furniture_scope_rules():
    from wb.furniture_brief import check_ownership

    scope = dict(owner="工作室", others=["二层书店", "食堂"], scope="入口设书店接待台")
    check_ownership(scope, [dict(name="书店")], [])
    check_ownership(scope, [dict(name="制作间")], [dict(room="")])
    with pytest.raises(Invalid, match="邻栋"):
        check_ownership(scope, [], [dict(room="食堂")])


def test_camera_binding_and_isolation():
    from tools.lit_views import prepare
    from wb.parametric.kit import Mesh

    w = World("shop", [10, 10, 10], "sample")
    m = Mesh()
    m.box("stone", [0, 0, 0.5], [1, 1, 1])
    w.define("sample", m)
    obj = w.put("sample", [3, 3, 0], "world")
    w.put("sample", [7, 3, 0], "world")
    scene = w.scene()
    doc = dict(contentHash="current", axes={}, units={})
    name = obj + "-left"
    camera = dict(eyeM=[1, 2, 2], aimM=[3, 3, 1], hfovDeg=82, isolated=True)
    manifest = dict(sourceHash="current", tool="LotViews-1", views={name: camera})
    job = prepare(doc, scene, manifest, [name])
    assert [o["id"] for o in job["objects"]] == [obj]
    assert job["settings"]["views"][0]["eyeM"] == camera["eyeM"]
    with pytest.raises(Invalid):
        prepare(doc, scene, dict(manifest, sourceHash="stale"), [name])
    with pytest.raises(Invalid):
        prepare(doc, scene, manifest, ["../x"])
