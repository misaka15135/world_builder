"""C2.4 offline regression with real topology, evidence and transaction checks."""

from copy import deepcopy

import pytest

from tests.test_composition import PROGRAMS, Synthetic
from wb.common import Invalid, canonical
from wb.composition import landscape
from wb.composition.flow import shape_tree
from wb.creation import CreationFlow
from wb.library import Library
from wb.parametric.kit import World
from wb.project import Project
from wb.scene import SceneCheck, table
from wb.tasks import Scheduler


class Designer(Synthetic):
    def request(self, role, action, guide, ctx, rec):
        if role == "A" and "current" in ctx:
            if ctx["intent"] == "bad":
                return dict(ctx["current"], position=[999, 0, 0])
            if ctx["intent"] == "remodel":
                return dict(ctx["current"], remodel=True)
            return dict(ctx["current"], color="teal", resize=0.8, turnDeg=90)
        if role == "E" and "after" in ctx:
            return dict(
                object_id=ctx["target"],
                tool=ctx["after"]["tool"],
                parameters=ctx["after"]["parameters"],
            )
        if role == "E" and "previousProgram" in ctx:
            return dict(
                parts=["cylinder bronze 50 50 23 70 70 46", *PROGRAMS["lathe"][1:]]
            )
        if role == "E" and "routes" in ctx:
            return dict(deck="slate", rail="iron", spacingM=3, markings=True)
        return super().request(role, action, guide, ctx, rec)


def test_refine_chain_and_undo(tmp_path):
    p = Project(tmp_path / "proj", True)

    def run(text, target=None, source=None):
        return CreationFlow(p, Library(p), Designer(), None).execute(
            text, target, source=source
        )

    first = run("工坊")
    before = deepcopy(p.candidate.value.data)
    target = "item_lathe_0001"
    second = run("rotate", target, first)
    assert p.candidate.value.diff(before, target) == [target] and not p.value
    obj = table(p.candidate.value.data["objects"])[target]
    assert obj["transform"]["scale"] == [0.8] * 3
    assert obj["materialSlots"][0] == "teal"
    with pytest.raises(Invalid):
        run("bad", target, second)
    with pytest.raises(Invalid):
        run("rotate", target, first)
    assert p.candidate.id == second
    p.undo_edit(second)
    assert canonical(p.candidate.value.data) == canonical(before)
    third = run("remodel", target, first)
    p.accept(third, p.base)
    final = Project(p.file.root).value
    assert final.diff(before, target) == [target]
    assert table(final.data["objects"])[target]["geometry"]["program"][0][1] == "bronze"


def test_recursive_scope_and_assembly():
    r = Scheduler(Designer(), {})
    t = r.delegate(None, "root", ["item"], "layout")
    for depth in range(6):
        parent = t
        key = next(iter(parent.scope))
        t = r.part(parent, key, "child", str(depth))
        with pytest.raises(Invalid):
            r.part(parent, key, "child", "duplicate")
        with pytest.raises(Invalid):
            r.deliver(parent, parent.brief(), {key: "early"}, "early")
    with pytest.raises(Invalid):
        r.part(t, next(iter(t.scope)), "child", "overflow")
    with pytest.raises(Invalid):
        r.part(parent, "outside", "escape", "invalid")
    for t in reversed(list(r.tasks.values())):
        r.deliver(t, t.brief(), {next(iter(t.scope)): "digest"}, t.id)
    assert all(t.state == "done" for t in r.tasks.values())


def test_shape_child():
    class Parts(Designer):
        def request(self, role, action, guide, ctx, rec):
            if "assignment" not in ctx:
                return dict(axis="z", cut=45, children=["base", "top"])
            if ctx["assignment"] == "base":
                return dict(parts=["box oak 50 50 50 100 100 100"])
            return dict(
                parts=["cylinder brass 50 50 40 80 80 80", "box teal 50 50 90 60 60 20"]
            )

    run = Scheduler(Parts(), {})
    root = run.delegate(None, "test", ["one"], "layout")
    specs = dict(unit=dict(size=[2, 2, 2], features={"cylinder": 1}, count=1))
    programs, pairs = shape_tree(run, root, "one", "test", {}, specs)
    assert len(run.tasks) == 3 and programs["unit"][0][7] == 45
    run.deliver(root, root.brief(), {"one": pairs["unit"][0].id}, "ok")


@pytest.mark.parametrize(
    "axis,water,lift", [("x", 8, 3), ("y", 0, 0), ("y", 5, 0), ("x", 0, 2)]
)
def test_landscape(axis, water, lift):
    p = dict(
        size=[93, 83, 14],
        terrain=dict(axis=axis, center=45, reliefM=6, waterM=water),
        groundCover="grass",
        routes=[dict(at=40, widthM=6, liftM=lift), dict(at=70, widthM=4, liftM=lift)],
    )
    w = World("test", p["size"], "outdoor")
    w.namespace = "compose"
    w.group("site", "test")
    landscape.ground(w, p, dict(floor="grass"))
    ids = landscape.reserve(w, p)
    run = Scheduler(Designer(), {})
    root = run.delegate(None, "test", [o["id"] for o in w.objects], "reference")
    from wb.composition.flow import propose

    network = landscape.build(run, root, w, p, "routes", propose, ids)
    value = w.scene()
    value.data["settings"]["parametric"] = dict(plan=p)
    evidence = SceneCheck().run(value)
    assert evidence["collision"] == "pass"
    assert len(network["links"]) == 2
    for link in network["links"]:
        assert ("bridge" in link) == bool(water or lift)
        assert link["axis"] != axis
        assert link["road"] in evidence["bounds"]
