"""Placement-1. Deterministic free floor search in an existing rectangular room."""

import re
from math import ceil

from .common import Invalid, fields, require
from .parametric.kit import COLORS

SIZES = {
    "bench": (1.48, 0.52),
    "lamp": (0.51, 0.51),
    "desk": (1.48, 0.8),
    "chair": (0.56, 0.56),
    "rack": (1.6, 0.48),
    "nightstand": (0.54, 0.48),
    "cabinet": (1.30, 0.54),
    "sideboard": (1.65, 0.58),
    "bed": (1.6, 2.1),
    "single": (0.92, 2.0),
    "fireplace": (1.9, 0.8),
}
# Smaller footprints require an explicit user choice. Keep the same function,
# height and material. Beds and fire equipment keep their original sizes.
COMPACT = {
    "bench": (0.94, 0.46),
    "desk": (0.94, 0.58),
    "rack": (0.76, 0.35),
    "cabinet": (0.76, 0.43),
    "sideboard": (0.94, 0.43),
}
LABELS = {
    "bench": "长凳",
    "lamp": "落地灯",
    "desk": "书桌",
    "chair": "椅子",
    "rack": "书架",
    "nightstand": "床头柜",
    "cabinet": "储物柜",
    "sideboard": "餐具柜",
    "bed": "床",
    "single": "单人床",
    "fireplace": "壁炉",
}


def named_wall(text):
    names = {"东": "east", "西": "west", "南": "south", "北": "north"}
    selected = set()
    for clause in re.split(r"[，,。；;]", text):
        if re.search("不要|避免|远离|不靠|别靠|不贴|离开|保留|原有|不要动", clause):
            continue
        for m in re.finditer(r"([东西南北])(?:侧|面|边|向)?(?:的)?墙", clause):
            selected.add(names[m[1]])
    return next(iter(selected)) if len(selected) == 1 else None


def expand(rows):
    """Normalize repeated room furnishings before checking or comparing candidate plans."""
    require(
        isinstance(rows, list) and 1 <= len(rows) <= 32, "add 须为 1 至 32 项的数组"
    )
    result = []
    for row in rows:
        require(isinstance(row, dict), "每项陈设给出 kind、side 和 color")
        item = dict(row)
        if "nearEach" in item:
            require(
                "count" not in item and "each" in item,
                "nearEach 必须只给 each（每处新增数），删除 count",
            )
            count = item.pop("each")
            targets = item.pop("nearEach")
            require(
                "near" not in item
                and isinstance(targets, list)
                and targets
                and all(isinstance(k, str) and k for k in targets)
                and len(set(targets)) == len(targets)
                and type(count) is int
                and count > 0
                and count * len(targets) + len(result) <= 32,
                "nearEach 填本房间不重复的家具编号列表，each 填每件旁的新增数量，合计不超过32件",
            )
            # A feasible prefix should cover every requested anchor first.
            result.extend(dict(item, near=k) for _ in range(count) for k in targets)
            continue
        count = item.pop("count", 1)
        require(
            type(count) is int and count > 0 and count + len(result) <= 32,
            "count 必须为正整数，展开后最多 32 件",
        )
        result.extend(item.copy() for _ in range(count))
    return result


def extend(room, rows, wall=None):
    require(
        isinstance(rows, list) and 1 <= len(rows) <= 32, "每次可添加 1 至 32 件陈设"
    )
    grouped = len(rows) >= 3 and all(
        isinstance(r, dict)
        and r.get("kind") == "chair"
        and r.get("side") == "free"
        and "near" not in r
        for r in rows
    )
    items = room.setdefault("extras", [])
    require(len(items) + len(rows) <= 32, "每间最多追加 32 件陈设")
    for row in rows:
        fields(
            row,
            "kind color side"
            + (" near" if isinstance(row, dict) and "near" in row else ""),
        )
        if "near" in row:
            require(
                isinstance(row["near"], str)
                and row["near"].rpartition("/")[0] == room["id"],
                "邻近目标必须是本房间的家具组",
            )
        require(
            isinstance(row["kind"], str) and row["kind"] in SIZES,
            f"kind={str(row['kind'])[:32]} 不可用，只选 {list(SIZES)}",
        )
        require(
            isinstance(row["color"], str) and row["color"] in COLORS,
            f"color={str(row['color'])[:32]} 不可用，只从 furnishingColors 选择",
        )
        require(
            row["side"] in ("north", "south", "east", "west", "center", "free"),
            "side 只选 north、south、east、west、center、free，未指定选 free",
        )
        # Existing projects without this field keep their original layout.
        item = dict(row)
        if grouped:
            item["seatRows"] = True
            item["rowOffsetM"] = 1.14
        if room.get("placement"):
            item["approach"] = True
            if item["kind"] in (
                "cabinet",
                "sideboard",
                "rack",
                "bench",
                "desk",
            ) and not item.get("near"):
                item["access"] = "UseFace-1"
        if wall and item["side"] == wall:
            item["wall"] = True
        items.append(item)
    if wall:
        require(
            any(row["side"] == wall for row in rows)
            and (
                len({row["kind"] for row in rows}) > 1
                or all(row["side"] == wall for row in rows)
            ),
            "原话指定靠墙，请使用 side=" + wall,
        )


def best_prefix(rows, minimum, build, wall=None):
    """Placement is sequential. Removing a suffix leaves all earlier fixed positions intact."""
    lo, hi = minimum + 1, len(rows) - 1
    # A wall requirement must still be met by the proposed prefix.
    if wall:
        first = next((i for i, r in enumerate(rows, 1) if r["side"] == wall), len(rows))
        lo = max(first, lo)
    best = None
    while lo <= hi:
        n = (lo + hi) // 2
        try:
            candidate = build(rows[:n])
        except Invalid:
            hi = n - 1
        else:
            best = (n, candidate)
            lo = n + 1
    return best


def reachable(room, boxes, front=None, faces=None):
    """Check group access in door-relative coordinates, including the proposed item."""
    from .interior_design import accessible

    a, b, d, e = room["boundsM"]
    units = []
    for l, f, r, t in boxes:
        y0, y1 = (e - t, e - f) if room.get("northDoor") else (f - b, t - b)
        units.append(((l - a, y0, r - a, y1), "group", 0))
    for index, side in {
        **(faces or {}),
        **({len(units) - 1: front} if front else {}),
    }.items():
        turn = {"west": 1, "east": -1, "north": 0, "south": 2}[side]
        if room.get("northDoor") and turn in (0, 2):
            turn = 2 - turn
        units[index] = (units[index][0], "archive", turn)
    return accessible(d - a, e - b, units)


def seat_candidates(room, offset=1.14):
    """Reserve an aisle at the entrance, facing away from the door."""
    a, b, d, e = room["boundsM"]
    mid = (a + d) / 2
    margin = 0.77 if offset == 1.02 else 0.84
    columns = min(16, int(((d - a) / 2 - margin) / 0.83))
    rows = min(32, int((e - b - 0.85) / 1.42) + 1)
    for j in range(rows):
        inset = 1.12 + 1.42 * j
        if inset > e - b - 0.60:
            break
        for i in range(columns):
            for sign in (-1, 1):
                yield (
                    mid + sign * (offset + 0.83 * i),
                    b + inset if room["northDoor"] else e - inset,
                )


def wall_candidates(room, dimensions, kind):
    """Try the rear wall for storage and side walls for seating before free placement."""
    a, b, d, e = room["boundsM"]
    rear, front = ("south", "north") if room.get("northDoor") else ("north", "south")
    order = (
        ("west", "east", rear, front)
        if kind == "bench"
        else (rear, "west", "east", front)
    )
    if plan := room.get("spatialPlan"):
        # A free-standing cabinet favours an interior wall. Keep all sides
        # as fallbacks if the preferred face blocks the required passage.
        lit = plan["daylightEdges"]
        if kind in ("rack", "cabinet"):
            order = sorted(order, key=lambda side: side in lit)
        elif kind in ("bench", "desk"):
            order = sorted(order, key=lambda side: side not in lit)
    for side in order:
        vertical = side in ("west", "east")
        w, h = dimensions[::-1] if vertical else dimensions
        left, right = a + 0.25 + w / 2, d - 0.25 - w / 2
        low, high = b + 0.30 + h / 2, e - 0.25 - h / 2
        if right < left or high < low:
            continue
        span = (high - low) if vertical else (right - left)
        m = min(80, max(1, ceil(span / 0.16)))
        for j in sorted(range(m + 1), key=lambda v: abs(2 * v - m)):
            x = (left if side == "west" else right) if vertical else left + j * span / m
            y = low + j * span / m if vertical else (low if side == "south" else high)
            yield x, y, w, h, side


def use_face(rect, side):
    l, b, r, t = rect
    return {
        "west": (r, b, r + 0.90, t),
        "east": (l - 0.90, b, l, t),
        "north": (l, b - 0.90, r, b),
        "south": (l, t, r, t + 0.90),
    }[side]


def existing_faces(room, boxes):
    """Actual door-facing furniture before any new storage or seating is placed."""
    from collections import Counter

    from .interior_design import COUNTERS, placements

    seen = Counter()
    index = {}
    back = "south" if room["northDoor"] else "north"
    opposite = "north" if room["northDoor"] else "south"
    for kind, _, _, turn in placements(room, 16):
        seen[kind] += 1
        if kind in ("workbench", "archive", "locker", "kitchen", *COUNTERS, "lab"):
            index[kind + str(seen[kind])] = {
                0: back,
                2: opposite,
                1: "west",
                -1: "east",
            }[turn]
    return {
        i: back if key.startswith("supply") else index[key]
        for i, key in enumerate(boxes)
        if key.startswith("supply") or key in index
    }


def place(c, r, z, start):
    a, b, d, e = r["boundsM"]
    mid = (a + d) / 2
    landing = e - 1.5 if r.get("northDoor") else b
    occupied = [(mid - 0.7, landing, mid + 0.7, landing + 1.5)]
    boxes = {}
    base_z = {}
    pillows = []
    for path, v in zip(c.index.paths[start:], c.cells[start:]):
        k = path[len(r["id"]) + 1 :].split("/")[0]
        if k == "fittings":
            continue
        x, y = v[3:5]
        if v[1] == "pillow":
            pillows.append((x, y))
        w, h = v[6:8]
        base_z[k] = min(base_z.get(k, float("inf")), v[5] - v[8] / 2 - z)
        l, t, u, s = boxes.get(k, (x, y, x, y))
        boxes[k] = (
            min(l, x - w / 2),
            min(t, y - h / 2),
            max(u, x + w / 2),
            max(s, y + h / 2),
        )
    # Do not move previously saved items. Search the original projection first.
    # The tallest add-on is 2.10 m. Overhead items clear of it need not reserve floor area.
    high = [box for k, box in boxes.items() if base_z[k] >= 2.15]
    occupied.extend(box for k, box in boxes.items() if base_z[k] < 2.15)
    aisles = []
    faces = {}
    initialized = False
    for idx, row in enumerate(r.get("extras", []), 1):
        kind, col, side = row["kind"], row["color"], row["side"]
        if row.get("contrastFloor") == col == c.p.get("floor"):
            from .finish_brief import contrasting

            col = contrasting(col)
        dimensions = COMPACT[kind] if row.get("compact") else SIZES[kind]
        w, h = dimensions
        wall = side if row.get("wall") else None
        if wall in ("west", "east"):
            w, h = h, w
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
        if wall:
            axis = int(wall in ("north", "south"))
            coords = [p for p in coords if abs(p[axis] - (tx, ty)[axis]) < 1e-6]
        near = row.get("near")
        if near:
            key = near.rsplit("/", 1)[-1]
            require(key in boxes, "本房间没有该家具，请核对 roomContents 中的完整 id")
            left, bottom, right, top = boxes[key]
            coords.sort(
                key=lambda p, l=left, r=right, b=bottom, t=top, w=w, h=h, tx=tx, ty=ty: (
                    max(0, l - p[0] - w / 2, p[0] - w / 2 - r) ** 2
                    + max(0, b - p[1] - h / 2, p[1] - h / 2 - t) ** 2,
                    (p[0] - tx) ** 2 + (p[1] - ty) ** 2,
                )
            )
        else:
            coords.sort(key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2)
        if (
            kind == "nightstand"
            and pillows
            and (
                not near
                or (near.rpartition("/")[2].startswith("bed") and len(pillows) <= 2)
            )
        ):
            coords.sort(
                key=lambda p: min((p[0] - u) ** 2 + (p[1] - v) ** 2 for u, v in pillows)
            )
        if row.get("seatRows"):
            # Keep a free approach in front of each seat and any existing counter.
            coords = []
            for x, y in seat_candidates(r, row.get("rowOffsetM", 1.02)):
                front = (
                    (y - h / 2 - 0.78, y + h / 2)
                    if r["northDoor"]
                    else (y - h / 2, y + h / 2 + 0.78)
                )
                if all(
                    x + w / 2 <= l
                    or x - w / 2 >= u
                    or front[1] <= low
                    or front[0] >= high_y
                    for l, low, u, high_y in occupied
                ):
                    coords.append((x, y))
            wall = "north" if r["northDoor"] else "south"
        approach = row.get("approach")
        reserve = row.get("access") == "UseFace-1"
        if reserve and not initialized:
            initialized = True
            faces = existing_faces(
                r, [key for key in boxes if base_z.get(key, 0) < 2.15]
            )
            aisles.extend(
                use_face(occupied[index + 1], side) for index, side in faces.items()
            )

        candidates = [(x, y, w, h, wall) for x, y in coords]
        if reserve and side == "free":
            candidates[:0] = wall_candidates(r, dimensions, kind)

        options = (
            (x, y, w1, h1, face, obstacles)
            for obstacles in (
                [occupied + high, occupied] if high and not approach else [occupied]
            )
            for x, y, w1, h1, face in candidates
        )
        for x, y, w, h, wall, obstacles in options:
            rect = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            front = wall or "north"
            if reserve:
                from .room_relations import clear

                strip = use_face(rect, front)
                if (
                    strip[0] < a + 0.14
                    or strip[1] < b + 0.14
                    or strip[2] > d - 0.14
                    or strip[3] > e - 0.14
                    or not clear(strip, obstacles[1:])
                ):
                    continue
            if all(
                x + w / 2 + 0.14 <= l
                or x - w / 2 - 0.14 >= u
                or y + h / 2 + 0.14 <= t
                or y - h / 2 - 0.14 >= s
                for l, t, u, s in [*obstacles, *aisles]
            ) and (
                not approach
                or reachable(
                    r,
                    [*occupied[1:], (x - w / 2, y - h / 2, x + w / 2, y + h / 2)],
                    front
                    if reserve
                    else (
                        wall
                        if kind in ("rack", "fireplace", "desk", "cabinet", "sideboard")
                        else None
                    ),
                    faces,
                )
            ):
                break
        else:
            raise Invalid(
                "无空位放置" + LABELS[kind] + "，请减少新增数量或改用较小物件"
            )
        if reserve:
            aisles.append(strip)
            faces[len(occupied) - 1] = front
        occupied.append(rect)
        boxes["extra" + str(idx)] = occupied[-1]
        c.index.unit = c.index.group(
            r["id"] + "/extra" + str(idx),
            LABELS[kind] + " · 增设 " + str(idx),
            r["id"],
            kind,
        )

        w, h = dimensions

        def box(tool, mat, dx, dy, z0, width, depth, height, x=x, y=y, wall=wall):
            if wall in ("west", "east"):
                dx, dy = (-dy, dx) if wall == "west" else (dy, -dx)
                width, depth = depth, width
            elif wall == "south":
                dx, dy = -dx, -dy
            c.box(tool, mat, x + dx, y + dy, z + z0 + height / 2, width, depth, height)

        if kind == "nightstand":
            box("case", col, 0, 0.035, 0, 0.5, 0.41, 0.51)
            box("top", col, 0, 0, 0.51, 0.54, 0.48, 0.04)
            for bottom in (0.045, 0.28):
                box("panel", col, 0, -0.19, bottom, 0.44, 0.04, 0.19)
                box("handle", "brass", 0, -0.225, bottom + 0.075, 0.13, 0.03, 0.04)
        elif kind == "lamp":
            box("base", col, 0, 0, 0, 0.40, 0.40, 0.08)
            box("stem", "brass", 0, 0, 0.08, 0.046, 0.046, 1.35)
            box("shade", "opal", 0, 0, 1.43, 0.50, 0.50, 0.33)
            box("binding", col, 0, 0, 1.76, 0.5, 0.5, 0.03)
        elif kind in ("cabinet", "sideboard"):
            # Keep the pull and panel inside the same reservation on all four walls.
            china = kind == "sideboard"
            height = 0.88 if china else 1.84
            box("base", col, 0, 0.04, 0, w - 0.12, h - 0.14, 0.08)
            box("case", col, 0, 0.06, 0.08, w - 0.04, h - 0.12, height - 0.08)
            box("top", col, 0, 0, height, w, h, 0.06)
            for side in (-1, 1):
                box(
                    "panel",
                    col,
                    side * w * 0.242,
                    -h / 2 + 0.09,
                    0.11,
                    w * 0.46,
                    0.06,
                    height - 0.06 - 0.11,
                )
                box(
                    "handle",
                    "brass",
                    side * 0.065,
                    -h / 2 + 0.03,
                    height * 0.56,
                    0.035,
                    0.06,
                    0.15,
                )
            if china:
                for j in range(2 if row.get("compact") else 3):
                    x0 = (j - (0.5 if row.get("compact") else 1)) * 0.36
                    for layer in range(3 + j):
                        box(
                            "tableware",
                            "ivory",
                            x0,
                            0,
                            height + 0.06 + layer * 0.023,
                            0.26,
                            0.23,
                            0.023,
                        )
        elif kind == "rack":
            for sign in (-1, 1):
                box("shelf", col, sign * (w - 0.08) / 2, 0, 0, 0.08, h, 2.1)
            for i in range(5):
                box("shelf", col, 0, 0, 0.06 + i * 0.42, w - 0.16, h, 0.05)
                books = 3 if row.get("compact") else 8
                for j in range(books):
                    box(
                        "book",
                        ("teal", "wine", "ochre")[j % 3],
                        (j - (books - 1) / 2) * 0.17,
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
        elif kind in ("bed", "single"):
            box("bed", col, 0, 0, 0, w, h, 0.4)
            box("quilt", "linen", 0, 0, 0.4, w - 0.06, h - 0.06, 0.18)
            box("pillow", "cream", 0, 0.65, 0.58, min(w - 0.2, 1.22), 0.52, 0.17)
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
