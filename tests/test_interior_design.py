"""Interior-2, local ENU metres. Test both projections and final component solids."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import components, interiors
from wb import interior_design as design
from wb.common import Invalid
from wb.component_edit import preflight

SOURCE = dict(
    sources=["oodi", "smith"],
    decision="根据工作和接待强度分配主次面积",
    technology="traditional",
)


def entry(kind, weight=1, layout="perimeter", extras=()):
    return [kind, weight, "oak", layout, [kind, *extras]]


def test_references_and_ownership():
    assert len(design.notes()) >= 8
    refs = design.study(SOURCE)
    assert (
        design.study(dict(SOURCE, decision="参考动线" * 80))["decision"]
        == "参考动线" * 80
    )
    assert refs["sources"][0]["url"].startswith("https://oodihelsinki.fi/")
    for bad in (["x"], ["oodi", "oodi"], ["smith", "oodi", "plural"]):
        with pytest.raises(Invalid):
            design.study(dict(SOURCE, sources=bad))
    intent = dict(scope="object", interior=True)
    shop = dict(features=dict(building=1))
    shelf = dict(features=dict(case=1))
    design.check_ownership(intent, dict(items=[shop], environment="outdoor"))
    design.check_ownership(intent, dict(items=[shelf], environment="indoor"))
    design.check_ownership(
        dict(intent, scope="site"), dict(items=[shop, shelf], environment="outdoor")
    )
    for env in ("indoor", "outdoor"):
        with pytest.raises(Invalid):
            design.check_ownership(intent, dict(items=[shop, shelf], environment=env))


def test_dominant_space_and_entrance():
    assert design.depth_share([entry("a", 7)], [entry("b", 3)]) == pytest.approx(0.7)
    assert design.widths([entry("a", 8), entry("b", 2)], 14) == pytest.approx(
        [10.6, 3.4]
    )
    assert design.widths([entry("a", 2), entry("b", 1)], 15) == pytest.approx([10, 5])
    size = [22, 22, 8]
    spec = dict(
        level=1,
        north=[entry("reading", 7), entry("desk", 3)],
        south=[entry("locker"), entry("reception")],
        northShare=0.65,
    )
    rooms = interiors.divide(
        1, "工作空间", spec, interiors.space(size, "east", 1), SOURCE
    )
    a, b, d, e = rooms[0]["boundsM"]
    south = rooms[2]["boundsM"]
    assert b - south[3] == pytest.approx(1.8)
    assert e - b > south[3] - south[1]
    assert south[2] == -0.9 and rooms[3]["boundsM"][0] == 0.9
    assert interiors.space(size, "east", 1)[2] - interiors.space(size, "east", 2)[
        2
    ] == pytest.approx(3.05)
    recipe = dict(
        plan=dict(BASE, levels=1, rooms=["hall"]),
        sizeM=size,
        subdivision=dict(level1=rooms),
    )
    built = components.restore(recipe)
    preflight(built)
    assert built.cells == components.restore(deepcopy(recipe)).cells
    assert "display" not in built.tools
    assert any(c[1] == "top" and 3.12 in c[6:8] for c in built.cells)


@pytest.mark.parametrize("kind", list(interiors.KITS))
@pytest.mark.parametrize("reverse", [True, False])
def test_furniture_groups(kind, reverse):
    size = [24, 28, 8] if kind == "badmintonCourt" else [16, 17, 8]
    spec = dict(
        level=2,
        north=[entry("stage" if reverse else kind)],
        south=[entry(kind if reverse else "stage")],
    )
    study = dict(
        SOURCE,
        technology="traditional" if kind in interiors.available(SOURCE) else "modern",
    )
    rooms = interiors.divide(2, "活动区", spec, interiors.space(size, "east"), study)
    recipe = dict(
        plan=dict(BASE, rooms=["hall", "hall"], roof="flat"),
        sizeM=size,
        subdivision=dict(level2=rooms),
    )
    built = components.restore(recipe)
    preflight(built)
    evidence = interiors.audit(built)["level2"]
    assert evidence["groups"][kind] >= 1
    assert evidence["spaces"][int(reverse)]["missing"] == {}
    if study["technology"] == "traditional":
        assert not {"microphone", "display"} & built.tools
    if kind == "archive":
        assert any(
            turn != 0 for k, _, _, turn in interiors.groups(rooms[int(reverse)], 3)
        )


def test_unavailable_and_historical_fixtures():
    assert "divider" in interiors.available(SOURCE)
    assert "screen" not in interiors.available(SOURCE)
    assert "screen" in interiors.available(dict(SOURCE, technology="modern"))
    entry_req = dict(level=1, quote="摆两座屏风", kit="divider", count=2)
    refs = interiors.requirements(
        [
            entry_req,
            entry_req,
            dict(entry_req, level=3),
            dict(entry_req, quote="加电视"),
            dict(entry_req, kit="screen"),
        ],
        "在一楼摆两座屏风",
        2,
        SOURCE,
    )
    assert refs == [entry_req]
    assert interiors.unfulfilled(
        dict(requirements=refs), "level1", dict(divider=1)
    ) == {"divider": 1}
    assert not interiors.unfulfilled(dict(requirements=refs), "level2", {})
    with pytest.raises(Invalid, match="历史"):
        interiors.divide(
            1,
            "舞台",
            dict(level=1, north=[entry("screen")], south=[]),
            [-5, -4, 5, 4],
            SOURCE,
        )
    rooms = interiors.divide(
        1,
        "大厅",
        dict(level=1, north=[entry("reception", extras=["archive", "desk"])], south=[]),
        [-4, -4, 4, 4],
        SOURCE,
    )
    recipe = dict(
        plan=dict(BASE, levels=1, rooms=["hall"], roof="flat"),
        sizeM=[12, 13, 5],
        subdivision=dict(level1=rooms),
        repeatLimits=dict(level1=1),
    )
    built = components.restore(recipe)
    report = interiors.audit(built)["level1"]["spaces"][0]
    assert report["missing"] == dict(archive=1, desk=1)
    assert report["areaM2"] == 64
    assert len(interiors.groups(rooms[0], 16)) <= 3


def test_no_repetition_without_demand_and_no_corridor_blockage():
    spec = dict(
        level=1, north=[entry("reading", extras=["archive"]) + [[1, 3]]], south=[]
    )
    room = interiors.divide(1, "工作空间", spec, [-6, -6, 6, 6], SOURCE)[0]
    groups = interiors.groups(room, 16)
    assert [k for k, *_ in groups].count("reading") == 1
    assert [k for k, *_ in groups].count("archive") == 3
    room["quantities"] = [1, 1]
    assert len(interiors.groups(room, 16)) == 2
    divider = ((0.2, 3, 5.8, 4), "desk", 0)
    rear = ((1, 5, 3, 5.7), "archive", 0)
    assert design.accessible(6, 6, [rear])
    assert not design.accessible(6, 6, [rear, divider])
    for wrong in ([0, 2], [2, True], [16, 1], [1]):
        spec["north"][0][5] = wrong
        with pytest.raises(Invalid):
            interiors.divide(1, "工作空间", spec, [-6, -6, 6, 6], SOURCE)


def test_narrow_room_reconsiders_greedy_order():
    # A large table can fit by reserving wall space before placing the desk.
    spec = dict(
        level=1,
        north=[entry("desk", extras=["archive", "reading"]) + [[1, 2, 1], "wide"]],
        south=[],
    )
    room = interiors.divide(
        1, "工作空间", spec, [-2.165625, -3.77, 2.165625, 5.24], SOURCE
    )[0]
    groups = interiors.groups(room, 16)
    assert sorted(k for k, *_ in groups) == ["archive", "archive", "desk", "reading"]
    assert groups == interiors.groups(deepcopy(room), 16)


def test_one_owner_per_level_and_best_feasible_draft():
    from wb.composition.flow import propose
    from wb.tasks import Scheduler

    class Planner:
        ready = True
        plan_relations = True

        def request(self, role, action, guide, ctx, rec):
            assert role == "E" and action == "delegate"
            if "precedents" in ctx:
                return dict(
                    purpose="住宅",
                    study=SOURCE,
                    floors=[
                        dict(name="大厅", theme="hall"),
                        dict(name="卧室", theme="bedroom"),
                    ],
                )
            assert len(ctx["assigned"]) == 1
            assert ctx["study"]["sources"][0]["id"] == "oodi"
            floor = int(next(iter(ctx["assigned"])))
            return dict(
                floors=[
                    dict(
                        level=floor,
                        north=[
                            entry("desk" if floor == 1 else "bed")
                            + [[16 if floor == 1 else 1]]
                        ],
                        south=[],
                    )
                ]
            )

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "室内分配", ["test"], "site")
    p = dict(levels=2, stairs="east")
    item = dict(name="小屋", size=[9, 9, 8])
    program = interiors.programme(run, propose, task, "两层", item, p, 4)
    floors = interiors.layout(run, propose, task, "test", "两层", item, p, program)
    assert len(run.tasks) == 3 and len(run.calls) == 4
    assert len(interiors.groups(floors["level1"][0], 16)) < 16
    assert len(interiors.groups(floors["level2"][0], 16)) == 1


@pytest.mark.parametrize("technology", ["traditional", "modern"])
def test_source_annotation_does_not_discard_valid_floors(technology):
    from wb.composition.flow import propose
    from wb.tasks import Scheduler

    class Planner:
        ready = True
        plan_relations = True

        def request(self, role, action, guide, ctx, rec):
            return dict(
                purpose="住宅的用途说明" * 40,
                study=dict(SOURCE, sources=["unknown"], technology=technology),
                floors=[dict(name="卧室", theme="bedroom")],
            )

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "室内分配", ["test"], "site")
    p = interiors.programme(
        run,
        propose,
        task,
        "一层",
        dict(name="小屋", size=[9, 9, 4]),
        dict(levels=1, stairs="east"),
        4,
    )
    assert len(run.calls) == 1 and p["floors"][0]["name"] == "卧室"
    assert not p["study"]["sources"]
    assert p["study"]["technology"] == technology
    assert p["purpose"] == "小屋"
    assert any(e["event"] == "interior_reference_omitted" for e in run.events)


@pytest.mark.parametrize(
    "opening,width", [("door", 1.04), ("wide", 2.4), ("open", None)]
)
def test_entry_wall_is_physical_and_matches_privacy(opening, width):
    size = [10, 12, 5]
    spec = dict(level=1, north=[entry("dining") + [[1], opening]], south=[])
    bounds = interiors.space(size, "east", 1)
    rooms = interiors.divide(1, "公共空间", spec, bounds, SOURCE)
    recipe = dict(
        plan=dict(BASE, levels=1, rooms=["hall"], roof="flat"),
        sizeM=size,
        subdivision=dict(level1=rooms),
    )
    built = components.restore(recipe)
    preflight(built)
    headers = [cell[6] for cell in built.cells if cell[:2] == ["level1", "header"]]
    assert headers == ([width] if width else [])
    if opening != "door":
        with pytest.raises(Invalid, match="寝居"):
            interiors.divide(
                1,
                "卧室",
                dict(spec, north=[entry("bed") + [[1], opening]]),
                bounds,
                SOURCE,
            )
