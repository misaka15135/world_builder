"""Placement-1. Deterministic free floor search in an existing rectangular room."""

from math import ceil

from .common import Invalid, fields, require
from .parametric.kit import COLORS

SIZES = {
    "bench": (1.48, 0.52),
    "lamp": (0.51, 0.51),
    "desk": (1.48, 0.8),
    "chair": (0.56, 0.56),
    "rack": (1.6, 0.48),
    "bed": (1.6, 2.1),
    "fireplace": (1.9, 0.8),
}
LABELS = {
    "bench": "长凳",
    "lamp": "落地灯",
    "desk": "书桌",
    "chair": "椅子",
    "rack": "书架",
    "bed": "床",
    "fireplace": "壁炉",
}


def extend(room, rows):
    require(isinstance(rows, list) and 1 <= len(rows) <= 8, "每次可添加 1 至 8 件陈设")
    items = room.setdefault("extras", [])
    require(len(items) + len(rows) <= 32, "每间最多追加 32 件陈设")
    for row in rows:
        fields(row, "kind color side")
        require(
            row["kind"] in SIZES
            and row["color"] in COLORS
            and row["side"] in ("north", "south", "east", "west", "center", "free"),
            "陈设类型、方位或材质无效",
        )
        items.append(row)


def place(c, r, z, start):
    a, b, d, e = r["boundsM"]
    mid = (a + d) / 2
    landing = e - 1.5 if r.get("northDoor") else b
    occupied = [(mid - 0.7, landing, mid + 0.7, landing + 1.5)]
    boxes = {}
    for path, v in zip(c.index.paths[start:], c.cells[start:]):
        k = path[len(r["id"]) + 1 :].split("/")[0]
        if k == "fittings":
            continue
        x, y = v[3:5]
        w, h = v[6:8]
        l, t, u, s = boxes.get(k, (x, y, x, y))
        boxes[k] = (
            min(l, x - w / 2),
            min(t, y - h / 2),
            max(u, x + w / 2),
            max(s, y + h / 2),
        )
    occupied.extend(boxes.values())
    for idx, row in enumerate(r.get("extras", []), 1):
        kind, col, side = row["kind"], row["color"], row["side"]
        w, h = SIZES[kind]
        x0, x1 = a + 0.25 + w / 2, d - 0.25 - w / 2
        y0, y1 = b + 0.30 + h / 2, e - 0.25 - h / 2
        require(x0 <= x1 and y0 <= y1, "房间剩余宽深不足")
        tx = {"west": x0, "east": x1}.get(side, mid)
        ty = {"south": y0, "north": y1}.get(side, (b + e) / 2)
        nx, ny = [min(60, max(1, ceil(v / 0.25))) for v in (x1 - x0, y1 - y0)]
        coords = [
            (x0 + i * (x1 - x0) / nx, y0 + j * (y1 - y0) / ny)
            for i in range(nx + 1)
            for j in range(ny + 1)
        ]
        coords.sort(key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2)
        for x, y in coords:
            if all(
                x + w / 2 + 0.14 <= l
                or x - w / 2 - 0.14 >= u
                or y + h / 2 + 0.14 <= t
                or y - h / 2 - 0.14 >= s
                for l, t, u, s in occupied
            ):
                break
        else:
            raise Invalid(
                "无空位放置" + LABELS[kind] + "，请减少新增数量或改用较小物件"
            )
        occupied.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        c.index.unit = c.index.group(
            r["id"] + "/extra" + str(idx),
            LABELS[kind] + " · 增设 " + str(idx),
            r["id"],
            kind,
        )

        def box(tool, mat, dx, dy, z0, width, depth, height, x=x, y=y):
            c.box(tool, mat, x + dx, y + dy, z + z0 + height / 2, width, depth, height)

        if kind == "lamp":
            box("base", col, 0, 0, 0, 0.40, 0.40, 0.08)
            box("stem", "brass", 0, 0, 0.08, 0.046, 0.046, 1.35)
            box("shade", "opal", 0, 0, 1.43, 0.50, 0.50, 0.33)
            box("binding", col, 0, 0, 1.76, 0.5, 0.5, 0.03)
        elif kind == "rack":
            for sign in (-1, 1):
                box("shelf", col, sign * (w - 0.08) / 2, 0, 0, 0.08, h, 2.1)
            for i in range(5):
                box("shelf", col, 0, 0, 0.06 + i * 0.42, w - 0.16, h, 0.05)
                for j in range(8):
                    box(
                        "book",
                        ("teal", "wine", "ochre")[j % 3],
                        (j - 3.5) * 0.17,
                        0,
                        0.11 + i * 0.42,
                        0.16,
                        0.3,
                        0.24 + 0.035 * (j % 3),
                    )
        elif kind == "fireplace":
            box("hearth", "stone", 0, 0, 0, w, h, 0.16)
            for sign in (-1, 1):
                box("masonry", col, sign * 0.76, 0, 0.16, 0.32, 0.68, 1.1)
            box("masonry", "ink", 0, 0.26, 0.16, 1.2, 0.14, 1.1)
            box("mantel", col, 0, 0, 1.26, w, h, 0.12)
            for j in range(5):
                box(
                    "ember",
                    "orange" if j % 2 else "red",
                    0.18 * (j - 2),
                    0,
                    0.16,
                    0.14,
                    0.19,
                    0.22 + 0.08 * (j % 3),
                )
        elif kind == "bed":
            box("bed", col, 0, 0, 0, w, h, 0.4)
            box("quilt", "linen", 0, 0, 0.4, w - 0.06, h - 0.06, 0.18)
            box("pillow", "cream", 0, 0.65, 0.58, 1.22, 0.52, 0.17)
        else:
            seat = 0.72 if kind == "desk" else 0.41
            for i in (-1, 1):
                for j in (-1, 1):
                    box(
                        "leg",
                        col,
                        i * (w / 2 - 0.072),
                        j * (h / 2 - 0.072),
                        0,
                        0.068,
                        0.068,
                        seat,
                    )
            box("top", col, 0, 0, seat, w, h, 0.066)
            if kind != "desk":
                box("backrest", col, 0, h / 2 - 0.05, seat + 0.066, w, 0.08, 0.44)
            else:
                box("folio", "paper", 0, 0, seat + 0.066, 0.44, 0.31, 0.022)
