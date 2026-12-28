"""SportsFields-1. Static equipment and simplified netting, RH ENU metres.

The playing surface is +0.12 m above a site's local ground. The long axis
is X. Equipment is dimensioned independently of the outer ground rectangle.
"""

from math import cos, sin, tau

from wb.parametric.kit import Z

DECK = 0.12


def goal(m, side, end, width):
    """Two uprights, crossbar, rear braces and a three-sided raked net."""
    x = side * end
    a = width / 2
    b = DECK
    top = b + 2.47
    back = x + side * 1.72
    mid = x + side * 0.91
    for s in (-1, 1):
        y = s * (a + 0.04)
        m.rod("white@门柱", (x, y, b - 0.01), (x, y, top), 0.04, 10)
        m.beam("silver@球门底框", (x, y, b + 0.026), (back, y, b + 0.026), 0.06)
        m.beam("white@球门支架", (x, y, top - 0.04), (mid, y, top - 0.04), 0.057)
        m.beam("silver@球门支架", (mid, y, top - 0.04), (back, y, b + 0.026), 0.055)
        for j in range(1, 6):
            u = x + (mid - x) * j / 6
            m.beam("linen@侧网", (u, y, b), (u, y, top - 0.04), 0.017)
    m.rod("white@横梁", (x, -a - 0.08, top), (x, a + 0.08, top), 0.03, 12)
    m.beam(
        "silver@后框", (back, -a - 0.04, b + 0.025), (back, a + 0.04, b + 0.025), 0.05
    )
    m.beam(
        "silver@后框", (mid, -a - 0.04, top - 0.04), (mid, a + 0.04, top - 0.04), 0.05
    )
    for j in range(1, 29):
        y = (a + 0.04) * (j / 14 - 1)
        m.beam("linen@顶网", (x, y, top - 0.012), (mid, y, top - 0.04), 0.017)
        m.beam("linen@球门后网", (mid, y, top - 0.04), (back, y, b + 0.026), 0.017)
    for j in range(1, 10):
        u = back + (mid - back) * j / 10
        z = b + 0.026 + (top - 0.04 - b - 0.026) * j / 10
        m.beam("linen@球门后网", (u, -a - 0.04, z), (u, a + 0.04, z), 0.017)
        for s in (-1, 1):
            y = s * (a + 0.04)
            m.beam("linen@侧网", (x, y, z), (u, y, z), 0.017)


def basket(m, side, end):
    """Steel cantilever and padded support. Rim top 3.05 m above the court."""
    p = side * (end + 1.03)
    board = side * (end - 1.20)
    rim = side * (end - 1.575)
    z = DECK
    m.box("slate@锚座", (p, 0, z + 0.06), (0.65, 0.91, 0.13))
    m.box("silver@支柱", (p, 0, z + 1.76), (0.16, 0.19, 3.36))
    m.box("cobalt@防撞软垫", (p, 0, z + 0.97), (0.35, 0.41, 1.78))
    m.beam("silver@挑臂", (p, 0, z + 3.38), (board, 0, z + 3.38), 0.13, 0.21)
    m.beam("steel@斜撑", (p, 0, z + 2.05), (board + side * 0.38, 0, z + 3.36), 0.114)
    for s in (-1, 1):
        m.beam("silver@背板框架", (p, 0, z + 3.31), (board, s * 0.7, z + 3.85), 0.06)
    m.box("sky@篮板", (board, 0, z + 3.475), (0.074, 1.80, 1.05))
    for sy, base, h, color in (
        (1.80, 2.95, 1.05, "white@篮板包边"),
        (0.59, 3.04, 0.45, "navy@瞄准框"),
    ):
        for s in (-1, 1):
            x = board - side * 0.041
            m.box(color, (x, s * (sy / 2 - 0.024), z + base + h / 2), (0.022, 0.048, h))
            m.box(
                color,
                (x, 0, z + base + h / 2 + s * (h / 2 - 0.024)),
                (0.022, sy - 0.096, 0.048),
            )
    m.box("orange@篮圈托架", (board - side * 0.098, 0, z + 3.009), (0.20, 0.20, 0.062))
    m.arc("orange@篮圈", (rim, 0, z + 3.035), 0.238, 0.026, 0.03, tau, 24, axis=Z)
    for j in range(12):
        a = j * tau / 12
        base = (rim + 0.135 * cos(a + tau / 24), 0.135 * sin(a + tau / 24), z + 2.61)
        for t in (a, a + tau / 12):
            m.beam(
                "white@篮网",
                base,
                (rim + 0.238 * cos(t), 0.238 * sin(t), z + 3.03),
                0.014,
            )
    m.arc("white@篮网", (rim, 0, z + 2.614), 0.135, 0.016, 0.015, tau, 12, axis=Z)


def net(m, tennis):
    """A tensioned net with centre sag, end posts and visible upper band."""
    half = 6.40 if tennis else 5.44
    z = DECK
    top = 1.07 if tennis else 2.43
    sag = 0.156 if tennis else 0.014
    bottom = 0.025 if tennis else 1.43
    post = 1.10 if tennis else 2.56
    for side in (-1, 1):
        y = side * half
        m.rod("slate@网柱底座", (0, y, z - 0.01), (0, y, z + 0.10), 0.181, 10)
        m.rod("steel@球网立柱", (0, y, z + 0.07), (0, y, z + post), 0.075, 10)
        m.box("silver@张紧器", (0, y + side * 0.09, z + top * 0.7), (0.11, 0.10, 0.18))
        if not tennis:
            m.rod("cobalt@立柱护套", (0, y, z + 0.09), (0, y, z + 1.55), 0.145, 10)
            for i in range(8):
                m.rod(
                    ("white@标志杆", "red@标志杆")[i % 2],
                    (0, side * 4.5, z + top - 0.04 + i * 0.105),
                    (0, side * 4.5, z + top + 0.065 + i * 0.105),
                    0.024,
                    8,
                )

    def height(y):
        return top - sag * (1 - (y / half) ** 2)

    bands = 9
    for line in range(bands + 1):

        def point(j, line=line):
            y = half * (j / 5 - 1)
            h = bottom + (height(y) - bottom) * line / bands
            return (0, y, z + h - (0.034 if line == bands else 0))

        for j in range(10):
            if line == bands:
                m.beam("white@上沿织带", point(j), point(j + 1), 0.048, 0.067)
            else:
                m.beam("night@横向网绳", point(j), point(j + 1), 0.013)
    for j in range(1, 72):
        y = half * (j / 36 - 1)
        m.box(
            "night@纵向网绳",
            (0, y, z + (bottom + height(y)) / 2 - 0.012),
            (0.014, 0.014, height(y) - bottom - 0.024),
        )
    if tennis:
        m.box("white@网心带", (0, 0, z + height(0) / 2), (0.046, 0.054, height(0)))
