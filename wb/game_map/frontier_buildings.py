"""MapBuildings-1. Timber boardwalks and mine structures, local ENU metres."""

from math import cos, pi, sin

from wb.parametric.kit import TAU, X, rot

from .building_parts import ACCENTS, box, cable, emblem, roof, row


def _window(m, x, y, z, width, height, frame, light, shutters=False):
    box(m, frame, x, y - 0.058, z, width + 0.18, 0.144, height + 0.17)
    box(m, light, x, y - 0.144, z + 0.075, width, 0.063, height)
    box(m, frame, x, y - 0.187, z + 0.077, 0.062, 0.062, height)
    box(m, frame, x, y - 0.187, z + height * 0.64, width, 0.056, 0.066)
    box(m, frame, x, y - 0.196, z - 0.037, width + 0.39, 0.261, 0.122)
    if shutters:
        for s in (-1, 1):
            u = x + s * (width / 2 + 0.295)
            box(m, "walnut", u, y - 0.11, z + 0.06, 0.38, 0.149, height)
            for t in (0.16, 0.87):
                box(m, frame, u, y - 0.199, z + t * height, 0.38, 0.049, 0.093)


def _boardwalk(m, w, d, a, front, back, wall):
    # A restrained dirt apron makes the individual foundation easy to place
    # on terraced game-map plots.
    box(m, "loam", 0, 0, 0, w, d, 0.065)
    here = -d / 2
    box(
        m,
        "walnut",
        0,
        (back + here + 0.63) / 2,
        0.065,
        a + 0.34,
        back - here - 0.63,
        0.288,
    )
    box(m, "oak", 0, here + 0.195, 0.065, 2.55, 0.36, 0.133)
    box(m, "oak", 0, here + 0.489, 0.065, 2.55, 0.268, 0.262)
    depth = front - here - 0.62
    for y in row(7, depth, front - depth / 2):
        box(m, "oak", 0, y, 0.353, a + 0.407, depth / 7 - 0.014, 0.097)
    box(m, wall, 0, front + 0.064, 0.352, a, 0.128, 0.099)


def _siding(m, x, front, back, width, bottom, height, color, post):
    y = (front + back) / 2
    d = back - front
    box(m, color, x, y, bottom, width, d, height)
    for s in (-1, 1):
        for end in (front, back):
            box(m, post, x + s * (width / 2 - 0.036), end, bottom, 0.182, 0.184, height)
        for yy in row(4, d, y):
            box(m, post, x + s * width / 2, yy, bottom, 0.112, 0.091, height)
        box(
            m,
            "ink",
            x + s * (width / 2 + 0.043),
            y,
            bottom + 0.88,
            0.119,
            d * 0.48,
            1.19,
        )
        for yy in row(4, d * 0.48, y):
            box(
                m,
                "oak",
                x + s * (width / 2 + 0.128),
                yy,
                bottom + 0.88,
                0.087,
                0.066,
                1.19,
            )
        box(
            m,
            post,
            x + s * (width / 2 + 0.072),
            y,
            bottom + 0.76,
            0.247,
            d * 0.50,
            0.138,
        )
    for u in row(7, width, x):
        box(m, post, u, back + 0.065, bottom, 0.104, 0.137, height)
    for zz in (0.095, height - 0.24):
        box(m, post, x, y, bottom + zz, width + 0.244, d + 0.244, 0.169)


def _rear_light(m, x, y, z, w, frame, pane):
    """Small paired sash with a projecting sill on the rear wall."""
    box(m, frame, x, y + 0.091, z, w + 0.16, 0.2, 1.43)
    box(m, pane, x, y + 0.206, z + 0.082, w, 0.071, 1.26)
    box(m, frame, x, y + 0.255, z + 0.082, 0.093, 0.096, 1.26)
    box(m, frame, x, y + 0.173, z - 0.131, w + 0.33, 0.34, 0.153)


def _porch(m, a, y, z, h, trim, n):
    for i, x in enumerate(row(n, a * n / (n - 1))):
        box(m, "walnut", x, y, z, 0.173, 0.173, h)
        box(m, trim, x, y, z, 0.312, 0.312, 0.406)
        box(m, trim, x, y, z + h - 0.224, 0.294, 0.256, 0.167)
        for s in (-1, 1):
            if i == 0 and s < 0 or i == n - 1 and s > 0:
                continue
            m.beam(
                "oak",
                (x, y, z + h - 0.87),
                (x + 0.61 * s, y, z + h - 0.164),
                0.116,
                0.143,
            )
    box(m, "walnut", 0, y, z + h - 0.164, a + 0.33, 0.225, 0.164)


def _chimney(m, x, y, base, height):
    box(m, "brick", x, y, base, 0.732, 0.79, height)
    box(m, "walnut", x, y, base + height, 0.888, 0.945, 0.144)
    box(m, "ink", x, y, base + height + 0.144, 0.48, 0.55, 0.086)


def _wheel(m, x, y, z, r, rim, hub, spokes=8):
    m.arc(rim, (x, y, z), r, r * 0.13, 0.151, TAU, 16)
    for i in range(spokes // 2):
        dx, dz = r * cos(i * TAU / spokes), r * sin(i * TAU / spokes)
        m.beam(hub, (x - dx, y, z - dz), (x + dx, y, z + dz), r * 0.079, 0.083)
    m.rod(rim, (x, y - 0.14, z), (x, y + 0.14, z), r * 0.183, 8)


def saloon(m, w, d, v):
    wall = ("burr", "oak", "cherry")[v]
    trim = ACCENTS["saloon"][v]
    a = w - 1.1
    front, back = -d / 2 + 2.68, d / 2 - 0.55
    y, depth = (front + back) / 2, back - front
    edge = -d / 2 + 0.928
    _boardwalk(m, w, d, a, front, back, wall)
    _siding(m, 0, front, back, a, 0.353, 6.15, wall, "walnut")
    for s in (-1, 1):
        _rear_light(m, s * a * 0.272, back, 4.065, 1.87, "ash", "warm_window")
    box(m, trim, 0, back + 0.122, 0.353, 1.44, 0.159, 2.52)
    roof(m, 0, y, 6.50, a + 0.52, depth, 1.49 + v * 0.21, wall, "walnut", "ash", ribs=3)
    _porch(m, a - 0.18, edge, 0.45, 2.85, "ash", 4 if v != 1 else 6)
    box(
        m,
        trim,
        0,
        (front + edge) / 2 - 0.135,
        3.3,
        a + 0.58,
        front - edge + 0.32,
        0.218,
    )
    box(m, "ash", 0, edge - 0.293, 3.34, a + 0.61, 0.141, 0.103)
    for s in (-1, 1):
        _window(m, s * a * 0.31, front, 1.07, a * 0.215, 1.43, "ash", "warm_window")
        m.rod(
            "ink",
            (s * 1.30, front - 0.229, 2.56),
            (s * 1.3, front - 0.229, 3.31),
            0.042,
            6,
        )
        box(m, "warm_window", s * 1.30, front - 0.229, 2.271, 0.253, 0.231, 0.339)
        box(m, "ink", s * 1.30, front - 0.229, 2.219, 0.284, 0.255, 0.069)
    box(m, "ink", 0, front - 0.071, 0.45, 2.004, 0.186, 2.42)
    # Paired half-height swinging doors, shaped head rails and recessed slats.
    for s in (-1, 1):
        box(m, "ash", s * 1.043, front - 0.23, 0.45, 0.164, 0.182, 2.481)
        box(m, "oak", s * 0.453, front - 0.224, 0.78, 0.852, 0.144, 1.385)
        m.profile(
            "oak",
            sorted([(0.027 * s, 2.165), (0.879 * s, 2.165)])
            + sorted([(0.027 * s, 2.243), (0.879 * s, 2.573)], reverse=True),
            front - 0.224,
            0.144,
        )
        for k in range(6):
            box(
                m,
                "walnut",
                s * 0.453,
                front - 0.317,
                0.94 + k * 0.197,
                0.612,
                0.069,
                0.084,
            )
    box(m, "ash", 0, front - 0.215, 2.931, 2.34, 0.179, 0.127)
    for x in row(4, a - 0.23):
        _window(m, x, front, 3.893, 1.19, 1.76, "walnut", "warm_window")
    for x in row(17, a):
        box(m, trim, x, edge, 3.518, 0.078, 0.093, 0.881)
    box(m, "ash", 0, edge, 4.399, a + 0.23, 0.18, 0.108)
    for s in (-1, 1):
        box(
            m, "ash", s * a * 0.5, (front + edge) / 2, 4.399, 0.124, front - edge, 0.105
        )
        box(m, trim, s * a * 0.5, front - 0.396, 3.518, 0.112, 0.112, 2.618)
    # False fronts vary independently from the real shingle roof behind them.
    box(m, trim, 0, front - 0.202, 6.157, a + 0.38, 0.39, 0.428)
    if v == 0:
        box(m, wall, 0, front - 0.144, 6.585, a, 0.31, 0.88)
        box(m, wall, 0, front - 0.144, 7.465, a * 0.59, 0.31, 1.35)
        box(m, "ash", 0, front - 0.144, 8.815, a * 0.608, 0.39, 0.151)
        for s in (-1, 1):
            box(m, "ash", s * a * 0.402, front - 0.144, 7.465, a * 0.217, 0.369, 0.161)
    elif v == 1:
        points = [
            (a * 0.494 * cos(k * pi / 12), 6.585 + 2.519 * sin(k * pi / 12))
            for k in range(13)
        ]
        m.profile(wall, points, front - 0.144, 0.315)
        for left, right in zip(points, points[1:]):
            m.beam(
                "ash",
                (left[0], front - 0.177, left[1]),
                (right[0], front - 0.177, right[1]),
                0.14,
                0.366,
            )
    else:
        box(m, wall, 0, front - 0.137, 6.585, a, 0.328, 1.809)
        box(m, "ash", 0, front - 0.137, 8.394, a + 0.29, 0.397, 0.24)
        for s in (-1, 1):
            box(m, trim, s * a * 0.422, front - 0.23, 6.585, 0.499, 0.55, 2.39)
            box(m, "ash", s * a * 0.422, front - 0.23, 8.975, 0.634, 0.67, 0.185)
    box(m, "walnut", 0, front - 0.399, 6.791, a * 0.62, 0.252, 1.417)
    box(m, trim, 0, front - 0.544, 6.914, a * 0.59, 0.092, 1.169)
    emblem(m, 0, front - 0.59, 7.486, 0.61, "ash", v)
    for s in (-1, 1):
        for zz in (7.328, 7.594):
            box(m, "ash", s * a * 0.184, front - 0.62, zz, a * 0.162, 0.092, 0.075)
    _chimney(m, a * 0.277, back - 1, 6.46, 2.72)


def cabin(m, w, d, v):
    wall = ("burr", "walnut", "oak")[v]
    trim = ACCENTS["cabin"][v]
    a = w - 1.06
    front, back = -d / 2 + 2.07, d / 2 - 0.49
    y, depth = (front + back) / 2, back - front
    h = (3.19, 3.96, 3.41)[v]
    _boardwalk(m, w, d, a, front, back, wall)
    _siding(m, 0, front, back, a, 0.353, h, wall, "walnut")
    for s in (-1, 1):
        _rear_light(m, s * a * 0.245, back, 1.176, 1.145, "oak", "warm_window")
    for zz in (1, 1.28, 1.56):
        box(m, trim, 0, back + 0.048, h + zz - 0.42, 0.861, 0.121, 0.117)
    z = 0.353 + h
    pitch = (2.09, 1.87, 2.97)[v]
    roof(m, 0, y, z, a + 0.586, depth, pitch, wall, trim, "walnut", ribs=4)
    for t in range(1, 10):
        box(m, "walnut", 0, front - 0.035, 0.43 + t * h / 10, a - 0.23, 0.077, 0.041)
    x = (-1.01, 0, 0.978)[v]
    box(m, trim, x, front - 0.136, 0.45, 1.364, 0.164, 2.24)
    for u in row(5, 1.129, x):
        box(m, "oak", u, front - 0.232, 0.48, 0.212, 0.087, 2.14)
    for zz in (0.78, 2.209):
        box(m, "walnut", x, front - 0.299, zz, 1.14, 0.07, 0.117)
    box(m, "ink", x + 0.406, front - 0.319, 1.27, 0.153, 0.12, 0.163)
    for s in (-1, 1):
        _window(
            m,
            s * 2.3 + x * 0.32,
            front,
            1.182,
            0.934,
            1.166,
            "ash",
            "warm_window",
            True,
        )
    _window(m, 0, front, z + 0.192, 0.927, 0.803, "ash", "ink")
    edge = -d / 2 + 0.886
    _porch(m, a - 0.19, edge, 0.45, 2.36, "oak", 4)
    m.box(
        trim,
        (0, (front + edge) / 2 - 0.167, 2.971),
        (a + 0.52, front - edge + 0.66, 0.216),
        rot(0.283, X),
    )
    _chimney(m, (1 if v == 1 else -1) * a * 0.318, y + 0.57, z - 0.45, pitch + 0.87)
    _wheel(
        m, (-1 if v == 2 else 1) * a * 0.417, edge - 0.235, 1.022, 0.573, "ink", "oak"
    )
    if v == 1:
        # A rain barrel below the porch eaves, away from the swing of the door.
        u = -a * 0.351
        m.turn(
            "oak",
            (u, edge + 0.43, 0.45),
            [(0.383, 0), (0.422, 0.53), (0.383, 1.025)],
            12,
        )
        for level in (0.61, 1.19):
            m.rod(
                "ink",
                (u, edge + 0.43, level),
                (u, edge + 0.43, level + 0.067),
                0.44,
                12,
            )


def barn(m, w, d, v):
    wall = ACCENTS["barn"][v]
    a = w - 0.96
    front, back = -d / 2 + 1.11, d / 2 - 0.6
    y, b = (front + back) / 2, back - front
    h = (4.88, 5.27, 5.72)[v]
    pitch = (3.36, 4.22, 3.1)[v]
    box(m, "loam", 0, 0, 0, w, d, 0.117)
    _siding(m, 0, front, back, a, 0.117, h, wall, "walnut")
    z = h + 0.117
    roof(
        m,
        0,
        y,
        z,
        a + 0.48,
        b,
        pitch,
        wall,
        "slate",
        "ash",
        fold=(0.64, 0.47, 0)[v],
        ribs=3,
    )
    _rear_light(m, 0, back, z - 0.281, 1.813, "ash", "ink")
    box(m, "walnut", 0, back + 0.134, 0.117, a * 0.49, 0.176, 3.88)
    for s in (-1, 1):
        u = s * a * 0.117
        box(m, "burr", u, back + 0.241, 0.117, a * 0.223, 0.133, 3.62)
        for zz in (0.256, 3.361):
            box(m, "ash", u, back + 0.323, zz, a * 0.219, 0.088, 0.144)
        m.beam(
            "ash",
            (u + s * a * 0.091, back + 0.344, 0.386),
            (u - s * a * 0.091, back + 0.344, 3.41),
            0.154,
            0.115,
        )
    for s in (-1, 1):
        side = s * (a / 2 + 0.135)
        for yy in row(6, b, y):
            box(m, "ash", side, yy, 0.117, 0.152, 0.174, h)
        for zz in (0.45, h - 0.38):
            box(m, "ash", side, y, zz, 0.14, b, 0.212)
        for t in row(4, a * 0.245, s * a * 0.35):
            box(m, "walnut", t, front - 0.113, 0.117, 0.06, 0.098, h)
    door = a * 0.433
    box(m, "ink", 0, front - 0.163, 0.117, door + 0.45, 0.204, 3.969)
    box(m, "ash", 0, front - 0.298, 4.086, door + 0.65, 0.259, 0.234)
    for s in (-1, 1):
        x = s * (door / 4 + 0.031)
        box(m, "burr", x, front - 0.32, 0.117, door / 2 - 0.046, 0.157, 3.84)
        for u in row(6, door / 2 - 0.11, x):
            box(m, "walnut", u, front - 0.419, 0.117, 0.052, 0.061, 3.84)
        for t in (-1, 1):
            box(
                m,
                "ash",
                x + t * (door / 4 - 0.084),
                front - 0.44,
                0.117,
                0.12,
                0.134,
                3.84,
            )
            m.beam(
                "ash",
                (x + t * (door / 4 - 0.089), front - 0.512, 0.285),
                (x - t * (door / 4 - 0.089), front - 0.512, 3.81),
                0.141,
                0.087,
            )
        for zz in (0.208, 3.797):
            box(m, "ash", x, front - 0.458, zz, door / 2 - 0.074, 0.124, 0.135)
        _window(m, s * a * 0.363, front, 2.017, 1.26, 1.181, "ash", "ink")
    _window(m, 0, front, 4.695, 1.826, 1.66, "ash", "ink")
    box(m, "walnut", 0, front - 0.431, 6.719, 0.238, 0.982, 0.252)
    m.rod("ink", (0, front - 0.799, 6.083), (0, front - 0.799, 6.719), 0.039, 6)
    if v != 2:
        # Ventilated ridge cupola and wind pointer.
        apex = z + pitch
        box(m, "ash", 0, y, apex - 0.42, 1.59, 1.49, 1.71)
        for i in range(3):
            box(m, "ink", 0, y - 0.761, apex + 0.336 + i * 0.259, 1.09, 0.073, 0.133)
        roof(m, 0, y, apex + 1.29, 1.79, 1.54, 0.677, wall, "slate", "ash")
        m.rod("ink", (0, y, apex + 2.0), (0, y, apex + 3.26), 0.047, 6)
        box(m, "ink", 0, y, apex + 2.92, 1.29, 0.072, 0.068)
        m.profile(
            "ash",
            [(0.46, apex + 2.72), (0.934, apex + 2.94), (0.46, apex + 3.18)],
            y,
            0.117,
        )
    else:
        for u in row(3, b * 0.73, y):
            box(m, "walnut", 0, u, z + pitch, 0.872, 0.97, 0.845)
            box(m, "slate", 0, u, z + pitch + 0.845, 1.367, 1.29, 0.174)


def mine(m, w, d, v):
    """Tapered headframe with winding gear, a cable to the engine shed and a skip."""
    accent = ACCENTS["mine"][v]
    steel = ("iron", "slate", "walnut")[v]
    cx, cy = -w * 0.176, 0.52
    base = (w * 0.192, d * 0.204)
    h = (11.96, 16.23, 13.59)[v]
    box(m, "loam", 0, 0, 0, w, d, 0.108)
    box(m, "stone", cx, cy, 0.108, base[0] * 2 + 0.88, base[1] * 2 + 0.88, 0.366)
    box(m, "ink", cx, cy, 0.474, 2.64, 2.47, 0.084)

    def node(s, t, k):
        q = k / 3
        return (
            cx + s * (base[0] * (1 - q) + 1.44 * q),
            cy + t * (base[1] * (1 - q) + 1.30 * q),
            0.474 + (h - 0.474) * q,
        )

    for s in (-1, 1):
        for t in (-1, 1):
            m.beam(steel, node(s, t, 0), node(s, t, 3), 0.35)
            x, y, _ = node(s, t, 0)
            box(m, "stone", x, y, 0.474, 0.63, 0.63, 0.66)
            for i in range(3):
                if i > 0 or t > 0:
                    m.beam("oak", node(s, t, i), node(-s, t, i + 1), 0.163)
                m.beam("oak", node(s, t, i), node(s, -t, i + 1), 0.163)
        for i in range(1, 4):
            m.beam(accent, node(s, -1, i), node(s, 1, i), 0.284)
            m.beam(accent, node(-1, s, i), node(1, s, i), 0.284)
        m.beam(steel, node(1, s, 3), (cx + 6.36, cy + s * 2.31, 0.108), 0.334)
        box(m, steel, cx + s * 0.87, cy, 0.558, 0.119, 0.178, h - 0.558)
    box(m, steel, cx, cy, h, 3.98, 3.61, 0.32)
    for t in (-1, 1):
        y = cy + t * 1.184
        for s in (-1, 1):
            m.beam(steel, (cx + s * 1.47, y, h + 0.32), (cx, y, h + 1.963), 0.276)
        _wheel(m, cx, y, h + 1.78, 1.347, accent, "ink", 10)
    m.rod(steel, (cx, cy - 1.54, h + 1.78), (cx, cy + 1.54, h + 1.78), 0.197, 8)
    # Cage suspended in front of the guide columns.
    bottom = (1.07, 3.2, 2.29)[v]
    m.beam("ink", (cx, cy - 1.18, h + 1.78), (cx, cy - 0.09, bottom + 2.39), 0.071)
    for level in (0, 2.27):
        box(m, accent, cx, cy - 0.09, bottom + level, 1.43, 1.53, 0.152)
    for s in (-1, 1):
        for t in (-1, 1):
            box(
                m,
                steel,
                cx + s * 0.61,
                cy - 0.09 + t * 0.638,
                bottom + 0.152,
                0.112,
                0.112,
                2.118,
            )
    # Pitched hoist house and visible line from the top sheave.
    x, y = w * 0.341, d * 0.194
    span, depth = w * 0.26, d * 0.461
    box(m, "walnut", x, y, 0.108, span, depth, 3.28)
    roof(m, x, y, 3.388, span + 0.254, depth, 1.19, accent, "slate", "oak", ribs=3)
    _window(m, x, y - depth / 2, 1.11, 1.86, 1.21, "oak", "warm_window")
    _rear_light(m, x, y + depth / 2, 1.17, 1.54, "oak", "ink")
    side = x + span / 2
    box(m, accent, side + 0.073, y + 0.786, 0.108, 0.166, 1.31, 2.44)
    for zz in (0.366, 2.117):
        box(m, "oak", side + 0.172, y + 0.786, zz, 0.083, 1.35, 0.164)
    for u in row(4, 1.31, y - 1.011):
        box(m, "ink", side + 0.061, u, 1.51, 0.179, 0.174, 0.62)
    for s in (-1, 1):
        for yy in (y - depth / 2, y + depth / 2):
            box(m, "oak", x + s * span / 2, yy, 0.108, 0.182, 0.182, 3.28)
    xx = x - 0.228 * span
    flue = 5.41 + v * 0.628
    m.rod(steel, (xx, y + 1.46, 3.388), (xx, y + 1.46, flue), 0.202, 8)
    m.rod(accent, (xx, y + 1.46, flue), (xx, y + 1.46, flue + 0.162), 0.267, 8)
    if v == 1:
        for i in range(4):
            u = cx + (-1.87 + i * 1.26)
            box(m, steel, u, cy - 1.731, h + 0.32, 0.106, 0.104, 1.02)
        box(m, accent, cx, cy - 1.731, h + 1.34, 3.94, 0.122, 0.098)
    elif v == 2:
        for yy in row(4, 3.42, cy):
            box(m, accent, cx + 1.894, yy, h + 0.32, 0.122, 0.105, 1.02)
        box(m, "oak", cx + 1.894, cy, h + 1.34, 0.152, 3.51, 0.094)
    cable(m, "ink", (cx, cy + 1.18, h + 3.126), (x, y, 4.429), 0.32, 5, 0.085)
    for s in (-1, 1):
        box(m, "ink", cx + s * 0.688, -d * 0.327, 0.226, 0.093, d * 0.321, 0.084)
    for yy in row(7, d * 0.321, -d * 0.327):
        box(m, "walnut", cx, yy, 0.108, 1.89, 0.176, 0.118)
    yy = -d * 0.328
    for t in (-1, 1):
        for s in (-1, 1):
            x = cx + s * 0.688
            m.rod(
                "ink",
                (x - 0.106, yy + t * 0.635, 0.547),
                (x + 0.106, yy + t * 0.635, 0.547),
                0.241,
                8,
            )
    box(m, steel, cx, yy, 0.716, 1.64, 1.92, 0.204)
    m.profile(
        accent,
        [
            (cx - 0.702, 0.92),
            (cx + 0.702, 0.92),
            (cx + 0.89, 1.751),
            (cx - 0.89, 1.751),
        ],
        yy,
        1.95,
    )
    for t in (-1, 1):
        box(m, "ink", cx, yy + t * 0.905, 1.687, 1.91, 0.161, 0.149)
    for i, u in enumerate(row(3, 1.44, cx)):
        m.ball(
            "slate",
            (u, yy + 0.13 * (i - 1), 1.813),
            (0.376, 0.619, 0.379),
            7,
            flat=True,
        )
