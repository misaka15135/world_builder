"""NatureViews-1. Paired opaque projections of actual LandRegions blocks, ENU metres."""

import math
from collections import Counter

import numpy as np

from . import projection, stand_design
from .common import digest, number, require
from .parametric.kit import surface

WIDTH = 320


def stations(layers, stream):
    """Survey occupied cells and trails in the built draft, including actual trail knots."""
    rows = []
    n = next(
        (m.stand_size for m in layers.values() if getattr(m, "stand_trees", {})), None
    )
    if n is None:
        return rows
    for path, layer in layers.items():
        if path == "water":
            blocks = layer.blocks["water"]
            step = max(1, len(blocks) // 8)
            for v, _, _ in blocks[::step]:
                top = v[v[:, 2] > 0]
                point = top[np.argmin(np.linalg.norm(top - top.mean(axis=0), axis=1))]
                rows.append([len(rows), path, *point.tolist(), 0, 1, 0, 0, 0])
            continue
        cells = getattr(layer, "stand_cells", {})
        trails = getattr(layer, "trail_stations", {})
        counts = Counter(
            tuple(map(int, k.split(".")[:2])) for k in getattr(layer, "stand_trees", {})
        )
        subset = {k: pts for k, pts in cells.items() if k in counts} | trails
        samples = stand_design.survey(
            [(0, 0, pts, k) for k, pts in subset.items()],
            trails,
            n,
            stream,
        )
        keys = {tuple(round(x, 2) for x in pts[4][:2]): k for k, pts in subset.items()}
        for _, x, y, z, relief, bank, trail in samples:
            i, j = keys[x, y]
            edge = bool(cells) and any(
                k not in cells and k not in trails
                for k in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1))
            )
            rows.append(
                [len(rows), path, x, y, z, relief, bank, trail, int(edge), counts[i, j]]
            )
    return rows


def framing(request, atlas, layers, size):
    ids = [request[k] for k in ("focus", "eye", "aim")]
    require(all(type(k) is int and 0 <= k < len(atlas) for k in ids), "请使用有效站号")
    focus, eye, aim = (atlas[k] for k in ids)
    span = request["spanM"]
    require(
        focus[-1] and number(span, 12, 180), "焦点须有可移乔木，俯视宽度 12 至 180 米"
    )
    require(
        eye[1] != "water" and math.dist(eye[2:4], aim[2:4]) > 2,
        "人视须从陆地看向另一站",
    )
    x, y = focus[2:4]

    def inside(pt):
        return abs(pt[0] - x) <= span / 2 and abs(pt[1] - y) <= 0.3 * span

    layer = layers[focus[1]]
    trees = layer.stand_trees
    order = sorted(trees, key=lambda k: math.dist(trees[k].root[:2], (x, y)))
    visible = [k for k in order if inside(trees[k].root)]
    local = {k: trees[k] for k in visible[:32]}
    require(local, "视野内无可移植树木，请换焦点或扩大视野")
    centers = sorted(
        (pts[4] for pts in layer.stand_cells.values() if inside(pts[4])),
        key=lambda p: math.dist(p[:2], (x, y)),
    )
    cameras = dict(
        plan=dict(eye=[x, y, size[2] + 40], aim=[x, y, 0], span=span),
        person=dict(
            eye=[*eye[2:4], eye[4] + 1.65],
            aim=[*aim[2:4], aim[4] + (0 if aim[1] == "water" else 1.15)],
            hfov=78,
        ),
    )
    return focus[1], cameras, local, np.round(centers[:32], 2).tolist(), inside


def meshes(layers, path, local, *, labels=None):
    """Separate addressable tree IDs while keeping every other triangle as an occluder."""
    refs = {ref: key for key, tree in local.items() for ref in tree.blocks}
    parts = {}
    for name, layer in layers.items():
        for color, blocks in layer.blocks.items():
            for i, (v, f, _) in enumerate(blocks):
                key = refs.get((color, i), path) if name == path else name
                if labels:
                    key = labels.get((name, color, i), key)
                parts.setdefault((key, color), []).append(v[f])
    for (key, color), blocks in parts.items():
        tri = np.concatenate(blocks)
        yield key, tri, projection.shade(tri, np.array(surface(color)["baseColor"][:3]))


def sight(items, camera, names, visible, width=WIDTH):
    """Project only the named tree with the same sensor, without moving the camera."""
    tree = [item for item in items if item[0] in names]
    require(tree, "目标树缺少实物网格")
    eye = np.asarray(camera["eye"])
    direction = np.subtract(camera["aim"], eye)
    if all(np.max((tri - eye) @ direction) <= 0 for _, tri, _ in tree):
        isolated, status = 0, "behind"
    else:
        _, mask = projection.raster(tree, width=width, **camera)
        isolated = int(np.count_nonzero(mask))
        status = "visible" if visible else "occluded" if isolated else "no_projection"
    return dict(status=status, visiblePx=visible, isolatedPx=isolated)


def observe(layers, path, local, cameras, capture=None, *, lines=()):
    items = list(meshes(layers, path, local))
    views = {}
    if lines:
        from .nature_path import overhead

        views["overhead"] = overhead(items, lines, layers=layers)
    for name, camera in cameras.items():
        rgb, ids = projection.raster(items, width=WIDTH, **camera)
        pixels = np.bincount(ids.ravel(), minlength=len(items) + 1)
        counts = Counter(sky=int(pixels[0]))
        for index, (key, _, _) in enumerate(items, 1):
            counts[key] += int(pixels[index])
        center = ids[ids.shape[0] // 2, WIDTH // 2]
        views[name] = dict(
            visiblePx=dict(counts),
            center=items[center - 1][0] if center else "sky",
            rgbHash=digest(rgb.tobytes()),
        )
        if name == "person":
            hidden = {}
            for key in local:
                if not counts[key]:
                    result = sight(items, camera, {key}, 0)
                    hidden[key] = [result["status"], result["isolatedPx"]]
            views[name]["hidden"] = hidden
        if capture is not None:
            capture(name, rgb)
    return views
