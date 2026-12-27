"""Gallery-1. Structural rhythm, light coves and seating, WIR-C2 local ENU m.

The central opening and its continuous circulation strip are reserved upstream.
This is an architectural representation only, with no structural load rating.
"""

from math import ceil

from .landmark_skin import STYLES


def build(c, j):
    mass = c.landmark_massing
    hx, hy = (v / 2 for v in mass["courtM"])
    walk = mass["loopM"]
    ceiling = (j + 1) * c.pitch
    base = j * c.pitch + 0.16
    top = j + 1 == c.p["levels"]
    style = STYLES[c.landmark_facade]
    metal = style.metal
    timber = c.landmark_facade in ("frame", "brick", "arcade")
    trim = "walnut" if timber else metal
    stone = "limestone" if timber else "ivory"
    x0 = hx + walk + 0.77
    x1 = c.x - 5.4
    if x1 < x0 + 2.8 or c.pitch < 3.24:
        return
    n = max(1, ceil((x1 - x0) / 10.7))
    step = (x1 - x0) / n
    y0 = hy + 0.68
    saved = c.index.unit

    def box(tool, col, x, y, z, w, d, h):
        c.box(tool, col, x, y, z + h / 2, w, d, h, 0)

    def group(key, label):
        c.index.unit = c.index.group(
            f"{c.layer}/atrium/{key}", label, c.layer + "/atrium", key
        )

    try:
        group("colonnade", "回廊柱列与灯槽")
        # Transverse edges at the void are kept clear for boarding. Overhead
        # lighting strips sit below solid slab, never across an escalator.
        for sign in (-1, 1):
            y = sign * y0
            span = 2 * x1 + 0.68
            if not top:
                box("header", stone, 0, y, ceiling - 0.28, span, 0.65, 0.28)
                box(
                    "guideLamp",
                    "work_light",
                    0,
                    y - sign * 0.252,
                    ceiling - 0.33,
                    span,
                    0.11,
                    0.05,
                )
                box("guideTray", trim, 0, y, ceiling - 0.37, span, 0.38, 0.09)
                box(
                    "guideLine",
                    metal,
                    0,
                    y + sign * 0.265,
                    ceiling - 0.34,
                    span,
                    0.13,
                    0.06,
                )
                # Short edge returns and an illuminated strip on the soffit.
                edge = hx + 0.68
                box(
                    "header",
                    stone,
                    sign * edge,
                    0,
                    ceiling - 0.28,
                    0.52,
                    2 * y0 - 0.65,
                    0.28,
                )
                box(
                    "guideLamp",
                    "work_light",
                    sign * edge,
                    0,
                    ceiling - 0.315,
                    0.14,
                    2 * y0 - 0.65,
                    0.035,
                )
                box(
                    "binding",
                    trim,
                    0,
                    sign * (hy + 0.055),
                    ceiling - 0.18,
                    2 * hx,
                    0.11,
                    0.18,
                )
            for i in range(n + 1):
                x = x0 + step * i
                # On the top storey only the perimeter bays are roofed.
                if top and x < min(24, c.size[0] * 0.23 + 0.65):
                    continue
                for side in (-1, 1):
                    u = side * x
                    z1 = ceiling if top else ceiling - 0.37
                    box("columnBase", metal, u, y, base, 0.68, 0.68, 0.22)
                    box(
                        "column", stone, u, y, base + 0.22, 0.48, 0.48, z1 - base - 0.55
                    )
                    box("capital", metal, u, y, z1 - 0.33, 0.57, 0.57, 0.11)
                    box("capital", stone, u, y, z1 - 0.22, 0.66, 0.66, 0.22)
                    for offset in (-0.13, 0, 0.13):
                        box(
                            "fin",
                            trim,
                            u + offset,
                            y - sign * 0.266,
                            base + 0.22,
                            0.054,
                            0.052,
                            z1 - base - 0.55,
                        )
        if not top:
            for sign in (-1, 1):
                for i in range(n):
                    u = sign * (x0 + (i + 0.5) * step)
                    box(
                        "guideTray",
                        trim,
                        u,
                        0,
                        ceiling - 0.13,
                        0.32,
                        2 * y0 - 0.65,
                        0.13,
                    )
                    box(
                        "guideLamp",
                        "work_light",
                        u,
                        0,
                        ceiling - 0.168,
                        0.19,
                        2 * y0 - 0.65,
                        0.038,
                    )
                    for offset in (-0.34, 0.34):
                        box(
                            "fin",
                            trim,
                            u + offset,
                            0,
                            ceiling - 0.17,
                            0.085,
                            2 * y0 - 0.65,
                            0.17,
                        )
        if step < 5.3 or hy < 3.4:
            return
        group("restBays", "等候区与种植池")
        # Cluster seating near the ends of the nave, keeping both the axis
        # of the building and the cross aisle to the side stairs unobstructed.
        for sign in (-1, 1):
            for i in range(n):
                u = sign * (x0 + (i + 0.5) * step)
                side = (-1 if (i + j) % 2 else 1) * sign
                y = side * (hy - 0.66)
                box("gardenBench", stone, u, y, base, 3.42, 0.82, 0.33)
                for s in (-1, 1):
                    x = u + s * 1.22
                    box("gardenSeat", "oak", x, y, base + 0.33, 1.14, 0.93, 0.115)
                    box(
                        "seatBack",
                        "walnut",
                        x,
                        y + side * 0.375,
                        base + 0.445,
                        1.14,
                        0.125,
                        0.38,
                    )
                box("planter", metal, u, y, base + 0.33, 1.30, 0.82, 0.33)
                box("gardenSoil", "walnut", u, y, base + 0.66, 1.16, 0.72, 0.04)
                for k, col in enumerate(("leaf", "olive", "moss", "pine", "leaf")):
                    box(
                        "foliage",
                        col,
                        u + (k - 2) * 0.22,
                        y,
                        base + 0.70,
                        0.21,
                        0.68,
                        (0.25, 0.56, 0.82, 0.35, 0.47)[k],
                    )
    finally:
        c.index.unit = saved
