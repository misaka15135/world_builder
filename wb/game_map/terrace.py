"""Precinct terrace v1. Walkable stone podium and courts, WIR-C2 ENU metres."""

import math

import shapely as sh

from wb.parametric.kit import X
from wb.urban.civil import extrude


def platform(m, n):
    """Build the constant-height footing in the crest's local vertical datum."""
    left, bottom, right, top = next(iter(n.precincts.values()))
    x, foot, head, half = n.ramp
    z = n.base
    h = n.podium
    # Bond courses project farther at ground level. The central notch admits
    # the sloping causeway, which lands two metres before the first gate.
    cut = sh.box(x - half - 0.5, foot, x + half + 0.5, head)
    slab = sh.box(left, bottom, right, top)
    for material, start, end, extra in (
        ("slate", 0, 0.19, 3.8),
        ("stone", 0.19, 0.42, 3.3),
        ("limestone", 0.42, 0.48, 3.0),
        ("stone", 0.48, 0.93, 2.58),
        ("limestone", 0.93, 1.0, 2.0),
    ):
        shape = slab.buffer(extra, quad_segs=2).difference(cut)
        extrude(m, material, shape, z + h * start, z + h * end)
    # Local profile coordinates for kit.X are (-north, up).
    m.profile(
        "paving",
        [(-head, z), (-foot, z), (-foot, z + 0.012), (-head, z + h)],
        x,
        2 * half,
        axis=X,
    )
    for sign in (-1, 1):
        u = x + sign * (half + 0.235)
        m.profile(
            "stone",
            [(-head, z), (-foot, z), (-foot, z + 0.75), (-head, z + h + 0.75)],
            u,
            0.47,
            axis=X,
        )
        m.profile(
            "limestone",
            [
                (-head, z + h + 0.75),
                (-foot, z + 0.75),
                (-foot, z + 0.92),
                (-head, z + h + 0.92),
            ],
            u,
            0.55,
            axis=X,
        )
        count = max(1, math.ceil((head - foot) / 4.2))
        for i in range(count + 1):
            y = foot + (head - foot) * i / count
            level = z + h * i / count
            m.box("stone", (u, y, level + 0.97), (0.61, 0.61, 0.33))
            m.box("limestone", (u, y, level + 1.19), (0.71, 0.71, 0.11))


def court(f, role):
    """Pave actual gate openings and connect each side entrance to the axis."""
    n = f.net
    left, bottom, right, top = n.precincts[role]
    x, y = f.centres[role]
    z = n.height(y) + n.podium
    mesh = f.data.catalog["terrace2" if n.podium else "terrace0"]
    hall = f.units[f.sites[role]]
    end = hall["bounds"][1]
    start = n.ramp[2] if n.ramp else bottom
    slab = sh.box(left, start, right, top)
    walls = []
    links = []
    unique = set()
    half = 3.5
    for item in f.units.values():
        a, b, c, d = item["bounds"]
        if d < start or b > top or c < left or a > right:
            continue
        if item["type"] == "precinctGate":
            clear = min(4.5, (c - a) * 0.29) - 0.075
            half = min(half, clear - 0.2)
            walls.extend([sh.box(a, b, x - clear, d), sh.box(x + clear, b, c, d)])
        elif "footings" in item:
            walls.extend(sh.box(*box) for box in item["footings"])
            links.append(sh.box(a, b, c, d))
        else:
            walls.append(sh.box(a, b, c, d))
        if item["type"] == "precinctWing":
            # The long facade faces the central axis. Bring the side walk
            # within the threshold, then cross the yard once per wing pair.
            u = c + 1.7 if c < x else a - 1.7
            v = (b + d) / 2
            links.append(sh.box(u - 1.7, b - 1, u + 1.7, d + 1))
            links.append(sh.box(min(x, u), v - 1.36, max(x, u), v + 1.36))
            unique.add(v)
    space = slab.difference(sh.union_all(walls).buffer(0.04, quad_segs=1))
    axis = sh.box(x - half, start, x + half, end)
    links.extend(sh.Point(x, v).buffer(half + 1.7, quad_segs=4) for v in unique)
    links.append(
        sh.box(hall["bounds"][0] - 1.5, end - 5, hall["bounds"][2] + 1.5, end + 1)
    )
    design = sh.union_all([axis, *links])
    field = space.intersection(design)
    border = space.intersection(design.buffer(0.4, quad_segs=2)).difference(field)
    # A light central run, dark trim and side walks remain flush for route proof.
    for mat, area in (
        ("slate", border),
        ("paving", field.difference(axis)),
        ("stone", field.intersection(axis)),
    ):
        if area.area > 0.01:
            extrude(mesh, mat, area, z, z + 0.018)
