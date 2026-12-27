"""Planting-1. Closed, static plant parts, in local right-handed ENU metres.

Crown lobes are massing geometry. No growth, wind or individual tree leaves.
The layout system fits each prototype to its approved envelope.
"""

from math import cos, sin
from random import Random

import numpy as np

from wb.parametric.kit import Mesh, rot, sphere


def crown(mesh, name, point, radius, angle):
    v, f = sphere(12)
    x, y, z = v.T
    # Perturb radius, keeping every lobe star-shaped and the seams closed.
    length = (
        1
        + 0.094 * np.sin(4 * x + 2 * z + angle) * np.cos(5 * y - 2 * z)
        + 0.068 * np.sin(6 * z + 4 * y)
    )
    xyz = (v * length[:, None] * radius) @ rot(angle).T + point
    mesh.add(name, xyz, f)


def tree():
    m = Mesh()
    rng = Random(43)
    m.turn(
        "base@树干",
        (0, 0, 0),
        [(0.147, 0), (0.108, 0.135), (0.077, 0.42), (0.058, 1.41), (0.031, 2.85)],
        12,
    )
    # Forks of unequal height and reach are visible through the lower canopy.
    for i in range(10):
        a = 2.4 * i
        tier = i / 9
        distance = 0.74 - 0.39 * tier + rng.uniform(-0.12, 0.15)
        x, y = distance * cos(a), distance * sin(a)
        z = 1.93 + 1.37 * tier + rng.uniform(-0.11, 0.11)
        elbow = (0.41 * x, 0.41 * y, z - 0.52)
        m.rod("base@树枝", (0, 0, z - 0.94), elbow, 0.042, 8, 0.031)
        m.rod("base@树枝", elbow, (x, y, z), 0.032, 8, 0.016)
        r = 0.415 + rng.uniform(-0.066, 0.081)
        shade = ("leaf", "moss", "olive", "willow")[
            min(3, int(2.5 * tier) + rng.randrange(2))
        ]
        crown(m, shade + "@树冠", (x, y, z), (r, r * 0.91, r * 1.22), a)
        for side in (-1, 1):
            d = 0.30 * side
            point = (x - d * sin(a), y + d * cos(a), z + rng.uniform(0.03, 0.23))
            m.rod("base@树枝", elbow, point, 0.018, 6, 0.011)
            crown(
                m,
                ("olive" if side == 1 else shade) + "@树冠",
                point,
                (r * 0.70, r * 0.66, r * 0.89),
                a + side,
            )
    crown(m, "moss@树冠", (0, 0, 2.75), (0.68, 0.64, 0.76), 0.12)
    crown(m, "willow@树冠", (-0.075, 0.035, 3.52), (0.485, 0.42, 0.46), 1.72)
    return m


def blade(m, color, start, angle, rise, length, width):
    v, f = sphere(20)
    x, y, z = v.T
    # Bend a narrow closed blade about its centre rib. Smooth shading follows
    # the deformed surface, including the pointed tip and rolled edges.
    pts = np.column_stack(
        (
            0.5 * length * (x + 1),
            y * width * (1 - 0.22 * x),
            0.005 * z + length * 0.17 * (1 - x * x) + width * 0.42 * y * y,
        )
    )
    tilt = rot(angle) @ rot(-rise, (0, 1, 0))
    pts = pts @ tilt.T + start
    a, b, c = pts[f].transpose(1, 0, 2)
    normals = np.zeros_like(pts)
    area = np.cross(b - a, c - a)
    for ids in f.T:
        np.add.at(normals, ids, area)
    m.add(color + "@叶片", pts, f, normals)


def plant():
    m = Mesh()
    rng = Random(1204)
    m.turn("clay@盆底", (0, 0, 0), [(0.145, 0), (0.155, 0.01), (0.157, 0.028)], 32)
    m.turn(
        "ivory@花盆",
        (0, 0, 0.028),
        [
            (0.145, 0),
            (0.153, 0.012),
            (0.181, 0.191),
            (0.184, 0.235),
            (0.18, 0.245),
            (0.164, 0.245),
            (0.162, 0.217),
        ],
        40,
    )
    m.rod("bark@土壤", (0, 0, 0.244), (0, 0, 0.252), 0.161, 40)
    m.rod("brass@盆沿", (0, 0, 0.224), (0, 0, 0.232), 0.184, 40)
    for i in range(17):
        t = i / 16
        angle = i * 2.40
        reach = 0.093 * (1 - t) + 0.028
        end = np.array(
            [
                reach * cos(angle),
                reach * sin(angle),
                0.36 + t * 0.524 + rng.uniform(-0.03, 0.03),
            ]
        )
        m.rod("leaf@叶柄", end * [0.2, 0.2, 0] + [0, 0, 0.245], end, 0.0053, 7, 0.003)
        color = rng.choice(("base", "base", "olive", "moss", "leaf"))
        blade(
            m,
            color,
            end,
            angle,
            0.05 + 1.11 * t + rng.uniform(-0.2, 0.16),
            0.284 + 0.046 * sin(4 * i),
            0.073 + 0.014 * cos(i),
        )
    return m
