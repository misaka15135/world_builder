"""Hearth-1. Static masonry, local unit envelope, charge opening towards -Y."""

from math import cos, pi, sin, tau

from wb.parametric.kit import rot

from .forms import Shapes

GUIDE = """ 按工序决定火工构造。可用 body=furnace 配 cap=rim 表达竖向冶炼、焙烧设施，采用收分砌体、下部出料拱、顶部排烟（参考 Hopewell 炉体，勿照搬年代）。可用 body=kiln 配 cap=dome 或 rim 表达环形烧制或烘焙空间，按 Marks Tey 圆窑的拱门、周向火口和穹顶关系布置，rim 增设顶部排烟筒。以上均自带炉体和排烟口，不使用住宅窗、装饰塔或单独的空烟筒替代。独立热工设施选对应主体单翼即可，火口朝南，正面不可加遮挡。若为包含炉体的作坊，主厅与炉体可分翼，贴着主厅的侧边布置。不是所有作坊都需要炉窑，按当栋用途判断。"""


def mouth(m, trim, y, z, radius, spring, depth, angle=0):
    """A lined recess with two jambs, a dark throat and a segmented arch."""
    front = Shapes()
    wall = radius * 0.29
    front.block(
        "black", 0, y + depth * 0.25, z + spring / 2, 2 * radius, 0.46 * depth, spring
    )
    front.profile(
        "black",
        [
            (radius * cos(i * pi / 16), z + spring + radius * sin(i * pi / 16))
            for i in range(17)
        ],
        y + depth * 0.25,
        0.46 * depth,
    )
    for side in (-1, 1):
        front.block(
            trim, side * (radius + wall / 2), y, z + spring / 2, wall, depth, spring
        )
    for i in range(9):
        front.arc(
            trim if i != 4 else "stone",
            (0, y, z + spring),
            radius + wall / 2,
            wall,
            depth,
            angle=pi / 9 - 0.006,
            n=2,
            start=i * pi / 9 + 0.003,
        )
    front.block("stone", 0, y, z - 0.012, 2.9 * radius, depth, 0.024)
    rotation = rot(angle).T
    for c, blocks in front.blocks.items():
        for v, f, n in blocks:
            m.blocks[c].append((v @ rotation, f, n @ rotation))


def chimney(m, finish, bottom, radius):
    height = 1 - bottom
    m.turn(
        finish,
        (0, 0, bottom),
        [(radius * 1.15, 0), (radius, 0.14 * height), (0.83 * radius, 0.82 * height)],
        20,
    )
    m.rod(
        "black",
        (0, 0, bottom + 0.82 * height),
        (0, 0, bottom + 0.83 * height),
        radius * 0.77,
        20,
    )
    m.arc(
        finish,
        (0, 0, bottom + 0.91 * height),
        radius * 0.76,
        radius * 0.29,
        height * 0.18,
        angle=tau,
        n=20,
        axis=(0, 0, 1),
    )
    m.arc(
        "trim",
        (0, 0, bottom + 0.95 * height),
        radius * 0.93,
        radius * 0.105,
        height * 0.074,
        angle=tau,
        n=20,
        axis=(0, 0, 1),
    )


def furnace(m, finish):
    """Square plinth with a recessed firebox and a narrower flue."""
    m.block("stone", 0, 0, 0.03, 0.94, 0.96, 0.06)
    m.block("wall", 0, 0, 0.215, 0.776, 0.74, 0.31)
    for sign in (-1, 1):
        m.block("wall", sign * 0.31, -0.398, 0.215, 0.158, 0.068, 0.31)
        mouth(m, "trim", -0.414, 0.06, 0.078, 0.11, 0.155, sign * pi / 2)
    mouth(m, finish, -0.423, 0.06, 0.141, 0.116, 0.15)
    m.block("trim", 0, 0, 0.383, 0.85, 0.88, 0.026)
    m.turn("wall", (0, 0, 0.396), [(0.38, 0.0), (0.24, 0.26)], 12)
    for z, r in ((0.45, 0.366), (0.56, 0.305), (0.655, 0.262)):
        m.rod("trim", (0, 0, z), (0, 0, z + 0.014), r, 12)
    m.rod(finish, (0, 0, 0.669), (0, 0, 0.69), 0.247, 12)
    chimney(m, finish, 0.69, 0.151)


def kiln(m, finish, tall, bays):
    top = 0.71 if tall else 0.91
    spring = top * 0.61
    m.rod("stone", (0, 0, 0), (0, 0, 0.055), 0.465, 32)
    m.turn(
        "wall",
        (0, 0, 0),
        [
            (0.39, 0.055),
            (0.39, spring),
            (0.367, top * 0.73),
            (0.306, top * 0.85),
            (0.207, top * 0.96),
            (0.13, top),
        ],
        32,
    )
    for level in (0.14, 0.52, 0.605):
        m.rod("trim", (0, 0, level * top), (0, 0, level * top + 0.015), 0.401, 32)
    mouth(m, finish, -0.425, 0.055, 0.121, 0.15, 0.144)
    total = 2 * bays + 2
    for j in range(1, total):
        mouth(m, "trim", -0.425, 0.055, 0.048, 0.075, 0.131, tau * j / total)
    chimney(m, finish, top, 0.113)
