"""Window retrofit for retained Infill-1 rooms originally built without apertures."""

import re
from copy import deepcopy

import manifold3d as mf
import numpy as np

from . import architecture, components, daylight, inherited, static_building
from .common import require, uid
from .parametric.kit import surface
from .scene import Scene, solids, table


def requested(recipe, text, path=None):
    shell = recipe.get("retained", {}).get("infill", {})
    return (not path or path == "retained") and bool(
        shell
        and not shell.get("windowsM")
        and not daylight.CLOSED.search(text)
        and re.search(
            r"开窗|补窗|加窗|开.{0,4}窗户|加.{0,6}(?:外窗|窗户|采光窗)|打通.{0,5}窗|改善采光|增加自然采光|add windows?|daylight",
            text,
            re.I,
        )
        and not re.search(
            r"(?:只|仅)(?:改|修改).{0,10}(?:材质|颜色)|改为|改成|改作|重做|重建|重新分室|重新设计|加.{0,4}(?:家具|座椅|桌子)",
            text,
        )
    )


def shell(mesh, slots):
    layers = []
    faces = []
    for tag, verts, _, indices in architecture.split_layers(mesh)["outer"]:
        if tag.startswith("outer/lining_"):
            continue
        color = slots[tag]
        part = dict(
            parts=[dict(first=0, count=len(indices), name=tag)], indices=indices
        )
        solid = solids(part, np.asarray(verts).reshape(-1, 3))[0]
        layers.append((tag, color, solid))
        for piece in solid.decompose():
            box = np.asarray(piece.bounding_box()).reshape(2, 3)
            if piece.volume() > 0:
                faces.append((color, *box))
    return faces, layers


def pierce(layers, windows):
    cutters = []
    for w in windows:
        lo, hi = daylight.aperture(w)
        cutters.append(mf.Manifold.cube(hi - lo).translate(lo))
    tool = mf.Manifold.batch_boolean(cutters, mf.OpType.Add)
    result = []
    for tag, color, solid in layers:
        opened = solid - tool
        require(
            opened.status() == mf.Error.NoError, "窗洞与既有外墙相交异常，已保留原建筑"
        )
        if opened.is_empty():
            continue
        m = opened.to_mesh64()
        tri = m.vert_properties[m.tri_verts, :3]
        normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        require(lengths.min() > 1e-13, "窗框与原构件间距不足，已保留原建筑")
        normals = np.repeat(normals / lengths[:, None], 3, axis=0)
        result.append(
            (
                tag,
                tri.flatten().tolist(),
                normals.flatten().tolist(),
                list(range(len(normals))),
                color,
            )
        )
    return result


def upgrade(flow, text, data, obj, original):
    run = flow.run
    require(flow.builder is not None, "请先检测 Blender，再补建外窗")
    recipe = deepcopy(obj["geometry"]["architecture"])
    meta = recipe["retained"]
    room = meta["infill"]
    target = obj["id"]
    require(
        not any(o.get("parentId") == target for o in data["objects"]),
        "此建筑有附着实例，暂不支持补窗。",
    )
    _, _, before = static_building.envelope(data, obj, original)
    colors = {
        part["name"]: obj["materialSlots"][part["slot"]]
        for part in original.mesh["parts"]
    }
    faces, layers = shell(original.mesh, colors)
    room["daylight"] = daylight.schedule(faces, room, text)
    require(room["daylight"]["facades"], "无法在原有墙体上确认安全窗位。")
    require(
        flow.confirm(
            dict(
                target=target,
                before="既有房间和封闭墙面",
                after="增加透景窗、窗框和内墙收口",
                scope="保留原有楼层、房间、家具和外廓。只在可用外墙上打通采光窗。",
            )
        ),
        "修改已取消",
    )
    task = run.delegate(
        None, "保留室内并补充外窗", [target], data["settings"]["layoutRef"]
    )
    old = components.restore(recipe)
    for rooms in recipe["subdivision"].values():
        for r in rooms:
            r["perimeter"] = "Daylight-1"
    c = components.restore(recipe)

    # Compare every original fixture, including accessories, at cell precision.
    def furniture(model):
        return {
            k: v
            for k, v in zip(model.index.paths, model.cells)
            if "/room" in k and "/fittings/" not in k
        }

    require(furniture(c) == furniture(old), "无法保持原陈设位置，已停止开窗")
    asset, slots, evidence = architecture.realize(c, flow.builder, run.active)
    recipe["evidence"].update(evidence)
    asset = components.attach(c, asset)
    windows = daylight.layout(faces, room, recipe, asset.mesh)
    require(windows, "未找到与原分室和家具兼容的窗位。")
    room["windowsM"] = windows
    layers = pierce(layers, windows)
    layers.extend(daylight.lining(recipe, room))
    new, slots = inherited.join(asset, slots, recipe, meta, layers)
    proof = daylight.audit(new.mesh, slots, windows)
    require(proof["clear"], "无法贯通原外墙，已保留原室内。")
    room["windowCheck"] = proof
    obj.update(
        assetRef=new.id,
        materialSlots=slots,
        geometry=dict(type="instance", architecture=recipe),
    )
    _, _, after = static_building.envelope(data, obj, new)
    error = static_building.verify(before, after)
    known = table(data["materials"])
    data["materials"].extend(surface(mat) for mat in slots if mat not in known)
    flow.assets[new.id] = new
    run.log("daylight", target=target, **proof)
    run.deliver(task, task.brief(), {target: new.id}, uid())
    flow.component_evidence = dict(
        upgrade=target,
        windowCheck=proof,
        maxCornerErrorM=error,
        scope="仅补充透景外窗和内墙窗套，原室内家具位置核对一致。",
    )
    return Scene(data, flow.assets), True
