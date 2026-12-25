"""Static single-instance rebuilds. ENU metres, offline WIR-C2 fixtures."""

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tools.live_static import PROMPT
from wb import architecture, object_edit
from wb.common import Invalid
from wb.creation import CreationFlow
from wb.scene import table, trs
from wb.static_building import building, envelope, verify, wants_interior


@pytest.mark.parametrize(
    "kind,name",
    [
        ("house", "民居"),
        ("bell", "报时钟楼"),
        ("church", "穹顶礼堂"),
        ("item_keep", "主堡"),
        ("item_barracks", "兵营"),
        ("item_campus", "湖边科研中心"),
        ("item_dome_lab", "圆顶实验舱"),
        ("item_unit", "Riverside Museum"),
        ("item_library_a", "城市文库"),
    ],
)
def test_building(kind, name):
    assert building(dict(kind=kind, name=name), "Compose-1")


@pytest.mark.parametrize(
    "kind,name",
    [
        ("item_comm_tower", "桁架通讯塔"),
        ("item_power_tower", "能源输电塔"),
        ("item_lamp", "建筑边灯"),
        ("item_fountain", "塔前喷泉"),
        ("item_stair", "大楼梯"),
        ("bridge", "石拱桥"),
        ("item_chair", "楼内家具"),
    ],
)
def test_exclusions(kind, name):
    assert not building(dict(kind=kind, name=name), "Compose-1", PROMPT)


def test_scope():
    assert building(dict(kind="item_a", name="甲区一号"), "Compose-1", PROMPT)
    assert wants_interior(PROMPT)
    assert wants_interior("不改变外观，添加内部")
    assert wants_interior("按照空间分室并添加内饰")
    for text in (
        "请旋转90度",
        "不要内部，只改外观",
        "保留原有室内",
    ):
        assert not wants_interior(text)


def test_real_urban_selection(monkeypatch):
    root = Path("examples/density/山脊夜都/WIR")
    data = json.loads((root / "scene.wir.json").read_bytes())
    scene = data["scene"]
    target = "item_landmark_0001"
    obj = table(scene["objects"])[target]
    assert obj["name"] == "东部蓝色地标塔"
    record = table(data["assets"])[obj["assetRef"]]
    asset = SimpleNamespace(
        mesh=json.loads((root / record["path"]).read_bytes()),
        tool=record["source"]["tool"],
    )
    assert envelope(scene, obj, asset)[0] == [22, 20, 88]
    for o in scene["objects"]:
        assert building(o, "Urban-1", PROMPT) == (
            o["kind"] in {"item_landmark", "item_tower"}
        )
    flow = SimpleNamespace(
        source=SimpleNamespace(data=scene),
        assets={obj["assetRef"]: asset},
        component=None,
    )
    monkeypatch.setattr(object_edit, "upgrade", lambda *args: "upgrade")
    monkeypatch.setattr(object_edit, "finish_part", lambda *args: "part")
    monkeypatch.setattr(object_edit, "edit", lambda *args: "transform")
    assert CreationFlow.edit(flow, PROMPT, target) == "upgrade"
    assert CreationFlow.edit(flow, "移动两米", target) == "transform"
    flow.component = "wall1"
    assert CreationFlow.edit(flow, PROMPT, target) == "part"


def test_model_can_request_interior_on_static_home(monkeypatch):
    obj = dict(
        id="one",
        name="民居",
        kind="item_house",
        geometry={},
        transform=trs([0, 0, 0]),
        materialSlots=["oak"],
    )
    flow = SimpleNamespace(run=None)
    data = dict(settings=dict(generator="Compose-1", sizeM=[100, 100, 30]))
    asset = SimpleNamespace(tool="compose.house", parameters={})

    def reply(run, role, action, guide, ctx, check, *, recovery_title):
        assert recovery_title
        assert not ctx["canRemodel"]
        return check(dict(fitInterior="进门左手边加接待台"))

    monkeypatch.setattr(object_edit.composition, "propose", reply)
    monkeypatch.setattr(object_edit, "upgrade", lambda *args: "upgrade")

    def edit(text):
        return object_edit.edit(flow, text, data, obj, asset)

    assert edit("请在进门左手边加接待台") == "upgrade"
    with pytest.raises(Invalid, match="用户原文"):
        edit("重新粉刷墙体")
    with pytest.raises(Invalid):
        edit("不要进门左手边加接待台，只改外观")
    obj.update(kind="item_tree", name="绿树")
    with pytest.raises(Invalid):
        edit("进门左手边加接待台")


def mesh(lo, hi):
    return SimpleNamespace(mesh=dict(positions=lo + hi))


def test_rotated_offset_pivot_and_scaled_parent():
    parent = dict(
        id="root",
        parentId=None,
        transform=dict(trs([10, 20, 4], 0.37), scale=[2, 2, 3]),
    )
    obj = dict(
        id="target",
        parentId="root",
        transform=dict(trs([100, 100, 9], 0.45), scale=[11, 5, 2]),
    )
    other = dict(deepcopy(obj), id="shared")
    original = deepcopy(other)
    scene = dict(rootId="root", objects=[parent, obj, other])
    size, metric, before = envelope(scene, obj, mesh([2, -5, -2], [3, -3, 4]))
    assert size == [22, 20, 36]
    obj["transform"] = metric
    size2, _, after = envelope(scene, obj, mesh([-11, -10, 0], [11, 10, 36]))
    assert size2 == size and verify(before, after) < 1e-10
    assert other == original
    with pytest.raises(Invalid, match="外廓"):
        verify(before, after + np.array([0.01, 0, 0]))
    parent["transform"]["scale"] = [1, 2, 1]
    with pytest.raises(Invalid, match="剪切"):
        envelope(scene, obj, mesh([0, 0, 0], [1, 1, 1]))


def test_echoed_envelope_is_not_an_edit():
    p = dict(
        size=[22, 20, 88], sizeM=[22.0, 20.0, 88.0], levels=16, unknown="unchanged"
    )
    architecture.check_envelope_echo(p, [22, 20, 88])
    assert p == {"levels": 16, "unknown": "unchanged"}
    for bad in ([22, 20, 89], [True, 20, 88], "22×20×88", None):
        with pytest.raises(Invalid, match="不可改变"):
            architecture.check_envelope_echo(dict(size=bad), [22, 20, 88])


def test_retained_shell_rebind_and_materials():
    from wb import inherited
    from wb.geometry import Asset, validate_mesh
    from wb.scene import solids

    root = Path("examples/density/山脊夜都/WIR")
    data = json.loads((root / "scene.wir.json").read_bytes())["scene"]
    obj = table(data["objects"])["item_landmark_0001"]
    mesh = json.loads((root / "assets" / (obj["assetRef"] + ".json")).read_bytes())
    asset = Asset(mesh, "fixture", {})
    obj["geometry"]["partColors"] = {"0": "custom"}
    _, metric, before = envelope(data, obj, asset)
    meta, layers = inherited.carve(data, obj, asset, metric)
    assert meta["materials"][0] == "custom"
    assert 8 < min(meta["coreM"][:2]) < 20
    from wb.components import VERSION

    core = Asset(
        dict(
            positions=[],
            normals=[],
            indices=[],
            parts=[],
            components=dict(nodes=[], spans={}, version=VERSION),
        ),
        "fixture",
        {},
    )
    recipe = {}
    outer, slots = inherited.join(core, [], recipe, meta, layers)
    xyz = validate_mesh(outer.mesh, len(slots))
    import manifold3d as mf

    size = np.array(meta["coreM"])
    box = mf.Manifold.cube(size).translate(-size * [0.5, 0.5, 0])
    assert all((s ^ box).is_empty() for s in solids(outer.mesh, xyz))
    obj.update(
        transform=metric, geometry=dict(architecture=recipe), materialSlots=slots
    )
    verify(before, envelope(data, obj, outer)[2])
    again, colors = inherited.carry(obj, outer, {}, core, [])
    assert again.id == outer.id and colors == slots
    with pytest.raises(Invalid):
        inherited.carve(data, obj, outer, metric)
