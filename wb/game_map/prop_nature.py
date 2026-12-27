"""MapProps-1. Faceted vegetation and eroded rock strata, ENU metres."""

from math import cos, pi, sin, tau
from random import Random

import numpy as np

from .prop_forms import SIDES, loft


def _out(angle):
    return np.array([cos(angle), sin(angle), 0.0])


def _lobe(m, color, rng, center, radii, n=7):
    """Crown or stone with a low, broad shoulder and a broken top edge."""
    phase = rng.uniform(0, tau)
    outline = [
        _out(phase + tau * i / n + rng.uniform(-0.12, 0.12)) * rng.uniform(0.88, 1.12)
        for i in range(n)
    ]
    levels = []
    for z, s, shift in (
        (-1, 0.38, -0.14),
        (-0.29, 0.98, -0.06),
        (0.44, 0.86, 0.04),
        (0.93, 0.4, 0.14),
    ):
        levels.append(
            [
                center + (r * s + [shift, 0, z + rng.uniform(-0.12, 0.12)]) * radii
                for r in outline
            ]
        )
    loft(m, color, levels)
    return np.mean(levels[-1], axis=0)


def _roots(m, c, radius, n=5):
    for i in range(n):
        m.rod(
            c,
            (0, 0, radius * 1.8),
            _out(i * tau / n) * radius * 2.45 + [0, 0, 0.09],
            radius * 0.66,
            5,
            radius * 0.19,
        )


def pine(m, v):
    rng = Random(v + 45)
    _roots(m, "bark", 0.3)
    m.rod("bark", (0, 0, 0), (0.08, 0.02, 10.6), 0.29, 8, 0.048)
    colors = (
        ("cypress", "pine", "needle", "pine", "needle", "moss")
        if v % 2 == 0
        else ("pine", "needle", "fern_floor", "moss", "needle", "willow")
    )
    tiers = 6 - v % 2
    for j in range(tiers):
        z = (1.43 if not v % 2 else 2.07) + j * (7.68 / tiers)
        width = 2.49 - j * (1.63 / tiers)
        height = min(3.82 - j * 0.16, 11 - z)
        dx = 0.075 * j / tiers
        rings = []
        n = 14
        tips = [
            (
                j * 0.64 + i * tau / n + rng.uniform(-0.085, 0.085),
                rng.uniform(0.84, 1.12) * (1 if i % 2 else 0.64),
            )
            for i in range(n)
        ]
        for s, up in ((0.19, 0.14), (1, 0), (0.61, 0.42), (0.035, 1)):
            row = []
            for i, (angle, length) in enumerate(tips):
                spread = width * s * length
                lift = (0.19 if not i % 2 else -0.08) + rng.uniform(-0.065, 0.055)
                row.append(
                    _out(angle) * spread + [dx, 0, z + height * up + lift * s * 1.54]
                )
            rings.append(row)
        loft(m, colors[j], rings)
        if j < 2:
            for a, r in tips[1::4]:
                m.beam(
                    "walnut",
                    (0, 0, z + 0.65),
                    _out(a) * width * r * 0.9 + [0, 0, z + 0.02],
                    0.083,
                    0.11,
                )


def oak(m, v):
    rng = Random(v * 19 + 3)
    bark = "bark" if not v % 2 else "walnut"
    _roots(m, bark, 0.54)
    bend = 0.42 if v % 2 else -0.32
    trunk = (bend, 0.1, 2.54)
    m.rod(bark, (0, 0, 0), trunk, 0.53, 8, 0.31)
    m.rod(bark, trunk, (-0.2, -0.14, 6.9), 0.39, 7, 0.126)
    palette = (
        ("moss", "willow", "leaf", "olive", "needle")
        if v % 2 == 0
        else ("russet_leaf", "copper", "ochre", "honey", "umber_leaf")
    )
    for i in range(6):
        a = i * tau / 6 + rng.uniform(-0.24, 0.24)
        h = 4.77 + rng.random() * 1.38
        elbow = _out(a) * 1.32 + (0.27 * bend, 0, 3.05 + rng.random() * 0.79)
        tip = _out(a + 0.17) * rng.uniform(2.05, 2.84) + (0, 0, h)
        m.rod(bark, trunk, elbow, 0.265, 6, 0.172)
        m.rod(bark, elbow, tip, 0.19, 5, 0.084)
        _lobe(m, palette[(i + v) % len(palette)], rng, tip, (2.04, 1.69, 1.66))
    for j in range(3):
        p = _out(j * tau / 3 + 0.74) * 1.09 + [0, 0, 6.55 + j * 0.14]
        _lobe(m, palette[(j + 1) % 4], rng, p, (2.31, 2.04, 1.87), 6)


def _blade(m, color, root, angle, length, width, rise, droop, steps=5):
    """A ridged, curved leaf with a centre vein, not a pair of facing quads."""
    along = _out(angle)
    side = _out(angle + pi / 2)
    rings = []
    for i in range(steps):
        t = i / (steps - 1)
        p = root + along * length * t + [0, 0, rise * t + droop * 4 * t * (1 - t)]
        w = width * (0.065 + sin(t * pi) ** 0.7)
        rings.append(
            [p - side * w, p + [0, 0, -w * 0.13], p + side * w, p + [0, 0, w * 0.29]]
        )
    loft(m, color, rings)


def palm(m, v):
    rng = Random(938 + v)
    root = np.array([0.0, 0.0, 0.0])
    for i in range(9):
        t = (i + 1) / 9
        p = np.array(
            [(-1 if v % 2 else 1) * (0.55 * t + 0.42 * sin(pi * t)), 0.21 * t, 7.22 * t]
        )
        r = 0.235 - 0.101 * t
        m.rod("oak" if i % 3 else "bark", root, p, r * 1.24, 7, r)
        root = p
    m.rod("olive", root - [0, 0, 0.31], root + [0, 0, 0.59], 0.27, 7, 0.165)
    for j in range(15):
        theta = j * 2.4 + rng.uniform(-0.13, 0.13)
        height = -1.59 + (j // 5) * 1.16 + rng.uniform(-0.26, 0.26)
        _blade(
            m,
            ("pine", "olive", "leaf", "moss", "willow")[(j + v) % 5],
            root,
            theta,
            (3.23 if j < 10 else 2.27) * rng.uniform(0.81, 1.12),
            rng.uniform(0.3, 0.48),
            height,
            1.23,
        )
    for i in range(3):
        p = root + _out(i * tau / 3) * 0.245 - [0, 0, 0.27]
        m.ball("bark", p, (0.16, 0.16, 0.208), n=6, flat=True)


def scrub(m, v):
    rng = Random(44 + v)
    buds = []
    for j in range(7):
        p = _out(2.4 * j) * rng.uniform(0.21, 0.68) + [0, 0, 0.42]
        tip = _lobe(
            m,
            ("fern_floor", "olive", "moss", "willow")[j % 4],
            rng,
            p,
            (0.59, 0.49, 0.5 + rng.random() * 0.22),
            6,
        )
        buds.append(tip)
    for i in range(12):
        theta = i * tau / 12
        root = _out(theta) * 0.5 + [0, 0, 0.18]
        _blade(
            m,
            "leaf" if i % 2 else "willow",
            root,
            theta,
            0.28 + rng.random() * 0.36,
            0.096,
            0.35 + rng.random() * 0.75,
            0.14,
            3,
        )
    for p in buds[:6]:
        # Root each flower at the exact centre of the uneven crown cap.
        m.ball("ochre", p + [0, 0, 0.055], (0.081, 0.081, 0.109), n=4, flat=True)
        for j in range(4):
            petal = p + _out(j * pi / 2) * 0.088 + [0, 0, 0.081]
            m.ball(
                "blush" if v % 2 else "hay",
                petal,
                (0.076, 0.076, 0.065),
                n=4,
                flat=True,
            )


def cactus(m, v):
    rng = Random(73 + v)

    def limb(x, y, z, h, r):
        rings = []
        for radius, level in (
            (0.81, 0),
            (1, h * 0.71),
            (0.84, h - r * 0.46),
            (0.38, h),
        ):
            rings.append(
                [
                    _out(j * tau / 14) * radius * r * (1 if j % 2 else 0.76)
                    + [x, y, z + level]
                    for j in range(14)
                ]
            )
        loft(m, "moss" if v % 2 else "needle", rings)
        for j in range(2):
            a = (j + 4.5) * tau / 7
            m.rod(
                "willow",
                _out(a) * r * 0.82 + [x, y, z + 0.12],
                _out(a) * r * 0.99 + [x, y, z + h * 0.71],
                r * 0.064,
                4,
            )

    limb(0, 0, 0, 4.66, 0.295)
    for j, side in enumerate(SIDES):
        z = 1.63 + (0.79 if (j + v) % 2 else 0)
        a = (pi if side == -1 else 0) + rng.uniform(-0.21, 0.21)
        elbow = _out(a) * 0.73 + [0, 0, z + 0.12]
        tip = _out(a) * 0.98 + [0, 0, z + 0.48]
        m.rod("pine", (0, 0, z), elbow, 0.211, 7, 0.198)
        m.rod("needle", elbow - [0, 0, 0.06], tip + [0, 0, 0.06], 0.213, 7, 0.201)
        limb(*tip, 1.118 if j else 0.84, 0.196)
    a = -1.19 if v % 2 else 1.46
    low = _out(a) * 0.49 + [0, 0, 1.19]
    m.rod("pine", (0, 0, 0.72), low, 0.168, 7, 0.16)
    limb(*low, 0.88, 0.171)
    for j in range(4):
        p = _out(j * tau / 4) * 0.124 + [0, 0, 4.638]
        m.ball("tile" if j % 2 else "ochre", p, (0.105, 0.11, 0.137), n=5, flat=True)


def rock(m, v):
    rng = Random(198 + v)
    palette = (
        ("slate", "gray", "stone", "paving")
        if v % 2 == 0
        else ("clay", "loam", "tile", "sand")
    )
    for i, (p, d) in enumerate(
        [
            ((0, 0, 0.87), (1.61, 1.33, 0.99)),
            ((0.85, 0.26, 0.54), (0.92, 1.22, 0.66)),
            ((-0.76, 0.38, 0.47), (1.23, 0.93, 0.56)),
            ((0.58, -0.81, 0.29), (0.69, 0.54, 0.38)),
            ((-1.06, -0.56, 0.24), (0.62, 0.61, 0.31)),
        ]
    ):
        _lobe(m, palette[(i + v) % 4], rng, p, d, 8 if i == 0 else 6)


def spire(m, v):
    """A dominant mesa, offset pinnacles and fluted talus with continuous strata."""
    rng = Random(15 + v)
    layers = ("rust", "brick", "clay", "tile", "brick", "clay", "rust", "tile", "ochre")

    def tower(center, radius, height, n, levels):
        outline = [
            (
                _out(j * tau / n + rng.uniform(-0.1, 0.1)) * rng.uniform(0.78, 1.13),
                rng.uniform(-1.3, 1.3),
            )
            for j in range(n)
        ]
        shift = _out(rng.random() * tau) * radius * 0.42
        lower = None
        for i, (z, ratio) in enumerate(levels):
            upper = [
                d * radius * ratio
                + shift * z
                + [center[0], center[1], z * height + z * dd]
                for d, dd in outline
            ]
            if lower is not None:
                loft(m, layers[i - 1], [lower, upper])
            lower = upper

    base = [
        (0, 1),
        (0.116, 0.82),
        (0.26, 0.63),
        (0.314, 0.59),
        (0.34, 0.48),
        (0.68, 0.42),
        (0.78, 0.34),
        (0.9, 0.32),
        (0.963, 0.354),
        (1, 0.288),
    ]
    if v % 2:
        base = [(z, s * (1 + 0.57 * z)) for z, s in base]
    tower((0, 0), 13.6, 47.6, 11, base)
    tower(
        (-8.6, 2.17),
        8.1,
        39 if v % 2 else 30,
        8,
        [base[i] for i in (0, 1, 2, 3, 5, 6, 8, 9)],
    )
    tower(
        (9.1, 1.8),
        7.63,
        20 if v % 2 else 34,
        7,
        [base[i] for i in (0, 1, 2, 4, 5, 7, 9)],
    )
    for j in range(4):
        p = _out(j * 1.51 + 1.07) * 10.48
        tower(p, 5.34, rng.uniform(9.4, 19.58), 6, [(0, 1), (0.55, 0.57), (1, 0.26)])


BUILD = dict(
    pine=pine, oak=oak, palm=palm, scrub=scrub, cactus=cactus, rock=rock, spire=spire
)
