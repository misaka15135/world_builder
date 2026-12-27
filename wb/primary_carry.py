"""Carry-1. Detect support cuts in WIR-C2 room units and remeasure the kept pieces.

All plan coordinates are world ENU metres. Deltas stored in recipes are local metres.
No semantic keys or furnishing types are assumed. Reject ambiguous cuts.
"""

import numpy as np
from shapely import MultiPoint, Polygon, union_all

from .common import require, vector
from .components import within
from .scene import points, table, world

EPS = 1e-6


def bounds(mesh, xyz, path):
    indices = np.asarray(mesh["indices"])
    result = {}
    for p, (i, n) in mesh["components"]["spans"].items():
        if within(p, path):
            a = xyz[indices[i : i + n]]
            result[p] = np.array([a.min(0), a.max(0)])
    return result


def clusters(items):
    """Transfer touching or stacked pieces together, never split a contact."""
    todo = set(items)
    groups = []
    while todo:
        group = [min(todo)]
        todo.remove(group[0])
        for p in group:
            a, b = items[p]
            for other in sorted(todo):
                x, y = items[other]
                if np.all(x <= b + 0.002) and np.all(a <= y + 0.002):
                    group.append(other)
                    todo.remove(other)
        groups.append(group)
    return groups


def under_shelf(boxes, z, names):
    """After removing a shelf, only islands resting entirely above it are movable."""
    loose = {}
    taken = set()
    for shelf, (x, y) in sorted(boxes.items()):
        if y[2] >= z - EPS or min((y - x)[:2]) < 0.16 or y[2] - x[2] > 0.16:
            continue
        for packet in clusters({p: v for p, v in boxes.items() if p != shelf}):
            if taken.intersection(packet):
                continue
            a = np.min([boxes[p][0] for p in packet], axis=0)
            b = np.max([boxes[p][1] for p in packet], axis=0)
            if b[2] >= z - EPS or abs(y[2] - a[2]) > EPS:
                continue
            if np.all(x[:2] <= a[:2]) and np.all(y[:2] >= b[:2]):
                key = min(packet, key=lambda p: boxes[p][0, 2])
                loose["s" + str(len(loose) + 1)] = dict(
                    path=key,
                    paths=packet,
                    name=" + ".join(names[p]["name"] for p in packet[:5]),
                    sizeM=(b - a).tolist(),
                    center=((a + b) / 2).tolist(),
                )
                taken.update(packet)
    return loose


def detect(mesh, xyz, row):
    """A broad interior support must have a clear horizontal separation plane."""
    path = row["path"]
    if not path:
        return
    boxes = bounds(mesh, xyz, path)
    for peer in row.get("floorPeers", []):
        boxes.pop(peer)
    if not (2 <= len(boxes) <= 180):
        return
    low, high = np.asarray(row["boundsM"])
    names = table(mesh["components"]["nodes"])
    for plate, (a, b) in sorted(boxes.items(), key=lambda kv: -kv[1][1, 2]):
        z = b[2]
        if (
            np.any((b - a)[:2] < (high - low)[:2] * 0.70)
            or b[2] - a[2] > 0.18
            or z - low[2] < 0.25
            or high[2] - z < 0.003
        ):
            continue
        if any(x[2] < z - EPS and y[2] > z + EPS for x, y in boxes.values()):
            continue
        upper = {k: v for k, v in boxes.items() if v[0, 2] >= z - EPS}
        if not upper or len(upper) > 90:
            continue
        packets = {}
        for i, g in enumerate(clusters(upper)):
            lo = np.min([boxes[k][0] for k in g], axis=0)
            hi = np.max([boxes[k][1] for k in g], axis=0)
            if (
                abs(lo[2] - z) > EPS
                or np.any(lo[:2] < a[:2] - EPS)
                or np.any(hi[:2] > b[:2] + EPS)
            ):
                break
            packets["g" + str(i + 1)] = dict(
                paths=g,
                parts=len(g),
                names=list(
                    dict.fromkeys(
                        names[k]["name"].rstrip("0123456789 ").strip() for k in g
                    )
                )[:7],
                relativeXY_M=(np.stack([lo[:2], hi[:2]]) - (low[:2] + high[:2]) / 2)
                .round(5)
                .tolist(),
            )
        else:
            extra = under_shelf(boxes, z, names)
            if len(packets) > 14 or len(extra) > 10:
                return
            row["originalBoundsM"] = row["boundsM"]
            row["boundsM"] = [low.tolist(), [float(high[0]), float(high[1]), float(z)]]
            row["sizeM"] = (np.asarray(row["boundsM"])[1] - low).round(6).tolist()
            preserved = set(upper) | {p for v in extra.values() for p in v["paths"]}
            row["transfer"] = dict(
                plate=plate,
                topM=float(z),
                groups=packets,
                loose=extra,
                removed=list(
                    dict.fromkeys(
                        names[p]["name"].rstrip("0123456789 ").strip()
                        for p in boxes
                        if p not in preserved
                    )
                )[:28],
            )
            return


def brief(row):
    info = row.get("transfer")
    if not info:
        return None
    return dict(
        topM=info["topM"],
        removed=info["removed"],
        loose={
            k: dict(name=v["name"], sizeM=np.round(v["sizeM"], 5).tolist())
            for k, v in info["loose"].items()
        },
        groups={
            k: {f: v for f, v in g.items() if f != "paths"}
            for k, g in info["groups"].items()
        },
    )


def offsets(value, row, order, stacks=()):
    """Validate only E's explicit deltas. Unspecified packets remain in place."""
    info = row.get("transfer", {})
    groups = info.get("groups", {})
    require(
        isinstance(order, dict) and order.keys() <= groups.keys(), "重排需用现存组号"
    )
    require(isinstance(stacks, (list, tuple)) and len(stacks) <= 10, "重排层组格式错误")
    if not groups:
        require(not stacks, "没有可迁移下层件")
        return {}, []
    basis = world(value.data)[row["owner"]][:3, :3]
    moves = {}
    boxes = {}
    for k, g in groups.items():
        xy = order.get(k, [0, 0])
        require(vector(xy, 2), "每组偏移需两个世界米数")
        box = np.asarray(g["relativeXY_M"]) + xy
        half = np.asarray(row["sizeM"][:2]) / 2
        require(
            np.all(box[0] >= -half - 1e-5) and np.all(box[1] <= half + 1e-5),
            k + " 超出新台面边界 " + str(box.round(3).tolist()),
        )
        for prev, other in boxes.items():
            if np.all(box[0] < other[1] - EPS) and np.all(other[0] < box[1] - EPS):
                # Non-convex envelopes may already interlock. Only unchanged relative poses are exempt.
                require(
                    np.allclose(xy, order.get(prev, [0, 0]), rtol=0, atol=EPS),
                    k + " 与 " + prev + " 重排包络交叠",
                )
        boxes[k] = box
        delta = np.linalg.solve(basis, [*xy, 0]).tolist()
        moves.update({p: delta for p in g["paths"]})
    loose = info["loose"]
    chains = []
    if len(stacks) == 1 and isinstance(stacks[0], dict) and "tierM" in stacks[0]:
        layer = stacks[0]
        delta = layer.get("deltaM")
        require(
            vector(delta, 2)
            and list(loose) == layer.get("ids")
            and vector([layer["tierM"]], 1),
            "整层迁移参数不完整",
        )
        for item in loose.values():
            dz = layer["tierM"] - item["center"][2] + item["sizeM"][2] / 2
            move = np.linalg.solve(basis, [*delta, dz]).tolist()
            moves.update({p: move for p in item["paths"]})
        return moves, chains
    for pack in stacks:
        require(
            isinstance(pack, dict)
            and vector(pack.get("xyM"), 2)
            and isinstance(pack.get("ids"), list)
            and pack["ids"],
            "层组需要 ids 和相对中心 xyM",
        )
        xy = np.array(pack["xyM"])
        z = info["topM"]
        chain = []
        previous = None
        for k in pack["ids"]:
            require(
                isinstance(k, str) and k in loose and loose[k]["path"] not in moves,
                "重复或未知下层物件",
            )
            item = loose[k]
            size = np.asarray(item["sizeM"])
            box = np.array([xy - size[:2] / 2, xy + size[:2] / 2])
            require(
                np.all(box[0] >= -half - EPS) and np.all(box[1] <= half + EPS),
                k + " 的新位置越界",
            )
            if not chain:
                for prev, other in boxes.items():
                    require(
                        not (
                            np.all(box[0] < other[1] - EPS)
                            and np.all(other[0] < box[1] - EPS)
                        ),
                        k + " 新位置与 " + prev + " 重叠",
                    )
                boxes[k] = box
            else:
                require(np.all(size[:2] <= previous[:2] + EPS), "叠放上层比下层宽")
            center = np.mean(row["boundsM"], axis=0)[:2]
            dest = np.array([*(center + xy), z + size[2] / 2])
            move = np.linalg.solve(basis, dest - item["center"]).tolist()
            paths = item.get("paths", [item["path"]])
            require(len(paths) == 1 or len(pack["ids"]) == 1, "组合件须独立放置")
            moves.update({p: move for p in paths})
            previous = size
            chain.append(item["path"])
            z += size[2]
        chains.append(chain)
    missing = [k for k, v in loose.items() if v["path"] not in moves]
    require(
        not missing,
        "不可丢失下层独立件，需用 stacks 指定新台面相对中心和从下到上编号 "
        + str(missing),
    )
    return moves, chains


def translated(src, positions, moves):
    indices = np.asarray(src["indices"])
    out = positions.copy()
    seen = set()
    for p, (i, n) in src["components"]["spans"].items():
        if p in moves:
            ix = np.unique(indices[i : i + n])
            require(seen.isdisjoint(ix), "附属件共享顶点，无法单独移动")
            out[ix] += moves[p]
            seen.update(ix)
    for p, (i, n) in src["components"]["spans"].items():
        if p not in moves:
            require(seen.isdisjoint(indices[i : i + n]), "存在跨对象共享顶点")
    return out


def surface(positions, faces, top):
    tri = positions[faces]
    a, b, c = tri.transpose(1, 0, 2)
    mask = (np.abs(tri[:, :, 2] - top).max(axis=1) < EPS) & (
        np.cross(b - a, c - a)[:, 2] > 1e-12
    )
    return union_all([Polygon(t[:, :2]) for t in tri[mask]])


def preview(model):
    xyz = np.vstack([p[0] for p in model.parts])
    low, high = xyz.min(0), xyz.max(0)
    patch = union_all([surface(p, f, high[2]) for p, f, *_ in model.parts])
    return dict(
        coverage=round(float(patch.area / np.prod((high - low)[:2])), 3),
        topBoundsM=[]
        if patch.is_empty
        else (np.array(patch.bounds).reshape(2, 2) - (high + low)[:2] / 2)
        .round(4)
        .tolist(),
    )


def intervals(half, radius, occupied):
    """Unranked XY centre ranges from a rectangle difference, with 4 mm edge allowance."""
    from shapely import box

    remain = np.array(half) - radius - 0.004
    if np.any(remain <= 0):
        return []
    area = box(*(-remain), *remain)
    for low, high in occupied:
        area = area.difference(box(*(low - radius - 0.004), *(high + radius + 0.004)))
    if area.is_empty:
        return []
    from shapely import get_coordinates

    xs = sorted(set(get_coordinates(area)[:, 0]))
    rows = []
    for a, b in zip(xs, xs[1:]):
        if b - a < 0.001:
            continue
        strip = area.intersection(box(a + 1e-6, -remain[1], b - 1e-6, remain[1]))
        for sub in getattr(strip, "geoms", [strip]):
            if sub.area < 1e-6:
                continue
            x, y, u, v = sub.bounds
            if not sub.buffer(EPS).covers(box(x, y, u, v)):
                continue
            rows.append(np.array([[x, y], [u, v]]).round(5).tolist())
    return sorted(rows)


def regions(row, shifts, stacks):
    """Expose free ranges only. The agent chooses the contents, sequence and centre."""
    t = row["transfer"]
    require(
        isinstance(shifts, dict) and shifts.keys() <= t["groups"].keys(), "需要有效组号"
    )
    blocks = []
    for k, g in t["groups"].items():
        d = shifts.get(k, [0, 0])
        require(vector(d, 2), "需要世界 XY 位移米")
        blocks.append(np.array(g["relativeXY_M"]) + d)
    placed = []
    for stack in stacks:
        placed.extend(stack["ids"])
        r = np.array(t["loose"][stack["ids"][0]]["sizeM"][:2]) / 2
        xy = stack["xyM"]
        blocks.append(np.array([xy - r, xy + r]))
    free = {}
    for k, item in t["loose"].items():
        if k in placed:
            continue
        spans = intervals(
            np.asarray(row["sizeM"][:2]) / 2, np.asarray(item["sizeM"][:2]) / 2, blocks
        )
        for i, span in enumerate(spans[:16]):
            free[k + "." + str(i + 1)] = dict(bottom=k, xyM=span)
    return free


def resolve_stack(order, free, loose, available):
    ids = order.get("ids")
    require(
        isinstance(ids, list)
        and ids
        and all(isinstance(k, str) and k in available for k in ids)
        and len(ids) == len(set(ids)),
        "按未放置编号给出一叠独立件",
    )
    if order.get("order") == "wideFirst":
        ids = sorted(ids, key=lambda k: -np.prod(loose[k]["sizeM"][:2]))
    require(
        all(
            np.all(np.asarray(loose[a]["sizeM"][:2]) >= loose[b]["sizeM"][:2])
            for a, b in zip(ids, ids[1:])
        ),
        "叠放上层比下层宽",
    )
    if "region" in order:
        ref = order["region"]
        require(
            isinstance(ref, str) and ref in free and free[ref]["bottom"] == ids[0],
            "需选择底件对应的实测区间",
        )
        low, high = np.array(free[ref]["xyM"])
        uv = order.get("uv")
        require(vector(uv, 2, 0, 1), "给出区间内两轴位置 uv，0 到 1")
        xy = (low + (high - low) * uv).tolist()
    else:
        xy = order.get("xyM")
        require(vector(xy, 2), "给出相对中心 xyM，或 region 与 uv")
    return dict(ids=ids, xyM=xy)


def tiers(model, row, angle):
    """Report possible real shelves for a rigid lift without ranking their usefulness."""
    info = row["transfer"]
    items = list(info["loose"].values())
    if not items:
        return {}
    low = np.min(
        [np.array(x["center"]) - np.array(x["sizeM"]) / 2 for x in items], axis=0
    )
    high = np.max(
        [np.array(x["center"]) + np.array(x["sizeM"]) / 2 for x in items], axis=0
    )
    if any(abs(x["center"][2] - 0.5 * x["sizeM"][2] - low[2]) > EPS for x in items):
        return {}
    arrays = []
    for pos, faces, *_ in model.parts:
        p = pos.copy()
        for _ in range(angle // 90):
            p[:, 0], p[:, 1] = -p[:, 1], p[:, 0].copy()
        arrays.append((p, faces))
    raw = np.vstack([p for p, f in arrays])
    start = raw.min(0)
    ratio = np.asarray(row["sizeM"]) / np.ptp(raw, axis=0)
    tri = np.vstack([((p - start) * ratio + row["boundsM"][0])[f] for p, f in arrays])
    a, b, c = tri.transpose(1, 0, 2)
    up = (np.ptp(tri[:, :, 2], axis=1) < EPS) & (np.cross(b - a, c - a)[:, 2] > 1e-12)
    out = {}
    candidates = tri[up]
    levels = np.unique(candidates[:, 0, 2].round(6))
    if len(levels) > 1024:
        return out
    for z in levels:
        if (
            z + high[2] - low[2] >= info["topM"] - EPS
            or z <= row["boundsM"][0][2] + EPS
        ):
            continue
        band = candidates[abs(candidates[:, 0, 2] - z) < EPS]
        if not len(band):
            continue
        z = band[:, :, 2].max()
        # A rectangle here is a range bound. Final trials must pass exact contact tests.
        patch = union_all([Polygon(t[:, :2]) for t in band])
        if patch.is_empty:
            continue
        x, y, u, v = patch.bounds
        lower = np.array([x, y]) - low[:2]
        upper = np.array([u, v]) - high[:2]
        if np.any(upper < lower):
            continue
        ceiling = tri[:, :, 2].min(1)
        overhead = (
            (ceiling > z + EPS)
            & (tri[:, :, 0].min(1) < u)
            & (tri[:, :, 0].max(1) > x)
            & (tri[:, :, 1].min(1) < v)
            & (tri[:, :, 1].max(1) > y)
        )
        clear = float(ceiling[overhead].min() - z) if overhead.any() else 0
        out["h" + str(len(out) + 1)] = dict(
            zM=float(z),
            heightM=round(float(high[2] - low[2]), 4),
            nearestAboveM=round(clear, 4),
            deltaRangeM=np.array([lower, upper]).round(6).tolist(),
        )
        if len(out) >= 12:
            break
    return out


def prisms(mesh, xyz):
    """Enclose each entire vertex-connected shell. No face or cavity is discarded."""
    idx = np.asarray(mesh["indices"]).reshape(-1, 3)
    require(len(idx) <= 80000, "分壳实物过大，不能证实净空")
    vertices, inverse = np.unique(xyz, axis=0, return_inverse=True)
    roots = list(range(len(vertices)))

    def find(i):
        while roots[i] != i:
            roots[i] = roots[roots[i]]
            i = roots[i]
        return i

    for a, b, c in inverse[idx]:
        k = find(a)
        for j in (b, c):
            roots[find(j)] = k
    groups = {}
    for i in np.unique(inverse[idx]):
        groups.setdefault(find(i), []).append(i)
    require(0 < len(groups) <= 96, "分壳数量超限")
    for ix in groups.values():
        lo, hi = vertices[ix].min(0), vertices[ix].max(0)
        require(np.all(hi - lo > 1e-7), "分壳存在零厚度，无法判定")
        yield lo, hi


def validate(value, owner, omission):
    """Check exact surviving paths and bottom contact hulls against the new mesh, including reopen."""
    objs = table(value.data["objects"])
    parent = objs[owner]
    child = objs[omission["instance"]]
    old = value.assets[parent["assetRef"]].mesh
    spans = old["components"]["spans"]
    remaining = {p for p in spans if within(p, omission["path"])}
    moves = omission.get("retained", {})
    require(
        isinstance(moves, dict)
        and remaining == set(moves)
        and all(vector(x) for x in moves.values()),
        "附属件路径或位移已变",
    )
    if not moves:
        require(not omission.get("floorPeers"), "同组落地件路径缺失")
        require(omission["path"] not in table(old["components"]["nodes"]), "原件重复")
        return
    loc = world(value.data)
    deck = value.assets[child["assetRef"]].mesh
    pos = points(loc[child["id"]], np.reshape(deck["positions"], (-1, 3)))
    peers = omission.get("floorPeers", [])
    require(
        isinstance(peers, list)
        and all(
            isinstance(k, str) and k in moves and moves[k] == [0, 0, 0] for k in peers
        )
        and peers == sorted(set(peers)),
        "同组落地件记录已变",
    )
    xyz = points(loc[owner], np.reshape(old["positions"], (-1, 3)))
    boxes = bounds(old, xyz, omission["path"])
    if peers:
        require(
            not any(k in peers for chain in omission.get("stacks", []) for k in chain),
            "落地件不能同时叠放",
        )
        anchors = {k: boxes.pop(k) for k in peers}
        require(
            all(
                abs(min(anchors[k][0, 2] for k in packet) - pos[:, 2].min()) <= 0.004
                for packet in clusters(anchors)
            ),
            "同组独立件失去地面接触",
        )
        if not boxes:
            require(
                not omission.get("stacks") and not omission.get("layer"), "不可凭空叠放"
            )
            return
    z = pos[:, 2].max()
    patch = surface(pos, np.reshape(deck["indices"], (-1, 3)), z)
    require(not patch.is_empty, "新件顶面没有可证实的水平支承")
    pad = patch.buffer(EPS)
    for chain in omission.get("stacks", []):
        foundation = patch
        height = z
        for k in chain:
            require(
                k in boxes and abs(boxes[k][0, 2] - height) < EPS, "叠放件无有效接触"
            )
            i, n = spans[k]
            f = np.reshape(old["indices"][i : i + n], (-1, 3))
            xyz_part = xyz[f.ravel()]
            foot = MultiPoint(
                xyz_part[abs(xyz_part[:, 2] - height) < EPS, :2]
            ).convex_hull
            require(
                foot.area > 1e-10 and foundation.buffer(EPS).covers(foot),
                "叠放件底部未完全支承 " + k.split("/")[-1],
            )
            height = boxes[k][1, 2]
            foundation = surface(xyz, f, height)
    pads = {float(z): pad}
    for packet in clusters(boxes):
        height = min(boxes[k][0, 2] for k in packet)
        if omission.get("layer") and abs(height - omission["layer"]["tierM"]) < EPS:
            if height not in pads:
                pads[height] = surface(
                    pos, np.reshape(deck["indices"], (-1, 3)), height
                ).buffer(EPS)
            support = height
        else:
            support = z
        pad = pads[support]
        require(abs(height - support) < EPS, "附属组有悬空或下沉")
        for k in packet:
            i, n = spans[k]
            p = xyz[np.asarray(old["indices"][i : i + n])]
            foot = p[abs(p[:, 2] - support) < EPS]
            if len(foot):
                hull = MultiPoint(foot[:, :2]).convex_hull
                require(
                    hull.area > 1e-10 and pad.covers(hull),
                    k.split("/")[-1]
                    + " 底部未获实面全支承，接触范围米 "
                    + str(np.round(hull.bounds, 3).tolist()),
                )
