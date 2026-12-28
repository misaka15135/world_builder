"""Precinct approaches v1. Static WIR-C2 streets around one site, ENU metres.

The watercourse stays on a level bench. A summit can rise and fall along Y.
All grades are shared by the terrain mesh, the route sampler and the footings.
"""

import math

import shapely as sh

from .creative import assign


def _site(n, role, size):
    w, d = n.w, n.d
    pw, pd = size
    side = next(a["siting"] for a in n.plan["districts"] if a["role"] == role)
    raised = n.plan.get("summit") == role
    gap = n.width / 2 + min(13, 4 + 0.009 * d)
    cx = (0.28 if "west" in side else 0.72 if "east" in side else 0.5) * w
    sweep = min(24, 0.036 * w) if raised else 0
    margin = 0.14 * w + pw / 2 + gap + sweep
    cx = min(w - margin, max(margin, cx))
    # Leave a climb to the summit even when a deep principal building
    # occupies almost a quarter of the north-south extent.
    cy = max(0.6 * d, 0.51 * d + pd / 2) if raised else 0.525 * d
    if "north" in side or side == "edge":
        cy = 0.74 * d
    if "south" in side:
        cy = (0.46 if raised else 0.29) * d
    if side == "water" and not raised and n.coast:
        cy = 0.21 * d + pd / 2 + gap
    cy = max(cy, (0.21 if n.coast else 0.105) * d + pd / 2 + gap)
    front, rear = cy - pd / 2 - gap, cy + pd / 2 + gap
    if raised:
        setback = min(31, 0.049 * d, max(0, 0.927 * d - rear))
        cy += setback
        rear = min(0.935 * d, rear + setback + min(14, 0.019 * d))
    bottom = cy - pd / 2
    n.precincts[role] = (cx - pw / 2, bottom, cx + pw / 2, cy + pd / 2)
    if raised:
        start, finish = round(front + n.width / 2 + 1.2, 4), round(bottom - 2, 4)
        n.podium = round(min(6.4, (finish - start) * 0.151), 4)
        n.ramp = (cx, start, finish, min(5.5, pw * 0.073))
        lot = sh.box(*n.precincts[role])
        n.precinct_clearance = sh.union_all(
            [
                lot.buffer(min(28, 0.045 * min(w, d)), quad_segs=3).difference(
                    lot.buffer(0.02)
                ),
                sh.box(cx - 8, start, cx + 8, finish),
            ]
        )
    if n.river:
        n.river_y = (
            0.61
            if front < 0.28 * d and not raised
            else min(0.22 if raised else 0.35, front / d - 0.095)
        )
    n.water = n.hydrology()
    bank = 0 if n.water.is_empty else n.water.bounds[3] + 1.2
    if raised:
        low = max(0.08 * d, bank)
        high = front - n.width / 2 - 0.5
        if high < low + 5:
            high = front - 0.5
        if not n.water.is_empty:
            # A level bridgehead accommodates an entrance building, including
            # its foundation, before the street starts climbing the hill.
            low = max(low, min(n.water.bounds[3] + 14, high - 18))
        n.rise = round(
            min(32, max(0.036 * d, n.site["riseM"]), (high - low) * 0.163), 4
        )
        n.levels = [0, round(low, 3), round(high, 3), round(rear, 3), d]
    else:
        low = max(rear, bank)
        high = min(low + 0.19 * d, 0.97 * d)
        n.rise = round(min(n.site["riseM"], (high - low) * 0.145), 4)
        n.levels = [0, round(low, 3), round(high, 3), d]
    return cx, pw / 2 + gap + sweep, front, rear


def _subdivide(anchors, step, omit=()):
    """Split long street runs without subdividing the site or the channel."""
    result = [anchors[0]]
    for a, b in zip(anchors, anchors[1:]):
        if not any(a < x < b for x in omit):
            count = min(5, round((b - a) / step))
            result.extend(a + i * (b - a) / count for i in range(1, count))
        result.append(b)
    return result


def _wiggle(values, i):
    return min(
        values[i + 1] - values[i] if i + 1 < len(values) else math.inf,
        values[i] - values[i - 1] if i else math.inf,
        130,
    )


def district(n, role, size):
    """Connect the main entrance to the network before allocating other sites."""
    w, d = n.w, n.d
    cx, offset, front, rear = _site(n, role, size)
    # Open sites need longer reaches between paths than downtown districts.
    step = max((0.215 if n.campus or n.wild else 0.082) * min(w, d), n.spec["blockM"])
    south = (0.196 if n.coast else 0.069) * d
    north = 0.933 * d
    rows = [front, rear]
    for v in (south, north):
        if min(abs(k - v) for k in rows) > 0.055 * d:
            rows.append(v)
    river = n.river_y * d if n.river else -1
    if n.river:
        for v in (river - 0.09 * d, river + 0.09 * d):
            if min(abs(k - v) for k in rows) > 0.056 * d:
                rows.append(v)
    natural = n.historic or n.campus or n.wild or bool(n.podium)
    if natural and n.river:
        approach = max((y for y in rows if river < y < front), default=front)
        if front - approach > max(64, 0.93 * step):
            # A cross street halfway up the hill gives the lower town a
            # frontage of its own rather than clustering at the summit gate.
            rows.append((front + approach) * 0.5)
    ys = _subdivide(sorted(rows), step, [river, (front + rear) / 2])
    xs = _subdivide(
        [0.069 * w, cx - offset, cx, cx + offset, 0.931 * w], step, [cx - 1, cx + 1]
    )
    mx, gate = xs.index(cx), ys.index(front)
    nx, ny = len(xs) - 1, len(ys) - 1
    n.grid = nx, ny
    swing = (0.172 + 0.22 * n.site["skew"]) if natural else 0.098 * n.site["skew"]
    rng = n.rng
    inset = n.width / 2 + 1.5

    def inside(x, y):
        # Clamp road controls, not mesh vertices, so curb and grade remain
        # coherent even on narrow sites with large requested blocks.
        return min(w - inset, max(inset, x)), min(d - inset, max(inset, y))

    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            dx = _wiggle(xs, i) * swing
            dy = _wiggle(ys, j) * swing
            if abs(y - river) < 0.2 * d:
                dy = min(dy, 0.012 * d)
            # The frontage, rear and flanks enclose a level, unobstructed parcel.
            if abs(i - mx) <= 1 and y in (front, rear):
                dx = dy = 0
            u = x + dx * (0.62 * math.sin(2.3 * j + i) + rng.uniform(-0.38, 0.38))
            v = y + dy * (0.54 * math.cos(1.9 * i + j) + rng.uniform(-0.46, 0.46))
            if natural and dx:
                # Draw outer streets towards the principal axis as they
                # leave the town. A bend also shifts the uphill approach.
                reach = min(1, (abs(y / d - 0.5) * 2) ** 2)
                pull = (cx - x) * reach * (0.38 if n.layout == "fan" else 0.29)
                if n.layout == "bend":
                    pull += math.sin(y / d * math.tau) * min(0.049 * w, 25)
                u += max(-dx * 1.42, min(dx * 1.42, pull))
                if y in (front, rear) and abs(i - mx) > 1:
                    # Do not displace a flank intersection into the site.
                    u = min(u, cx - offset - 12) if i < mx else max(u, cx + offset + 12)
            u, v = inside(u, v)
            n.node((i, j), u / w, v / d)

    n.ring = [
        *((i, 0) for i in range(nx)),
        *((nx, j) for j in range(ny)),
        *((i, ny) for i in range(nx, 0, -1)),
        *((0, j) for j in range(ny, 0, -1)),
    ]
    n.ring.append(n.ring[0])
    n.shortlinks = []
    # Split a few lateral runs into T-junctions. Each fragment still reaches
    # the outer circuit or the spine, so no district loses its way out.
    cuts = set()
    if natural:
        for j in range(1, ny):
            if j not in (gate, gate + 1):
                a, b = (0, mx) if j % 2 else (mx, nx)
                if b - a >= 3:
                    cuts.add((rng.randrange(a, b), j))
    for i, j in n.nodes:
        for di, dj in ((1, 0), (0, 1)):
            a, b = (i, j), (i + di, j + dj)
            if b not in n.nodes or (dj and i == mx and j == gate) or (di and a in cuts):
                continue
            bridge = dj and ys[j] < river < ys[j + 1]
            if bridge and i not in (0, mx, nx):
                continue
            main = i in (0, mx, nx) if dj else j in (0, gate, ny)
            if natural and dj and not main and j != gate:
                shift = rng.random()
                if shift < 0.33:
                    continue
                if shift < 0.59 and abs(i - mx) > 1:
                    b = (i + (1 if i < mx else -1), j + 1)
            kind = "avenue" if main else "trail" if n.wild or n.campus else "street"
            if n.historic and not main and rng.random() < 0.36:
                kind = "alley"
            width = (
                n.width
                if main
                else min(3.15, n.width * 0.68)
                if kind == "alley"
                else round(max(3.2, n.width * rng.uniform(0.54, 0.81)), 2)
            )
            ctrl = None
            protected = j in (gate, gate + 1) and mx - 2 <= i <= mx + 1
            if natural and dj and j == gate and abs(i - mx) == 1:
                bow = min(0.39 * _wiggle(xs, i), 0.14 * (rear - front))
                ctrl = [inside(xs[i] + (i - mx) * bow, (front + rear) * 0.5)]
            elif natural and not bridge and not protected:
                x, y = n.nodes[a]
                u, v = n.nodes[b]
                bend = (
                    rng.choice((-1, 1))
                    * rng.uniform(0.12, 0.34)
                    * (0.44 + 0.56 * n.spec["turn"])
                )
                span = min(_wiggle(xs, i), _wiggle(ys, j))
                b_y = (y + v) * 0.5 + di * span * bend
                if n.river:
                    b_y = (
                        max(b_y, river + 0.077 * d)
                        if y > river
                        else min(b_y, river - 0.077 * d)
                    )
                ctrl = [inside((x + u) * 0.5 - dj * span * bend, b_y)]
            n.connect(a, b, width, kind, ctrl)

    for i in (0, nx - 1):
        for j in range(ny):
            if ys[j] < river < ys[j + 1] or j == gate:
                continue
            a, b = (i, j), (i + 1, j + 1)
            if i:
                a, b = (i + 1, j), (i, j + 1)
            if any(k == b for k, e in n.graph[a]):
                continue
            n.shortlinks.append((a, b))
    for a, b in n.shortlinks[::2]:
        n.connect(a, b, min(4.2, n.width * 0.72), "trail" if n.wild else "alley")
    n.shortlinks = n.shortlinks[::2]
    n.shortcut = list(n.shortlinks[0])
    start = nx if n.mirror else 0
    n.express = (
        n.path((start, 0), (mx, 0), False) + n.path((mx, 0), (mx, gate), False)[1:]
    )
    assign(n, n.nodes, {role: (mx, gate)})
    if n.plan["viaduct"]:
        n.viaduct(ny, gate)
