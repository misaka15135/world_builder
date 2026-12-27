"""Relief-2 solid compiler. Terrain, level cuts, revetments and variable-Z decks."""

import math

import numpy as np
import shapely as sh
from shapely import LineString, Point, box

from .civil import ribbon, river, sample, streetscape
from .forms import Shapes


def terrain_patch(m, color, area, tiles, surface, bottom, top):
    """Tile for bounded edge length, constrain holes, then lift common boundary vertices."""
    if area.is_empty:
        return
    parts = sh.get_parts(sh.intersection(tiles, area, grid_size=0.001))
    parts = parts[(sh.get_type_id(parts) == 3) & (sh.area(parts) > 0.001)]
    for p in sh.orient_polygons(sh.segmentize(parts, 7.0)):
        triangles = sh.get_parts(sh.constrained_delaunay_triangles(p))
        if not len(triangles):
            continue
        xy = sh.get_coordinates(sh.orient_polygons(triangles)).reshape(-1, 4, 2)[:, :3]
        rings = sh.get_rings(p)
        outline = sh.get_coordinates(rings)
        allxy, idx = np.unique(
            np.vstack([xy.reshape(-1, 2), outline]), axis=0, return_inverse=True
        )
        idx = idx.ravel()
        face = idx[: -len(outline)].reshape(-1, 3) * 2
        edges = idx[-len(outline) :] * 2
        keep = np.ones(len(edges) - 1, dtype=bool)
        keep[np.cumsum(sh.get_num_coordinates(rings))[:-1] - 1] = False
        a, b = edges[:-1][keep], edges[1:][keep]
        sides = np.vstack(
            (np.column_stack((a, b, b + 1)), np.column_stack((a, b + 1, a + 1)))
        )
        z = surface(*allxy.T) if surface is not None else np.zeros(len(allxy))
        v = np.column_stack(
            (
                np.repeat(allxy, 2, axis=0),
                np.column_stack((np.full_like(z, bottom), z + top)).ravel(),
            )
        )
        m.add(color, v, np.vstack((face + 1, face[:, ::-1], sides)))


def pad(x, y, angle, width, depth):
    c, s = math.cos(angle), math.sin(angle)
    return np.array(
        [
            (
                x + a * width * c / 2 - b * depth * s / 2,
                y + a * width * s / 2 + b * depth * c / 2,
            )
            for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
    )


def platform(m, surface, x, y, angle, width, depth, z, large, road=False):
    xy = pad(x, y, angle, width, depth)
    heights = surface(*xy.T)
    base = -2.0
    thick = 0.15 if large else 0.04
    m.box(
        "stone" if large else "slate",
        (x, y, (z - thick + base) / 2),
        (width, depth, z - thick - base),
        angle,
    )
    m.box(
        "asphalt" if road else "paving",
        (x, y, z - thick / 2),
        (width, depth, thick),
        angle,
    )
    return sh.Polygon(xy), round(float(np.ptp(heights)), 3)


def foundation(surface, x, y, width, depth, yaw, limit):
    xy = pad(x, y, yaw, width, depth)
    z = surface(*xy.T)
    return round(
        float(min(limit, max(0, 0.14 + 0.55 * surface(x, y) + 0.45 * z.mean()))), 5
    )


def grove(m, space, surface, size, seed, density, species="pine"):
    """Cluster native trees only in residual green areas."""
    w, d, h = size
    if species == "none" or not density:
        return 0
    rng = np.random.default_rng(seed)
    count = min(4500, round(w * d / 56 * density))
    sites = rng.uniform(0, [w, d], (count, 2))
    xy = sites[sh.contains_xy(space.buffer(-1.8), *sites.T)]
    used = set()
    for (x, y), z in zip(xy, surface(*xy.T)):
        key = int(x / 4), int(y / 4)
        if key in used or z + 6 > h:
            continue
        used.add(key)
        r = rng.uniform(0.87, 1.64)
        if species != "pine":
            from wb.open_land import plant

            plant(m, rng, x, y, z, min(5, r * 3.3), species)
            continue
        m.rod("walnut", (x, y, z - 1), (x, y, z + 1.6), 0.16, 6)
        m.rod(
            rng.choice(["pine", "leaf", "olive"]),
            (x, y, z + 0.8),
            (x, y, z + 2.9 * r + 1),
            r,
            7,
            top=0.09,
        )
    return len(used)


def ground(w, net, surface, street, style, seed, adjust, pads):
    W, D, H = w.size
    land = box(0, 0, W, D)
    water = river(net, land)
    m = Shapes()
    footprints = []
    rows = []
    for obj_id, (o, _, _) in w.specs.items():
        if not o["kind"].startswith("item_") or o["kind"] in (
            "item_vessel",
            "item_pier",
        ):
            continue
        if obj_id in pads:
            x, y, z, width, depth, yaw = pads[obj_id]
            poly, rise = platform(
                m, surface, x, y, yaw, width + 0.54, depth + 0.54, z, True
            )
            rows.append(dict(id=obj_id, levelM=z, cornerRiseM=rise))
        else:
            transform = o["transform"]
            x, y, _ = transform["translationM"]
            width, depth, height = transform["scale"]
            yaw = (
                math.atan2(transform["rotationXyzw"][2], transform["rotationXyzw"][3])
                * 2
            )
            car = o["kind"] in ("item_car", "item_bus")
            z = foundation(surface, x, y, width, depth, yaw, H - height)
            if not car:
                width, depth = max(0.4, width), max(0.4, depth)
            transform["translationM"][2] = z
            poly, _ = platform(
                m, surface, x, y, yaw, width + 0.04, depth + 0.04, z, False, car
            )
        footprints.append(poly)
    cuts = sh.union_all(footprints, grid_size=0.001)
    m.block("stone", W / 2, D / 2, -2.1, W, D, 0.2)
    if not water.is_empty:
        from .civil import extrude

        extrude(m, "water", water, -2, -1.21)
        extrude(
            m, "sand", water.buffer(1.6).difference(water).intersection(land), -2, -0.76
        )
        extrude(
            m,
            "stone",
            water.buffer(3).difference(water.buffer(1.6)).intersection(land),
            -2,
            -0.36,
        )
    roads = [
        (LineString([v[:2] for v in r["pointsM"]]), r["widthM"])
        for r in net["roads"]
        if not r["liftM"]
    ]
    asphalt = sh.union_all(
        [line.buffer(width / 2) for line, width in roads]
    ).intersection(land)
    green = land.difference(water.buffer(3)).difference(asphalt)
    path = sh.union_all([asphalt.buffer(1.85), water.buffer(5.2)])
    tiles = np.linspace(0, W, max(2, math.ceil(W / 10) + 1))
    tiles = sh.box(tiles[:-1], 0, tiles[1:], D)
    for access in net.get("approaches", []):
        from .landmarks import mask

        x, y = access["thresholdM"]
        # Tie the pavement surface to the actual entrance terrace, then
        # interpolate back to the ground at the street edge.
        levels = [
            z
            for cx, cy, z, width, depth, yaw in pads.values()
            if abs(cx - x) < 1e-5 and abs(cy - depth / 2 - y) < 1e-5 and not yaw
        ]
        if not levels:
            continue
        entrance = mask([access]).intersection(green).difference(cuts)
        edge = access["walkM"][1]
        access["landingHeightM"] = levels[0]

        def level(u, v, edge=edge, y=y, z=levels[0]):
            fraction = np.clip((v - edge) / (y - 0.27 - edge), 0, 1)
            return surface(u, v) * (1 - fraction) + fraction * z

        terrain_patch(m, "limestone", entrance, tiles, level, -2, 0)
        cuts = cuts.union(entrance)
    natural = green.difference(path).difference(cuts)
    color = dict(grass="grass", sand="sand", slabs="paving", concrete="gray")[
        net["terrain"]["surface"]
    ]
    park = sh.Polygon()
    if net.get("parkM", 5) > 5.2 and not water.is_empty:
        # Reserve a continuous promenade and an independent tree belt on BOTH banks.
        end = net["parkM"]
        park = natural.intersection(water.buffer(end))
        natural = natural.difference(park)
        terrain_patch(m, "jade", park, tiles, surface, -2, 0)
        trace = water.buffer((5.2 + end) / 2).boundary.intersection(land)
        live = trace.intersection(park)
        net["metrics"].update(
            bankGreen=round(live.length / max(trace.length, 0.001), 4),
            parkM2=round(park.area, 2),
            bankLengthM=round(trace.length, 2),
        )
    terrain_patch(m, color, natural, tiles, surface, -2, 0)
    terrain_patch(
        m,
        street["pavement"],
        green.intersection(path).difference(cuts),
        tiles,
        surface,
        -2,
        0.025,
    )
    terrain_patch(m, "asphalt", asphalt.difference(cuts), tiles, surface, -0.42, 0)
    # Solid road subgrade stops at both banks, preserving a real gap below flat bridges.
    terrain_patch(
        m,
        "stone",
        asphalt.difference(water.buffer(3)).difference(cuts),
        tiles,
        None,
        -2,
        -0.42,
    )
    excluded = sh.union_all(
        [
            LineString(r["pointsM"]).buffer(r["widthM"] / 2 + 2)
            for r in net["roads"]
            if r["liftM"]
        ]
        + [LineString(r["path"]).buffer(4) for r in net["ramps"]]
    )
    net["metrics"].update(
        terraces=len(rows),
        slopingLots=sum(r["cornerRiseM"] > 0.5 for r in rows),
        baseRangeM=[min(r["levelM"] for r in rows), max(r["levelM"] for r in rows)]
        if rows
        else [],
        groveTrees=grove(
            m,
            natural.difference(excluded),
            surface,
            w.size,
            seed,
            adjust.get("planting", 1.0),
        ),
    )
    if not park.is_empty:
        room = park.difference(excluded).buffer(-1.55)
        planted = 0
        for line in sh.get_parts(trace):
            if line.length < 1:
                continue
            for q in sample(line, max(4.7, 6.2 / adjust.get("planting", 1))):
                if not room.contains(q):
                    continue
                x, y = q.x, q.y
                z = float(surface(x, y))
                if z + 6.4 >= H:
                    continue
                m.rod("walnut", (x, y, z - 0.65), (x, y, z + 3.8), 0.16, 6)
                m.rod(
                    ("lime", "olive", "leaf")[planted % 3],
                    (x, y, z + 2.0),
                    (x, y, z + 4.5),
                    1.12,
                    8,
                    top=1.5,
                )
                m.rod("grass", (x, y, z + 4.5), (x, y, z + 5.8), 1.5, 8, top=0.6)
                planted += 1
        net["metrics"]["bankTrees"] = planted
    net["foundations"] = rows
    for line, width in roads:
        if style["markings"]:
            for d in np.arange(3, line.length - 3, 7):
                pt = line.interpolate(d)
                if cuts.distance(pt) < 1.5 or any(
                    r.distance(pt) < v / 2 + 1 for r, v in roads if r is not line
                ):
                    continue
                a, b = line.interpolate(d - 1.25), line.interpolate(d + 1.25)
                ribbon(
                    m,
                    street["mark"],
                    [[q.x, q.y, float(surface(q.x, q.y)) + 0.09] for q in (a, b)],
                    0.21,
                    0.085,
                )
        for section in sh.get_parts(line.intersection(water.buffer(3))):
            if section.length < 2:
                continue
            for side in (-1, 1):
                pts = sh.offset_curve(section, side * (width / 2 - 0.24))
                if pts.geom_type != "LineString" or pts.length < 1:
                    continue
                path = [
                    [q.x, q.y, float(surface(q.x, q.y)) + 0.73] for q in sample(pts, 3)
                ]
                ribbon(m, style["rail"], path, 0.3, 0.74)
                ribbon(m, "ivory", [[x, y, z + 0.14] for x, y, z in path], 0.43, 0.14)
    if net["fly"] >= 0:
        decks(m, w.size, net, surface, style, adjust, w.night)
    return m


def decks(m, size, net, surface, style, adjust, night):
    W, D, _ = size
    site = box(0, 0, W, D)
    water = river(net, site)
    roads = net["roads"]
    all_lines = [
        LineString(r.get("pointsM", r.get("path"))) for r in roads + net["ramps"]
    ]
    for i, r in enumerate(roads + net["ramps"]):
        if not r.get("liftM", 1):
            continue
        ramp = "path" in r
        width = r["widthM"]
        path = np.asarray(r.get("pointsM", r.get("path")))
        line = all_lines[i]
        if not ramp:
            dist = np.r_[
                0, np.cumsum(np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1))
            ]
            steps = np.linspace(
                0, dist[-1], math.ceil(dist[-1] / style["spacingM"]) + 1
            )
            path = np.column_stack([np.interp(steps, dist, col) for col in path.T])
        path[:, 2] += 0.04 if ramp else 0.02
        thickness = 0.16 if ramp else 0.76
        longitudinal = i == len(roads) - 1 and net["upperOver"] is not None
        axis = int(net["terrain"]["axis"] == "x") ^ int(longitudinal)
        ribbon(m, style["deck"], path, width, thickness, None if ramp else axis)
        spacing = max(2, round(17 * len(path) / line.length))
        for j, (a, b) in enumerate(zip(path, path[1:])):
            mid = (a + b) / 2
            yaw = math.atan2(b[1] - a[1], b[0] - a[0])
            length = math.dist(a[:2], b[:2])
            if not ramp and style["markings"] and j % 2:
                ribbon(m, "ivory", [a + [0, 0, 0.045], b + [0, 0, 0.045]], 0.18, 0.045)
            pt = Point(mid[:2])
            if not site.buffer(-width * 0.56).covers(pt):
                continue
            if ramp and any(
                all_lines[k].distance(pt) < roads[k]["widthM"] / 2 + 2.2
                for k in r["join"]
            ):
                continue
            for s in (-1, 1):
                shift = (
                    np.array([-math.sin(yaw), math.cos(yaw), 0])
                    * s
                    * (width / 2 - 0.17)
                )
                if not ramp and any(
                    i in q["join"]
                    and all_lines[k + len(roads)].distance(Point((mid + shift)[:2])) < 3
                    for k, q in enumerate(net["ramps"])
                ):
                    continue
                m.box(
                    style["rail"],
                    mid + shift + [0, 0, 0.32],
                    (length + 0.01, 0.33, 0.74),
                    yaw,
                )
                glow = night and j * 0.618 % 1 < adjust.get("railLight", 0.6)
                m.box(
                    "neon_cyan" if glow else "ivory",
                    mid + shift + [0, 0, 0.77],
                    (length + 0.02, 0.43, 0.18),
                    yaw,
                )
            if j % spacing != spacing // 2 or water.distance(pt) < 1.5:
                continue
            if any(
                k != i
                and not (longitudinal and k == net["upperOver"])
                and other.distance(pt) < q["widthM"] / 2 + 1.5
                for k, (other, q) in enumerate(zip(all_lines, roads + net["ramps"]))
            ):
                continue
            cap = mid[2] - thickness
            if longitudinal:
                reach = roads[net["upperOver"]]["widthM"] / 2 + 1.15
                supports = [
                    mid[:2] + np.array([-math.sin(yaw), math.cos(yaw)]) * s * reach
                    for s in (-1, 1)
                ]
                if not all(site.buffer(-0.65).contains(Point(q)) for q in supports):
                    continue
                m.box(
                    "stone",
                    mid - [0, 0, thickness + 0.45],
                    (1.4, 2 * reach + 1, 0.9),
                    yaw,
                )
                cap -= 0.9
            else:
                supports = [mid[:2]]
            for x, y in supports:
                lo = float(surface(x, y)) - 0.42
                if cap - lo > 1.4:
                    m.rod("stone", (x, y, lo), (x, y, cap), 0.53 if ramp else 0.75, 9)
    return m


def begin(w, net, street, fixed, seed, adjust, sizes, style, surface, pads):
    site = w.group("site", "连续山谷、梯台与分层交通")
    w.define(
        "terrain", lambda: ground(w, net, surface, street, style, seed, adjust, pads)
    )
    floor = w.put(
        "terrain", [0, 0, 0], site, name="连续地形、挡墙与沿坡道路", kind="floor"
    )

    streetscape(w, net, street, fixed, seed, adjust, sizes)
    return floor
