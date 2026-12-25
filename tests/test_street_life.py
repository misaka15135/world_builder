"""StreetLife-2 & Reach-3. WIR-C2 local metres, ENU coordinates."""

from types import SimpleNamespace

import pytest

from wb import architecture, components, geometry, street_life, watershed
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition.block import variant


@pytest.mark.parametrize("swap", [True, False])
def test_joint_capacity_after_two_areas_share_a_bank(swap):
    # The entire opposite bank is requested, so reserving just the northern
    # half for the last use is insufficient. The intersection must survive.
    a, b, end = ("north", "south", "east") if swap else ("west", "east", "north")
    rows = [(0, 0, (), (i, j)) for j in reversed(range(4)) for i in range(4)]
    areas = [dict(zone=z, share=q) for z, q in [(a, 4), (b, 3), (b, 5), (end, 4)]]
    groups = []
    for i, area in enumerate(areas):
        take = area["share"]
        watershed.allocate(
            rows, 4, swap, take, area["zone"], areas[i + 1 :], len(rows) - take
        )
        groups.append([r[3] for r in rows[:take]])
        rows = rows[take:]
    assert all(i < 2 for i, j in groups[0])
    assert all(i >= 2 for i, j in groups[1] + groups[2])
    assert all(j >= 2 for i, j in groups[-1])
    assert len({k for g in groups for k in g}) == 16


def test_infeasible_longitudinal_demand_yields_to_bank():
    rows = [(0, 0, (), (i, j)) for i in (3, 2, 1) for j in (0, 3)]
    watershed.allocate(rows, 4, False, 4, "east", [dict(zone="north", share=2)], 2)
    assert all(r[3][0] >= 2 for r in rows[:4])
    assert sum(r[3][1] >= 2 for r in rows[4:]) == 1


def fitout(use, side="left", size=(9, 7, 4.3), handoff="rear"):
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
    cap = street_life.limits(size)
    row = dict(
        mode="retail",
        roof="parapet",
        bays=3,
        goods="none",
        color="teal",
        shade="cloth",
        rearDepthM=2.8,
        hand=side,
        sizeM=size,
        id="example",
    )
    item = dict(name="服务工作间", detail="按用途经营", count=1)
    answer = dict(
        use=use,
        side=side,
        line=cap["maxLine"],
        waiting=cap["maxSeats"],
        pickup=True,
        handoff=handoff,
        quote="服务工作间",
    )

    def choose(run, role, action, guide, ctx, check, task, **kw):
        assert role == "E"
        with pytest.raises(Invalid):
            check(dict(answer, line=cap["maxLine"] + 1))
        with pytest.raises(Invalid):
            check(dict(answer, quote="相邻另一间"))
        return check(answer)

    street_life.select(SimpleNamespace(), None, row, item, "", choose)
    return variant(dict(sizeM=list(size), plan=plan), row, item)


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("use", ["wash", "repair", "parcel"])
@pytest.mark.parametrize("size", [(6.8, 5.5, 3.6), (8.5, 6.6, 4.1), (14, 12, 5)])
def test_service_bounds_and_route(side, use, size):
    r = fitout(use, side, size)
    current = components.restore(r)
    preflight(current)
    assert current.counts["door"] == 2
    assert current.frontage["fitout"]["version"] == street_life.VERSION
    for v in current.cells:
        if (
            v[1] not in ("mat", "rib")
            and v[5] + v[8] / 2 > 0.16001
            and v[5] - v[8] / 2 < 2.12999
        ):
            assert abs(v[3]) - v[6] / 2 >= 0.45 - 1e-6, v


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
@pytest.mark.parametrize("use", ["wash", "repair", "parcel"])
def test_equipment_evidence_and_replay(use):
    r = fitout(use)
    c = components.restore(r)
    asset, _, report = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    m = components.attach(c, asset).mesh
    assert (
        components.binding(components.restore(r), m)["spans"]
        == m["components"]["spans"]
    )
    f = street_life.measure(m, r["streetFront"])
    fit = r["streetFront"]["fitout"]
    assert not report["blocked"] and f["throughBandM"] == 0.9
    assert f["units"] == fit["line"] and f["seats"] == fit["waiting"]
    assert f["equipment"]["diffuser"] == 2
    assert (
        f["equipment"][dict(wash="washerCase", repair="vice", parcel="parcel")[use]]
        >= f["units"]
    )


def test_named_home_and_existing_partition():
    r = fitout("wash")
    r.pop("streetFront")
    r["sizeM"] = [9, 9, 7]
    r["plan"].update(levels=2, rooms=["hall", "bedroom"])
    r["fittings"] = [[], []]
    row = dict(
        mode="home",
        roof="crossGable",
        bays=3,
        goods="none",
        color="teal",
        shade="hood",
        rearDepthM=2.8,
        hand="left",
    )
    item = dict(name="单户", count=1)
    current = components.restore(variant(r, row, item))
    preflight(current)
    assert current.p["roof"] == "crossGable"
    assert {"bed", "seat", "hob", "book"} <= current.tools
    r["subdivision"] = {"level1": [dict(id="private")]}
    assert variant(r, row, item) is r


@pytest.mark.skipif(not geometry.detect(), reason="Blender is required")
def test_recover_occupied_home_after_planning_failure(monkeypatch):
    from wb.composition import salvage

    options = {}
    run = SimpleNamespace(
        model=SimpleNamespace(frontage_design=False),
        active=lambda: True,
        check=lambda: None,
        warnings=[],
        log=lambda *a, **kw: None,
        choose=True,
        alternative=lambda title, reason, choices, **kw: "use_plan",
    )
    flow = SimpleNamespace(run=run, builder=geometry.BlenderBuilder(geometry.detect()))
    item = dict(
        name="沿街住宅",
        id="building",
        count=1,
        size=[10, 9, 7],
        features={"building": 1},
        detail="住宅内部",
    )

    def reject(*args, **kwargs):
        raise Invalid("分室失败")

    monkeypatch.setattr(architecture.interiors, "requested", lambda *args: True)
    monkeypatch.setattr(architecture.interiors, "programme", reject)

    def propose(run, role, op, guide, ctx, check, task, **kw):
        return check(
            dict(
                levels=2,
                bays=3,
                sides=2,
                door=True,
                windows=True,
                trim="simple",
                roof="gable",
                wall="cream",
                accent="stone",
                floor="oak",
                roofColor="tile",
                stairs="east",
                rooms=["hall", "bedroom"],
            )
        )

    task = SimpleNamespace(id="sample", depth=2)
    with pytest.raises(Invalid, match="分室失败") as caught:
        architecture.design(
            flow, "两层住宅", item, task, propose, floor_options=options
        )
    recipe, (asset, _) = salvage.substitute(
        flow, item, reject, caught.value, open_floor=options["open"]
    )
    assert run.warnings and recipe["plan"]["levels"] == 2
    assert recipe["plan"]["rooms"] == ["hall", "bedroom"]
    assert recipe["evidence"]["counts"]["flights"] == 1
    assert (
        components.binding(components.restore(recipe), asset.mesh)["spans"]
        == asset.mesh["components"]["spans"]
    )


def test_reception_offset_preserves_seat_access():
    with pytest.raises(Invalid, match="交接柜"):
        fitout("parcel", size=(8, 6, 4), handoff="front")
    c = components.restore(fitout("parcel", size=(8.15, 7, 4), handoff="front"))
    preflight(c)
    seat = next(v for v in c.cells if v[1] == "seat")
    desk = next(v for k, v in zip(c.index.paths, c.cells) if "/pickup1/counter" in k)
    assert abs(seat[3] - desk[3]) - (seat[6] + desk[6]) / 2 >= 0.87
    assert abs(desk[3]) - desk[6] / 2 >= 0.85
