"""Millrace-1. Static discharge to a real stream in rural sites. ENU metres."""

import math

import shapely as sh

from . import apparatus, civil, terraces, waterfront


def channel(row):
    return sh.LineString(row["pointsM"]).buffer(
        row["widthM"] / 2, cap_style="flat", join_style="bevel"
    )


def outlets(recipe, x, y, yaw):
    """Local trough endpoints and water depth, using the same span as the rotor."""
    w, d, h = recipe["apparatus"]["sizeM"]
    span = apparatus.frontage("paddles", w, d, h)
    _, _, radius, _ = apparatus.rotor(recipe, w, h, False, True)
    level = radius * 0.206
    cy = y + (0.5 * d - 0.5 * span) * (1 if yaw else -1)
    for sign in (-1, 1):
        yield sign, x + sign * 0.495 * w, cy, min(2.6, 0.83 * span), level


def route(net, size, recipe, x, y, yaw, used):
    bounds = sh.box(0, 0, *size[:2])
    river = civil.river(net, bounds)
    if river.is_empty:
        return None
    here = sh.Point(x, y)
    reservations = [sh.box(*v) for v in net["plazas"] if not sh.box(*v).covers(here)]
    reservations.extend(sh.box(*v) for v in net.get("openBlocksM", []))
    reservations.extend(
        sh.Polygon(terraces.pad(a, b, t, w, d))
        for a, b, w, d, t in net["rural"]["lotsM"]
    )
    reservations.extend(
        sh.LineString(b["ends"]).buffer(b["widthM"] / 2 + 0.7) for b in net["bridges"]
    )
    if common := net["rural"].get("common"):
        from . import commons

        reservations.append(commons.footprint(common))
    reservations.extend(used)
    blocked = sh.union_all(reservations).buffer(0.3)
    roads = sh.union_all(
        [sh.LineString(r["pointsM"]).buffer(r["widthM"] / 2) for r in net["roads"]]
    )
    candidates = []
    for sign, u, v, width, z in outlets(recipe, x, y, yaw):
        # Leave the building axially before turning. The last leg penetrates
        # the river polygon, so a path ending on dry bank can never qualify.
        first = (u + sign * 1.75, v)
        for shift in (0, 5, -5, 12, -12, 24, -24):
            query = sh.Point(first[0], first[1] + shift)
            line = sh.shortest_line(query, river)
            a, b = line.coords[-1]
            if (a - first[0]) * sign < 0:
                continue
            distance = math.dist(first, (a, b))
            if distance < 0.01 or distance > min(55, 0.23 * min(size[:2])):
                continue
            far = (
                a + (a - first[0]) * 0.42 / distance,
                b + (b - first[1]) * 0.42 / distance,
            )
            for bends in ([], [(first[0], far[1])]):
                path = sh.LineString([(u, v), first, *bends, far]).simplify(0.005)
                if not path.is_simple:
                    continue
                info = dict(
                    pointsM=[list(p) for p in path.coords],
                    widthM=round(width, 5),
                    headM=round(z, 5),
                    outward=sign,
                )
                cut = channel(info)
                if (
                    not bounds.covers(cut)
                    or cut.intersects(blocked)
                    or cut.intersection(river).area < 0.03
                ):
                    continue
                # Crossing paths remain as slabs over the recessed tailrace.
                crossing = path.intersection(roads).length
                if (
                    crossing > min(11, path.length * 0.76)
                    or roads.distance(sh.Point(u, v)) < 0.86
                ):
                    continue
                info.update(
                    lengthM=round(path.length, 3), underRoadM=round(crossing, 3)
                )
                candidates.append((path.length + 2 * crossing + len(bends), info))
    return min(candidates, key=lambda pair: pair[0])[1] if candidates else None


def design(net, size, rows, fixed, facing):
    result = []
    used = []
    if (
        not net.get("rural")
        or net.get("radiusM")
        or net.get("aqueduct")
        or not net["terrain"]["waterM"]
    ):
        return result
    for variants, (target, x, y, _) in zip(
        rows, (a for a in fixed if a[0]["type"] == "building")
    ):
        if not variants or variants[0].get("apparatus", {}).get("kind") != "paddles":
            continue
        name = target["name"]
        depth = target["size"][1]
        yaw = (
            math.pi
            if name in facing
            else waterfront.working_face(net, size, x, y, depth)
        )
        selected = route(net, size, variants[0], x, y, yaw, used)
        if selected:
            used.append(channel(selected))
        result.append(dict(name=name, connected=bool(selected), **(selected or {})))
    return result


def pour(m, row):
    """Short sloping spill surface joining the wheel trough to the lower ditch."""
    x, y = row["pointsM"][0]
    # The trough is scaled in the building frame and the terrain is packed in
    # world coordinates. Leave 1 mm at the joint for independent quantization.
    x += row["outward"] * 0.001
    u = x + row["outward"] * 0.77
    profile = [(x, -0.85), (u, -0.85), (x, row["headM"])]
    if u < x:
        profile.reverse()
    m.profile("water", profile, y, row["widthM"])
