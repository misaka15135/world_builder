"""MapProps-1 streetscape. Equipment and signs face local -Y. ENU metres."""

from math import tau

from wb.parametric.kit import X, rot

from .prop_forms import SIDES


def _pole(m, color, height, radius):
    m.turn(
        color,
        (0, 0, 0),
        [
            (radius * 2.48, 0),
            (radius * 2.48, 0.097),
            (radius * 1.61, 0.199),
            (radius * 1.61, 0.627),
            (radius * 1.15, 0.752),
            (radius * 0.71, height),
        ],
        9,
    )


def lamp(m, v):
    c = "iron" if not v % 2 else "cobalt"
    _pole(m, c, 5.876, 0.091)
    m.rod("zinc", (0, 0, 0.483), (0, 0, 0.594), 0.163, 8)
    if not v % 2:
        m.beam(c, (0, 0, 5.714), (0, -0.629, 6.266), 0.104)
        m.beam(c, (0, -0.588, 6.233), (0, -1.328, 6.233), 0.106)
        m.beam("zinc", (0, 0, 5.453), (0, -0.82, 6.202), 0.069)
        m.box(c, (0, -1.383, 6.239), (0.416, 0.728, 0.155))
        m.box("work_light", (0, -1.424, 6.114), (0.343, 0.552, 0.109))
        for j in range(3):
            m.box("zinc", (0, -1.322 - j * 0.118, 6.324), (0.344, 0.048, 0.028))
    else:
        m.beam(c, (0, 0, 5.659), (0, -0.711, 6.241), 0.105)
        m.beam(c, (0, -0.711, 6.241), (0, -1.474, 6.241), 0.119)
        m.rod("bronze", (0, -1.431, 5.932), (0, -1.431, 6.221), 0.059, 6)
        m.turn(
            "bronze",
            (0, -1.431, 5.833),
            [(0.219, 0), (0.218, 0.075), (0.087, 0.183)],
            8,
        )
        m.turn(
            "warm_window",
            (0, -1.431, 5.497),
            [(0.104, 0), (0.177, 0.231), (0.175, 0.337)],
            8,
        )
        m.rod(c, (0, -1.431, 5.424), (0, -1.431, 5.509), 0.142, 8)
        for s in SIDES:
            m.beam(c, (s * 0.116, -1.431, 5.458), (s * 0.189, -1.431, 5.848), 0.028)


def neon_lamp(m, v):
    strip, accent = (
        ("neon_cyan", "neon_rose") if v % 2 == 0 else ("neon_mint", "neon_violet")
    )
    m.turn(
        "obsidian",
        (0, 0, 0),
        [(0.299, 0), (0.299, 0.179), (0.153, 0.31), (0.153, 0.872), (0.134, 0.92)],
        8,
    )
    m.rod(accent, (0, 0, 0.419), (0, 0, 0.492), 0.161, 8)
    m.box("indigo", (0, 0, 2.992), (0.186, 0.211, 4.285))
    for s in SIDES:
        m.box(strip, (0.1 * s, 0, 3.004), (0.024, 0.06, 3.992))
    if not v % 2:
        m.beam("obsidian", (0, 0, 4.543), (0, -1.017, 5.456), 0.224)
        m.box("obsidian", (0, -0.956, 5.502), (0.523, 0.444, 0.232))
        for s in SIDES:
            m.box(strip, (s * 0.216, -0.959, 5.361), (0.057, 0.425, 0.074))
            m.beam(
                accent, (s * 0.122, -0.038, 4.561), (s * 0.122, -1.014, 5.442), 0.041
            )
        m.box("neon_white", (0, -0.947, 5.362), (0.331, 0.409, 0.093))
    else:
        m.box("obsidian", (0, -0.562, 5.159), (0.252, 1.363, 0.165))
        m.arc(strip, (0, -0.571, 4.736), 0.488, 0.079, 0.192, angle=tau, n=16, axis=X)
        m.arc(accent, (0, -0.571, 4.736), 0.343, 0.043, 0.127, angle=tau, n=16, axis=X)
        m.box("neon_white", (0, -0.571, 4.711), (0.236, 0.201, 0.192))
        m.box("indigo", (0, -0.571, 4.803), (0.147, 0.084, 0.602))


def signal(m, v):
    _pole(m, "iron", 3.431, 0.121)
    m.box("ochre", (0, -0.052, 3.628), (0.628, 0.324, 1.737))
    m.box("ink", (0, -0.243, 3.622), (0.558, 0.103, 1.648))
    for j, c in enumerate(
        ("neon_mint" if v % 2 else "teal", "ochre", "wine" if v % 2 else "neon_red")
    ):
        z = 3.102 + j * 0.519
        m.rod("black", (0, -0.241, z), (0, -0.33, z), 0.226, 11)
        m.rod(c, (0, -0.328, z), (0, -0.357, z), 0.173, 12)
        m.arc("ink", (0, -0.356, z), 0.232, 0.035, 0.186, n=8)
    m.box("ochre", (0, -0.131, 1.322), (0.221, 0.18, 0.294))
    m.rod("black", (0, -0.198, 1.381), (0, -0.234, 1.381), 0.064, 8)
    m.rod("mist", (0, -0.227, 1.381), (0, -0.248, 1.381), 0.038, 8)
    if v % 2:
        # Backlit crossing indicator over the request button.
        m.box("ink", (0, -0.118, 1.748), (0.414, 0.139, 0.378))
        m.rod("neon_mint", (0, -0.176, 1.861), (0, -0.203, 1.861), 0.033, 7)
        for a, b in (
            ((0, 1.82), (-0.013, 1.722)),
            ((0, 1.793), (0.083, 1.752)),
            ((0, 1.793), (-0.068, 1.739)),
            ((-0.013, 1.722), (-0.073, 1.626)),
            ((-0.013, 1.722), (0.064, 1.641)),
        ):
            m.beam("neon_mint", (a[0], -0.194, a[1]), (b[0], -0.194, b[1]), 0.023)


def bench(m, v):
    frame = "iron" if not v % 2 else "steel"
    plank = "oak" if not v % 2 else "cherry"
    for s in SIDES:
        x = s * 0.789
        if not v % 2:
            for y in (-0.183, 0.173):
                m.box(frame, (x, y, 0.206), (0.082, 0.088, 0.412))
                m.box("zinc", (x, y, 0.019), (0.163, 0.131, 0.038))
        else:
            m.box("stone", (x, -0.018, 0.211), (0.184, 0.532, 0.422))
        m.box(frame, (x, 0, 0.416), (0.101, 0.64, 0.077))
        m.beam(frame, (x, 0.244, 0.428), (x, 0.367, 0.947), 0.076)
        m.box(frame, (x, -0.202, 0.581), (0.054, 0.062, 0.259))
        m.beam(frame, (x, 0.288, 0.677), (x, -0.295, 0.677), 0.076)
    for j in range(5):
        m.box(
            plank if j % 2 else "maple",
            (0, -0.252 + 0.107 * j, 0.473),
            (2.034, 0.092, 0.061),
        )
    for j in range(3):
        m.box(
            plank,
            (0, 0.234 + 0.033 * j, 0.61 + 0.128 * j),
            (2.038, 0.061, 0.114),
            rot(-0.228, X),
        )
        for s in SIDES:
            y = 0.195 + 0.033 * j
            z = 0.608 + 0.128 * j
            m.rod("bronze", (s * 0.789, y + 0.032, z), (s * 0.789, y, z), 0.018, 6)


def utility(m, v):
    body = "walnut" if not v % 2 else "oak"
    m.rod(body, (0, 0, 0), (0, 0, 8.297), 0.176, 8, 0.116)
    for j, h in enumerate((7.806, 6.801) if not v % 2 else (7.749,)):
        y = (-1 if j else 1) * 0.152
        m.box("cherry", (0, y, h), (3.184, 0.176, 0.191))
        for s in SIDES:
            m.beam("iron", (0, y, h - 0.814), (s * 1.012, y, h), 0.064)
            for x in (0.616, 1.372):
                m.rod("iron", (x * s, y, h + 0.069), (x * s, y, h + 0.511), 0.036, 5)
                m.turn(
                    "ivory",
                    (x * s, y, h + 0.241),
                    [(0.086, 0), (0.064, 0.062), (0.086, 0.092), (0.056, 0.153)],
                    6,
                )
    for h in (2.708, 3.163, 5.356):
        m.rod("zinc", (0, 0, h), (0, 0, h + 0.126), 0.18, 8)
    if v % 2:
        m.box("iron", (0, -0.16, 5.512), (1.633, 0.201, 0.121))
        for s in SIDES:
            m.turn(
                "zinc",
                (s * 0.646, -0.169, 5.516),
                [
                    (0.232, 0),
                    (0.261, 0.135),
                    (0.261, 0.859),
                    (0.29, 0.892),
                    (0.29, 0.958),
                ],
                7,
            )
            m.rod(
                "ivory",
                (s * 0.646, -0.169, 6.441),
                (s * 0.646, -0.169, 6.659),
                0.071,
                6,
            )
    m.box("ochre", (0, -0.186, 2.984), (0.217, 0.038, 0.332))
    m.profile("ink", [(-0.087, 2.919), (0.086, 2.919), (0, 3.109)], -0.211, 0.025)


def stall(m, v):
    cover = "teal" if v % 2 else "tile"
    wood = "walnut"
    for s in SIDES:
        for t in SIDES:
            m.box(wood, (s * 1.629, t * 1.015, 1.171), (0.117, 0.121, 2.342))
        m.box(wood, (0, s * 1.016, 2.305), (3.59, 0.158, 0.132))
    for i in range(9):
        x = (i - 4) * 0.42
        mat = "linen" if i % 2 else cover
        for s in SIDES:
            m.box(mat, (x, s * 0.651, 2.574), (0.42, 1.402, 0.075), rot(-s * 0.355, X))
        m.profile(
            mat,
            [
                (x - 0.21, 2.319),
                (x - 0.21, 2.097),
                (x - 0.124, 2.02),
                (x + 0.124, 2.02),
                (x + 0.21, 2.097),
                (x + 0.21, 2.319),
            ],
            -1.286,
            0.061,
        )
    m.box("oak", (0, -0.621, 0.452), (3.119, 0.956, 0.904))
    m.box(wood, (0, -0.621, 0.934), (3.412, 1.078, 0.103))
    for j in range(-4, 5):
        m.box(wood, (j * 0.349, -1.132, 0.458), (0.057, 0.074, 0.836))
    if not v % 2:
        for j, c in enumerate(("leaf", "ochre", "red")):
            x = (j - 1) * 1.028
            m.box("maple", (x, -0.623, 1.081), (0.894, 0.764, 0.209))
            for i in range(6):
                m.ball(
                    c,
                    (x + (i % 3 - 1) * 0.251, -0.769 + (i // 3) * 0.287, 1.255),
                    (0.154, 0.168, 0.128),
                    n=4,
                    flat=True,
                )
    else:
        m.box("iron", (0.734, -0.55, 1.206), (0.909, 0.698, 0.452))
        m.box("brass", (0.735, -0.571, 1.476), (0.98, 0.674, 0.099))
        for x in (-1.308, -0.328):
            m.box("iron", (x, 0.934, 2.184), (0.035, 0.049, 0.232))
        for i in range(4):
            m.turn(
                "ivory",
                (-1.234 + i * 0.31, -0.748, 0.971),
                [(0.083, 0), (0.092, 0.196), (0.115, 0.234)],
                6,
            )
        m.box("ink", (-0.803, 0.934, 1.612), (1.253, 0.085, 0.961))
        for j in range(4):
            m.box(
                "linen",
                (-0.803, 0.879, 1.311 + j * 0.178),
                (0.961 - 0.076 * j, 0.025, 0.053),
            )


def billboard(m, v):
    # Freestanding vector relief, read from the south. There is no typeface
    # dependency, brand mark, fetched picture or baked lighting.
    base = "navy" if v % 2 else "teal"
    for s in SIDES:
        x = 2.259 * s
        m.box("iron", (x, 0, 3.271), (0.269, 0.337, 6.542))
        m.box("slate", (x, 0, 0.291), (0.731, 1.371, 0.582))
        m.beam("iron", (x, 0.544, 0.33), (x, 0, 3.91), 0.138)
    m.box("iron", (0, 0, 5.423), (8, 0.411, 3.844))
    m.box(base, (0, -0.23, 5.423), (7.742, 0.107, 3.576))
    m.box("slate", (0, -0.434, 3.471), (7.991, 0.856, 0.149))
    for x in (-3.02, 0, 3.02):
        m.beam("iron", (x, -0.191, 7.296), (x, -0.712, 7.497), 0.062)
        m.box("work_light", (x, -0.721, 7.456), (0.469, 0.214, 0.091))
    if not v % 2:
        m.rod("honey", (1.528, -0.253, 6.01), (1.528, -0.316, 6.01), 0.941, 22)
        for x, z, w, paint, layer in (
            (-2.101, 6.821, 1.598, "mist", -0.338),
            (0.115, 6.49, 1.92, "ivory", -0.371),
            (2.14, 5.798, 1.588, "mist", -0.404),
            (-1.371, 5.837, 2.296, "tile", -0.439),
        ):
            m.profile(
                paint,
                [(x - w, 4.183), (x + w, 4.183), (x, z)],
                (layer - 0.27) / 2,
                -0.27 - layer,
            )
        for j in range(2):
            m.box(
                "honey",
                (1.35 - j * 0.362, -0.313, 3.86 + j * 0.153),
                (4.227 + j * 0.759, 0.093, 0.079),
            )
    else:
        m.rod("neon_rose", (-1.55, -0.253, 5.429), (-1.55, -0.322, 5.429), 1.259, 22)
        for j in range(4):
            z = 4.579 + 0.243 * j
            m.box(base, (-1.55, -0.345, z), (2.671, 0.072, 0.053 + j * 0.014))
        m.beam("neon_cyan", (-3.519, -0.41, 4.693), (0.562, -0.41, 6.265), 0.148)
        for x, z in ((0.434, 6.535), (2.93, 5.96), (1.34, 4.196)):
            m.box("neon_white", (x, -0.343, z), (0.055, 0.138, 0.461))
            m.box("neon_white", (x, -0.343, z), (0.393, 0.138, 0.055))
        for j in range(2):
            x = 1.331 + 0.768 * j
            m.profile(
                "neon_cyan",
                [
                    (x - 0.36, 4.849),
                    (x + 0.037, 4.849),
                    (x + 0.72, 5.558),
                    (x + 0.288, 5.558),
                ],
                -0.353,
                0.153,
            )


BUILD = dict(
    lamp=lamp,
    neonLamp=neon_lamp,
    bench=bench,
    signal=signal,
    stall=stall,
    utility=utility,
    billboard=billboard,
)
