"""Offline Venue-1 regressions. Synthetic model replies, real WIR-C2 geometry."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import components, floor_load, interiors, venue, venue_layout
from wb.common import Invalid
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.parametric.kit import World
from wb.project import Project
from wb.scene import table
from wb.tasks import Scheduler
from wb.urban import vernacular

STUDY = dict(technology="traditional", decision="干湿分区，主浴池靠内", sources=[])
INTENT = "保留建筑外观，按它原来的用途生成内部结构和细节"


def room(name, kit="desk"):
    return [name, 3, "oak", "perimeter", [kit], [1], "door"]


class Overdrawn:
    ready = plan_relations = True
    model = "offline"

    def __init__(self, count=7):
        self.count = count
        self.infill = False

    def request(self, role, action, guide, ctx, receipt):
        if role == "F":
            assert ctx["evidence"]["venueReview"]["actual"]["level1"]["bathPool"] >= 1
            return {"pass": True, "issues": []}
        if role == "A":
            assert ctx["venue"]["kind"] == "bath"
            return dict(brief="单层传统公共浴场，按净区区分更衣、冲洗和浸浴")
        assert role == "E"
        if action == "build":
            assert ctx["venue"]["kind"] == "bath"
            if ctx["building"].get("infill"):
                self.infill = True
                assert ctx["building"]["daylight"]["facades"]
                return dict(floor="limestone", stairs="east")
            return dict(BASE, levels=1, roof="flat", floor="limestone")
        if "precedents" in ctx:
            return dict(
                purpose="公共浴场",
                study=STUDY,
                floors=[dict(name="公共浴场", theme="hall")],
            )
        assert ctx["study"]["venue"]["kind"] == "bath"
        # Existing walls use a 150 mm furniture setback instead of building
        # a second facade inside the 17.75 m shell.
        assert ctx["netWidthM"] == pytest.approx(
            17.45 if self.infill else 16.35, abs=0.001
        )
        assert (ctx["maxPerRow"], ctx["maxRooms"]) == (
            (5, 7) if self.infill else (4, 6)
        )
        return dict(
            floors=[
                dict(
                    level=1,
                    north=[room("浴场分区" + str(i)) for i in range(self.count)],
                    south=[],
                )
            ]
        )


@pytest.mark.parametrize("count", [1, 5, 7])
def test_generic_or_overflowing_proposal_lands_a_real_bath(count):
    run = Scheduler(Overdrawn(count), {})
    task = run.delegate(None, "浴场", ["bath"], "site")
    item = dict(name="城邦公共浴场", size=[17.75, 16.32, 4.5], retainedExterior=True)
    plan = dict(BASE, levels=1, roof="flat", rooms=["hall"])
    program = interiors.programme(run, propose, task, INTENT, item, plan, 4.22)
    result = interiors.layout(run, propose, task, "bath", INTENT, item, plan, program)
    assert len(run.calls) == 2
    assert any(r["event"] == "venue_floor_repair" for r in run.events)
    c = components.restore(dict(plan=plan, sizeM=item["size"], subdivision=result))
    preflight(c)
    report = interiors.audit(c)["level1"]
    assert {
        "changingBench",
        "bathPool",
        "rinseStation",
        "steamBench",
        "plungePool",
    } <= report["groups"].keys()
    assert not any(s["missing"] for s in report["spaces"])
    assert all(r["northDoor"] for r in result["level1"] if "更衣" in r["name"])
    assert all(not r["northDoor"] for r in result["level1"] if "浴厅" in r["name"])


@pytest.mark.parametrize(
    "depth,fixture", [(2.8, "rinseStation"), (4.2, "plungePool"), (6, "bathPool")]
)
def test_shallow_bath_keeps_a_wet_fixture_without_claiming_an_unbuilt_pool(
    depth, fixture
):
    bounds = [-8.175, -depth / 2, 8.175, depth / 2]
    ref = venue.brief("公共浴场")
    example = interiors.measured_example(
        ref, 1, "浴场", bounds, STUDY, venue_layout.budget(bounds, 1, STUDY)
    )
    planned = interiors.divide(1, "浴场", example, bounds, STUDY)
    assert fixture in {k for r in planned for k, *_ in interiors.groups(r, 16)}
    if depth == 2.8:
        assert planned[0]["name"] == "紧凑冲洗间"
    generic = dict(level=1, north=[room("工作间")], south=[])
    wrong = interiors.divide(1, "浴场", generic, bounds, STUDY)
    assert not venue_layout.recognizable(ref, {"level1": wrong}, example)


def test_unlisted_use_checks_floor_planner_equipment_against_real_placement():
    class Cartographer:
        ready = plan_relations = True
        model = "offline"
        attempts = 0

        def request(self, role, action, guide, ctx, receipt):
            assert role == "E"
            if "precedents" in ctx:
                return dict(
                    purpose="星图绘制馆",
                    study=dict(STUDY, decision="绘制星图需要平整的大幅作图台"),
                    floors=[
                        dict(name="星图绘制室", theme="hall", anchors=["workbench"])
                    ],
                )
            assert ctx["activityKits"] == ["workbench"]
            self.attempts += 1
            kit = "locker" if self.attempts == 1 else "workbench"
            return dict(floors=[dict(level=1, north=[room("绘图室", kit)], south=[])])

    run = Scheduler(Cartographer(), {})
    task = run.delegate(None, "星图", ["star"], "site")
    item = dict(name="星图绘制馆", size=[12, 10, 4.5], retainedExterior=True)
    plan = dict(BASE, levels=1, roof="flat", rooms=["hall"])
    program = interiors.programme(run, propose, task, INTENT, item, plan, 4.22)
    result = interiors.layout(run, propose, task, "star", INTENT, item, plan, program)
    assert run.model.attempts == 2
    assert interiors.groups(result["level1"][0], 16)[0][0] == "workbench"


def test_keep_six_named_rooms_and_front_constraints_without_resizing():
    names = ["接待处", "更衣间", "客房甲", "客房乙", "客房丙", "客房丁"]
    bounds = [-8.175, -5.25, 8.175, 5.25]
    study = dict(
        STUDY,
        spaces=[
            dict(name=n, level=1, separate=True, band="front" if i < 2 else "rear")
            for i, n in enumerate(names)
        ],
    )
    spec = dict(level=1, north=[room(n) for n in names], south=[])
    result = interiors.divide(1, "旅馆", spec, bounds, study)
    assert {r["name"] for r in result if r["northDoor"]} == set(names[:2])
    assert {r["name"] for r in result} == set(names)
    assert all(r["opening"] == "door" for r in result)
    assert len(spec["north"]) == 6
    with pytest.raises(Invalid, match="合计最多6间"):
        interiors.divide(
            1, "旅馆", dict(spec, north=[*spec["north"], room("客房戊")]), bounds, study
        )
    for level, n in [(1, 8), (2, 12)]:
        hint = floor_load.reserve_rooms(None, {level: n})
        floor_load.check_plate(hint, [hint["widthM"], hint["depthM"], 8])


def test_metre_reserve_respects_conversion_and_existing_dimensions():
    row = dict(name="城邦公共浴场", features=dict(building=1), size=[6, 8, 3.1])
    plan = dict(environment="outdoor", items=[row])
    assert venue.for_item(row, "把这栋建筑改成图书馆")["kind"] == "library"
    for prompt in ("宽6米", "6×8", "长八米", "微缩城市"):
        assert not venue.reserve(plan, prompt)
    assert not venue.reserve(dict(plan, fixedSite=True), "生成城邦")
    assert venue.reserve(plan, "生成城邦")
    assert row["size"] == [11, 13, 4.08]
    assert not venue.reserve(plan, "生成城邦")
    assert interiors.requested(
        "为它增加室内", dict(BASE, levels=1), [7, 7, 4], existing=True, adaptive=True
    )


def test_explicit_intent_takes_precedence():
    profile = venue.brief("城邦公共浴场")
    study = dict(STUDY, venue=profile)
    floors = [dict(name="浴场")]
    for prompt in ("只要空房", "不要浴池", "仅做更衣室"):
        assert venue_layout.guidance(study, prompt, {}, floors, 1) is None
    for key in ("spaces", "requirements", "capacity"):
        assert (
            venue_layout.guidance(
                dict(study, **{key: [dict(level=1)]}), INTENT, {}, floors, 1
            )
            is None
        )


@pytest.mark.parametrize("ref", venue.compact_catalog(), ids=lambda d: d["kind"])
def test_representative_measured_layout(ref):
    profile = venue.brief(ref["use"])
    study = (
        dict(STUDY, technology="modern") if ref["kind"] in ("gym", "fitness") else STUDY
    )
    assert profile["kind"] == ref["kind"]
    assert set(profile["anchors"]) <= interiors.KITS.keys()
    for size in (ref["minM"], ref["targetM"]):
        bounds = interiors.space(size, "east", 1)
        spec = interiors.measured_example(
            profile, 1, ref["use"], bounds, study, venue_layout.budget(bounds, 1, study)
        )
        assert spec
        rooms = interiors.divide(1, ref["use"], spec, bounds, study)
        assert all(interiors.groups(r, 16) for r in rooms)
        if ref["kind"] in venue_layout.FOCAL_USE:
            assert venue_layout.recognizable(profile, {"level1": rooms}, spec)
        assert profile["anchors"][0] in {
            k for r in rooms for k, *_ in interiors.groups(r, 16)
        }


def test_hotel_separates_front_desk_from_private_guest_rooms():
    ref = venue.brief("旅馆")
    bounds = interiors.space(ref["targetM"], "east", 1)
    spec = interiors.measured_example(
        ref, 1, "旅馆", bounds, STUDY, venue_layout.budget(bounds, 1, STUDY)
    )
    rooms = interiors.divide(1, "旅馆", spec, bounds, STUDY)
    private = [room for room in rooms if room["fixture"] == "bed"]
    assert len(private) == 4
    assert all(room["opening"] == "door" and not room["northDoor"] for room in private)
    assert {room["fixture"] for room in rooms if room["northDoor"]} == {
        "reception",
        "washroom",
    }


def test_prayer_hall_has_oriented_rows_without_pews():
    ref = venue.brief("清真寺")
    bounds = interiors.space(ref["targetM"], "east", 1)
    spec = interiors.measured_example(
        ref, 1, "礼拜厅", bounds, STUDY, venue_layout.budget(bounds, 1, STUDY)
    )
    rooms = interiors.divide(1, "礼拜厅", spec, bounds, STUDY)
    rows = [g for r in rooms for g in interiors.groups(r, 16)]
    assert not {"pew", "shrine"}.intersection(k for k, *_ in rows)
    mats = [(x, y, turn) for k, x, y, turn in rows if k == "prayerRug"]
    assert len(mats) >= 4
    assert len({turn for _, _, turn in mats}) == 1


def bath_upgrade(folder):
    world = World("城邦公共浴场", [32, 32, 18], "Venue-1 传统浴场改造验证")
    world.define("bath", vernacular.build("bath", "tile", 4))
    target = world.put(
        "bath",
        [16, 16, 0],
        "world",
        scale=[18.03 / 0.93, 20, 13],
        colors={"wall": "cream", "window": "green_glass"},
        name="城邦公共浴场",
        kind="item_landmark",
    )
    scene = world.scene()
    project = Project(folder, True)
    project.accept(project.offer(project.base, scene), project.base)
    flow = CreationFlow(
        project, Library(project), Overdrawn(), BlenderBuilder(detect())
    )
    cid = flow.execute(INTENT, target)
    result = project.candidate.value
    assert flow.component_evidence["maxCornerErrorM"] < 1e-5
    obj = table(result.data["objects"])[target]
    recipe = obj["geometry"]["architecture"]
    measured = recipe["evidence"]
    assert not measured["blocked"] and not measured["overlaps"]
    assert measured["interiorLevels"]["level1"]["groups"]["bathPool"]
    project.accept(cid, project.base)
    assert table(Project(folder).formal()[1].data["objects"])[target]["geometry"][
        "architecture"
    ] == deepcopy(recipe)
    return target


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_selected_urban_bath_preserves_shell_and_reopens(tmp_path):
    bath_upgrade(tmp_path / "WIR")
