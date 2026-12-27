"""InteriorPlan-1 regression. ENU metres, offline MAS proposals and built fixtures."""

from collections import Counter
from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import (
    components,
    furnishing,
    interior_design,
    interior_plan,
    interiors,
    room_relations,
)
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.tasks import Scheduler

STUDY = dict(technology="modern", sources=[], decision="主活动临窗，服务间在内侧。")
SHELL = dict(
    infill=True,
    entryXM=-1.4,
    daylight=dict(version="Daylight-1", facades=["north", "west", "east"]),
)
PLAN = dict(
    BASE,
    stairs="west",
    rooms=["hall", "hall"],
    roof="flat",
    bays=1,
    sides=1,
    windows=False,
    trim="none",
)


def entry(name, weight, **kits):
    return [name, weight, "oak", "perimeter", list(kits), list(kits.values()), "open"]


@pytest.mark.parametrize("north", [False, True])
@pytest.mark.parametrize(
    "choices",
    [
        dict(archive=7, reading=4, reception=1),
        dict(storageRack=6, workbench=3),
        dict(locker=4, desk=5),
        dict(reception=1, lounge=9, screen=1),
        dict(displayCase=6, ticketBooth=2),
    ],
)
def test_mixed_fixtures_keep_the_circulation_spine_and_daylight(north, choices):
    bounds = (-9.54, -5.9, 6.46, 7.37)
    width, depth = 16, 13.27
    rows = interior_plan.aisles(
        bounds, north, tuple(choices.items()), 16, ("north", "west", "east", "south")
    )
    assert Counter(k for k, *_ in rows) == Counter(choices)
    blocks = [
        room_relations.footprint(
            (k, x - bounds[0], bounds[3] - y if north else y - bounds[1], t)
        )
        for k, x, y, t in rows
    ]
    assert interior_design.accessible(width, depth, blocks)
    for i, (rect, k, t) in enumerate(blocks):
        assert room_relations.clear(rect, [other[0] for other in blocks[:i]])
        l, f, r, u = rect
        assert r <= width / 2 - 0.63 or l >= width / 2 + 0.63
        if k in interior_plan.HIGH:
            assert t == (1 if r < width / 2 else -1)
            assert min(l, width - r, depth - u) > 0.9
        if k in interior_plan.SERVICE:
            assert f >= 1.5 and f < depth * 0.35 and t == 0


def test_surveyed_side_entrance_and_bright_edges_are_local_to_the_actual_bay():
    spec = dict(
        level=1,
        north=[entry("后区", 6, desk=1)],
        south=[entry("配套", 2, locker=1), entry("前厅", 4, reception=1)],
    )
    bounds = (-7, -6, 7, 6)
    rooms = interiors.divide(1, "服务空间", spec, bounds, STUDY, entry_x=-1.4)
    interior_plan.mark(rooms, bounds, SHELL, PLAN)
    assert rooms[1]["boundsM"][2] == pytest.approx(-2.3)
    assert rooms[2]["boundsM"][0] == pytest.approx(-0.5)
    assert rooms[1]["spatialPlan"]["daylightEdges"] == []
    assert rooms[2]["spatialPlan"]["daylightEdges"] == ["east"]
    assert set(rooms[0]["spatialPlan"]["daylightEdges"]) == {"north", "east"}
    assert interior_plan.edges(dict(daylight=dict(facades=[])), PLAN) == []
    assert interior_plan.context(SHELL, PLAN, bounds, 2)["frontXM"] is None
    assert next(furnishing.wall_candidates(rooms[0], (1, 0.6), "cabinet"))[-1] == "west"


def test_existing_rooms_do_not_opt_in_to_window_placement_implicitly():
    r = dict(
        boundsM=[-8, -6, 8, 7],
        northDoor=False,
        fixture="archive",
        suite=["reading"],
        quantities=[4, 2],
        placement=interiors.VERSION,
        arrangement="paired",
        galleryLayout="Aisles-1",
    )
    old = deepcopy(r)
    expected = interior_design.infill_rows(
        tuple(r["boundsM"]), False, (("archive", 4), ("reading", 2)), 16
    )
    assert interiors.groups(r, 16) == list(expected)
    assert r == old
    assert next(furnishing.wall_candidates(r, (1, 0.6), "cabinet"))[-1] == "north"


def _single_fixture_room(kind, name, bounds=(-5, -5, 5, 5)):
    row = entry(name, 2, **{kind: 1})
    row[-1] = "door"
    rooms = interiors.divide(
        2, name, dict(level=2, north=[row], south=[]), bounds, STUDY
    )
    interior_plan.mark(rooms, bounds, SHELL, PLAN)
    return rooms[0]


@pytest.mark.parametrize("north", [False, True])
@pytest.mark.parametrize("lit", ["east", "west"])
def test_actual_apartment_suite_adds_companions_preserving_bed_and_spine(north, lit):
    a, b, d, e = bounds = (-4.623534, -4.473432, 3.574511, 5.943433)
    room = _single_fixture_room("bed", "主卧", bounds)
    room["northDoor"] = north
    room["spatialPlan"]["daylightEdges"] = [lit, "north", "south"]
    saved = deepcopy(room)
    assert len(interiors.groups(saved, 16)) == 1
    interiors.fit_activity(room, STUDY, 2, "结合实际用途生成公寓内部")
    rows = interiors.groups(room, 16)
    assert Counter(k for k, *_ in rows) == dict(bed=1, locker=2, desk=1, lounge=1)
    assert len(interiors.groups(saved, 16)) == 1
    assert room["boundsM"] == saved["boundsM"]
    w, h = d - a, e - b
    boxes = [
        room_relations.footprint((k, x - a, e - y if north else y - b, t))
        for k, x, y, t in rows
    ]
    for i, (rect, k, _) in enumerate(boxes):
        assert room_relations.clear(rect, [p[0] for p in boxes[:i]])
        assert rect[2] <= w / 2 - 0.72 or rect[0] >= w / 2 + 0.72
        if k in ("desk", "locker"):
            assert (rect[0] > w / 2) == ((lit == "east") == (k == "desk"))
    assert interior_design.accessible(w, h, boxes)
    recipe = dict(
        plan=PLAN, sizeM=[16, 13, 7], infill=True, subdivision=dict(level2=[room])
    )
    c = components.restore(recipe)
    preflight(c)
    assert components.restore(deepcopy(recipe)).cells == c.cells


@pytest.mark.parametrize(
    ("primary", "name", "expected"),
    [
        ("chalkboard", "教学", {"desk", "locker"}),
        ("workbench", "木工室", {"storageRack", "locker"}),
        ("lab", "实验室", {"storageRack", "desk"}),
        ("storageRack", "后勤仓库", {"locker"}),
        ("reception", "服务大厅", {"waitingBench"}),
        ("washroom", "盥洗", {"changingBench", "locker"}),
        ("cinemaScreen", "影厅", {"audienceBank"}),
        ("desk", "书房", {"lounge", "archive"}),
        ("examBed", "诊室", {"desk", "locker", "divider"}),
    ],
)
def test_support_uses_fit_real_footprints(primary, name, expected):
    room = _single_fixture_room(primary, name)
    interiors.fit_activity(room, STUDY, 2, "完善使用空间")
    rows = interiors.groups(room, 16)
    kinds = Counter(k for k, *_ in rows)
    assert expected <= kinds.keys()
    if primary != "storageRack":
        assert kinds[primary] == 1
    assert len(kinds) <= 4 and len(rows) == sum(room["quantities"]) <= 16
    if primary == "chalkboard":
        assert kinds["desk"] >= 4
        assert all(turn == 2 for k, _, _, turn in rows if k == "desk")
    c = components.restore(
        dict(plan=PLAN, sizeM=[16, 13, 7], infill=True, subdivision=dict(level2=[room]))
    )
    preflight(c)


@pytest.mark.parametrize(
    "text",
    [
        "只放一张床",
        "不要放柜子",
        "请不要在房间内放书桌",
        "不希望有沙发",
        "卧室尽量留白",
        "无衣柜",
        "no other furnishings",
        "keep the room empty",
        "a bedroom without a desk",
    ],
)
def test_companion_uses_do_not_override_prohibitions_or_explicit_quantities(text):
    room = _single_fixture_room("bed", "主卧")
    before = deepcopy(room)
    interiors.fit_activity(room, STUDY, 2, text)
    assert room == before
    study = dict(STUDY, requirements=[dict(level=2, kit="bed", count=1, exact=True)])
    interiors.fit_activity(room, study, 2, "主卧")
    assert room == before


def test_private_dining_remains_one_table_and_requested_storage_is_not_a_shortfall():
    room = _single_fixture_room("dining", "餐厅")
    interiors.fit_activity(
        room, dict(STUDY, venue=dict(kind="home")), 2, "完善住宅内部"
    )
    groups = Counter(k for k, *_ in interiors.groups(room, 16))
    assert groups["dining"] == 1 and groups["locker"] >= 1 and groups["lounge"] == 1
    storage = _single_fixture_room("locker", "储衣间")
    assert not interiors.sparse_storage([storage], "这间只放一个衣柜")


@pytest.mark.parametrize(
    "suffix",
    [
        [[2], "washroom"],
        ["door", [2]],
        [[2], " Door "],
        ["door"],
    ],
)
def test_mas_opening_column_repair_preserves_quantity_and_private_door(suffix):
    spec = dict(
        level=3,
        north=[["盥洗淋浴", 4, "slate", "perimeter", ["washroom"], *suffix]],
        south=[],
    )
    before = deepcopy(spec)
    clean = interior_plan.normalize_openings(spec)
    assert spec == before
    r = interiors.divide(3, "公共服务", clean, (-5, -4, 5, 4), STUDY)[0]
    assert r["opening"] == "door" and r["quantities"] == (
        [1] if len(suffix) == 1 else [2]
    )
    assert interior_plan.normalize_openings(clean) is clean
    spec["north"][0][5:] = [[2], "unknown"]
    with pytest.raises(Invalid):
        interiors.divide(
            3, "公共服务", interior_plan.normalize_openings(spec), (-5, -4, 5, 4), STUDY
        )


def test_count_in_user_words_alone_still_prevents_adding_extras():
    r = dict(
        boundsM=[-8, -6, 8, 7],
        northDoor=False,
        fixture="reading",
        suite=["archive"],
        quantities=[2, 1],
        placement=interiors.VERSION,
        arrangement="paired",
        spatialPlan=dict(version=interior_plan.VERSION, daylightEdges=["west"]),
    )
    interiors.fit_activity(r, STUDY, 1, "放两张长桌")
    assert r["quantities"] == [2, 1]


def test_private_draft_rebalances_only_optional_repetitions_and_respects_user_intent():
    row = ["起居空间", 7, "oak", "paired", ["bed", "desk", "locker"], [6, 6, 6], "wide"]
    spec = dict(level=3, north=[row], south=[])
    fixed = interior_plan.normalize_openings(spec)
    assert fixed["north"][0][5:] == [[6, 5, 5], "door"]
    assert row[5:] == [[6, 6, 6], "wide"]
    pinned = dict(requirements=[dict(level=3, kit="locker", count=6, exact=True)])
    assert interior_plan.normalize_openings(spec, pinned)["north"][0][5:] == [
        [5, 5, 6],
        "door",
    ]
    assert interior_plan.normalize_openings(spec, STUDY, "宽门，床和柜子各六组") is spec
    study = dict(STUDY, capacity=[dict(level=3, kit=k, groups=6) for k in row[4]])
    assert interior_plan.normalize_openings(spec, study)["north"][0][5:] == [
        [6, 6, 6],
        "door",
    ]
    rooms = interiors.divide(3, "起居", fixed, (-6, -3, 6, 3), STUDY)
    interior_plan.mark(rooms, (-6, -3, 6, 3), SHELL, PLAN)
    r = rooms[0]
    interior_plan.fit_repetitions(r)
    actual = Counter(k for k, *_ in interiors.groups(r, 16))
    assert all(actual[k] >= 1 for k in row[4])
    assert not interiors.missing_groups(r, list(actual.elements()))


@pytest.mark.parametrize(
    "text",
    [
        "保持开放式大开间",
        "只做一个房间",
        "这层分成三间",
        "不分隔",
        "仅安放一套设备",
        "one room only",
    ],
)
def test_explicit_scope_and_fixture_counts_disable_optional_partition(text):
    assert not interior_plan.can_split({}, STUDY, 1, text)
    assert not interior_plan.can_split(
        {}, dict(STUDY, spaces=[dict(level=1, name="大开间")]), 1, ""
    )
    assert not interior_plan.can_split(
        {}, dict(STUDY, requirements=[dict(level=1, exact=True)]), 1, ""
    )


@pytest.mark.parametrize(
    ("kits", "role"),
    [
        (dict(dining=5, kitchen=2, locker=1), "备餐间"),
        (dict(desk=5, meeting=1), "会议室"),
        (dict(storageRack=3, workbench=4), "物料间"),
    ],
)
def test_optional_division_retains_every_fixture_and_primary_area(kits, role):
    bounds = (-7, -4, 7, 5)
    spec = dict(level=1, north=[entry("主室", 6, **kits)], south=[])
    rooms = interiors.divide(1, "活动", spec, bounds, STUDY)
    chosen = interiors.refine_floor(
        rooms, bounds, 1, "活动", STUDY, SHELL, PLAN, [], "按用途完善"
    )
    assert {r["name"] for r in chosen} == {"主室", role}
    assert next(r["opening"] for r in chosen if r["name"] == role) == "door"
    core = next(r for r in chosen if r["name"] == "主室")
    assert core["boundsM"][2] - core["boundsM"][0] > 7
    assert Counter(k for r in chosen for k, *_ in interiors.groups(r, 16)) == Counter(
        kits
    )


def test_original_small_retail_floor_replays_without_missing_checkout_or_optional_retry():
    size = [11.88, 6.06, 6.7032]

    class Planner:
        ready = True
        plan_relations = True

        def request(self, role, action, guide, ctx, rec):
            assert ctx["floorSite"]["netM"] == [8.53, 4.17]
            if "precedents" in ctx:
                return dict(
                    purpose="服务空间",
                    study=deepcopy(STUDY),
                    floors=[
                        dict(
                            name="零售服务",
                            theme="hall",
                            zones=[["arrival", "收银接待", ["checkout"]]],
                        ),
                        dict(name="交流陈列", theme="hall"),
                    ],
                )
            if "1" in ctx["assigned"]:
                assert ctx["zones"] == [["arrival", "收银接待", ["checkout"]]]
                level = 1
                north = [
                    entry("接待收银", 4, reception=1, checkout=1),
                    entry(
                        "陈列", 6, marketStall=1, merchandiseRack=2, boutiqueDisplay=1
                    ),
                ]
            else:
                level = 2
                north = [
                    entry(
                        "陈列",
                        6,
                        merchandiseRack=1,
                        boutiqueDisplay=1,
                        garmentRail=1,
                        storageRack=1,
                    ),
                    entry("交流", 4, lounge=1, pair=1),
                ]
            return dict(floors=[dict(level=level, north=north, south=[])])

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "室内分配", ["shop"], "design")
    item = dict(SHELL, name="店面", size=size, entryXM=0)
    text = "按活动规划，保留采光"
    program = interiors.programme(run, propose, task, text, item, PLAN, 3.3516)
    result = interiors.layout(run, propose, task, "shop", text, item, PLAN, program)
    assert len(run.calls) == 3
    assert any(e["event"] == "optional_repeat_fit" for e in run.events)
    recipe = dict(plan=PLAN, sizeM=size, infill=True, subdivision=result)
    c = components.restore(recipe)
    preflight(c)
    assert components.restore(deepcopy(recipe)).cells == c.cells
    report = interiors.audit(c)
    assert all(not r["missing"] for floor in report.values() for r in floor["spaces"])
    assert report["level1"]["groups"] == dict(
        reception=1, checkout=1, marketStall=1, merchandiseRack=1, boutiqueDisplay=1
    )
    assert report["level2"]["groups"] == dict(
        merchandiseRack=1,
        boutiqueDisplay=1,
        garmentRail=1,
        storageRack=1,
        lounge=1,
        pair=1,
    )
