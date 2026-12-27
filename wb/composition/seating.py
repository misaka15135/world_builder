"""Arrange-1. Fit independently editable seating to measured tabletops, ENU m."""

from math import pi

from wb.common import fields, require

GUIDE = """ 若多把椅子按桌分配，在 zones 之外给出 seating 数组，每项 {"table":"桌子原型id","seat":"椅凳原型id","each":2}，each 为每桌件数1到4，总数必须与对应原型完全一致。桌椅仍分别提交 zones，按桌周围的椅子实际占地留距。靠窗时让各桌在窗边均匀分布。若用户另有指定的椅子排列或并非配套座椅，请省略 seating。"""

GUIDE += " 同一区的画架与画凳需要配套时，table 填画架 id，seat 填凳子 id，each=1。"
TABLES = {"round_table", "work_table", "desk", "easel"}
SEATS = {"wood_chair", "seat", "armchair", "stool"}


def pairs(specs, requested):
    require(
        isinstance(requested, list) and len(requested) <= 6,
        "请按桌椅关系提交 seating 数组",
    )
    seen = set()
    for row in requested:
        fields(row, "table seat each")
        table, seat, count = row["table"], row["seat"], row["each"]
        require(
            isinstance(table, str)
            and isinstance(seat, str)
            and table in specs
            and seat in specs
            and table != seat
            and not {table, seat} & seen
            and TABLES.intersection(specs[table]["features"])
            and SEATS.intersection(specs[seat]["features"])
            and specs[table]["mount"] == specs[seat]["mount"] == "floor"
            and type(count) is int
            and 1 <= count <= 4
            and ("easel" not in specs[table]["features"] or count == 1)
            and specs[table]["count"] * count == specs[seat]["count"],
            "请按实际原型和件数分配座椅，每个原型至多用一次，无法均分则省略 seating",
        )
        seen.update((table, seat))
    return requested


def box(item, position):
    x, y, z, yaw = position
    w, d, h = item["size"]
    if round(yaw * 2 / pi) % 2:
        w, d = d, w
    return (x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + h)


def allowed(item, position, size, index):
    x, y = position[0] / size[0], position[1] / size[1]
    return dict(
        north=y >= 0.6,
        south=y <= 0.4,
        west=x <= 0.4,
        east=x >= 0.6,
        center=abs(x - 0.5) <= 0.25 and abs(y - 0.5) <= 0.25,
        free=True,
        flanks=x >= 0.6 if index % 2 else x <= 0.4,
    )[item["region"]]


def fits(bounds, size, occupied):
    return all(
        0 <= bounds[i] and bounds[i + 3] <= size[i] for i in range(3)
    ) and not any(
        all(a[i] < bounds[i + 3] and bounds[i] < a[i + 3] for i in range(3))
        for a in occupied
    )


def arrange(plan, specs, positions, requested, window):
    """Publish a whole matched set or retain the collision-free input layout."""
    from .plan import bounds

    size = plan["size"]
    result = []
    for row in pairs(specs, requested):
        t, s, count = row["table"], row["seat"], row["each"]
        occupied = [
            box(specs[k], p)
            for k, rows in positions.items()
            if k not in (t, s)
            for p in rows
        ]
        if aisle := bounds(plan):
            occupied.append(aisle)
        tables, seats = [], []
        for i, (x, y, z, yaw) in enumerate(positions[t]):
            target = [x, y, z, yaw]
            west = window in ("west", "east")
            axes = (
                ((1, 3, 0, 2), (0, 2, 1, 3)) if west else ((0, 2, 1, 3), (1, 3, 0, 2))
            )
            easel = "easel" in specs[t]["features"]
            if easel:
                axes = (((round(yaw * 2 / pi) + 2) % 4,),)
            # At a side window prefer chairs facing one another across the
            # window line, with a second layout perpendicular to it.
            directions = ((0, -1), (1, 0), (0, 1), (-1, 0))
            options = []
            for dx in (0, -0.18, 0.18, -0.4, 0.4, -0.7, 0.7):
                for dy in (0, -0.18, 0.18, -0.4, 0.4, -0.7, 0.7):
                    pos = [x + dx, y + dy, z, yaw]
                    if not allowed(specs[t], pos, size, i):
                        continue
                    body = box(specs[t], pos)
                    if not fits(body, size, occupied):
                        continue
                    for j, order in enumerate(axes):
                        choices = []
                        rects = [body]
                        for face in order:
                            fx, fy = directions[face]
                            edge = (body[3] - body[0] if fx else body[4] - body[1]) / 2
                            distance = (
                                edge
                                + specs[s]["size"][1] / 2
                                + (0.23 if easel else 0.06)
                            )
                            chair = [
                                pos[0] - fx * distance,
                                pos[1] - fy * distance,
                                0,
                                face * pi / 2,
                            ]
                            rect = box(specs[s], chair)
                            if not allowed(
                                specs[s], chair, size, len(seats) + len(choices)
                            ) or not fits(rect, size, occupied + rects):
                                continue
                            rects.append(rect)
                            choices.append(chair)
                            if len(choices) == count:
                                break
                        if len(choices) == count:
                            score = dx * dx + dy * dy + j * 0.03
                            if count == 2 and abs(choices[0][3] - choices[1][3]) != pi:
                                score += 1.1
                            options.append((score, pos, choices, rects))
            if not options:
                break
            _, target, choices, rects = min(options, key=lambda v: v[0])
            tables.append(target)
            seats.extend(choices)
            occupied.extend(rects)
        matched = len(seats) == specs[s]["count"]
        if matched:
            positions[t], positions[s] = tables, seats
        result.append(dict(**row, fitted=matched))
    return result
