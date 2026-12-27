"""Retained-1. Inscribed room block in local ENU metres, immutable exterior."""

import manifold3d as mf
import numpy as np

from .common import require
from .geometry import Asset
from .scene import matrix, points, solids, world


def deck_space(solids_bounds):
    """Find a supported, covered, obstacle-free rectangle under an open frame."""
    from .interiors import can_partition

    best = None
    floor = min(lo[2] for lo, hi in solids_bounds)
    for low, high in solids_bounds:
        if (
            low[2] > floor + 1e-4
            or high[2] - low[2] > 0.65
            or min((high - low)[:2]) < 4.8
        ):
            continue
        roofs = [
            a[2]
            for a, b in solids_bounds
            if a[2] >= high[2] + 3.10
            and np.all(a[:2] <= low[:2] + 0.01)
            and np.all(b[:2] >= high[:2] - 0.01)
        ]
        if not roofs:
            continue
        z = high[2]
        top = min(min(roofs) - 0.01, z + 4.8)
        for height in sorted({3.10, top - z}):
            blocks = [
                (np.maximum(low[:2], a[:2]), np.minimum(high[:2], b[:2]))
                for a, b in solids_bounds
                if a[2] < z + height
                and b[2] > z + 1e-6
                and np.all(a[:2] < high[:2])
                and np.all(b[:2] > low[:2])
            ]
            if len(blocks) > 160:
                continue
            # Sweep pairs of obstacle edges and subtract their blocked Y intervals.
            for x0 in sorted({low[0], *(b[0] for a, b in blocks)}):
                for x1 in sorted({high[0], *(a[0] for a, b in blocks)}):
                    if x1 - x0 < 4.8:
                        continue
                    y0 = low[1]
                    cuts = sorted(
                        (a[1], b[1]) for a, b in blocks if a[0] < x1 and b[0] > x0
                    )
                    for y1, end in [*cuts, (high[1], high[1])]:
                        size = np.round([x1 - x0 - 0.08, y1 - y0 - 0.08, height], 6)
                        score = (size[0] * size[1], height)
                        if can_partition(size, 1) and (not best or score > best[0]):
                            best = (
                                score,
                                size,
                                np.array([(x0 + x1) / 2, (y0 + y1) / 2, z]),
                            )
                        y0 = max(y0, end)
    return best[1:] if best else None


def carve(data, obj, asset, metric):
    from .group_edit import source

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
    frame = None
    raised = False
    if not candidates:
        form = source(data["settings"].get("parametric") or {}, obj, asset)
        wings = form["recipe"].get("wings", []) if form else []
        if any(len(w) == 7 and w[6] in ("vented", "stilt") for w in wings):
            candidates = raised_chambers(boxes)
            raised = bool(candidates)
        if not candidates and any(len(w) == 7 and w[6] == "frame" for w in wings):
            bounds = [
                np.reshape(s.bounding_box(), (2, 3)) for group in groups for s in group
            ]
            frame = deck_space(bounds)
    require(candidates or frame, "未找到足够大的实心主楼或有顶净区，已保留原建筑")
    if frame:
        size, pivot = frame
    else:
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
            hollow = s if frame else s - cutter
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
        **(
            dict(raisedBaseM=round(float(lo[2] - xyz[:, 2].min()), 6)) if raised else {}
        ),
        **(dict(sheltered=True) if frame else {}),
        materials=list(dict.fromkeys(g[-1] for g in layers)),
    ), layers


def raised_chambers(boxes):
    """A raised core needs a thin, supporting deck directly below its footprint."""
    return [
        (lo, hi)
        for lo, hi in boxes
        if hi[2] - lo[2] >= 3.26
        and any(
            0 < b[2] - a[2] <= 0.2 * (hi[2] - lo[2])
            and -0.0001 <= b[2] - lo[2] <= min(0.05, (b[2] - a[2]) * 0.12)
            and np.all(a[:2] <= lo[:2])
            and np.all(b[:2] >= hi[:2])
            for a, b in boxes
        )
    ]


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
    if "uv0" in asset.mesh or any(
        key in ("brick", "marble", "black_marble") for key in slots
    ):
        from .composition.surfaces import project_uv

        mesh["uv0"] = project_uv(mesh)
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
