"""Exhibit-2. Layered product silhouettes. Display axes right, up, outward."""

from .common import fields, require

VERSION = "Exhibit-2"
GUIDE = """设计一件商品的立体展示模型。product 是具体商品，选择最能认出它的正视或侧视方向，按真实投影和比例设计。不要支架、背景板、包装、招牌、地面。返回 {"sizeMM":[外廓宽,外廓高,展示进深],"parts":[["部件名","形状","颜色",左,下,右,上],...]}。
外廓按现实整数毫米，宽60至2400、高240至2000、展示进深30至420。后续会根据空间统一缩放。parts 由远到近画 5 至 24 个部件，前一件可被后件局部遮挡。同一平面投影允许重叠，自动沿进深错开，未遮挡的部件背靠衬板。每个部件7项。颜色在 colors 中选。投影边界直接用实际整数毫米，左下(0,0)，右上(外廓宽,外廓高)，从底向上，正视图应撑满画幅。左<右，下<上。长杆、细线也请留至少3毫米粗。注意纵横比例，圆形的实际宽与高毫米相等。按外形轮廓、连接关系和标志性细节设计，部件相互衔接，不能全部纵向叠在中线。
形状选 box 矩形，oval 实心椭圆，ring 空心正圆环（轮胎等，自动据横向直径对齐底边），ovalRing 空心椭圆环，waist 上小下大中间收腰的双弧共鸣箱，rise 左下至右上细斜杆 /，fall 左上至右下细斜杆 \\。斜杆只填写两端点的外包框。横竖直杆用 box。可用细长 box 画弦、刻度、细边与接缝。必须按实际比例保留图形的孔、柄、轮廓转折和连接，勿用笼统方块代替整件实物。"""

TOOLS = {
    "box": "stockBox",
    "oval": "dial",
    "ring": "hoop",
    "ovalRing": "hoop",
    "waist": "waist",
    "rise": "riseBar",
    "fall": "fallBar",
}


def validate(reply, product):
    from .shop_program import COLORS

    fields(reply, "sizeMM parts")
    size = reply["sizeMM"]
    require(
        isinstance(size, list) and len(size) == 3 and all(type(d) is int for d in size),
        "sizeMM 必须为宽、高、进深三个整数",
    )
    w, h, d = size
    require(
        60 <= w <= 2400 and 240 <= h <= 2000 and 30 <= d <= 420,
        "外廓毫米请核对宽60至2400、高240至2000、展示进深30至420",
    )
    rows = reply["parts"]
    require(
        isinstance(rows, list) and 5 <= len(rows) <= 24,
        "部件5至24件，突出连接件和能辨认轮廓的特征",
    )
    parts = []
    for line in rows:
        require(isinstance(line, list) and len(line) == 7, "每个部件必须有7项")
        label, shape, color, a, b, c, e = line
        require(
            isinstance(label, str)
            and 0 < len(label.strip()) <= 32
            and shape in TOOLS
            and color in COLORS
            and all(type(i) is int and -500 <= i <= 3000 for i in (a, b, c, e))
            and a < c
            and b < e,
            f"{str(line)[:120]} 检查形体、颜色与实际毫米坐标，顺序左下右上，不是中心宽高",
        )
        parts.append([label, shape, color, a, b, c, e])
    a0, b0 = min(p[3] for p in parts), min(p[4] for p in parts)
    dw, dh = max(p[5] for p in parts) - a0, max(p[6] for p in parts) - b0
    require(dw >= 30 and dh >= 60, "投影过小，坐标按实际毫米，不用百分比")
    # Resolve drawing margins once. Keep the contact line of a round rim fixed.
    for part in parts:
        a, b, c, e = part[3:]
        x, y = (a - a0) * w / dw, (b - b0) * h / dh
        u, v = (c - a0) * w / dw, (e - b0) * h / dh
        if part[1] == "ring":
            dia = min(u - x, h - y)
            x, u = (x + u - dia) / 2, (x + u + dia) / 2
            v = y + dia
        require(min(u - x, v - y) >= 1.5, part[0] + " 太细，请留至少3毫米的正面宽高")
        part[3:] = [round(val, 4) for val in (x, y, u, v)]
    a0, b0, dw, dh = 0, 0, w, h
    layers = []
    for i, (_, _, _, a, b, c, e) in enumerate(parts):
        # Every part starts against the backing or the outermost preceding
        # overlapping rectangle. Do not assume concave cutouts are solid.
        layers.append(
            max(
                [0]
                + [
                    layers[j] + 1
                    for j, (_, _, _, x, y, u, v) in enumerate(parts[:i])
                    if x < c and y < e and u > a and v > b
                ]
            )
        )
    return dict(
        version=VERSION,
        name=product,
        sizeMM=size,
        parts=parts,
        layers=layers,
        content=[a0, b0, dw, dh],
    )


def physical(m):
    """Send F normalized front coordinates in mm, independently of margins."""
    w, h, _ = m["sizeMM"]
    x, y, a, b = m["content"]
    return [
        [
            label,
            shape,
            col,
            round((l - x) * w / a, 1),
            round((z - y) * h / b, 1),
            round((r - x) * w / a, 1),
            round((t - y) * h / b, 1),
        ]
        for label, shape, col, l, z, r, t in m["parts"]
    ]


def projection(model):
    """Coarse normal view for review. Thin parts may vanish at this scale."""
    import numpy as np

    w, h, _ = model["sizeMM"]
    scale = 48 / max(w, h)
    cols, rows = max(1, round(w * scale)), max(1, round(h * scale))
    y, x = np.mgrid[:rows, :cols]
    x, y = (x + 0.5) * w / cols, (rows - y - 0.5) * h / rows
    frame = np.full((rows, cols), ".", dtype="U1")
    # Sample the same cross-sections used in blender_job.
    curve = np.array(
        [
            (0.25, 0),
            (0.389, 0.035),
            (0.473, 0.117),
            (0.5, 0.23),
            (0.474, 0.326),
            (0.397, 0.425),
            (0.333, 0.501),
            (0.319, 0.593),
            (0.383, 0.717),
            (0.386, 0.836),
            (0.32, 0.949),
            (0.18, 1),
        ]
    )
    for i, (_, shape, _, left, base, right, top) in enumerate(model["parts"]):
        u, v = (x - left) / (right - left), (y - base) / (top - base)
        mask = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
        if shape == "waist":
            mask &= abs(u - 0.5) <= np.interp(v, curve[:, 1], curve[:, 0])
        elif shape in ("oval", "ring", "ovalRing"):
            radius = (u - 0.5) ** 2 + (v - 0.5) ** 2
            mask &= radius <= 0.25
            if shape != "oval":
                mask &= radius >= 0.436**2
        elif shape in ("rise", "fall"):
            mask &= abs((u if shape == "rise" else 1 - u) - v) <= 0.092
        frame[mask] = chr(65 + i)
    return ["".join(row) for row in frame]


def envelope(run, task, brief, propose):
    def check(data):
        fields(data, "widthMM depthMM heightMM")
        x = [data["widthMM"], data["depthMM"], data["heightMM"]]
        require(
            all(type(v) is int and 0 < v <= 20000 for v in x),
            "交实际整件宽、深、高三个整数毫米数",
        )
        return x

    return propose(
        run,
        "E",
        "propose",
        "只估计 product 单件成品通常摆放时的实际外廓毫米。不要包装、支座、配件、缩小模型或陈列柜。只返回三个字段 widthMM 为宽、depthMM 为进深、heightMM 为高，分别是毫米正整数，不能嵌套。",
        dict(product=brief["product"]),
        check,
        task,
        alternative=lambda exc: None,
    )


def fit(m, width, height, depth):
    w, h, d = m["sizeMM"]
    scale = min(1, width * 1000 / w, height * 1000 / h)
    return (
        w / 1000 * scale,
        h / 1000 * scale,
        min(depth, max(0.05, d / 1000 * scale)),
        scale,
    )


def count_drawn(m, size):
    w, h, _, _ = size
    _, _, dw, dh = m["content"]
    return sum(
        min(w * (c - a) / dw, h * (e - b) / dh) > 0.0011
        for _, _, _, a, b, c, e in m["parts"]
    )


def draw(put, m, center, back, bottom, size, side):
    w, h, d, _ = size
    a0, b0, dw, dh = m["content"]
    step = d / (1 + max(m["layers"]))
    for (_, shape, col, a, b, c, e), layer in zip(m["parts"], m["layers"]):
        width, height = w * (c - a) / dw, h * (e - b) / dh
        # A very fine printed feature would not survive the geometry budget.
        if min(width, height) <= 0.0011:
            continue
        x = center + w * ((a + c - 2 * a0) / dw - 1) / 2
        y = back + step * (layer + 0.5)
        z = bottom + h * (b + e - 2 * b0) / dh / 2
        kind = TOOLS[shape]
        if side:
            put(
                kind + ("Side" if shape != "box" else ""),
                col,
                y,
                x,
                z,
                step,
                width,
                height,
            )
        else:
            put(kind, col, x, y, z, width, step, height)


def stand(put, m, col):
    put("case", col, 0.56, 0, 0.136, 0.69, 1.48, 0.272)
    put("top", "oak", 0.56, 0, 0.312, 0.76, 1.59, 0.08)
    put("lining", "linen", 0.22, 0, 1.172, 0.064, 1.53, 1.64)
    n = 2 if m["sizeMM"][0] <= 680 else 1
    size = fit(m, 1.46 / n - 0.042, 1.49, 0.42)
    for j in range(n):
        x = (j - (n - 1) / 2) * 0.75
        put("stockPlinth", "walnut", 0.534, x, 0.386, 0.564, 1.46 / n - 0.018, 0.068)
        draw(put, m, x, 0.252, 0.42, size, True)


def window(panel, m, center, low, width, high, col):
    if width < 0.7 or high - low < 1:
        return False
    # Preserve both pre-existing opening probes at ±0.23 of the clear width.
    clear = width * 0.45 - 0.074
    count = 2 if m["sizeMM"][0] <= 680 and clear >= 1.04 else 1
    size = fit(m, (clear - 0.16 * (count - 1)) / count, high - low - 0.61, 0.256)
    w, h, d, _ = size
    if count_drawn(m, size) < len(m["parts"]) * 0.75:
        return False
    for j in range(count):
        x = center + (j - (count - 1) / 2) * (w + 0.16)
        panel("displayStep", col, x, -0.047, low + 0.063, w + 0.088, 0.344, 0.126)
        panel(
            "lining",
            "linen",
            x,
            -0.193,
            low + 0.126 + (h + 0.05) / 2,
            w + 0.052,
            0.034,
            h + 0.05,
        )
        draw(panel, m, x, -0.176, low + 0.126, size, False)
    return True


def representative(m):
    w, h, d, scale = fit(m, 0.688 if m["sizeMM"][0] <= 680 else 1.418, 1.49, 0.42)
    return dict(
        version=m["version"],
        object=m["name"],
        displayWHDepthM=[round(v, 4) for v in (w, h, d)],
        scale=round(scale, 3),
        parts=[a[0] for a in m["parts"]],
        limit="衬板分层立体模型，进深经压缩，非可用实物",
    )
