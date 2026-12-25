"""Common-1. A shared outdoor centre, an entrance and inward-facing homes. ENU m."""

import math

import shapely as sh

from . import layout, terraces


def reserve(p, ds, free, ways, rng):
    brief = p["rural"]
    count = brief["homes"]
    if not (3 <= count <= 18 and brief["clusters"] == 1) or ways.is_empty:
        return None
    w, d, _ = p["size"]
    target = sh.Point(ds[0]["center"][0] * w / 100, ds[0]["center"][1] * d / 100)
    half = math.pi / count
    candidates = []
    for span in sorted({min(p["lotM"], s) for s in (13, 10, 8, 6.6)}, reverse=True):
        # Keep a walkable gap between even the innermost corners.
        inner = max(6, (span / 2 + 1.35) / math.tan(half))
        radius = inner + span / 2
        outer = math.hypot(inner + span, span / 2) + 0.45
        available = free.buffer(-outer, quad_segs=6)
        for part in sh.get_parts(available):
            if part.is_empty or part.area < 1:
                continue
            for goal in (ways, target):
                x, y = sh.shortest_line(part, goal).coords[0]
                center = sh.Point(x, y)
                route = sh.shortest_line(center, ways)
                if not free.buffer(0.32).covers(route):
                    continue
                u, v = route.coords[-1]
                angle = math.atan2(v - y, u - x)
                score = center.distance(target) * 0.36 + route.length - span * 5
                candidates.append((score, x, y, angle, span, radius, inner, route))
    for _, x, y, angle, span, radius, inner, route in sorted(
        candidates, key=lambda c: c[0]
    ):
        lots = []
        bearings = []
        # A small variation in depth keeps each facade directed toward the common.
        for j in range(count):
            theta = angle + (2 * j + 1) * half
            yaw = theta - math.pi / 2
            depth = span * rng.uniform(0.84, 1)
            width = span * rng.uniform(0.85, 1)
            a, b = x + radius * math.cos(theta), y + radius * math.sin(theta)
            pad = sh.Polygon(terraces.pad(a, b, yaw, width, depth))
            if not free.covers(pad) or pad.distance(route) < 1.0:
                break
            lots.append([a, b, width, depth, layout.nearest(ds, a, b, p)])
            bearings.append(yaw)
        if len(lots) == count:
            # Join the existing road apron, avoiding a visually isolated island.
            path = dict(
                pointsM=[
                    list(route.interpolate(inner * 0.64).coords[0]),
                    list(route.coords[-1]),
                ],
                widthM=1.7,
            )
            common = dict(
                kind=brief["common"], centerM=[x, y], radiusM=inner - 0.35, homes=count
            )
            return lots, bearings, path, common
    return None


def footprint(row):
    return sh.Point(row["centerM"]).buffer(row["radiusM"])


def build(m, row, height, paving):
    x, y = row["centerM"]
    m.rod(paving, (x, y, -0.12), (x, y, 0.066), row["radiusM"], 32)
    if row["kind"] == "tree":
        h = min(height * 0.82, 12.0)
        m.rod("walnut", (x, y, 0), (x, y, h * 0.65), 0.63, 9, top=0.32)
        for i in range(7):
            t = i * math.tau / 7
            a, b = x + 2.5 * math.cos(t), y + 2.5 * math.sin(t)
            z = h * (0.55 + 0.06 * (i % 3))
            m.rod("walnut", (x, y, h * 0.33), (a, b, z), 0.23, 7, top=0.13)
            leaf = ("olive", "leaf", "lime")[i % 3]
            m.rod(leaf, (a, b, z - h * 0.12), (a, b, z), 1.36, 8, top=2.32)
            m.rod(leaf, (a, b, z), (a, b, z + h * 0.21), 2.32, 8, top=0.87)
        m.rod("leaf", (x, y, h * 0.52), (x, y, h * 0.81), 1.5, 9, top=3.1)
        m.rod("leaf", (x, y, h * 0.81), (x, y, h), 3.1, 9, top=1.45)
    elif row["kind"] == "well":
        m.rod("water", (x, y, 0.08), (x, y, 0.36), 1, 16)
        for i in range(16):
            t = i * math.tau / 16
            m.box(
                "stone",
                (x + 1.1 * math.cos(t), y + 1.1 * math.sin(t), 0.52),
                (0.32, 0.41, 0.93),
                t,
            )
        for sign in (-1, 1):
            m.block("oak", x + 1.35 * sign, y, 1.32, 0.19, 0.21, 2.56)
        m.block("oak", x, y, 2.59, 3.25, 0.23, 0.24)
        m.rod("walnut", (x, y, 0.36), (x, y, 2.55), 0.032, 6)
