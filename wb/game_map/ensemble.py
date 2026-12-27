"""District-driven placement for arbitrary briefs. ENU metres."""

import math

import shapely as sh

from .buildings import FOOTPRINTS


def local(f, role, d):
    """Rotate rows towards an access path and hold a sightline to the anchor."""
    rng = f.rng
    x, y = f.centres[role]
    u, v, _ = f.units[f.sites[role]]["center"]
    yaw = math.atan2(v - y, u - x) - math.pi / 2
    radius = min(115, min(f.w, f.d) * 0.15)
    keys = d["objects"]
    if not keys:
        return
    grouping = d["grouping"]
    budget = round(36 * d["intensity"] * f.factor)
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
                keys = d["objects"]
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
    for role, d in f.zones.items():
        local(f, role, d)
    if f.wild and f.net.site["riseM"] > 4:
        from . import ridges

        ridges.build(f)
    frontage(f)
    ecology(f)
