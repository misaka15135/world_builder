"""Detail-1 reusable closed meshes. Local right-handed Z-up, fitted in metres."""

from wb.parametric.kit import TAU, Mesh, cos, sin


def lantern():
    m = Mesh()
    m.turn(
        "brass", (0, 0, 0), [(0.21, 0), (0.26, 0.045), (0.26, 0.08), (0.20, 0.13)], 24
    )
    m.rod("opal", (0, 0, 0.13), (0, 0, 0.74), 0.19, 16)
    for i in range(8):
        x, y = 0.218 * cos(i * TAU / 8), 0.218 * sin(i * TAU / 8)
        m.rod("bronze", (x, y, 0.13), (x, y, 0.74), 0.017, 8)
    m.turn(
        "bronze",
        (0, 0, 0.74),
        [(0.26, 0), (0.27, 0.035), (0.23, 0.06), (0.085, 0.18), (0.09, 0.21)],
        24,
    )
    m.ball("brass", (0, 0, 0.99), 0.046)
    return m


def reading_lamp():
    m = Mesh()
    m.turn(
        "brass",
        (0, 0, 0),
        [(0.14, 0), (0.14, 0.02), (0.11, 0.04), (0.045, 0.06), (0.024, 0.11)],
        24,
    )
    m.rod("bronze", (0, 0, 0.11), (0, 0, 0.40), 0.018)
    m.rod("brass", (-0.03, 0, 0.40), (0.03, 0, 0.40), 0.038)
    m.box("green_glass", (0, 0, 0.465), (0.37, 0.17, 0.088))
    m.box("opal", (0, -0.055, 0.411), (0.31, 0.05, 0.02))
    for s in (-1, 1):
        m.ball("brass", (s * 0.19, 0, 0.46), 0.022)
    return m


def upholstered():
    m = Mesh()
    for s in (-1, 1):
        for t in (-1, 1):
            m.rod(
                "walnut",
                (s * 0.35, t * 0.30, 0),
                (s * 0.31, t * 0.26, 0.36),
                0.036,
                12,
                0.052,
            )
        m.box("cherry", (s * 0.375, 0, 0.53), (0.066, 0.72, 0.34))
        m.box("walnut", (s * 0.375, 0, 0.725), (0.095, 0.75, 0.05))
    m.box("walnut", (0, 0, 0.38), (0.68, 0.7, 0.04))
    m.box("wine", (0, -0.055, 0.465), (0.67, 0.59, 0.13))
    m.box("wine", (0, 0.29, 0.75), (0.68, 0.1, 0.70))
    for j in range(3):
        for k in range(4):
            m.ball("brass", ((k - 1.5) * 0.16, 0.233, 0.63 + 0.17 * j), 0.014)
    return m


def clock_tower():
    m = Mesh()
    m.box("stone", (0, 0, 1.9), (1, 1, 3.8))
    for z, a in ((0.12, 1.16), (0.4, 1.08), (2.43, 1.1), (3.8, 1.18)):
        m.box("limestone", (0, 0, z), (a, a, 0.12))
    for s in (-1, 1):
        for t in (-1, 1):
            m.box("ivory", (s * 0.47, t * 0.47, 1.42), (0.12, 0.12, 1.91))
    for axis in ((0, 1, 0), (1, 0, 0)):
        for s in (-1, 1):
            x, y = [s * v for v in axis[:2]]
            m.rod(
                "brass",
                (0.50 * x, 0.50 * y, 3.08),
                (0.54 * x, 0.54 * y, 3.08),
                0.39,
                24,
            )
            m.rod(
                "ivory",
                (0.54 * x, 0.54 * y, 3.08),
                (0.55 * x, 0.55 * y, 3.08),
                0.35,
                24,
            )
            for i in range(12):
                u = 0.30 * cos(i * TAU / 12)
                m.ball(
                    "ink",
                    (
                        0.56 * x + y * u,
                        0.56 * y + x * u,
                        3.08 + 0.30 * sin(i * TAU / 12),
                    ),
                    0.018,
                    8,
                )
            m.beam(
                "night",
                (0.56 * x, 0.56 * y, 3.08),
                (0.56 * x + 0.20 * y, 0.56 * y + 0.20 * x, 3.22),
                0.02,
            )
            m.beam(
                "night", (0.57 * x, 0.57 * y, 3.08), (0.57 * x, 0.57 * y, 3.34), 0.018
            )
    m.turn(
        "patina",
        (0, 0, 3.86),
        [(0.58, 0), (0.40, 0.16), (0.065, 0.93), (0.045, 1.17)],
        8,
    )
    m.ball("gold", (0, 0, 5.1), 0.08)
    return m


def colonnade():
    m = Mesh()
    for z, w, d, h in (
        (0.04, 3.2, 1, 0.08),
        (0.12, 3.05, 0.9, 0.08),
        (2.61, 3.10, 0.94, 0.14),
        (2.73, 3.20, 1, 0.10),
    ):
        m.box("limestone", (0, 0, z), (w, d, h))
    for i in range(5):
        x = (i - 2) * 0.66
        m.turn(
            "ivory",
            (x, 0, 0.16),
            [
                (0.24, 0),
                (0.24, 0.09),
                (0.16, 0.15),
                (0.135, 0.20),
                (0.105, 2.10),
                (0.16, 2.18),
                (0.22, 2.24),
                (0.22, 2.38),
            ],
            16,
        )
        for dz in (0.15, 2.17):
            m.rod("brass", (x, 0, 0.16 + dz), (x, 0, 0.19 + dz), 0.177, 16)
    return m


TOOLS = dict(
    lantern=lantern,
    reading_lamp=reading_lamp,
    armchair=upholstered,
    clock_tower=clock_tower,
    colonnade=colonnade,
)
