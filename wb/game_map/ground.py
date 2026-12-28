"""MapGround-1. Road surfacing, grade changes, water and bridge solids, ENU m."""

import math
import random

import numpy as np
import shapely as sh

from wb.parametric.kit import Mesh, rot
from wb.urban.civil import extrude

from .network import smooth


def add_surface(w, mesh, key, name, group, kind="floor"):
    if mesh.blocks:
        w.define(key, mesh)
        return w.put(key, [0, 0, 0], group, kind=kind, name=name)


def ribbon(m, color, a, b, width, z, height=0.012):
    x, y = a
    u, v = b
    length = math.hypot(u - x, v - y)
    if length > 0.01:
        m.box(
            color,
            [(x + u) * 0.5, (y + v) * 0.5, z - height * 0.5],
            (length, width, height),
            math.atan2(v - y, u - x),
        )


def paint_street(mesh, net, e):
    line = e["line"]
    if e["kind"] == "alley" or len(line.coords) != 2:
        return
    a, b = np.array(line.coords)
    tangent = (b - a) / line.length
    normal = np.array([-tangent[1], tangent[0]])
    width = e["width"]
    inset = net.width * 0.62
    if line.length <= 2 * inset + 4:
        return
    a, b = a + tangent * inset, b - tangent * inset
    z = net.base - 0.011
    span = line.length - 2 * inset
    avenue = e["kind"] == "avenue"
    # Keep continuous edge lines clear of the zebra crossings, with the stop
    # bar and directional arrows only on the approaching half of each road.
    if avenue:
        for sign in (-1, 1):
            offset = normal * sign * (width * 0.5 - 0.64)
            ribbon(mesh, "mist", a + offset, b + offset, 0.14, z)
            offset = normal * sign * 0.18
            margin = tangent * (3.06 if span > 10 else 0)
            ribbon(mesh, "honey", a + offset + margin, b + offset - margin, 0.135, z)
    elif width >= 9:
        for sign in (-1, 1):
            offset = normal * sign * (width * 0.5 - 0.28)
            ribbon(mesh, "mist", a + offset, b + offset, 0.103, z)
    if span > 10:
        for origin, direction, left in [(a, tangent, normal), (b, -tangent, -normal)]:
            if avenue:
                count = math.floor(width - 1.4)
                for delta in np.linspace(-width / 2 + 1.04, width / 2 - 1.04, count):
                    p = origin + left * delta
                    ribbon(
                        mesh, "white", p, p + direction * 2.7, 0.46, z + 0.003, 0.015
                    )
            p = origin + direction * (3.6 if avenue else 0.62)
            ribbon(
                mesh, "white", p + left * 0.46, p + left * (width * 0.5 - 0.62), 0.32, z
            )
            if avenue and span > 23:
                head = (
                    origin
                    + direction * 5.4
                    + left * width * (0.373 if width >= 13 else 0.25)
                )
                ribbon(mesh, "white", head, head + direction * 3.72, 0.214, z)
                for sign in (-1, 1):
                    ribbon(
                        mesh,
                        "white",
                        head,
                        head + direction * 1.25 + left * sign * 0.62,
                        0.226,
                        z,
                    )
    dash = (
        (width * 0.246, -width * 0.246)
        if avenue and width >= 13
        else (() if avenue else (0,))
    )
    for start in np.arange(4.8 if avenue else 1.5, span - (7.5 if avenue else 4.5), 8):
        for offset in dash:
            p = a + tangent * start + normal * offset
            ribbon(mesh, "mist", p, p + tangent * 3.2, 0.133, z)


def bridge_supports(m, net, line, width, wood):
    """Cap beams on trestles between the visible waterline and the deck soffit."""
    count = math.ceil(line.length / (9 if wood else 16))
    bottom, top = net.water_z, net.base - 0.48
    for i in range(1, count):
        t = line.length * i / count
        p = np.array(line.interpolate(t).coords[0])
        axis = np.array(line.interpolate(t + 0.04).coords[0]) - p
        angle = math.atan2(axis[1], axis[0])
        left = np.array([-math.sin(angle), math.cos(angle)])
        # Keep the entire pier inside the crossing, including on oblique banks.
        if not net.crossings.contains(
            sh.LineString([p - left * width * 0.394, p + left * width * 0.394]).buffer(
                0.537, cap_style="flat"
            )
        ):
            continue
        material = "walnut" if wood else "stone"
        m.box(material, [*p, top - 0.12], (1.05, width * 0.78, 0.24), angle)
        for side in (-1, 1):
            foot = p + side * width * 0.273 * left
            size = 0.34 if wood else 0.87
            m.box(
                material,
                [*foot, (top - 0.24 + bottom) / 2],
                (size, size, top - 0.24 - bottom),
                angle,
            )
            if not wood:
                m.box("slate", [*foot, bottom + 0.11], (1.03, 1.03, 0.22), angle)


def stone_spans(m, net, line, width):
    """Use short segmental arches beneath a level deck, with bonded spandrels."""
    # Abutments cannot protrude into slanting banks, even at the outer corners.
    inset = line.intersection(net.water.buffer(-math.hypot(0.53, width / 2)))
    if inset.geom_type != "LineString" or inset.length < 3.2:
        bridge_supports(m, net, line, width, False)
        return
    line = inset
    count = max(1, math.ceil(line.length / 11.5))
    deck, foot = net.base - 0.48, net.water_z
    spring = foot + 0.37
    for k in range(count):
        a, b = [
            np.array(line.interpolate(line.length * j / count).coords[0])
            for j in (k, k + 1)
        ]
        length = np.linalg.norm(b - a)
        if length < 1.2:
            continue
        theta = math.atan2(*(b - a)[::-1])
        center = (a + b) / 2
        half = length / 2 - 0.39
        for p in (a, b) if not k else (b,):
            m.box(
                "stone",
                [*p, (deck + foot) / 2],
                (0.79, width - 0.12, deck - foot),
                theta,
            )
            m.box("stone", [*p, foot + 0.135], (1.02, width - 0.03, 0.27), theta)
        wedges = Mesh()
        x = np.linspace(-half, half, 15)
        z = spring + (deck - spring - 0.36) * np.sqrt(
            np.maximum(0, 1 - (x / half) ** 2)
        )
        for i, (left, right) in enumerate(zip(x, x[1:])):
            wedges.profile(
                "stone" if i % 3 else "limestone",
                [(left, z[i]), (right, z[i + 1]), (right, deck), (left, deck)],
                0,
                width - 0.19,
            )
        matrix = rot(theta)
        for material, blocks in wedges.blocks.items():
            for vertices, faces, normals in blocks:
                m.blocks[material].append(
                    (vertices @ matrix.T + [*center, 0], faces, normals @ matrix.T)
                )


def bridge_detail(w, net, group):
    """Fence each bank-to-bank deck along the exact centre line over water."""
    created = []
    for idx, e in enumerate(net.edges):
        path = e["line"].intersection(net.water)
        if path.is_empty:
            continue
        for line in sh.get_parts(path):
            if line.geom_type != "LineString" or line.length < 2:
                continue
            # Station the piers and rail posts along the actual crossing.
            m = Mesh()
            width = e["width"]
            z = net.base
            wood = (net.wild or net.campus) and not net.historic
            a, b = ("walnut", "maple") if wood else ("slate", "mist")
            if net.historic:
                stone_spans(m, net, line, width)
            else:
                bridge_supports(m, net, line, width, wood)
            pieces = max(3, math.ceil(line.length / (2.6 if wood else 4.1)))
            for side in (-1, 1):
                last = None
                for j in range(pieces + 1):
                    d = line.length * j / pieces
                    axis = np.array(
                        line.interpolate(min(d + 0.05, line.length)).coords[0]
                    ) - np.array(line.interpolate(max(0, d - 0.05)).coords[0])
                    normal = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis)
                    p = (
                        np.array(line.interpolate(d).coords[0])
                        + side * (width * 0.5 - 0.27) * normal
                    )
                    if net.historic:
                        m.box("stone", [*p, z + 0.58], (0.44, 0.44, 1.16))
                        m.box("limestone", [*p, z + 1.21], (0.51, 0.51, 0.14))
                        if last is not None:
                            ribbon(m, "stone", last, p, 0.32, z + 0.88, 0.88)
                            ribbon(m, "limestone", last, p, 0.409, z + 1.04, 0.16)
                        last = p
                        continue
                    m.box(a, [*p, z + 0.61], (0.175, 0.175, 1.22))
                    if last is not None:
                        ribbon(m, a, last, p, 0.346, z + 0.108, 0.13)
                        for h in (0.54, 1.12):
                            ribbon(m, b, last, p, 0.156, z + h, 0.148)
                        if wood:
                            m.beam(a, [*last, z + 0.39], [*p, z + 1.07], 0.105)
                    if not wood:
                        light = (
                            "neon_cyan" if net.plan["theme"] == "neon" else "work_light"
                        )
                        if j in (0, pieces):
                            m.box("steel", [*p, z + 2.41], (0.129, 0.129, 2.38))
                            m.box(light, [*p, z + 3.87], (0.318, 0.318, 0.54))
                            m.box(a, [*p, z + 4.209], (0.44, 0.44, 0.138))
                        elif j % 2 == 0:
                            m.box(light, [*p, z + 1.315], (0.24, 0.24, 0.19))
                    last = p
            key = "crossing" + str(idx) + "_" + str(len(created))
            created.append(
                add_surface(w, m, key, "河桥护栏与引导柱", group, "item_bridge")
            )
    return created


def pier_stations(net):
    """Place bents on both sides of crossings and just inside the map cuts."""
    line = net.fly["line"]
    gap = line.difference(net.roadbed.buffer(2.18, quad_segs=3))
    for part in sh.get_parts(gap):
        if part.geom_type != "LineString":
            continue
        lo = max(part.bounds[0], 1.76)
        hi = min(part.bounds[2], net.w - 1.76)
        if hi < lo:
            continue
        if hi - lo < 12:
            yield (lo + hi) / 2
        else:
            yield from np.linspace(lo, hi, 1 + math.ceil((hi - lo) / 26))


def overpass(w, net, group, accent):
    if not net.fly:
        return None
    m = Mesh()
    y = net.fly["y"]
    z = net.fly["z"]
    a, b = net.fly["line"].bounds[::2]
    length = b - a
    x = (a + b) / 2
    width = net.fly["width"]
    m.box("slate", (x, y, z - 0.63), (length, width, 1.16))
    m.box("asphalt", (x, y, z - 0.025), (length, width - 0.52, 0.05))
    for sign in (-1, 1):
        m.box("steel", (x, y + sign * 4, z - 1.66), (length, 1.26, 0.9))
        edge = y + sign * (width * 0.5 - 0.23)
        m.box("iron", (x, edge, z + 0.39), (length, 0.34, 0.88))
        m.box(accent, (x, edge, z + 0.91), (length, 0.205, 0.16))
        m.box("white", (x, edge - sign * 0.53, z + 0.008), (length, 0.15, 0.016))
        m.box("mist", (x, edge + sign * 0.175, z - 0.229), (length, 0.11, 0.195))
        # Recessed reflectors and paired lamp posts face the carriageway.
        for j, u in enumerate(np.arange(a + 2, b - 1, 12)):
            m.box("honey", (u, edge - sign * 0.186, z + 0.546), (0.59, 0.058, 0.093))
            if j % 3:
                continue
            light = "neon_white" if net.plan["theme"] == "neon" else "work_light"
            m.box("iron", (u, edge, z + 3.42), (0.157, 0.157, 4.86))
            m.beam(
                "zinc", (u, edge, z + 5.46), (u, edge - sign * 1.21, z + 6.07), 0.146
            )
            m.box("iron", (u, edge - sign * 1.58, z + 6.07), (0.36, 0.98, 0.19))
            m.box(light, (u, edge - sign * 1.58, z + 5.942), (0.292, 0.89, 0.066))
    for u in np.arange(a + 2, b - 2, 8):
        m.box("ivory", (u, y, z + 0.01), (3, 0.18, 0.02))
    for p in pier_stations(net):
        foot = net.height(y)
        m.box("slate", (p, y, foot + 0.23), (2.68, 2.68, 0.46))
        m.box("stone", (p, y, (z + foot - 2.54) * 0.5), (2.1, 2.1, z - foot - 3.46))
        m.box(accent, (p, y, foot + 1.13), (2.13, 2.13, 0.28))
        for sign in (-1, 1):
            m.beam("stone", (p, y, z - 4.52), (p, y + sign * 3.8, z - 2.48), 1.46, 1.4)
        m.box("stone", (p, y, z - 2.41), (2.6, 10.1, 0.6))
    return add_surface(w, m, "fly", "跨区高架与支承", group, "item_viaduct")


def band(mesh, net, low, high):
    """Map each already clipped slab to its piecewise-linear terrain grade."""
    h0 = net.height(low)
    gradient = (net.height(high) - h0) / (high - low)
    if h0 == net.base and not gradient:
        return
    for blocks in mesh.blocks.values():
        for v, _, norm in blocks:
            v[:, 2] += h0 - net.base + (v[:, 1] - low) * gradient
            v[:, 2] = np.round(v[:, 2], 6)
            norm[:, 1] -= gradient * norm[:, 2]
            norm[:] /= np.linalg.norm(norm, axis=1)[:, None]


def garden_patches(net, rng):
    """Rounded vegetation belts and weathering. Clip at streets and rivers."""
    if net.wild or net.historic or net.plan.get("summit"):
        for _ in range(112 if net.wild else 61):
            x = rng.uniform(0, net.w)
            y = rng.uniform(0, net.d)
            size = rng.uniform(0.012, 0.069) * min(net.w, net.d)
            yield sh.Polygon(
                smooth(
                    [
                        (
                            x + math.cos(i * math.pi / 4) * size * rng.uniform(0.75, 2),
                            y
                            + math.sin(i * math.pi / 4) * size * rng.uniform(0.42, 1.0),
                        )
                        for i in range(9)
                    ],
                    1,
                )
            ).buffer(0)
    for role in ("park", "homes", "square", "ranch", "grove"):
        if role in net.roles:
            x, y = net.nodes[net.roles[role]]
            yield sh.Point(x, y).buffer(
                min(net.w, net.d) * (0.096 if net.wild else 0.057), quad_segs=5
            )


def build(w, net, art):
    group = w.group("group_ground", "地表、道路与桥梁")
    rural = net.wild or net.campus or net.historic
    base = net.base
    road = net.roadbed
    water = sh.set_precision(net.water, 0.002)
    all_land = sh.set_precision(net.bounds, 0.002).difference(water)
    shoulder = road.buffer(1.27 if rural else 3.13, quad_segs=3)
    patches = list(garden_patches(net, random.Random(net.site["seed"] + 7)))
    managed = net.campus and not net.historic and bool(net.plan.get("setting"))
    net.planting_belts = []
    if managed:
        from .greenbelts import strips

        net.planting_belts = list(strips(net, art))
        patches.extend(
            line.buffer(width, quad_segs=3) for line, width in net.planting_belts
        )
    patches = sh.union_all(patches)
    parks = all_land.intersection(patches).difference(shoulder)
    curbs = all_land.intersection(shoulder.difference(road))
    lot = all_land.difference(shoulder).difference(parks)
    trail = sh.union_all(
        [e["area"] for e in net.edges if e["kind"] in ("alley", "trail")]
    )
    plazas = sh.union_all(
        [
            sh.Point(net.nodes[net.roles[role]]).buffer(
                max(24, 0.039 * min(net.w, net.d)), quad_segs=6
            )
            for role in ("square", "market", "station", "town", "port")
            if role in net.roles
        ]
    )
    if not rural:
        plazas = lot.intersection(plazas)
        lot = lot.difference(plazas)
    else:
        plazas = sh.Polygon()
    style = art["surface"]
    park_style = art.get("ground", "sward" if style != "sward" else "hay")
    trail_material = art.get("trail", "loam" if rural else "asphalt")
    if net.historic and trail_material in ("asphalt", "steel", "iron"):
        trail_material = "paving"
    if net.historic or managed or (net.wild and net.plan.get("setting")):
        style = art.get("ground", "turf")
        if net.historic and style in ("asphalt", "steel", "iron"):
            style = "turf"
        park_style = {
            "turf": "sward",
            "sward": "turf",
            "sand": "hay",
            "loam": "sward",
        }.get(style, style)
    bank = sh.Polygon()
    if not water.is_empty:
        m = Mesh()
        # A continuous channel remains below the raised deck.
        extrude(m, "water", water.buffer(-0.012, quad_segs=2), -1, net.water_z)
        add_surface(w, m, "basin", "海湾水面" if net.coast else "弯曲河道水面", group)
        # A narrow dressed edge identifies the shoreline without occupying
        # the navigable channel, bridge deck or a parcel above ground.
        bank = lot.intersection(water.buffer(1.27 if rural else 2.36, quad_segs=3))
        lot = lot.difference(bank)
    platform = Mesh()
    if not net.crossings.is_empty:
        m = platform
        extrude(
            m,
            "stone" if net.historic else "burr" if rural else "slate",
            net.crossings,
            base - 0.48,
            base - 0.022,
        )
        for e in net.edges:
            line = e["line"].intersection(water)
            if line.is_empty or line.length < 1:
                continue
            for j in np.arange(0.12, line.length - 0.1, 0.9 if rural else 5.2):
                origin = line.interpolate(j)
                other = line.interpolate(j + 0.06)
                t = math.atan2(other.y - origin.y, other.x - origin.x)
                m.box(
                    "limestone" if net.historic else "maple" if rural else "zinc",
                    (origin.x, origin.y, base - 0.019),
                    (0.15 if rural else 0.083, e["width"] - 1.04, 0.006),
                    t,
                )
        # The bridge and bank are in the same datum band.
    deck = all_land.intersection(road)
    lanes = deck.difference(trail)
    alleys = deck.intersection(trail)
    if not rural:
        marks = Mesh()
        for e in net.edges:
            paint_street(marks, net, e)
    for i, (lo, hi) in enumerate(zip(net.levels, net.levels[1:])):
        m = Mesh()
        clip = sh.box(0, lo, net.w, hi)

        def pave(color, area, bottom, top, m=m, clip=clip):
            if not area.is_empty and area.intersects(clip):
                extrude(m, color, area.intersection(clip), bottom, top)

        # Distinct, closed, non-overlapping top surfaces across the whole band.
        pave(art.get("soil", "loam" if rural else "slate"), all_land, -1, base - 0.105)
        pave(style, lot, base - 0.105, base)
        pave("trail_edge" if rural else "limestone", bank, base - 0.105, base)
        pave(
            park_style,
            parks,
            base - 0.105,
            base,
        )
        pave(
            "limestone"
            if managed
            else art.get("soil", "trail_edge" if rural else "mist"),
            curbs,
            base - 0.105,
            base,
        )
        pave("limestone", plazas, base - 0.105, base)
        pave(
            trail_material,
            lanes,
            base - 0.105,
            base - 0.023,
        )
        pave(
            "stone"
            if managed
            else "trail_edge"
            if net.historic
            else art.get("trail", "trail_edge" if rural else "slate"),
            alleys,
            base - 0.105,
            base - 0.023,
        )
        if not rural:
            for key, rows in marks.blocks.items():
                for v, f, norm in rows:
                    south, north = v[:, 1].min(), v[:, 1].max()
                    if north <= lo or south >= hi:
                        continue
                    if south >= lo and north <= hi:
                        m.blocks[key].append((v, f, norm))
                    else:
                        # Clip long stripe solids at the grade break instead of
                        # dropping their entire length from the inclined street.
                        slab = sh.MultiPoint(v[:, :2]).convex_hull.intersection(clip)
                        if slab.area > 0.002:
                            extrude(m, key, slab, v[:, 2].min(), v[:, 2].max())
        if i == 2 and net.podium:
            from .terrace import platform as build_platform

            build_platform(m, net)
        band(m, net, lo, hi)
        if i == 0:
            for key, rows in platform.blocks.items():
                m.blocks[key].extend(rows)
        add_surface(
            w,
            m,
            f"terrace{i}",
            ("南部河岸与街道", "上坡路与台地", "高地与支路", "背坡与支路")[i],
            group,
        )
    bridge_detail(w, net, group)
    overpass(w, net, group, art["accent"])
    return group
