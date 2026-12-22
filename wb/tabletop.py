"""Surface-1. Place small solids in host coordinates before inherited transforms."""

import numpy as np

from .common import require


def place(c, path, items):
    members = c.index.members(path)
    tops = [
        c.cells[i]
        for i in members
        if c.cells[i][1] in ("top", "desk", "shelf", "counter")
    ]
    require(len(tops) == 1 and len(members) > 1, "请选择有单一承托面的家具组")
    top = tops[0]
    x, y, z, w, d, h = top[3:9]
    base = z + h / 2
    index = c.index
    saved = (index.unit, c.layer)
    c.layer = top[0]
    contacts = []
    for item in items:
        kind = item["kind"]
        color = item["color"]
        a, b, height = {
            "book": (0.20, 0.27, 0.04),
            "tray": (0.32, 0.22, 0.03),
            "lamp": (0.18, 0.18, 0.36),
        }[kind]
        occupied = []
        for cell in c.cells:
            p = np.array(cell[3:6])
            r = np.array(cell[6:9]) / 2
            if p[2] + r[2] > base + 1e-6 and p[2] - r[2] < base + height - 1e-6:
                occupied.append((p[:2], r[:2]))

        def spots(a=a, b=b, occupied=occupied):
            for dy in np.arange(0.03 + b / 2, d - b / 2 - 0.019, 0.04):
                for dx in np.arange(0.03 + a / 2, w - a / 2 - 0.019, 0.04):
                    pt = np.array([x - w / 2 + dx, y - d / 2 + dy])
                    if all(
                        np.any(np.abs(pt - p) >= r + [a / 2 + 0.01, b / 2 + 0.01])
                        for p, r in occupied
                    ):
                        yield pt

        point = next(spots(), None)
        require(point is not None, "承托面没有足够空位，减少数量或调整尺寸")
        u, v = point
        index.unit = index.numbered(
            path, kind, {"book": "图书", "tray": "托盘", "lamp": "台灯"}[kind]
        )

        contacts.append((top, index.unit))

        def block(tool, col, bottom, width, depth, thickness, u=u, v=v):
            c.box(
                tool,
                col,
                u,
                v,
                base + bottom + thickness / 2,
                width,
                depth,
                thickness,
                0.003,
            )

        if kind == "book":
            block("cover", color, 0, a, b, 0.006)
            block("pages", "paper", 0.006, a - 0.012, b - 0.012, 0.028)
            block("cover", color, 0.034, a, b, 0.006)
        elif kind == "lamp":
            block("base", color, 0, a, b, 0.025)
            block("stem", color, 0.025, 0.025, 0.025, 0.235)
            block("shade", "opal", 0.26, a, b, 0.10)
        else:
            block("tray", color, 0, a, b, height)
    index.unit, c.layer = saved
    return contacts


def verify(c, contacts):
    for top, path in contacts:
        x, y, z, w, d, h = top[3:9]
        base = z + h / 2
        for i in c.index.members(path):
            u, v, t, a, b, r = c.cells[i][3:9]
            require(
                abs(u - x) + a / 2 <= w / 2 + 2e-6
                and abs(v - y) + b / 2 <= d / 2 + 2e-6
                and abs(t - r / 2 - base) < 3e-6,
                "桌面物品须在承托范围内并逐层贴合",
            )
            base = t + r / 2
