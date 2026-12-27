"""MapProps-1 transport. Wheels turn about Y, bows and headlights point east."""

from math import cos, pi, sin

from wb.parametric.kit import X

from .prop_forms import SIDES, chamfer, loft


def _wheels(m, xs, track, r, hub, *, heavy=False):
    for x in xs:
        for s in SIDES:
            side = (0, s, 0)
            z = 0.956 * r
            leading = (x, s * (track - r * 0.44), z)
            profile = [
                (0.86 * r, 0),
                (r, 0.094 * r),
                (r, 0.61 * r),
                (0.88 * r, 0.758 * r),
            ]
            m.turn("black", leading, profile, 8 if heavy else 10, axis=side)
            m.rod(
                hub,
                (x, s * (track + 0.303 * r), z),
                (x, s * (track + 0.381 * r), z),
                0.573 * r,
                8,
            )


def _hatch(m, v, neon):
    sport = v % 2 == 0
    if neon:
        body, highlight, tail = (
            ("indigo", "neon_cyan", "neon_rose")
            if sport
            else ("plum", "neon_mint", "neon_red")
        )
        head, trim, glass = "neon_white", "obsidian", "midglass"
    else:
        body, highlight, tail = (
            ("tile", "ivory", "red") if sport else ("cobalt", "sky", "red")
        )
        head, trim, glass = "work_light", "iron", "glass"
    hub = "silver"
    _wheels(
        m, (-1.42, 1.39), 0.82, 0.382 if neon else 0.352, highlight if neon else hub
    )
    # Lower sill, tyre line and a nose which falls towards the headlights.
    chamfer(
        m, trim, [(-2.1, 2.05, 0.802, 0.21, 0.16), (-2.29, 2.267, 0.898, 0.404, 0.204)]
    )
    chamfer(
        m,
        body,
        [
            (-2.29, 2.267, 0.898, 0.404, 0.204),
            (-2.295, 2.286, 0.896, 0.664, 0.206),
            (-2.191, 2.077, 0.84, 0.882, 0.236),
            (-2.084, 1.89, 0.828, 0.925, 0.25),
        ],
    )
    roof, front, rear = (1.42, 0.49, -1.056) if sport else (1.53, 0.622, -1.679)
    if neon:
        roof -= 0.16
    back = -1.849 if sport else -1.983
    chamfer(
        m, glass, [(back, 1.272, 0.791, 0.925, 0.14), (rear, front, 0.668, roof, 0.128)]
    )
    chamfer(
        m,
        body,
        [
            (rear - 0.043, front + 0.051, 0.701, roof, 0.145),
            (rear + 0.113, front - 0.116, 0.638, roof + 0.089, 0.162),
        ],
    )
    for s in SIDES:
        for x, xx in (
            (back + 0.118, rear + 0.071),
            (-0.227, -0.348),
            (1.159, front - 0.045),
        ):
            m.beam(
                trim if x < 1 else body,
                (x, s * 0.793, 0.922),
                (xx, s * 0.666, roof + 0.016),
                0.066,
                0.062,
            )
        m.box(
            highlight, (-0.02, s * 0.902, 0.437), (3.43, 0.023, 0.05 if neon else 0.029)
        )
        m.box(hub, (-0.401, s * 0.873, 0.763), (0.184, 0.032, 0.052))
        m.box(body, (0.984, s * 0.875, 1.012), (0.227, 0.204, 0.108))
        m.box(
            head,
            (2.286, s * 0.469, 0.589),
            (0.047, 0.384, 0.134 if not neon else 0.076),
        )
        m.box(tail, (-2.297, s * 0.482, 0.602), (0.061, 0.367, 0.121))
        if neon:
            m.box(highlight, (0.067, s * 0.849, 0.864), (3.432, 0.032, 0.035))
    m.box(trim, (2.289, 0, 0.518), (0.058, 0.538, 0.187))
    m.box(hub, (2.32, 0, 0.467), (0.029, 0.394, 0.079))
    m.box(hub, (-2.304, 0, 0.522), (0.036, 0.352, 0.133))
    if neon:
        m.box(highlight, (2.326, 0, 0.629), (0.024, 0.669, 0.038))
        m.box(tail, (-2.324, 0, 0.641), (0.018, 0.783, 0.043))
        for s in SIDES:
            m.box(trim, (-1.928, s * 0.487, 1.059), (0.125, 0.074, 0.283))
        m.box(body, (-1.938, 0, 1.221), (0.232, 1.842, 0.094))
        m.box(highlight, (-2.056, 0, 1.228), (0.012, 1.761, 0.032))
    elif not sport:
        for s in SIDES:
            m.box(trim, (-0.566, s * 0.536, roof + 0.12), (1.97, 0.053, 0.09))
    else:
        for s in SIDES:
            m.box(highlight, (1.577, s * 0.116, 0.934), (0.606, 0.129, 0.02))


def car(m, v):
    _hatch(m, v, False)


def neon_car(m, v):
    _hatch(m, v, True)


def truck(m, v):
    cab = "tile" if v % 2 else "teal"
    load = "ochre" if not v % 2 else "steel"
    _wheels(m, (-3.185, -1.976, 3.148), 1.024, 0.542, "silver", heavy=True)
    m.box("iron", (0, 0, 0.891), (8.36, 2.096, 0.497))
    m.box("silver", (4.205, 0, 0.703), (0.196, 2.39, 0.24))
    chamfer(
        m,
        cab,
        [
            (2.093, 4.168, 1.165, 0.88, 0.12),
            (2.054, 4.258, 1.21, 1.781, 0.18),
            (2.059, 4.172, 1.14, 2.008, 0.126),
        ],
    )
    chamfer(
        m,
        "glass",
        [(2.114, 4.026, 1.114, 2.008, 0.139), (2.132, 3.766, 1.03, 2.846, 0.168)],
    )
    chamfer(
        m, cab, [(2.069, 3.896, 1.096, 2.846, 0.146), (2.16, 3.71, 1.01, 3.084, 0.182)]
    )
    for s in SIDES:
        m.box(cab, (2.257, 1.06 * s, 2.452), (0.227, 0.111, 0.888))
        m.beam(cab, (3.911, 1.1 * s, 1.985), (3.69, 1.008 * s, 2.883), 0.118)
        m.box("work_light", (4.221, 0.81 * s, 1.162), (0.088, 0.443, 0.205))
        m.box("iron", (3.86, 1.243 * s, 2.406), (0.204, 0.165, 0.433))
        m.beam("iron", (3.678, 1.006 * s, 2.612), (3.871, 1.246 * s, 2.551), 0.059)
        m.box("silver", (0.474, 1.094 * s, 0.795), (1.763, 0.213, 0.477))
    m.box("iron", (4.239, 0, 1.474), (0.111, 1.311, 0.507))
    for j in range(3):
        m.box("silver", (4.301, 0, 1.307 + 0.148 * j), (0.045, 1.244, 0.048))
    m.box("silver", (-1.132, 0, 1.193), (6.216, 2.541, 0.198))
    if v % 2:
        m.box(load, (-1.143, 0, 1.75), (6.192, 2.463, 0.917))
        for i in range(4):
            m.box(
                "oak",
                (-3.35 + 1.452 * i, 0, 2.52 + i % 2 * 0.338),
                (1.345, 2.255, 0.624 + i % 2 * 0.676),
            )
    else:
        m.box("mist", (-1.151, 0, 2.409), (6.171, 2.478, 2.234))
        m.box(load, (-1.151, 0, 3.569), (6.214, 2.553, 0.1))
        for s in SIDES:
            m.box(cab, (-1.151, s * 1.253, 1.843), (6.171, 0.034, 0.392))
            m.box(load, (-1.151, s * 1.253, 2.167), (6.171, 0.034, 0.146))
        for s in SIDES:
            m.box("iron", (-4.248, 0.592 * s, 2.386), (0.077, 0.064, 2.044))


def wagon(m, v):
    wood = "oak" if v % 2 else "cherry"
    cloth = "linen" if not v % 2 else "hay"
    for x in (-1.175, 1.137):
        r = 0.55 if (x > 0 and not v % 2) else 0.627
        m.box("iron", (x, 0, r), (0.146, 2.069, 0.292))
        for s in SIDES:
            center = (x, s * 1.001, r)
            m.arc("iron", center, r - 0.043, 0.086, 0.132, angle=2 * pi, n=12)
            m.rod("brass", (x, s * 0.917, r), (x, s * 1.127, r), 0.131, 5)
            for j in range(3):
                u, h = (r - 0.057) * cos(j * pi / 3), (r - 0.057) * sin(j * pi / 3)
                m.beam(
                    wood, (x - u, s * 1.001, r - h), (x + u, s * 1.001, r + h), 0.061
                )
    m.box("walnut", (0, 0, 0.791), (3.44, 1.709, 0.221))
    for z in (1.001, 1.199, 1.397):
        for s in SIDES:
            m.box(wood, (0, s * 0.78, z), (3.42, 0.126, 0.2))
    for s in SIDES:
        m.box("walnut", (s * 1.571, 0, 1.18), (0.13, 1.438, 0.591))
    m.beam(wood, (1.363, 0, 0.721), (2.831, 0, 0.86), 0.139)
    m.box("iron", (2.724, 0, 0.866), (0.169, 1.481, 0.143))
    # Continuous cloth arch over canvas walls with raised hardwood bows.
    m.arc(cloth, (0, 0, 1.913), 0.875, 0.085, 3.512, axis=X, start=pi / 2, n=8)
    for s in SIDES:
        m.box(cloth, (0, s * 0.875, 1.691), (3.512, 0.085, 0.46))
        m.arc(
            "walnut",
            (s * 1.714, 0, 1.913),
            0.901,
            0.084,
            0.076,
            axis=X,
            start=pi / 2,
            n=8,
        )
    if v % 2:
        m.box("mahogany", (-1.721, 0, 1.876), (0.096, 1.588, 0.806))


def boat(m, v):
    hull, accent = ("navy", "tile") if not v % 2 else ("teal", "ochre")

    def section(scale, z, bow):
        outline = [
            (-4.84, -1.39),
            (-4.38, -1.828),
            (1.68, -1.807),
            (3.54, -1.44),
            (5.621, -0.224),
            (5.621, 0.224),
            (3.54, 1.44),
            (1.68, 1.807),
            (-4.38, 1.828),
            (-4.84, 1.39),
        ]
        return [
            (x * scale, y * scale, z + bow * max(0, (x - 0.85) / 4.771))
            for x, y in outline
        ]

    loft(m, hull, [section(0.67, 0, 0), section(0.962, 0.707, 0.178)])
    loft(m, accent, [section(0.962, 0.707, 0.178), section(0.983, 0.836, 0.185)])
    loft(m, hull, [section(0.983, 0.836, 0.185), section(1, 1.089, 0.26)])
    loft(m, "linen", [section(1, 1.089, 0.26), section(1, 1.179, 0.26)])
    cabin = 0.872 if v % 2 else -0.41
    m.box("ivory", (cabin, 0, 1.559), (3.872, 2.384, 0.785))
    m.box("glass", (cabin, 0, 2.29), (3.431, 2.226, 0.691))
    m.box("ivory", (cabin, 0, 2.71), (3.991, 2.47, 0.167))
    for s in SIDES:
        for x in (-1.02, 0.17, 1.211):
            m.box("ivory", (cabin + x, s * 1.132, 2.282), (0.102, 0.077, 0.724))
        for x in (-4.126, -2.9, 1.416):
            m.rod("iron", (x, 1.782 * s, 0.94), (x, 1.932 * s, 0.94), 0.268, 8)
        m.box("iron", (-0.93, 1.678 * s, 1.628), (6.629, 0.055, 0.052))
        for x in (-4.14, -1.172, 2.293):
            m.box("iron", (x, 1.678 * s, 1.406), (0.047, 0.049, 0.492))
    m.rod(accent, (cabin - 0.932, 0, 2.786), (cabin - 0.932, 0, 3.501), 0.32, 9)
    m.rod("iron", (cabin - 0.932, 0, 3.501), (cabin - 0.932, 0, 3.595), 0.34, 9)
    m.box("iron", (cabin + 0.81, 0, 3.449), (0.082, 0.082, 1.34))
    m.box("iron", (cabin + 0.81, 0, 3.662), (0.094, 1.693, 0.062))
    m.box("work_light", (cabin + 0.81, 0, 4.152), (0.154, 0.154, 0.199))
    if v % 2:
        m.box("oak", (-3.214, 0, 1.648), (1.523, 2.257, 0.973))
        for y in (-0.682, 0.682):
            m.box("iron", (-3.214, y, 2.156), (1.574, 0.148, 0.048))
    else:
        m.rod("iron", (3.717, 0, 1.27), (3.717, 0, 1.668), 0.334, 8)
        m.rod("iron", (3.717, 0, 1.668), (3.717, 0, 1.748), 0.42, 8)


BUILD = dict(car=car, neonCar=neon_car, truck=truck, wagon=wagon, boat=boat)
