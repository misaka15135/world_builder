"""Relief-1 mesh compiler. Curved corridors, ribbons, supported decks and slopes."""

import math
import random

import numpy as np
import shapely as sh
from shapely import LineString, Point, box

from .forms import Shapes, feature
from .relief import polygons, sample


def extrude(mesh, color, geom, lo, hi):
    """Constrained triangles retain concave banks and holes."""
    for poly in polygons(sh.set_precision(geom, 0.002)):
        poly = sh.orient_polygons(poly)
        coords = {}
        faces = []

        def pair(point, coords=coords):
            if point not in coords:
                coords[point] = len(coords) * 2
            return coords[point]

        for tri in sh.get_parts(sh.constrained_delaunay_triangles(poly)):
            a, b, c = [
                pair(k) for k in list(sh.orient_polygons(tri).exterior.coords)[:3]
            ]
            faces.extend([[a + 1, b + 1, c + 1], [c, b, a]])
        for ring in [poly.exterior, *poly.interiors]:
            ids = [pair(k) for k in ring.coords]
            for a, b in zip(ids, ids[1:]):
                faces.extend([[a, b, b + 1], [a, b + 1, a + 1]])
        if faces:
            mesh.add(color, [[x, y, z] for x, y in coords for z in (lo, hi)], faces)


def river(net, bounds):
    from .site import sea

    width = net["terrain"]["waterM"]
    return sea(net["terrain"], *bounds.bounds[2:]).union(
        LineString(net["centerM"])
        .buffer(width / 2, cap_style="square")
        .intersection(bounds)
        if width
        else sh.Polygon()
    )


def ground(p, net, street, style):
    W, D, _ = p["size"]
    land = box(0, 0, W, D)
    water = river(net, land)
    m = Shapes()
    m.block("stone", W / 2, D / 2, -2.15, W, D, 0.3)
    if not water.is_empty:
        extrude(m, "water", water, -2, -1.21)
        extrude(
            m, "sand", water.buffer(1.7).difference(water).intersection(land), -2, -0.78
        )
        extrude(
            m,
            "stone",
            water.buffer(3).difference(water.buffer(1.7)).intersection(land),
            -2,
            -0.34,
        )
    site = land.difference(water.buffer(3))
    surface = net["terrain"]["surface"]
    extrude(
        m,
        dict(grass="grass", sand="sand", slabs="paving", concrete="gray")[surface],
        site,
        -2,
        -0.12,
    )
    roads = [
        (LineString([pt[:2] for pt in r["pointsM"]]), r["widthM"])
        for r in net["roads"]
        if r["pointsM"][0][2] == 0
    ]
    paving = sh.union_all([l.buffer(w / 2) for l, w in roads]).intersection(land)
    walk = site.difference(paving)
    if not water.is_empty:
        bank = water.buffer(5)
        extrude(m, "paving", walk.intersection(bank), -0.12, 0)
        walk = walk.difference(bank)
    extrude(m, street["pavement"], walk, -0.12, 0)
    extrude(m, "asphalt", paving, -0.12, -0.028)
    # Keep crossing paint off junctions and out of the lanes that pass overhead.
    for line, width in roads:
        others = sh.union_all(
            [l.buffer(w / 2 + 0.3) for l, w in roads if l is not line]
        )
        for dist in np.arange(3, line.length - 2, 6.5) if style["markings"] else ():
            a, b = [line.interpolate(dist + delta) for delta in (-1.3, 1.3)]
            pos = line.interpolate(dist)
            if not others.intersects(pos):
                angle = math.atan2(b.y - a.y, b.x - a.x)
                m.box(street["mark"], (pos.x, pos.y, -0.016), (2.6, 0.17, 0.024), angle)
        if not water.is_empty:
            for segment in sh.get_parts(line.intersection(water.buffer(3))):
                if segment.length > 1:
                    strip = segment.buffer(width * 0.48, cap_style="flat").intersection(
                        land
                    )
                    extrude(m, style["deck"], strip, -0.55, -0.12)
                    # Short segments follow the bridge centreline, not the river axis.
                    pts = sample(segment, style["spacingM"])
                    for a, b in zip(pts, pts[1:]):
                        yaw = math.atan2(b.y - a.y, b.x - a.x)
                        for sign in (-1, 1):
                            offset = sign * (width / 2 - 0.2)
                            x = (a.x + b.x) / 2 - math.sin(yaw) * offset
                            y = (a.y + b.y) / 2 + math.cos(yaw) * offset
                            m.box(
                                style["rail"],
                                (x, y, 0.32),
                                (a.distance(b), 0.31, 0.7),
                                yaw,
                            )
                            m.box(
                                "ivory", (x, y, 0.74), (a.distance(b), 0.38, 0.14), yaw
                            )
    return m


def hill_mesh(hills, quality, seed):
    rng = random.Random(seed)
    m = Shapes()
    for hill in hills:
        x, y = hill["center"]
        height = hill["heightM"]
        outline = np.array(hill["outline"])
        n = len(outline)
        vertices = [[x, y, 0]]
        faces = []
        last = 0
        count = 9
        for j in range(count):
            factor = 1 - j / count
            for k, (a, b) in enumerate(outline):
                z = height * (0.5 + 0.5 * math.cos(factor * math.pi))
                if j:
                    z *= 1 + 0.16 * math.sin(6 * math.pi * k / n + j * 0.5) * factor
                vertices.append([x + (a - x) * factor, y + (b - y) * factor, z])
                i = 1 + j * n + k
                t = 1 + j * n + (k + 1) % n
                if j:
                    faces.extend([[i - n, t - n, t], [i - n, t, i]])
                else:
                    faces.append([0, t, i])
                last = i
        vertices.append([x, y, height])
        for k in range(n):
            start = 1 + (count - 1) * n
            faces.append([start + k, start + (k + 1) % n, last + 1])
        m.add("leaf", vertices, faces)
        for _ in range(round(25 * quality)):
            i = rng.randrange(1 + n, last)
            a, b, z = vertices[i]
            if z + 4 > height:
                continue
            size = rng.uniform(0.45, 1.05)
            m.rod("walnut", (a, b, max(0, z - 0.15)), (a, b, z + 1.1), 0.13, 6)
            m.rod(
                "pine" if i % 2 else "olive",
                (a, b, z + 0.65),
                (a, b, z + 2.7 * size + 1),
                size,
                7,
                top=0.08,
            )
    return m


def ribbon(m, color, path, width, thickness, axis=None):
    v = []
    faces = []
    path = np.array(path, dtype=float)
    for i, p in enumerate(path):
        tangent = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        normal = np.array([-tangent[1], tangent[0], 0.0])
        normal *= width / 2 / np.linalg.norm(normal)
        for q in (p - normal, p + normal):
            if axis is not None and i in (0, len(path) - 1):
                q[axis] = p[axis]
            v.extend([q, q - [0, 0, thickness]])
        if not i:
            continue
        a = i * 4 - 4
        for j, k, l, t in [(0, 4, 6, 2), (3, 7, 5, 1), (1, 5, 4, 0), (2, 6, 7, 3)]:
            faces.extend([[a + j, a + k, a + l], [a + j, a + l, a + t]])
    a = len(v) - 4
    faces.extend([[0, 2, 3], [0, 3, 1], [a, a + 1, a + 3], [a, a + 3, a + 2]])
    m.add(color, v, faces)


def elevated(p, net, adjust, style):
    m = Shapes()
    w, d, _ = p["size"]
    water = river(net, box(0, 0, w, d))
    road = net["roads"][net["fly"]]
    line = LineString([pt[:2] for pt in road["pointsM"]])
    width = road["widthM"]
    height = road["pointsM"][0][2]
    obstacles = sh.union_all(
        [water.buffer(1)]
        + [
            LineString(r["pointsM"]).buffer(r["widthM"] / 2 + 0.8)
            for r in net["roads"]
            if not r["pointsM"][0][2]
        ]
        + [LineString(r["path"]).buffer(3) for r in net["ramps"]]
    )
    length = line.length
    points = [
        line.interpolate(t)
        for t in np.linspace(
            width * 0.54, length - width * 0.54, math.ceil(length / style["spacingM"])
        )
    ]
    path = [[pt.x, pt.y, height] for pt in points]
    path = [[*line.coords[0], height], *path, [*line.coords[-1], height]]
    ribbon(
        m, style["deck"], path, width, 0.65, 0 if net["terrain"]["axis"] == "y" else 1
    )
    for j, (a, b) in enumerate(zip(points, points[1:])):
        angle = math.atan2(b.y - a.y, b.x - a.x)
        mid = ((a.x + b.x) / 2, (a.y + b.y) / 2)
        if style["markings"]:
            m.box("ivory", (*mid, height + 0.016), (1.9, 0.17, 0.032), angle)
        for side in (-1, 1):
            offset = side * (width / 2 - 0.25)
            dx, dy = -math.sin(angle) * offset, math.cos(angle) * offset
            if any(
                LineString(r["path"]).distance(Point(mid[0] + dx, mid[1] + dy)) < 3.2
                for r in net["ramps"]
            ):
                continue
            m.box(
                style["rail"],
                (mid[0] + dx, mid[1] + dy, height + 0.32),
                (a.distance(b), 0.22, 0.64),
                angle,
            )
            lit = adjust.get("railLight", 0.55 if p["night"] else 0)
            color = "neon_cyan" if (j * 0.618) % 1 < lit else "silver"
            m.box(
                color,
                (mid[0] + dx, mid[1] + dy, height + 0.73),
                (a.distance(b), 0.38, 0.24),
                angle,
            )
        if j % 4 == 1 and obstacles.distance(a) > 1.3:
            m.rod("slate", (a.x, a.y, 0), (a.x, a.y, height - 0.65), 0.86, 10, top=1.12)
            m.box("stone", (a.x, a.y, height - 1.04), (1.5, width * 0.72, 0.73), angle)
    for ramp in net["ramps"]:
        rows = ramp["path"]
        # Taper into the surface at the merge, maintain a solid end cap.
        path = [[x, y, max(z + 0.012, 0.075)] for x, y, z in rows]
        ribbon(m, style["deck"], path, ramp["widthM"], 0.075)
        # Mark the exposed edges, leaving both merge areas open.
        for side in (-1, 1):
            for a, b in zip(path, path[1:]):
                if b[2] < 0.9 or a[2] >= height:
                    continue
                yaw = math.atan2(b[1] - a[1], b[0] - a[0])
                mid = (np.array(a) + np.array(b)) * 0.5 + np.array(
                    [-math.sin(yaw), math.cos(yaw), 0]
                ) * side * 2
                m.box(
                    "neon_cyan"
                    if p["night"] and adjust.get("railLight", 0.55) > 0.3
                    else "ivory",
                    mid + [0, 0, 0.24],
                    (math.dist(a[:2], b[:2]), 0.22, 0.48),
                    yaw,
                )
        for k, (x, y, z) in enumerate(path):
            if k % 5 == 3 and z > 1.4 and line.distance(Point(x, y)) > width / 2 + 1:
                if (
                    min(
                        LineString(r["pointsM"]).distance(Point(x, y)) - r["widthM"] / 2
                        for r in net["roads"]
                        if not r["pointsM"][0][2]
                    )
                    > 0.65
                ):
                    m.rod("slate", (x, y, 0), (x, y, z - 0.075), 0.48, 8)
    return m


def streetscape(w, net, kit, fixed, seed, adjust, sizes):
    parent = w.group("group_street", "滨岸与沿街设施")
    W, D, _ = w.size
    bounds = box(0, 0, W, D)
    rng = random.Random(seed)

    def put(kind, x, y, z, size, yaw, name, body, focus=False):
        if kind not in w.catalog:
            w.define(kind, feature(kind))
        return w.put(
            kind,
            [x, y, z],
            parent,
            yaw=yaw,
            scale=size,
            colors=dict(body=body, light=kit["accent"]),
            name=name,
            kind=("item_focus_" if focus else "item_") + kind,
        )

    for a, x, y, _ in fixed:
        if a["type"] != "building":
            put(a["type"], x, y, 0, a["size"], 0, a["name"], a["finish"], True)
    lines = [
        (LineString([pt[:2] for pt in r["pointsM"]]), r["widthM"]) for r in net["roads"]
    ]
    water = river(net, bounds)
    from .landmarks import mask

    entrances = mask(net.get("approaches", []))
    avoid = sh.union_all(
        [water.buffer(4), entrances]
        + [LineString(r["path"]).buffer(4) for r in net["ramps"]]
        + [
            LineString(r["pointsM"]).buffer(r["widthM"] / 2 + 2)
            for r in net["roads"]
            if r.get("liftM")
        ]
    )
    names = dict(
        lamp="路灯",
        car="轿车",
        tree="行道树",
        bus="巴士",
        bike="机车",
        bench="长凳",
        flag="灯箱",
        booth="售亭",
    )
    taken = []
    if not water.is_empty:
        spacing = 11 / adjust.get("planting", 1)
        for ring in sh.get_parts(water.buffer(4).boundary):
            for j, t in enumerate(np.arange(0, ring.length, spacing)):
                pt = ring.interpolate(t)
                if (
                    not bounds.buffer(-1).contains(pt)
                    or entrances.distance(pt) < 1.5
                    or any(line.distance(pt) < width / 2 + 2 for line, width in lines)
                    or any(LineString(r["path"]).distance(pt) < 5 for r in net["ramps"])
                ):
                    continue
                if any(math.hypot(pt.x - x, pt.y - y) < 2 for x, y, _ in taken):
                    continue
                if j % 3:
                    put(
                        "tree",
                        pt.x,
                        pt.y,
                        0,
                        [1.35, 1.35, 4.2],
                        0,
                        "滨水乔木",
                        "walnut",
                    )
                else:
                    put("lamp", pt.x, pt.y, 0, [1, 1, 3.8], 0, "岸边步道灯", "steel")
                taken.append((pt.x, pt.y, 1))
    count = sum(line.length for line, _ in lines)
    for idx, (line, width) in enumerate(lines):
        if net["roads"][idx].get("liftM") or idx == net["fly"]:
            continue
        spacing = max(count / 260, kit["spacingM"] / adjust.get("planting", 1))
        for j, t in enumerate(np.arange(6, line.length - 6, spacing)):
            a, b = line.interpolate(t - 1), line.interpolate(t + 1)
            angle = math.atan2(b.y - a.y, b.x - a.x)
            side = 1 if j % 2 else -1
            k = rng.choice(kit["kit"])
            car = k in ("bus", "car")
            shift = (width / 2 + (-1.43 if car else 1.21)) * side
            pt = line.interpolate(t)
            x, y = pt.x - math.sin(angle) * shift, pt.y + math.cos(angle) * shift
            point = Point(x, y)
            pad = math.hypot(*sizes[k][:2]) / 2
            if not bounds.buffer(-pad).contains(point) or point.distance(avoid) < pad:
                continue
            if any(
                other.distance(point) < ow / 2 + pad + 1
                for other, ow in lines
                if other is not line
            ):
                continue
            if any((x - u) ** 2 + (y - v) ** 2 < (pad + r) ** 2 for u, v, r in taken):
                continue
            if not car and (
                max(sizes[k][:2]) > 2.4 or line.distance(point) > width / 2 + 1.32
            ):
                continue
            put(
                k,
                x,
                y,
                0,
                sizes[k],
                angle,
                names[k],
                "walnut"
                if k in ("tree", "bench")
                else rng.choice(["steel", "iron", "copper"]),
            )
            taken.append((x, y, pad))


def assemble(w, p, net, street, fixed, seed, adjust, sizes, style):
    if net["version"] == "Relief-2":
        from . import highland, terraces

        source, surface = highland.drape(
            dict(plan=p, relief=net, graph={"nodesM": [[0, 0, 0]]}), fixed, adjust
        )
        w.night = p["night"]
        return terraces.begin(
            w, source["relief"], street, fixed, seed, adjust, sizes, style, surface, {}
        )
    site = w.group("site", "山水、路网与桥跨")
    w.define("streets", lambda: ground(p, net, street, style))
    floor = w.put("streets", [0, 0, 0], site, name="河岸、街坊与曲线路面", kind="floor")
    if net["hills"]:
        key = "hills_" + str(adjust.get("planting", 1)).replace(".", "_")
        w.define(key, lambda: hill_mesh(net["hills"], adjust.get("planting", 1), seed))
        w.put(key, [0, 0, 0], site, name="坡地与林带", kind="hillside")
    if net["fly"] >= 0:
        bridge = "viaduct_" + str(adjust.get("railLight", 0)).replace(".", "_")
        w.define(bridge, lambda: elevated(p, net, adjust, style))
        w.put(bridge, [0, 0, 0], site, name="跨区高架及立交匝道", kind="bridge")
    streetscape(w, net, street, fixed, seed, adjust, sizes)
    return floor
