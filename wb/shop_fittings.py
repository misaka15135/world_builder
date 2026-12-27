"""Static shop furniture, ShopProgram-2. Metres. u points from a side wall into the room."""


def sample(put, f, i, u, v, z):
    if not f["models"]:
        return
    model = f["models"][i % len(f["models"])]
    for shape, color, w, d, h, n in model["layers"]:
        dx = w / n
        for j in range(n):
            put(
                "stock" + shape.title(),
                color,
                u + (j - (n - 1) / 2) * dx / 1000,
                v,
                z + h / 2000,
                (dx - (4 if n > 1 else 0)) / 1000,
                d / 1000,
                h / 1000,
            )
        z += h / 1000


def window(panel, f, u, low, width, high, index, col):
    if (f.get("exhibit") or {}).get("parts"):
        from . import exhibit

        if exhibit.window(panel, f["exhibit"], u, low, width, high, col):
            return
    if not f["models"] or width < 0.68:
        return
    count = min(4, max(1, int(width / 0.52)))
    for j in range(count):
        x = u + width * ((j + 0.5) / count - 0.5)
        h = (
            sum(
                layer[4]
                for layer in f["models"][(index + j) % len(f["models"])]["layers"]
            )
            / 1000
        )
        rise = min(
            (0.055, 0.12, 0.19)[(index + j) % 3], (high - low) * 0.39 - h - 0.045
        )
        if rise < 0.02:
            continue
        panel("displayStep", col, x, -0.052, low + rise / 2, 0.39, 0.32, rise)
        sample(panel, f, index + j, x, -0.052, low + rise)


def frame(c, s, y, z):
    def put(kind, color, u, v, h, x, d, t, r=0.012):
        c.box(kind, color, s * (c.x - u), y + v, z + h, x, d, t, r)

    return put


def row_samples(put, f, j, u, v, z, n=3):
    def turn(kind, color, a, b, h, w, d, t):
        put(kind, color, b, a, h, d, w, t)

    spacing = 0.401
    if f["models"] and f.get("display") == "dense" and n >= 3:
        extent = max(layer[2] for m in f["models"] for layer in m["layers"]) / 1000
        n = min(6, int(1.27 / (extent + 0.026)))
        spacing = 1.27 / n
    for i in range(n):
        sample(turn, f, j + i, v + (i - (n - 1) / 2) * spacing, u, z)


def desk(put, col):
    for i in (-1, 1):
        put("leg", "walnut", 0.57, 0.724 * i, 0.42, 0.73, 0.08, 0.84)
        put("drawer", col, 0.57, i * 0.341, 0.74, 0.73, 0.672, 0.20)
        put("handle", "brass", 0.958, i * 0.341, 0.74, 0.046, 0.25, 0.028)
    put("shelf", "oak", 0.57, 0, 0.19, 0.72, 1.368, 0.06)
    put("counter", "maple", 0.57, 0, 0.88, 0.84, 1.59, 0.08, 0.024)


def seat(put, col, arms):
    put("footPlate", "iron", 1.55, 0, 0.036, 0.57, 0.58, 0.072, 0.025)
    put("piston", "silver", 1.55, 0, 0.258, 0.14, 0.14, 0.372)
    put("seatPad" if arms else "stool", col, 1.55, 0, 0.504, 0.62, 0.64, 0.12, 0.04)
    if arms:
        put("backrest", col, 1.806, 0, 0.811, 0.108, 0.64, 0.494, 0.032)
        put("headrest", "walnut", 1.806, 0, 1.139, 0.102, 0.36, 0.162)
        for i in (-1, 1):
            put("upright", "silver", 1.55, i * 0.282, 0.642, 0.088, 0.052, 0.156)
            put("armRest", "walnut", 1.49, i * 0.282, 0.75, 0.46, 0.075, 0.06)
        put("shaft", "steel", 1.342, 0, 0.22, 0.276, 0.06, 0.044)
        put("footrest", "iron", 1.128, 0, 0.22, 0.152, 0.46, 0.044)


def stocked(put, col, n):
    for side in (-1, 1):
        put("leg", "walnut", 0.46, side * 0.78, 0.27 * n, 0.59, 0.06, 0.54 * n)
    for i in range(n):
        h = 0.14 + 0.54 * i
        put("shelf", col, 0.46, 0, h - 0.03, 0.58, 1.50, 0.06)
        put("binding", "brass", 0.76, 0, h - 0.03, 0.02, 1.5, 0.048)


def bags(put, u, v, z):
    for i in range(2):
        put(
            "bag", ("ochre", "linen")[i], u, v + 0.225 * i, z + 0.13, 0.158, 0.206, 0.26
        )
        put("fold", "oak", u, v + 0.225 * i, z + 0.27, 0.17, 0.21, 0.02)


def station(put, f, i, op, col):
    if op in ("precision", "pigment"):
        from . import shop_stations

        desk(put, col)
        if op == "precision":
            seat(put, col, False)
            shop_stations.precision(put)
        else:
            shop_stations.pigment(put)
        return
    if op in ("browse", "exhibit", "mechanic", "pour"):
        from . import shop_stations

        if op in ("mechanic", "pour"):
            desk(put, col)
        shop_stations.build(put, f, i, op, col)
        return
    if op == "bake":
        put("plinth", "iron", 0.59, 0, 0.09, 0.70, 1.46, 0.18)
        for j in range(2):
            h = 0.53 + 0.70 * j
            put("oven", "steel", 0.59, 0, h, 0.83, 1.54, 0.7, 0.023)
            put("ovenWindow", "ink", 1.035, -0.158, h - 0.045, 0.06, 1.105, 0.356)
            put("handle", "silver", 1.055, -0.158, h + 0.205, 0.10, 1.07, 0.06)
            for k in (-1, 1):
                put(
                    "dialSide", "ivory", 1.039, 0.56, h + k * 0.142, 0.068, 0.128, 0.128
                )
            put("tray", "iron", 0.59, 0, 1.6 + 0.04 * j, 0.59, 1.12, 0.04)
        row_samples(put, f, i, 0.59, 0, 1.66)
        return
    if op == "sort":
        for k in (-1, 1):
            put("leg", col, 0.59, 0.776 * k, 0.611, 0.764, 0.058, 1.222)
        for j in range(2):
            h = 0.59 + 0.576 * j
            put("tray", "maple", 0.59, 0, h - 0.042, 0.804, 1.494, 0.084)
            for k in (-1, 1):
                put(
                    "rim", "walnut", 0.59 + k * 0.388, 0, h + 0.036, 0.028, 1.494, 0.072
                )
                row_samples(put, f, i + j + (k + 1) // 2, 0.59 + 0.175 * k, 0, h)
        return
    desk(put, col)
    if op == "mirror":
        seat(put, col, True)
        put("frame", "walnut", 0.208, 0, 1.48, 0.08, 1.25, 1.12)
        put("mirrorGlass", "sky", 0.258, 0, 1.48, 0.02, 1.138, 1.005)
        for side in (-1, 1):
            put("binding", "brass", 0.264, side * 0.596, 1.48, 0.032, 0.042, 1.12)
        row_samples(put, f, i, 0.61, -0.466, 0.92, 1)
        row_samples(put, f, i + 1, 0.61, 0.466, 0.92, 1)
    elif op == "rinse":
        put("basin", "ivory", 0.60, 0, 0.963, 0.553, 0.78, 0.086)
        put("drain", "silver", 0.60, 0, 1.013, 0.08, 0.08, 0.014)
        for k in (-1, 1):
            put("rim", "ivory", 0.60 + 0.25 * k, 0, 1.065, 0.053, 0.78, 0.118)
            put("rim", "ivory", 0.60, 0.363 * k, 1.065, 0.447, 0.054, 0.118)
        put("tap", "silver", 0.259, 0, 1.096, 0.048, 0.048, 0.352)
        put("tap", "silver", 0.415, 0, 1.296, 0.36, 0.048, 0.048)
        for k in range(3):
            put(
                "linen",
                ("sage", "ivory", col)[k],
                0.63,
                0.59,
                0.96 + 0.08 * k,
                0.4,
                0.31,
                0.08,
            )
        row_samples(put, f, i, 0.58, -0.59, 0.92, 1)
    elif op == "prep":
        put("board", "oak", 0.59, 0, 0.943, 0.66, 0.85, 0.046)
        put("rollingPin", "maple", 0.58, 0, 1.014, 0.096, 0.51, 0.096, 0.022)
        for k in (-1, 1):
            put("handle", "walnut", 0.58, k * 0.318, 1.014, 0.048, 0.126, 0.048)
            put("jar", "ivory", 0.4, 0.588 * k, 1.092, 0.235, 0.235, 0.344, 0.056)
            put("lid", "oak", 0.4, 0.588 * k, 1.282, 0.248, 0.248, 0.036)
    elif op == "weigh":
        put("scale", col, 0.518, -0.28, 1.081, 0.46, 0.43, 0.322)
        put("dialSide", "ivory", 0.773, -0.28, 1.081, 0.05, 0.292, 0.292)
        put("pointer", "iron", 0.805, -0.25, 1.12, 0.014, 0.014, 0.128)
        put("pan", "silver", 0.518, -0.28, 1.268, 0.506, 0.57, 0.052)
        row_samples(put, f, i, 0.518, -0.28, 1.294, 1)
        bags(put, 0.48, 0.25, 0.92)
    elif op == "wrap":
        put("rollerSide", "linen", 0.564, -0.57, 1.02, 0.653, 0.20, 0.20)
        put("paper", "cream", 0.568, 0.046, 0.926, 0.624, 0.843, 0.012)
        put("ribbon", col, 0.57, 0.035, 0.943, 0.605, 0.038, 0.022)
        for k in (-1, 1):
            put("shear", "silver", 0.52, 0.599 + 0.035 * k, 0.938, 0.345, 0.026, 0.036)
            put("grip", "ink", 0.755, 0.599 + 0.035 * k, 0.938, 0.125, 0.054, 0.036)
    elif op == "consult":
        seat(put, col, False)
        put("book", "walnut", 0.61, 0, 0.943, 0.398, 0.596, 0.046)
        put("page", "linen", 0.61, 0, 0.971, 0.368, 0.561, 0.01)
        put("pen", "ink", 0.61, 0.35, 0.932, 0.229, 0.021, 0.024)
    else:
        for k in (-1, 1):
            put("bin", "ochre", 0.62, 0.35 * k, 0.389, 0.61, 0.56, 0.338)
        row_samples(put, f, i, 0.49, 0, 0.92, 2)


def service(put, f, col, u):
    for i in (-1, 1):
        put("leg", "walnut", u, i * 0.724, 0.44, 0.62, 0.072, 0.88)
    put("counter", col, u, 0, 0.92, 0.692, 1.577, 0.08)
    if f["counter"] == "show":
        for j in range(2):
            put("shelf", "maple", u, 0, 0.036 + j * 0.43, 0.61, 1.376, 0.04)
            row_samples(put, f, j, u, 0, 0.056 + j * 0.43)
        row_samples(put, f, 0, u, 0, 0.96)
    else:
        put("panel", col, u + 0.276, 0, 0.479, 0.066, 1.376, 0.802)
        put("binding", "brass", u + 0.317, 0, 0.71, 0.016, 1.376, 0.046)
        if f["counter"] == "pack":
            bags(put, u, 0.195, 0.96)
        else:
            put("book", "walnut", u, 0.36, 0.999, 0.402, 0.51, 0.078)
            put("page", "ivory", u, 0.36, 1.044, 0.371, 0.479, 0.012)
        row_samples(put, f, 1, u, -0.395, 0.96, 1)


def furnish(c, s, z, f, col):
    from .street_life import bench
    from .trade_display import frames

    n = len(f["line"])
    for i, op in enumerate(f["line"]):
        c.index.item("station_" + op)
        y = (i - (n - 1) / 2) * (2 * c.y - 0.39) / n
        station(frame(c, s, y, z), f, i, op, col)
    if f["seats"]:
        bench(
            c,
            -s,
            -s * (c.x - 0.43),
            -c.y + 0.36 + 0.32 * f["seats"],
            z,
            f["seats"],
            col,
        )
    c.index.item("serviceCounter")
    u = min(c.x - 0.86, 2.54 if f["seats"] else 1.627)
    service(frame(c, -s, -c.y + 1.44, z), f, col, u)
    c.index.item("shopStorage")
    put = frame(c, -s, c.y - 1.052, z)
    stocked(put, col, 4)
    for i in range(4):
        row_samples(put, f, i, 0.46, 0, 0.14 + i * 0.54, 3 - i % 2)
    if f.get("island", "open") != "open":
        island(c, s, z, f, col)
    frames(c, s, z, dict(steps=f["line"]), col)


def island(c, s, z, f, col):
    # Offset to one side of the central strip. Width leaves a second working lane.
    selling = f["island"] == "sales"
    c.index.item("salesIsland" if selling else "prepIsland")
    put = frame(c, s, 0.10, z)
    u = c.x - 1.20
    for hand in (-1, 1):
        put("leg", col, u, hand * 1.014, 0.41, 0.79, 0.112, 0.82)
    put("shelf", "oak", u, 0, 0.19, 0.793, 1.916, 0.066)
    put("top", "maple" if selling else "ivory", u, 0, 0.867, 0.914, 2.281, 0.094, 0.027)
    for i in (-1, 0, 1):
        put("bin", ("walnut", col, "oak")[i + 1], u, i * 0.61, 0.365, 0.68, 0.57, 0.284)
        put("tag", "ivory", u + 0.347, i * 0.61, 0.412, 0.014, 0.181, 0.094)
    if selling:
        for side in (-1, 1):
            put("rim", col, u + side * 0.431, 0, 0.953, 0.049, 2.28, 0.078)
            put("rim", col, u, side * 1.12, 0.953, 0.813, 0.04, 0.078)
        for i in range(3):
            h = i * 0.164
            put("tier", "oak", u, (i - 1) * 0.69, 0.941 + h / 2, 0.79, 0.66, 0.054 + h)
            for j in (-1, 1):
                for k in (-1, 1):
                    sample(
                        put,
                        f,
                        i + (k + 1) // 2,
                        u + 0.197 * j,
                        (i - 1) * 0.69 + k * 0.16,
                        0.968 + h,
                    )
    else:
        put("board", "oak", u, -0.46, 0.947, 0.715, 1.035, 0.066)
        put("tray", col, u, 0.61, 0.944, 0.682, 0.794, 0.06)
        for i in (-1, 1):
            row_samples(put, f, i + 1, u, 0.61 + 0.192 * i, 0.974, 1)


def fascia(panel, f, u, high, step, col):
    # An inset plaque and two horizontal strips. Relief follows the sample cross-section.
    if not f["models"] or "display" not in f:
        return
    layers = f["models"][0]["layers"]
    h = sum(layer[4] for layer in layers)
    w = max(layer[2] for layer in layers)
    z = high + 0.05
    panel("signboard", "ink", u, 0.134, high + 0.17, 0.58, 0.028, 0.28)
    # The inner edge must clear the 0.58 m plaque on narrow bays too.
    band = min(step * 0.26, 2 * (step * 0.31 - 0.305))
    for side in (-1, 1):
        for j in (-1, 1):
            panel(
                "stripe",
                "brass" if j > 0 else "linen",
                u + side * step * 0.31,
                0.136,
                high + 0.17 + 0.029 * j,
                band,
                0.032,
                0.026,
            )
    for shape, tint, a, _, b, _ in layers:
        dz = b / h * 0.24
        panel(
            "crest",
            tint if tint != "ink" else "ivory",
            u,
            0.164,
            z + dz / 2,
            0.39 * a / w,
            0.032,
            dz,
        )
        z += dz
