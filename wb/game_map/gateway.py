"""RoadGate-1. Align a gatehouse with an actual walk segment. RH ENU metres."""

import math
import re

import shapely as sh

from .network import xyz


def classify(p, d):
    if p.get("setting") != "preindustrial":
        return False
    subject = d["name"] + " " + d["purpose"]
    if not re.search(
        r"城门|关隘|寨门|城关|关门楼|city gate|town gate|gatehouse", subject, re.I
    ):
        return False
    return not re.search(
        r"主堡|进城后|城门内|城门外|通往城门|城门附近|远眺|城门遗址", subject
    )


def dimensions(size):
    width, depth, height = size
    return [min(21, max(14, width)), min(7, max(4, depth)), min(22, max(11, height))]


def place(f, role):
    """Select a grade-free span on the through route, clear of intersections."""
    from .fabric import footprint

    n = f.net
    zone = f.zones[role]
    point = f.centres[role]
    width, depth, height = size = zone["sizeM"]
    route = next(r for r in n.routes if r["id"] == "walk")
    path = route["pointsM"]
    candidates = []
    if n.river:
        shore = n.water.bounds[3]
    for a, b in zip(path, path[1:]):
        if abs(b[2] - a[2]) > 0.002:
            continue
        segment = sh.LineString([a[:2], b[:2]])
        room = depth / 2 + 1.9
        if segment.length < 2 * room:
            continue
        yaw = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
        # Keep the gate piers beside the road even on a rotated crossing.
        if abs(math.cos(yaw) * math.sin(yaw)) * depth > 3:
            continue
        stops = [segment.length * 0.5, room, segment.length - room]
        if n.river and abs(b[1] - a[1]) > 0.1:
            for bank in [shore + 7, n.water.bounds[1] - 7]:
                stops.insert(0, segment.length * (bank - a[1]) / (b[1] - a[1]))
        for s in stops:
            if s < room - 0.01 or s > segment.length - room + 0.01:
                continue
            x, y = segment.interpolate(s).coords[0]
            box = footprint(x, y, width, depth, yaw, 0.14)
            area = sh.box(*box)
            if (
                n.slope_band(box[1], box[3])
                or not n.bounds.contains(area)
                or f.taken(box)
                or n.water.intersects(area)
            ):
                continue
            if n.fly and area.intersects(n.fly["area"]):
                continue
            if any(
                area.intersects(e["line"]) and e["line"].distance(sh.Point(x, y)) > 0.04
                for e in n.edges
            ):
                continue
            penalty = math.dist((x, y), point)
            if n.river and re.search(
                r"桥|河|岸|bridge|river", zone["name"] + zone["purpose"], re.I
            ):
                penalty += min(165, 2.5 * area.distance(n.water))
                if y < shore:
                    penalty += 24
            candidates.append((penalty, x, y, yaw, box))
    if not candidates:
        return None
    penalty, x, y, yaw, box = min(candidates)
    if math.dist((x, y), point) > 0.27 * min(n.w, n.d):
        return None
    pos = xyz(x, y, n.height(y))
    tag = role + "_0"
    key = f.data.put(
        tag,
        pos,
        f.parent[role],
        yaw=yaw,
        name=zone["name"] + " · 通行门楼",
        kind="item_precinctGate",
    )
    f.occupy(box)
    f.units[key] = dict(
        type="precinctGate", region=role, bounds=box, size=size, center=pos
    )
    f.sites[role] = key
    return dict(
        id=role,
        name=zone["name"],
        object=key,
        pointM=xyz(*point, n.height(point[1])),
        lookAtM=xyz(x, y, pos[2] + height * 0.6),
    )
