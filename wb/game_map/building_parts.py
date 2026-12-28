"""MapBuildings-1. Closed exterior details, local ENU metres, street at -Y."""

from math import atan, pi

import numpy as np

from wb.parametric.kit import TAU, X, rot

# WIR material keys shared by the exterior builders and the map palette.
ACCENTS = {
    "tower": ("brass", "patina", "silver"),
    "apartment": ("tile", "limestone", "teal"),
    "shop": ("teal", "red", "ochre"),
    "warehouse": ("orange", "ochre", "ivory"),
    "neonTower": ("neon_rose", "neon_gold", "neon_violet"),
    "neonBlock": ("neon_rose", "neon_gold", "neon_cyan"),
    "market": ("neon_gold", "neon_rose", "neon_cyan"),
    "station": ("brass", "orange", "brass"),
    "saloon": ("teal", "wine", "ochre"),
    "cabin": ("rust", "pine", "clay"),
    "barn": ("red", "clay", "pine"),
    "mine": ("rust", "ochre", "red"),
    "guildHouse": ("tile", "slate", "rust"),
    "guildShop": ("rust", "tile", "slate"),
    "guildHall": ("slate", "rust", "tile"),
    "croft": ("hay", "rust", "slate"),
    "terraceHouse": ("cream", "ash", "limestone"),
    "eaveHouse": ("slate", "pine", "ink"),
}


def box(m, color, x, y, bottom, w, d, h):
    m.box(color, (x, y, bottom + h / 2), (w, d, h))


def row(count, span, x=0):
    return (x + span * ((i + 0.5) / count - 0.5) for i in range(count))


def octagon(m, color, x, y, z, w, d, h, cut):
    """Extrude an eight-sided clipped-corner footprint."""
    a, b = w / 2, d / 2
    ring = [
        (-a + cut, -b),
        (a - cut, -b),
        (a, -b + cut),
        (a, b - cut),
        (a - cut, b),
        (-a + cut, b),
        (-a, b - cut),
        (-a, -b + cut),
    ]
    v = [(x + u, y + t, z + r) for r in (0, h) for u, t in ring]
    faces = []
    for i in range(8):
        j = (i + 1) % 8
        faces.extend([(i, j, j + 8), (i, j + 8, i + 8)])
    for i in range(1, 7):
        faces.extend([(0, i + 1, i), (8, 8 + i, 9 + i)])
    m.add(color, v, faces)


def roof(m, x, y, z, width, depth, pitch, wall, cover, rim, *, fold=0, ribs=0):
    """Long ridge with a convex gable or two-pitch gambrel section."""
    half = width / 2
    profile = [(-half, 0), (0, pitch), (half, 0)]
    if fold:
        profile = [
            (-half, 0),
            (-half * fold, pitch * 0.74),
            (0, pitch),
            (half * fold, pitch * 0.74),
            (half, 0),
        ]
    m.profile(wall, [(x + a, z + b) for a, b in reversed(profile)], y, depth)
    for (a, b), (u, v) in zip(profile, profile[1:]):
        m.beam(
            cover,
            (x + a, y, z + b + 0.075),
            (x + u, y, z + v + 0.075),
            0.16,
            depth + 0.42,
        )
        for t in (-1, 1):
            e = y + t * (depth / 2 + 0.22)
            m.beam(rim, (x + a, e, z + b + 0.07), (x + u, e, z + v + 0.07), 0.23, 0.105)
        for yy in row(ribs, depth, y):
            m.beam(
                rim, (x + a, yy, z + b + 0.19), (x + u, yy, z + v + 0.19), 0.078, 0.055
            )
    box(m, rim, x, y, z + pitch + 0.09, 0.23, depth + 0.57, 0.12)


def cable(m, color, start, end, sag=0.54, n=6, radius=0.029):
    a, b = np.array(start), np.array(end)
    last = a
    for t in np.linspace(0, 1, n + 1)[1:]:
        p = a + (b - a) * t - [0, 0, 4 * sag * t * (1 - t)]
        m.beam(color, last, p, radius)
        last = p


def canopy(m, x, y, z, w, reach, colors, n=7):
    """Sloped fabric strips with a separate folded hem."""
    for i, u in enumerate(row(n, w, x)):
        c = colors[i % len(colors)]
        m.box(
            c,
            (u, y - reach / 2, z - 0.15 * reach),
            (w / n, reach * 1.044, 0.09),
            rot(atan(0.3), X),
        )
        box(m, c, u, y - reach, z - 0.3 * reach - 0.22, w / n, 0.086, 0.22)


def entrance(m, x, y, z, w, h, frame, glass, accent):
    """Glazed paired doors behind a transom, pull bars and a shallow threshold."""
    box(m, frame, x, y - 0.075, z, w + 0.24, 0.15, h + 0.16)
    box(m, glass, x, y - 0.16, z + 0.06, w, 0.06, h - 0.06)
    box(m, accent, x, y - 0.218, z + 0.83 * h, w, 0.065, 0.082)
    box(m, frame, x, y - 0.21, z, 0.057, 0.065, h)
    for s in (-1, 1):
        box(m, accent, x + s * 0.126, y - 0.23, z + 0.78, 0.041, 0.095, 0.65)
    box(m, frame, x, y - 0.32, z, w + 0.31, 0.49, 0.066)


def fan(m, x, y, z, casing, dark, scale=1):
    """Two side vents and a guarded top fan on a packaged roof unit."""
    s = scale
    box(m, casing, x, y, z, 2.36 * s, 1.45 * s, 0.96 * s)
    for i in range(3):
        box(
            m,
            dark,
            x,
            y - 0.74 * s,
            z + (0.23 + 0.17 * i) * s,
            1.99 * s,
            0.04 * s,
            0.085 * s,
        )
    m.rod(dark, (x, y, z + 0.96 * s), (x, y, z + 1.06 * s), 0.57 * s, 10)
    for a in (0, pi / 3, 2 * pi / 3):
        m.box(casing, (x, y, z + 1.077 * s), (0.99 * s, 0.075 * s, 0.036 * s), a)


def emblem(m, x, face, z, r, color, v):
    """Original abstract signs fixed onto an existing south-facing board."""
    y = face - 0.038
    if v == 0:
        m.arc(color, (x, y, z), r * 0.72, r * 0.23, 0.10, TAU, 10)
        m.beam(
            color,
            (x - 0.9 * r, y - 0.08, z - 0.5 * r),
            (x + 0.9 * r, y - 0.08, z + 0.5 * r),
            0.16 * r,
            0.085,
        )
    elif v == 1:
        for t in (-0.64, 0, 0.64):
            m.beam(
                color,
                (x + (t - 0.22) * r, y, z - 0.75 * r),
                (x + (t + 0.22) * r, y, z + 0.75 * r),
                0.26 * r,
                0.10,
            )
    else:
        for s in (-1, 1):
            for t in (-1, 1):
                m.beam(
                    color,
                    (x + s * 0.95 * r, y, z),
                    (x, y, z + t * 0.91 * r),
                    0.18 * r,
                    0.10,
                )
        box(m, color, x, y, z - 0.21 * r, 0.42 * r, 0.13, 0.42 * r)
