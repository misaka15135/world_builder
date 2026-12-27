"""MapBuildings-1. Street-facing businesses, logistics and night stalls, ENU m."""

from wb.parametric.kit import X, rot

from .building_parts import (
    ACCENTS,
    box,
    cable,
    canopy,
    emblem,
    entrance,
    fan,
    roof,
    row,
)


def _display(m, x, y, width, lit, frame, v, trim):
    """A recessed display window with a transom and a ledge for small displays."""
    box(m, frame, x, y - 0.065, 0.48, width, 0.15, 2.64)
    box(m, lit, x, y - 0.16, 0.62, width - 0.26, 0.065, 2.32)
    box(m, frame, x, y - 0.206, 2.53, width - 0.25, 0.073, 0.083)
    box(m, frame, x, y - 0.21, 0.62, 0.071, 0.071, 1.91)
    box(m, trim, x, y - 0.202, 0.42, width + 0.13, 0.38, 0.14)
    for i, u in enumerate(row(4, width - 0.47, x)):
        box(
            m,
            frame if i % 2 else trim,
            u,
            y - 0.287,
            0.56,
            (width - 0.62) / 4,
            0.115,
            0.23 + 0.185 * ((i + v) % 3),
        )


def _storefront(m, w, street, v, frame, trim, lit, rim, wall, *, neon=False):
    sign = [-1, 0, 1][v]
    door = sign * w * 0.273
    entrance(m, door, street, 0.14, 1.79, 2.66, frame, lit, rim)
    if sign:
        windows = [(-sign * w * 0.131, w * 0.533)]
    else:
        windows = [(s * w * 0.286, w * 0.285) for s in (-1, 1)]
    for x, span in windows:
        _display(m, x, street, span, lit, frame, v, rim)
        strips = (5 if sign else 3) if neon else (7 if sign else 5)
        canopy(m, x, street, 3.25, span + 0.33, 1.42, (trim, wall), strips)
    for s in (-1, 1):
        box(m, rim, s * (w / 2 - 0.62), street - 0.13, 0.14, 0.25, 0.36, 3.48)
    box(m, frame, 0, street - 0.18, 3.39, w - 0.69, 0.45, 0.52)
    for u in row(4 if neon else 8, w - 1.2):
        box(
            m,
            trim if u < 0 else lit,
            u,
            street - 0.423,
            3.57,
            1.83 if neon else 0.58,
            0.055,
            0.127,
        )
    box(m, rim, door, street - 0.76, 3.04, 2.42, 1.56, 0.13)


def shop(m, w, d, v):
    brick = ("tile", "brick", "patina")[v]
    wall = ("ivory", "cream", "limestone")[v]
    trim = ACCENTS["shop"][v]
    front, back = -d / 2 + 2.2, d / 2 - 0.46
    y, depth = (front + back) / 2, back - front
    high = (4.38, 7.31, 5.19)[v]
    box(m, "stone", 0, 0, 0, w, d, 0.14)
    box(m, wall, 0, y, 0.14, w - 0.84, depth, high - 0.14)
    _storefront(m, w, front, v, "ink", trim, "warm_window", brick, wall)
    # Side streets and rear alleys get shutters, a loading door and a rainwater stack.
    for s in (-1, 1):
        x = s * (w / 2 - 0.354)
        box(m, "glass", x, y, 1.21, 0.143, depth * 0.71, 1.38)
        for u in row(3, depth * 0.71, y):
            box(m, brick, x, u, 1.15, 0.219, 0.087, 1.52)
        box(m, brick, x - 0.02 * s, y, 2.65, 0.27, depth * 0.79, 0.13)
    box(m, brick, w * 0.225, back + 0.04, 0.14, 2.11, 0.113, 2.65)
    box(m, "ink", w * 0.225, back + 0.11, 0.14, 0.092, 0.088, 2.65)
    box(m, trim, w * 0.225, back + 0.122, 2.79, 2.53, 0.435, 0.147)
    for s in (-1, 1):
        box(m, "glass", w * 0.225 + s * 0.523, back + 0.117, 1.54, 0.716, 0.058, 0.93)
        box(m, "ink", w * 0.225 + s * 0.13, back + 0.148, 1.01, 0.06, 0.123, 0.36)
    box(m, "glass", -w * 0.18, back + 0.039, 1.14, w * 0.315, 0.112, 1.38)
    for u in row(3, w * 0.315, -w * 0.18):
        box(m, brick, u, back + 0.105, 1.14, 0.085, 0.121, 1.38)
    box(m, brick, -w * 0.18, back + 0.097, 1.014, w * 0.341, 0.315, 0.126)
    m.rod(
        "ink",
        (-w * 0.38, back + 0.094, 0.14),
        (-w * 0.38, back + 0.094, high),
        0.107,
        6,
    )
    box(m, brick, 0, y, high, w - 0.29, depth + 0.5, 0.21)
    if v == 1:
        box(m, brick, 0, y, 3.92, w - 0.42, depth + 0.28, 0.21)
        for x in row(4, w - 1.1):
            box(m, "glass", x, front - 0.044, 4.5, 1.96, 0.155, 2.11)
            box(m, trim, x, front - 0.2, 4.36, 2.19, 0.42, 0.175)
            box(m, wall, x, front - 0.14, 4.5, 0.082, 0.086, 2.11)
            box(m, "glass", x, back + 0.066, 4.68, 1.83, 0.15, 1.63)
        roof(m, 0, y, high + 0.21, w - 0.37, depth, 1.83, wall, brick, "ink", ribs=4)
    elif v == 2:
        # A folded workshop roof and an upright projecting blade sign.
        m.profile(
            "glass",
            [
                (-w * 0.43, high + 0.21),
                (w * 0.43, high + 0.21),
                (w * 0.43, high + 1.89),
            ],
            y,
            depth,
        )
        m.beam(
            brick,
            (-w * 0.45, y, high + 0.26),
            (w * 0.45, y, high + 2.0),
            0.18,
            depth + 0.48,
        )
        for q in (0.18, 0.63):
            box(m, "ink", -w * 0.37, front - 0.61, high + q, 0.083, 1.26, 0.112)
        box(m, trim, -w * 0.37, front - 1.31, high - 0.87, 0.15, 0.91, 1.85)
    else:
        fan(m, -w * 0.21, y + 0.37, high + 0.21, "stone", "ink", 0.98)
        box(m, wall, 0, front, high + 0.21, w - 0.53, 0.27, 0.32)
        box(m, brick, 0, front, high + 0.53, w - 0.32, 0.39, 0.104)
    x = [w * 0.2, 0, 0][v]
    base = high + 0.15 if v == 0 else 3.92
    box(m, "ink", x, front - 0.364, base - 0.46, 2.12, 0.27, 1.43)
    box(m, trim, x, front - 0.516, base - 0.36, 1.94, 0.073, 1.23)
    emblem(m, x, front - 0.5525, base + 0.21, 0.59, "warm_window", v)
    for sign in (-1, 1):
        x = sign * w * 0.383
        box(m, brick, x, front - 1.69, 0.14, 0.67, 0.54, 0.61)
        m.ball("pine", (x, front - 1.69, 1), (0.43, 0.36, 0.4), 8, flat=True)


def warehouse(m, w, d, v):
    wall = ("mist", "stone", "brick")[v]
    edge = ("steel", "ink", "pine")[v]
    panel = ("slate", "zinc", "slate")[v]
    trim = ACCENTS["warehouse"][v]
    front, back = -d / 2 + 2.91, d / 2 - 0.52
    y, depth = (front + back) / 2, back - front
    h = (5.41, 6.72, 5.99)[v]
    box(m, "slate", 0, 0, 0, w, d, 0.18)
    box(m, wall, 0, y, 0.18, w - 1.12, depth, h - 0.18)
    box(m, edge, 0, y, h, w - 0.78, depth + 0.46, 0.23)
    bays = (2, 3, 2)[v]
    dock = -2.29
    for i, x in enumerate(row(bays, w - 6.61, dock)):
        span = (w - 6.61) / bays - 0.74
        box(m, edge, x, front - 0.079, 0.18, span, 0.2, 4.33)
        box(m, panel, x, front - 0.212, 0.18, span - 0.34, 0.11, 4.15)
        for k in range(6):
            box(m, edge, x, front - 0.283, 0.62 + k * 0.58, span - 0.38, 0.04, 0.055)
        box(m, "glass", x, front - 0.309, 2.62, span - 0.59, 0.073, 0.52)
        for u in row(3, span * 0.93, x):
            box(m, trim, u, front - 0.36, 2.62, 0.074, 0.063, 0.52)
        for s in (-1, 1):
            # Rubber buffers and high-contrast bollards.
            u = x + s * (span / 2 - 0.26)
            box(m, trim, u, front - 1.44, 0.18, 0.207, 0.207, 1.16)
            box(m, edge, u, front - 1.44, 0.87, 0.221, 0.221, 0.195)
        for k in range(i + 1):
            box(
                m, trim, x + 0.26 * (k - i / 2), front - 0.052, 4.64, 0.141, 0.129, 0.38
            )
    box(m, edge, dock, front - 1.04, 5.04, w - 6.23, 2.39, 0.158)
    for x in row(bays + 1, (w - 6.1) * (bays + 1) / bays, dock):
        m.beam(trim, (x, front - 0.29, 3.88), (x, front - 1.89, 5.04), 0.142)
    guest = w / 2 - 3
    entrance(m, guest, front, 0.18, 1.76, 2.57, edge, "sky", trim)
    box(m, edge, guest, front - 0.77, 3.08, 3.78, 1.72, 0.201)
    box(m, "glass", guest, front - 0.091, 3.78, 3.57, 0.21, 0.89)
    # Side-access shutter with diagonal hazard markings on the service wall.
    x = -w * 0.27
    box(m, edge, x, back + 0.149, 0.18, 4.14, 0.248, 3.55)
    box(m, panel, x, back + 0.283, 0.18, 3.79, 0.084, 3.34)
    for k in range(4):
        box(m, edge, x, back + 0.34, 0.86 + 0.59 * k, 3.77, 0.04, 0.052)
    for s in (-1, 1):
        for k in range(3):
            m.beam(
                trim,
                (x + 1.98 * s - 0.084, back + 0.289, 0.49 + k * 0.502),
                (x + 1.98 * s + 0.084, back + 0.289, 0.73 + k * 0.502),
                0.114,
                0.064,
            )
    for s in (-1, 1):
        x = s * (w / 2 - 0.52)
        box(m, "glass", x, y, h - 1.67, 0.18, depth - 0.49, 1.21)
        box(m, trim, x, y, h - 1.84, 0.24, depth - 0.32, 0.17)
        for u in row(7, depth, y):
            box(m, edge, x, u, 0.18, 0.27, 0.116, h - 0.18)
        box(m, "glass", s * w * 0.244, back + 0.04, h - 1.88, w * 0.418, 0.138, 1.35)
        for xx in row(5, w * 0.444, s * w * 0.244):
            box(m, edge, xx, back + 0.106, 0.18, 0.15, 0.23, h - 0.18)
    z = h + 0.23
    if v == 1:
        # North-light serrations with glazed vertical clerestories.
        span = (w - 0.83) / 3
        for x in row(3, w - 0.83):
            m.profile(
                panel,
                [(x - span / 2, z), (x + span / 2, z), (x - span / 2, z + 2.155)],
                y,
                depth,
            )
            m.beam(
                edge,
                (x - span / 2, y, z + 2.26),
                (x + span / 2, y, z + 0.108),
                0.201,
                depth + 0.58,
            )
            box(m, "sky", x - span / 2 - 0.049, y, z + 0.18, 0.112, depth - 0.16, 1.92)
            for u in row(4, depth, y):
                box(m, edge, x - span / 2 - 0.08, u, z + 0.19, 0.18, 0.135, 1.92)
    else:
        n = 1 if not v else 2
        span = (w - 0.68) / n
        for x in row(n, w - 0.68):
            roof(m, x, y, z, span, depth, 2.68, wall, panel, edge, ribs=5)
            box(m, "glass", x, front - 0.062, z + 0.44, span * 0.42, 0.14, 0.89)
    # An independent flue catches light against the sawtooth skyline.
    x, yy = w * 0.366, back - 0.82
    m.rod(edge, (x, yy, z), (x, yy, z + 4.24), 0.41, 8, 0.324)
    m.rod(trim, (x, yy, z + 4.24), (x, yy, z + 4.56), 0.41, 8)


def neon_block(m, w, d, v):
    wall = ("midglass", "asphalt", "indigo")[v]
    frame = ("steel", "slate", "zinc")[v]
    neon = ACCENTS["neonBlock"][v]
    hot = ("neon_cyan", "neon_mint", "neon_violet")[v]
    front, back = -d / 2 + 2.56, d / 2 - 0.57
    y, depth = (front + back) / 2, back - front
    h = 4.11
    box(m, "asphalt", 0, 0, 0, w, d, 0.14)
    box(m, wall, 0, y, 0.14, w - 1, depth, h - 0.14)
    _storefront(m, w, front, v, "ink", neon, "warm_window", frame, wall, neon=True)
    box(m, "ink", -w * 0.139, back + 0.081, 0.14, w * 0.257, 0.2, 2.97)
    box(m, frame, -w * 0.139, back + 0.214, 0.14, w * 0.228, 0.134, 2.69)
    box(m, hot, -w * 0.139, back + 0.297, 2.61, w * 0.218, 0.074, 0.101)
    box(m, "ink", w * 0.125, back + 0.111, 1.24, w * 0.223, 0.265, 1.43)
    box(m, neon, w * 0.125, back + 0.258, 1.43, w * 0.199, 0.078, 0.152)
    n = (2, 4, 3)[v]
    for i in range(n):
        z = h + i * 3.13
        box(m, frame, 0, y - 0.08, z, w - 0.68, depth + 0.54, 0.236)
        box(m, wall, 0, y, z + 0.236, w - 1, depth, 2.894)
        box(m, "ink", 0, front - 0.062, z + 0.69, w - 1.34, 0.16, 1.97)
        for j, x in enumerate(row(5, w - 1.49)):
            color = (hot if i % 2 else neon) if (j + i + v) % 4 == 1 else "glass"
            box(m, color, x, front - 0.164, z + 0.84, (w - 1.9) / 5 - 0.16, 0.132, 1.63)
        box(
            m, hot if i % 2 else neon, 0, front - 0.379, z + 0.23, w - 0.92, 0.12, 0.088
        )
        box(m, "glass", 0, back + 0.035, z + 0.87, w - 1.92, 0.128, 1.68)
        for s in (-1, 1):
            x = s * (w / 2 - 0.47)
            box(m, "ink", x, y, z + 0.68, 0.167, depth - 0.53, 2.08)
            box(m, "glass", x + 0.1 * s, y, z + 0.823, 0.107, depth - 0.86, 1.69)
            box(
                m,
                neon if s > 0 else hot,
                x + s * 0.12,
                y,
                z + 0.66,
                0.161,
                depth - 0.5,
                0.108,
            )
    top = h + n * 3.13
    box(m, frame, 0, y, top, w - 0.34, depth + 0.76, 0.37)
    for s in (-1, 1):
        for u in row(3, depth - 0.64, y):
            box(m, frame, s * (w / 2 - 0.23), u, 1, 0.179, 0.216, top - 1)
        box(m, "ink", s * w * 0.281, back + 0.16, 0.14, 0.26, 0.366, top)
    # Tangled service drops curve over the shopfront on two independent feeds.
    for s in (-1, 1):
        x = s * (w * 0.5 - 0.49)
        box(m, frame, x, front - 1.97, 0.14, 0.145, 0.145, 6.63)
        box(m, "ink", x, front - 1.97, 6.07, 0.086, 0.872, 0.08)
    for i in range(2):
        yy = front - 1.74 - i * 0.43
        cable(
            m,
            "ink",
            (-w / 2 + 0.49, yy, 6.16),
            (w / 2 - 0.49, yy, 6.16),
            1.25 - i * 0.46,
            6,
            0.048,
        )
    # Independent vertical blade and a wide roof billboard use geometric glyphs.
    x = (-0.345, 0.344, -0.32)[v] * w
    q = front - 0.948
    for z in (4.93, top - 1.29):
        box(m, frame, x, front - 0.47, z, 0.24, 1.03, 0.148)
    box(m, "ink", x, q, 4.16, 1.91, 0.375, top - 3.54)
    box(m, hot, x + 0.8, q - 0.205, 4.39, 0.081, 0.068, top - 4.11)
    for i in range(n + 1):
        emblem(
            m,
            x - 0.052,
            q - 0.1875,
            5.17 + i * (top - 5.49) / n,
            0.648,
            neon if i % 2 else hot,
            (v + i) % 3,
        )
    tower_x = -x * 0.65
    box(m, wall, tower_x, y + 0.51, top + 0.37, w * 0.45, depth * 0.71, 2.66 + v * 1.15)
    z = top + 2.99 + v * 1.15
    box(m, frame, tower_x, y + 0.51, z, w * 0.468, depth * 0.734, 0.24)
    for s in (-1, 1):
        box(
            m,
            frame,
            tower_x + s * w * 0.132,
            front + 0.48,
            top + 0.37,
            0.179,
            0.21,
            1.19,
        )
    box(m, "ink", tower_x, front + 0.48, top + 1.56, w * 0.481, 0.32, 2.31)
    for i, xx in enumerate(row(3, w * 0.44, tower_x)):
        emblem(
            m, xx, front + 0.32, top + 2.75, 0.883, hot if i == 0 else neon, (i + v) % 3
        )
    fan(m, x, y, top + 0.37, frame, "ink", 1.31)
    m.rod(frame, (tower_x, y + 1, z + 0.24), (tower_x, y + 1, z + 4.73), 0.093, 6)
    m.rod(hot, (tower_x, y + 1, z + 4.73), (tower_x, y + 1, z + 5.26), 0.101, 6)


def market(m, w, d, v):
    cloth = ("wine", "teal", "orange")[v]
    light = ACCENTS["market"][v]
    frame = ("walnut", "ink", "walnut")[v]
    front = -d / 2 + 0.77
    back = d / 2 - 0.41
    box(m, frame, 0, 0, 0, w, d, 0.112)
    for s in (-1, 1):
        for y in (front, back):
            box(m, frame, s * (w / 2 - 0.34), y, 0.112, 0.144, 0.144, 2.48)
        box(
            m,
            "oak",
            s * (w / 2 - 0.34),
            (front + back) / 2,
            2.59,
            0.19,
            back - front + 0.35,
            0.17 if v == 2 else 0.095,
        )
    box(m, cloth, 0, back, 0.24, w - 0.79, 0.078, 2.29)
    for t in (0, 1):
        box(m, frame, 0, back + 0.063, 0.31 + t * 2.013, w - 0.74, 0.087, 0.104)
    for u in row(5, w - 0.76):
        box(m, frame, u, back + 0.064, 0.41, 0.051, 0.121, 1.916)
    for z in (1.08, 1.73):
        box(m, frame, 0, back - 0.28, z, w - 0.66, 0.47, 0.12)
        for i, u in enumerate(row(6, w - 0.9)):
            box(
                m,
                ("oak", "ivory", light)[(v + i) % 3],
                u,
                back - 0.28,
                z + 0.12,
                0.39,
                0.28,
                0.30 + 0.05 * (i % 3),
            )
    box(m, frame, 0, front, 0.112, w - 0.93, 0.83, 0.92)
    box(m, "oak", 0, front, 1.032, w - 0.62, 0.91, 0.105)
    for u in row(8, w - 1.04):
        box(m, cloth, u, front - 0.451, 0.231, (w - 1.33) / 8, 0.091, 0.679)
    box(m, light, 0, front - 0.495, 0.88, w - 0.96, 0.038, 0.052)
    if v == 2:
        roof(
            m,
            0,
            (front + back) / 2,
            2.76,
            w - 0.35,
            back - front + 0.18,
            0.89,
            cloth,
            frame,
            light,
        )
    else:
        box(
            m,
            "oak",
            0,
            back if v == 0 else front,
            2.67,
            w - 0.53,
            0.143,
            0.368 if v == 0 else 0.316,
        )
        for i, u in enumerate(row(9, w - 0.2)):
            color = cloth if (i + v) % 2 else "ivory"
            m.box(
                color,
                (u, 0, 2.87),
                ((w - 0.2) / 9, d - 0.18, 0.108),
                rot(0.113 if v == 0 else -0.113, X),
            )
            box(
                m,
                color,
                u,
                -d / 2 + 0.116,
                2.87 + (0.054 * d if v else -0.054 * d) - 0.336,
                (w - 0.2) / 9,
                0.096,
                0.336,
            )
    box(m, frame, 0, front, 2.322, w - 0.397, 0.19, 0.216)
    for i, u in enumerate(row(5, w - 0.72)):
        box(m, frame, u, front, 2.102, 0.038, 0.038, 0.22)
        m.turn(
            "warm_window" if i % 2 else light,
            (u, front, 1.694),
            [(0.107, 0), (0.195, 0.095), (0.195, 0.30), (0.107, 0.408)],
            8,
        )
    for j, u in enumerate(row(3, w - 1.06)):
        if v == 0:
            box(m, "oak", u, front, 1.137, 0.97, 0.62, 0.139)
            for t in (-1, 0, 1):
                m.ball(
                    ("orange", "sage", "red")[j],
                    (u + t * 0.275, front, 1.396),
                    (0.14, 0.19, 0.17),
                    6,
                    flat=True,
                )
        elif v == 1:
            for t in (-1, 1):
                m.turn(
                    "ivory" if t < 0 else light,
                    (u + t * 0.183, front, 1.137),
                    [(0.101, 0), (0.142, 0.25), (0.075, 0.318), (0.075, 0.394)],
                    7,
                )
        else:
            m.turn(
                "ivory" if j % 2 else "oak",
                (u, front, 1.137),
                [(0.185, 0), (0.32, 0.201), (0.32, 0.251), (0.091, 0.36)],
                9,
            )
    x = w * (0.22 if v else -0.22)
    sign_y = front - 0.34 if v == 2 else -d / 2 + 0.264
    bottom = 2.61 if v != 1 else 3.034
    box(m, frame, x, sign_y, bottom, 1.48, 0.133, 0.88)
    emblem(m, x, sign_y - 0.0665, bottom + 0.44, 0.366, light, v)
