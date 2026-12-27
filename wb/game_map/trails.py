"""MapTrails-1. WIR ENU metres, static outdoor props with frontage facing -Y.

Stops are attached to real route tangents. The short mine siding is scenery,
not an additional route. No fire, water, train or vehicle simulation.
"""

import math
import random

import numpy as np

from wb.parametric.kit import Mesh, X, rot

from .prop_forms import SIDES, chamfer


def _camp(m):
    # An open canvas tent with a rear panel, a cot and a rolled blanket.
    m.box("loam", (-0.85, 0.78, 0.043), (3, 2.72, 0.086))
    m.profile("hay", [(-2.35, 0.06), (0.65, 0.06), (-0.85, 2.13)], 2.107, 0.08)
    for s in SIDES:
        e = -0.85 + s * 1.51
        m.beam("linen", (e, 0.78, 0.049), (-0.85, 0.78, 2.17), 0.084, 2.86)
        m.rod("walnut", (e, -0.631, 0.04), (-0.85, -0.631, 2.18), 0.047, 6)
        x = -0.85 + s * 0.585
        edge = [(x, 0.078), (e, 0.078), (-0.85, 2.136)]
        m.profile("hay", edge if s > 0 else edge[::-1], -0.562, 0.056)
        m.rod(
            "oak", (e + s * 0.521, -0.915, 0), (e + s * 0.521, -0.915, 0.265), 0.056, 5
        )
        m.beam(
            "burr",
            (-0.85 + s * 0.72, -0.615, 1.105),
            (e + s * 0.52, -0.913, 0.141),
            0.025,
        )
    m.rod("oak", (-0.85, -0.699, 2.146), (-0.85, 2.28, 2.146), 0.057, 7)
    m.box("olive", (-0.85, 0.716, 0.147), (0.936, 2.137, 0.141))
    m.rod("brick", (-1.351, 1.677, 0.351), (-0.373, 1.677, 0.351), 0.148, 7)
    # A dry stone ring around a small ember bed and suspended cooking pot.
    x, y = 1.991, -1.037
    for j in range(9):
        a = j * math.tau / 9
        m.ball(
            "slate" if j % 3 else "stone",
            (x + 0.589 * math.cos(a), y + 0.589 * math.sin(a), 0.149),
            (0.248, 0.213, 0.149),
            n=5,
            flat=True,
        )
    m.rod("bark", (x, y, 0.0), (x, y, 0.082), 0.467, 8)
    for s in SIDES:
        m.rod(
            "walnut",
            (x - 0.34, y - s * 0.211, 0.124),
            (x + 0.34, y + s * 0.211, 0.153),
            0.078,
            5,
        )
        m.turn(
            "orange",
            (x + 0.13 * s, y, 0.098),
            [(0.131, 0), (0.116, 0.15), (0.018, 0.38 if s < 0 else 0.29)],
            5,
        )
    for j in range(3):
        a = j * math.tau / 3
        m.rod(
            "bark",
            (x + 0.893 * math.cos(a), y + 0.893 * math.sin(a), 0.0242),
            (x, y, 1.767),
            0.053,
            6,
        )
    m.rod("iron", (x, y, 0.783), (x, y, 1.761), 0.023, 5)
    m.turn(
        "iron",
        (x, y, 0.622),
        [(0.17, 0), (0.275, 0.128), (0.261, 0.338), (0.302, 0.365), (0.302, 0.411)],
        8,
    )
    m.rod("bark", (1.44, 0.991, 0.263), (3.22, 0.991, 0.263), 0.263, 8)
    m.rod("oak", (3.21, 0.991, 0.263), (3.239, 0.991, 0.263), 0.216, 7)


def _hitch(m):
    for s in SIDES:
        x = 1.88 * s
        m.box("walnut", (x, 0.394, 0.805), (0.212, 0.203, 1.61))
        m.box("iron", (x, 0.394, 1.562), (0.246, 0.236, 0.124))
        m.rod("iron", (x, 0.185, 1.364), (x, 0.377, 1.364), 0.063, 6)
        m.arc("iron", (x, 0.169, 1.259), 0.114, 0.033, 0.033, angle=math.tau, n=8)
        m.box("burr", (1.158 * s, -0.251, 0.419), (0.095, 0.868, 0.838))
        m.box("oak", (0, -0.251 + s * 0.39, 0.472), (2.386, 0.109, 0.681))
        for i in SIDES:
            m.box("iron", (i * 0.884, -0.251 + s * 0.392, 0.472), (0.088, 0.131, 0.709))
    m.box("cherry", (0, 0.39, 1.354), (4.289, 0.182, 0.174))
    m.box("bark", (0, -0.251, 0.145), (2.357, 0.874, 0.126))
    m.box("water", (0, -0.251, 0.418), (2.23, 0.703, 0.441))
    for z in (0.289, 0.523, 0.741):
        m.box("maple", (0, -0.695, z), (2.276, 0.024, 0.033))
    m.turn("oak", (1.529, -0.345, 0), [(0.168, 0), (0.211, 0.453)], 9)
    for z in (0.082, 0.321):
        m.rod(
            "iron", (1.529, -0.345, z), (1.529, -0.345, z + 0.044), 0.197 + z * 0.05, 9
        )
    m.arc("iron", (1.529, -0.345, 0.435), 0.193, 0.023, 0.034, n=8)


def _sign(m):
    m.box("walnut", (0, 0, 1.326), (0.178, 0.146, 2.652))
    m.box("iron", (0, 0, 2.562), (0.196, 0.168, 0.071))
    m.rod("stone", (0, 0, 0), (0, 0, 0.189), 0.213, 7, 0.163)
    for s, z in ((1, 2.234), (-1, 1.763)):
        arrow = [
            (-0.651, z - 0.181),
            (0.734, z - 0.181),
            (0.972, z),
            (0.734, z + 0.181),
            (-0.651, z + 0.181),
        ]
        arrow = [(x * s, h) for x, h in arrow]
        m.profile("oak" if s == 1 else "burr", arrow[::s], -0.109, 0.096)
        for dz in (-0.095, 0.095):
            m.beam("linen", (0.624 * s, -0.166, z + dz), (0.745 * s, -0.166, z), 0.042)
        m.box("linen", (-0.171 * s, -0.164, z), (0.679, 0.023, 0.049))
        for dx in (-0.081, 0.104):
            m.rod("iron", (dx, -0.12, z + 0.091), (dx, -0.176, z + 0.091), 0.024, 5)
    m.profile(
        "ochre", [(0, 0.86), (0.253, 1.112), (0, 1.364), (-0.253, 1.112)], -0.092, 0.086
    )
    m.profile("bark", [(-0.136, 1.079), (0.132, 1.079), (0, 1.268)], -0.141, 0.022)


def _logs(m):
    # Alternating lengths expose the sapwood and growth rings on both ends.
    for x in (-1.72, 1.72):
        m.box("walnut", (x, 0, 0.114), (0.229, 2.417, 0.228))
        for s in SIDES:
            m.box("walnut", (x, s * 1.106, 0.76), (0.149, 0.163, 1.52))
            m.box("iron", (x, s * 1.106, 1.381), (0.16, 0.179, 0.129))
    for i in range(3):
        for j in range(4 - i):
            y, z = (j - (3 - i) * 0.5) * 0.498, 0.466 + i * 0.394
            a, b = -2.36 + 0.103 * ((i + j) % 4), 2.392 - 0.078 * ((2 * i + j) % 5)
            m.rod("bark" if j % 2 else "burr", (a, y, z), (b, y, z), 0.253, 8)
            for s, p in ((-1, a), (1, b)):
                m.rod("maple", (p, y, z), (p + s * 0.021, y, z), 0.219, 6)
                if (i + j) % 2:
                    m.rod("oak", (p + s * 0.019, y, z), (p + s * 0.038, y, z), 0.103, 6)


def _mine(m):
    # Rails run parallel to the route, entirely inside the industrial yard.
    for i in range(-7, 8):
        m.box("walnut", (i * 0.84, 0, 0.092), (0.246, 1.661, 0.184))
    for s in SIDES:
        y = 0.571 * s
        m.box("iron", (0, y, 0.201), (12.239, 0.123, 0.048))
        m.box("steel", (0, y, 0.281), (12.238, 0.077, 0.147))
        m.box("iron", (0, y, 0.363), (12.237, 0.119, 0.053))
        m.beam("iron", (5.811, y, 0.387), (5.18, y, 1.051), 0.127)
        for x in (-1.279, 0.119):
            m.rod("iron", (x, 0.413 * s, 0.709), (x, 0.688 * s, 0.709), 0.324, 12)
            m.rod("zinc", (x, 0.662 * s, 0.709), (x, 0.738 * s, 0.709), 0.132, 8)
        m.box("iron", (-0.58, s * 0.241, 0.702), (2.769, 0.121, 0.206))
    m.rod("iron", (-1.279, -0.613, 0.709), (-1.279, 0.613, 0.709), 0.099, 6)
    m.rod("iron", (0.119, -0.613, 0.709), (0.119, 0.613, 0.709), 0.099, 6)
    m.box("ochre", (5.171, 0, 1.029), (0.154, 1.853, 0.24))
    m.box("iron", (-0.58, 0, 0.866), (2.334, 0.872, 0.169))
    chamfer(
        m,
        "rust",
        [(-1.54, 0.38, 0.58, 0.923, 0.065), (-1.993, 0.833, 0.863, 2.114, 0.093)],
    )
    m.box("steel", (-0.58, 0, 2.117), (2.937, 1.816, 0.112))
    for s in SIDES:
        for x in (-1.141, -0.019):
            m.beam("iron", (x, s * 0.584, 0.948), (x, s * 0.861, 2.127), 0.065)
        for i in range(4):
            x = -1.519 + i * 0.656
            m.ball(
                "slate" if i % 2 else "bark",
                (x, s * 0.324, 2.175),
                (0.438, 0.414, 0.292 + i % 3 * 0.089),
                n=6,
                flat=True,
            )


def _shelter(m):
    # Open-sided carriage stop with a pitched shingle roof and station clock.
    m.box("burr", (0, 0, 0.127), (4.836, 2.169, 0.254))
    for s in SIDES:
        for t in SIDES:
            x, y = s * 2.187, t * 0.874
            m.box("walnut", (x, y, 1.491), (0.184, 0.195, 2.706))
            m.box("iron", (x, y, 0.372), (0.22, 0.234, 0.246))
            m.beam("oak", (x, y, 2.036), (s * 1.443, y, 2.741), 0.116)
        m.box("oak", (0, s * 0.87, 2.725), (4.876, 0.212, 0.173))
        m.box(
            "walnut", (0, 0.679 * s, 3.041), (5.233, 1.534, 0.147), rot(-s * 0.388, X)
        )
        for i in range(5):
            m.box(
                "tile",
                (0, s * (0.221 + i * 0.284), 3.342 - i * 0.117),
                (5.321, 0.33, 0.098),
                rot(-s * 0.388, X),
            )
        m.box("oak", (s * 1.051, 0.464, 0.458), (0.159, 0.556, 0.445))
    for j in range(4):
        m.box("oak", (0, 0.255 + j * 0.153, 0.712), (2.74, 0.138, 0.091))
    m.box("burr", (0, 0.86, 1.214), (4.37, 0.107, 1.944))
    m.box("oak", (0, -0.928, 2.519), (2.471, 0.118, 0.477))
    m.rod("iron", (0, -0.917, 2.349), (0, -1.164, 2.349), 0.314, 12)
    m.rod("linen", (0, -1.158, 2.349), (0, -1.191, 2.349), 0.261, 12)
    for x, z in ((0, 2.541), (-0.142, 2.267)):
        m.beam("iron", (0, -1.204, 2.349), (x, -1.204, z), 0.032)
    m.box("cherry", (1.754, 0.37, 0.559), (0.664, 0.78, 0.613))
    for i in (1.51, 1.97):
        m.box("iron", (i, 0.369, 0.56), (0.072, 0.811, 0.641))
    m.box("iron", (-1.627, -0.872, 2.419), (0.043, 0.041, 0.564))
    m.box("warm_window", (-1.627, -0.872, 2.051), (0.236, 0.208, 0.281))


_MODELS = dict(
    camp=_camp,
    hitch=_hitch,
    guidepost=_sign,
    logPile=_logs,
    railCart=_mine,
    stageStop=_shelter,
)


def _prototype(kind):
    m = Mesh()
    _MODELS[kind](m)
    points = np.vstack([p for blocks in m.blocks.values() for p, _, _ in blocks])
    a, b = points.min(0), points.max(0)
    shift = (a + b) * 0.5
    shift[2] = a[2]
    for blocks in m.blocks.values():
        for xyz, _, _ in blocks:
            xyz[:] = np.round(xyz - shift, 6)
    return m, (b - a).round(6).tolist()


# Local offsets along the frontage and away from the road, in metres.
_GROUPS = {
    "stageStop": (
        ("hitch", 6, 0),
        ("wagon", -7, 1),
        ("cargo", -4, 6),
        ("utility", 4, 4),
    ),
    "camp": (("wagon", -8, 1), ("logPile", 6, 2), ("pine", 2, 8), ("scrub", 5, -1)),
    "railCart": (("logPile", 2, 6), ("cargo", -6, 6), ("utility", 8, 0)),
    "hitch": (("wagon", 6, 1), ("fence", -5, 1), ("fence", -9.4, 1), ("utility", 3, 4)),
    "logPile": (("logPile", 1, 4), ("wagon", -6, 0), ("cargo", 6, 1)),
}


def _stop(f, edge, distance, kind, side):
    """Position a frontage facing the road, retrying on either clear verge."""
    line = edge["line"]
    w, d, _ = f.prototype(kind, 0)
    sign = kind == "guidepost"
    inset = 1.7 if sign else w * 0.5 + 0.8
    if line.length < 2 * inset:
        return False
    for offset in (0, 3, -3) if sign else (0, -9, 9, 22, -22, -37, 37):
        mid = min(line.length - inset, max(inset, distance + offset))
        p = line.interpolate(mid)
        a, b = line.interpolate(mid - 0.6), line.interpolate(mid + 0.6)
        yaw = math.atan2(b.y - a.y, b.x - a.x)
        c, s = math.cos(yaw), math.sin(yaw)
        # Reserve the projection of each rotated AABB on the road normal.
        reach = edge["width"] * 0.5 + abs(c * s) * w + d * 0.5
        for extra in (1.41, 2.6) if sign else (2.3, 6.9, 12.8):
            for direction in (side, -side):
                r = reach + extra
                x, y = p.x - direction * s * r, p.y + direction * c * r
                angle = yaw if direction == 1 else yaw + math.pi
                if not f.add(kind, x, y, "street", v=0, angle=angle):
                    continue
                for companion, u, v in _GROUPS.get(kind, ()):
                    for stride in (1, 1.46, 1.82):
                        if f.add(
                            companion,
                            x + direction * (u * c - v * s) * stride,
                            y + direction * (u * s + v * c) * stride,
                            "street",
                            v=0,
                            angle=angle,
                        ):
                            break
                return (x, y)
    return None


def decorate(f):
    """Attach small trail stops after the existing landmarks and ridges."""
    if f.plan["theme"] != "frontier":
        return
    for kind in _MODELS:
        key = kind + "_0"
        mesh, size = _prototype(kind)
        f.data.define(key, mesh)
        f.models[key] = size
    sides = random.Random(f.net.site["seed"] + 1569)
    # Choose joints and clear stretches from the built road graph. Siding
    # placement follows the mine, even if the network is rerouted.
    candidates = []
    length = 0.0
    for edge in f.net.edges:
        line = edge["line"]
        length += line.length
        count = max(1, round(line.length / 48))
        for i in range(count):
            s = line.length * (i + sides.uniform(0.28, 0.72)) / count
            p = line.interpolate(s)
            if not f.net.water.intersects(p):
                candidates.append((edge, s, (p.x, p.y)))
    stops = []
    if "mine" in f.centres:
        stops.append(("railCart", "mine"))
    stops.extend(
        [
            ("stageStop", "town"),
            ("hitch", "ranch"),
            ("camp", None),
            ("logPile", "grove"),
        ]
    )
    if length > 2000:
        stops.extend([("camp", None), ("hitch", None), ("stageStop", None)])
    if "mine" in f.centres and length > 3000:
        stops.append(("railCart", "mine"))
    if length > 3600:
        stops.append(("camp", None))
    placed = []
    for kind, role in stops:
        f.check()
        centre = f.centres.get(role)
        scores = []
        for i, (edge, _, p) in enumerate(candidates):
            clearance = min((math.dist(p, q) for q in placed), default=300)
            if clearance < min(66, length * 0.031):
                continue
            distance = math.dist(p, centre) if centre else 0
            if kind == "railCart" and distance > max(95, min(f.w, f.d) * 0.155):
                continue
            # Camps prefer quieter tracks, stops the main wagon roads.
            preferred = (kind in ("camp", "logPile")) == (edge["kind"] == "trail")
            score = distance if centre else -0.52 * min(clearance, 265)
            scores.append((score + sides.uniform(0, 21) - (19 if preferred else 0), i))
        for _, i in sorted(scores)[:8]:
            edge, s, _ = candidates[i]
            anchor = _stop(f, edge, s, kind, sides.choice(SIDES))
            if anchor:
                placed.append(anchor)
                break

    # Direct travellers at junctions and immediately before each crossing.
    for edge in f.net.edges:
        line = edge["line"]
        if len(f.net.graph[edge["a"]]) >= 3 or line.length > 128:
            _stop(f, edge, min(line.length * 0.22, 14), "guidepost", 1)
        if line.intersects(f.net.water):
            from shapely import get_parts

            for segment in get_parts(line.intersection(f.net.water)):
                if segment.geom_type == "LineString" and segment.length > 1:
                    for p in segment.boundary.geoms:
                        mid = line.project(p)
                        away = (
                            -1
                            if f.net.water.contains(line.interpolate(mid + 0.35))
                            else 1
                        )
                        _stop(f, edge, mid + away * 6, "guidepost", away)
