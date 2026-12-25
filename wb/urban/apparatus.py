"""Apparatus-1. Static assemblies on the local -Y facade, metres, Z up."""

from math import cos, pi, sin

import numpy as np

from wb.common import fields, require

from .forms import Shapes

GUIDE = """
另给 apparatus，默认 null。只按本栋实际功能判断有无标志性外露机械，不给普通建筑装饰性添加。若存在，提交 {"kind":"sails","count":4,"finish":"oak"}，根据原话决定类型、数量、和适合时代的承力构件材质 oak、walnut、iron、bronze。按下列实物的构造关系迁移，不能套用原案例的年代或外观。
sails 风力主轴辐射帆架，count 为帆翼数 2–12，参考 Suffolk 风车。paddles 水力轴轮双圈与横向叶斗，count 为叶斗数 6–24，参考 Melin Bompren。两者依附主跨，风力主轴高置，水力近地。hoist 地面支架、顶部滑轮、卷筒和吊索，count 为并列绳路数 1–4，参考矿井提升架。以上都是实际建在本栋朝南作业面的机构，不能用烟囱或房间名替代。室内器械留给室内设计。"""
LIMITS = {"sails": (2, 12), "paddles": (6, 24), "hoist": (1, 4)}


def check(row):
    require(isinstance(row, dict), "外露机构须为对象或 null")
    fields(row, "kind count finish")
    kind, count = row["kind"], row["count"]
    require(
        isinstance(kind, str) and kind in LIMITS, "机构只选 sails、paddles 或 hoist"
    )
    low, high = LIMITS[kind]
    require(
        type(count) is int and low <= count <= high,
        f"{kind} 数量须为 {low} 至 {high} 的整数",
    )
    require(
        row["finish"] in ("oak", "walnut", "iron", "bronze"), "请选用可用的机构材料"
    )
    return row


def transform(parts, dest, scale, shift):
    scale = np.asarray(scale)
    for color, blocks in parts.items():
        for v, f, n in blocks:
            normals = n / scale
            normals /= np.linalg.norm(normals, axis=1)[:, None]
            dest.blocks[color].append((np.round(v * scale + shift, 6), f, normals))


def frontage(kind, w, d, h):
    return min(
        d * {"sails": 0.14, "paddles": 0.24, "hoist": 0.29}[kind], min(w, h) * 0.32
    )


def rotor(recipe, w, h, mirror, water):
    a, b, _, _, height, *_ = max(recipe["wings"], key=lambda v: v[2] * v[3] * v[4])
    x = (a / 100 - 0.5) * w * (-1 if mirror else 1)
    h *= height / 100
    r = min((w * 0.5 - abs(x)) * 0.94, h * (0.41 if water else 0.44))
    return x, b, r, h


def mount(m, recipe, mirror):
    drive = recipe["apparatus"]
    size = np.asarray(drive["sizeM"], dtype=float)
    w, d, h = size
    kind = drive["kind"]
    width = frontage(kind, w, d, h)
    depth = width / d
    # Preserve the confirmed plot boundary and reserve a clear strip for machinery.
    shell = Shapes()
    transform(m.blocks, shell, [1, 1 - depth, 1], [0, depth / 2, 0])
    extra = Shapes()
    count, material = drive["count"], drive["finish"]
    front = -d / 2
    if kind == "hoist":
        hoist(extra, material, count, front, width, w, h)
    else:
        # Prefer the main span, avoiding narrow rear turrets and short canopies.
        water = kind == "paddles"
        x, b, r, span_height = rotor(recipe, w, h, mirror, water)
        y = front + width * 0.5
        shaft_end = front + width + (d - width) * b / 100
        h = span_height
        z = r * 1.06 if water else min(0.68 * h, h - r * 1.04)
        if water:
            # The race is local to the lot, with no claim of river connectivity.
            extra.box("water", (0, y, 0.103 * r), (w * 0.99, width * 0.92, 0.206 * r))
            for sign in (-1, 1):
                extra.box(
                    "stone",
                    (0, y + sign * width * 0.48, 0.128 * r),
                    (w * 0.99, width * 0.04, 0.256 * r),
                )
        extra.rod(material, (x, y - width * 0.46, z), (x, shaft_end, z), r * 0.067)
        extra.rod(
            "bronze", (x, y - width * 0.39, z), (x, y + width * 0.4, z), r * 0.113
        )
        for i in range(count):
            angle = (i + 0.5) * 2 * pi / count
            u, v = cos(angle), sin(angle)
            axes = np.array([[u, 0, -v], [0, 1, 0], [v, 0, u]])

            def bar(color, t, q, dx, dy, dz, offset=0, axes=axes):
                extra.box(
                    color,
                    np.array([x, y, z]) + axes @ [t * r, offset * width, q * r],
                    (dx * r, dy * width, dz * r),
                    axes,
                )

            if water:
                for edge in (-0.38, 0.38):
                    bar(material, 0.48, 0, 0.90, 0.085, 0.045, edge)
                    a = angle + pi / count
                    mid = 0.92 * r * cos(pi / count)
                    rot = np.array(
                        [[cos(a), 0, -sin(a)], [0, 1, 0], [sin(a), 0, cos(a)]]
                    )
                    extra.box(
                        material,
                        [x + mid * cos(a), y + edge * width, z + mid * sin(a)],
                        (0.06 * r, 0.09 * width, 1.86 * r * sin(pi / count)),
                        rot,
                    )
                bar(
                    "blade" if drive.get("separateBlade") else material,
                    0.94,
                    0,
                    0.115,
                    0.88,
                    0.034,
                )
            else:
                chord = min(0.194, 1.24 / count)
                bar(material, 0.5, 0, 0.98, 0.24, 0.05)
                bar(
                    "blade" if drive.get("separateBlade") else "linen",
                    0.655,
                    chord / 2,
                    0.63,
                    0.055,
                    chord,
                )
                bar(material, 0.655, chord, 0.66, 0.105, 0.018)
                for step in range(7):
                    bar(
                        material,
                        0.34 + 0.105 * step,
                        chord / 2,
                        0.014,
                        0.12,
                        chord + 0.046,
                        -0.05,
                    )
    transform(extra.blocks, shell, 1 / size, 0)
    return shell


def hoist(m, material, count, front, depth, w, h):
    span = min(0.68 * w, 1.05 * h)
    rise = min(0.85 * h, 1.4 * span)
    y = front + depth * 0.5
    post = min(0.057 * span, 0.13 * depth)
    for x in (-span * 0.45, span * 0.45):
        for side in (-1, 1):
            m.beam(material, (x, y + side * depth * 0.4, post / 2), (x, y, rise), post)
        m.box(material, (x, y, 0.31 * rise), (post, 0.62 * depth, post))
        m.box("stone", (x, y, post / 2), (post * 2, 0.94 * depth, post))
    m.box(material, (0, y, rise), (span, post * 1.6, post))
    r = min(0.11 * span, 0.2 * depth)
    z = 0.31 * rise
    m.rod("iron", (-0.48 * span, y, z), (0.48 * span, y, z), r * 0.42)
    m.rod(material, (-0.36 * span, y, z), (0.36 * span, y, z), r)
    for i in range(count):
        x = ((i + 0.5) / count - 0.5) * 0.68 * span
        for top, radius in [(rise, r), (z, 1.16 * r)]:
            m.rod(
                "bronze", (x - post * 0.6, y, top), (x + post * 0.6, y, top), radius, 16
            )
        m.rod("walnut", (x, y + r, z), (x, y + r, rise), post * 0.145, 8)
        m.rod("walnut", (x, y - r, rise), (x, y - r, 0.58 * rise), post * 0.145, 8)
        m.box("iron", (x, y - r, 0.56 * rise), (post, post, post * 1.6))
