"""TrailReview-1. Optional fixed trail sight and overhead probes, ENU metres."""

import math
from collections import Counter

import numpy as np

from . import nature_views, projection
from .common import digest, fields, number, require

VERSION = "TrailReview-1"
BINS = 16
OFFER = """可在决策前单独申请一次步道人视复核，返回 {"inspect":{"station":另一处步道站号,"target":{"bank":岸段号},"nearM":近树半径米,"headM":实测高度米,"protect":"用户要求保护的连续原话，未指定则空串","intent":"希望核实的景观意图"}}。trailOptions.trail 和 edge 各行是 [站号,分区,x,y,z]，bank 各行是 [岸段号,中点x,y,z]。target 也可为 {"edge":陆地边缘站号} 或 null（仅测净空）。半径 1 至 30，高度 1 至 5。没有目标不要假设岸线；复核不作自动调整。"""
READ = """trailReview 按稿列出第二站复核。protection 仅为路心和邻近路面采样的上方首个实物距离，null 代表探测范围内未命中或未测，请看状态，不代表整路安全。hitOwner 标出命中分区，近冠另带树号，verge 表示不可移植的步道伴树。landscape 中 nearCrownPx 为根位平距在半径内的已登记树木的可见冠层像素，quadrantsPx 依次为左上、右上、左下、右下。未登记的植被不计入冠层统计。bank 的 visibleM 和 spansM 是目标岸段的分箱估测。不可由景观遮挡推断头部净空。决策中另交 assessment 对象，分别用 protection 和 landscape 两个字符串说明保护依据与景观取舍，无证据时写明未知。"""


def banks(layers, size):
    """Keep open edges of the main water's top surface, excluding world ends."""
    edges = Counter()
    if "water" in layers:
        for v, f, _ in layers["water"].blocks["water"]:
            for tri in v[f]:
                if tri[:, 2].min() <= 0:
                    continue
                for i in range(3):
                    a, b = tuple(tri[i - 1]), tuple(tri[i])
                    edges[tuple(sorted((a, b)))] += 1
    return [
        np.asarray([a, b])
        for (a, b), count in sorted(edges.items())
        if count == 1 and not any(a[i] == b[i] and a[i] in (0, size[i]) for i in (0, 1))
    ]


def options(layers, size, atlas, eye, *, lines=()):
    trails = [s[:5] for s in atlas if s[7] and s[0] != eye]
    if not trails and not lines:
        return {}
    return dict(
        trail=trails,
        edge=[s[:5] for s in atlas if s[8]],
        bank=[
            [i, *edge.mean(axis=0).round(3).tolist()]
            for i, edge in enumerate(banks(layers, size))
        ],
    )


def pavement(layer, station):
    """Verify the actual central walk slab, including the shifted trail knot."""
    for color in ("sand", "ochre"):
        for v, f, _ in layer.blocks.get(color, ()):
            top = np.unique(v[v[:, 2] > 0], axis=0)
            if len(top) != 9:
                continue
            match = top[np.all(np.abs(top - station) <= 0.00501, axis=1)]
            if len(match) == 1:
                tri = v[f]
                faces = tri[tri[:, :, 2].min(axis=1) > 0]
                if len(faces) == 8:
                    return np.concatenate((match, faces.mean(axis=1))).tolist()
    return []


def line_samples(line):
    from .nature_path import samples

    pts = samples(line, 9)
    return [pts.pop(4), *pts]


def setup(
    request, layers, size, atlas, eye, text, *, original=None, watch=None, lines=()
):
    use_line = isinstance(request, dict) and "segment" in request
    key = "segment" if use_line else "station"
    fields(request, key + " target nearM headM protect intent")
    k = request[key]
    line = None
    if use_line:
        require(type(k) is int and 0 <= k < len(lines), "请选择已核对铺装的段号")
        path, line = lines[k]
        samples = line_samples(line)
        xy = samples[0][:2]
        require(math.dist(xy, atlas[eye][2:4]) > 0.01, "请勿与原眼站重合")
    else:
        require(
            type(k) is int and 0 <= k < len(atlas) and atlas[k][7] and k != eye,
            "请选择不同于首次眼站的实测步道站",
        )
        path = atlas[k][1]
        xy = atlas[k][2:4]
        samples = pavement(layers[path], atlas[k][2:5])
    require(
        number(request["nearM"], 1, 30) and number(request["headM"], 1, 5),
        "请核对近树半径与净空探测高度",
    )
    require(
        isinstance(request["protect"], str)
        and request["protect"] in text
        and isinstance(request["intent"], str)
        and 0 < len(request["intent"].strip()) <= 200,
        "保护要求须摘录原话或留空，景观意图为1至200字",
    )
    target = request["target"]
    edge = None
    aim = None
    if target is not None:
        if isinstance(target, dict) and "original" in target:
            fields(target, "original")
            require(
                target["original"] is True and original is not None, "缺少原人视目标"
            )
            aim = list(original["aim"])
        elif isinstance(target, dict) and "bank" in target:
            fields(target, "bank")
            segments = banks(layers, size)
            i = target["bank"]
            require(
                type(i) is int and 0 <= i < len(segments),
                "无该主水岸段，请核对目标或传 null",
            )
            edge = segments[i].tolist()
            aim = segments[i].mean(axis=0).tolist()
        else:
            fields(target, "edge")
            i = target["edge"]
            require(
                type(i) is int and 0 <= i < len(atlas) and atlas[i][8],
                "请选择实测边缘站",
            )
            aim = [*atlas[i][2:4], atlas[i][4] + 1.15]
        require(math.dist(xy, aim[:2]) > 2, "请选距站点超过2米的目标")
    camera = None
    if samples and aim:
        camera = dict(
            eye=[*samples[0][:2], samples[0][2] + 1.65],
            aim=aim,
            hfov=original["hfov"] if original else 78,
        )
    return dict(
        version=VERSION,
        request=request,
        path=path,
        lineM=line,
        camera=camera,
        samplesM=samples,
        sizeM=size,
        bankM=edge,
        mainWater="water" in layers,
        watch=watch,
        units="ENU m, hfov deg",
        widthPx=nature_views.WIDTH,
    )


def intersections(near, a, direction, length):
    """Two-sided ray/triangle tests, with one or several origins."""
    origin, u, v = near.transpose(1, 0, 2)
    u, v = u - origin, v - origin
    cross = np.cross(direction, v)
    det = np.einsum("ij,ij->i", u, cross)
    inv = np.divide(1.0, det, out=np.zeros_like(det), where=np.abs(det) > 1e-12)
    s = a - origin
    t = np.cross(s, u)
    x = np.einsum("ij,ij->i", s, cross) * inv
    y = (t @ direction) * inv
    d = np.einsum("ij,ij->i", v, t) * inv
    valid = (
        (x >= -1e-8)
        & (y >= -1e-8)
        & (x + y <= 1 + 1e-8)
        & (d > 1e-4)
        & (d < length - 1e-4)
    )
    return d, valid


def hits(tri, starts, ends):
    """Nearest two-sided segment hit per probe. Exclude the support and target endpoints."""
    starts, ends = np.asarray(starts, float), np.asarray(ends, float)
    lo, hi = np.minimum(starts, ends), np.maximum(starts, ends)
    low, high = tri.min(axis=1), tri.max(axis=1)
    keep = (high >= lo.min(axis=0)).all(axis=1) & (low <= hi.max(axis=0)).all(axis=1)
    source = np.flatnonzero(keep)
    # Reuse contiguous coordinate arrays across the full set of trail probes.
    low, high = low[keep].T.copy(), high[keep].T.copy()
    result = []
    for a, b, p, q in zip(starts, ends, lo, hi, strict=True):
        indices = source[
            (high[0] >= p[0])
            & (low[0] <= q[0])
            & (high[1] >= p[1])
            & (low[1] <= q[1])
            & (high[2] >= p[2])
            & (low[2] <= q[2])
        ]
        near = tri[indices]
        direction = b - a
        length = np.linalg.norm(direction)
        direction /= length
        d, valid = intersections(near, a, direction, length)
        if valid.any():
            i = np.argmin(np.where(valid, d, np.inf))
            result.append((float(d[i]), int(indices[i])))
        else:
            result.append(None)
    return result


def shoreline(tri, camera, edge):
    a, b = np.asarray(edge)
    eye = np.asarray(camera["eye"], float)
    centers = a + (b - a) * ((np.arange(BINS) + 0.5) / BINS)[:, None]
    forward = np.subtract(camera["aim"], eye)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    offset = centers - eye
    half = (offset @ forward) * math.tan(math.radians(camera["hfov"] / 2))
    inside = (np.abs(offset @ right) <= half) & (
        np.abs(offset @ np.cross(right, forward)) <= half * 0.6
    )
    distances = hits(tri, [eye] * BINS, centers)
    seen = inside & np.array([d is None for d in distances])
    step = float(np.linalg.norm(b - a)) / BINS
    transitions = np.flatnonzero(np.diff(np.r_[False, seen, False]))
    return dict(
        status="sampled" if inside.any() else "outside",
        bins=BINS,
        inFrame=int(inside.sum()),
        lengthM=round(step * BINS, 3),
        visibleM=round(step * int(seen.sum()), 3) if inside.any() else None,
        spansM=(transitions.reshape(-1, 2) * step).round(3).tolist(),
    )


def measure(layers, spec, capture=None):
    from .nature_path import segments

    samples, camera = spec["samplesM"], spec["camera"]
    layer = layers.get(spec["path"])
    line = spec.get("lineM")
    if line is not None:
        line = tuple(map(tuple, line))
        valid = layer and line in segments(layer) and line_samples(line) == samples
    else:
        valid = samples and layer and pavement(layer, samples[0]) == samples
    if not valid:
        return dict(
            protection=dict(status="unverified"), landscape=dict(status="unverified")
        )
    labels = {}
    for path, layer in layers.items():
        for attr, prefix in (("stand_trees", "/"), ("verge_trees", "/verge/")):
            for key, tree in getattr(layer, attr, {}).items():
                if math.dist(tree.root[:2], samples[0][:2]) <= spec["request"]["nearM"]:
                    for color, index in tree.blocks:
                        if color not in ("bark", "walnut"):
                            labels[path, color, index] = path + prefix + key
    watch = spec.get("watch") or {}
    owner = watch.get("path")
    trees = getattr(layers.get(owner), "stand_trees", {})
    for key in watch.get("ids", []):
        if key in trees:
            for color, index in trees[key].blocks:
                labels.setdefault((owner, color, index), owner + ":" + key)
    items = list(nature_views.meshes(layers, None, {}, labels=labels))
    tri = np.concatenate([item[1] for item in items])
    limit = spec["request"]["headM"]
    detected = hits(tri, samples, np.asarray(samples) + [0, 0, limit + 0.0002])
    ends = np.cumsum([len(block) for _, block, _ in items])
    names = [key for key, _, _ in items]
    protection = dict(
        status="sampled",
        testedM=limit,
        firstHitM=[None if hit is None else round(hit[0], 4) for hit in detected],
        hitOwner=[
            None if hit is None else names[np.searchsorted(ends, hit[1], side="right")]
            for hit in detected
        ],
    )
    if line is not None:
        from .nature_clearance import scan

        protection["clearance"] = scan(
            layers, [(spec["path"], line)], limit, first=spec["request"]["segment"]
        )
    if not camera:
        return dict(protection=protection, landscape=dict(status="no_target"))
    rgb, ids = projection.raster(items, width=spec["widthPx"], **camera)
    if capture:
        capture("trail", rgb)
    near = np.array([False] + ["/" in key for key in names])[ids]
    h, w = ids.shape
    counts = Counter()
    pixels = np.bincount(ids.ravel(), minlength=len(names) + 1)
    for key, count in zip(names, pixels[1:], strict=True):
        if "/" in key and count:
            counts[key] += int(count)
    targets = {}
    for key in watch.get("ids", []):
        if key not in trees:
            targets[key] = dict(status="unverified")
            continue
        # The near-crown mask owns only leaves. Include trunk and branches once.
        aliases = {owner + ":" + key, owner + "/" + key}
        visible = sum(
            int(pixels[i]) for i, name in enumerate(names, 1) if name in aliases
        )
        targets[key] = nature_views.sight(
            items, camera, aliases, visible, spec["widthPx"]
        )
    if spec["bankM"] is None:
        bank = dict(status="no_target" if "water" in layers else "no_main_water")
    elif not any(
        np.array_equal(edge, spec["bankM"]) for edge in banks(layers, spec["sizeM"])
    ):
        bank = dict(status="unverified")
    else:
        bank = shoreline(tri, camera, spec["bankM"])
    return dict(
        protection=protection,
        landscape=dict(
            status="sampled",
            nearCrownPx=int(near.sum()),
            quadrantsPx=near.reshape(2, h // 2, 2, w // 2)
            .sum(axis=(1, 3))
            .ravel()
            .tolist(),
            trackedNearTrees=len({name for name in labels.values() if "/" in name}),
            targets=targets,
            waterVisiblePx=sum(
                int(pixels[i]) for i, name in enumerate(names, 1) if name == "water"
            )
            if "water" in layers
            else None,
            byTreePx=dict(counts),
            bank=bank,
            rgbHash=digest(rgb.tobytes()),
        ),
    )


def difference(draft, variant):
    """Compare only observations made at the same station, with known coverage."""
    a, b = draft["protection"], variant["protection"]
    protection = None
    if a["status"] == b["status"] == "sampled":
        pairs = list(zip(a["firstHitM"], b["firstHitM"], strict=True))
        protection = dict(
            newHits=sum(x is None and y is not None for x, y in pairs),
            clearedHits=sum(x is not None and y is None for x, y in pairs),
        )
    a, b = draft["landscape"], variant["landscape"]
    landscape = None
    if a["status"] == b["status"] == "sampled":
        old, new = a["bank"].get("visibleM"), b["bank"].get("visibleM")
        landscape = dict(
            nearCrownPx=b["nearCrownPx"] - a["nearCrownPx"],
            visibleM=round(new - old, 3)
            if old is not None and new is not None
            else None,
        )
    return dict(protection=protection, landscape=landscape)
