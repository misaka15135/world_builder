"""Workbench C2.109. Offline checks of actual Mesh-1, WIR-C2 and GLB output."""

from copy import deepcopy
from math import pi
from random import Random
from types import SimpleNamespace

import numpy as np
import pytest

from wb.common import Invalid, canonical
from wb.composition import (
    camera,
    fixtures,
    grain,
    measured,
    public_space,
    revision,
    seating,
    surfaces,
)
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import mesh_bytes, validate_mesh
from wb.library import Library
from wb.parametric.kit import World
from wb.progressive import BuildStream
from wb.project import Project
from wb.scene import SceneCheck, solids, table


def item(tool, name, count, size, region="free"):
    return dict(
        id=tool,
        name=name,
        features={tool: 1},
        count=count,
        size=size,
        mount="floor",
        detail=name,
        region=region,
    )


CAFE = dict(
    kind="compose",
    name="窗边咖啡馆",
    environment="indoor",
    style="桦木",
    size=[10, 8, 3.6],
    aisle=[2.2, 3.2, 2.6],
    problem="",
    items=[
        item("espresso_counter", "咖啡吧台", 1, [3.2, 0.9, 1.5], "north"),
        item("round_table", "小圆桌", 2, [0.8, 0.8, 0.75], "west"),
        item("wood_chair", "木椅", 4, [0.5, 0.5, 0.85], "west"),
    ],
)
PAIR = dict(table="round_table", seat="wood_chair", each=2)


class CafeDesigner:
    model = "offline"
    ready = True

    def request(self, role, action, guide, ctx, rec):
        if role == "A":
            if "nearby" in ctx:
                if "remove" in ctx["allowedMembership"]:
                    return dict(remove=ctx["intent"])
                if "copy" in ctx["allowedMembership"]:
                    return dict(copy=dict(near=ctx["target"], side="any", gapM=0.4))
                return dict(
                    place=dict(
                        near="item_espresso_counter_0001", side="south", gapM=0.2
                    )
                )
            if ctx.get("parts"):
                if ctx["intent"] == "越界":
                    return dict(finishes={"玻璃": "brass"})
                if ctx.get("families"):
                    return dict(finishes={"椅背": "pine"}, problem="")
                if "木地板" in ctx["parts"]:
                    return dict(finishes={"木地板": "walnut"})
                return dict(finishes={"座面": "ivory"})
            return deepcopy(CAFE)
        if role == "B":
            return dict(surface="parquet", wall="panels", window="west")
        if role == "C":
            return dict(base="walnut", floor="ash", wall="cream", trim="brass")
        if role == "D":
            return dict(
                zones=dict(
                    espresso_counter=[50, 88, 0, 0, 1, "south"],
                    round_table=[18, 50, 0, 28, 1, "center"],
                    wood_chair=[18, 50, 0, 28, 2, "center"],
                ),
                seating=[dict(PAIR)],
            )
        if role == "F":
            return {"pass": True, "issues": []}
        if action == "delegate":
            return dict(groups=[dict(name="家具", ids=list(ctx["specs"]))])
        if "after" in ctx:
            return dict(
                object_id=ctx["target"],
                tool=ctx["after"]["tool"],
                parameters=ctx["after"]["parameters"],
            )
        if "part" in ctx:
            return dict(color="black_marble", problem="")
        return dict(material="oak")


def transact(project, words, target=None, component=None):
    flow = CreationFlow(project, Library(project), CafeDesigner(), None)
    source = project.candidate.id if project.candidate else None
    return flow.execute(words, target, source=source, component=component)


def test_named_edits_history_and_textured_export(tmp_path):
    p = Project(tmp_path / "room", True)
    base = transact(p, "咖啡馆，靠窗两张桌，每桌两把椅子")
    scene = p.candidate.value
    objects = table(scene.data["objects"])
    owner = "item_wood_chair_0001"
    source = scene.data["settings"]["parametric"]
    evidence = measured.facts(scene, source)
    assert [len(t["seats"]) for t in evidence["seating"]] == [2, 2]
    assert all(
        s["facingCosine"] > 0.99 for t in evidence["seating"] for s in t["seats"]
    )
    assert "咖啡机机身" in evidence["meshParts"]["espresso_counter"]["present"]
    assert (
        len(
            set(
                o["assetRef"]
                for o in objects.values()
                if o["kind"] == "item_wood_chair"
            )
        )
        == 1
    )
    floor = objects["floor_0001"]
    assert "boards_ash" in floor["materialSlots"]
    refs = table(scene.data["materials"])
    image = refs["boards_ash"]["baseColorTextureId"]
    assert scene.assets[image].data == grain.grain_image()
    assert "uv0" in scene.assets[floor["assetRef"]].mesh
    group = transact(p, "把椅背都改成墨绿色", "group_wood_chair")
    painted = table(p.candidate.value.data["objects"])
    for key, old in objects.items():
        if old["kind"] != "item_wood_chair":
            assert painted[key] == old
            continue
        mesh = scene.assets[old["assetRef"]].mesh
        assert painted[key]["geometry"]["partColors"] == {
            str(row["first"]): "pine" for row in mesh["parts"] if row["name"] == "椅背"
        }
        assert painted[key]["transform"] == old["transform"]
    one = transact(p, "只把这把的座面改成米白色", owner)
    assert p.candidate.recent == (owner,)
    assert p.undo_depth == 2
    assert set(
        table(p.candidate.value.data["objects"])[owner]["geometry"][
            "partColors"
        ].values()
    ) == {"pine", "ivory"}
    with pytest.raises(Invalid):
        p.undo_edit(group)
    p.undo_edit(one)
    assert p.candidate.id == group
    p.undo_edit(group)
    assert p.candidate.id == base and not p.previous
    transact(p, "把木地板换成胡桃木", "floor_0001")
    floor_after = table(p.candidate.value.data["objects"])["floor_0001"]
    assert floor_after["assetRef"] == floor["assetRef"]
    assert floor_after["materialSlots"] == [floor["materialSlots"][0], "boards_walnut"]
    bar = "item_espresso_counter_0001"
    cid = transact(p, "台面改成黑色大理石", bar, "part3")
    assert p.candidate.component == "part3"
    p.accept(cid, p.base)
    saved = Project(p.file.root)
    assert not p.previous and not p.candidate
    assert saved.value.assets[image].data.startswith(b"\x89PNG")
    assert (
        table(saved.value.data["materials"])["boards_walnut"]["baseColorTextureId"]
        == image
    )
    assert set(
        table(saved.value.data["objects"])[bar]["geometry"]["partColors"].values()
    ) == {"black_marble"}
    for material, pattern in (("oak", "wood"), ("black_marble", "black_marble")):
        uid = table(saved.value.data["materials"])[material]["baseColorTextureId"]
        texture = saved.value.assets[uid]
        assert texture.data == surfaces.pattern(pattern)
        assert texture.record()["version"] == "SurfaceMap-1"
        assert texture.record()["source"]["repeatM"] == [1, 1]
    GlbExporter().write(saved, tmp_path / "test.glb")


@pytest.mark.parametrize("key", fixtures.TOOLS)
def test_named_furniture_uses_closed_meshes(key):
    m = fixtures.Assembly()
    m.blocks.update(fixtures.TOOLS[key]().blocks)
    asset, slots = m.pack(key)
    assert all("@" not in c for c in slots)
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))
    assert all("@" not in p["name"] for p in asset.mesh["parts"])


def test_facing_and_failed_fit_are_atomic():
    specs = {
        "e": item("easel", "画架", 1, [1.1, 0.8, 1.9]),
        "s": item("stool", "画凳", 1, [0.45, 0.45, 0.5]),
    }
    poses = {"e": [[2, 2.5, 0, pi / 2]], "s": [[2, 1, 0, 0]]}
    request = [dict(table="e", seat="s", each=1)]
    plan = dict(size=[5, 5, 3], aisle=[0, 0, 0])
    assert seating.arrange(plan, specs, poses, request, "west")[0]["fitted"]
    assert poses["s"][0][0] > poses["e"][0][0] and poses["s"][0][1] == poses["e"][0][1]
    before = deepcopy(poses)
    plan["size"] = [1, 1, 3]
    assert not seating.arrange(plan, specs, poses, request, "west")[0]["fitted"]
    assert poses == before


def test_mesh_bytes_are_reference_canonical():
    rng = Random(82)
    samples = [0.0, -0.0, -1.0, 1.0, 1e-5, -5e-8, 1.2e-7, 1.25e-6, 1e15, 2**53 - 1]
    samples += [rng.uniform(-1, 1) * 10 ** rng.randrange(-24, 15) for _ in range(2500)]
    packet = dict(
        positions=samples,
        normals=list(reversed(samples)),
        indices=list(range(2100)),
        uv0=samples[:1024],
        parts=[dict(name="浅色桌椅", slot=1, first=0, count=3)],
    )
    assert mesh_bytes(packet) == canonical(packet)


def test_layout_and_draft_never_enter_the_scene():
    run = SimpleNamespace(id="trial", log=lambda *a, **k: pytest.fail(str(k)))
    stream = BuildStream(run, dict(projectId="test", revision=0))
    w = World("试建", [10, 8, 3], "试建预览")
    w.presentation = "room"
    w.lighting = "reading"
    w.group("site", "场地")
    model = fixtures.Assembly()
    model.blocks.update(fixtures.stool().blocks)
    model.blocks = {k.replace("base@", "oak@"): v for k, v in model.blocks.items()}
    w.define("base", model)
    first = w.put("base", (2, 2, 0), "site")
    other = w.put("base", (4, 4, 0), "site")
    w.pending_layout = [
        dict(
            objectId=other,
            name="凳",
            originM=[4, 4, 0],
            sizeM=[0.4, 0.4, 0.45],
            yawRad=0,
        )
    ]
    stream.publish(w, [first], w.construct([first]), "地面")
    asset, slots = model.pack("trial")
    stream.prototype(other, asset, slots, "凳")
    stream.prototype(other, asset, slots, "凳")
    assert w.specs[other][0]["assetRef"] is None
    assert len(stream.since(0)) == 2
    assert stream.since(0)[0]["layoutHints"]["items"][0]["objectId"] == other
    draft = stream.since(1)[0]
    assert draft["provisional"] and not draft["objects"][0]["selectable"]
    assert draft["objects"][0]["worldMatrix"][12:15] == [4, 4, 0]
    stream.publish(w, [other], w.construct([other]), "完成")
    assert not stream.since(2)[0].get("provisional")


@pytest.mark.parametrize("side", ["east", "west", "north", "south"])
def test_waterfront_keep_clear_is_within_board(side):
    plan = dict(
        size=[28, 18, 4], publicSpace=dict(water=side, path=side, lighting="dusk")
    )
    section = public_space.Section(plan)
    assert section.water > 0 and section.width > 0
    boxes = list(section.reserved())
    assert len(boxes) == 2
    for x, y, z, a, b, c in boxes:
        assert 0 <= x < a <= 28 and 0 <= y < b <= 18 and 0 <= z < c <= 4
    assert np.isfinite(section.xy(0.3, 0.5)).all()
    view = camera.stage(dict(plan=plan))["streetCamera"]
    eye = view["eye"]
    assert eye[2] == 1.60
    assert section.xy(
        0.075 * section.length, section.start + 0.38 * section.width
    ) == pytest.approx(eye[:2])
    assert all(boxes[0][i] < eye[i] < boxes[0][i + 3] for i in range(3))
    assert "streetCamera" not in camera.stage(
        dict(plan=dict(plan, publicSpace=dict(water=side, path="none", lighting="day")))
    )


def test_move_copy_remove_and_reopen(tmp_path):
    p = Project(tmp_path / "room", True)
    original = transact(p, "靠窗摆两张桌子，每桌两把椅子")
    p.accept(original, p.base)
    owner = "item_wood_chair_0001"
    bar = "item_espresso_counter_0001"
    before = deepcopy(p.value.data)
    moved = transact(p, "把这把椅子挪到吧台南侧，留二十厘米", owner)
    assert p.candidate.recent == (owner,)
    bounds = SceneCheck().run(p.candidate.value)["bounds"]
    assert bounds[bar][0][1] - bounds[owner][1][1] == pytest.approx(0.2, abs=1e-6)
    duplicate = transact(p, "再加一把相同的椅子，放在这把旁边，间距四十厘米", owner)
    copy = p.candidate.value
    assert len(p.candidate.recent) == 1
    extra = p.candidate.recent[0]
    assert extra != owner and extra.startswith("item_wood_chair_")
    bounds = SceneCheck().run(copy)["bounds"]
    lo, hi = np.array(bounds[owner])
    x, y = np.array(bounds[extra])
    assert np.linalg.norm(np.maximum(np.maximum(lo - y, x - hi), 0)) == pytest.approx(
        0.4, abs=1e-6
    )
    assert copy.data["settings"]["counts"]["item_wood_chair"] == 5
    with pytest.raises(Invalid):
        copy.diff(p.previous.value.data, bar)
    modified = deepcopy(copy)
    table(modified.data["objects"])[owner]["transform"]["translationM"][0] += 0.1
    with pytest.raises(Invalid, match="越过确认范围"):
        modified.diff(p.previous.value.data, owner)
    p.undo_edit(duplicate)
    assert p.candidate.id == moved
    assert p.value.data == before
    cid = transact(p, "去掉这张吧台，其他陈设不要动", bar)
    assert bar not in table(p.candidate.value.data["objects"])
    assert "group_espresso_counter" not in table(p.candidate.value.data["objects"])
    p.undo_edit(cid)
    assert p.candidate.id == moved
    p.accept(moved, p.base)
    cid = transact(p, "去掉这把椅子，其余保持原样", owner)
    assert p.candidate.target == owner
    assert p.candidate.recent == (owner,)
    p.accept(cid, p.base)
    saved = Project(p.file.root)
    objects = table(saved.value.data["objects"])
    assert owner not in objects and bar in objects
    assert saved.value.data["settings"]["counts"]["item_wood_chair"] == 3
    assert (
        saved.value.data["settings"]["parametric"] == before["settings"]["parametric"]
    )
    SceneCheck().run(saved.value)


@pytest.mark.parametrize(
    "words",
    [
        "不要把桌子去掉",
        "保留桌子，别删除",
        "不能挪走",
        "do not remove this table",
        "不要再加一把椅子",
        "不需要复制桌子",
    ],
)
def test_no_membership_intent_in_negated_commands(words):
    assert not revision.requested(words, revision._REMOVE)
    assert not revision.requested(words, revision._COPY)


@pytest.mark.parametrize("axis", ["x", "y"])
def test_street_camera_follows_axis_at_eye_height(axis):
    gate = [13, 27, 0.125, 0] if axis == "x" else [13, 13, 0.125, pi / 2]
    design = dict(
        version="StreetBlock-1",
        lots=[dict(gatePose=gate, side=1, mode="retail")],
        axis=axis,
        alongM=60,
        acrossM=40,
        centerM=20,
        walkM=7,
        grade=dict(pointsM=[[0, 0.125], [60, 0.725]]),
    )
    result = camera.stage(dict(plan={"environment": "outdoor"}, design=design))
    seat = result["streetCamera"]
    i = 0 if axis == "x" else 1
    assert seat["eye"][i] < seat["target"][i] and seat["eye"][1 - i] == 20
    assert seat["eye"][2] == pytest.approx(0.125 + seat["eye"][i] * 0.01 + 1.66)
    assert result["stageDirection"][i] < 0
