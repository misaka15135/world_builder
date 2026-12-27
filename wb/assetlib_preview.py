"""Geometry and base-colour inspection, orthographic ENU, not a PBR renderer."""

from io import BytesIO

import numpy as np

from .assetlib_gltf import pixels
from .common import Invalid, require


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def _wrap(uv, mode):
    if mode == 33071:
        return np.clip(uv, 0, 1)
    if mode == 33648:
        return 1 - np.abs(uv % 2 - 1)
    return uv % 1


def _sample(model, index, uv):
    tex = model.textures[index]
    image = model.doc["images"][tex["source"]]
    path = (model.base / image["uri"]).as_posix()
    mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
    im = pixels(model.files[path], mime)
    sampler = model.doc["samplers"][tex["sampler"]] if "sampler" in tex else {}
    x = (
        (_wrap(uv[:, 0], sampler.get("wrapS")) * im.width)
        .astype(int)
        .clip(0, im.width - 1)
    )
    y = (
        (_wrap(uv[:, 1], sampler.get("wrapT")) * im.height)
        .astype(int)
        .clip(0, im.height - 1)
    )
    return np.asarray(im)[y, x, :3] / 255


def pbr_samples(model):
    """Evenly spaced triangle centroids in index order. No material classification."""
    results = []
    for slot, mat in enumerate(model.facts["materials"]):
        texture = mat["maps"].get("metallicRoughnessTexture")
        if texture is None:
            continue
        batches = []
        for _, faces, _, uv, material in model.parts:
            if material == slot:
                indices = np.linspace(
                    0, len(faces) - 1, min(512, len(faces)), dtype=int
                )
                batches.append(uv[faces[indices]].mean(axis=1))
        if not batches:
            continue
        rgb = _sample(model, texture, np.vstack(batches))
        rough, metal = np.quantile(rgb[:, 1:], [0.1, 0.5, 0.9], axis=0).T
        results.append(
            dict(
                slot=slot,
                samples=len(rgb),
                textureBlue=metal.tolist(),
                textureGreen=rough.tolist(),
                effectiveMetallic=(metal * mat["metallicFactor"]).tolist(),
                effectiveRoughness=(rough * mat["roughnessFactor"]).tolist(),
            )
        )
    return results


def _shade(model, slot, uv, normals):
    if slot in getattr(model, "bindings", {}):
        original, i = model.bindings[slot]
        return _shade(original, i, uv, normals)
    mat = model.facts["materials"][slot]
    base = np.array(mat["baseColorFactor"][:3], float)
    if "baseColorTexture" in mat["maps"]:
        srgb = _sample(model, mat["maps"]["baseColorTexture"], uv)
        base = base * np.where(
            srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4
        )
    light = 0.34 + 0.76 * np.maximum(
        0, _unit(normals) @ _unit(np.array([-0.4, -0.7, 1.0]))
    )
    linear = np.clip(base * light[:, None], 0, 1)
    return (
        (
            255
            * np.where(
                linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055
            )
        )
        .round()
        .astype(np.uint8)
    )


def render(model, view="iso", size=384, *, focus=None, metrics=None):
    try:
        from PIL import Image
    except ImportError:
        raise Invalid("预览需要 Pillow") from None
    axes = {
        "iso": [1.3, -2.2, 1.3],
        "reverse": [-1.3, 2.2, 1.3],
        "front": [0, -1, 0],
        "side": [1, 0, 0],
        "north": [0, 1, 0],
        "west": [-1, 0, 0],
        "top": [0, 0, 1],
    }
    require(view in axes and type(size) is int and 128 <= size <= 640, "预览参数无效")
    eye = _unit(np.array(axes[view], float))
    right = _unit(np.cross([0, 1, 0] if view == "top" else [0, 0, 1], eye))
    projection = np.array([right, np.cross(right, eye), eye]).T
    projected = [pos @ projection for pos, *_ in model.parts]
    low = np.min([p.min(axis=0) for p in projected], axis=0)
    high = np.max([p.max(axis=0) for p in projected], axis=0)
    if focus is not None:
        center, width = focus
        low = center @ projection - width / 2
        high = center @ projection + width / 2
    scale = size * 0.88 / max(1e-9, max((high - low)[:2]))
    depth = np.full(size * size, -np.inf)
    rgb = np.full((size * size, 3), 242, np.uint8)
    total = 0
    for points, (_, faces, normals, uv, slot) in zip(projected, model.parts):
        points[:, :2] = (points[:, :2] - (low + high)[:2] / 2) * scale + size / 2
        triangles = points[faces]
        start = np.ceil(triangles[:, :, :2].min(axis=1)).astype(int)
        end = np.floor(triangles[:, :, :2].max(axis=1)).astype(int)
        start = np.maximum(start, 0)
        end = np.minimum(end, size - 1)
        widths = np.maximum(end - start + 1, 0)
        counts = np.prod(widths, axis=1)
        total += counts.sum()
        require(total <= 32_000_000, "投影像素预算不足")
        cumulative = counts.cumsum()
        winner = np.full(size * size, -1)
        bary = np.zeros((size * size, 3))
        for first in range(0, int(cumulative[-1]), 131072):
            ix = np.arange(first, min(first + 131072, cumulative[-1]))
            t = np.searchsorted(cumulative, ix, side="right")
            local = ix - cumulative[t] + counts[t]
            x, y = (
                start[t]
                + np.column_stack((local % widths[t, 0], local // widths[t, 0]))
            ).T
            a, b, c = triangles[t].transpose(1, 0, 2)
            u, v = (b - a).T[:2], (c - a).T[:2]
            dx, dy = x - a[:, 0], y - a[:, 1]
            det = u[0] * v[1] - u[1] * v[0]
            det[np.abs(det) < 1e-10] = np.nan
            j = (dx * v[1] - dy * v[0]) / det
            k = (dy * u[0] - dx * u[1]) / det
            weights = np.column_stack((1 - j - k, j, k))
            good = (weights >= -1e-8).all(axis=1)
            pix = (y * size + x)[good]
            fi = t[good]
            w = weights[good]
            z = (triangles[fi, :, 2] * w).sum(axis=1)
            nearer = z > depth[pix]
            np.maximum.at(depth, pix, z)
            write = nearer & (z == depth[pix])
            winner[pix[write]] = fi[write]
            bary[pix[write]] = w[write]
        mask = winner >= 0
        if mask.any():
            idx = faces[winner[mask]]
            weights = bary[mask, :, None]
            tex = (uv[idx] * weights).sum(axis=1) if uv is not None else None
            rgb[mask] = _shade(model, slot, tex, (normals[idx] * weights).sum(axis=1))
    require(np.isfinite(depth).any(), "该视角没有可见面")
    if metrics is not None:
        y, x = np.nonzero(np.isfinite(depth).reshape(size, size))
        metrics.update(
            imageSizePx=[size, size],
            pixelsPerM=float(scale),
            isolatedPx=len(x),
            subjectSizePx=[int(np.ptp(x)) + 1, int(np.ptp(y)) + 1],
        )
    stream = BytesIO()
    Image.fromarray(rgb.reshape(size, size, 3)).save(stream, format="PNG")
    return stream.getvalue()


def inspection_panel(value, report, model, views):
    """One comparison frame per revision, with the same two ENU projections."""
    from PIL import Image

    size = 480
    require(len(views) == 2 and len(set(views)) == 2, "需要两个不同视角")
    canvas = Image.new("RGB", (size * 2 + 3, size), (85, 85, 85))
    for i, view in enumerate(views):
        with Image.open(
            BytesIO(placed_view(value, report, model, view=view, size=size))
        ) as tile:
            canvas.paste(tile, (i * (size + 3), 0))
    stream = BytesIO()
    canvas.save(stream, format="PNG")
    return stream.getvalue()


def placed_view(value, report, model, view="iso", size=512):
    """Crop real Scene triangles near the placed item. Neighbours use base factors only."""
    from copy import copy

    from .scene import points, table, world

    matrices = world(value.data)
    materials = table(value.data["materials"])
    frame = copy(model)
    slots = list(model.facts["materials"])
    frame.facts = dict(model.facts, materials=slots)
    frame.parts = []
    frame.bindings = {}
    low, high = np.asarray(report["worldBoundsM"])
    center = (low + high) / 2
    section = report.get("section") is True
    room = report.get("room") is True
    span = max(
        float(np.max(high - low)) * (1.38 if room else 1.82 if section else 2.8), 0.4
    )
    for obj in value.data["objects"]:
        if not obj["assetRef"]:
            continue
        if report.get("isolate") and obj["id"] != report["isolate"]:
            continue
        if room and obj["kind"] in ("wall", "ceiling"):
            continue
        target = (
            obj["id"] == report["objectId"]
            and obj["assetRef"] == report.get("meshId", obj["assetRef"])
            and "uv0" in value.assets[obj["assetRef"]].mesh
        )
        mesh = value.assets[obj["assetRef"]].mesh
        offset = 0
        bound = report.get("stock", {}).get(obj["id"])
        if bound and bound[0] == obj["assetRef"] and "uv0" in mesh:
            target = True
            offset = len(slots)
            for i, material in enumerate(bound[1].facts["materials"]):
                frame.bindings[offset + i] = (bound[1], i)
                slots.append(material)
        transform = matrices[obj["id"]]
        xyz = points(transform, np.reshape(mesh["positions"], (-1, 3)))
        if not target and (
            np.any(xyz.min(0) > center + span) or np.any(xyz.max(0) < center - span)
        ):
            continue
        normals = np.reshape(mesh["normals"], (-1, 3)) @ np.linalg.inv(
            transform[:3, :3]
        )
        uv = np.reshape(mesh["uv0"], (-1, 2)) if target else None
        indices = np.array(mesh["indices"])
        grouped = {}
        for part in mesh["parts"]:
            start = part["first"]
            faces = indices[start : start + part["count"]].reshape(-1, 3)
            slot = part["slot"]
            if target:
                slot += offset
            if not target:
                mat = (
                    obj["geometry"]
                    .get("partColors", {})
                    .get(str(start), obj["materialSlots"][slot])
                )
                slot = mat
            grouped.setdefault(slot, []).append(faces)
        for slot, groups in grouped.items():
            faces = np.vstack(groups)
            if not target:
                tri = xyz[faces]
                mask = (tri.max(1) >= center - span * 0.55).all(1) & (
                    tri.min(1) <= center + span * 0.55
                ).all(1)
                if section:
                    mask &= (tri.max(1)[:, 2] <= high[2] + 0.12) & (
                        tri.min(1)[:, 2] >= low[2] - 0.3
                    )
                    if report.get("focusBox"):
                        mask &= (tri.max(1)[:, :2] >= low[:2] - 0.002).all(1) & (
                            tri.min(1)[:, :2] <= high[:2] + 0.002
                        ).all(1)
                faces = faces[mask]
                if not len(faces):
                    continue
                color = materials[slot]["baseColor"]
                slot = len(slots)
                slots.append(dict(baseColorFactor=color, maps={}))
            used, local = np.unique(faces.ravel(), return_inverse=True)
            frame.parts.append(
                (
                    xyz[used],
                    local.reshape(-1, 3),
                    normals[used],
                    uv[used] if uv is not None else None,
                    slot,
                )
            )
    return render(frame, view, size, focus=(center, span))
