"""Real Blender when available. No network access."""

import numpy as np
import pytest

from wb.architecture import Construction, preserve, realize, split_layers, validate
from wb.common import Invalid
from wb.composition.flow import instruction
from wb.composition.geometry import assemble
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.project import Project
from wb.scene import table

BASE = dict(
    levels=2,
    bays=3,
    sides=3,
    door=True,
    windows=True,
    trim="simple",
    roof="hip",
    wall="stone",
    accent="limestone",
    floor="oak",
    roofColor="tile",
    stairs="east",
    rooms=[],
)
SIZE = [10, 10, 9]


@pytest.mark.parametrize(
    "bad",
    [
        dict(levels=0),
        dict(sides=8),
        dict(bays=2),
        dict(wall="__unknown__"),
        dict(door=False, rooms=["hall", "empty"]),
        dict(rooms=["empty"]),
        dict(levels=True),
        dict(stairs="south"),
        dict(script="invalid"),
    ],
)
def test_limits(bad):
    with pytest.raises(Invalid):
        validate({**BASE, **bad}, SIZE)


def test_round_feature_and_occlusion():
    ops = [
        instruction(line)
        for line in ["box walnut 50 52 50 100 90 100", "gear brass 50 5 50 40 8 50"]
    ]
    m = assemble(ops, [5, 1, 3], {"gear": 1})
    pts = np.vstack([a for a, _, _ in m.blocks["brass"]])
    assert np.isclose(np.ptp(pts[:, 0]), np.ptp(pts[:, 2]), atol=0.001)
    ops[1][3] = 50
    with pytest.raises(Invalid, match="遮挡"):
        assemble(ops, [5, 1, 3], {"gear": 1})
    with pytest.raises(Invalid, match="重叠"):
        assemble([ops[0], ops[0]], [5, 1, 3], {"box": 2})


class Architect:
    model = "offline"
    ready = True

    def request(self, role, action, guide, c, receipt):
        if role == "A":
            if "current" in c:
                return dict(patch=dict(rooms=["banquet", "library"]), problem="")
            return dict(
                kind="compose",
                name="小镇",
                environment="outdoor",
                fixedSite=True,
                size=[40, 30, 15],
                style="石墙",
                aisle=[0, 0, 0],
                problem="",
                items=[
                    dict(
                        id="house",
                        name="会馆",
                        count=2,
                        size=SIZE,
                        mount="floor",
                        region="free",
                        detail="双层",
                        features={"building": 1},
                    )
                ],
            )
        if role == "B":
            return dict(surface="tiles", wall="none")
        if role == "C":
            return dict(base="stone", wall="cream", trim="oak", floor="sand")
        if role == "D":
            return dict(zones=dict(house=[50, 50, 55, 0, 2, "south"]))
        if role == "F":
            assert c["evidence"]["buildings"]["item_house"]["measured"]["blocked"] == 0
            return {"pass": True, "issues": []}
        if action == "delegate":
            return {"groups": [dict(name="会馆", ids=["house"])]}
        return c.get("approved", BASE).copy()


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_blender_shared_instances(tmp_path):
    b = BlenderBuilder(detect())
    p = Project(tmp_path / "project", True)
    model = Architect()
    cid = CreationFlow(p, Library(p), model, b).execute("两座会馆")
    p.accept(cid, p.base)
    left, right = "item_house_0001", "item_house_0002"
    first = table(p.value.data["objects"])
    ref = first[left]["assetRef"]
    assert ref == first[right]["assetRef"]
    original = p.value.assets[ref]
    flow = CreationFlow(p, Library(p), model, b)
    cid = flow.execute("只添加第一座内部", left)
    assert p.candidate.changes == [left]
    assert any(e["event"] == "geometry_repair" for e in flow.run.events)
    assert p.doc["revision"] == 1
    p.accept(cid, p.base)
    saved = Project(p.file.root).value
    final = table(saved.data["objects"])
    assert final[right] == first[right] and final[left]["assetRef"] != ref
    layers = split_layers(saved.assets[final[left]["assetRef"]].mesh)
    assert layers["shell"] == split_layers(original.mesh)["shell"]
    assert set(layers) == {"shell", "roof", "level1", "level2"}
    assert saved.assets[ref].data == original.data
    assert final[left]["geometry"]["architecture"]["evidence"]["counts"]["flights"] == 1


def test_preserve_missing_layer():
    small = assemble([["box", "oak", 50, 50, 50, 80, 80, 80]], [1, 1, 1]).pack("test")[
        0
    ]
    with pytest.raises(Invalid):
        preserve(small, small, ["oak"], ["level4"])


def test_no_blender():
    with pytest.raises(Invalid, match="Blender"):
        realize(Construction(BASE, SIZE).make(), None, lambda: True)


def test_tower_budget_and_replay(monkeypatch):
    from types import SimpleNamespace

    from wb import architecture, components
    from wb.composition.flow import propose
    from wb.tasks import Scheduler

    size = [26, 26, 58]
    shell = dict(BASE, levels=16, bays=5, sides=3, roof="flat", trim="classic")
    strategy = dict(
        importance="landmark", facade="crown", elevation="illuminated", delegate=[]
    )
    prior = dict(plan=shell, sizeM=size, strategy=strategy)
    assert len(components.restore(prior).cells) == 4397
    plan = dict(shell, rooms=["library"] * 16)
    with pytest.raises(architecture.CellBudgetExceeded):
        Construction(plan, size).make()

    class Model:
        ready = True

        def request(self, role, action, guide, ctx, receipt):
            return dict(ctx["approved"], fittings=[[] for _ in range(16)])

    run = Scheduler(Model(), {})
    task = run.delegate(None, "高楼", ["tower"], "site")
    item = dict(id="tower", size=size, name="高楼", count=1)
    built = []

    def measure(c, builder, active):
        built.append(c)
        return object(), [], dict(triangles=1, layers={})

    monkeypatch.setattr(architecture, "realize", measure)
    monkeypatch.setattr(
        architecture,
        "preserve",
        lambda *args: SimpleNamespace(mesh={"indices": [0, 1, 2]}),
    )
    monkeypatch.setattr(components, "attach", lambda c, asset: asset)
    prior["evidence"] = dict(layers=dict(roof="original", shell="original"))
    recipe, _ = architecture.design(
        SimpleNamespace(run=run, builder=None),
        "添加内部",
        item,
        task,
        propose,
        prior,
        plan,
    )
    assert len(built) == len(run.calls) == 1
    assert any(e["event"] == "geometry_repair" for e in run.events)
    c = components.restore(recipe)
    assert c.cells == built[0].cells and 4800 < len(c.cells) <= 9600
    assert c.counts["flights"] == 15 and c.counts["window"] == 255
    assert len({v[0] for v in c.cells if v[1] == "books"}) == 16
    assert recipe["plan"] == plan and recipe["strategy"] == strategy


def test_tower_joint_edit_scope():
    from wb.architecture import combined_edit

    assert combined_edit("据实际空间，设计标志性外立面，添加内部，自行设计")
    assert combined_edit("增加室内空间并改造外观")
    assert not combined_edit("保留之前设计的外立面，新增内部")
    assert not combined_edit("重新设计外立面，内部保持不变")


@pytest.mark.skipif(not detect(), reason="requires Blender")
def test_joint_edit_rejects_incomplete_scope_before_build(tmp_path):
    class JointArchitect(Architect):
        def request(self, role, action, guide, c, receipt):
            if role == "A" and "current" in c:
                patch = dict(rooms=["hall", "bedroom"])
                if "correction" in c:
                    patch.update(facade="book", elevation="fins")
                return dict(patch=patch)
            return super().request(role, action, guide, c, receipt)

    p = Project(tmp_path / "joint", True)
    model = JointArchitect()
    b = BlenderBuilder(detect())
    p.accept(CreationFlow(p, Library(p), model, b).execute("两座会馆"), p.base)
    confirmations = []
    flow = CreationFlow(
        p, Library(p), model, b, lambda plan: confirmations.append(plan) or True
    )
    left = "item_house_0001"
    before = table(p.value.data["objects"])[left]["geometry"]["architecture"]
    flow.execute("设计标志性外立面，添加内部", left)
    assert len(confirmations) == 1
    assert confirmations[0]["after"] == dict(
        rooms=["hall", "bedroom"], facade="book", elevation="fins"
    )
    assert [c["role"] for c in flow.run.calls] == ["A", "A", "E", "F"]
    assert p.candidate.changes == [left]
    recipe = table(p.candidate.value.data["objects"])[left]["geometry"]["architecture"]
    layers = recipe["evidence"]["layers"]
    assert layers["roof"] == before["evidence"]["layers"]["roof"]
    assert layers["shell"] != before["evidence"]["layers"]["shell"]
    assert {"level1", "level2"} <= layers.keys()
