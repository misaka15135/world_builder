"""C2.36. WIR-C2, local ENU in metres. No model requests or external assets."""

from copy import deepcopy

import numpy as np
import pytest
import shapely as sh

from tests.test_furniture_brief import need, setup
from wb import (
    components,
    floor_load,
    furnishing,
    furniture_brief,
    group_edit,
    interiors,
    open_land,
    shore_land,
)
from wb.common import Invalid
from wb.component_edit import attachment_gaps, preflight
from wb.geometry import validate_mesh
from wb.scene import solids
from wb.urban import site


def area(use="wetland", **opts):
    detail = dict(trees="none", rocks=0.1, density=0.1, rows=6, path=False)
    return dict(
        name="保留地",
        use=use,
        share=0.19,
        zone="free",
        bank="river",
        quote="沿着溪岸",
        detail=dict(detail, **opts),
    )


def test_bank_requires_matching_water_not_arbitrary_land():
    areas = [area()]
    p = dict(size=[160, 140, 36], openAreas=areas)
    open_land.check_areas(areas, "沿着溪岸")
    assert site.base_choice(p, {})["river"]
    with pytest.raises(Invalid):
        shore_land.compatible(areas, dict(kind="coast", river=False))
    with pytest.raises(Invalid):
        open_land.check_areas([dict(areas[0], bank="sea")], "沿着溪岸")
    areas[0]["bank"] = "shore"
    assert site.base_choice(p, {})["kind"] == "coast"
    with pytest.raises(Invalid):
        shore_land.compatible(areas, dict(kind="hills", river=True))
    assert not shore_land.domains([dict(areas[0], bank="none")])


@pytest.mark.parametrize("axis", ["x", "y"])
def test_bank_uses_water_geometry_and_respects_prior_reservations(axis):
    size = [240, 200, 30]
    net = dict(
        terrain=dict(waterM=10),
        centerM=([[0, 31, 0], [240, 31, 0]] if axis == "x" else [[31, 0], [31, 200]]),
    )
    water = shore_land.sources(net, size)
    site_area = sh.box(6, 6, 234, 194)
    road = sh.box(76, 0, 79, 200)
    land = site_area.difference(water["river"].buffer(3)).difference(road)
    plan = dict(size=size, openAreas=[area(), dict(area("crop"), bank="none")])
    taken, rest = open_land.blocks(land, plan, water)
    first, second = map(lambda b: sh.box(*b), taken)
    assert first.distance(water["river"]) <= 8 and not rest.intersects(first)
    assert land.covers(first) and land.covers(second) and not first.intersects(second)
    net.update(
        openBlocksM=taken, bankMargins=[dict(plot=0, use="wetland", bank="river")]
    )
    result = list(
        shore_land.fringes(
            net,
            size,
            site_area.difference(water["river"].buffer(1.5)),
            road,
            [first, second],
        )
    )
    color, fringe = result[0]
    assert color == "sage" and fringe.distance(water["river"]) == pytest.approx(1.5)
    assert not fringe.intersects(road) and not fringe.intersects(second)


@pytest.mark.parametrize("path", [True, False])
@pytest.mark.parametrize("dims", [(18, 62), (70, 22), (13, 13)])
def test_marsh_receipts_use_real_geometry(dims, path):
    w, d = dims
    m, report = open_land.district(area(path=path), 523, w, d)
    assert report["pools"] >= 2 and report["reedClumps"] >= 16
    asset, slots = m.pack("bank")
    xyz = validate_mesh(asset.mesh, len(slots))
    solids(asset.mesh, xyz)
    assert np.all(abs(xyz[:, :2]) <= np.array(dims) / 2 + 0.0001)
    water = sh.box(-5, -100, 0, 100)
    close = shore_land.evidence(m, (w / 2 + 2, 0), water, "river")
    far = shore_land.evidence(m, (w / 2 + 28, 0), water, "river")
    assert close["bankGapM"] >= 2 and far["nearBank"] is False
    assert far["bankGapM"] - close["bankGapM"] == pytest.approx(26)
    assert not shore_land.evidence(m, (0, 0), sh.Polygon(), "river")["nearBank"]


@pytest.mark.parametrize("use", ["orchard", "crop", "paddy"])
@pytest.mark.parametrize("wet", [True, False])
def test_field_path_has_land_on_both_sides(use, wet):
    m, proof = open_land.district(
        area(use, trees="broad", path=True, irrigation=wet), 51, 58, 65
    )
    assert proof["pathSpanM"] == 58 and proof["pathOffsetM"] == 0
    strip = proof["pathWidthM"] / 2
    assert (proof["crossedDitches"] > 0) == (wet or use == "paddy")
    path = [
        v
        for v, _, _ in m.blocks["oak" if wet or use == "paddy" else "sand"]
        if np.ptp(v[:, 0]) >= 57.99
    ]
    assert len(path) == 1 and np.max(abs(path[0][:, 1])) == pytest.approx(strip)
    material = dict(orchard="walnut", crop="burr", paddy="olive")[use]
    centers = [v[:, 1].mean() for v, _, _ in m.blocks[material]]
    assert min(centers) < -strip and max(centers) > strip
    asset, slots = m.pack("land")
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))


def test_load_preflight_uses_furniture_counts_and_respects_fixed_envelope():
    text = "前区两个柜子，后区三张桌。宽12米"
    rows = dict(
        fixed="",
        front=[dict(quote="两个柜子", kit="archive", count=2)],
        rear=[dict(quote="三张桌", kit="reading", count=3)],
    )
    demand = floor_load.load(rows, text)
    hint = floor_load.estimate(demand)
    for front, counts in zip([True, False], demand):
        w = hint["widthM"]
        assert floor_load.room(
            counts,
            w / 2 - 1.6 if front else w - 4.45,
            (hint["depthM"] - 4.8) / 2,
            front,
        )
    assert not floor_load.estimate(floor_load.load(dict(rows, fixed="宽12米"), text))
    assert not floor_load.estimate(floor_load.load(dict(rows, rear=[]), text))
    with pytest.raises(Invalid):
        floor_load.load(rows, "无证据")


def test_front_to_back_division_and_measured_furniture():
    rows = [
        dict(need("reception", "any", "展厅"), band="front"),
        dict(need("workbench", "any", "工场"), band="rear"),
    ]
    recipe = setup(rows, size=(14, 12, 8))
    study = recipe["interiorStudy"]
    north = ["工场", 1, "oak", "perimeter", ["workbench"], [1], "open"]
    south = ["展厅", 1, "oak", "perimeter", ["reception"], [1], "open"]
    rooms = interiors.divide(
        1,
        "营业",
        dict(level=1, north=[north], south=[south]),
        interiors.space([14, 12, 8], "east", 2),
        study,
    )
    assert rooms[0]["boundsM"][1] - rooms[1]["boundsM"][3] == pytest.approx(1.8)
    furniture_brief.assign(rooms, rows, 1)
    recipe["subdivision"]["level1"] = rooms
    c = components.restore(recipe)
    preflight(c)
    assert all(v["passed"] for v in furniture_brief.measure(c, rows))
    reversed_rows = [dict(rows[0], band="rear"), dict(rows[1], band="front")]
    assert all(not v["passed"] for v in furniture_brief.measure(c, reversed_rows))
    req = dict(level=1, name="工场", band="front", separate=False)
    assert not furniture_brief.space_checks(recipe["subdivision"], [req])[0]["passed"]


def test_repeat_per_reference_balances_partial_prefix_and_verifies_gap():
    refs = ["r/table1", "r/table2"]
    row = dict(kind="chair", color="oak", side="free", nearEach=refs, each=2)
    items = furnishing.expand([row])
    assert [r["near"] for r in items] == refs * 2
    for bad in [
        dict(row, count=4),
        dict(row, each=True),
        dict(row, each=17),
        dict(row, nearEach=refs * 2),
    ]:
        with pytest.raises(Invalid):
            furnishing.expand([bad])
    boxes = {
        key + "/top1": (np.array([x, 0, 0]), np.array([x + 1, 1, 1]))
        for key, x in zip(refs + ["r/extra1", "r/extra2"], [0, 5, 1.4, 6.4])
    }
    assert all(
        v["gapM"] == 0.4 for v in attachment_gaps(boxes, dict(id="r"), items[:2])
    )
    swapped = deepcopy(items[:2])
    with pytest.raises(Invalid):
        attachment_gaps(boxes, dict(id="r"), swapped[::-1])


def test_multicategory_scope_requires_evidence():
    scope = dict(item_tower=["roof"], item_landmark=["roof"])
    text = "住宅和作坊的屋顶"
    reply = dict(problem="", kinds=scope)
    with pytest.raises(Invalid):
        group_edit.group_scope(reply, scope, text)
    assert (
        group_edit.group_scope(
            dict(reply, authority=dict(item_tower="住宅", item_landmark="作坊")),
            scope,
            text,
        )
        == reply
    )


@pytest.mark.parametrize("choice", [None, 0, 1, 2])
def test_count_alone_does_not_merge_farmstead_buildings(choice):
    from types import SimpleNamespace

    from wb.urban.vernacular import reconcile_homes

    rows = [
        dict(name="住宅", type="building", count=3),
        dict(name="磨坊", type="building", count=3, use="mill"),
        dict(name="工场", type="building", count=3),
    ]
    plan = dict(landmarks=rows)
    calls = []

    def judge(run, role, method, guide, data, check, **kwargs):
        assert [row["index"] for row in data["inventory"]] == [0, 2]
        return check(
            dict(
                sameHomes=[]
                if choice is None
                else [
                    dict(index=choice, quote="三座住宅" if choice != 2 else "三处工场")
                ]
            )
        )

    run = SimpleNamespace(log=lambda *args, **kw: calls.append(kw))
    args = (
        run,
        judge,
        "山间三座住宅、三处工场和三座磨坊",
        dict(quote="山间三座住宅", homes=3),
        plan,
    )
    if choice in (1, 2):
        with pytest.raises(Invalid):
            reconcile_homes(*args)
    else:
        result = reconcile_homes(*args)
        assert result["landmarks"] == (rows[1:] if choice == 0 else rows)
        assert calls == (
            [dict(name="住宅", homes=3, basis="三座住宅")]
            if choice == 0
            else [dict(candidates=[0, 2])]
        )
        assert len(plan["landmarks"]) == 3
