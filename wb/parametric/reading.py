"""A two-storey reading hall. Dimensions in metres, bookcase front points south."""

from random import Random

import numpy as np

from .kit import PI, TAU, Mesh, World, X, Y, Z, cos, rot, sin


def library_case():
    m = Mesh()
    rng = Random(71)
    m.box("ebony", (0, 0.16, 1.8), (2.22, 0.05, 3.6))
    for s in (-1, 1):
        m.box("walnut", (s * 1.085, -0.015, 1.81), (0.085, 0.40, 3.62))
        m.box("burr", (s * 1.085, -0.218, 1.81), (0.048, 0.035, 3.62))
        m.box("brass", (s * 1.085, -0.238, 1.81), (0.009, 0.008, 3.46))
    for z, d, h, c in [
        (0.08, 0.45, 0.16, "walnut"),
        (0.18, 0.47, 0.045, "burr"),
        (3.56, 0.46, 0.11, "cherry"),
        (3.65, 0.51, 0.07, "walnut"),
        (3.609, 0.48, 0.014, "brass"),
    ]:
        m.box(c, (0, 0, z), (2.29, d, h))
    for i in range(9):
        z = 0.22 + i * 0.409
        m.box("walnut", (0, 0, z), (2.13, 0.408, 0.045))
        m.box("cherry", (0, -0.211, z), (2.13, 0.02, 0.026))
        if i == 8:
            break
        x = -1.035
        while x < 0.97:
            w = rng.uniform(0.043, 0.097)
            h = rng.uniform(0.247, 0.35)
            y = rng.uniform(-0.18, -0.13)
            c = rng.choice(
                [
                    "wine",
                    "walnut",
                    "teal",
                    "cobalt",
                    "linen",
                    "mahogany",
                    "ochre",
                    "burr",
                    "olive",
                    "plum",
                ]
            )
            m.box(c, (x + w / 2, y + 0.13, z + 0.0225 + h / 2), (w - 0.003, 0.26, h))
            for off in (0.041, h - 0.046):
                m.box(
                    "gold",
                    (x + w / 2, y - 0.001, z + 0.0225 + off),
                    (w - 0.009, 0.003, 0.006),
                )
            if rng.random() < 0.6:
                m.box(
                    "ink",
                    (x + w / 2, y - 0.002, z + h * 0.68),
                    (w * 0.76, 0.005, 0.052),
                )
                m.box(
                    "linen",
                    (x + w / 2, y - 0.005, z + h * 0.7),
                    (w * 0.5, 0.002, 0.005),
                )
            x += w
    return m


def window():
    m = Mesh()
    # Repeated east-facing bays; the open tracery admits real light.
    for z0 in (0, 4.35):
        z = z0 + 2.78
        for s in (-1, 1):
            m.box("limestone", (s * 1.48, 0, z0 + 2.16), (0.23, 0.42, 4.32))
            m.box("walnut", (s * 1.33, 0, z0 + 1.6), (0.09, 0.19, 2.47))
        m.box("limestone", (0, 0, z0 + 0.21), (3.19, 0.39, 0.42))
        m.box("maple", (0, -0.04, z0 + 0.45), (3.18, 0.48, 0.08))
        m.arc("limestone", (0, 0, z), 1.44, 0.17, 0.38)
        m.arc("bronze", (0, -0.015, z), 1.31, 0.08, 0.18)
        for i in range(-4, 5):
            x = i * 0.29
            m.box("iron", (x, 0, z0 + 1.64), (0.038 if i % 2 else 0.056, 0.09, 2.32))
        for i in range(5):
            m.box(
                "bronze",
                (0, 0, z0 + 0.95 + i * 0.46),
                (2.68, 0.09, 0.04 if i < 4 else 0.09),
            )
        for i in range(1, 12):
            a = i * PI / 12
            m.beam(
                "iron", (0, 0, z), (1.31 * cos(a), 0, z + 1.31 * sin(a)), 0.025, 0.054
            )
        for r in (0.46, 0.86, 1.1):
            m.arc("bronze", (0, 0, z), r, 0.04, 0.08)
        m.box("walnut", (0, 0, z0 + 4.28), (3.2, 0.4, 0.09))
    m.box("limestone", (0, 0, 8.905), (3.2, 0.39, 0.525))
    return m


def pillar():
    m = Mesh()
    for zz, height in [(0, 4.02), (4.32, 4.85)]:
        m.turn(
            "walnut",
            (0, 0, zz),
            [
                (0.27, 0),
                (0.27, 0.16),
                (0.235, 0.2),
                (0.235, 0.35),
                (0.19, 0.42),
                (0.16, 0.49),
                (0.145, height - 0.55),
                (0.17, height - 0.48),
                (0.20, height - 0.40),
                (0.27, height - 0.25),
                (0.28, height - 0.19),
            ],
            32,
        )
        for h, r in [
            (0.17, 0.275),
            (0.405, 0.218),
            (height - 0.5, 0.19),
            (height - 0.265, 0.28),
        ]:
            m.turn(
                "brass", (0, 0, zz), [(r, h), (r + 0.01, h + 0.016), (r, h + 0.031)], 32
            )
        for j in range(16):
            a = j * PI / 8
            m.rod(
                "burr",
                (0.157 * cos(a), 0.157 * sin(a), zz + 0.49),
                (0.145 * cos(a), 0.145 * sin(a), zz + height - 0.54),
                0.013,
                8,
            )
        m.box("cherry", (0, 0, zz + height - 0.095), (0.61, 0.61, 0.19))
    return m


def rail():
    m = Mesh()
    m.box("walnut", (0, 0, 0.98), (2.45, 0.115, 0.1))
    m.box("brass", (0, 0, 0.92), (2.45, 0.085, 0.024))
    m.box("bronze", (0, 0, 0.115), (2.45, 0.058, 0.055))
    for j in range(14):
        x = (j - 6.5) * 0.176
        m.turn(
            "bronze",
            (x, 0, 0),
            [
                (0.035, 0),
                (0.035, 0.17),
                (0.012, 0.23),
                (0.014, 0.64),
                (0.037, 0.7),
                (0.015, 0.77),
                (0.017, 0.93),
            ],
            10,
        )
        m.ball("gold", (x, 0, 0.7), 0.036, 8)
    return m


def desk():
    m = Mesh()
    for s in [-1, 1]:
        for t in [-1, 1]:
            x, y = s * 0.59, t * 1.68
            m.turn(
                "walnut",
                (x, y, 0),
                [
                    (0.08, 0),
                    (0.09, 0.06),
                    (0.058, 0.16),
                    (0.045, 0.39),
                    (0.075, 0.46),
                    (0.062, 0.52),
                    (0.079, 0.59),
                    (0.079, 0.72),
                ],
            )
            m.rod("brass", (x, y, 0.045), (x, y, 0.073), 0.091, 20)
        m.box("walnut", (s * 0.59, 0, 0.65), (0.105, 3.42, 0.13))
        m.box("burr", (0, 1.68 * s, 0.65), (1.25, 0.1, 0.13))
    m.box("walnut", (0, 0, 0.749), (1.54, 3.78, 0.096))
    m.box("brass", (0, 0, 0.77), (1.547, 3.786, 0.009))
    for t in (-1, 0, 1):
        for s in (-1, 1):
            m.box("brass", (s * 0.43, t * 1.19, 0.799), (0.565, 0.935, 0.004))
            m.box("teal", (s * 0.43, t * 1.19, 0.802), (0.553, 0.92, 0.004))
    return m


def banker():
    m = Mesh()
    m.turn(
        "brass",
        (0, 0, 0),
        [
            (0.104, 0),
            (0.104, 0.025),
            (0.095, 0.034),
            (0.071, 0.05),
            (0.046, 0.054),
            (0.023, 0.087),
            (0.013, 0.11),
            (0.011, 0.278),
            (0.02, 0.298),
            (0.016, 0.325),
        ],
        32,
    )
    for s in (-1, 1):
        m.rod("bronze", (0, 0, 0.28), (0, 0.17 * s, 0.31), 0.009)
        m.rod("brass", (0, 0.17 * s, 0.31), (0, 0.17 * s, 0.425), 0.009)
        m.ball("gold", (0, 0.17 * s, 0.425), 0.016)
    m.rod("opal", (0, -0.106, 0.398), (0, 0.106, 0.398), 0.035, 24)
    m.arc("green_glass", (0, 0, 0.406), 0.094, 0.009, 0.318, PI, 36)
    for s in (-1, 1):
        m.arc("brass", (0, s * 0.158, 0.406), 0.094, 0.012, 0.009)
    m.rod("gold", (0.018, 0.12, 0.39), (0.018, 0.12, 0.262), 0.002, 8)
    m.ball("brass", (0.018, 0.12, 0.262), 0.008)
    return m


def chair():
    m = Mesh()
    for s in (-1, 1):
        for t in (-1, 1):
            m.rod(
                "walnut",
                (s * 0.242, t * 0.22, 0.003),
                (s * 0.204, t * 0.193, 0.46),
                0.026,
                12,
                0.036,
            )
            m.rod(
                "brass",
                (s * 0.242, t * 0.22, 0.003),
                (s * 0.24, t * 0.217, 0.036),
                0.027,
                12,
            )
        m.beam("walnut", (s * 0.22, 0.18, 0.42), (s * 0.22, 0.246, 0.946), 0.046, 0.052)
    m.box("walnut", (0, 0, 0.432), (0.518, 0.47, 0.072))
    m.ball("wine", (0, -0.008, 0.472), (0.255, 0.231, 0.047), 24)
    m.box("walnut", (0, 0.231, 0.822), (0.52, 0.065, 0.27), rot(-0.115, X))
    m.ball("wine", (0, 0.20, 0.82), (0.22, 0.058, 0.115), 20, rot(-0.115, X))
    for i in range(13):
        a = i * TAU / 13
        m.ball(
            "brass",
            (0.207 * cos(a), 0.179 + 0.011 * sin(a), 0.82 + 0.10 * sin(a)),
            0.007,
            8,
        )
    return m


def pendant():
    m = Mesh()
    m.turn(
        "bronze",
        (0, 0, 0),
        [
            (0.09, -3.9),
            (0.145, -3.83),
            (0.1, -3.78),
            (0.03, -3.61),
            (0.022, -0.17),
            (0.12, -0.10),
            (0.15, 0),
        ],
        32,
    )
    for h, r in [(-3.86, 0.7), (-3.76, 0.7), (-3.81, 0.696), (-3.28, 0.4)]:
        m.arc(
            "brass" if h != -3.81 else "bronze", (0, 0, h), r, 0.044, 0.045, TAU, 72, Z
        )
    for i in range(12):
        a = TAU * i / 12
        x, y = 0.7 * cos(a), 0.7 * sin(a)
        m.rod("brass", (x, y, -3.91), (x, y, -3.69), 0.024)
        m.ball("opal", (x, y, -3.596), 0.106, 16)
        m.rod("bronze", (0, 0, -3.82), (x, y, -3.82), 0.019)
        if i % 2 == 0:
            m.rod("gold", (x, y, -3.81), (0, 0, -2.58), 0.011)
            m.ball("gold", (x, y, -3.93), 0.04)
    m.ball("opal", (0, 0, -3.9), (0.255, 0.255, 0.19), 24)
    return m


def clock():
    m = Mesh()
    m.rod("bronze", (0, 0.065, 0), (0, -0.02, 0), 1.32, 80)
    m.rod("ivory", (0, -0.02, 0), (0, -0.04, 0), 1.175, 80)
    for r in (0.78, 1.13, 1.26):
        m.arc("brass", (0, -0.05, 0), r, 0.035, 0.06, TAU, 80)
    for i in range(60):
        a = TAU * i / 60
        m.box(
            "ink",
            (cos(a) * 1.003, -0.068, sin(a) * 1.003),
            (0.19 if i % 5 == 0 else 0.072, 0.03, 0.04 if i % 5 == 0 else 0.016),
            rot(-a, Y),
        )
    m.beam("ink", (0, -0.11, 0), (0.77, -0.11, 0.482), 0.048)
    m.beam("ink", (0, -0.12, 0), (-0.47, -0.12, 0.35), 0.071)
    m.ball("brass", (0, -0.15, 0), 0.089, 20)
    return m


def globe():
    m = Mesh()
    m.turn(
        "walnut",
        (0, 0, 0),
        [
            (0.72, 0),
            (0.72, 0.14),
            (0.57, 0.18),
            (0.51, 0.3),
            (0.45, 1.16),
            (0.51, 1.22),
            (0.61, 1.28),
            (0.61, 1.38),
        ],
        48,
    )
    for h, r in [(0.15, 0.699), (0.32, 0.52), (1.25, 0.61)]:
        m.rod("brass", (0, 0, h), (0, 0, h + 0.035), r, 48)
    center = (0, 0, 2.42)
    m.ball("patina", center, 0.46, 40)
    for i in range(6):
        m.arc(
            "brass",
            center,
            0.478,
            0.018,
            0.016,
            TAU,
            48,
            (cos(PI * i / 6), sin(PI * i / 6), 0),
        )
    for i, axis in enumerate(
        [Z, (0.3, 1, 0.2), (0.7, -0.2, 1), (-1, 0.25, 0.2), (0.35, 1, -0.42)]
    ):
        m.arc(
            "gold" if i % 2 else "brass",
            center,
            0.9 + i * 0.055,
            0.049,
            0.061,
            TAU,
            80,
            axis,
        )
    m.rod("brass", (-0.4, 0, 1.26), (0.4, 0, 3.58), 0.026, 24)
    for i in range(36):
        a = TAU * i / 36
        m.ball("gold", (0.91 * cos(a), 0.91 * sin(a), 2.42), 0.033)
    return m


def plant():
    m = Mesh()
    rng = Random(187)
    m.turn(
        "teal",
        (0, 0, 0),
        [
            (0.198, 0),
            (0.25, 0.055),
            (0.31, 0.358),
            (0.32, 0.49),
            (0.35, 0.5),
            (0.35, 0.55),
            (0.31, 0.56),
            (0.305, 0.51),
        ],
        32,
    )
    m.rod("brass", (0, 0, 0.489), (0, 0, 0.52), 0.35, 32)
    for j in range(25):
        a = j * 2.4
        d = rng.uniform(0.14, 0.45)
        h = 1.92 - 2 * d + rng.uniform(-0.1, 0.12)
        p = np.array([d * cos(a), d * sin(a), h])
        m.rod("leaf", (0, 0, 0.53), p, 0.009, 8)
        m.ball(
            rng.choice(["jade", "olive", "leaf", "pine"]),
            p,
            (0.027, 0.102, 0.33),
            12,
            rot(a) @ rot(2.25 * d, Y),
        )
    return m


def floor_panel():
    m = Mesh()
    rng = Random(856)
    for row in range(10):
        for col in range(2):
            m.box(
                rng.choice(["burr", "oak", "cherry"]),
                (col - 0.5, row * 0.2 - 0.9, -0.049),
                (0.997, 0.197, 0.098),
            )
    return m


def rug():
    m = Mesh()
    m.box("rug", (0, 0, 0.009), (3, 2, 0.018))
    for s in (-1, 1):
        for t, w, c in [
            (1.41, 0.04, "ochre"),
            (1.27, 0.19, "indigo"),
            (1.13, 0.022, "gold"),
        ]:
            m.box(c, (t * s, 0, 0.019), (w, 2, 0.002))
        for i in range(8):
            y = i / 4 - 0.875
            m.box("ochre", (1.27 * s, y, 0.021), (0.088, 0.088, 0.002), PI / 4)
        for i in range(4):
            m.box(
                "cherry", (0.78 * s, i * 0.5 - 0.75, 0.019), (0.22, 0.22, 0.002), PI / 4
            )
    for r, c, z in [
        (0.69, "ochre", 0.019),
        (0.64, "indigo", 0.021),
        (0.42, "wine", 0.023),
        (0.2, "sand", 0.025),
    ]:
        m.box(c, (0, 0, z), (r * 1.41, r * 1.41, 0.002), PI / 4)
    for i in range(12):
        a = TAU * i / 12
        m.box(
            "ochre",
            (0.391 * cos(a), 0.391 * sin(a), 0.025),
            (0.064, 0.064, 0.002),
            a + PI / 4,
        )
    return m


def volume():
    m = Mesh()
    for i in range(3):
        c = ["wine", "cobalt", "walnut"][i]
        r = [0.05, 0.19, -0.04][i]
        for z in (0.003, 0.043):
            m.box(c, (0, 0, i * 0.046 + z), (0.20, 0.276, 0.006), r)
        m.box("paper", (0, 0, i * 0.046 + 0.023), (0.192, 0.269, 0.035), r)
    return m


def make(
    *,
    desks=6,
    seats=36,
    lamps=18,
    cases=24,
    pendants=9,
    carpet=True,
    armillary=True,
    back=False,
):
    w = World("星盘阅览厅", [14, 20, 9.8], "双层阅览厅，南侧开敞，东侧拱窗")
    for key, label in [
        ("hall", "建筑与藻井"),
        ("stacks", "书墙"),
        ("gallery", "回廊与栏杆"),
        ("light", "黄铜灯具"),
        ("study", "阅览区"),
        ("decor", "陈列与织物"),
    ]:
        w.group(key, label)
    for key, maker in dict(
        case=library_case,
        window=window,
        column=pillar,
        rail=rail,
        desk=desk,
        banker=banker,
        seat=chair,
        chandelier=pendant,
        clock=clock,
        globe=globe,
        plant=plant,
        parquet=floor_panel,
        rug=rug,
        books=volume,
    ).items():
        w.define(key, maker)

    m = Mesh()
    m.box("walnut", (7, 19.92, 4.59), (14, 0.16, 9.18))
    m.box("limestone", (0.08, 9.92, 4.59), (0.16, 19.84, 9.18))
    w.define("wall", m)
    w.put("wall", (0, 0, 0), "hall", kind="wall", name="北墙与西墙")
    m = Mesh()
    m.box("teal", (7, 10, 9.54), (14, 20, 0.24))
    for i in range(6):
        x = 0.2 + i * 2.72
        m.box("walnut", (x, 10, 9.34), (0.24, 20, 0.26))
        m.box("gold", (x, 10, 9.208), (0.068, 20, 0.012))
    for j in range(9):
        y = 0.23 + j * 2.44
        m.box("walnut", (7, y, 9.32), (14, 0.22, 0.26))
        m.box("brass", (7, y, 9.187), (14, 0.058, 0.008))
    for i in range(5):
        for j in range(8):
            x = 0.2 + (i + 0.5) * 2.72
            y = 0.23 + (j + 0.5) * 2.44
            m.box("burr", (x, y, 9.41), (2.46, 2.2, 0.12))
            m.box("brass", (x, y, 9.35), (2.3, 2.04, 0.055))
            m.box("teal", (x, y, 9.32), (2.26, 2, 0.06))
            m.rod("gold", (x, y, 9.245), (x, y, 9.31), 0.22, 20)
    w.define("coffer", m)
    w.put("coffer", (0, 0, 0), "hall", kind="ceiling", name="金线藻井")
    m = Mesh()
    for z in (0, 4.32):
        m.box("teal", (7, 19.79, z + 1.91), (2.65, 0.086, 3.82))
        for x in (5.74, 8.26):
            m.box("brass", (x, 19.735, z + 1.915), (0.034, 0.04, 3.65))
    w.define("architecture", m)
    w.put("architecture", (0, 0, 0), "hall", kind="wall", name="木饰面")
    for i in range(7):
        for j in range(10):
            w.put(
                "parquet",
                (1 + i * 2, 1 + j * 2, 0),
                "hall",
                kind="floor",
                name="拼花木地板",
            )
    for j in range(6):
        w.put("window", (13.75, 1.64 + 3.2 * j, 0), "hall", -PI / 2, name="双层拱窗")
    m = Mesh()
    for i in (-1, 1):
        x = 7 + i * 5.59
        m.box("walnut", (x, 9, 4.17), (1.58, 18, 0.30))
        m.box("brass", (7 + i * 4.788, 9, 4.2), (0.034, 18, 0.044))
    m.box("walnut", (7, 18.88, 4.17), (12.88, 1.76, 0.3))
    m.box("brass", (7, 17.993, 4.20), (9.7, 0.034, 0.038))
    w.define("walk", m)
    w.put("walk", (0, 0, 0), "gallery", name="回廊")
    for z in (0, 4.32):
        for y in np.arange(1.35, 18.04, 2.36):
            if w.count["case"] < cases:
                w.put("case", (0.43, float(y), z), "stacks", PI / 2, name="西侧书架")
        for x in [2.03, 4.41, 9.59, 11.97]:
            if w.count["case"] < cases:
                w.put("case", (x, 19.51, z), "stacks", name="北侧书架")
    w.put("clock", (7, 19.65, 6.35), "decor", name="黄铜时钟")
    for x in (2.01, 11.99):
        for j in range(6):
            w.put("column", (x, 1.5 + 3.2 * j, 0), "gallery", name="金线木柱")
        for j in range(5):
            w.put("rail", (x, 3.1 + j * 3.2, 4.32), "gallery", PI / 2, name="铜栏杆")
    for i in range(4):
        w.put("rail", (3.31 + i * 2.46, 18.09, 4.32), "gallery", name="铜栏杆")
    rows = [3.1, 8.85, 14.6]
    if back:
        rows.reverse()
    for y in rows:
        for x in (3.97, 10.03):
            index = w.count["desk"]
            if index >= desks:
                break
            chairs = seats // desks + int(index < seats % desks)
            lights = lamps // desks + int(index < lamps % desks)
            w.put("desk", (x, y, 0), "study", name="皮面长桌")
            for j, offset in enumerate((0, -1.19, 1.19)):
                if j < lights:
                    w.put("banker", (x, y + offset, 0.797), "light", name="翡翠阅读灯")
                for s in (-1, 1):
                    if chairs <= 0:
                        break
                    chairs -= 1
                    w.put(
                        "seat",
                        (x + s * 1.134, y + offset, 0),
                        "study",
                        -s * PI / 2,
                        name="丝绒椅",
                    )
                w.put(
                    "books",
                    (x + 0.43 * (1 if offset else -1), y + offset + 0.22, 0.804),
                    "study",
                    name="精装书",
                )
    for j in range(7 if carpet else 0):
        w.put("rug", (7, 1 + j * 2, 0), "decor", name="织花地毯")
    for y in (3.2, 9.2, 15.2):
        for x in (4, 7, 10):
            if w.count["chandelier"] >= pendants:
                break
            w.put(
                "chandelier",
                (x, 12.25 if x == 7 and y == 15.2 else y, 9.16),
                "light",
                name="乳白玻璃吊灯",
            )
    if armillary:
        w.put("globe", (7, 16.62, 0), "decor", name="黄铜浑仪")
    for x in (3.9, 10.1):
        w.put("plant", (x, 17.76, 0), "decor", name="陶盆绿植")
    w.constraints.append(
        dict(
            id="aisle",
            frame="world",
            type="keep_clear",
            required=True,
            requirementId="route",
            minM=[5.7, 0, 0.03],
            maxM=[8.3, 14, 2.7],
        )
    )
    return w
