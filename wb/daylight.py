"""Daylight-1. Apertures through retained walls, measured in local ENU metres.

The local street is -Y. The same opening drives wall CSG, jambs, translucent
panes, lighting and final line-of-sight checks. This is not a lux simulation.
"""

import math
import re
from collections import Counter

import numpy as np

SIDES = {"south": (0, -1), "north": (0, 1), "west": (1, -1), "east": (1, 1)}
GLAZING = {
    "glass",
    "green_glass",
    "warm_window",
    "daylight_glass",
    "display_glass",
    "midglass",
}
CLOSED = re.compile(
    r"(?:不(?:要|许|得)?|禁止|无需|严禁)(?:再|新增|新)?(?:开窗|开洞|开外窗|改动?门窗|打通外墙|动外墙|改动?(?:外墙|立面))|无窗|封闭外墙|不要窗|不设窗|windowless|no windows?",
    re.I,
)


def profiles(faces, size, side):
    """Project original solids onto one wall. Depth is measured outwards."""
    u, sign = SIDES[side]
    v = 1 - u
    for mat, lo, hi in faces:
        start, end = (lo[v], hi[v]) if sign > 0 else (-hi[v], -lo[v])
        start -= size[v] / 2
        end -= size[v] / 2
        if end < 0.008 or start > 4 or hi[2] < 0.6 or lo[2] > size[2]:
            continue
        yield mat, *map(float, (lo[u], hi[u], lo[2], hi[2], start, end))


def schedule(faces, room, text):
    size = room["coreM"]
    sides = []
    bays = {}
    if not CLOSED.search(text):
        for side, (u, _) in SIDES.items():
            panels = list(profiles(faces, size, side))
            if any(
                near <= 0.06
                and far < max(4, size[1 - u] * 0.45)
                and r - l >= 0.85
                and t - b >= 1.3
                for _, l, r, b, t, near, far in panels
            ):
                sides.append(side)
                bays[side] = sum(
                    1
                    for col, l, r, b, t, near, far in panels
                    if col in GLAZING
                    and r - l >= 0.75
                    and t - b >= 0.7
                    and far - near <= 0.38
                )
    return dict(
        version="Daylight-1",
        facades=sides,
        heightM=round(size[2] / room["selected"], 5),
        glazedBays=bays,
    )


def _fixtures(mesh):
    vertices = np.asarray(mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(mesh["indices"])
    boxes = []
    for key, (start, count) in mesh.get("components", {}).get("spans", {}).items():
        if key == "retained":
            continue
        pts = vertices[indices[start : start + count]]
        if len(pts):
            boxes.append((pts.min(axis=0), pts.max(axis=0)))
    if not boxes:
        return np.empty((0, 3)), np.empty((0, 3))
    return tuple(np.array(values) for values in zip(*boxes))


def _free(lo, hi, obstacles, width):
    spans = []
    for l, r in sorted(obstacles):
        if r <= lo or l >= hi:
            continue
        if l - lo >= width:
            spans.append((lo, l))
        lo = max(lo, r)
    if hi - lo >= width:
        spans.append((lo, hi))
    return spans


def _bay(lo, hi, bottom, top, *, match=False):
    usable = hi - lo
    n = max(1, min(8, round(usable / (2.8 if match else 3.35))))
    spacing = usable / n
    w = min(
        2.52 if match else 2.08, spacing - 0.14 if match and n == 1 else spacing * 0.62
    )
    if w < 0.69:
        return
    for i in range(n):
        x = lo + (i + 0.5) * spacing
        yield x - w / 2, x + w / 2, bottom, top


def _openings(faces, room, recipe, mesh):
    size = room["coreM"]
    pitch = size[2] / room["selected"]
    lower, upper = _fixtures(mesh)
    for side in room["daylight"]["facades"]:
        u, sign = SIDES[side]
        v = 1 - u
        half = size[u] / 2
        depth = size[v] / 2
        panels = list(profiles(faces, size, side))
        normal = [0, 0]
        normal[v] = sign
        # Respect the facade break and leave a margin for returns and trim.
        inside = lower[:, v] if sign < 0 else -upper[:, v]
        for i in range(room["selected"]):
            z = i * pitch
            bottom = z + max(1.08, min(1.42, pitch * 0.235))
            top = z + min(pitch - 0.44, max(2.39, min(pitch * 0.78, 3.70)))
            obstacles = []
            if not i and side == "south" and room.get("doorM"):
                door = room["doorM"]
                obstacles.append((door[0][0] - 0.29, door[1][0] + 0.29))
            # Vertical partitions, shelving, doors and stair runs. A divider
            # abutting the facade must end on an opaque pier, never on a pane.
            mask = (
                (inside < 0.65 - depth)
                & (upper[:, 2] > bottom + 0.05)
                & (lower[:, 2] < top - 0.05)
            )
            for a, b in zip(lower[mask], upper[mask]):
                obstacles.append((a[u] - 0.14, b[u] + 0.14))
            # Include the blind side of any room divider even when a narrow
            # maintenance gap separates it from the wall.
            for r in recipe.get("subdivision", {}).get("level" + str(i + 1), []):
                if "boundsM" not in r:
                    continue
                a, b, c, d = r["boundsM"]
                if u == 0 and min(abs(b - sign * depth), abs(d - sign * depth)) < 0.45:
                    obstacles.extend([(x - 0.19, x + 0.19) for x in (a, c)])
                    if "washroom" in [r.get("fixture"), *r.get("suite", ())]:
                        obstacles.append((a, c))
                if (
                    u == 1
                    and min(abs(a - sign * depth), abs(c - sign * depth)) < 0.45
                    and "washroom" in [r.get("fixture"), *r.get("suite", ())]
                ):
                    obstacles.append((b, d))
            # Do not amputate porch columns, projecting wings or outer decks.
            # A continuous wall can be deep at a setback or curved face.
            for col, l, r, b, t, near, far in panels:
                if b >= top or t <= bottom:
                    continue
                if (near > 0.60 and far > 1.05 and t - b > 1.2) or (
                    far > 1.4 and r - l < 1.0 and t - b > 1.5
                ):
                    obstacles.append((l - 0.12, r + 0.12))
            spans = _free(-half + 0.28, half - 0.28, obstacles, 1.13)
            existing = []
            for col, l, r, b, t, start, end in panels:
                if (
                    col not in GLAZING
                    or end - start > 0.38
                    or r - l < 0.83
                    or start > 1.4
                ):
                    continue
                low, high = max(bottom, b + 0.055), min(top, t - 0.055)
                if high - low < 0.79:
                    continue
                for a, c in spans:
                    existing.extend(_bay(max(a, l), min(r, c), low, high, match=True))
            picks = []
            fallback = [bay for a, c in spans for bay in _bay(a, c, bottom, top)]
            for l, r, b, t in [*existing, *fallback]:
                if len(picks) >= 8 or any(
                    x < r + 0.33 and y > l - 0.33 for x, y in picks
                ):
                    continue
                over = [
                    (near, far)
                    for _, left, right, low, high, near, far in panels
                    if left < r and right > l and low < t and high > b
                ]
                wall = max((f for n, f in over if n < 0.07), default=0)
                if not 0.026 <= wall <= max(4, depth * 0.75):
                    continue
                end = max(
                    (f for n, f in over if n <= wall + 0.54 and f < wall + 0.86),
                    default=wall,
                )
                if any(f > end + 0.001 and n < end + 0.04 for n, f in over):
                    continue
                # Window on a street or side wall. Record the clear aperture
                # before subtracting the frame and the transom.
                center = [0.0, 0.0, (b + t) / 2]
                center[u] = (l + r) / 2
                center[v] = sign * depth
                picks.append((l, r))
                yield dict(
                    level=i + 1,
                    side=side,
                    normal=normal,
                    centerM=[round(float(x), 6) for x in center],
                    sizeM=[round(float(r - l), 6), round(float(t - b), 6)],
                    depthM=round(end + 0.018, 6),
                    originalBay=(l, r, b, t) in existing,
                )


def aperture(row):
    u, sign = SIDES[row["side"]]
    a = np.asarray(row["centerM"], dtype=float)
    b = a.copy()
    w, h = row["sizeM"]
    a[u] -= w / 2
    b[u] += w / 2
    a[2] -= h / 2
    b[2] += h / 2
    a[1 - u] -= 0.065 * sign
    b[1 - u] += row["depthM"] * sign
    return np.minimum(a, b), np.maximum(a, b)


def layout(faces, room, recipe, mesh):
    return list(_openings(faces, room, recipe, mesh))[:256]


def clear_shelves(room, poses, windows):
    """Prefer a clear view at retained windows on a redesigned floor.

    Move only unanchored storage. Keep the first related pair in place and
    recheck the approach to every item in door-local coordinates.
    """
    from . import interior_design, interior_plan, room_relations, stations

    a, b, c, d = room["boundsM"]
    locked = {k for k, side in room.get("anchors", []) if side != "any"}
    rows = list(poses)
    first = {r[0]: i for i, r in reversed(list(enumerate(rows)))}
    linked = {
        first[k]
        for left, _, right, quote in room.get("relations", ())
        if quote
        for k in (left, right)
        if k in first
    }

    def bounds(row):
        return room_relations.footprint(row)[0]

    def clashes(row):
        box = bounds(row)
        for side, x, y, width in windows:
            u, sign = SIDES[side]
            v = 1 - u
            tangent, plane = (x, y)[u], (x, y)[v]
            if box[u] > tangent + width / 2 or box[u + 2] < tangent - width / 2:
                continue
            if sign * (plane - box[v + 2 if sign > 0 else v]) < 0.78:
                yield v, sign

    for i, row in enumerate(rows):
        kind = row[0]
        if kind not in interior_plan.HIGH or kind in locked or i in linked:
            continue
        obstacles = [bounds(s) for j, s in enumerate(rows) if j != i]
        directions = list(clashes(row))
        if not directions:
            continue
        # A wall-hugging bank can face straight into a table. Try a
        # staggered row beyond that table before giving up. Bound the
        # number of walking-area calculations for dense catalogues.
        offsets = [(distance, 0) for distance in (0.48, 0.74, 1.0, 1.3, 1.6)]
        offsets.extend(
            (distance, lateral)
            for distance in (0.9, 1.8, 2.6, 3.35)
            for lateral in (0.8, -0.8, 1.6, -1.6)
        )
        tangent = 1 - directions[0][0]
        for dist, lateral in offsets:
            new = list(row)
            for axis, sign in set(directions):
                new[axis + 1] -= sign * dist
            new[tangent + 1] += lateral
            l, f, r, t = rect = bounds(new)
            if l < a + 0.14 or f < b + 0.14 or r > c - 0.14 or t > d - 0.14:
                continue
            if any(clashes(new)) or not room_relations.clear(rect, obstacles):
                continue
            trial = rows.copy()
            trial[i] = new
            local = [room_relations.footprint(stations.local(room, s)) for s in trial]
            if not room_relations.clear(
                local[i][0], [((c - a) / 2 - 0.78, 0, (c - a) / 2 + 0.78, 1.55)]
            ):
                continue
            if interior_design.accessible(c - a, d - b, local):
                rows = trial
                break
    return rows


def _frames(mesh, room, recipe):
    """Line the rim of the void without encroaching on the 30 mm room margin."""
    width, depth, height = room["coreM"]
    floors = room["selected"]
    pitch = height / floors
    traditional = recipe.get("interiorStudy", {}).get("technology") == "traditional"
    wood = recipe["plan"].get("floor") in ("oak", "boards_oak", "pine", "walnut")
    cabinet, metal, plaster = (
        ("walnut", "brass", "cream")
        if traditional or wood
        else ("ink", "bronze", "limestone")
    )
    accent = "oak" if traditional or wood else "teal"
    for side, (axis, sign) in SIDES.items():
        half = (width if not axis else depth - 0.06) / 2
        plane = (depth if not axis else width) / 2

        def band(mat, l, r, b, t, offset, thick, *, axis=axis, sign=sign, plane=plane):
            if r - l < 0.002 or t - b < 0.002 or thick < 0.001:
                return
            p = [0.0, 0.0, (b + t) / 2]
            p[axis] = (l + r) / 2
            p[1 - axis] = sign * (plane - offset - thick / 2)
            sz = [thick, thick, t - b]
            sz[axis] = r - l
            mesh.box(mat, p, sz)

        for i in range(floors):
            z = i * pitch
            top = z + pitch
            cuts = []
            if not i and side == "south" and room.get("doorM"):
                lo, hi = room["doorM"]
                cuts.append((lo[0] - 0.004, hi[0] + 0.004, z, hi[2] + 0.003, None))
            for window in room["windowsM"]:
                if window["side"] != side or window["level"] != i + 1:
                    continue
                x = window["centerM"][axis]
                y = window["centerM"][2]
                w, h = window["sizeM"]
                cuts.append((x - w / 2, x + w / 2, y - h / 2, y + h / 2, window))
            # Horizontal trims, plinth, panels and cornice share the exact
            # opening interval. Sills sit above the chair rail.
            edges = [-half, *[c for cut in sorted(cuts) for c in cut[:2]], half]
            for l, r in zip(edges[::2], edges[1::2]):
                if r - l < 0.003:
                    continue
                band(plaster, l, r, z, top, 0, 0.009)
                band(cabinet, l, r, z + 0.16, z + 0.27, 0.010, 0.009)
                band(accent, l, r, z + 0.27, z + 0.87, 0.010, 0.005)
                band(metal, l, r, z + 0.875, z + 0.903, 0.010, 0.011)
                band(cabinet, l, r, z + 0.903, z + 0.949, 0.010, 0.013)
                n = min(12, max(1, round((r - l) / 1.12)))
                for j in range(n):
                    a = l + (r - l) * j / n
                    b = l + (r - l) * (j + 1) / n
                    if b - a < 0.25:
                        continue
                    band(
                        cabinet, a + 0.045, b - 0.045, z + 0.314, z + 0.82, 0.016, 0.003
                    )
                    band(accent, a + 0.08, b - 0.08, z + 0.34, z + 0.796, 0.020, 0.002)
                # Narrow pilasters and raised brass-backed uplights mark
                # substantial masonry piers, never the glass or the doorway.
                if r - l > 1.12:
                    bays = max(1, min(5, round((r - l) / 3.8)))
                    for j in range(bays):
                        x = l + (r - l) * (j + 0.5) / bays
                        band(
                            cabinet,
                            x - 0.102,
                            x + 0.102,
                            z + 0.96,
                            top - 0.20,
                            0.010,
                            0.006,
                        )
                        band(
                            metal,
                            x - 0.077,
                            x + 0.077,
                            z + 1.73,
                            z + 2.32,
                            0.017,
                            0.004,
                        )
                        band(
                            "opal",
                            x - 0.056,
                            x + 0.056,
                            z + 1.80,
                            z + 2.27,
                            0.022,
                            0.006,
                        )
            for l, r, b, t, window in cuts:
                band(plaster, l, r, t, top, 0, 0.009)
                band(cabinet, l, r, t, t + 0.082, 0.010, 0.013)
                band(metal, l, r, t + 0.085, t + 0.11, 0.010, 0.008)
                if not window:
                    for a in (l - 0.095, r):
                        band(cabinet, a, a + 0.095, z + 0.96, t, 0.010, 0.015)
                    continue
                band(plaster, l, r, z, b, 0, 0.009)
                band(cabinet, l, r, z + 0.16, z + 0.27, 0.010, 0.009)
                band(accent, l, r, z + 0.27, b - 0.105, 0.010, 0.006)
                band(cabinet, l, r, b - 0.104, b, 0.010, 0.018)
                # Keep the transparent pane and all muntins within the cut.
                # Offset numbers run from the inner surface towards the room.
                reveal = min(0.22, max(0.07, window["depthM"] - 0.024))
                jamb = 0.062
                for a in (l, r - jamb):
                    band(cabinet, a, a + jamb, b, t, -reveal, reveal + 0.016)
                l += jamb
                r -= jamb
                band(cabinet, l, r, b, b + 0.055, -reveal, reveal + 0.016)
                band(cabinet, l, r, t - 0.055, t, -reveal, reveal + 0.016)
                b += 0.055
                t -= 0.055
                band("display_glass", l, r, b, t, -0.05, 0.012)
                # A transom above eye level, and clear, human-width lights.
                if t - b > 0.95:
                    at = t - (t - b) * 0.226
                    band(cabinet, l, r, at - 0.022, at + 0.022, -0.034, 0.039)
                    band(metal, l, r, at - 0.010, at + 0.010, 0.006, 0.007)
                panes = 3 if r - l > 1.43 else 1
                for j in range(1, panes):
                    at = l + j * (r - l) / panes
                    band(cabinet, at - 0.021, at + 0.021, b, t, -0.083, 0.027)
            band(cabinet, -half, half, top - 0.196, top - 0.109, 0.010, 0.011)
            band(metal, -half, half, top - 0.106, top - 0.08, 0.010, 0.015)
            band(plaster, -half, half, top - 0.076, top - 0.011, 0.010, 0.018)


def lining(recipe, room):
    from .architecture import split_layers
    from .parametric.kit import Mesh

    mesh = Mesh()
    _frames(mesh, room, recipe)
    raw, slots = mesh.buffers()
    for j, p in enumerate(raw["parts"]):
        p["name"] = f"outer/lining_{j}_{slots[p['slot']]}"
    return [
        (*g, slots[p["slot"]])
        for g, p in zip(split_layers(raw)["outer"], raw["parts"], strict=True)
    ]


def audit(mesh, slots, windows):
    """Shoot normal rays through the finished WIR, excluding only clear glass.

    The segment begins on the room side of the reveal and ends one metre
    beyond the facade. Other map objects and sky visibility are not evaluated.
    """
    positions = np.asarray(mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(mesh["indices"])
    keep = [
        indices[p["first"] : p["first"] + p["count"]]
        for p in mesh["parts"]
        if slots[p["slot"]] not in {"display_glass", "daylight_glass"}
    ]
    triangles = positions[np.concatenate(keep)].reshape(-1, 3, 3)
    low, high = triangles.min(axis=1), triangles.max(axis=1)
    passed = Counter()
    for w in windows:
        center = np.asarray(w["centerM"])
        u, sign = SIDES[w["side"]]
        v = 1 - u
        a, b = sorted((center[v] - 0.5 * sign, center[v] + sign * (w["depthM"] + 1.0)))
        nearby = (low[:, v] < b) & (high[:, v] > a)
        nearby &= (low[:, u] <= center[u] + 0.2) & (high[:, u] >= center[u] - 0.2)
        nearby &= (low[:, 2] <= center[2] + 0.2) & (high[:, 2] >= center[2] - 0.2)
        tri = triangles[nearby]
        hits = 0
        for x, z in ((0.0, 0.0), (-0.071, -0.14), (0.065, 0.11)):
            origin = center.copy()
            origin[u] += x
            origin[2] += z
            origin[v] = a
            q, r, s = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
            det = r[:, u] * s[:, 2] - s[:, u] * r[:, 2]
            valid = abs(det) > 1e-12
            det = np.where(valid, det, 1)
            delta = origin - q
            beta = (delta[:, u] * s[:, 2] - s[:, u] * delta[:, 2]) / det
            gamma = (delta[:, 2] * r[:, u] - delta[:, u] * r[:, 2]) / det
            d = q[:, v] + beta * r[:, v] + gamma * s[:, v]
            if not np.any(
                valid
                & (beta >= -1e-9)
                & (gamma >= -1e-9)
                & (beta + gamma <= 1.00000001)
                & (d > a)
                & (d < b)
            ):
                hits += 1
        w["clearRays"] = hits
        if hits:
            passed[str(w["level"])] += 1
    return dict(
        version="Daylight-1",
        windows=len(windows),
        clear=sum(passed.values()),
        byLevel=dict(passed),
        originalBays=sum(bool(w.get("originalBay", w.get("match"))) for w in windows),
        areaM2=round(sum(math.prod(w["sizeM"]) for w in windows), 2),
        raysPerWindow=3,
    )
