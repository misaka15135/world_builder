"""District-driven placement for arbitrary briefs. ENU metres."""

import math

import shapely as sh

from .buildings import FOOTPRINTS
from .chambers import construction_scale
from .props import SIZES
from .streetscape import AGRICULTURE, GABLED, TRADITIONAL


def _facades(f):
    """Fit occupied lots to both sides of each road before small decorations.

    The collision index reserves world-axis rectangles. Project those envelopes
    onto the street normal to keep diagonal streets buildable. A rejected parcel
    consumes only a short probe so small adjoining plots remain usable.
    """
    rng = f.rng
    kinds = {
        role: [k for k in d["objects"] if k in FOOTPRINTS and k != "market"]
        for role, d in f.zones.items()
    }
    if not any(kinds.values()):
        return
    edges = list(f.net.edges)
    rng.shuffle(edges)
    # Distribute a finite instance budget across districts even on large maps.
    edges.sort(key=lambda e: e["kind"] in ("alley", "trail"))
    count = 0
    for e in edges:
        line = e["line"]
        for side in (-1, 1):
            cursor = rng.uniform(3, 6)
            last = None
            while cursor < line.length - 4:
                if count >= 740:
                    return
                point = line.interpolate(cursor + 4)
                role = f.nearest(point.x, point.y)
                zone = f.zones[role]
                candidates = kinds[role]
                if not candidates:
                    cursor += 8
                    continue
                distance = math.dist(f.centres[role], (point.x, point.y))
                dense = zone["grouping"] in ("avenue", "rows")
                rural = (
                    bool(AGRICULTURE.intersection(zone["objects"]))
                    or "croft" in candidates
                )
                reach = min(f.w, f.d) * (0.22 if dense else 0.16)
                if distance > reach and f.plan["layout"] != "blocks":
                    cursor += 8
                    continue
                intensity = zone["intensity"] * f.factor
                probability = (0.44 if rural else 1 if dense else 0.81) * intensity
                if distance > reach:
                    probability *= 0.55 if rural or not dense else 0.84
                if rng.random() > probability:
                    cursor += rng.uniform(7, 13)
                    continue
                k = rng.choice(candidates)
                v = rng.randrange(3)
                if (k, v) == last:
                    v = (v + rng.randint(1, 2)) % 3
                scale, _ = construction_scale(k, v, rng.uniform(0.90, 1.14), 1)
                w, depth = (n * scale for n in FOOTPRINTS[k][v])
                p = line.interpolate(cursor + w / 2)
                q = line.interpolate(min(cursor + w / 2 + 0.4, line.length))
                if p.equals(q):
                    break
                angle = math.atan2(q.y - p.y, q.x - p.x)
                c, s = math.cos(angle), math.sin(angle)
                # The world-axis envelope separates on the dominant axis first.
                half = (w + depth * min(abs(s), abs(c)) / max(abs(s), abs(c))) / 2
                if cursor + half > line.length - 2:
                    break
                p = line.interpolate(cursor + half)
                pavement = (
                    rng.uniform(2.6, 4.1) if k in TRADITIONAL else rng.uniform(3.6, 6)
                )
                setback = e["width"] / 2 + depth / 2 + w * abs(c * s) + pavement
                accent = None
                if k in GABLED:
                    accent = rng.choice(
                        ("rust", "tile", "slate", "clay", "rust", "bark")
                    )
                elif k == "terraceHouse":
                    accent = rng.choice(("cream", "ash", "ivory", "limestone", "birch"))
                elif k == "eaveHouse":
                    accent = rng.choice(("slate", "ink", "slate", "pine"))
                placed = f.add(
                    k,
                    p.x - side * setback * s,
                    p.y + side * setback * c,
                    role,
                    v=v,
                    angle=angle if side > 0 else angle + math.pi,
                    scale=scale,
                    height=rng.uniform(0.95, 1.05),
                    accent=accent,
                )
                if placed:
                    last = (k, v)
                    count += 1
                    cursor += 2 * half + rng.uniform(0.6, 1.9 if dense else 4.6)
                else:
                    cursor += 3.5


def _fields(f, role):
    """Reserve adjoining field blocks before frontage infill fragments the land.

    Starting at the nearest map edge keeps outlying strips usable even when a
    road is almost parallel to the border. Perpendicular plots fit thin blocks.
    """
    x, y = f.centres[role]
    kinds = [k for k in f.zones[role]["objects"] if k in AGRICULTURE]
    extent = min(300, min(f.w, f.d) * 0.48)
    target = min(24_000, f.w * f.d * 0.065) * f.zones[role]["intensity"]
    planted = dict.fromkeys(kinds, 0.0)
    used = 0
    for scale in (1, 0.79, 0.61, 0.46):
        probes = []
        for k in kinds:
            width, depth, _ = SIZES[k]
            for turned in (False, True):
                w, d = (depth, width) if turned else (width, depth)
                dx, dy = w * scale + 2.4, d * scale + 2.4
                for j in range(
                    max(0, int((y - extent) / dy)),
                    min(int(f.d / dy), math.ceil((y + extent) / dy)),
                ):
                    py = (j + 0.5) * dy
                    for i in range(
                        max(0, int((x - extent) / dx)),
                        min(int(f.w / dx), math.ceil((x + extent) / dx)),
                    ):
                        px = (i + 0.5) * dx
                        if x > f.w / 2:
                            px += f.w % dx
                        t = py + (f.d % dy if y > f.d / 2 else 0)
                        dist = math.hypot(px - x, t - y)
                        if dist > extent or f.nearest(px, t) != role:
                            continue
                        # Place the longer crop rows before smaller orchards
                        # consume the only wide strips left between roads.
                        score = dist - (extent if k == "fieldPlot" else 0) + 7 * turned
                        probes.append((score, k, px, t, turned, width * depth))
        for _, k, px, py, turned, size in sorted(probes):
            if len(kinds) > 1 and planted[k] >= target * (
                0.62 if k == "fieldPlot" else 0.38
            ):
                continue
            angle = math.pi / 2 if turned else 0
            if f.add(k, px, py, role, angle=angle, scale=scale, pad=0.86):
                planted[k] += size * scale * scale
                used += size * scale * scale
                if used >= target:
                    return
        if scale < 0.75 and used > 0.48 * target:
            break


def _accessories(f, d):
    if not f.plan.get("setting"):
        return d["objects"]
    return [
        k
        for k in d["objects"]
        if (k == "market" or k not in FOOTPRINTS and k not in AGRICULTURE)
        and not ("plaza" in d and k in ("bench", "market", "stall"))
    ]


def local(f, role, d):
    """Rotate rows towards an access path and hold a sightline to the anchor."""
    rng = f.rng
    x, y = f.centres[role]
    u, v, _ = f.units[f.sites[role]]["center"]
    yaw = math.atan2(v - y, u - x) - math.pi / 2
    radius = min(115, min(f.w, f.d) * 0.15)
    keys = _accessories(f, d)
    if not keys:
        return
    grouping = d["grouping"]
    commercial = {"stall", "market", "wagon", "cargo", "bench", "fence"}
    small = f.plan.get("setting") and commercial.intersection(keys)
    budget = round((11 if small else 36) * d["intensity"] * f.factor)
    count = 0
    for i in range(budget * 5):
        k = keys[i % len(keys)]
        if grouping == "rows":
            step = (
                24
                if k in FOOTPRINTS
                else 8
                if k in ("truck", "pine", "oak", "palm")
                else 5.5
            )
            a, b = (i % 11 - 5) * step, (2 + i // 11) * step
            if i % 2:
                b = -b
            if abs(b) > radius:
                break
            px, py = (
                x + math.cos(yaw) * a - math.sin(yaw) * b,
                y + math.sin(yaw) * a + math.cos(yaw) * b,
            )
            t = yaw if b > 0 else yaw + math.pi
        else:
            theta = (
                rng.uniform(0, math.tau)
                if grouping == "scatter"
                else yaw + rng.uniform(-0.94, 4.04)
            )
            r = (
                rng.uniform(13, radius)
                if grouping != "crescent"
                else (20 + (i // 16) * 9.5)
            )
            if r > radius:
                break
            px, py = x + r * math.cos(theta), y + r * math.sin(theta)
            t = theta - math.pi / 2
        if f.add(k, px, py, role, angle=t, scale=rng.uniform(0.87, 1.16)):
            count += 1
            if count >= budget:
                break
    if count < budget:
        f.cluster(role, keys, budget - count, radius, inner=12)


def frontage(f):
    rng = f.rng
    for e in f.net.edges:
        line = e["line"]
        # Distance in metres lets curved paths accept the same kit as a street.
        for side in (-1, 1):
            s = rng.uniform(4, 10)
            while s < line.length - 3 and len(f.units) < 1700:
                p = line.interpolate(s)
                q = line.interpolate(s + 0.2)
                role = f.nearest(p.x, p.y)
                d = f.zones[role]
                s += rng.uniform(7, 16) / f.factor / d["intensity"]
                keys = _accessories(f, d)
                if not keys:
                    continue
                local = math.dist((p.x, p.y), f.centres[role]) < min(f.d, f.w) * 0.16
                near = (
                    local
                    or d["grouping"] == "avenue"
                    or f.net.plan["layout"] == "blocks"
                )
                if not near and rng.random() > 0.17:
                    continue
                key = rng.choice(keys)
                if f.plan.get("setting") and key in (
                    "stall",
                    "market",
                    "wagon",
                    "cargo",
                    "bench",
                    "fence",
                ):
                    if not local or rng.random() > 0.23:
                        continue
                t = math.atan2(q.y - p.y, q.x - p.x)
                offset = e["width"] / 2 + (
                    rng.uniform(13, 20)
                    if key in FOOTPRINTS or key in ("crane", "spire")
                    else rng.uniform(2.6, 7)
                )
                x = p.x - side * offset * math.sin(t)
                y = p.y + side * offset * math.cos(t)
                f.add(
                    key,
                    x,
                    y,
                    role,
                    angle=t if side > 0 else t + math.pi,
                    scale=rng.uniform(0.78, 1.21),
                )


def ecology(f):
    rng = f.rng
    keys = f.art["flora"]
    if not keys:
        return
    band = f.net.water.buffer(19)
    sh.prepare(band)
    total = round(min(1640, f.w * f.d / 360) * f.factor)
    for _ in range(1 + total // 27):
        x = rng.uniform(0, f.w)
        y = rng.uniform(0, f.d)
        ring = math.dist(f.centres[f.nearest(x, y)], (x, y))
        if ring < 45:
            continue
        dominant = rng.choice(keys)
        f.cluster(
            "nature",
            [dominant, dominant, *keys],
            rng.randint(8, 25),
            rng.uniform(22, 57),
            around=(x, y),
            scale=(0.63, 1.45),
        )
    for _ in range(total):
        x = rng.uniform(0, f.w)
        y = rng.uniform(0, f.d)
        if rng.random() < 0.42 and not sh.contains_xy(band, x, y):
            continue
        f.add(
            rng.choice(keys),
            x,
            y,
            "nature",
            angle=rng.uniform(0, math.tau),
            scale=rng.uniform(0.55, 1.33),
        )


def arrange(f):
    if f.plan.get("setting"):
        for role, d in f.zones.items():
            if AGRICULTURE.intersection(d["objects"]):
                _fields(f, role)
        _facades(f)
    for role, d in f.zones.items():
        local(f, role, d)
    if (f.wild and f.net.site["riseM"] > 4) or f.net.plan.get("summit"):
        from . import ridges

        ridges.build(f)
    frontage(f)
    if f.net.planting_belts:
        from .greenbelts import plant

        plant(f)
    ecology(f)
