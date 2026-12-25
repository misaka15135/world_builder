"""ShopProgram-2. Fixtures in metres, exhibit sections in integer millimetres."""

from wb.common import fields, require

GUIDE = """为本户的立式展台设计一件实际销售的大件成品。商品为 product。只建这个商品本体，不要建货柜、包装、招牌或支架。突出能让顾客一眼辨识的特征，外轮廓、部件比例与显著配色按实际物件设计。只交 parts，一个从最低点到最高点的部件数组。顺序要符合成品正常直立时的各部件相对位置，长件按自身真实长宽比，不能为适应下方宽度而扩大。每行必须是七项数组 [该处实际部件名,形状,颜色,正面宽,进深,高,正面细节]。把实物分为3至12层。各层自动在下层顶面居中，尺寸为整数毫米，正面宽30至600、进深24至420、高8至650。颜色限 colors。总高度350至1500毫米。按真实大小设计，不能把实物缩为玩具。轮廓宜有明显不同的宽窄节奏和侧影。形状 box 为倒角长方体，round 为竖椭圆柱，bulb 为上下收口的鼓腹体。正面细节仅在 box 层可选，其余填 none。disc 为中央深色圆面，ribs 为三条贯穿高向的浅色细线，label 为铜制铭牌，none 为素面。先判断实物自下而上有哪些形体转折和标志性部件，再分配各自宽深高。顶端细部和细长件应严格与真实宽度比例相符，不能均匀缩小相邻层。不得仅用不同颜色的相同方块。"""


def sections(reply, product):
    fields(reply, "parts")
    rows = reply["parts"]
    require(
        isinstance(rows, list) and 3 <= len(rows) <= 12, "按实物自下而上拆为3至12段"
    )
    require(
        all(
            isinstance(r, list)
            and len(r) == 7
            and isinstance(r[0], str)
            and 0 < len(r[0].strip()) <= 32
            for r in rows
        ),
        "每段先说明真实部件名称，再提交形体、颜色、宽深高和正面细节，共七项",
    )
    m = validate(dict(name=product, layers=[r[1:] for r in rows]))
    return dict(m, sections=[r[0] for r in rows])


def validate(reply):
    from .shop_program import COLORS

    fields(reply, "name layers")
    layers = reply["layers"]
    require(
        isinstance(reply["name"], str)
        and 0 < len(reply["name"].strip()) <= 30
        and isinstance(layers, list)
        and 3 <= len(layers) <= 12,
        "请提交一件实物，名称不超过30字，3至12层",
    )
    for layer in layers:
        require(isinstance(layer, list) and len(layer) == 6, "每层须提交六项")
        shape, tint, w, d, h, detail = layer
        require(
            shape in ("box", "round", "bulb")
            and tint in COLORS
            and all(type(v) == int for v in (w, d, h))
            and 30 <= w <= 600
            and 24 <= d <= 420
            and 8 <= h <= 650
            and (
                detail == "none"
                or (shape == "box" and detail in ("ribs", "disc", "label"))
            ),
            f"{str(layer)[:76]} 无效，核对颜色、宽30至600、深24至420、高8至650毫米，圆截面不加正面细节",
        )
    total = sum(a[4] for a in layers)
    require(350 <= total <= 1500, f"总高{total}毫米，请控制在350至1500毫米")
    require(
        len({(l[0], l[2], l[3]) for l in layers}) > 1, "按实物轮廓分层，核对宽度和深度"
    )
    return reply


def exhibit(put, f, col):
    if (f.get("exhibit") or {}).get("parts"):
        from .exhibit import stand

        return stand(put, f["exhibit"], col)
    put("case", col, 0.56, 0, 0.17, 0.69, 1.48, 0.34)
    put("top", "oak", 0.56, 0, 0.38, 0.76, 1.59, 0.08)
    put("lining", "linen", 0.22, 0, 1.22, 0.064, 1.49, 1.60)
    for j in (-1, 1):
        v = j * 0.376
        put("stockPlinth", "walnut", 0.59, v, 0.454, 0.56, 0.68, 0.068)
        if not f.get("exhibit"):
            continue
        z = 0.488
        for shape, tint, w, d, h, detail in f["exhibit"]["layers"]:
            w, d, h = w / 1000, d / 1000, h / 1000
            put("stock" + shape.title(), tint, 0.59, v, z + h / 2, d, w, h)
            x = 0.59 + d / 2
            if detail == "ribs":
                for k in (-1, 0, 1):
                    put(
                        "rib",
                        "ivory",
                        x + 0.002,
                        v + k * w * 0.2,
                        z + h / 2,
                        0.004,
                        0.004,
                        h * 0.76,
                    )
            if detail == "disc":
                dia = min(w, h) * 0.51
                put("dialSide", "ink", x + 0.004, v, z + h / 2, 0.008, dia, dia)
            if detail == "label":
                put("tag", "brass", x + 0.003, v, z + h / 2, 0.006, w * 0.49, h * 0.31)
            z += h


def mechanical(put, col):
    put("pegboard", "slate", 0.213, 0, 1.404, 0.064, 1.48, 0.968)
    for i in range(4):
        y = -0.58 + 0.168 * i
        h = 0.46 - 0.044 * i
        put("hook", "brass", 0.271, y, 1.746, 0.052, 0.055, 0.04)
        put("wrench", "steel", 0.265, y, 1.726 - h / 2, 0.04, 0.052, h)
        put("jaw", "silver", 0.265, y, 1.699 - h, 0.04, 0.124, 0.054)
        for j in (-1, 1):
            put("jaw", "silver", 0.265, y + j * 0.046, 1.645 - h, 0.04, 0.032, 0.054)
    for j in range(2):
        put("toolGrip", col, 0.273, 0.393 + 0.154 * j, 1.51, 0.056, 0.068, 0.3)
        put("shaft", "steel", 0.273, 0.393 + 0.154 * j, 1.251, 0.042, 0.043, 0.218)
    put("handle", "maple", 0.278, 0.107, 1.42, 0.066, 0.066, 0.55)
    put("hammerHead", "iron", 0.278, 0.107, 1.745, 0.066, 0.278, 0.10)
    put("tray", "iron", 0.586, 0.454, 0.95, 0.475, 0.43, 0.06)
    for i in range(3):
        put("flangeSide", "steel", 0.571, 0.315 + i * 0.136, 1.04, 0.174, 0.12, 0.12)
    put("clamp", "iron", 0.764, -0.338, 1.014, 0.338, 0.285, 0.188)
    for side in (-1, 1):
        put("jaw", "steel", 0.801, -0.338 + side * 0.126, 1.153, 0.31, 0.081, 0.09)
    put("rollerSide", "silver", 0.998, -0.338, 1.039, 0.13, 0.08, 0.08)


def pour(put, col):
    put("brewer", col, 0.39, -0.277, 1.269, 0.373, 0.862, 0.698)
    put("panel", "steel", 0.715, -0.277, 0.944, 0.277, 0.816, 0.048)
    put("binding", "silver", 0.711, -0.277, 1.507, 0.269, 0.844, 0.219)
    for j in range(2):
        v = -0.47 + 0.394 * j
        put("dialSide", "ink", 0.859, v, 1.526, 0.027, 0.151, 0.151)
        put("nozzle", "iron", 0.704, v, 1.344, 0.089, 0.086, 0.107)
        put("cup", "cream", 0.704, v, 1.041, 0.149, 0.149, 0.146)
        put("handle", "ivory", 0.706, v + 0.093, 1.041, 0.057, 0.037, 0.05)
    put("case", "walnut", 0.415, 0.44, 1.139, 0.37, 0.384, 0.438)
    put("hopper", "steel", 0.415, 0.44, 1.503, 0.322, 0.322, 0.29)
    put("lid", "ink", 0.415, 0.44, 1.664, 0.329, 0.329, 0.032)
    put("tray", "silver", 0.769, 0.434, 0.933, 0.292, 0.28, 0.026)
    put("cup", "cream", 0.758, 0.436, 1.036, 0.186, 0.186, 0.18)


def browse(put, i, col):
    palette = (
        "teal",
        "walnut",
        "honey",
        "sage",
        "red",
        "cream",
        "ochre",
        "wine",
        "maple",
        "cobalt",
    )
    for sign in (-1, 1):
        put("leg", col, 0.421, 0.76 * sign, 0.982, 0.456, 0.052, 1.964)
    for j, h in enumerate((0.17, 1.05, 1.52)):
        put("shelf", "oak", 0.421, 0, h - 0.026, 0.456, 1.468, 0.052)
        for k in range(18):
            height = 0.244 + 0.019 * ((k * 13 + j * 5 + i) % 8)
            v = (k - 8.5) * 0.079
            color = palette[(j * 7 + i + 3 * k + k // 4) % len(palette)]
            put("spine", color, 0.454, v, h + height / 2, 0.306, 0.071, height)
            put(
                "tag",
                "ivory" if color != "cream" else "walnut",
                0.612,
                v,
                h + height * 0.72,
                0.01,
                0.048,
                0.039,
            )
    put("readingBoard", "oak", 0.649, 0, 0.764, 0.91, 1.467, 0.078)
    for j in (-1, 1):
        put("book", col, 0.839, j * 0.169, 0.82, 0.39, 0.336, 0.034)
        put("page", "linen", 0.839, j * 0.169, 0.851, 0.354, 0.297, 0.028)
        for k in range(5):
            put(
                "line",
                "slate",
                0.752 + 0.043 * k,
                j * 0.169,
                0.867,
                0.007,
                0.19 - 0.02 * (k % 2),
                0.004,
            )


def build(put, f, i, op, col):
    if op == "browse":
        browse(put, i, col)
    elif op == "mechanic":
        mechanical(put, col)
    elif op == "pour":
        pour(put, col)
    else:
        exhibit(put, f, col)


def precision(put):
    """Bench top is at 0.92. Upright lens and static tool kit, all lengths in m."""
    put("workPad", "teal", 0.674, 0, 0.927, 0.532, 0.762, 0.014)
    put("footPlate", "iron", 0.275, 0, 0.948, 0.19, 0.31, 0.056)
    put("upright", "steel", 0.274, 0, 1.205, 0.046, 0.052, 0.458)
    put("armRest", "iron", 0.399, 0, 1.454, 0.296, 0.052, 0.04)
    put("lensMount", "walnut", 0.684, 0, 1.454, 0.274, 0.274, 0.064)
    put("lens", "sky", 0.684, 0, 1.497, 0.235, 0.235, 0.022)
    put("microPart", "brass", 0.684, 0, 0.953, 0.143, 0.143, 0.038)
    put("microPart", "silver", 0.684, 0, 0.977, 0.104, 0.104, 0.01)
    put("microPart", "iron", 0.684, 0, 0.988, 0.033, 0.033, 0.012)
    put("organizer", "walnut", 0.44, 0.565, 0.943, 0.44, 0.323, 0.046)
    for j in range(3):
        x = 0.30 + j * 0.14
        for k in range(2):
            y = 0.49 + 0.15 * k
            put("tray", "linen", x, y, 0.974, 0.125, 0.132, 0.016)
            put(
                "microPart",
                ("brass", "iron", "steel")[(j + k) % 3],
                x,
                y,
                0.994,
                0.044 + j * 0.011,
                0.044 + j * 0.011,
                0.024,
            )
    for sign in (-1, 1):
        put("tweezer", "steel", 0.704, 0.21 + sign * 0.014, 0.94, 0.17, 0.009, 0.012)
    put("binding", "iron", 0.777, 0.21, 0.94, 0.024, 0.019, 0.012)
    put("bin", "oak", 0.445, -0.558, 0.963, 0.254, 0.344, 0.086)
    for j, color in enumerate(("red", "ochre", "teal", "cobalt")):
        y = -0.675 + j * 0.078
        h = 0.125 + 0.021 * j
        put("fineDriver", color, 0.448, y, 1.006 + h / 2, 0.041, 0.041, h)
        put("shaft", "silver", 0.448, y, 1.046 + h, 0.012, 0.012, 0.08)


def pigment(put):
    colors = ("red", "rose", "orange", "honey", "jade", "teal", "cobalt", "plum")
    for level in range(2):
        x = 0.298 + level * 0.23
        h = 0.195 - 0.128 * level
        put("shelf", "walnut", x, 0.199, 0.92 + h / 2, 0.212, 1.062, h)
        for i, tint in enumerate(colors):
            y = -0.249 + 0.128 * i
            put(
                "paintPot",
                colors[(i + 3 * level) % 8],
                x,
                y,
                0.995 + h,
                0.114,
                0.114,
                0.15,
            )
            put("lid", "ivory", x, y, 1.104 + h, 0.105, 0.105, 0.068)
    put("board", "linen", 0.82, 0.198, 0.934, 0.248, 1.043, 0.028)
    for i, tint in enumerate(colors):
        put("swatch", tint, 0.82, -0.23 + 0.122 * i, 0.952, 0.158, 0.102, 0.008)
    for j in range(2):
        y = -0.529
        x = 0.349 + j * 0.364
        put("paintPot", ("cream", "slate")[j], x, y, 1.043, 0.292, 0.292, 0.246)
        for k in range(6):
            u = x + (0.044 if k % 2 else -0.044)
            v = y + (k // 2 - 1) * 0.082
            h = 0.117 + 0.026 * ((j + k * 3) % 5)
            put("paintBrush", "maple", u, v, 1.166 + h / 2, 0.024, 0.024, h)
            put("ferrule", "silver", u, v, 1.19 + h, 0.031, 0.031, 0.048)
            put(
                "bristle",
                ("walnut", "ochre")[k % 2],
                u,
                v,
                1.246 + h,
                0.036,
                0.036,
                0.064,
            )
