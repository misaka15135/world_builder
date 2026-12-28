"""Campus planting v1. Static WIR-C2 medians and groves in ENU metres."""

import math
import random

import shapely as sh

from .network import polygons, smooth


def strips(n, art):
    """Trace planted strips inside land parcels; never cross roads or courts."""
    if art["ground"] not in ("turf", "sward", "loam", "hay"):
        return
    rng = random.Random(n.site["seed"] + 631)
    keep = sh.union_all([n.reserved, *(sh.box(*b) for b in n.precincts.values())])
    open_land = n.bounds.buffer(-3).difference(keep.buffer(4, quad_segs=2))
    for site in sorted(polygons(open_land), key=lambda p: p.bounds):
        if site.area < 420:
            continue
        x, y, u, v = site.bounds
        w, d = u - x, v - y
        along_x = w >= d
        length, breadth = max(w, d), min(w, d)
        count = min(5, 1 + int(breadth / 88))
        for i in range(count):
            width = min(rng.uniform(6, 13), breadth / (3.4 * count))
            if width < 2:
                continue
            phase = rng.uniform(0, math.tau)
            points = []
            for j in range(8):
                along = length * (j + 0.2) / 7.4
                across = breadth * (i + 0.5) / count + width * 1.48 * math.sin(
                    j * 1.31 + phase
                )
                points.append(
                    (x + along, y + across) if along_x else (x + across, y + along)
                )
            trace = sh.LineString(smooth(points, 1)).intersection(site)
            for path in sh.get_parts(trace):
                if path.geom_type == "LineString" and path.length >= 12:
                    yield path, width


def plant(f):
    """Break up long rows with shrub groups, preserving the approved flora."""
    choices = [key for key in f.art["flora"] if key in ("pine", "oak", "palm")]
    bushes = "scrub" in f.art["flora"]
    if not (choices or bushes):
        return
    rng = random.Random(f.net.site["seed"] + 907)
    belts = list(f.net.planting_belts)
    rng.shuffle(belts)
    budget = min(520, round(f.w * f.d * f.factor / 615))
    for line, width in belts:
        s = rng.uniform(2, 6)
        tree = rng.choice(choices) if choices else None
        while s < line.length - 1:
            if budget <= 0:
                return
            p = line.interpolate(s)
            if tree:
                ident = f.add(
                    tree,
                    p.x,
                    p.y,
                    "nature",
                    angle=rng.uniform(0, math.tau),
                    scale=rng.uniform(0.79, 1.24),
                )
                budget -= bool(ident)
            if bushes and (not tree or rng.random() < 0.61):
                for _ in range(rng.randint(2, 4)):
                    angle = rng.uniform(0, math.tau)
                    radius = width * rng.uniform(0.5, 0.95)
                    ident = f.add(
                        "scrub",
                        p.x + math.cos(angle) * radius,
                        p.y + math.sin(angle) * radius,
                        "nature",
                        angle=angle,
                        scale=rng.uniform(0.84, 1.61),
                    )
                    budget -= bool(ident)
            s += rng.uniform(7, 13)
