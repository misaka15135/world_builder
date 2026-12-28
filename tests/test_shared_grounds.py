"""Grounds-1. Short prompts, metre-scale circulation and nested stock bindings."""

from copy import deepcopy

import pytest

from tests.test_intent import outline
from wb import intent, interior_plan, public_facade, storey_assets, venue
from wb.common import Invalid
from wb.composition import camera, grounds, measured, plan


@pytest.mark.parametrize("depth", [8, 11, 15])
def test_group_instruction_retains_sightlines_after_workstation_planning(depth):
    from wb import interior_design, interiors, venue_layout, workroom

    bounds = (-25, 0, 25, depth)
    study = {"technology": "modern"}
    spec = venue_layout.reference(
        {"kind": "school"}, bounds, venue_layout.budget(bounds, 2, study), 2
    )
    rooms = interiors.divide(2, "授课空间", spec, bounds, study)
    teaching = [room for room in rooms if room["fixture"] == "chalkboard"]
    assert len(teaching) >= 3
    for room in teaching:
        assert room["opening"] == "door"
        assert workroom.options(room, study) is None
        poses = interior_design.placements(room, 16)
        board = next(p for p in poses if p[0] == "chalkboard")
        desks = [p for p in poses if p[0] == "desk"]
        assert len(desks) == room["quantities"][1]
        assert len({y for _, _, y, _ in desks}) >= 2
        assert all(t == 2 and y < board[2] for _, _, y, t in desks)


def test_inferred_adjacency_is_not_a_user_quote():
    from wb import room_relations

    room = dict(
        id="level1/room1", name="大厅", fixture="locker", suite=["changingBench"]
    )
    group = {"level1": [room]}

    def propose(run, role, action, guide, request, check, *args, **kwargs):
        return check(
            dict(
                links=[[room["id"], "locker", "near", "changingBench", "场馆存放要求"]]
            )
        )

    room_relations.design(
        None, propose, None, "训练中心", group, {}, site_overview=True
    )
    assert room["relations"][0][3] == ""
    with pytest.raises(Invalid, match="证据逐字摘录"):
        room_relations.design(
            None,
            propose,
            None,
            "训练中心",
            group,
            {"requirements": [{"level": 1}]},
            site_overview=True,
        )


def brief(**changes):
    return dict(
        dict(
            quote="运动基地",
            activity="集中训练和住宿",
            sports=["athletics_track"],
            green=True,
            boundary=True,
            furniture=True,
            fitout=True,
        ),
        **changes,
    )


def task():
    def item(key, sizes, tool="building"):
        return dict(
            id=key,
            name=key,
            features={tool: 1},
            size=sizes,
            region="free",
            mount="floor",
            count=1,
            detail=key,
        )

    return dict(
        kind="compose",
        name="训练基地",
        style="分体建筑",
        environment="outdoor",
        aisle=[0, 0, 0],
        size=[112, 90, 18],
        fixedSite=False,
        problem="",
        items=[
            item("hub", [42, 18, 14]),
            item("dorm", [26, 14, 13]),
            item("field", [132, 72, 2.62], "athletics_track"),
            item("support", [16, 12, 6]),
        ],
    )


def test_short_site_and_later_scope_have_distinct_owners():
    text = "生成一座运动基地"
    scope = intent.decide(outline("site", grounds=brief()), text)
    assert scope["route"] == "compose"
    for scope_name in ("room", "object", "district"):
        with pytest.raises(Invalid):
            intent.decide(outline(scope_name, grounds=brief()), text)
    for bad in (dict(quote="主题公园"), dict(sports=["stadium"]), dict(fitout="是")):
        with pytest.raises(Invalid):
            intent.decide(outline("site", grounds=brief(**bad)), text)
    p = task()
    p["items"].pop(2)
    with pytest.raises(Invalid, match="athletics_track"):
        grounds.apply(p, scope, text)


def test_site_fitout_separate_from_interior_question_and_respects_exclusions():
    s = outline("site", grounds=brief(fitout=False))
    assert intent.decide(s, "运动基地，自己发挥")["grounds"]["fitout"]
    assert not intent.decide(s, "运动基地，不要室内")["grounds"]["fitout"]
    s["grounds"]["exteriorOnly"] = "只搭体块"
    assert not intent.decide(s, "运动基地，只搭体块")["grounds"]["fitout"]
    with pytest.raises(Invalid):
        intent.decide(s, "运动基地")


def test_entrance_camera_starts_on_the_measured_path():
    record = dict(paths=[dict(pointsM=[[41, 0, 0], [41, 84, 0]])])
    view = camera.stage(dict(campusSite=record))
    assert view["streetCamera"]["eye"] == [41, 0.5, 1.65]
    assert view["streetCamera"]["target"][:2] == [41, 84]
    assert "streetCamera" not in camera.stage(dict(campusSite=dict(paths=[])))


def test_count_of_premises_not_a_furniture_quantity():
    room = ["住宿", 8, "oak", "paired", ["bed", "locker", "desk"], [8, 8, 2], "door"]
    spec = dict(level=2, north=[room], south=[])
    repaired = interior_plan.normalize_openings(
        spec, {}, "生成一个训练基地", site_overview=True
    )
    assert repaired["north"][0][5] == [7, 7, 2]
    assert (
        interior_plan.normalize_openings(
            spec, {}, "生成一个训练基地，每间8张床", site_overview=True
        )
        is spec
    )
    assert room[5] == [8, 8, 2]


def test_modern_timber_accents_do_not_disable_facade_design():
    plan = dict(door=True, windows=True, roof="flat")
    item = dict(name="研究中心", publicSite="现代园区，暖色木构点缀")
    assert public_facade.select(item, "", plan)["role"] == "research"
    assert public_facade.select(item, "传统建筑", plan) is None


def test_site_with_an_obstructed_entry_rotates_a_large_field_and_protects_the_axis():
    p = task()
    grounds.apply(p, outline("site", grounds=brief()), "运动基地")
    specs = plan.validate(p)
    sites = plan.size_site(p, specs)
    assert sites["size"][0] > 132 and sites["size"][1] > 90
    zones = {
        "hub": [50, 80, 0, 0, 1, "south"],
        "dorm": [50, 60, 0, 0, 1, "south"],
        "field": [50, 25, 0, 0, 1, "south"],
        "support": [50, 12, 0, 0, 1, "center"],
    }
    fitted, positions = plan.fit_layout(sites, specs, dict(zones=zones), lambda: None)
    assert fitted["size"][0] < 210
    x, y, _, angle = positions["hub"][0]
    assert angle == 0
    for key in ("field", "dorm", "support"):
        px, py, _, yaw = positions[key][0]
        w, d, _ = specs[key]["size"]
        if round(yaw / 1.570796) % 2:
            w, d = d, w
        assert abs(px - x) - w / 2 >= 5 or py - d / 2 >= y - 9
    assert grounds.brief(p, specs)["sports"] == ["field"]


def test_direction_constraints_fixed_boundary_and_no_automatic_roads():
    p = task()
    p["fixedSite"] = True
    p["size"] = [180, 150, 18]
    p["items"][1]["region"] = "southeast"
    grounds.apply(
        p,
        outline("site", network="forbidden", grounds=brief(green=False)),
        "运动基地，东南宿舍",
    )
    specs = plan.validate(p)
    assert not p["grounds"]["network"] and not p["grounds"]["green"]
    assert plan.size_site(p, specs) == p
    assert "东南" in str(plan.summary(p))
    kept, poses = plan.fit_layout(
        p,
        specs,
        dict(zones={k: [20, 90, 0, 0, 1, "south"] for k in specs}),
        lambda: None,
    )
    assert kept == p
    x, y, *_ = poses["dorm"][0]
    assert x >= 108 and y <= 60
    p["grounds"]["main"] = "ghost"
    with pytest.raises(Invalid):
        plan.validate(p)


def test_building_profile_never_inherits_parent_or_neighbour_programme():
    def reference(name, parent="学校"):
        return venue.for_item(
            dict(name=name, publicSite="浅色砖墙", detail=parent + "配套，靠近教学楼"),
            parent,
        )

    assert reference("学校食堂")["kind"] == "dining"
    assert reference("图书艺术楼")["kind"] == "library"
    assert reference("医院办公楼", "医院")["kind"] == "office"
    assert reference("附属停车楼") is None


def test_nested_room_is_not_its_parent_and_stale_groups_can_be_rejected():
    recipe = dict(
        subdivision=dict(
            level1=[dict(id="level1/room2"), dict(id="level1/room2/room1")]
        )
    )
    room, unit = storey_assets.room_unit(recipe, "level1/room2/room1/desk1")
    assert room["id"] == "level1/room2/room1" and unit == "desk1"
    with pytest.raises(Invalid):
        storey_assets.room_unit(recipe, "level1/room2/room3/desk1")


def test_summarizing_visual_inventory_preserves_source_and_blocked_evidence():
    source = dict(level1=dict(use="教室", groups=dict(desk=20), audit=["a"] * 900))
    before = deepcopy(source)
    evidence = dict(
        buildings=dict(
            hub=dict(
                measured=dict(blocked=1, tools=["desk"] * 20, interiorLevels=source)
            )
        ),
        retainedFloors=dict(
            hub=dict(rooms={"level1/room1": dict(groups={"desk1": "课桌"})})
        ),
    )
    measured.summarize_buildings(evidence)
    assert source == before
    assert evidence["buildings"]["hub"]["measured"] == dict(
        blocked=1, interiorLevels=dict(level1=dict(use="教室", groups={"desk": 20}))
    )
    assert evidence["retainedFloors"]["hub"]["groups"] == 1
