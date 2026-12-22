"""District-1. Constrained infill in local ENU metres, angles in radians."""

import math
import re

import numpy as np
import shapely as sh
from shapely.affinity import rotate

from . import layout


def requested(text, p):
    if re.search(r"低密|稀疏|不要高密|低层小镇|low.density|sparse", text, re.I):
        return False
    return bool(
        re.search(
            r"高密|密集|紧凑|繁华|大都市|复杂立交|都市核心|都市中心|dense|compact|metropolis",
            text,
            re.I,
        )
        or p["coverage"] >= 0.38
    )


def cuts(a, b, pitch, rng):
    n = max(1, round((b - a) / pitch))
    lengths = rng.uniform(0.7, 1.3, n).cumsum()
    return np.r_[a, a + lengths * ((b - a) / lengths[-1])]


def inscribe(area):
    """Find an interior rectangle and grow its four edges independently."""
    left, bottom, right, top = area.bounds
    w, d = right - left, top - bottom
    if min(w, d) < 8 or area.area < 80:
        return None
    sh.prepare(area)
    if area.covers(sh.box(*area.bounds)):
        return area.bounds
    factors = np.array(
        [
            (u, v)
            for u in (1, 0.88, 0.72, 0.54, 0.38)
            for v in (1, 0.88, 0.72, 0.54, 0.38)
            if min(w * u, d * v) >= 8
        ]
    )
    u, v = factors.T
    dx, dy = (w * u)[:, None], (d * v)[:, None]
    x = left + (w - dx) * np.tile([0.005, 0.5, 0.995], 3)
    y = bottom + (d - dy) * np.repeat([0.005, 0.5, 0.995], 3)
    candidates = sh.box(x, y, x + dx, y + dy)
    scores = sh.covers(area, candidates) * dx * dy
    if not scores.any():
        return None
    bounds = np.array(candidates.ravel()[scores.argmax()].bounds)
    for i, lim in enumerate(area.bounds):
        if abs(bounds[i] - lim) < 0.12:
            continue
        trials = np.tile(bounds, (10, 1))
        trials[:, i] = np.linspace(lim, bounds[i], 10)
        ok = sh.covers(area, sh.box(*trials.T))
        bounds = trials[ok.argmax()]
    return bounds


def parcel(poly, pitch, rng, phase):
    # The main frontage follows an actual block edge. Alternate strip directions
    # and stagger cross-streets so that grid seams do not span an entire district.
    frame = np.array(poly.minimum_rotated_rectangle.exterior.coords)
    edges = np.diff(frame, axis=0)
    vec = edges[np.linalg.norm(edges, axis=1).argmax()]
    yaw = math.atan2(vec[1], vec[0]) % math.pi
    if (phase + rng.integers(2)) % 2:
        yaw += math.pi / 2
    local = rotate(poly, -yaw, origin=(0, 0), use_radians=True)
    a, b, c, d = local.bounds
    rows = cuts(b, d, pitch * rng.uniform(0.78, 1.19), rng)
    co, si = math.cos(yaw), math.sin(yaw)
    for y0, y1 in zip(rows, rows[1:]):
        band = local.intersection(sh.box(a - 1, y0, c + 1, y1))
        for part in sh.get_parts(band):
            if part.area < 85:
                continue
            l, _, r, _ = part.bounds
            xs = cuts(l, r, pitch * rng.uniform(0.77, 1.21), rng)
            for x0, x1 in zip(xs, xs[1:]):
                cell = part.intersection(sh.box(x0, y0 - 1, x1, y1 + 1))
                rect = inscribe(cell) if cell.area >= 85 else None
                if rect is not None:
                    x, y, u, v = rect
                    cx, cy = (x + u) / 2, (y + v) / 2
                    yield (cx * co - cy * si, cx * si + cy * co, u - x, v - y, yaw)


def divide(usable, p, ds, seed, fine):
    rng = np.random.default_rng(seed)
    w, d = p["size"][:2]
    budget = 358
    pitch = max(15, math.sqrt(usable.area / 290))
    candidates = []
    for poly in sh.get_parts(usable):
        if poly.area < 85:
            continue
        index = layout.nearest(ds, *poly.centroid.coords[0], p)
        span = (
            max(pitch * 0.82, min(pitch * 1.42, p["lotM"] * ds[index]["plot"])) * fine
        )
        # Test alternative frontage rhythms against the real, curved boundary.
        options = [list(parcel(poly, span, rng, k)) for k in range(3)]
        candidates.extend(
            max(options, key=lambda rows: sum((x[2] - 1) * (x[3] - 1) for x in rows))
        )

    def place(row):
        x, y, u, v, angle = map(float, row)
        return (x, y, u, v, layout.nearest(ds, x, y, p)), angle

    return [
        place(c) for c in sorted(candidates, key=lambda row: -row[2] * row[3])[:budget]
    ]


def viewshed(x, y, z, width, depth, height, fixed, surface, size, strength):
    """Protect the lower part of the two actual sightlines while retaining street walls."""
    radius = math.hypot(width, depth) / 2
    for a, cx, cy, _ in fixed:
        if a["type"] != "building":
            continue
        u, v, h = a["size"]
        base = float(surface(cx, cy))
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy)
        if dist < h * 1.3:
            height = min(height, base + h * (0.49 + 0.36 * dist / h) - z)
        for ex, ey, ez in ((0.38, -1, 0.41), (-0.81, -1, 0.72)):
            run = math.hypot(ex, ey)
            if ex < 0:
                scale = math.dist((0, 0, 0), size) * 1.38 / math.hypot(ex, ey, ez)
                ex, ey, ez = (
                    q * scale + s / 2 - o
                    for q, s, o in zip((ex, ey, ez), size, (cx, cy, base))
                )
                run = math.hypot(ex, ey)
            along = (dx * ex + dy * ey) / run
            across = abs(dx * ey - dy * ex) / run
            if along < 0 and across < radius + u * 1.2 and dist < h * 1.6:
                height = min(height, base + h * (0.64 - 0.24 * strength) - z)
            if along > 0 and across < radius + math.hypot(u, v) * 0.5 + 2:
                height = min(
                    height,
                    base
                    + h * (0.24 - 0.17 * strength)
                    + max(0, along - radius) * ez / run
                    - z,
                )
    return max(4, height)


def fill(p, lots):
    area = sum(dx * dy for _, _, dx, dy, _ in lots)
    return min(
        1.025,
        max(
            0.70,
            math.sqrt(p["size"][0] * p["size"][1] * p["coverage"] / max(1, area))
            * 1.075,
        ),
    )


def revise(run, source, text, stats, adjust, quality, step, lots):
    """Apply Q's urban strategy on the winning topology or a new D proposal."""
    from wb.common import Invalid

    from . import relief

    p = source["plan"]
    t = source["relief"]["terrain"]
    short = p["coverage"] - stats["coverage"]
    action = quality.get("urban", {})
    pitch = action.get("pitch", 0.87 if short > 0.02 else 1.1)
    bank = action.get("park", 15)
    adjust.update(
        sight=max(
            action.get("clearance", 0.72),
            0.97 if stats.get("minVisibility", 1) < 0.82 else 0.0,
        )
    )
    try:
        raw = relief.solve(p, t, source["roads"], text, park=bank)
        net, graph, fixed, plots = relief.allot(
            p, source["districts"], raw, phase=source["seed"] + step, fine=pitch
        )
    except Invalid as exc:
        run.log("allocation_retained", reason=str(exc)[:180])
        adjust["districtFill"] = fill(p, lots)
        return None
    # Saturation-aware compensation. Recompute capacity after B/D edits.
    correction = min(1.11, max(0.95, 1 + short * 0.86))
    adjust["districtFill"] = min(
        1.09, fill(p, plots) * correction * min(1.075, max(0.96, adjust["fill"]))
    )
    run.log(
        "reparcel",
        step=step,
        division=net["division"],
        sight=adjust["sight"],
        parkM=net["parkM"],
        previousCoverage=stats["coverage"],
    )
    return dict(source, relief=net, graph=graph), fixed, plots, net["blocks"]
