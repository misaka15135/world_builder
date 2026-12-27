"""Furnishings-1. Closed, independently finishable parts in ENU metres, front −Y."""

from math import cos, pi, sin
from random import Random

import numpy as np

from wb.geometry import Asset
from wb.parametric.kit import Mesh, rot, sphere


class Assembly(Mesh):
    """Keep named details independently selectable even when finishes match."""

    def pack(self, tag, namespace="compose"):
        raw, slots = super().pack(tag, namespace)
        if not any("@" in c for c in slots):
            return raw, slots
        names = [c.partition("@")[0] for c in slots]
        palette = list(dict.fromkeys(names))
        parts = []
        for part in raw.mesh["parts"]:
            color, _, name = part["name"].partition("@")
            parts.append(dict(part, slot=palette.index(color), name=name or color))
        return Asset(
            dict(raw.mesh, parts=parts), raw.tool, raw.parameters, raw.version
        ), palette


def panel(m, color, center, size, radius):
    """Rounded corners and two edge bevels on a solid horizontal board."""
    a, b, h = np.asarray(size) / 2
    bevel = min(0.4 * radius, 0.35 * h)
    vertices = []
    faces = []
    count = 24
    for j, (z, inset) in enumerate(
        ((-h, bevel), (-h + bevel, 0), (h - bevel, 0), (h, bevel))
    ):
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for k in range(6):
                angle = (i + k / 5) * pi / 2
                vertices.append(
                    [
                        sx * (a - radius) + (radius - inset) * cos(angle),
                        sy * (b - radius) + (radius - inset) * sin(angle),
                        z,
                    ]
                )
        if j:
            for k in range(count):
                start = (j - 1) * count + k
                end = (j - 1) * count + (k + 1) % count
                faces.extend(
                    ([start, end, end + count], [start, end + count, start + count])
                )
    for k in range(1, count - 1):
        faces.extend(([0, k + 1, k], [3 * count, 3 * count + k, 3 * count + k + 1]))
    m.add(color, np.asarray(vertices) + center, faces)


def round_table():
    m = Mesh()
    m.turn(
        "base@桌面",
        (0, 0, 0.694),
        [(0.378, 0), (0.397, 0.009), (0.4, 0.037), (0.397, 0.045), (0.388, 0.05)],
        48,
    )
    m.turn(
        "ink@桌腿",
        (0, 0, 0.038),
        [
            (0.085, 0),
            (0.055, 0.055),
            (0.035, 0.19),
            (0.035, 0.56),
            (0.065, 0.61),
            (0.14, 0.645),
            (0.14, 0.656),
        ],
        28,
    )
    m.turn(
        "ink@底座",
        (0, 0, 0),
        [(0.269, 0), (0.269, 0.014), (0.235, 0.023), (0.10, 0.038)],
        40,
    )
    m.rod("brass@铜箍", (0, 0, 0.088), (0, 0, 0.113), 0.06, 32)
    return m


def work_table():
    m = Mesh()
    panel(m, "base@桌面", (0, 0, 0.728), (1.6, 0.82, 0.046), 0.028)
    for x in [-0.705, 0.705]:
        for y in [-0.325, 0.325]:
            m.box("base@桌腿", (x, y, 0.359), (0.061, 0.061, 0.692))
            m.box("ink@脚垫", (x, y, 0.0065), (0.059, 0.059, 0.013))
        m.box("base@横撑", (x, 0, 0.22), (0.035, 0.595, 0.047))
    for y in [-0.33, 0.33]:
        m.box("base@裙板", (0, y, 0.662), (1.349, 0.033, 0.086))
    return m


def wood_chair():
    m = Mesh()
    panel(m, "base@座面", (0, 0, 0.436), (0.459, 0.44, 0.042), 0.052)
    for x in [-0.188, 0.188]:
        for y in [-0.173, 0.173]:
            m.rod("base@椅腿", (x * 1.12, y * 1.12, 0), (x, y, 0.422), 0.015, 12, 0.024)
        m.rod("base@横撑", (x * 1.048, -0.182, 0.22), (x * 1.048, 0.182, 0.22), 0.013)
        m.rod("base@靠背立柱", (x, 0.178, 0.45), (x, 0.224, 0.835), 0.018, 12, 0.015)
    for j in range(-2, 3):
        m.beam(
            "base@椅背",
            (j * 0.056, 0.18, 0.457),
            (j * 0.056, 0.217, 0.754),
            0.021,
            0.014,
        )
    m.box("base@椅背", (0, 0.223, 0.796), (0.443, 0.047, 0.102), rot(-0.115, (1, 0, 0)))
    m.box("base@前横档", (0, -0.176, 0.389), (0.375, 0.025, 0.052))
    return m


def stool():
    m = Mesh()
    m.turn(
        "base@凳面",
        (0, 0, 0.414),
        [(0.172, 0), (0.19, 0.008), (0.19, 0.036), (0.18, 0.043)],
        36,
    )
    for i in range(4):
        a, b = i * pi / 2 + pi / 4, (i + 1) * pi / 2 + pi / 4
        m.rod(
            "base@凳腿",
            (0.187 * cos(a), 0.187 * sin(a), 0),
            (0.126 * cos(a), 0.126 * sin(a), 0.42),
            0.015,
            12,
            0.024,
        )
        m.rod(
            "base@横撑",
            (0.167 * cos(a), 0.167 * sin(a), 0.14),
            (0.167 * cos(b), 0.167 * sin(b), 0.14),
            0.012,
        )
    return m


def counter():
    m = Mesh()
    m.box("base@柜体", (0, 0, 0.479), (2.74, 0.764, 0.805))
    m.box("walnut@踢脚板", (0, 0, 0.03825), (2.61, 0.696, 0.0765))
    m.box("limestone@台面", (0, 0, 0.912), (2.83, 0.83, 0.061))
    for j in range(37):
        m.box("base@正面格栅", ((j - 18) * 0.073, -0.394, 0.479), (0.042, 0.024, 0.775))
    for z in [0.12, 0.845]:
        m.box("brass@金属收口", (0, -0.411, z), (2.725, 0.01, 0.014))
    return m


def espresso_counter():
    m = counter()
    x, z = -0.475, 0.9425
    m.box("iron@咖啡机底盘", (x, -0.02, z + 0.029), (0.746, 0.444, 0.058))
    for dx in [-0.325, 0.325]:
        m.box("steel@咖啡机侧板", (x + dx, 0.082, z + 0.196), (0.078, 0.24, 0.276))
    m.box("ink@咖啡机背板", (x, 0.182, z + 0.196), (0.572, 0.038, 0.276))
    m.box("silver@咖啡机机身", (x, 0, z + 0.413), (0.746, 0.409, 0.158))
    m.box("ink@咖啡机面板", (x, -0.212, z + 0.415), (0.70, 0.015, 0.097))
    for dx in [-0.158, 0.158]:
        m.rod(
            "bronze@冲煮头",
            (x + dx, -0.114, z + 0.28),
            (x + dx, -0.114, z + 0.334),
            0.063,
            20,
        )
        m.rod(
            "ink@手柄",
            (x + dx, -0.114, z + 0.304),
            (x + dx + 0.071, -0.343, z + 0.304),
            0.018,
        )
        for u in [-0.062, 0, 0.062]:
            m.rod(
                "silver@按键",
                (x + dx + u, -0.219, z + 0.408),
                (x + dx + u, -0.234, z + 0.408),
                0.012,
                12,
            )
        m.rod(
            "ivory@咖啡杯",
            (x + dx, -0.14, z + 0.058),
            (x + dx, -0.14, z + 0.136),
            0.033,
            20,
            0.046,
        )
        m.rod(
            "burr@咖啡",
            (x + dx, -0.14, z + 0.136),
            (x + dx, -0.14, z + 0.138),
            0.039,
            20,
        )
    m.rod(
        "silver@蒸汽管",
        (x + 0.311, -0.156, z + 0.335),
        (x + 0.408, -0.224, z + 0.133),
        0.009,
    )
    for dx in [-0.26, -0.151, -0.042, 0.067, 0.176, 0.285]:
        m.rod(
            "white@杯架",
            (x + dx, 0.06, z + 0.492),
            (x + dx, 0.06, z + 0.577),
            0.047,
            18,
            0.035,
        )
    m.rod("ink@磨豆机", (x + 0.60, 0.045, z), (x + 0.60, 0.045, z + 0.31), 0.096, 18)
    m.turn(
        "walnut@豆仓",
        (x + 0.60, 0.045, z + 0.31),
        [(0.06, 0), (0.108, 0.079), (0.108, 0.19), (0.112, 0.205)],
        24,
    )
    m.box("ink@收银终端", (0.801, 0.03, z + 0.021), (0.343, 0.223, 0.042))
    m.rod("ink@收银终端", (0.801, 0.03, z + 0.042), (0.801, 0.03, z + 0.225), 0.028)
    m.box(
        "ink@收银屏",
        (0.801, 0.03, z + 0.229),
        (0.343, 0.032, 0.216),
        rot(0.23, (1, 0, 0)),
    )
    m.box(
        "steel@显示面",
        (0.801, 0.013, z + 0.225),
        (0.314, 0.006, 0.185),
        rot(0.23, (1, 0, 0)),
    )
    return m


def floor_lamp():
    m = Mesh()
    m.rod("base@灯杆", (0, 0, 0.04), (0, 0, 1.46), 0.015, 18)
    m.turn(
        "base@灯座",
        (0, 0, 0),
        [(0.174, 0), (0.174, 0.024), (0.146, 0.038), (0.048, 0.051)],
        32,
    )
    m.rod("base@灯颈", (0, 0, 1.28), (0, 0, 1.38), 0.046, 22)
    m.rod("work_light@灯罩", (0, 0, 1.34), (0, 0, 1.65), 0.231, 32, 0.15)
    for z, r in [(1.34, 0.234), (1.64, 0.155)]:
        m.rod("brass@包边", (0, 0, z), (0, 0, z + 0.012), r, 32)
    m.ball("base@顶饰", (0, 0, 1.66), (0.024, 0.024, 0.027))
    return m


def bench():
    m = Mesh()
    for j in range(5):
        m.box("base@座板", (0, -0.202 + j * 0.093, 0.437), (1.84, 0.081, 0.039))
    for i in range(3):
        m.box(
            "base@椅背",
            (0, 0.195 + i * 0.023, 0.577 + i * 0.113),
            (1.84, 0.038, 0.097),
            rot(-0.19, (1, 0, 0)),
        )
    for x in [-0.695, 0.695]:
        for y in [-0.174, 0.174]:
            m.box("iron@椅脚", (x, y, 0.018), (0.103, 0.121, 0.036))
            m.box("iron@腿架", (x, y, 0.205), (0.054, 0.054, 0.338))
        m.box("iron@横梁", (x, 0, 0.396), (0.068, 0.485, 0.044))
        m.beam("iron@背撑", (x, 0.195, 0.384), (x, 0.287, 0.852), 0.052, 0.049)
        m.rod("iron@扶手", (x, -0.179, 0.419), (x, -0.179, 0.659), 0.024)
        m.box("iron@扶手", (x, 0.006, 0.657), (0.068, 0.429, 0.039))
    return m


def easel():
    m = Mesh()
    for s in (-1, 1):
        m.beam(
            "base@画架支腿",
            (s * 0.34, -0.21, 0.012),
            (s * 0.121, 0.077, 1.598),
            0.044,
            0.045,
        )
    m.beam("base@后支腿", (0, 0.467, 0.012), (0, 0.066, 1.493), 0.051, 0.048)
    m.beam("base@立柱", (0, -0.16, 0.27), (0, 0.132, 1.86), 0.064, 0.046)
    m.box("base@托板", (0, -0.166, 0.53), (0.815, 0.152, 0.06))
    m.box(
        "linen@画布", (0, -0.112, 1.022), (0.657, 0.043, 0.935), rot(-0.18, (1, 0, 0))
    )
    m.box("base@顶夹", (0, -0.021, 1.504), (0.188, 0.09, 0.062))
    m.rod("brass@旋钮", (0, -0.079, 1.505), (0, -0.058, 1.505), 0.027, 18)
    return m


def studio_shelf():
    m = Mesh()
    for x in [-0.664, 0.664]:
        m.box("base@侧板", (x, 0, 0.895), (0.04, 0.345, 1.79))
    for j in range(6):
        z = 0.073 + 0.337 * j
        m.box("base@层板", (0, 0, z), (1.288, 0.338, 0.036))
        if j == 5:
            continue
        for i in range(8):
            x = (i - 3.5) * 0.149
            h = 0.152 + 0.053 * ((i + 2 * j) % 3)
            pigment = (
                "rust",
                "sun",
                "steel",
                "jade",
                "cream",
                "indigo",
                "ochre",
                "tile",
            )[(i + j) % 8]
            m.rod(
                pigment + "@颜料罐",
                (x, -0.062, z + 0.018),
                (x, -0.062, z + h),
                0.057,
                14,
            )
            m.rod(
                "ivory@罐盖", (x, -0.062, z + h), (x, -0.062, z + h + 0.023), 0.06, 14
            )
    return m


def cushion(m, color, center, size, tilt=0):
    """Rounded upholstery. Superellipsoid normals follow the implicit surface."""
    vertices, faces = sphere(32)
    half = np.asarray(size) / 2
    matrix = rot(tilt, (1, 0, 0))
    # The exponent controls corner roundness without changing the fitted envelope.
    shape = np.sign(vertices) * np.abs(vertices) ** 0.36
    normal = np.sign(shape) * np.abs(shape) ** (2 / 0.36 - 1) / half
    m.add(color, (shape * half) @ matrix.T + center, faces, normal @ matrix.T)


def loveseat():
    m = Mesh()
    for x in (-0.75, 0.75):
        for y in (-0.32, 0.32):
            m.rod(
                "oak@沙发脚", (x * 1.036, y * 1.08, 0), (x, y, 0.195), 0.028, 16, 0.042
            )
        cushion(m, "base@扶手", (x * 1.095, 0, 0.433), (0.174, 0.877, 0.455))
    m.box("oak@底框", (0, 0, 0.187), (1.704, 0.78, 0.061))
    cushion(m, "base@软包底座", (0, 0, 0.267), (1.78, 0.84, 0.164))
    cushion(m, "base@靠背框", (0, 0.357, 0.535), (1.68, 0.177, 0.58), -0.056)
    for x in (-0.364, 0.364):
        cushion(m, "base@座垫", (x, -0.086, 0.395), (0.726, 0.706, 0.171))
        cushion(m, "base@靠垫", (x, 0.194, 0.647), (0.722, 0.209, 0.472), -0.135)
    return m


def coffee_table():
    m = Mesh()
    panel(m, "base@桌面", (0, 0, 0.406), (1.10, 0.596, 0.043), 0.092)
    for x in (-0.431, 0.431):
        for y in (-0.196, 0.196):
            m.rod("base@桌腿", (x * 1.118, y * 1.2, 0), (x, y, 0.386), 0.023, 16, 0.031)
        m.box("base@裙板", (x, 0, 0.357), (0.035, 0.39, 0.055))
    for y in (-0.196, 0.196):
        m.box("base@裙板", (0, y, 0.357), (0.86, 0.035, 0.055))
    panel(m, "base@下层搁板", (0, 0, 0.147), (0.845, 0.385, 0.024), 0.038)
    return m


def area_rug():
    """An inset border, bands and a level pile. No intersecting decals."""
    m = Mesh()
    x, y = 1.2, 0.8
    for label, width in (
        ("base@包边", 0.04),
        ("linen@饰边", 0.016),
        ("base@织面", 0.064),
        ("linen@细边", 0.009),
    ):
        for side in (-1, 1):
            m.box(label, (0, side * (y - width / 2), 0.008), (x * 2, width, 0.016))
            m.box(
                label,
                (side * (x - width / 2), 0, 0.008),
                (width, 2 * (y - width), 0.016),
            )
        x -= width
        y -= width
    m.box("base@织面", (0, 0, 0.008), (x * 2, y * 2, 0.016))
    return m


def bookcase():
    """Four shelves with independent sides, top, boards and retained books."""
    m = Mesh()
    rng = Random(914)
    m.box("base@背板", (0, 0.156, 0.852), (1.174, 0.017, 1.56))
    m.box("walnut@踢脚板", (0, 0, 0.036), (1.096, 0.302, 0.072))
    for x in (-0.579, 0.579):
        m.box("base@侧板", (x, -0.013, 0.852), (0.035, 0.321, 1.56))
    panel(m, "base@顶板", (0, -0.009, 1.65), (1.215, 0.354, 0.036), 0.012)
    for i in range(4):
        z = 0.09 + i * 0.39
        m.box("base@层板", (0, -0.013, z), (1.123, 0.321, 0.036))
        x = -0.538
        while x < 0.48:
            thickness = rng.uniform(0.022, 0.056)
            height = rng.uniform(0.211, 0.326)
            depth = rng.uniform(0.169, 0.243)
            c = rng.choice(
                ("wine", "teal", "honey", "brick", "navy", "cream", "olive", "cobalt")
            )
            m.box(
                c + "@书脊",
                (x + thickness * 0.5, 0.125 - depth / 2, z + 0.018 + height / 2),
                (thickness, depth, height),
            )
            if rng.random() < 0.72:
                for gap in (0.027, 0.04):
                    m.box(
                        "linen@烫印",
                        (x + thickness * 0.5, 0.124 - depth, z + 0.018 + height - gap),
                        (thickness * 0.76, 0.002, 0.004),
                    )
            x += thickness + 0.003
            if -0.125 < x < 0.02 and i % 2:
                x += 0.17
    return m


def wardrobe():
    m = Mesh()
    m.box("walnut@底座", (0, 0.01, 0.055), (1.486, 0.51, 0.11))
    m.box("base@柜体", (0, 0.019, 1.143), (1.6, 0.562, 2.066))
    m.box("base@顶板", (0, 0, 2.196), (1.626, 0.616, 0.04))
    for sign, door in ((-1, "左门板"), (1, "右门板")):
        x = sign * 0.397
        m.box("base@" + door, (x, -0.277, 1.145), (0.786, 0.03, 2.032))
        for dx in (-0.343, 0.343):
            m.box("base@门框", (x + dx, -0.299, 1.145), (0.032, 0.014, 1.948))
        for z in (0.187, 2.103):
            m.box("base@门框", (x, -0.299, z), (0.654, 0.014, 0.032))
        for z in (0.91, 1.21):
            m.rod(
                "brass@把手座",
                (0.093 * sign, -0.292, z),
                (0.093 * sign, -0.332, z),
                0.014,
                12,
            )
        m.rod(
            "brass@把手",
            (0.093 * sign, -0.332, 0.875),
            (0.093 * sign, -0.332, 1.245),
            0.011,
            12,
        )
    return m


def nightstand():
    m = Mesh()
    for x in (-0.186, 0.186):
        for y in (-0.142, 0.142):
            m.rod("base@柜脚", (x * 1.08, y * 1.08, 0), (x, y, 0.13), 0.015, 12, 0.023)
    m.box("base@柜体", (0, 0.013, 0.305), (0.468, 0.367, 0.35))
    panel(m, "base@台面", (0, 0, 0.496), (0.504, 0.426, 0.032), 0.032)
    for z in (0.226, 0.386):
        m.box("base@抽屉", (0, -0.184, z), (0.438, 0.027, 0.15))
        m.rod("brass@拉手", (0, -0.195, z), (0, -0.224, z), 0.018, 16)
    return m


def bed(single=False):
    m = Mesh()
    width = 1.03 if single else 1.66
    for side in (-1, 1):
        for y in (-0.86, 0.86):
            m.rod(
                "base@床脚",
                (side * (width / 2 - 0.082), y, 0),
                (side * (width / 2 - 0.082), y, 0.176),
                0.037,
                16,
            )
    panel(m, "base@床架", (0, 0, 0.205), (width, 2.05, 0.151), 0.054)
    m.box("base@床头板", (0, 1.013, 0.635), (width, 0.081, 0.914))
    cushion(m, "linen@软包", (0, 0.96, 0.799), (width - 0.086, 0.112, 0.489))
    cushion(m, "ivory@床垫", (0, -0.034, 0.379), (width - 0.045, 1.974, 0.237))
    cushion(m, "linen@被子", (0, -0.227, 0.52), (width, 1.595, 0.154))
    cushion(m, "ivory@折边", (0, 0.45, 0.599), (width - 0.003, 0.217, 0.055))
    cushion(m, "teal@床尾巾", (0, -0.718, 0.596), (width + 0.008, 0.359, 0.058))
    for x in [0] if single else [-width * 0.235, width * 0.235]:
        cushion(m, "ivory@枕头", (x, 0.722, 0.573), (0.695, 0.358, 0.216), 0.18)
    return m


def single_bed():
    return bed(single=True)


TOOLS = dict(
    round_table=round_table,
    work_table=work_table,
    wood_chair=wood_chair,
    bookcase=bookcase,
    wardrobe=wardrobe,
    nightstand=nightstand,
    single_bed=single_bed,
    double_bed=bed,
    loveseat=loveseat,
    coffee_table=coffee_table,
    area_rug=area_rug,
    stool=stool,
    counter=counter,
    espresso_counter=espresso_counter,
    floor_lamp=floor_lamp,
    park_bench=bench,
    easel=easel,
    studio_shelf=studio_shelf,
)

GUIDE = """按用途优先选择单个完整工具。round_table 单柱圆桌（宽深相等）、work_table 四腿长桌、wood_chair 木椅、stool 无靠背小凳、counter 柜台、espresso_counter 吧台带一台咖啡机与磨豆机（总高含设备约1.5米）、floor_lamp 落地灯、park_bench 带靠背扶手的户外长椅、easel 画架与画布、studio_shelf 多层颜料架。它们都含完整结构，单件只填该工具一次，不能再给同一物体罗列构造用的 box 等。成套桌椅请将桌和椅列为不同原型，写总数和每桌的座位数。绿植用 plant。"""
GUIDE += " 客厅的双人软包沙发用 loveseat、木质长方茶几用 coffee_table、薄地毯用 area_rug（厚0.01到0.03米）。各为独立成品，不要叠加 box 或 armchair。茶几可直接放在地毯上，两件都列出。"
GUIDE += " 卧室用 single_bed 单人床或 double_bed 双人床（均含床品，床头在背面）、nightstand 两屉床头柜、wardrobe 双开门衣柜。独立带书的多层书架用 bookcase。"
