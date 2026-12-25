"""StreetGrade-1, StreetBrief-1 and Doorstep-1 contracts. WIR-C2, ENU m/rad."""

from copy import deepcopy

import numpy as np
import pytest

from tools.street_views import road_height, surfaces
from wb import shop_stations
from wb.common import Invalid
from wb.composition import (
    bearings,
    block,
    courts,
    doorstep,
    street_brief,
    street_edge,
    street_grade,
)
from wb.parametric.kit import COLORS, World
from wb.scene import SceneCheck


def case(axis, delta, corner=False, drift=0, n=2, edge="border", material="stone"):
    street = dict(
        kind="street",
        axis=axis,
        widthM=5,
        corner=corner,
        service=corner,
        riseM=delta,
        deck=material,
        planting="pine",
        driftM=drift,
        sides=dict(h="both"),
    )
    specs = dict(h=dict(count=n, size=[8, 7, 4.5], features=dict(building=1)))
    _, sides, props = block.distribute(street, specs, "")
    street["profileVersion"] = street_grade.VERSION
    plan = dict(size=[36, 44, 10], fixedSite=False)
    rows = []
    for ls in sides.values():
        reply = dict(
            lots=[
                [
                    l["id"],
                    "retail",
                    "open",
                    "none",
                    "left",
                    2.8,
                    "gable",
                    3,
                    "teal",
                    "none",
                    "hood",
                ]
                for l in ls
            ],
            finishes={l["id"]: ["brick", "slate", edge] for l in ls},
            doorsteps={l["id"]: ["garden", "left", "门外可坐"] for l in ls},
        )
        result = block.decisions(reply, ls)
        street_edge.finish(reply, result, street)
        rows.extend(doorstep.assign(reply, result, "门外可坐", street))
    return plan, specs, street, rows, props


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize(
    "delta,corner,drift,n",
    [(4, False, 0, 2), (-2, True, 0, 2), (-3, False, 5, 4), (0.352, True, -3, 4)],
)
def test_profile_support_on_world_mesh(axis, delta, corner, drift, n):
    inputs = case(axis, delta, corner, drift, n, edge="grove", material="road")
    b, p, poses = block.fit(*inputs)
    grade = b["grade"]
    points = np.array(grade["pointsM"])
    assert points[-1, 1] - points[0, 1] == pytest.approx(b["riseM"])
    assert 0 < abs(b["riseM"]) <= abs(delta) and b["riseM"] * delta > 0
    assert np.all(np.diff(points[:, 0]) > 0)
    assert np.max(np.abs(np.diff(points[:, 1]) / np.diff(points[:, 0]))) <= 0.100001
    if corner:
        assert points[1, 0] == pytest.approx(7)
        assert points[0, 1] == points[1, 1]
    assert all("gatePose" not in row for row in inputs[3])
    w = World("坡路", p["size"], "核对纵坡")
    w.namespace = "compose"
    network = courts.add(w, b, dict(surface="grass"))
    val = w.scene()
    SceneCheck().run(val)
    assert network["grade"] == grade
    objects = {o["id"]: o for o in val.data["objects"]}
    meshes = list(surfaces(val))
    assert b["edges"] and all(
        r["meshMatched"] for r in street_edge.verify(objects, b["edges"])
    )
    for row in b["lots"]:
        x, y, h, _ = poses["h"][row["index"]]
        assert road_height(meshes, np.array([x, y])) == pytest.approx(h, abs=2e-6)
        assert row["gatePose"][2] == h
        ev = doorstep.verify(objects, row)
        assert ev["meshMatched"] and ev["backedBenches"] == ev["planters"] == 1
        objects[row["courtId"]]["assetRef"] = "edited"
        assert doorstep.verify(objects, row) == dict(meshMatched=False)
    for a, c, z, t in courts.levels(b):
        u = (a + c) / 2
        v = b["centerM"] + block.offset(b["path"], u) + 0.53
        xy = [u, v] if axis == "x" else [b["acrossM"] - v, u]
        assert road_height(meshes, np.array(xy)) == pytest.approx((z + t) / 2, abs=2e-6)


def test_fixed_height_and_tight_approaches_preserve_grade_limit():
    p, specs, street, rows, props = case("x", -4)
    for size, expected in [
        ([12.4, 42, 6], 0),
        ([13.4, 42, 6], -0.1),
        ([38, 42, 5], -0.375),
    ]:
        b, q, _ = block.fit(
            dict(p, fixedSite=True, size=size), specs, street, rows, props
        )
        assert q["size"] == size
        assert b["riseM"] == pytest.approx(expected)
        assert b["grade"]["limited"]


@pytest.mark.parametrize("kind", ["border", "grove", "rock"])
@pytest.mark.parametrize("planting", ["broadleaf", "palm", "pine"])
def test_beds_are_bounded_and_replayable(kind, planting):
    assert set(street_edge.TOP + street_edge.WALL) <= COLORS.keys()
    args = case("y", -4, True, -4, 4, kind)
    args[2]["planting"] = planting
    b, _, _ = block.fit(*args)
    assert len(b["edges"]) == 6
    for e in b["edges"]:
        bed = street_edge.build(e)
        mesh, _ = bed.pack("bank")
        assert street_edge.build(e).pack("bank")[0].id == mesh.id
        x, y, z = np.array(mesh.mesh["positions"]).reshape(-1, 3).T
        assert x.min() > 0 and x.max() < e["lengthM"]
        assert (e["side"] * y).min() > 0 and (e["side"] * y).max() < e["depthM"]
        assert z.max() < e["heightM"]


def test_source_attribution_and_doorstep_boundaries():
    text = "下坡。店外坐，店内陈列。"
    _, _, street, rows, _ = case("x", -1)
    lots = {
        r["id"]: dict(
            entry="bench",
            outside="店外坐",
            inside=["店内陈列"],
            operation="goods",
            product="陶碗",
            character="深灰石材",
        )
        for r in rows
    }
    brief = dict(riseM=-1, slope="下坡", lots=lots)
    assert street_brief.verify(brief, rows, text)["version"] == street_brief.VERSION
    with pytest.raises(Invalid):
        street_brief.verify(dict(brief, riseM=0), rows, text)
    with pytest.raises(Invalid):
        street_brief.verify(dict(brief, slope="上坡"), rows, text)
    r = deepcopy(rows[0])
    r["brief"] = lots[r["id"]]
    reply = dict(doorsteps={r["id"]: "right"})
    assert doorstep.assign(reply, [r], text, street)[0]["doorstep"]["hand"] == "right"
    for change in (
        dict(gate="wall"),
        dict(wing="porch"),
        dict(wing="bay"),
        dict(goods="drums"),
    ):
        with pytest.raises(Invalid):
            doorstep.assign(reply, [dict(r, **change)], text, street)
    with pytest.raises(Invalid):
        doorstep.assign(reply, [], text, street)
    r["brief"]["inside"] = ["编造"]
    with pytest.raises(Invalid):
        street_brief.verify(brief, rows, text)


def test_exhibit_rejects_unsupported_profiles():
    box = ["box", "teal", 190, 115, 180, "disc"]
    layer = ["round", "ivory", 180, 108, 130, "none"]
    assert shop_stations.validate(dict(name="瓶", layers=[box, layer, box]))
    for layers in (
        [box] * 3,
        [box, box, layer[:-1] + ["ribs"]],
        [box, layer, box] * 4,
        [box, layer, ["box", "cream", 100, 24, 70.2, "none"]],
    ):
        with pytest.raises(Invalid):
            shop_stations.validate(dict(name="瓶", layers=layers))


def test_optional_verge_recovery_retains_unrelated_meshes():
    from types import SimpleNamespace

    from wb.scene import Conflict

    b, p, _ = block.fit(*case("x", 2, edge="rock"))
    w = World("坡路", p["size"], "边缘修复")
    w.namespace = "compose"
    courts.add(w, b, dict(surface="grass"))
    val = w.scene()
    val.data["settings"].update(layoutRef="original", parametric=dict(design=b))
    ids = [e["objectId"] for e in b["edges"]]
    objects = {o["id"]: o for o in val.data["objects"]}
    objects[ids[0]]["transform"]["translationM"][2] = -3
    with pytest.raises(Conflict) as caught:
        SceneCheck().run(val)
    run = SimpleNamespace(log=lambda *a, **kw: None, warnings=[])
    kept, _ = street_edge.recover(run, val, caught.value)
    actual = {o["id"]: o for o in kept.data["objects"]}
    assert set(objects) - set(actual) == {ids[0]}
    assert all(o == objects[k] for k, o in actual.items())
    assert run.warnings and len(b["edges"]) == 4
    assert all(
        e["meshMatched"]
        for e in street_edge.verify(
            actual, kept.data["settings"]["parametric"]["design"]["edges"]
        )
    )
    with pytest.raises(Conflict):
        street_edge.recover(
            run, val, Conflict("COLLISION", ["road_0001", "floor_0001"])
        )


def test_retail_assignment_keeps_sales_out_of_manufacturing():
    from types import SimpleNamespace

    from wb import shop_program, street_life

    def propose(run, role, action, guide, ctx, check, task, alternative):
        if guide == shop_program.GUIDE:
            assert "mechanic" not in ctx["stations"]
            r = dict(
                use="shop",
                line=["mechanic"],
                side="left",
                counter="show",
                seats=0,
                samples="杯",
            )
            with pytest.raises(Invalid):
                check(r)
            return check(dict(r, line=["sort"]))
        assert guide == shop_program.SAMPLE_GUIDE
        return check(
            dict(
                models=[
                    dict(name="不合格", layers=[]),
                    dict(
                        name="杯",
                        layers=[
                            ["round", "oak", 105, 96, 130, 1],
                            ["round", "ivory", 110, 101, 16, 1],
                        ],
                    ),
                ]
            )
        )

    run = SimpleNamespace(
        model=SimpleNamespace(trade_floor=True, shop_program=True, street_design=True),
        log=lambda *a, **kw: None,
        ask=lambda *a: dict(issues=[], **{"pass": True}),
        warnings=[],
    )
    row = dict(
        id="h_1",
        brief=dict(operation="goods"),
        mode="retail",
        sizeM=[8, 7, 4],
        goods="none",
    )
    street_life.select(run, None, row, dict(name="餐具店"), "单层餐具店", propose)
    assert row["fitout"]["models"][0]["name"] == "杯" and run.warnings


def test_semantic_product_layers_keep_real_scale():
    parts = [
        ["瓶身", "bulb", "teal", 200, 160, 280, "none"],
        ["瓶颈", "round", "gold", 52, 52, 110, "none"],
        ["瓶盖", "box", "ivory", 67, 67, 36, "label"],
    ]
    product = shop_stations.sections(dict(parts=parts), "试制瓶")
    assert product["sections"] == ["瓶身", "瓶颈", "瓶盖"]
    assert product["layers"] == [l[1:] for l in parts]
    with pytest.raises(Invalid):
        shop_stations.sections(dict(parts=[l[1:] for l in parts]), "缺部件名")


@pytest.mark.parametrize(
    "direction,axis,side",
    [
        ("west", "x", "north"),
        ("east", "x", "north"),
        ("north", "y", "west"),
        ("south", "y", "west"),
    ],
)
@pytest.mark.parametrize("change", ["up", "down"])
def test_compass_from_intent_and_world(direction, axis, side, change):
    plan, specs, street, rows, props = case("x", 3)
    text = f"going {direction} {change}, {side} house and seating"
    request = dict(
        toward=direction,
        change=change,
        route=f"{direction} {change}",
        locations={"h_2": [side, side + " house"]},
        space="garden",
        place="seating",
        edge=side,
    )
    a = bearings.verified(request, ["h_1", "h_2"], text)
    rows[0]["brief"] = dict(entry="garden", outside="seating")
    street, lines = bearings.apply(street, {v["side"]: [v] for v in rows}, a)
    assert lines[1][0]["id"] == "h_2" and lines[-1][0]["brief"]["entry"] == "none"
    b, p, poses = block.fit(plan, specs, street, lines[1] + lines[-1], props)
    assert b["axis"] == axis and b["pocket"]["request"]["side"] == 1
    expected = (direction in ("east", "north")) == (change == "up")
    assert b["riseM"] * (1 if expected else -1) > 0
    world = World("地块与路边休憩地", p["size"], "方位核对")
    world.namespace = "compose"
    courts.add(world, b, dict(surface="grass"))
    scene = world.scene()
    SceneCheck().run(scene)
    obs = {o["id"]: o for o in scene.data["objects"]}
    for lot in b["lots"]:
        key = lot["id"]
        lot["objectId"] = key
        obs[key] = dict(transform=dict(translationM=poses["h"][lot["index"]][:3]))
    result = bearings.measure(b, obs, True)
    assert result["slopeMatched"] and result["restArea"]["benches"] == 2
    assert result["lots"][0]["actual"] == side and all(
        t["matched"] for t in result["lots"]
    )
    obs["h_2"] = obs["h_1"]
    obs[b["pocket"]["objectId"]]["assetRef"] = "changed"
    changed = bearings.measure(b, obs, False)
    assert not changed["slopeMatched"] and not changed["restArea"]["meshMatched"]
    assert not changed["lots"][0]["matched"]


def test_bearing_conflicts_and_fixed_site():
    text = "east up, east side garden"
    req = dict(
        toward="east",
        change="up",
        route="east up",
        locations={},
        space="rest",
        place="garden",
        edge="east",
    )
    with pytest.raises(Invalid):
        bearings.verified(req, [], text)
    with pytest.raises(Invalid):
        bearings.verified(dict(req, edge="none", route="fake"), [], text)
    p, specs, street, rows, props = case("x", 0)
    street["bearings"] = bearings.verified(
        dict(req, edge="none", change="none"), [], text
    )
    p.update(fixedSite=True, size=[14, 46, 10])
    b, _, _ = block.fit(p, specs, street, rows, props)
    assert not b.get("pocket") and b["street"]["bearings"]["place"] == "garden"
