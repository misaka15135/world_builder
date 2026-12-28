"""MapChambers-1. Inspect native MapBuildings-1 solids before hollowing.

Bounds are local ENU metres with full instance scale applied, before retaining
the wall skin. Only the upright, connected main building is measured. The
frontage points along local -Y. No claim is made about a street-level path.
"""

import re
from functools import lru_cache

import numpy as np
import orjson

from wb.common import require
from wb.scene import matrix, solids

# A market stall is open-sided. A mine headframe is not an occupied building.
_USES = {
    "tower": "办公楼",
    "neonTower": "办公楼",
    "apartment": "住宅公寓",
    "shop": "零售商铺",
    "neonBlock": "临街商业楼，首层商铺",
    "station": "客运站候车厅",
    "warehouse": "物流仓库",
    "saloon": "西部酒馆",
    "barn": "农场谷仓仓库",
    "cabin": "木屋住宅",
    "guildHouse": "传统街屋住宅",
    "guildShop": "首层商铺，楼上住宅",
    "guildHall": "手工业工坊与库房",
    "croft": "农舍住宅",
    "terraceHouse": "平顶砌体街屋住宅",
    "eaveHouse": "深檐木构街屋住宅",
}

# MapBuildings-1 placement limits for new parcels. These are scale ratios,
# not replacement measurements for old WIR objects. The two shallowest
# double-storey buildings need enough run for the stair at the tallest pitch.
_SCALE = {
    "tower": (0.79, 0.89, 1.25),
    "neonTower": (0.79, 0.89, 1.25),
    "apartment": (0.82, 0.96, 1.22),
    "shop": (0.87, 0.96, 1.16),
    "neonBlock": (0.87, 0.95, 1.18),
    "station": (0.75, 0.94, 1.18),
    "warehouse": (0.75, 0.94, 1.18),
    "saloon": (1.0, 1.0, 1.10),
    "barn": (0.80, 0.93, 1.18),
    "cabin": (1.04, 1.06, 1.16),
    "guildHouse": (1.00, 0.96, 1.08),
    "guildShop": (0.94, 0.96, 1.08),
    "guildHall": (0.90, 0.96, 1.08),
    "croft": (0.94, 0.96, 1.08),
    "terraceHouse": (0.94, 0.96, 1.08),
    "eaveHouse": (0.94, 0.96, 1.08),
}


def construction_scale(kind, variant, scale, height):
    """Fit a new parcel before footprint, setback and collision tests."""
    if kind not in _SCALE:
        return scale, height
    xy, low, high = _SCALE[kind]
    if kind == "shop" and variant == 1:
        xy, high = 1.0, 1.09
    actual = max(xy, scale)
    return actual, max(low, min(high, scale * height)) / actual


def _identity(obj, asset):
    geometry = obj.get("geometry", {})
    if asset is None or geometry.get("architecture") or geometry.get("external"):
        return None
    match = re.fullmatch(r"game\.([A-Za-z]+)_([012])", asset.tool)
    if match and match[1] in _USES and obj.get("kind") == "item_" + match[1]:
        return match[1], int(match[2])
    return None


def supports(obj, asset):
    return _identity(obj, asset) is not None


def original_use(obj, asset):
    identity = _identity(obj, asset)
    return _USES[identity[0]] if identity else ""


def _portal(kind, boxes, low):
    """Recover the threshold (or the front swing/sliding leaf) from the mesh."""
    front, z = low[1:]
    gates = []
    for lo, hi in boxes:
        w, d, h = hi - lo
        x, y, _ = (lo + hi) / 2
        if abs(lo[2] - z) > 0.13 or abs(y - front) > 0.4:
            continue
        if kind == "cabin":
            if abs(d - 0.164) < 0.001 and abs(h - 2.24) < 0.001:
                gates.append((x, w - 0.18, lo[2]))
        elif kind == "saloon":
            if abs(d - 0.186) < 0.001 and abs(h - 2.42) < 0.001:
                gates.append((x, w - 0.25, lo[2]))
        elif kind == "barn":
            if abs(d - 0.204) < 0.001 and abs(h - 3.969) < 0.001:
                gates.append((x, w - 0.45, lo[2]))
        elif abs(d - 0.49) < 0.001 and abs(h - 0.066) < 0.001 and w > 1.5:
            gates.append((x, w - 0.31, lo[2]))
    return gates


def _floor_tops(kind, lo, hi, boxes, plates):
    """Use real section dividers, facade ribbons and deck lines, not roof height."""
    base, top = lo[2], hi[2]
    if kind in ("tower", "neonTower", "shop"):
        # A podium or roof cover is not an extra occupied level.
        inside = sorted({a[2] for a, b in plates if base + 2 < a[2] < top - 2})
        return [*inside, top]
    if kind == "apartment":
        # Paired living-room ribbons repeat on the upper storeys, above the lobby.
        front = [
            a[2]
            for a, b in boxes
            if base < a[2] < top
            and abs(b[2] - a[2] - 2.27) < 0.001
            and abs(b[1] - a[1] - 0.15) < 0.001
            and a[1] < lo[1]
            and b[1] > lo[1]
        ]
        rows = sorted(set(front))
        return [*(z - (rows[0] - base) for z in rows[1:]), top]
    if kind == "saloon":
        deck = [
            b[2]
            for a, b in boxes
            if a[1] < lo[1] - 1
            and b[1] >= lo[1]
            and b[0] - a[0] > hi[0] - lo[0]
            and base + 2.6 < b[2] < top - 2.6
        ]
        if deck:
            return [max(deck), top]
    return [top]


@lru_cache(maxsize=48)
def _structure(kind, payload):
    """Decompose each immutable WIR prototype once, regardless of instance count."""
    from wb.inherited import _solid_core

    mesh = orjson.loads(payload)
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    w, d, _ = np.ptp(xyz, axis=0)
    boxes = []
    walls = []
    plates = []
    for part in solids(mesh, xyz):
        for body in part.decompose():
            lo, hi = np.reshape(body.bounding_box(), (2, 3))
            boxes.append((lo, hi))
            a, b, h = hi - lo
            # Exclude annexes, awnings, rooftop equipment, sloping gables,
            # gantries and the narrow clock stair attached to the station.
            if a < 0.51 * w or b < 0.45 * d or h < 0.05:
                continue
            # The common prism test also proves the clipped corners of each
            # tower. Thin separator plates are tested with magnified thickness.
            scale = max(1, 0.52 / h)
            prism = _solid_core(body if scale == 1 else body.scale((1, 1, scale)))
            if prism is None:
                continue
            left, right = prism
            left[2], right[2] = lo[2], hi[2]
            if h >= 2.5:
                walls.append((left, right, lo))
            elif h <= 0.65:
                plates.append((left, right))
    if not walls:
        return None
    walls.sort(key=lambda r: r[0][2])
    bottom = walls[0][0]
    if bottom[2] - xyz[:, 2].min() > 0.64:
        return None
    base = walls[0][2]
    gates = _portal(kind, boxes, base)
    # Add rooms only inside the common footprint of uninterrupted, fully
    # enclosed storeys. The support slab is left intact below the first cut.
    low, high = bottom.copy(), walls[0][1].copy()
    levels = []
    for a, b, raw in walls:
        if a[2] > high[2] + 1e-5:
            slabs = [
                (p, q)
                for p, q in plates
                if p[2] <= high[2] + 1e-5 and q[2] >= a[2] - 1e-5
            ]
            if not slabs:
                break
            p, q = max(slabs, key=lambda pair: np.prod(pair[1][:2] - pair[0][:2]))
            low[:2] = np.maximum(low[:2], p[:2])
            high[:2] = np.minimum(high[:2], q[:2])
        low[:2] = np.maximum(low[:2], a[:2])
        high[:2] = np.minimum(high[:2], b[:2])
        if min(high[:2] - low[:2]) < 3.9:
            break
        high[2] = b[2]
        for z in _floor_tops(kind, raw, b, boxes, plates):
            levels.append((low.copy(), np.r_[high[:2], z]))
    return (levels, base, gates, np.asarray(boxes)) if levels else None


def _passages(left, right, obstacles):
    spans = [(left, right)]
    for u, v in obstacles:
        spans = [
            pair
            for l, r in spans
            for pair in ((l, min(r, u - 0.015)), (max(l, v + 0.015), r))
            if pair[1] - pair[0] >= 0.90
        ]
    return [span for span in spans if span[1] - span[0] >= 0.90]


def _entry(bounds, base, gates, boxes, scale):
    """Find a clear approach through the existing doorway, avoiding porch piers."""
    lo, hi = bounds
    center = (lo[0] + hi[0]) / 2
    sx, sy, sz = scale
    front = base[1] * sy
    a, b = boxes[:, 0] * scale, boxes[:, 1] * scale
    fallback = dict(
        entrance=False,
        doorX=0.0,
        doorWidthM=0.0,
        floorM=float(lo[2]),
        entranceDepthM=0.0,
    )
    for x, w, z in sorted(gates, key=lambda g: abs(g[0] * sx - center)):
        x *= sx
        z *= sz
        left = max(lo[0] + 0.37, x - w * sx / 2)
        right = min(hi[0] - 0.37, x + w * sx / 2)
        # In front of the entrance skin, posts and planters must not be
        # sacrificed just because the innermost solid would fit a door.
        face = front - 0.58 * sy
        height = (a[:, 2] < z + 2.01) & (b[:, 2] > z + 0.105)
        obstacles = (a[:, 1] < face) & height
        spans = _passages(left, right, zip(a[obstacles, 0], b[obstacles, 0]))
        # A recessed door can be offset from the opening between porch
        # posts. Verify a 90 cm wide turning strip at the front wall.
        if not spans and right - left >= 0.90:
            side = obstacles & (b[:, 1] > front - 0.90)
            for l, r in _passages(
                lo[0] + 0.37, hi[0] - 0.37, zip(a[side, 0], b[side, 0])
            ):
                if (
                    l <= left
                    and r >= right
                    and _passages(l, r, zip(a[obstacles, 0], b[obstacles, 0]))
                ):
                    spans = [(left, right)]
                    break
        if not spans:
            continue
        l, r = max(spans, key=lambda s: s[1] - s[0])
        width = min(1.74, r - l)
        mid = min(max(x, l + width / 2), r - width / 2)
        # Only pierce the door leaf and facade trim. A projecting canopy
        # is not a deeper wall. Door head is 2.25 m above the finished slab.
        mask = (
            (a[:, 0] < mid + width / 2)
            & (b[:, 0] > mid - width / 2)
            & (a[:, 1] < front)
            & (a[:, 1] >= face)
            & (a[:, 2] < lo[2] + 2.45)
            & (b[:, 2] > lo[2] + 0.03)
        )
        edge = min(front, a[mask, 1].min(initial=front))
        return dict(
            entrance=True,
            doorX=round(float(mid - center), 6),
            doorWidthM=round(float(width), 6),
            floorM=round(float(z), 6),
            entranceDepthM=round(float(lo[1] - edge), 6),
        )
    return fallback


def _axes(data, obj):
    axes = matrix(obj["transform"])[:3, :3]
    k = obj.get("parentId")
    seen = {obj.get("id")}
    parents = {o["id"]: o for o in data["objects"]} if k else {}
    while k:
        require(k in parents and k not in seen, "地图建筑父链无效")
        seen.add(k)
        parent = parents[k]
        axes = matrix(parent["transform"])[:3, :3] @ axes
        k = parent.get("parentId")
    return axes


def measure(data, obj, asset, text="", use=None, scale=None):
    """Return measured bounds before the 14 cm lateral Retained-1 allowance."""
    identity = _identity(obj, asset)
    if not identity:
        return None
    kind, v = identity
    structure = _structure(kind, asset.data)
    if structure is None:
        return None
    levels, base, gates, boxes = structure
    orientation = {}
    if scale is None:
        axes = _axes(data, obj)
        scale = np.linalg.norm(axes, axis=0)
        basis = axes / scale
        require(
            np.allclose(basis.T @ basis, np.eye(3), atol=1e-7, rtol=0)
            and np.allclose(basis[:, 2], [0, 0, 1], atol=1e-7, rtol=0),
            "请先校正地图建筑与父组的倾斜或剪切",
        )
        orientation["frontXY"] = (-basis[:2, 1]).round(7).tolist()
    scale = np.asarray(scale, float)
    require(
        scale.shape == (3,) and np.isfinite(scale).all() and min(scale) > 0,
        "地图建筑尺度应为正数",
    )
    from wb.retrofit import levels as feasible
    from wb.retrofit import requested_levels

    demand = requested_levels(text)
    if not demand and re.search("首层|底层|ground floor", text, re.I):
        demand = 1
    options = []
    for i, raw in enumerate(levels[:16], 1):
        bounds = np.asarray(raw) * scale
        size = np.round(bounds[1] - bounds[0] - [0.28, 0.28, 0.18], 6)
        allowed = feasible(size)
        fits = use is None or np.all(np.sort(size[:2]) >= sorted(use["minM"][:2]))
        floors = min(allowed, key=lambda j: abs(j - i)) if allowed else 1
        if demand in allowed:
            floors = demand
        score = (
            demand in allowed if demand else False,
            bool(allowed),
            -abs(i - demand) if demand else 0,
            fits,
            i == floors,
            np.prod(size[:2]) * floors,
        )
        options.append((score, bounds, i, floors))
    _, bounds, n, suggested = max(options, key=lambda row: row[0])
    return dict(
        version="MapChambers-1",
        kind=kind,
        variant=v,
        use=_USES[kind],
        boundsM=bounds.round(6).tolist(),
        levels=n,
        outerLevels=len(levels),
        suggestedLevels=suggested,
        baseM=round(float(bounds[0, 2]), 6),
        **orientation,
        **_entry(bounds, base, gates, boxes, scale),
    )
