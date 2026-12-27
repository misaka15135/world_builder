"""MapProps-1. Frontier machinery, railway freight and harbour infrastructure."""

from math import cos, sin, tau

from .prop_forms import SIDES


def fence(m, v):
    timber = "walnut" if not v % 2 else "maple"
    for x in (-1.892, 0, 1.892):
        m.box(timber, (x, 0.014, 0.662), (0.176, 0.177, 1.324))
        m.profile(
            "bark", [(x - 0.111, 1.30), (x + 0.111, 1.30), (x, 1.45)], 0.014, 0.202
        )
    for i, z in enumerate((0.347, 0.757, 1.127)):
        m.box("oak", (0, -0.104, z), (3.971, 0.077, 0.141), 0.0025 * (i - 1))
        if i != 1:
            for x in (-1.892, 0, 1.892):
                m.rod("iron", (x, -0.129, z), (x, -0.166, z), 0.028, 5)
    if v % 2:
        for s in SIDES:
            m.beam(
                "cherry",
                (0.071 * s, 0.038, 0.261),
                (1.82 * s, 0.038, 1.239),
                0.093,
                0.052,
            )
    else:
        m.beam("oak", (-1.814, 0.032, 1.254), (-0.081, 0.032, 0.251), 0.132, 0.079)


def _frame(m, material, base, cap, z):
    """A tapering four-legged trestle with crossed bracing in each bay."""
    for sx in SIDES:
        for sy in SIDES:
            foot = (base * sx, base * sy)
            m.box("stone", (*foot, 0.168), (0.655, 0.655, 0.336))
            m.beam(material, (*foot, 0.284), (cap * sx, cap * sy, z), 0.21, 0.21)
    for axis in (0, 1):

        def pos(x, y, h, axis=axis):
            return (y, x, h) if axis else (x, y, h)

        for sy in SIDES:
            for j in range(2):
                h0 = 0.821 + j * (z - 0.94) / 2
                h1 = 0.821 + (j + 1) * (z - 0.94) / 2
                lo = base + (cap - base) * h0 / z
                hi = base + (cap - base) * h1 / z
                for sx in SIDES:
                    m.beam(
                        material,
                        pos(sx * lo, sy * lo, h0),
                        pos(-sx * hi, sy * hi, h1),
                        0.095,
                        0.093,
                    )
                m.beam(
                    material, pos(-lo, sy * lo, h0), pos(lo, sy * lo, h0), 0.115, 0.111
                )


def windmill(m, v):
    steel = "iron" if v % 2 == 0 else "walnut"
    tips = "tile" if v % 2 == 0 else "copper"
    _frame(m, steel, 1.673, 0.342, 8.52)
    m.box("oak", (0, 0, 8.471), (1.144, 1.074, 0.124))
    m.box("steel", (0, 0, 8.961), (0.493, 0.547, 0.952))
    height = 9.414
    m.rod(steel, (0, -1.18, height), (0, 1.94, height), 0.098, 7)
    m.rod("brass", (0, -1.274, height), (0, -0.819, height), 0.327, 9)
    m.arc(steel, (0, -1.054, height), 2.031, 0.07, 0.097, angle=tau, n=18)
    count = 12 if not v % 2 else 10
    for i in range(count):
        a = tau * (i + 0.12 * v) / count

        def p(r, t, a=a):
            return (r * cos(a + t), height + r * sin(a + t))

        edge = tau / count
        m.profile(
            "mist" if i % 3 else tips,
            [
                p(0.779, -0.122 * edge),
                p(2.861, -0.282 * edge),
                p(2.805, 0.458 * edge),
                p(0.779, 0.182 * edge),
            ],
            -1.139,
            0.088,
        )
        if i < count // 2:
            x, z = p(2.078, 0)
            m.beam(steel, (x, -1.054, z), (-x, -1.054, 2 * height - z), 0.073)
    # Back vane and tail on an axial spar.
    m.box(tips, (0, 1.562, height), (0.111, 0.736, 1.148))
    m.box("mist", (0, 1.611, height), (0.124, 0.614, 0.167))
    m.rod(steel, (0, 0, 0.38), (0, 0, 8.529), 0.076, 6)
    m.box("oak", (0, 0, 0.292), (0.994, 0.94, 0.584))


def water_tower(m, v):
    wooden = not v % 2
    steel = "walnut" if wooden else "steel"
    tank = "oak" if wooden else "mist"
    bands = "iron" if wooden else "teal"
    _frame(m, steel, 1.797, 1.479, 7.217)
    m.turn(bands, (0, 0, 6.99), [(2.47, 0), (2.77, 0.227), (2.77, 0.396)], 12)
    m.rod(tank, (0, 0, 7.34), (0, 0, 11.554), 2.539, 12)
    for h in (7.61, 9.49, 11.187):
        m.rod(bands, (0, 0, h), (0, 0, h + 0.168), 2.612, 12)
    m.turn(
        "tile" if wooden else "iron",
        (0, 0, 11.395),
        [(2.91, 0), (2.91, 0.147), (0.164, 1.395)],
        12,
    )
    m.rod("bronze", (0, 0, 12.732), (0, 0, 13.013), 0.239, 7)
    m.rod("iron", (0, 0, 0.21), (0, 0, 7.339), 0.283, 8)
    m.box("stone", (0, 0, 0.208), (0.817, 0.817, 0.416))
    for s in SIDES:
        m.box("zinc", (0.31 * s, -1.786, 3.646), (0.068, 0.073, 7.225))
    for k in range(14):
        m.box("zinc", (0, -1.784, 0.426 + k * 0.491), (0.64, 0.077, 0.071))
    if not wooden:
        m.rod("ochre", (0, 0, 8.188), (0, 0, 8.784), 2.554, 12)


def container(m, v):
    paint = "tile" if v % 2 == 0 else "steel"
    ribs = "rust" if v % 2 == 0 else "cobalt"
    m.box(paint, (0, 0, 1.295), (5.942, 2.279, 2.466))
    for s in SIDES:
        for x in (-2.953, 2.953):
            m.box(ribs, (x, s * 1.121, 1.295), (0.157, 0.162, 2.59))
        for h in (0.078, 2.512):
            m.box(ribs, (0, s * 1.165, h), (5.847, 0.109, 0.156))
        n = 15 if not v % 2 else 18
        for j in range(n):
            x = -2.735 + 5.47 * j / (n - 1)
            m.box(ribs, (x, s * 1.165, 1.295), (0.106, 0.069, 2.341))
        m.box("ivory", (1.993, s * 1.205, 1.986), (1.085, 0.016, 0.329))
        for j in range(2):
            m.box(
                "ink",
                (1.836 + j * 0.096, s * 1.217, 1.94 + j * 0.112),
                (0.493 + j * 0.235, 0.01, 0.055),
            )
    for x in (-2.99, 2.99):
        for s in SIDES:
            m.box(paint, (x, s * 0.514, 1.278), (0.064, 0.981, 2.288))
            m.box("silver", (x * 1.013, s * 0.674, 1.282), (0.044, 0.052, 2.349))
            m.box("iron", (x * 1.019, s * 0.566, 1.039), (0.031, 0.289, 0.108))


def crane(m, v):
    """Ship-to-shore crane. The forward trolley overhang extends towards +X."""
    coat = "orange" if not v % 2 else "teal"
    rim = "ivory" if not v % 2 else "ochre"
    for s in SIDES:
        y = 6.839 * s
        m.box("iron", (-8, y, 1.188), (15.118, 1.43, 1.042))
        for x in (-14.26, -1.74):
            m.box("black", (x, y, 0.537), (3.337, 2.277, 1.074))
            m.beam(
                coat,
                (x, y, 1.419),
                (-11.919 if x < -8 else -4.081, 3.382 * s, 19.218),
                1.141,
                1.186,
            )
            if s < 0:
                m.box("steel", (x, 0, 2.895), (0.822, 13.917, 0.829))
        m.box(coat, (-8, y * 0.8, 9.886), (11.183, 0.67, 0.841))
        m.box(coat, (0, 3.38 * s, 19.09), (40, 1.101, 1.409))
        m.box(rim, (0, 3.38 * s, 20.032), (40, 0.422, 0.472))
        m.beam(
            coat, (-11.934, 3.38 * s, 19.709), (-7.32, 2.703 * s, 33.153), 0.79, 0.855
        )
        m.beam(
            coat, (-4.101, 3.38 * s, 19.709), (-7.32, 2.703 * s, 33.153), 0.79, 0.855
        )
        for x in (-19.61, 7.921, 19.61):
            m.beam("iron", (-7.32, 2.703 * s, 33.229), (x, 3.39 * s, 20.03), 0.137)
    m.box(coat, (-7.32, 0, 33.355), (1.875, 6.301, 1.111))
    for x in (-18.719, -11.934, -4.101, 4.211, 12.1, 19.566):
        m.box(coat, (x, 0, 19.174), (0.682, 6.762, 0.817))
    m.box("steel", (-15.142, 0, 18.211), (8.728, 6.455, 1.416))
    m.box("steel", (-15.417, 0, 19.568), (7.676, 5.692, 1.446))
    m.box(rim, (-15.561, 0, 21.981), (7.624, 5.72, 3.456))
    for s in SIDES:
        for j in range(4):
            m.box(
                "iron", (-16.143 + j * 0.712, 2.89 * s, 22.141), (0.241, 0.082, 1.416)
            )
    x = 11.272 if not v % 2 else 5.802
    m.box(coat, (x, 0, 18.17), (4.007, 7.287, 0.92))
    m.box("glass", (x - 0.521, -3.377, 16.767), (2.124, 1.652, 1.997))
    m.box(rim, (x - 0.521, -3.377, 15.754), (2.302, 1.761, 0.224))
    bottom = 10.276 if not v % 2 else 7.837
    for sx in SIDES:
        for sy in SIDES:
            m.beam(
                "iron",
                (x + sx * 1.67, sy * 1.387, 17.834),
                (x + sx * 1.381, sy * 0.998, bottom),
                0.089,
            )
    m.box(coat, (x, 0, bottom), (6.123, 2.491, 0.58))
    if not v % 2:
        m.box("steel", (x, 0, bottom - 1.571), (6.06, 2.44, 2.59))
        for j in range(9):
            m.box(
                "iron",
                (x - 2.7 + j * 0.67, -1.234, bottom - 1.571),
                (0.156, 0.054, 2.35),
            )
    else:
        for sx in SIDES:
            for sy in SIDES:
                m.box(
                    "iron",
                    (x + sx * 2.915, sy * 1.145, bottom - 0.433),
                    (0.286, 0.231, 0.41),
                )


def cargo(m, v):
    def crate(x, y, z, w, d, h, wood):
        m.box(wood, (x, y, z + h / 2), (w, d, h))
        for s in SIDES:
            xx = x + s * (w / 2 - 0.095)
            m.box("walnut", (xx, y, z + h + 0.032), (0.107, d + 0.085, 0.067))
            for t in SIDES:
                m.box(
                    "walnut",
                    (xx, y + t * (d / 2 + 0.018), z + h / 2),
                    (0.108, 0.047, h),
                )
        m.beam(
            "walnut",
            (x - w / 2 + 0.149, y - d / 2 - 0.027, z + 0.088),
            (x + w / 2 - 0.149, y - d / 2 - 0.027, z + h - 0.087),
            0.098,
        )
        m.box(
            "ivory",
            (x - w * 0.211, y - d / 2 - 0.012, z + 0.637 * h),
            (0.341, 0.027, 0.21),
        )

    def barrel(x, y, z, c):
        m.turn(
            c,
            (x, y, z),
            [(0.349, 0), (0.407, 0.134), (0.407, 0.917), (0.349, 1.042)],
            9,
        )
        for h in (0.181, 0.838):
            m.rod("iron", (x, y, z + h), (x, y, z + h + 0.048), 0.427, 9)
        m.rod("iron", (x + 0.17, y, z + 1.035), (x + 0.17, y, z + 1.088), 0.067, 6)

    crate(-0.883, 0.553, 0, 1.884, 1.214, 1.192, "oak")
    crate(-0.883, 0.566, 1.256, 1.718, 1.051, 1.168, "maple")
    crate(0.961, 0.515, 0, 1.561, 1.219, 1.57, "maple")
    if v % 2:
        crate(0.907, 0.526, 1.632, 1.318, 1.073, 0.861, "oak")
    for j in range(3):
        barrel(
            (j - 1) * 1.226 - 0.019, -0.711, 0, ("tile", "steel", "ochre")[(j + v) % 3]
        )


BUILD = dict(
    fence=fence,
    waterTower=water_tower,
    windmill=windmill,
    container=container,
    crane=crane,
    cargo=cargo,
)
