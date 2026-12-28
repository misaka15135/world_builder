"""PublicWings-1, ENU metres. Validate usable projection and the shared landing."""

from copy import deepcopy

import pytest

from wb import components, interiors, public_facade, public_roofs, public_wings, seating
from wb.common import Invalid
from wb.component_edit import preflight

from .test_architecture import BASE


def _item(name):
    return dict(
        id="unit", name=name, count=1, features={"building": {}}, size=[42, 16, 16]
    )


@pytest.mark.parametrize(
    "text",
    [
        "只做方形建筑",
        "宽42米",
        "原场地固定",
        "无窗",
        "矩形外壳",
        "不要雨篷",
    ],
)
def test_binding_envelope_is_not_expanded(text):
    item = _item("科研楼")
    assert not public_wings.reserve({}, [item], text)
    assert item["size"] == [42, 16, 16]


def test_projection_reserved_only_for_flexible_uses():
    for name in ("体育馆", "剧院", "仓库", "厂房", "室内球馆"):
        assert not public_wings.reserve({}, [_item(name)], "完整园区")
    assert not public_wings.reserve({"fixedSite": True}, [_item("行政楼")], "")
    item = _item("社区文化主楼")
    reserved = public_wings.reserve({}, [item], "大家在园区里聚会")
    assert reserved["unit"]["form"] == "court"
    assert item["size"][1] == 16 + reserved["unit"]["projectionM"]
    public_wings.validate_brief(reserved, {"unit": item})
    with pytest.raises(Invalid):
        public_wings.validate_brief(reserved, {})
    item["size"][1] = 17
    with pytest.raises(Invalid):
        public_wings.validate_brief(reserved, {"unit": item})


def _recipe(form="court", elevation="plain"):
    item = _item("社区文化主楼")
    brief = public_wings.reserve({}, [item], "设计一个园区")["unit"]
    brief["form"] = form
    size = item["size"]
    p = dict(BASE, levels=4, bays=9, roof="parapet", rooms=["hall"] * 4)
    item["publicSite"] = "现代"
    profile = public_facade.select(item, "", p)
    assert profile["role"] == "hall"
    public_roofs.reserve(profile, item, "", p, size, 2.8)
    wings = public_wings.design(brief, ["reading", "studio"], p, size, profile)
    floors = {}
    study = dict(technology="modern")
    for j in range(1, 5):
        bounds = interiors.space(size, p["stairs"], 4)
        bounds[1] += brief["projectionM"]
        rooms = interiors.divide(
            j,
            "展示",
            dict(
                level=j,
                north=[["展厅", 6, "oak", "perimeter", ["archive"], [2], "wide"]],
                south=[],
            ),
            bounds,
            study,
        )
        rooms[0]["perimeter"] = "Facade-1"
        floors[f"level{j}"] = rooms
    public_wings.allocate(floors, wings, size, p, study, "园区")
    saved = deepcopy(floors)
    public_wings.allocate(floors, wings, size, p, study, "保留分室")
    assert saved == floors
    return dict(
        sizeM=size,
        plan=p,
        subdivision=floors,
        publicWings=wings,
        publicFacade=profile,
        strategy=dict(elevation=elevation),
        clearanceM=0.30,
    )


@pytest.mark.parametrize(
    ("form", "elevation"), [("west", "fins"), ("east", "plain"), ("court", "pilasters")]
)
def test_wings_have_openings_on_each_occupied_level_and_a_clear_entry(form, elevation):
    recipe = _recipe(form, elevation)
    c = components.restore(recipe)
    preflight(c)
    report = public_wings.measure(c)
    assert report["mainDepthM"] == 16
    assert report["floorAreaM2"][-1] == 42 * 16 < report["floorAreaM2"][0]
    assert len(report["footprintsM"]) == (2 if form == "court" else 1)
    assert any(cell[1] == "canopy" for cell in c.cells)
    assert c.counts["door"] == 1
    annexes = []
    for key, rooms in c.subdivision.items():
        for room in rooms[1:]:
            annexes.append(room)
            assert c.index.nodes[room["id"]]["parentId"] == key
            assert len(c.index.nodes[room["id"]]["windows"]) >= 3
            assert room["boundsM"][3] < rooms[0]["boundsM"][1]
            assert room["northDoor"]
    assert len(annexes) == (5 if form == "court" else 3)
    assert sum(seating.measure(c, c.room_parts[annexes[0]["id"]]).values()) >= 30
    assert components.restore(deepcopy(recipe)).cells == c.cells


def test_perimeter_opens_the_side_window_and_keeps_the_stair_partition():
    c = components.restore(_recipe())
    a, _, d, _ = c.subdivision["level1"][0]["boundsM"]
    walls = [
        v[3] for v in c.cells if v[0] == "level1" and v[1] == "partition" and v[7] > 2
    ]
    assert a not in walls and d in walls
    assert c.index.nodes["level1/room1"]["windows"]
    recipe = _recipe()
    recipe["publicWings"]["arms"][0]["bays"] = 5
    with pytest.raises(Invalid):
        components.restore(recipe)


def test_massing_choices_cannot_extend_the_approved_site_or_lose_the_court():
    item = _item("办公楼")
    item["detail"] = "东翼形成小院"
    assert public_wings.reserve({}, [item], "")["unit"]["form"] == "east"
    item = _item("图书馆")
    brief = public_wings.reserve({}, [item], "双翼围合")["unit"]
    uses = [
        {"use": "studio", "levels": 1},
        {"use": "exhibit", "levels": 3, "lengthM": 9.5},
    ]
    p = dict(BASE, levels=4, bays=7)
    west, east = public_wings.design(brief, uses, p, item["size"], {})["arms"]
    assert west["lengthM"] == brief["projectionM"] and west["levels"] == 1
    assert east["lengthM"] == 9.5 and east["levels"] == 3
    uses[1].update(use=[], levels=9, lengthM=80)
    east = public_wings.design(brief, uses, p, item["size"], {})["arms"][1]
    assert (
        east["use"] == "studio"
        and east["levels"] == 2
        and east["lengthM"] < brief["projectionM"]
    )


def test_shared_partition_can_recover_optional_storage_without_losing_diners():
    from wb import interior_design, interior_plan

    text = "生成一个企业研发园区，其他细节你来安排"
    assert not interior_plan.AMOUNT.search(interior_plan.inventory_text(text, True))
    assert interior_plan.AMOUNT.search(
        interior_plan.inventory_text(text + "，设置一个柜子", True)
    )
    p = dict(BASE, levels=2)
    site = dict(siteOverview=True, size=[18, 14, 8])
    bounds = interiors.space(site["size"], p["stairs"], 2)
    rooms = []
    for name, a, d, fixtures, counts in [
        ("员工用餐", -8.3, -1.840909, ["diningRow", "boothDining"], [2, 1]),
        (
            "备餐间",
            -1.840909,
            1.85,
            ["kitchen", "foodCounter", "storageRack"],
            [1, 1, 1],
        ),
    ]:
        rooms.append(
            dict(
                name=name,
                boundsM=[a, 1.13, d, 6.24],
                fixture=fixtures[0],
                suite=fixtures[1:],
                quantities=counts,
                northDoor=False,
                arrangement="paired" if fixtures[0] == "diningRow" else "perimeter",
                opening="open" if fixtures[0] == "diningRow" else "wide",
            )
        )

    def rebalance(text):
        trial = interiors.refine_floor(
            deepcopy(rooms),
            bounds,
            1,
            "餐厅",
            dict(technology="modern"),
            site,
            p,
            [],
            text,
        )
        for r in trial:
            interior_design.fit_service(r)
        interior_design.recover_width(trial)
        return trial

    assert rebalance(text + "，保留原样和房间比例")[0]["boundsM"] == rooms[0]["boundsM"]
    adjusted = rebalance(text)
    assert all(len(interior_design.placements(r, 16)) == 3 for r in adjusted)
    assert adjusted[0]["boundsM"][2] == adjusted[1]["boundsM"][0]
    assert adjusted[0]["boundsM"][2] < rooms[0]["boundsM"][2]
