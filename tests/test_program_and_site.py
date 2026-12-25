"""C2.31. Deterministic tests, WIR-C2 local ENU metres. No network."""

from collections import Counter
from copy import deepcopy
from random import Random

import numpy as np
import pytest
import shapely as sh

from tests.test_civic import brief
from tests.test_furniture_brief import need, setup
from tests.test_spatial_land import area
from wb import (
    components,
    furnishing,
    furniture_brief,
    interior_design,
    interiors,
    land_regions,
    land_trails,
    occupancy,
    room_relations,
)
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition.flow import KeepExisting, propose
from wb.intent import classify, decide
from wb.parametric.kit import Mesh
from wb.tasks import Scheduler
from wb.urban import adjacency, civic, site


def test_optional_evidence_recovery_preserves_scope():
    run = Scheduler(None, {})
    row = dict(
        scope="district",
        interior=False,
        special="none",
        network="streets",
        links=[],
        quote="",
        traits=dict(historic="古代", activity="非原文"),
    )
    run.ask = lambda *_: deepcopy(row)
    run.choose = lambda r: "use_plan"
    assert classify(run, "古代河谷集镇", propose) == "urban"
    assert run.intent["traits"] == {"historic": "古代"}
    assert run.warnings


def test_partition_requires_a_building_and_literal_support():
    row = dict(
        scope="object",
        interior=True,
        special="none",
        network="optional",
        links=[],
        quote="",
        partition="独立备品室",
    )
    with pytest.raises(Invalid):
        decide(row, "开敞厅堂")
    intent = decide(row, "前厅与独立备品室")
    with pytest.raises(Invalid):
        interior_design.check_ownership(
            intent, dict(environment="indoor", items=[dict(features=dict(shelf=2))])
        )
    interior_design.check_ownership(
        intent,
        dict(environment="outdoor", items=[dict(features=dict(building=1), count=1)]),
    )


def test_partial_edit_can_choose_no_change():
    run = Scheduler(None, {})
    run.edit_target = "o"
    run.ask = lambda *_: dict()

    def choose(row):
        assert set(row["options"]) == {"retry", "keep"}
        return "keep"

    run.choose = choose

    def reject(row):
        raise Invalid("房间剩余空间不足")

    with pytest.raises(KeepExisting):
        propose(run, "A", "propose", "", {}, reject, recovery_title="局部调整")


def test_spaces_are_not_furniture_endpoints():
    rows = [
        dict(level=1, kit="desk", noun="书桌"),
        dict(level=1, kit="archive", noun="书架"),
    ]
    assert room_relations.grounded("书架紧挨书桌", "desk", "archive", rows, 1)
    assert not room_relations.grounded("在阅览室加书桌", "desk", "archive", rows, 1)
    assert not room_relations.grounded("书架紧挨书桌", "desk", "archive", rows, 2)


def test_group_count_is_not_a_second_set_of_seats():
    quote = "八人分两桌开会"
    rows = [
        dict(level=1, room="", quote=quote, kit=k, unit=u, number=n)
        for k, u, n in [("meeting", "people", "八"), ("pair", "stations", "两")]
    ]
    needs = occupancy.parse(dict(needs=rows), quote, 1, {"meeting", "pair"})
    assert len(needs) == 1 and needs[0]["groups"] == needs[0]["tableCount"] == 2
    assert needs[0]["amount"] == 8
    limits = interiors.space((9, 7, 3.2), "east", 1)
    bounds, front = furniture_brief.entrance(
        dict(technology="traditional", requirements=[need("reception", "entrance")]),
        limits,
    )
    assert front["standingCounter"] and bounds[3] - bounds[1] >= 2.76
    assert bounds[1] - front["boundsM"][3] == pytest.approx(1.65)


def test_shift_narrow_room_partition_for_parallel_work():
    study = dict(technology="traditional")
    row = dict(
        level=1,
        north=[
            ["主间", 7, "walnut", "paired", ["workbench", "locker"], [6, 1], "open"],
            ["库房", 3, "oak", "perimeter", ["locker"], [2], "door"],
        ],
        south=[],
    )
    rooms = interiors.divide(
        1, "工作空间", row, [-7.148112, -1.28806, 7.148112, 2.75806], study
    )
    room, other = rooms
    room.update(
        capacity=[dict(kit="workbench", groups=6)],
        capacityFirst=True,
        activityBanks=True,
        anchors=[["locker", "north"]],
    )
    interior_design.recover_width(rooms)
    assert Counter(k for k, *_ in interior_design.placements(room, 16)) == {
        "workbench": 6,
        "locker": 1,
    }
    assert room["boundsM"][2] == other["boundsM"][0]
    assert other["boundsM"][2] - other["boundsM"][0] >= 3.399999
    assert len(interior_design.placements(other, 16)) == 2


@pytest.mark.parametrize(
    "kind,part",
    [("cabinet", "panel"), ("sideboard", "tableware"), ("single", "pillow")],
)
def test_added_fittings_have_independent_parts(kind, part):
    recipe = setup([])
    r = recipe["subdivision"]["level1"][0]
    furnishing.extend(r, [dict(kind=kind, color="walnut", side="east")], wall="east")
    c = components.restore(recipe)
    preflight(c)
    assert any("/extra1/" + part in p for p in c.index.paths)
    assert not any("/extra1/book" in p for p in c.index.paths)


def test_grounded_walk_follows_cell_edges_away_from_center():
    cells = {
        (i, j): [
            (i * 10 + x * 5, j * 12 + y * 6, 1 + 0.11 * (2 * i + x))
            for y in range(3)
            for x in range(3)
        ]
        for i in range(7, 14)
        for j in range(4)
    }
    arms, stats = land_trails.route(cells)
    assert stats["trailLengthM"] >= 80 and stats["maxTrailGrade"] < 0.1
    assert len(arms) > 6 and sum(len(v) == 1 for v in arms.values()) == 2
    assert all(k in cells for k in arms)
    m = Mesh()
    land_trails.marsh(m, next(iter(cells.values())), Random(42))
    for vertices, _, _ in m.blocks["water"]:
        assert len(np.unique(vertices[:, 2])) == 2
        assert len(vertices) > 16


def test_legacy_land_no_unrequested_changes():
    areas = [area("wetland", share=1)]
    p = dict(size=[125, 125, 42], form="valley", water="stream", axis="y", areas=areas)
    shape = dict(width=0.09, rise=0.42, bend=0.3)
    old, state = land_regions.build(p, shape, areas, 77, version=land_regions.LEGACY)
    old.pack("terrain", "openland")
    new, result = land_regions.build(p, shape, areas, 77)
    new.pack("terrain", "openland")
    assert state["signatures"]["water"] == result["signatures"]["water"]
    assert not state["measurements"].get("trailCells")
    assert result["measurements"]["pools"] and result["measurements"]["trailCells"]


def test_bank_assignment_preserves_cardinal_banks():
    a, b = [dict(zone=zone, size=[12, 15, 6]) for zone in ("east", "west")]
    water = sh.box(-6, -80, 6, 80)
    free = sh.box(-80, -80, 80, 80).difference(water.buffer(6))
    span = dict(ends=[[-8, 0], [8, 0]], widthM=5)
    pads = adjacency.opposite(a, b, [(-45, 0), (45, 0)], free, water, [span])
    assert adjacency.bank_axis(a, b) == "y"
    assert pads[0][0][1] > 8 and pads[1][0][1] < -8


def test_rural_hills_between_reserved_lots():
    p = brief(False, False)
    p.update(rural=dict(homes=15, clusters=2, quote="乡村"))
    t = site.generate(
        dict(kind="mountain", axis="x", river=False, side="low", surface="grass"),
        p,
        227,
    )
    ds = [dict(center=[25, 50]), dict(center=[75, 50])]
    _, (net, *_) = civic.prepare(
        p, ds, t, dict(spokes=4, interval=4, mainM=6, laneM=3, bridges=0)
    )
    civic.terrain(
        net,
        p["size"],
        dict(pavement="sand", gateRoof="tile", groves=0, treeType="none"),
        17,
    )
    assert net["countryside"]["peakSampleM"] > 4


def test_explicit_rooms_only_relax_width_when_needed():
    study = dict(spaces=[dict(level=1)] * 3)
    assert interiors.min_width(study, 1, 9.55) == 2.8
    assert interiors.min_width(study, 1, 10.3) == 3.4
    assert interiors.min_width(study, 2, 9.55) == 3.4
    assert interiors.min_width(study, 1, 8.3) == 3.4


def test_yard_transfer_and_bank_context():
    from wb import open_land

    text = "西岸的有顶集市和露天晒场，河口通往外海"
    areas = [
        dict(use="yard", name=name, quote=name, zone="west")
        for name in ("有顶集市", "露天晒场")
    ]
    traits = dict(shore="西岸", activity="露天晒场")
    reply = dict(buildings=["有顶集市"], coast="")
    kept, moved, revised = open_land.ownership(reply, areas, traits, text)
    assert kept == areas[1:] and "shore" not in revised
    assert revised["activity"] == traits["activity"]
    item = dict(name="西岸有顶集市", zone="west", type="building")
    open_land.verify_transfers(moved, [item])
    for invalid in [
        dict(item, zone="east"),
        dict(item, type="object"),
        dict(item, name="仓库"),
    ]:
        with pytest.raises(Invalid):
            open_land.verify_transfers(moved, [invalid])
    with pytest.raises(Invalid):
        open_land.ownership(dict(reply, coast="沙滩"), areas, traits, text)
    _, _, revised = open_land.ownership(dict(reply, coast="外海"), areas, traits, text)
    assert revised["shore"] == "外海" and traits["shore"] == "西岸"


def test_construction_basis_covers_secondary_wings():
    from wb.urban import section

    text = "山镇里有手工作坊，河边有锯齿天窗的机器厂房"
    base = dict(body="frame", cap="gable", reason="开敞作业")
    brief = section.local_section(base, text)
    rows = section.fallback(brief)["variants"]
    section.enforce(rows, brief)
    rows[0]["wings"].append([25, 25, 25, 25, 50, "monitor"])
    with pytest.raises(Invalid):
        section.enforce(rows, brief)
    factory = dict(base, body="works", cap="saw")
    for basis in ("", "钢结构厂房"):
        with pytest.raises(Invalid):
            section.local_section(dict(factory, industrialBasis=basis), text)
    supported = section.local_section(
        dict(factory, industrialBasis="锯齿天窗的机器厂房"), text
    )
    section.enforce(section.fallback(supported)["variants"], supported)
    assert section.check(factory) == factory
