"""Street and façade construction kit. Unit envelopes are scaled to ENU metres."""

import random
from math import ceil

import numpy as np

from wb.parametric.kit import Mesh

_cube = Mesh()
_cube.box("unit", (0, 0, 0), (1, 1, 1))
VERT, FACES, NORMAL = _cube.blocks["unit"][0]


class Shapes(Mesh):
    def block(self, c, x, y, z, w, d, h):
        self.blocks[c].append(
            (np.round(VERT * (w, d, h) + (x, y, z), 6), FACES, NORMAL)
        )


def tower(code):
    mass, skin, crown, levels, ads, lit, seed = code
    rng = random.Random(seed)
    m = Shapes()
    b = m.block
    roof = {
        "spire": 0.21,
        "mast": 0.14,
        "clock": 0.30,
        "gable": 0.18,
        "lantern": 0.11,
        "plant": 0.08,
        "parapet": 0.055,
    }[crown]
    top = 1 - roof
    podium = min(0.23, top * 1.45 / levels)
    b("wall", 0, 0, podium / 2, 0.98, 0.98, podium)
    for axis in (0, 1):
        for s in (-1, 1):

            def face(c, x, y, z, w, d, h, axis=axis, s=s):
                if axis:
                    b(c, s * y, x, z, d, w, h)
                else:
                    b(c, x, s * y, z, w, d, h)

            # Three glass shopfronts, recessed doors and individual lit transoms.
            for j in (-1, 0, 1):
                face(
                    "pane", j * 0.31, 0.492, podium * 0.42, 0.294, 0.004, podium * 0.73
                )
                face(
                    "shop",
                    j * 0.31,
                    0.496,
                    podium * 0.693,
                    0.278,
                    0.004,
                    podium * 0.086,
                )
                for k in (-1, 1):
                    face(
                        "steel",
                        j * 0.31 + k * 0.09,
                        0.496,
                        podium * 0.32,
                        0.008,
                        0.004,
                        podium * 0.53,
                    )
                face(
                    "trim" if j % 2 else "sign",
                    j * 0.31,
                    0.496,
                    podium * 0.12,
                    0.24,
                    0.004,
                    podium * 0.026,
                )
            face("trim", 0, 0.495, podium * 0.87, 0.98, 0.010, podium * 0.10)
            for x in (-0.36, -0.12, 0.12, 0.36):
                face("steel", x, 0.497, podium * 0.49, 0.032, 0.004, podium * 0.6)
    # Each section is a separate load-bearing volume, bounded by its podium.
    sections = []

    def add(a, e, w, d, x=0, y=0):
        sections.append(
            (podium + (top - podium) * a, podium + (top - podium) * e, w, d, x, y)
        )

    if mass == "split":
        add(0, 0.29, 0.9, 0.88)
        add(0.29, 0.84, 0.365, 0.68, -0.235)
        add(0.29, 1, 0.365, 0.77, 0.235)
    elif mass == "offset":
        add(0, 0.48, 0.83, 0.86, -0.045)
        add(0.48, 1, 0.69, 0.69, 0.09, 0.06)
    elif mass == "step":
        add(0, 0.46, 0.89, 0.89)
        add(0.46, 0.78, 0.72, 0.72)
        add(0.78, 1, 0.52, 0.52)
    elif mass == "terrace":
        for i in range(4):
            add(i / 4, (i + 1) / 4, 0.87 - i * 0.08, 0.87 - i * 0.122, 0, i * 0.055)
    elif mass == "shaft":
        add(0, 0.26, 0.92, 0.92)
        add(0.26, 1, 0.57, 0.61)
    else:
        add(0, 1, 0.86, 0.88)
    for lo, hi, w, d, cx, cy in sections:
        h = hi - lo
        b("wall", cx, cy, lo + h / 2, w, d, h)
        n = max(1, round(levels * h / top))
        for axis in (0, 1):
            width, depth = (d, w) if axis else (w, d)
            for s in (-1, 1):

                def panel(
                    c, x, y, z, ww, dd, hh, axis=axis, s=s, cx=cx, cy=cy, depth=depth
                ):
                    if axis:
                        b(c, cx + s * (depth * 0.5 + y), cy + x, z, dd, ww, hh)
                    else:
                        b(c, cx + x, cy + s * (depth * 0.5 + y), z, ww, dd, hh)

                for j in range(n):
                    z = lo + (j + 0.54) * h / n
                    bays = (
                        5
                        if skin in ("fins", "shutters")
                        else 6
                        if skin == "grid"
                        else (3 if skin == "ribbon" else 4)
                    )
                    for bay in range(bays):
                        c = "window" if rng.random() < lit else "pane"
                        x = width * ((bay + 0.5) / bays - 0.5)
                        panel(
                            c,
                            x,
                            0.002,
                            z,
                            width / bays * (0.51 if skin == "shutters" else 0.93),
                            0.004,
                            h / n * (0.37 if skin == "ribbon" else 0.54),
                        )
                        if skin == "shutters":
                            for side in (-1, 1):
                                panel(
                                    "patina",
                                    x + side * 0.35 * width / bays,
                                    0.005,
                                    z,
                                    0.14 * width / bays,
                                    0.01,
                                    h / n * 0.55,
                                )
                            panel(
                                "stone",
                                x,
                                0.009,
                                z - h / n * 0.301,
                                width * 0.76 / bays,
                                0.018,
                                h / n * 0.05,
                            )
                    if skin == "balconies":
                        panel(
                            "trim" if j % 4 == 0 else "steel",
                            0,
                            0.014,
                            z - 0.34 * h / n,
                            width * 0.96,
                            0.028,
                            0.08 * h / n,
                        )
                    elif skin == "braces":
                        panel(
                            "trim",
                            width * (0.36 - abs((j % 8) - 4) * 0.18),
                            0.008,
                            z,
                            0.09 * width,
                            0.008,
                            0.85 * h / n,
                        )
                if skin in ("grid", "fins"):
                    for k in range(1, 6 if skin == "grid" else 5):
                        x = (k / (6 if skin == "grid" else 5) - 0.5) * width
                        panel(
                            "steel" if skin == "grid" else "trim",
                            x,
                            0.009,
                            lo + h / 2,
                            0.019,
                            0.012,
                            h,
                        )
                if skin == "ribbon" or mass in ("step", "terrace"):
                    panel("trim", 0, 0.006, hi - 0.025 * h, width, 0.012, 0.05 * h)
                if ads and axis == 0 and s == -1 and h > 0.22 and width > 0.45:
                    # Stacked illuminated sign modules and a projecting sign frame.
                    x = width * 0.31
                    panel(
                        "obsidian",
                        x,
                        0.023,
                        lo + 0.52 * h,
                        width * 0.24,
                        0.016,
                        0.86 * h,
                    )
                    for row in range(5):
                        z = lo + (0.2 + 0.16 * row) * h
                        panel("sign", x, 0.034, z, width * 0.18, 0.006, h * 0.122)
                        panel(
                            "obsidian",
                            x,
                            0.039,
                            z,
                            width * (0.045 + 0.022 * (row % 3)),
                            0.004,
                            h * 0.048,
                        )
    _, _, w, d, x, y = sections[-1]

    def cap(c, xx, yy, z, ww, dd, hh):
        b(c, x + xx * w, y + yy * d, top + z * roof, w * ww, d * dd, roof * hh)

    if crown == "clock":
        cap("wall", 0, 0, 0.36, 0.96, 0.96, 0.72)
        cap("trim", 0, 0, 0.75, 1.05, 1.05, 0.06)
        for i in range(4):
            cap(
                "clay",
                0,
                0,
                0.8075 + i * 0.055,
                0.96 - i * 0.21,
                0.96 - i * 0.21,
                0.055,
            )
        for side in (-1, 1):
            cap("ivory", 0, side * 0.49, 0.36, 0.62, 0.02, 0.58)
            cap("iron", 0, side * 0.511, 0.47, 0.04, 0.02, 0.22)
            cap("iron", 0.10, side * 0.511, 0.36, 0.20, 0.02, 0.04)
            cap("ivory", side * 0.49, 0, 0.36, 0.02, 0.62, 0.58)
            cap("iron", side * 0.511, 0, 0.47, 0.02, 0.04, 0.22)
            cap("iron", side * 0.511, 0.1, 0.36, 0.02, 0.2, 0.04)
    elif crown == "gable":
        m.profile(
            "clay", [(x - w * 0.525, top), (x + w * 0.525, top), (x, 1)], y, d * 1.04
        )
        cap("brick", 0, 0, 0.955, 0.05, 1.055, 0.09)
    elif crown == "plant":
        cap("steel", -0.18, 0, 0.5, 0.42, 0.72, 1)
        cap("iron", 0.22, 0.1, 0.36, 0.28, 0.48, 0.72)
        for a in range(4):
            cap("slate", 0.22, 0.1 - a * 0.10, 0.80, 0.26, 0.038, 0.16)
    elif crown == "parapet":
        cap("trim", 0, 0, 0.15, 1.03, 1.03, 0.3)
        cap("wall", 0, 0, 0.65, 0.74, 0.74, 0.70)
    elif crown == "lantern":
        cap("trim", 0, 0, 0.43, 0.72, 0.72, 0.86)
        cap("steel", 0, 0, 0.93, 0.81, 0.81, 0.14)
    else:
        for i in range(4):
            cap(
                "wall" if i % 2 == 0 else "trim",
                0,
                0,
                (i + 0.5) * 0.135,
                0.76 - i * 0.18,
                0.76 - i * 0.18,
                0.135,
            )
        cap("steel", 0, 0, 0.75, 0.044, 0.044, 0.42)
        cap("sign", 0, 0, 0.98, 0.045, 0.045, 0.04)
        if crown == "mast":
            for a in (-0.34, 0.34):
                cap("trim", a, 0, 0.39, 0.032, 0.032, 0.78)
    return m


def feature(kind):
    m = Shapes()
    b = m.block
    if kind == "arcade":
        b("iron", 0, 0, 0.025, 1, 1, 0.05)
        for s in (-1, 1):
            for j in range(8):
                b("body", -0.475 + j * 0.95 / 7, 0.44 * s, 0.485, 0.025, 0.065, 0.87)
            b("light", 0, 0.44 * s, 0.96, 1, 0.11, 0.08)
            b("steel", 0, 0.488 * s, 0.28, 1, 0.016, 0.035)
        for j in range(12):
            b("body", -0.475 + j * 0.95 / 11, 0, 0.96, 0.024, 0.76, 0.08)
    elif kind in ("lamp", "flag", "sign"):
        b("body", 0, 0, 0.04, 0.35, 0.5, 0.08)
        b("body", 0, 0, 0.42, 0.12, 0.12, 0.68)
        if kind == "lamp":
            b("body", 0.2, 0, 0.81, 0.6, 0.17, 0.10)
            b("light", 0.33, 0, 0.72, 0.31, 0.23, 0.08)
            b("light", 0, 0, 0.93, 0.18, 0.18, 0.14)
        else:
            b("body", 0, 0, 0.75, 0.98, 0.5, 0.5)
            for s in (-1, 1):
                b("light", 0, s * 0.34, 0.75, 0.9, 0.18, 0.43)
                for k in range(3):
                    b(
                        "obsidian",
                        0,
                        s * 0.456,
                        0.62 + k * 0.12,
                        0.45 + 0.13 * (k % 2),
                        0.05,
                        0.045,
                    )
    elif kind in ("bus", "car"):
        b("body", 0, 0, 0.4, 1, 0.94, 0.45)
        b("glass", -0.02, 0, 0.78, 0.84 if kind == "bus" else 0.6, 0.85, 0.31)
        b("body", -0.02, 0, 0.9675, 0.84 if kind == "bus" else 0.6, 0.86, 0.065)
        for s in (-1, 1):
            for j in (-1, 1):
                b("black", s * 0.31, j * 0.46, 0.14, 0.17, 0.08, 0.28)
                b(
                    "neon_red" if s < 0 else "neon_white",
                    s * 0.497,
                    j * 0.28,
                    0.49,
                    0.006,
                    0.22,
                    0.095,
                )
    elif kind == "tree":
        b("body", 0, 0, 0.24, 0.14, 0.14, 0.48)
        for j in range(3):
            b(
                ("pine", "leaf", "olive")[j],
                0,
                0,
                0.49 + j * 0.2,
                1 - 0.24 * j,
                1 - 0.24 * j,
                0.20,
            )
    elif kind == "booth":
        b("body", 0, 0, 0.25, 0.92, 0.92, 0.5)
        b("glass", 0, 0, 0.68, 0.85, 0.85, 0.36)
        b("light", 0, 0, 0.93, 1, 1, 0.14)
    elif kind == "bike":
        for s in (-1, 1):
            m.rod("iron", (s * 0.32, -0.08, 0.19), (s * 0.32, 0.08, 0.19), 0.18)
        b("body", 0, 0, 0.48, 0.73, 0.27, 0.26)
        b("light", 0.3, 0, 0.80, 0.1, 0.55, 0.38)
    else:
        b("body", 0, 0, 0.5, 1, 1, 0.18)
        b("body", 0, 0.44, 0.795, 1, 0.12, 0.41)
        for s in (-1, 1):
            b("iron", s * 0.4, 0, 0.205, 0.10, 0.89, 0.41)
    return m


def paving(p, blocks, street):
    m = Shapes()
    b = m.block
    w, d, _ = p["size"]
    b("asphalt", w / 2, d / 2, -0.18, w, d, 0.12)
    for x, y, u, v in blocks:
        b(street["pavement"], (x + u) / 2, (y + v) / 2, -0.06, u - x, v - y, 0.12)
    # Road markings lie entirely below the contact plane of all objects.
    for axis in (0, 1):
        starts = sorted({(r[axis], r[axis + 2]) for r in blocks})
        segments = sorted({(r[1 - axis], r[3 - axis]) for r in blocks})
        for (_, a), (e, _) in zip(starts, starts[1:]):
            mid = (a + e) / 2
            for r, t in segments:

                def mark(pos, at, width, length, color, axis=axis):
                    if axis:
                        b(color, at, pos, -0.038, length, width, 0.044)
                    else:
                        b(color, pos, at, -0.038, width, length, 0.044)

                for line in (-1, 1):
                    mark(
                        mid + line * ((e - a) / 2 - 0.28),
                        (r + t) / 2,
                        0.12,
                        t - r,
                        "gray",
                    )
                    if e - a >= 11:
                        mark(
                            mid + line * 0.16, (r + t) / 2, 0.12, t - r, street["mark"]
                        )
                count = ceil((t - r) / 7)
                for j in range(count):
                    for pos in (
                        [mid]
                        if e - a < 11
                        else [mid - (e - a) * 0.25, mid + (e - a) * 0.25]
                    ):
                        mark(
                            pos,
                            r + (j + 0.5) * (t - r) / count,
                            0.19,
                            2.85,
                            street["mark"],
                        )
                for at in (r + 1.55, t - 1.55):
                    for j in range(int(e - a) - 2):
                        mark(a + 1.5 + j, at, 0.54, 2.1, street["mark"])
    return m
