"""Regressions derived from TEST2. No credentials or desktop files required."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from tests.test_components import ROOM, recipe
from tests.test_composition import PLAN, Synthetic
from wb import architecture, component_edit, components
from wb.common import Invalid, uid
from wb.composition import flow, recovery
from wb.creation import CreationFlow
from wb.library import Library
from wb.progressive import BuildStream
from wb.project import Project
from wb.tasks import Scheduler


def test_cross_region_route_direction():
    from wb.composition.landscape import directional_site

    run = Scheduler(None, {})
    p = {"size": [420, 240, 120]}
    site = {
        "surface": "concrete",
        "wall": "none",
        "terrain": {"waterM": 0, "axis": "x", "center": 50, "reliefM": 0},
    }
    east = directional_site(run, p, site, "东西向道路")
    assert east["terrain"]["axis"] == "y"
    assert directional_site(run, p, east, "南北向主干路") == site
    assert directional_site(run, p, east, "道路旁种树") == east


def test_landscape_survives_invalid_site_routes_and_deck():
    from wb.composition import landscape
    from wb.parametric.kit import World
    from wb.scene import SceneCheck

    class BadPlanner:
        ready = True
        model = "local"

        def request(self, role, action, guide, ctx, rec):
            return {"invalid": True}

    run = Scheduler(BadPlanner(), {})
    choices = []

    def choose(plan):
        assert plan["reason"] and "retry" in plan["options"]
        choices.append(plan["title"][0])
        return "use_plan"

    run.choose = choose
    p = dict(
        name="通桥",
        style="石板",
        environment="outdoor",
        landscape=True,
        size=[93, 83, 14],
    )
    text = "南北向河流，两岸丘陵，东西向高架桥"
    site, _ = flow.environment(run, p, text)
    p.update(terrain=site["terrain"], groundCover=site["surface"])
    p["routes"] = landscape.connect(run, p, site, text, flow.propose)
    w = World("test", p["size"], "outdoor")
    w.namespace = "compose"
    w.group("site", "test")
    landscape.ground(w, p, dict(floor="grass"))
    ids = landscape.reserve(w, p)
    root = run.delegate(None, "test", [o["id"] for o in w.objects], "reference")
    network = landscape.build(run, root, w, p, text, flow.propose, ids)
    assert choices == ["B", "D", "E"] and len(run.warnings) == 3
    link = network["links"][0]
    assert link["axis"] == "x" and link["bridge"] and link["deckM"] > 3
    value = w.scene()
    value.data["settings"]["parametric"] = dict(plan=p)
    assert SceneCheck().run(value)["collision"] == "pass"


def test_envelope_and_overlapping_arrays():
    assert architecture.validate(dict(BASE, levels=16, roof="flat"), [36, 36, 120]) > 7
    assert architecture.validate(dict(BASE, levels=10, roof="flat"), [120, 90, 45]) > 4
    from wb.composition.plan import validate

    plan = deepcopy(PLAN)
    plan["items"][0]["detail"] = "复杂开间" * 100
    validate(plan)
    operations = recovery.operations(
        [
            "box iron 50 10 50 100 4 4 y 3 40",
            "box iron 50 10 50 100 4 4 y 2 80",
            "column ivory 10 10 50 6 6 90 x 4 40",
            "ring brass 50 50 40 10 10 10 orbit 4 10",
        ],
        flow.instruction,
    )
    assert len(operations) == 3 and operations[-1][8][-1] == 0
    flow.check_ops(operations)
    dual = recovery.operations(
        ["box brass 50 24 50 6 6 6 x 2 88 z 2 40"], flow.instruction
    )
    assert len(dual) == 2
    flow.check_ops(dual)


def test_branch_return_and_advice():
    class Model:
        ready = True
        model = "local"

        def request(self, role, action, guide, ctx, rec):
            if action == "propose":
                assert len(ctx["reasons"]) == 2
                return dict(advice="重置分区")
            return dict(key=1)

    run = Scheduler(Model(), {})
    root = run.delegate(None, "owner", ["i", "x"], "layout")
    branch = run.delegate(root, "one", ["i"], "layout")
    keep = run.part(branch, "i", "kept", "kept")
    run.deliver(keep, keep.brief(), {next(iter(keep.scope)): 1}, uid())
    attempts = []

    def check(reply):
        child = run.part(branch, "i", "section", "new")
        attempts.append(child)
        if len(attempts) < 4:
            raise Invalid("分室错误")
        run.deliver(child, child.brief(), {next(iter(child.scope)): reply}, uid())
        return reply

    assert flow.propose(run, "E", "build", "", {}, check, branch) == dict(key=1)
    assert (
        len(attempts) == 4 and keep.id in run.tasks and attempts[0].id not in run.tasks
    )
    assert any(e["event"] == "coordinate" for e in run.events)
    run.deliver(branch, branch.brief(), {"i": 1}, uid())
    with pytest.raises(Invalid):
        run.deliver(attempts[0], attempts[0].brief(), {}, uid())


def test_progress_and_confirmed_recovery(tmp_path):
    p = Project(tmp_path / "wir", True)

    class Trouble(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            if role == "F":
                assert ctx["confirmedAlternatives"]
                return {"pass": False, "issues": ["需要检查饰面"]}
            if role == "E" and action == "propose":
                return {"advice": "重试"}
            return super().request(role, action, guide, ctx, rec)

    engine = CreationFlow(p, Library(p), Trouble(True), None)
    run = engine.run
    run.frame = BuildStream(run, p.doc)

    def choose(plan):
        assert plan["reason"]
        return "draft" if "draft" in plan["options"] else "mass"

    run.choose = choose
    engine.execute("陶艺工坊")
    frames = run.frame.since(0)
    assert [x["step"] for x in frames] == [1, 2, 3]
    assert not run.frame.since(3) and len(run.frame.since(2)) == 1
    assert all(not o["selectable"] for f in frames for o in f["objects"])
    assert len(p.candidate.evidence["warnings"]) == 3
    assert not p.doc["revision"] and run.conclusion["state"] == "candidate"


def test_placement_and_fireplace_header():
    a = recipe()
    first = a["subdivision"]["level2"][0]
    first["fixture"] = "fireplace"
    component_edit.apply(
        a,
        ROOM,
        dict(
            add=[
                dict(kind="lamp", color="brass", side="west"),
                dict(kind="chair", color="oak", side="north"),
            ]
        ),
    )
    c = components.restore(a)
    assert ROOM + "/extra1" in c.index.nodes
    assert min(v[8] for v in c.cells if v[1] == "header") > 0
    component_edit.preflight(c)


def test_elevation_and_rebuild():
    for skin in ("fins", "pilasters", "illuminated"):
        c = architecture.Construction(
            dict(BASE, bays=5, sides=3), [28, 14, 12], elevation=skin
        ).make()
        assert {"fin", "pilaster", "strip_light"} & c.tools
        component_edit.preflight(c)


@pytest.mark.parametrize(
    "size", [[12, 9, 6], [8, 6, 3.2], [6, 5, 2.7], [14, 11, 7], [60, 60, 100]]
)
def test_building_capacity_matches_validator(size):
    limits = architecture.capacity(size)
    for roof, maximum in limits["maxLevels"].items():
        for levels in range(1, 17):
            plan = dict(BASE, roof=roof, levels=levels, bays=1, sides=1)
            if levels <= maximum:
                assert architecture.validate(plan, size) >= 2.8
            else:
                with pytest.raises(Invalid, match="最多层数"):
                    architecture.validate(plan, size)
    if limits["maxLevels"]["flat"]:
        for key in ("bays", "sides"):
            for n in range(1, 10):
                plan = dict(BASE, roof="flat", levels=1, bays=1, sides=1)
                plan[key] = n
                if n in limits[key]:
                    architecture.validate(plan, size)
                else:
                    with pytest.raises(Invalid):
                        architecture.validate(plan, size)


@pytest.mark.parametrize("owner", ["house", "world/region/prototype"])
def test_room_ids_are_relative_to_building(owner):
    from types import SimpleNamespace

    from wb import subdesign

    def part(parent, anchor, key, goal):
        scope = anchor + "/" + key
        return SimpleNamespace(
            scope={scope}, depth=parent.depth + 1, brief=lambda: scope
        )

    def propose(run, role, action, guide, ctx, check, task):
        row = dict(
            name="archive", weight=1, fixture="empty", color="oak", delegate=False
        )
        rows = [dict(row, delegate=True), row] if task.depth == 2 else [row]
        return check(dict(rooms=rows))

    run = SimpleNamespace(part=part, deliver=lambda *args: None)
    result = subdesign.layout(
        run,
        propose,
        SimpleNamespace(depth=1),
        owner,
        "",
        dict(name="archive", size=[18, 12, 10]),
        dict(BASE, rooms=["hall", "hall"]),
        [2],
        None,
        4,
    )
    assert [r["id"] for r in result["level2"]] == ["level2/room1/room1", "level2/room2"]
