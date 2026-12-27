"""Render-2. Orthographic and perspective CPU triangle rasterization with a per-pixel Z/ID buffer."""

import struct
import zlib

import numpy as np

from wb.common import digest
from wb.scene import points, world


def png(rgb):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    h, w, _ = rgb.shape
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row.tobytes() for row in rgb)))
        + chunk(b"IEND", b"")
    )


def _sampled_faces(projected, faces, width, height):
    """Exact pre-shading subset of paint's front-facing integer sample boxes.

    The urban camera samples at integer coordinates. Retain edges exactly on
    those centres and any interior faces that can be seen through a window.
    Chunking bounds temporary storage even on million-triangle buildings.
    """
    rows = []
    for start in range(0, len(faces), 32768):
        x, y, _ = projected[faces[start : start + 32768]].transpose(2, 1, 0)
        det = (x[1] - x[0]) * (y[2] - y[0]) - (y[1] - y[0]) * (x[2] - x[0])
        keep = det > 1e-10
        for p, limit in ((x, width), (y, height)):
            lo = np.ceil(np.minimum(np.minimum(p[0], p[1]), p[2]))
            hi = np.floor(np.maximum(np.maximum(p[0], p[1]), p[2]))
            keep &= (lo <= hi) & (hi >= 0) & (lo < limit)
        rows.append(np.flatnonzero(keep) + start)
    return np.concatenate(rows)


def _scanlines(tri, det, lo, hi, rows):
    """Conservative integer spans, in the same face and pixel order as paint."""
    counts = hi[rows, 1] - lo[rows, 1] + 1
    ix = np.repeat(rows, counts)
    yy = lo[ix, 1] + np.arange(len(ix)) - np.repeat(np.cumsum(counts) - counts, counts)
    left = lo[ix, 0].astype(float)
    right = hi[ix, 0].astype(float)
    # Facing triangles have positive determinant. Intersect the row with
    # three oriented half-planes, expanding beyond the final barycentric
    # tolerance (1e-7) to retain edges and thin details on pixel centres.
    margin = 1e-6 * det[ix] + 1e-7
    for start in range(3):
        x, y = tri[ix, start, :2].T
        u, v = tri[ix, (start + 1) % 3, :2].T
        dy = v - y
        crossing = (u - x) * (yy - y) + margin
        np.divide(crossing, dy, out=crossing, where=dy != 0)
        crossing += x
        np.maximum(left, crossing, out=left, where=dy < 0)
        np.minimum(right, crossing, out=right, where=dy > 0)
    left = np.ceil(left)
    counts = np.maximum(0, np.floor(right) - left + 1).astype(int)
    xx = np.repeat(left - (np.cumsum(counts) - counts), counts).astype(int)
    xx += np.arange(len(xx))
    return np.repeat(ix, counts), xx, np.repeat(yy, counts)


def paint(
    tri, colors, owner, depth, rgb, ids, glow, emission, *, coverage=None, spans=False
):
    # Discard back faces and fragments outside the sensor before allocating samples.
    h, w = ids.shape
    t = tri[:, 0]
    u, v = tri[:, 1] - t, tri[:, 2] - t
    det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    lo = np.maximum(np.ceil(tri[:, :, :2].min(1)).astype(int), 0)
    hi = np.minimum(np.floor(tri[:, :, :2].max(1)).astype(int), [w - 1, h - 1])
    dim = hi - lo + 1
    take = np.flatnonzero((det > 1e-10) & (dim > 0).all(1))
    sizes = dim[take].prod(1)
    ends = np.cumsum(sizes)
    start = 0
    while start < len(take):
        stop = max(
            start + 1,
            int(np.searchsorted(ends, (ends[start - 1] if start else 0) + 180000)),
        )
        n = sizes[start:stop]
        batch = take[start:stop]
        start = stop
        if spans and n.sum() > 8 * dim[batch, 1].sum():
            ix, xx, yy = _scanlines(tri, det, lo, hi, batch)
        else:
            ix = np.repeat(batch, n)
            offset = np.arange(len(ix)) - np.repeat(np.cumsum(n) - n, n)
            xx = lo[ix, 0] + offset % dim[ix, 0]
            yy = lo[ix, 1] + offset // dim[ix, 0]
        dx = xx - t[ix, 0]
        dy = yy - t[ix, 1]
        a = (dx * v[ix, 1] - dy * v[ix, 0]) / det[ix]
        b = (dy * u[ix, 0] - dx * u[ix, 1]) / det[ix]
        z = t[ix, 2] + a * u[ix, 2] + b * v[ix, 2]
        valid = (a >= -1e-7) & (b >= -1e-7) & (a + b <= 1.0000001)
        xx, yy, z, ix = xx[valid], yy[valid], z[valid], ix[valid]
        if coverage is not None:
            # A solo render marks every covered pixel regardless of occlusion.
            coverage[yy, xx] = True
        np.maximum.at(depth, (yy, xx), z)
        if colors is None:
            continue
        valid = z == depth[yy, xx]
        x, y, k = xx[valid], yy[valid], ix[valid]
        ids[y, x] = owner
        rgb[y, x] = colors[k]
        glow[y, x] = emission[k]


def render(
    scene,
    top,
    check,
    cache,
    width=896,
    *,
    reverse=False,
    sun=None,
    shadow=False,
    masks=None,
):
    s = scene.data
    w, d, h = s["settings"]["sizeM"]
    eye = np.array([0.0, 0.0, 1.0]) if top else np.array([0.38, -1, 0.41])
    if reverse:
        eye = np.array([-0.81, -1, 0.72])
    if shadow:
        eye = np.array([-0.42, -0.55, 0.72])
    eye /= np.linalg.norm(eye)
    side = np.array([1.0, 0, 0]) if top else np.cross([0, 0, 1], eye)
    side /= np.linalg.norm(side)
    basis = np.stack([side, np.cross(eye, side), eye], axis=1)
    extent = np.array([w, d, h]) @ np.abs(basis)
    unit = width / extent[0]
    height = max(1, round(unit * extent[1]))
    distance = np.linalg.norm([w, d, h]) * 1.38
    if reverse:
        corners = (
            np.array(
                [
                    [x, y, z]
                    for x in (-w / 2, w / 2)
                    for y in (-d / 2, d / 2)
                    for z in (-h / 2, h / 2)
                ]
            )
            @ basis
        )
        uv = corners[:, :2] * distance / (distance - corners[:, 2:])
        unit = 0.95 * min(width / np.ptp(uv[:, 0]), height / np.ptp(uv[:, 1]))
        offset = (uv.max(0) + uv.min(0)) / 2
    ids = np.zeros((height, width), dtype=np.int32)
    depth = np.full(ids.shape, -np.inf)
    rgb = np.empty((*ids.shape, 3), dtype=np.uint8)
    night = s["settings"].get("lighting") == "night"
    rgb[:] = [12, 17, 41] if night else [184, 214, 235]
    glow = np.zeros_like(ids, dtype=bool)
    mats = {m["id"]: m for m in s["materials"]}
    matrices = world(s)
    for index, o in enumerate(s["objects"], 1):
        ref = o["assetRef"]
        if not ref:
            continue
        check()
        if ref not in cache:
            mesh = scene.assets[ref].mesh
            faces = np.asarray(mesh["indices"]).reshape(-1, 3)
            slots = np.repeat(
                [p["slot"] for p in mesh["parts"]],
                [p["count"] // 3 for p in mesh["parts"]],
            )
            cache[ref] = np.asarray(mesh["positions"]).reshape(-1, 3), faces, slots
        xyz, faces, slots = cache[ref]
        vertices = points(matrices[o["id"]], xyz)
        projected = (vertices - [w / 2, d / 2, h / 2]) @ basis
        if reverse:
            inv = 1 / (distance - projected[:, 2])
            projected[:, :2] = projected[:, :2] * distance * inv[:, None] - offset
            projected[:, 2] = inv
        projected[:, :2] = projected[:, :2] * unit + [(width - 1) / 2, (height - 1) / 2]
        dense = (
            len(faces) >= 16384
            and o["kind"] == "item_landmark"
            and o["geometry"].get("architecture", {}).get("interiorVersion")
        )
        if dense:
            sampled = _sampled_faces(projected, faces, width, height)
            faces = faces[sampled]
            if shadow:
                paint(
                    projected[faces],
                    None,
                    index,
                    depth,
                    rgb,
                    ids,
                    glow,
                    None,
                    spans=True,
                )
                continue
        materials = o["materialSlots"]
        if overrides := o["geometry"].get("partColors"):
            parts = scene.assets[ref].mesh["parts"]
            materials = [
                overrides.get(str(p["first"]), materials[p["slot"]]) for p in parts
            ]
            slots = np.repeat(np.arange(len(parts)), [p["count"] // 3 for p in parts])
        if dense:
            slots = slots[sampled]
        lights = np.array([mats[k].get("emissive", [0, 0, 0]) for k in materials])[
            slots
        ]
        albedo = np.array([mats[k]["baseColor"][:3] for k in materials])[slots]
        tri = vertices[faces]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        lambert = np.maximum(
            0,
            n
            @ np.array([-0.42, -0.55, 0.72])
            / np.maximum(np.linalg.norm(n, axis=1), 1e-10),
        )
        light = (0.16 + 0.28 * lambert if night else 0.55 + 0.72 * lambert)[:, None]
        colors = (np.clip(albedo * light + lights, 0, 1) ** (1 / 2.2) * 255).astype(
            np.uint8
        )
        solo = (
            np.zeros_like(glow)
            if masks is not None and o["kind"] == "item_landmark"
            else None
        )
        paint(
            projected[faces],
            colors,
            index,
            depth,
            rgb,
            ids,
            glow,
            lights.max(1) > 0,
            coverage=solo,
            spans=dense,
        )
        if solo is not None:
            masks[index] = np.flatnonzero(solo[::-1])
    if shadow:
        return depth, basis, unit
    if sun is not None:
        # Reconstruct visible surface points and test them against a second
        # depth pass from the sun. This uses mesh geometry, not image filters.
        sun_z, axes, scale = sun
        rows, cols = np.where((ids != 0) & ~glow)
        uv = (
            np.column_stack((cols, rows)) - [(width - 1) / 2, (height - 1) / 2]
        ) / unit
        z = depth[rows, cols]
        if reverse:
            uv = (uv + offset) / (distance * z[:, None])
            z = distance - 1 / z
        xyz = np.column_stack((uv, z)) @ basis.T @ axes
        xy = np.rint(
            xyz[:, :2] * scale + (np.array(sun_z.shape[::-1]) - 1) * 0.5
        ).astype(int)
        xx, yy = xy.T
        inside = (xx >= 0) & (yy >= 0) & (xx < sun_z.shape[1]) & (yy < sun_z.shape[0])
        hit = np.where(inside)[0]
        occluded = hit[sun_z[yy[hit], xx[hit]] > xyz[hit, 2] + 1.3 / scale]
        rgb[rows[occluded], cols[occluded]] = rgb[rows[occluded], cols[occluded]] * [
            0.69,
            0.75,
            0.83,
        ]
    return rgb[::-1], ids[::-1], glow[::-1]


def inspect(scene, check, cache, views=None):
    objs = scene.data["objects"]
    sun = (
        None
        if scene.data["settings"].get("lighting") == "night"
        else render(scene, False, check, cache, width=1152, shadow=True)
    )
    a, above, _ = render(scene, True, check, cache, sun=sun)
    near, far = {}, {}
    b, front, lit = render(scene, False, check, cache, sun=sun, masks=near)
    towers = [
        i for i, o in enumerate(objs, 1) if o["kind"] in ("item_tower", "item_landmark")
    ]
    footprint = np.isin(above, towers)
    skyline = np.isin(front, towers)
    cover = float(footprint.mean())
    light = float((lit & skyline).sum() / max(1, skyline.sum()))
    seen = set(np.unique(front))
    forms = scene.data["settings"]["parametric"]["forms"]

    def form(o):
        if a := o["geometry"].get("architecture"):
            p = a["plan"]
            return ("architecture", p["roof"], p["levels"], p["bays"])
        return tuple(forms[scene.assets[o["assetRef"]].tool.split(".")[-1]][:3])

    distinct = len({form(objs[i - 1]) for i in towers if i in seen})
    luma = b[skyline] @ np.array([0.2126, 0.7152, 0.0722]) / 255
    contrast = float(np.std(luma)) if len(luma) else 0
    highlights = float(np.mean(luma > 0.86)) if len(luma) else 0
    landmarks = [i for i in towers if objs[i - 1]["kind"] == "item_landmark"]
    hidden = [objs[i - 1]["id"] for i in landmarks if (front == i).sum() < 8]
    crown = skyline.any(0)
    silhouette = (len(front) - skyline.argmax(0)) * crown
    variation = float(np.std(silhouette) / max(1, np.mean(silhouette)))
    metrics = dict(
        coverage=round(cover, 4),
        luminanceStd=round(contrast, 4),
        brightShare=round(highlights, 4),
        facadeLight=round(light, 4),
        skylineVariation=round(variation, 3),
        visibleForms=distinct,
        visibleBuildings=len(seen.intersection(towers)),
        buildings=len(towers),
        hiddenLandmarks=hidden,
        emptyTiles=sum(
            int(cell.mean() < 0.12)
            for row in np.array_split(footprint, 4)
            for cell in np.array_split(row, 6)
        ),
    )
    if "footprintGuide" in scene.data["settings"]["parametric"]:
        from .scale import measure

        metrics["envelopeM"] = measure(scene)
    reverse, back, _ = render(
        scene, False, check, cache, reverse=True, sun=sun, masks=far
    )
    ratios = []
    for i in landmarks:
        sight = dict(id=objs[i - 1]["id"], views=[])
        for name, mask, image in (
            ("perspective", near[i], front),
            ("reverse", far[i], back),
        ):
            screen = image.ravel()[mask]
            visible = round(float((screen == i).sum()) / max(1, len(mask)), 4)
            ids, counts = np.unique(screen, return_counts=True)
            blockers = [
                dict(id=objs[k - 1]["id"], pixels=int(count))
                for count, k in sorted(zip(counts, ids), reverse=True)
                if k and k != i
            ][:4]
            sight["views"].append(
                dict(view=name, visible=visible, projected=len(mask), blockers=blockers)
            )
            if visible < 0.28 and sight["id"] not in hidden:
                hidden.append(sight["id"])
        ratios.append(sight)
    metrics["sightlines"] = ratios
    if scene.data["settings"]["parametric"].get("marine"):
        from . import marine

        metrics["builtEvidence"] = marine.inspect(scene)
    if scene.data["settings"]["parametric"].get("settlement"):
        from . import vernacular

        metrics["builtEvidence"] = vernacular.inspect(scene, above)
    if ratios:
        metrics["minVisibility"] = min(v["visible"] for s in ratios for v in s["views"])
    net = scene.data["settings"]["parametric"].get("relief", {})
    if net.get("districtVersion"):
        metrics["densityTarget"] = scene.data["settings"]["parametric"]["plan"][
            "coverage"
        ]
        metrics["bankGreen"] = net["metrics"].get("bankGreen")
        metrics["sparseCells"] = [
            [round((i + 0.5) * 100 / 6), round((3.5 - j) * 25)]
            for j, row in enumerate(np.array_split(footprint, 4))
            for i, cell in enumerate(np.array_split(row, 6))
            if cell.mean() < metrics["densityTarget"] * 0.62
        ]
    if views is not None:
        views.update(plan=a, perspective=b, reverse=reverse)
    frames = {"plan": png(a), "perspective": png(b), "reverse": png(reverse)}
    return dict(
        metrics, hashes={key: digest(data) for key, data in frames.items()}
    ), frames


def loss(p, m):
    # Preserve explicit landmarks even if covering them would raise occupancy.
    return round(
        abs(m["coverage"] - p["coverage"])
        + 0.24 * len(m["hiddenLandmarks"])
        + 0.32 * max(0, 0.88 - m.get("minVisibility", 1))
        + 0.24
        * max(0, 0.88 - (m.get("bankGreen") if m.get("bankGreen") is not None else 1))
        + 0.006 * m["emptyTiles"]
        + max(0, (0.085 if p["night"] else 0.0) - m["facadeLight"])
        + 0.28 * max(0, 0.14 - m["luminanceStd"])
        + 0.32 * max(0, m["brightShare"] - 0.16)
        + 0.35 * max(0, m["facadeLight"] - 0.25)
        + 0.004 * max(0, min(14, m["buildings"]) - m["visibleForms"])
        + 0.08 * max(0, 0.27 - m["skylineVariation"]),
        5,
    )
