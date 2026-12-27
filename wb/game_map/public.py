"""Street edges and working waterfronts. Static WIR-C2 geometry, ENU m."""

import math

import numpy as np

from wb.parametric.kit import Mesh


def register(f, k, m):
    pts = np.vstack([p for rows in m.blocks.values() for p, _, _ in rows])
    lo, hi = pts.min(0), pts.max(0)
    center = (lo + hi) * 0.5
    center[2] = lo[2]
    for rows in m.blocks.values():
        for v, _, _ in rows:
            v -= center
    f.data.define(k + "_0", m)
    f.models[k + "_0"] = (hi - lo).tolist()


def street_kit(f):
    """A low planting strip and a two-sided district directory."""
    m = Mesh()
    m.box("slate", [0, 0, 0.12], (3.82, 1.32, 0.24))
    m.box("stone", [0, 0, 0.4], (3.96, 1.4, 0.32))
    m.box("loam", [0, 0, 0.57], (3.7, 1.12, 0.06))
    m.box("walnut", [0, -0.84, 0.46], (3.54, 0.37, 0.092))
    for x in (-1.5, 1.5):
        m.box("iron", [x, -0.84, 0.21], (0.12, 0.25, 0.42))
    for i in range(9):
        x = (i - 4) * 0.37
        y = 0.17 * (-1) ** i
        m.ball(
            ("jade" if i % 3 else "sward"),
            (x, y, 0.69),
            (0.39, 0.4, 0.37 + (i % 4) * 0.062),
            6,
            flat=True,
        )
        if i % 2 == 0:
            m.ball(
                "ochre", (x - 0.09, y - 0.24, 0.89), (0.125, 0.14, 0.144), 6, flat=True
            )
    register(f, "planter", m)
    m = Mesh()
    m.box("slate", [0, 0, 0.103], (1.36, 0.67, 0.206))
    m.box("iron", [0, 0, 1.54], (1.08, 0.28, 2.88))
    accent = f.art["accent"]
    m.box(accent, [0, 0, 3.13], (1.09, 0.291, 0.32))
    light = "neon_white" if f.neon else "ivory"
    for side in (-1, 1):
        m.box("mist", [0, side * 0.146, 1.67], (0.9, 0.035, 1.51))
        m.box("teal", [0.18, side * 0.17, 1.53], (0.395, 0.022, 0.98))
        for j in range(3):
            m.box("slate", [-0.235, side * 0.173, 1.16 + j * 0.42], (0.288, 0.03, 0.28))
        m.box(accent, [0, side * 0.196, 1.67], (0.89, 0.038, 0.075))
        m.rod("red", (0.09, side * 0.193, 1.95), (0.09, side * 0.216, 1.95), 0.076, 8)
        for j in range(3):
            m.box(
                light,
                [0, side * 0.15, 2.54 + j * 0.122],
                (0.77 - j * 0.13, 0.038, 0.049),
            )
        m.box(light, [0, side * 0.15, 3.13], (0.62, 0.04, 0.057))
        for t in (-1, 1):
            m.beam(
                light,
                (0.27, side * 0.15, 3.13),
                (0.12, side * 0.15, 3.13 + 0.11 * t),
                0.057,
            )
    register(f, "directory", m)


def quay(f):
    """Tie crane rails, bollards, cargo stacks and berthed vessels to the shore."""
    q = f.net.quay
    if not q:
        return
    m = Mesh()
    m.box("slate", (0, 0, 0.121), (1.9, 1.12, 0.242))
    m.box("steel", (0, 0, 0.296), (1.27, 0.67, 0.108))
    for x in (-0.41, 0.41):
        m.turn(
            "iron",
            (x, 0, 0.35),
            [(0.202, 0), (0.17, 0.42), (0.225, 0.44), (0.225, 0.52)],
            10,
        )
        m.turn("honey", (x, 0, 0.58), [(0.174, 0), (0.174, 0.092)], 10)
    register(f, "mooring", m)
    n = f.net
    z = q["edge"]
    for j, x in enumerate(q["arms"]):
        f.add(
            "crane",
            x,
            z + 2.7,
            "port",
            v=j,
            angle=-math.pi / 2,
            scale=min(1, q["radius"] / 9),
        )
        side = 1 if j else -1
        f.add(
            "boat",
            x + side * (q["radius"] + 4.2),
            z - 11.5,
            "port",
            angle=math.pi / 2,
            scale=1.38,
            water=True,
        )
        for i in range(5):
            y = q["toe"] + 1.7 + i * 7.5
            if y >= z:
                break
            for sign in (-1, 1):
                f.add(
                    "mooring",
                    x + sign * (q["radius"] - 1.12),
                    y,
                    "port",
                    v=0,
                    angle=math.pi / 2,
                )
        for dy in (25, 29, 33, 37):
            for dx in (-9, -1, 7):
                f.add("container", x + dx, z + dy, "port")
    # Keep the cargo apron clear of detached housing and unrelated shops.
    f.occupy((q["x"] - q["half"], 0, q["x"] + q["half"], min(z + 40, 0.18 * n.d)))
