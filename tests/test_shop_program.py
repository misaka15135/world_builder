"""ShopProgram-1. Local ENU metres. Sample layer dimensions in millimetres."""

from types import SimpleNamespace

import pytest

from wb import architecture, components, geometry, street_life
from wb import shop_program as shop
from wb.common import Invalid
from wb.component_edit import preflight


def recipe(size, side, ops, counter="show", mode="retail"):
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
    item = dict(name="制作展售厅")
    f = shop.validate(
        dict(
            use="shop",
            line=ops,
            side=side,
            seats=min(4, int((size[1] - 3.68) / 0.64)),
            counter=counter,
            samples="器皿",
            quote=item["name"],
        ),
        item,
        dict(maxSeats=4, maxUnits=6),
    )
    f["models"] = shop.profiles(
        dict(
            models=[
                dict(
                    name="器皿",
                    layers=[
                        ["round", "oak", 320, 280, 78, 1],
                        ["bulb", "teal", 300, 260, 272, 2],
                        ["box", "ivory", 280, 220, 30, 2],
                    ],
                )
            ]
        )
    )
    if "exhibit" in ops:
        from wb import shop_stations

        f["exhibit"] = shop_stations.validate(
            dict(
                name="立式成品",
                layers=[
                    ["box", "teal", 600, 420, 450, "disc"],
                    ["bulb", "oak", 560, 350, 500, "none"],
                    ["box", "teal", 80, 70, 340, "ribs"],
                    ["box", "cream", 110, 80, 210, "label"],
                ],
            )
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
            fitout=f,
        ),
    )


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize(
    "size", [(6.8, 5.5, 3.6), (7, 6.72, 4), (8, 7, 4.2), (14, 13, 5)]
)
def test_reserved_floor(size, side):
    n = min(6, int((size[1] - 1.56) / 1.72))
    kinds = list(shop.STATIONS)
    for i, op in enumerate(kinds):
        r = recipe(
            size,
            side,
            (kinds * 2)[i : i + n],
            list(shop.COUNTERS)[i % 3],
            ("work", "retail")[i % 2],
        )
        if size[0] >= 10:
            r["streetFront"]["fitout"].update(
                display="dense", island=("sales", "bench")[i % 2]
            )
        c = components.restore(r)
        preflight(c)
        for path, v in zip(c.index.paths, c.cells):
            if v[5] + v[8] / 2 > 0.16001 and v[5] - v[8] / 2 < 2.13:
                assert abs(v[3]) - v[6] / 2 >= 0.45 - 1e-6, path


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
@pytest.mark.parametrize(
    "ops,mode",
    [
        (list(shop.STATIONS)[:5], "work"),
        (list(shop.STATIONS)[5:9], "retail"),
        (list(shop.STATIONS)[9:12], "retail"),
        (list(shop.STATIONS)[12:], "retail"),
    ],
)
def test_rebuild_and_measure(ops, mode):
    r = recipe((11, 11, 4), "right", ops, mode=mode)
    r["streetFront"]["fitout"].update(display="dense", island="sales")
    c = components.restore(r)
    asset, _, report = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    m = components.attach(c, asset).mesh
    assert (
        components.binding(components.restore(r), m)["spans"]
        == m["components"]["spans"]
    )
    front = r["streetFront"]
    measured = street_life.measure(m, front)
    assert len(measured["centerIslands"]) == 1
    assert (
        report["streetFront"]["indoorCounters"] == 1
        and report["streetFront"]["displayParts"] > 0
    )
    assert (
        not report["blocked"]
        and measured["centerClearM"] == measured["throughBandM"] == 0.9
    )
    assert measured["units"] == measured["plannedUnits"] == len(ops)
    assert (
        measured["racks"] == 1
        and measured["customerCounter"]["centerM"][1] < 0
        and measured["sampleParts"] > 40
    )
    path = next(
        k
        for k in m["components"]["spans"]
        if k.endswith(("/mirrorGlass1", "/shear1", "/pegboard1", "/brewer1"))
    )
    del m["components"]["spans"][path]
    assert street_life.measure(m, front)["units"] == len(ops) - 1


def test_retry_after_unsupported():
    calls = []

    def propose(run, role, action, guide, ctx, check, task, alternative):
        calls.append(guide)
        if guide == shop.GUIDE:
            return check(
                dict(
                    use="shop",
                    line=["work"],
                    side="left",
                    counter="pickup",
                    seats=1,
                    samples="器皿",
                    quote="制作展售厅",
                )
            )
        if guide == shop.SAMPLE_GUIDE:
            return alternative(Invalid("bad layers"))
        return check(dict(use="none"))

    run = SimpleNamespace(
        model=SimpleNamespace(trade_floor=True, shop_program=True),
        ask=lambda *args: {"pass": True, "issues": []},
        log=lambda *a, **kw: None,
        warnings=[],
    )
    row = dict(id="test", sizeM=[9, 7, 4], mode="work", goods="none")
    street_life.select(run, None, row, dict(name="制作展售厅"), "", propose)
    assert row["fitout"]["models"] == [] and len(calls) == 3 and len(run.warnings) == 1
    for plan in [
        dict(levels=2, rooms=["hall", "hall"]),
        dict(levels=1, rooms=["bedroom"]),
    ]:
        front = {}
        street_life.prepare(dict(plan=plan), row, front)
        assert "fitout" not in front
    for protected in (dict(subdivision={"level1": [1]}), dict(fittings=[["desk"]])):
        front = {}
        street_life.prepare(
            dict(plan=dict(levels=1, rooms=["hall"]), **protected), row, front
        )
        assert "fitout" not in front


@pytest.mark.parametrize(
    "layer",
    [
        ["bulb", "blue", 80, 30, 50, 2],
        ["box", "ivory", 80, 30, 50, True],
        ["box", "ivory", 80, 30, 291, 1],
        ["round", "ivory", 320, 50, 60, 4],
    ],
)
def test_invalid_profile(layer):
    with pytest.raises(Invalid):
        shop.profiles(
            dict(
                models=[
                    dict(name="样品", layers=[["box", "oak", 65, 40, 100, 1], layer])
                ]
            )
        )


def test_layered_display_binding():
    from wb import exhibit

    r = recipe((10, 8, 4.2), "left", ["exhibit", "sort"])
    f = r["streetFront"]["fitout"]
    f["exhibit"] = exhibit.validate(
        dict(
            sizeMM=[1200, 900, 180],
            parts=[
                ["环", "ring", "ink", 0, 0, 400, 300],
                ["体", "waist", "oak", 420, 0, 800, 750],
                ["边", "rise", "red", 0, 0, 320, 600],
                ["轴", "fall", "steel", 800, 0, 1200, 900],
                ["钮", "oval", "gold", 210, 280, 275, 350],
            ],
        ),
        "展品",
    )
    projection = exhibit.projection(f["exhibit"])
    assert len(projection) == 36 and all(len(row) == 48 for row in projection)
    assert set("".join(projection)) == set(".ABCDE")
    assert f["exhibit"]["layers"] == [0, 0, 1, 0, 2]
    c = components.restore(r)
    preflight(c)
    asset, _, _ = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    m = components.attach(c, asset).mesh
    assert (
        components.binding(components.restore(r), m)["spans"]
        == m["components"]["spans"]
    )
    measured = street_life.measure(m, r["streetFront"])
    assert measured["units"] == measured["plannedUnits"] == 2
