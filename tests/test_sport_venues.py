"""Venue-1. Measured indoor sports areas and editable WIR fittings, ENU metres."""

import pytest

from tests.test_architecture import BASE
from wb import components, interiors, sport_fixtures, venue, venue_layout
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.tasks import Scheduler

STUDY = dict(technology="modern", decision="运动主厅与器材区分开", sources=[])


@pytest.mark.parametrize("name,pitch", [("体育馆", 6.5), ("剧院", 5.0)])
def test_public_halls_reserve_height_before_furnishing(name, pitch):
    from wb import architecture

    size = [34, 24, 12]
    item = dict(name=name, size=size, publicSite="公共园区", siteOverview=True)
    assert architecture.hall_pitch(item, "设计一座文化中心") == pitch
    limits = architecture.capacity(size, min_pitch=pitch)
    assert all(
        n * pitch <= size[2] - architecture.roof_caps(size)[roof]
        for roof, n in limits["maxLevels"].items()
    )
    assert architecture.hall_pitch(item, "需要一栋二层的建筑") == 2.8
    assert architecture.hall_pitch(dict(item, siteOverview=False), "翻修") == 2.8


def _measured(name, size):
    profile = venue.for_item(dict(name=name, publicSite=True), "建设学校和配套场馆")
    bounds = interiors.space(size, "east", 1)
    limits = venue_layout.budget(bounds, 1, STUDY)
    spec = interiors.measured_example(profile, 1, name, bounds, STUDY, limits)
    assert spec
    rooms = interiors.divide(1, name, spec, bounds, STUDY)
    assert venue_layout.recognizable(profile, {"level1": rooms}, spec)
    return rooms


def _restore(size, rooms):
    recipe = dict(
        plan=dict(BASE, levels=1, roof="flat", rooms=["hall"]),
        sizeM=size,
        subdivision=dict(level1=rooms),
    )
    c = components.restore(recipe)
    preflight(c)
    report = interiors.audit(c)["level1"]
    assert not any(space["missing"] for space in report["spaces"])
    return c, report["groups"]


def test_spanning_hall_retains_playing_area_and_separate_changing_facilities():
    size = [30, 22, 12]
    rooms = _measured("学校体育馆", size)
    c, groups = _restore(size, rooms)
    assert groups == dict(
        badmintonCourt=1, bleachers=4, changingBench=2, storageRack=2, locker=3
    )
    assert all(x.get("opening") == "door" for x in rooms if "更衣" in x["name"])
    poses = interiors.groups(rooms[0], 16)
    suggested = dict(rooms[0], relations=[["bleachers", "face", "badmintonCourt", ""]])
    assert interiors.groups(suggested, 16) == poses
    court = next(p for p in poses if p[0] == "badmintonCourt")
    seats = [(x, t) for k, x, _, t in poses if k == "bleachers"]
    assert {turn for _, turn in seats} == {-1, 1}
    assert all((court[1] - x) * turn > 0 for x, turn in seats)
    cells = [c.cells[i][1] for i in c.index.members("level1/room1/badmintonCourt1")]
    assert {"sportMat", "netTape", "courtStripe", "netPost", "meshCord"} <= set(cells)
    assert c.index.nodes["level1/room1/badmintonCourt1"]["name"].startswith("羽毛球场")


@pytest.mark.parametrize(
    "name,size,activity",
    [
        ("健身中心", [19, 14, 4.5], {"treadmill", "weightBench"}),
        ("Gymnasium", [15, 22, 9], {"badmintonCourt"}),
        ("乒乓球馆", [16, 12, 5], {"tableTennis"}),
        ("体育馆", [9, 8, 4.5], {"tableTennis"}),
    ],
)
def test_sports_hall_uses_actual_room_capacity(name, size, activity):
    rooms = _measured(name, size)
    _, groups = _restore(size, rooms)
    assert activity <= groups.keys()
    assert not {"chalkboard", "desk"} & groups.keys()


def test_historic_rooms_exclude_modern_exercise_equipment():
    assert (
        not sport_fixtures.KITS.keys()
        & interiors.available(dict(technology="traditional")).keys()
    )


def test_generic_classroom_proposal_cannot_replace_a_sports_hall():
    class Classroom:
        ready = plan_relations = True
        model = "offline"

        def request(self, role, action, guide, ctx, receipt):
            assert role == "E"
            if "precedents" in ctx:
                return dict(
                    purpose="综合体育馆",
                    study=STUDY,
                    floors=[dict(name="多用途运动空间", theme="hall")],
                )
            assert ctx["study"]["venue"]["kind"] == "gym"
            return dict(
                floors=[
                    dict(
                        level=1,
                        north=[
                            [
                                "普通教室",
                                7,
                                "oak",
                                "paired",
                                ["chalkboard", "desk"],
                                [1, 6],
                                "wide",
                            ]
                        ],
                        south=[],
                    )
                ]
            )

    run = Scheduler(Classroom(), {})
    task = run.delegate(None, "体育馆", ["gym"], "site")
    text = "生成综合学校，保留体育场馆"
    item = dict(name="体育馆", size=[30, 22, 12], publicSite=True, siteOverview=True)
    plan = dict(BASE, levels=1, roof="flat", rooms=["hall"])
    program = interiors.programme(run, propose, task, text, item, plan, 11.72)
    result = interiors.layout(run, propose, task, "gym", text, item, plan, program)
    assert any(r["event"] == "venue_floor_repair" for r in run.events)
    assert {r["purpose"] for r in result["level1"]} == {"室内羽毛球场"}
    assert program["floors"][0]["name"] == "室内羽毛球场"
    _, groups = _restore(item["size"], result["level1"])
    assert groups.get("badmintonCourt") == 1 and "chalkboard" not in groups
