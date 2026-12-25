"""C2.35. Static process sites and scoped additions in WIR-C2, ENU metres."""

import math
import random
from copy import deepcopy

import pytest
import shapely as sh

from tests.test_furniture_brief import setup
from tests.test_massing import test_wing_solids as check_solids
from wb import components
from wb.common import Invalid
from wb.component_edit import apply, localize_additions, preflight, selected_children
from wb.geometry import validate_mesh
from wb.scene import solids
from wb.urban import civil, commons, envelope, millrace, section, terraces, vernacular
from wb.urban.forms import Shapes


@pytest.mark.parametrize(
    "body,cap", [("furnace", "rim"), ("kiln", "rim"), ("kiln", "dome")]
)
def test_process_section(body, cap):
    target = section.check(dict(body=body, cap=cap, reason="容纳竖向炉膛或拱形火室"))
    check_solids(body, cap)
    section.enforce(envelope.validate(section.fallback(target), True), target)
    with pytest.raises(Invalid):
        section.compatible(body, "hip")
    with pytest.raises(Invalid):
        section.enforce(
            [
                dict(
                    wings=[
                        [50, 60, 90, 80, 100, cap, body],
                        [50, 10, 60, 20, 60, "hip"],
                    ]
                )
            ],
            target,
        )


@pytest.mark.parametrize("river_x", [20, 80])
def test_tailrace_reservations(river_x):
    net = dict(
        terrain=dict(waterM=8),
        centerM=[[river_x, 0], [river_x, 100]],
        rural=dict(lotsM=[]),
        plazas=[[39, 40, 61, 60]],
        openBlocksM=[],
        bridges=[],
        roads=[
            dict(
                widthM=3,
                pointsM=[
                    [river_x + (11 if river_x == 20 else -11), 0],
                    [river_x + (11 if river_x == 20 else -11), 100],
                ],
            )
        ],
        radiusM=0,
    )
    recipe = dict(
        wings=[[50, 50, 100, 100, 100, "gable"]],
        apparatus=dict(sizeM=[18, 14, 12], kind="paddles"),
    )

    def design():
        return millrace.design(
            net,
            [100, 100, 35],
            [[recipe]],
            [(dict(type="building", name="作坊", size=[18, 14, 12]), 50, 50, 0)],
            set(),
        )

    (row,) = design()
    assert row["connected"] and row["underRoadM"] == pytest.approx(3)
    assert row["outward"] == (1 if river_x == 80 else -1)
    assert (
        millrace.channel(row)
        .intersection(civil.river(net, sh.box(0, 0, 100, 100)))
        .area
        > 0
    )
    net["openBlocksM"] = [[33, 0, 36, 100], [64, 0, 67, 100]]
    assert design() == [dict(name="作坊", connected=False)]
    net["radiusM"] = 25
    assert not design()


@pytest.mark.parametrize("separate", [True, False])
def test_scoped_room_additions(separate):
    recipe = setup([], level=2, reverse=True)
    rooms = recipe["subdivision"]["level2"]
    for r in rooms:
        r["fixture"] = "bed"
    original = components.restore(recipe)
    children = [dict(id=r["id"], name=r["name"], kind="room") for r in rooms]
    ids = [r["id"] for r in rooms]
    items = [
        dict(kind="nightstand", color="oak", side="free", near=k + "/bed1")
        for k in (ids if separate else ids[:1])
    ]
    patch = dict(child=ids, add=items)
    keys = selected_children("level2", children, "各加一个床头柜", patch)
    changes = {key: deepcopy(patch) for key in keys}
    localize_additions(changes, keys, original.index.nodes)
    for k in keys:
        (row,) = changes[k]["add"]
        assert row["near"] == k + "/bed1"
        apply(recipe, k, changes[k])
    result = components.restore(recipe)
    preflight(result)
    delta = components.difference(original, result)
    assert all(any(p.startswith(k + "/extra1/") for p in delta) for k in ids)
    assert all(any(p.startswith(k + "/extra1/") for k in ids) for p in delta)
    assert components.restore(deepcopy(recipe)).cells == result.cells
    changes[keys[0]]["add"][0]["near"] = "level1/room1/bed1"
    with pytest.raises(Invalid):
        localize_additions(changes, keys, original.index.nodes)
    children[0]["kind"] = "stair"
    with pytest.raises(Invalid):
        selected_children("level2", children, "", dict(child=ids, add=items))


@pytest.mark.parametrize("kind,count", [("well", 3), ("tree", 7), ("court", 18)])
def test_common_signals_and_siting(kind, count):
    text = "河岸有住宅围着公共中心"
    brief = dict(homes=count, clusters=1, common=kind, watercourse="河岸", quote=text)
    assert vernacular.rural(brief, text) == brief
    with pytest.raises(Invalid):
        vernacular.rural(dict(brief, watercourse="缺失原文"), text)
    with pytest.raises(Invalid):
        vernacular.rural(dict(brief, pattern="linear"), text)
    p = dict(rural=brief, size=[200, 200, 25], lotM=14)
    ds = [dict(center=[50, 50])]
    road = sh.box(8, 12, 11.75, 190)
    free = sh.box(12, 12, 190, 190)
    assert not commons.reserve(p, ds, sh.box(12, 12, 16, 16), road, random.Random(1))
    lots, angles, path, row = commons.reserve(p, ds, free, road, random.Random(1))
    assert count == len(lots) == row["homes"]
    x, y = row["centerM"]
    access = sh.LineString(path["pointsM"])
    assert road.distance(access) < 0.001 and commons.footprint(row).intersects(access)
    pads = []
    for (a, b, w, d, _), yaw in zip(lots, angles):
        pad = sh.Polygon(terraces.pad(a, b, yaw, w, d))
        assert free.covers(pad) and pad.distance(access) > 0.85
        assert not pad.intersects(commons.footprint(row))
        assert not any(pad.intersects(v) for v in pads)
        assert (x - a) * math.sin(yaw) - (y - b) * math.cos(yaw) == pytest.approx(
            math.hypot(x - a, y - b)
        )
        pads.append(pad)
    m = Shapes()
    commons.build(m, row, 25, "sand")
    asset, slots = m.pack("village")
    xyz = validate_mesh(asset.mesh, len(slots))
    solids(asset.mesh, xyz)


def test_public_site_ownership_and_material_bed():
    from wb import open_land

    text = "四户围着公地"
    row = dict(
        rural=dict(homes=4, clusters=1, common="court", commonArea="公地", quote=text)
    )
    assert vernacular.settlement(row, text, [dict(name="公地", use="yard")])
    with pytest.raises(Invalid):
        vernacular.settlement(row, text, [dict(name="公地", use="forest")])
    assert open_land.stock_bed("rust", "clay") == "sand"
    assert open_land.stock_bed("stone", "stone") == "slate"
    assert open_land.stock_bed("slate", "sand") is None
    m = Shapes()
    receipt = open_land.yard(
        m,
        dict(equipment="heap", stock="rust", paving="clay", rows=3),
        18,
        15,
        random.Random(5),
    )
    assert receipt["stockBed"] == "sand" and receipt["units"] == len(
        m.blocks["sand"]
    ) == len(m.blocks["rust"])
    asset, slots = m.pack("stock")
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))


@pytest.mark.parametrize("kind,count", [("sails", 5), ("paddles", 12)])
def test_independent_blades(kind, count):
    import numpy as np

    from wb.group_edit import modify

    drive = dict(kind=kind, count=count, finish="oak")
    brief = section.check(dict(reason="传动", body="auto", cap="auto", apparatus=drive))
    row = envelope.validate(section.fallback(brief), True)[0]
    recipe = dict(row, apparatus=dict(drive, version="Apparatus-1", sizeM=[18, 12, 19]))
    model = envelope.build(recipe, 2, 0)
    old, slots = model.pack("mill", "compose")
    obj = dict(assetRef=old.id, materialSlots=list(slots), geometry={})
    assets = {old.id: old}
    form = dict(recipe=recipe, levels=2, mirror=0, budget=3000000)
    modify(obj, assets, form, dict(blade="iron"), {})
    assert "separateBlade" not in recipe["apparatus"]
    after = assets[obj["assetRef"]]
    names = {p["name"]: p["slot"] for p in after.mesh["parts"]}
    assert obj["materialSlots"][names["blade"]] == "iron"
    assert obj["materialSlots"][names["oak"]] == "oak"
    assert (
        sum(p["count"] for p in after.mesh["parts"] if p["name"] == "blade")
        == count * 36
    )

    def vertices(a):
        return sorted(map(tuple, np.reshape(a.mesh["positions"], (-1, 3))))

    assert vertices(after) == vertices(old)
    modify(obj, assets, obj["geometry"]["envelope"], dict(blade="bronze"), {})
    assert obj["assetRef"] == after.id
    assert obj["materialSlots"][names["blade"]] == "bronze"
