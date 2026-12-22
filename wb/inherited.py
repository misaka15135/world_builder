"""Retained-1. Inscribed room block in local ENU metres, immutable exterior."""

import manifold3d as mf
import numpy as np

from .common import require
from .geometry import Asset
from .scene import matrix, points, solids, world


def carve(data, obj, asset, metric):
    mesh = asset.mesh
    require(
        not mesh.keys() - {"positions", "indices", "normals", "parts"},
        "带贴图或特殊构件的外壳暂不支持开腔",
    )
    scale = np.linalg.norm(world(data)[obj["id"]][:3, :3], axis=0)
    xyz = np.reshape(mesh["positions"], (-1, 3)) * scale
    groups = [s.decompose() for s in solids(mesh, xyz)]
    boxes = []
    for group in groups:
        for s in group:
            low, high = np.reshape(s.bounding_box(), (2, 3))
            if (
                min((high - low)[:2]) >= 4.28
                and abs(s.volume() - np.prod(high - low)) < 1e-7
            ):
                boxes.append((low, high))
    candidates = []
    for lo, hi in boxes:
        if lo[2] > xyz[:, 2].min() + 0.001:
            continue
        for a, b in sorted(boxes, key=lambda pair: pair[0][2]):
            if a[2] > hi[2] + 1e-7 or b[2] <= hi[2] or a[2] <= lo[2]:
                continue
            left, right = np.maximum(lo[:2], a[:2]), np.minimum(hi[:2], b[:2])
            if min(right - left) < 4.28:
                continue
            candidates.append((lo, hi))
            lo, hi = np.r_[left, lo[2]], np.r_[right, b[2]]
        candidates.append((lo, hi))
    candidates = [(a, b) for a, b in candidates if b[2] - a[2] >= 3.26]
    require(candidates, "未找到足够大的实心主楼，已保留原建筑")
    lo, hi = max(candidates, key=lambda pair: np.prod(pair[1] - pair[0]))
    size = np.round(hi - lo - [0.28, 0.28, 0.18], 6)
    pivot = (hi + lo) / 2
    pivot[2] = lo[2] + 0.04
    metric["translationM"] = points(matrix(obj["transform"]), pivot / scale).tolist()
    origin = pivot - size * [0.5, 0.5, 0] - 0.01
    cutter = mf.Manifold.cube(size + 0.02).translate(origin)
    colors = obj["geometry"].get("partColors", {})
    layers = []
    for i, (p, group) in enumerate(zip(mesh["parts"], groups)):
        color = colors.get(str(p["first"]), obj["materialSlots"][p["slot"]])
        triangles = []
        for s in group:
            hollow = s - cutter
            require(hollow.status() == mf.Error.NoError, "原建筑开腔失败")
            if hollow.is_empty():
                continue
            m = hollow.to_mesh64()
            triangles.append(m.vert_properties[m.tri_verts, :3] - pivot)
        if not triangles:
            continue
        tri = np.concatenate(triangles)
        v = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        length = np.linalg.norm(v, axis=1)
        require(length.min() > 0, "开腔产生退化面")
        normals = np.repeat(v / length[:, None], 3, axis=0)
        layers.append(
            (
                f"outer/{i}_{p['name']}",
                tri.flatten().tolist(),
                normals.flatten().tolist(),
                list(range(len(normals))),
                color,
            )
        )
    return dict(
        version="Retained-1",
        source=asset.id,
        tool=asset.tool,
        coreM=size.tolist(),
        materials=list(dict.fromkeys(g[-1] for g in layers)),
    ), layers


def join(asset, slots, recipe, meta, layers):
    from .components import exterior

    mesh = {
        k: list(asset.mesh[k]) for k in ("positions", "normals", "indices", "parts")
    }
    slots = slots.copy()
    for name, verts, normals, indices, color in layers:
        if color not in slots:
            slots.append(color)
        mesh["parts"].append(
            dict(
                first=len(mesh["indices"]),
                count=len(indices),
                name=name,
                slot=slots.index(color),
            )
        )
        base = len(mesh["positions"]) // 3
        mesh["positions"].extend(verts)
        mesh["normals"].extend(normals)
        mesh["indices"].extend(base + j for j in indices)
    mesh["components"] = exterior(asset.mesh["components"], mesh)
    recipe["retained"] = meta
    return Asset(mesh, asset.tool, asset.parameters, asset.version), slots


def carry(obj, original, recipe, asset, slots):
    from .architecture import split_layers

    meta = obj["geometry"]["architecture"].get("retained")
    if not meta:
        return asset, slots
    colors = {
        p["name"]: obj["materialSlots"][p["slot"]] for p in original.mesh["parts"]
    }
    return join(
        asset,
        slots,
        recipe,
        meta,
        [(*g, colors[g[0]]) for g in split_layers(original.mesh)["outer"]],
    )
