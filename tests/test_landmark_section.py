"""LandmarkSection-1 integration, local ENU metres, conceptual area estimates."""

from copy import deepcopy

import pytest

from wb import components, interiors, landmark
from wb import landmark_section as section
from wb.assetlib_landmark import select_stock
from wb.common import canonical
from wb.component_edit import preflight
from wb.composition.flow import propose
from wb.landmark_skin import daylight_plan
from wb.project import Project
from wb.responsibility import representative_surfaces
from wb.tasks import Scheduler
from wb.urban.landmarks import transition

from .test_architecture import BASE
from .test_landmark_design import BareFloor


def test_confirmation_does_not_reverse_exclusions():
    text = "设计带中庭但不要自动扶梯的大型公共图书馆"
    form = landmark.brief(text)["section"]
    assert form["circulation"] == "atrium"
    assert (
        landmark.scope_text("设通高中庭，不设自动扶梯，配楼梯", text, form)
        == "设通高中庭，不设自动扶梯，配楼梯"
    )
    exclusion = "不设电梯和自动扶梯，以楼梯衔接"
    assert landmark.scope_text(exclusion, text, form) == exclusion
    assert (
        landmark.scope_text("正中扶梯", "设计带上下行扶梯的大型会展中心") == "正中扶梯"
    )
    assert "中庭" not in landmark.scope_text(
        "设中庭", "大型场馆仅外观", dict(circulation="gallery")
    )
    assert (
        section.choice(
            "不要中庭",
            dict(interior=True, floors=[{}, {}]),
            dict(circulation="escalators"),
        )["circulation"]
        == "gallery"
    )


@pytest.mark.parametrize(
    "caption,motor",
    [
        ("大型科技馆，一层展览，二层自习，三层报告厅。有自动扶梯和中庭", True),
        (
            "大型公共图书馆，一层儿童阅览和借还，二层藏书和自习，三层报告厅。设中庭",
            False,
        ),
    ],
)
def test_four_sided_gallery_responds_to_activity_and_actual_circulation(
    tmp_path, caption, motor
):
    ref = landmark.brief(caption)
    section.allocate(ref)
    size = ref["sizeM"]
    plan = dict(
        BASE,
        levels=ref["levels"],
        roof="flat",
        rooms=["hall"] * ref["levels"],
        bays=9,
        sides=8,
    )
    daylight = daylight_plan(ref, plan["levels"])
    mass = section.design(ref, size, plan, (size[2] - 0.28) / ref["levels"], daylight)
    assert mass["gallery"] == "Gallery-1"
    assert mass["loopM"] - 0.16 >= 2.5
    assert bool(mass["circulation"] == "escalators") == motor
    run = Scheduler(BareFloor(ref["use"]), {})
    task = run.delegate(None, ref["use"], ["hall"], "site")
    item = dict(id="hall", name=ref["use"], size=size, landmark=ref)
    programme = interiors.programme(
        run, propose, task, caption, item, plan, ref["pitchM"]
    )
    programme["study"]["section"] = mass
    rooms = interiors.layout(run, propose, task, "hall", caption, item, plan, programme)
    from types import SimpleNamespace

    run.model.landmark_design = True
    run.ask = lambda *args: dict(kits=[x["kit"] for x in args[3]["fixtureChoices"]])
    flow = SimpleNamespace(project=Project(tmp_path / "wir", True), run=run)
    stock = select_stock(flow, task, rooms, caption, ref["pitchM"], programme["study"])
    recipe = dict(
        plan=plan,
        sizeM=size,
        clearanceM=0.05,
        subdivision=rooms,
        landmarkFacade=ref["facade"],
        landmarkDaylight=daylight,
        landmarkMassing=mass,
        fixtureStock=stock,
    )
    c = components.restore(recipe)
    assert c.pitch == pytest.approx(ref["pitchM"])
    assert c.stock_used
    assert c.counts["escalators"] == (4 if motor else 0)
    assert c.counts["flights"] == 4
    assert {"column", "guideLamp", "gardenSeat"} <= c.tools
    assert all(r.get("galleryLayout") for floor in rooms.values() for r in floor)
    assert sum(section.areas(size, mass)) < ref["grossM2"]
    preflight(c)
    assert components.restore(deepcopy(recipe)).cells == c.cells


def test_district_transition_does_not_extend_the_lot():
    anchor = {"name": "学校", "size": [68, 55, 21]}
    fixed = [(anchor, 0, 0, 0)]
    dims = (18, 14, 23)
    assert transition(fixed, ["学校"], 0, -120, *dims, 0) == dims
    south = transition(fixed, ["学校"], 0, -39, *dims, 0)
    side = transition(fixed, ["学校"], 46, 0, *dims, 0)
    assert south[2] < side[2] < dims[2]
    assert all(a <= b for a, b in zip(south, dims))


def test_large_support_inventory_samples_physical_groups_without_mixing_rooms():
    rooms = []
    supports = []
    for i in range(10):
        rid = "level1/room" + str(i + 1)
        groups = [
            dict(path=f"{rid}/archive{j + 1}", centerM=[0, j, 1]) for j in range(16)
        ]
        rooms.append(dict(id=rid, groups=groups))
        supports.extend(
            dict(path=f"{g['path']}/shelf3", freeM=[[1, 2, 3]], boxM=[0, 0, 0, 1, 2, 1])
            for g in groups
        )
    data = dict(inventory=rooms, supports=supports)
    before = canonical(data)
    sample = representative_surfaces(data)
    assert canonical(data) == before
    assert len(sample["supports"]) == 10
    assert all(row in supports for row in sample["supports"])
    assert all(r["groups"][0]["totalOfKind"] == 16 for r in sample["inventory"])
    assert len(canonical(sample)) < 26000
