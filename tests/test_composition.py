"""Synthetic dialogue, genuine geometry, persistence, and export."""

import json
from copy import deepcopy
from math import nan

import numpy as np
import pytest

from wb.common import Invalid
from wb.composition.flow import compile_group, group_check, instruction
from wb.composition.geometry import TOOLS, assemble, check_ops
from wb.composition.plan import (
    InsufficientSpace,
    fit_layout,
    sites,
    size_site,
    validate,
)
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import validate_mesh
from wb.library import Library
from wb.project import Project
from wb.scene import solids

PLAN = dict(
    kind="compose",
    name="陶艺工坊",
    environment="indoor",
    size=[14, 15, 6],
    style="陶土与白釉",
    aisle=[2, 10, 2.5],
    problem="",
    items=[
        dict(
            id="kiln",
            name="电窑",
            size=[2, 2, 3],
            count=1,
            mount="floor",
            detail="窑体和通风罩",
            region="north",
            features={"grille": 1},
        ),
        dict(
            id="lathe",
            name="拉坯台",
            size=[1.2, 1.2, 1.6],
            count=6,
            mount="floor",
            detail="陶轮和花瓶",
            region="flanks",
            features={"vase": 1},
        ),
    ],
)
ZONES = {"kiln": [50, 10, 0, 0, 1, "south"], "lathe": [50, 40, 66, 58, 2, "center"]}
PROGRAMS = {
    "kiln": [
        "box clay 50 50 42 90 90 84",
        "grille iron 50 4 48 65 5 36",
        "pipe steel 50 60 90 15 15 20",
    ],
    "lathe": [
        "cylinder walnut 50 50 23 70 70 46",
        "cylinder steel 50 50 48 99 99 4",
        "vase ivory 50 50 75 45 45 50",
        "ball brass 70 50 44 4 4 4 orbit 8 0",
    ],
}


class Synthetic:
    model = "offline"
    ready = True

    def __init__(self, fail=False):
        self.fail = fail
        self.sent = False

    def request(self, role, action, guide, ctx, rec):
        assert len(json.dumps(ctx, ensure_ascii=False)) < 32000
        if role == "A":
            return deepcopy(PLAN)
        if role == "B":
            return dict(surface="tiles", wall="panels")
        if role == "C":
            return dict(base="stone", floor="ivory", wall="cream", trim="walnut")
        if role == "D":
            return dict(zones=ZONES)
        if role == "F":
            assert "programs" not in ctx["settings"]["parametric"]
            assert ctx["evidence"]["arrangement"]["lathe"]["count"] == 6
            assert ctx["evidence"]["parts"]["lathe"]["toolCounts"]["ball"] == 8
            assert ctx["evidence"]["spaces"][0]["maxM"] == [8, 10, 2.5]
            return {"pass": True, "issues": []}
        if action == "delegate":
            return dict(groups=[dict(name=k, ids=[k]) for k in PROGRAMS])
        k = next(iter(ctx["specs"]))
        if self.fail or (k == "kiln" and not self.sent):
            self.sent = True
            return dict(programs={k: ["unknown white 0 0 1 1 1 1"]})
        return dict(programs={k: PROGRAMS[k]})


@pytest.mark.parametrize("tool", TOOLS)
def test_shape(tool):
    size = [1.32, 1.8, 2.4]
    mesh = assemble([[tool, "brass", 50, 50, 50, 100, 100, 100]], size)
    a, slots = mesh.pack("test", "compose")
    xyz = validate_mesh(a.mesh, len(slots))
    solids(a.mesh, xyz)
    assert np.allclose(np.ptp(xyz, axis=0), size, atol=2e-6, rtol=0)
    assert np.isclose(xyz[:, 2].min(), 0)


@pytest.mark.parametrize(
    "bad",
    [
        "exec white 50 50 50 1 1 1",
        "box white 1 2 3 4 5 6 x 100000 2",
        "box white 1 2 3 nan 5 6",
        "box white 0 0 1 2 3",
        "box white 3 2 4 5 5 0",
        "case white 0 0 0 1 2 3 x 15 1",
        "box bogus 1 2 3 4 5 6",
    ],
)
def test_reject_program(bad):
    with pytest.raises(Invalid):
        check_ops([instruction(bad)])


def test_reject_single_object_on_both_sides_before_layout():
    draft = deepcopy(PLAN)
    kiln = draft["items"][0]
    kiln["region"] = "flanks"
    with pytest.raises(Invalid, match="kiln.*两侧"):
        validate(draft)
    kiln["count"] = 2
    validate(draft)


def test_scope_and_features():
    specs = validate(PLAN)
    with pytest.raises(Invalid):
        group_check(dict(groups=[dict(name="a", ids=["kiln", "kiln"])]), specs)
    with pytest.raises(Invalid):
        compile_group(
            dict(programs={"kiln": PROGRAMS["lathe"]}),
            {"kiln": specs["kiln"]},
            lambda: None,
        )
    with pytest.raises(Invalid):
        compile_group(dict(programs=PROGRAMS), {"kiln": specs["kiln"]}, lambda: None)
    with pytest.raises(Invalid):
        validate(dict(PLAN, size=[nan, 10, 10]))
    with pytest.raises(Invalid):
        validate(dict(PLAN, items=PLAN["items"] * 2))


def test_placement():
    specs = validate(PLAN)
    pos = sites(PLAN, specs, dict(zones=ZONES))
    assert pos["kiln"][0][1] > 10
    assert len({tuple(v[:2]) for v in pos["lathe"]}) == 6
    assert all(abs(v[0] - 7) > 1.6 for v in pos["lathe"])
    with pytest.raises(Invalid):
        sites(PLAN, specs, dict(zones={**ZONES, "lathe": [1, 1, 0, 0, 0, "west"]}))
    p = deepcopy(PLAN)
    p["items"][1].update(mount="ceiling", region="free")
    poses = sites(
        p, validate(p), dict(zones={**ZONES, "lathe": [50, 50, 70, 60, 0, "center"]})
    )
    assert all(np.isclose(x[2], 4.4) for x in poses["lathe"])


def test_default_site_expands_for_oversized_objects(tmp_path):
    class Outdoor(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                plan = dict(deepcopy(PLAN), environment="outdoor")
                plan["items"][0]["size"] = [720, 20, 112]
                return plan
            if role == "B":
                return dict(surface="sand", wall="none")
            if role == "F":
                assert ctx["settings"]["sizeM"][0] >= 720
                assert ctx["settings"]["sizeM"][2] == 112
                assert ctx["evidence"]["spaces"][0]["heightM"] == 2.5
                return {"pass": True, "issues": []}
            return super().request(role, action, guide, ctx, rec)

    project = Project(tmp_path / "large", True)
    plans = []

    def confirm(plan):
        plans.append(plan)
        return True

    flow = CreationFlow(project, Library(project), Outdoor(), None, confirm)
    cid = flow.execute("设计大型陶瓷园区，保留入口通道")
    assert plans[0]["size"] == [720, 20, 112]
    assert any(e["event"] == "site_expanded" for e in flow.run.events)
    saved = project.candidate.value.data["settings"]
    assert saved["parametric"]["plan"]["items"][0]["size"] == [720, 20, 112]
    project.accept(cid, project.base)
    assert GlbExporter().write(Project(project.file.root), tmp_path / "large.glb")[
        "verified"
    ]


def test_layout_grows_for_rotation_and_packing_only_in_auto_mode():
    plan = dict(deepcopy(PLAN), size=[10, 4, 6], aisle=[0, 0, 0])
    plan["items"][0].update(size=[8, 2, 3], region="free")
    plan["items"][1]["size"] = [3, 3, 1.6]
    specs = validate(plan)
    assert size_site(plan, specs)["size"] == plan["size"]
    design = dict(zones={**ZONES, "kiln": [50, 50, 0, 0, 1, "east"]})
    fitted, locations = fit_layout(plan, specs, design, lambda: None)
    assert fitted["size"][1] >= 8
    assert len(locations["lathe"]) == 6
    assert plan["size"] == [10, 4, 6]
    with pytest.raises(InsufficientSpace):
        fit_layout(dict(plan, fixedSite=True), specs, design, lambda: None)
    plan["items"][0]["size"][2] = 8
    with pytest.raises(Invalid, match="超出固定场地"):
        validate(dict(plan, fixedSite=True))


def test_arbitrary_scene(tmp_path):
    p = Project(tmp_path / "p", True)
    lib = Library(p)
    flow = CreationFlow(p, lib, Synthetic(), None)
    cid = flow.execute("陶瓷工作室，北面电窑和两侧六个拉坯台")
    assert not p.doc["revision"] and p.candidate.evidence["collision"] == "pass"
    assert any(e["event"] == "design_rejected" for e in flow.run.events)
    assert all(t.state == "done" for t in flow.run.tasks.values())
    p.accept(cid, p.base)
    p = Project(p.file.root)
    data = p.value.data
    assert data["settings"]["generator"] == "Compose-1"
    assert data["settings"]["counts"]["item_lathe"] == 6
    assert (
        len({o["assetRef"] for o in data["objects"] if o["kind"] == "item_lathe"}) == 1
    )
    assert GlbExporter().write(p, tmp_path / "sample.glb")["verified"]
    failed = CreationFlow(p, lib, Synthetic(True), None)
    with pytest.raises(Invalid):
        failed.execute("失败时保留上次创作")
    assert not p.candidate and not p.running and Project(p.file.root).base == p.base


@pytest.mark.parametrize("thin", [0, 1, 2])
def test_frame_open_axis(thin):
    extent = [80, 80, 80]
    extent[thin] = 4
    mesh = assemble([["frame", "white", 50, 50, 50, *extent]], [1, 1, 1])
    for parts in mesh.blocks.values():
        for points, _, _ in parts:
            assert np.isclose(np.ptp(points[:, thin]), 1)
            local = points - [0, 0, 0.5]
            assert any(
                np.all(local[:, i] > 0) or np.all(local[:, i] < 0)
                for i in range(3)
                if i != thin
            )


def test_flat_reply_and_pitch():
    specs = validate(PLAN)
    ops, assets = compile_group(
        dict(parts=PROGRAMS["kiln"]), {"kiln": specs["kiln"]}, lambda: None
    )
    assert assets.keys() == ops.keys() == {"kiln"}
    p = deepcopy(PLAN)
    p["items"][1].update(region="south", mount="ceiling")
    zone = {**ZONES, "lathe": [50, 80, 0, 0, 6, "south"]}
    pos = sites(p, validate(p), dict(zones=zone))["lathe"]
    assert len(set(v[0] for v in pos)) == 6
    assert all(v[1] < 6 for v in pos)


def test_foreground_clearance():
    p = deepcopy(PLAN)
    p["items"][1].update(id="panel", region="north", size=[2, 0.1, 2.5], count=2)
    zone = {"kiln": [50, 80, 0, 0, 1, "south"], "panel": [50, 72, 2, 0, 2, "south"]}
    pos = sites(p, validate(p), dict(zones=zone))
    for x, y, _, _ in pos["panel"]:
        assert abs(x - 7) >= 1.8 or y < 10 or y > 12


def test_group_and_part_instance(tmp_path):
    class Editor(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                return dict(moveM=[0.01, 0], turnDeg=0, problem="")
            if role == "E" and action == "build":
                return dict(color="teal", problem="")
            if role == "E":
                return dict(approved=True)
            assert role == "F" and ctx["componentEdit"]
            return {"pass": True, "issues": []}

    from wb.scene import table, world

    p = Project(tmp_path / "p", True)
    lib = Library(p)
    p.accept(CreationFlow(p, lib, Synthetic(), None).execute("陶瓷工作室"), p.base)
    key = "item_lathe_0001"
    original = p.value.data
    owner = table(original["objects"])[key]["parentId"]
    p.accept(
        CreationFlow(p, lib, Editor(), None).execute("向东平移1厘米", owner), p.base
    )
    assert np.isclose((world(p.value.data)[key] - world(original)[key])[0, 3], 0.01)
    p.accept(
        CreationFlow(p, lib, Editor(), None).execute(
            "单件青色", key, component="part1"
        ),
        p.base,
    )
    p = Project(p.file.root)
    rows = table(p.value.data["objects"])
    assert rows[key]["geometry"]["partColors"] == {"0": "teal"}
    assert "partColors" not in rows["item_lathe_0002"]["geometry"]
    assert GlbExporter().write(p, tmp_path / "parts.glb")["verified"]


def test_family_edit_is_atomic_and_scoped(tmp_path):
    from wb.scene import Scene, table

    class Editor(Synthetic):
        color = "teal"

        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                assert set(ctx["families"]) == {"item_lathe"}
                return dict(kinds={"item_lathe": ["main"]}, problem="")
            if role == "E":
                assert ctx["allowed"] == ["main"]
                return dict(patch=dict(main=self.color), problem="")
            assert role == "F" and ctx["componentEdit"]["changed"] == 6
            return {"pass": True, "issues": []}

    p = Project(tmp_path / "p", True)
    lib = Library(p)
    p.accept(CreationFlow(p, lib, Synthetic(), None).execute("陶瓷工作室"), p.base)
    old = deepcopy(p.value.data)
    rows = table(old["objects"])
    target = rows["item_lathe_0001"]["parentId"]
    keys = sorted(k for k, v in rows.items() if v["parentId"] == target)
    model = Editor()
    with pytest.raises(Invalid, match="取消"):
        CreationFlow(p, lib, model, None, lambda r: False).execute(
            "改拉坯台颜色", target
        )
    assert p.value.data == old and not p.candidate

    def approve(r):
        assert r["members"] == keys
        return True

    cid = CreationFlow(p, lib, model, None, approve).execute(
        "改这组主材质为青色", target
    )
    v = p.candidate.value
    assert v.diff(old, target) == keys
    with pytest.raises(Invalid, match="单对象"):
        Scene(v.data, v.assets).diff(old, target)
    bad = Scene(deepcopy(v.data), v.assets, v.group_writes)
    table(bad.data["objects"])[keys[0]]["materialSlots"][0] = "wine"
    with pytest.raises(Invalid, match="回执"):
        bad.diff(old, target)
    table(bad.data["objects"])["item_kiln_0001"]["materialSlots"][0] = "navy"
    with pytest.raises(Invalid, match="清单"):
        bad.diff(old, target)
    model.color = "wine"
    cid = CreationFlow(p, lib, model, None, approve).execute(
        "改成酒红色", target, source=cid
    )
    p.accept(cid, p.base)
    result = table(Project(p.file.root).value.data["objects"])
    assert all(
        result[k]
        == (
            dict(o, materialSlots=["wine", *o["materialSlots"][1:]]) if k in keys else o
        )
        for k, o in rows.items()
    )


def test_district_shape_and_color_permissions():
    from wb import group_edit
    from wb.common import canonical, digest
    from wb.scene import trs
    from wb.urban import envelope

    with pytest.raises(Invalid):
        group_edit.check(
            dict(patch=dict(shape="hip", roof="clay"), problem=""), {"shape"}
        )
    with pytest.raises(Invalid):
        group_edit.scope(
            dict(kinds={"item_landmark": ["main"]}, problem=""), {"item_tower": []}
        )
    recipe = dict(
        wings=[[50, 60, 88, 64, 100, "gable"], [49, 16, 36, 28, 65, "flat"]],
        roof="brick",
        detail="timber",
        bays=3,
    )
    code = ["Envelope-1", digest(canonical(recipe))[:16], 0, 2, 90000]
    asset, labels = envelope.budgeted(recipe, 2, 0, 90000).pack("a", "compose")
    colors = dict(wall="clay", trim="stone", window="glass")
    obj = dict(
        assetRef=asset.id,
        geometry={"type": "instance"},
        materialSlots=[colors.get(k, k) for k in labels],
        transform=trs([0, 0, 0]),
    )
    cfg = dict(forms={"a": code}, envelopes=[[recipe]])
    assets = {asset.id: asset}
    form = group_edit.source(cfg, obj, asset)
    group_edit.modify(obj, assets, form, dict(shape="hip", main="cream"), {})
    assert (
        obj["assetRef"] != asset.id
        and obj["materialSlots"][labels.index("brick")] == "brick"
    )
    rebuilt = assets[obj["assetRef"]]
    solids(rebuilt.mesh, validate_mesh(rebuilt.mesh, len(obj["materialSlots"])))
    next_form = group_edit.source(cfg, obj, rebuilt)
    assert all(w[-1] == "hip" for w in next_form["recipe"]["wings"])
    assert recipe["wings"][0][-1] == "gable"
    group_edit.modify(obj, assets, next_form, dict(roof="slate", heightFactor=0.75), {})
    assert obj["materialSlots"][labels.index("brick")] == "slate"
    assert obj["transform"]["scale"] == [1, 1, 0.75]


def test_infeasible_building_rejected_before_review():
    draft = deepcopy(PLAN)
    item = draft["items"][0]
    item.update(features={"building": 1}, size=[8, 4, 3])
    before = deepcopy(draft)
    with pytest.raises(Invalid, match="kiln.*重选"):
        validate(draft)
    assert draft == before
    item["features"] = PLAN["items"][0]["features"]
    assert validate(draft)["kiln"]["size"] == [8, 4, 3]
    item.update(features={"building": 1}, size=[8, 4, 3.2])
    assert validate(draft)["kiln"] == item
