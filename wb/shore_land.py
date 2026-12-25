"""ShoreLand-1. Match dry land to an actual river or coast. ENU metres."""

import math

import numpy as np
import shapely as sh

from .common import require

GUIDE = """ 每块用地另给 bank，默认 none。仅当原话明确要求本区沿岸设置或本身属于岸线时，选 river 河道或溪流、shore 海岸或开阔湖岸，并将该联系包含在本区 quote 中。普通山谷、独立池塘、水田灌溉、内陆湿地、沙漠和场景中其他对象的临水要求不能推导出本区临水。"""
LABELS = {"river": "沿河道", "shore": "沿开阔岸线"}


def domains(areas):
    return {a["bank"] for a in areas if a.get("bank") in LABELS}


def compatible(areas, site):
    need = domains(areas)
    require(
        "river" not in need or site.get("river") is True, "沿河用地要求提供实际河道"
    )
    require(
        "shore" not in need or site.get("kind") == "coast",
        "沿海或湖岸用地要求提供开阔水域",
    )


def sources(net, size):
    from .urban import site

    w, d = size[:2]
    t = net["terrain"]
    width = t["waterM"]
    river = sh.Polygon()
    if width:
        center = sh.LineString([p[:2] for p in net["centerM"]])
        river = center.buffer(width / 2, cap_style="square").intersection(
            sh.box(0, 0, w, d)
        )
    coast = site.sea(t, w, d)
    return dict(river=river.difference(coast), shore=coast)


def rank(boxes, water, goal, penalties, options):
    """Prefer long stretches near water over touching the bank at one corner."""
    x, y, u, v = sh.bounds(boxes[options]).T
    # Score only the near-bank subset, with evenly spaced samples along each face.
    gaps = sh.distance(boxes[options], water)
    keep = np.flatnonzero(gaps <= gaps.min() + 10)
    xs, ys, xe, ye = (a[keep] for a in (x, y, u, v))
    inward = 0.45
    best = np.zeros(len(keep))
    for a, b, c, d in (
        (xs + inward, ys, xs + inward, ye),
        (xe - inward, ys, xe - inward, ye),
        (xs, ys + inward, xe, ys + inward),
        (xs, ye - inward, xe, ye - inward),
    ):
        p = np.linspace(a, c, 7, axis=1)
        q = np.linspace(b, d, 7, axis=1)
        distance = sh.distance(sh.points(p, q), water)
        appeal = np.exp(-np.maximum(0, distance - 4) / 9).mean(axis=1)
        length = np.hypot(c - a, d - b)
        best = np.maximum(
            best, appeal * np.minimum(1, length / max(12, math.sqrt(goal)))
        )
    ids = options[keep]
    footprint = sh.area(boxes[ids]) / goal
    score = 0.8 * footprint - 0.55 * penalties[ids] + best * 1.9 - gaps[keep] * 0.12
    k = int(score.argmax())
    return float(score[k]), boxes[ids[k]]


def evidence(mesh, center, water, bank):
    """Measure the ground triangles, excluding crowns and tall equipment."""
    if water.is_empty:
        return dict(bank=bank, nearBank=False)
    near = []
    for blocks in mesh.blocks.values():
        for vertices, faces, _ in blocks:
            if vertices[:, 2].min() > 0.01:
                continue
            xy = vertices[:, :2] + np.asarray(center)
            tri = sh.polygons(xy[faces])
            near.extend(tri[sh.area(tri) > 1e-8])
    if not near:
        return dict(bank=bank, nearBank=False)
    land = sh.union_all(near, grid_size=0.001)
    distance = land.distance(water)
    edge = land.boundary.intersection(water.buffer(10)).length
    return dict(
        bank=bank,
        bankGapM=round(distance, 3),
        nearBankEdgeM=round(edge, 3),
        nearBank=bool(distance <= 10 and edge >= min(8, land.length * 0.12)),
    )


def fringes(net, size, dry, ways, occupied):
    """Blend a natural bank into adjacent terrain without changing other plots."""
    boxes = [sh.box(*r) for r in net["openBlocksM"]]
    waters = sources(net, size)
    remaining = dry.difference(ways.buffer(0.6))
    for row in net["bankMargins"]:
        i = row["plot"]
        site = boxes[i]
        water = waters[row["bank"]]
        if water.is_empty or site.distance(water) > 10:
            continue
        # Form a lens along the waterline. Keep the substrate beneath the
        # assigned ground patch but stop at every other authored reservation.
        others = sh.union_all([p for p in occupied if not p.equals(site)])
        clear = remaining.difference(others.buffer(0.85))
        w, d = size[:2]
        span = min(24, 0.12 * min(w, d), max(11, math.sqrt(site.area) * 0.4))
        reach = site.buffer(span).intersection(water.buffer(span))
        merged = reach.union(site.buffer(1.7)).buffer(3).buffer(-3)
        pieces = sh.get_parts(clear.intersection(merged))
        connected = [
            p for p in pieces if p.area > 1 and p.intersection(site).area > 0.1
        ]
        if not connected:
            continue
        lens = sh.union_all(connected).simplify(0.08).intersection(clear)
        if lens.distance(water) > 1.55:
            continue
        yield ("sand" if row["use"] == "sand" else "sage"), lens
        remaining = remaining.difference(lens)
