"""Interior-2. Local precedent notes and furniture planning in room-local metres."""

from collections import Counter
from functools import lru_cache
from math import ceil

import shapely as sh

from .common import fields, require

# Independent design exercises. No copied measurements, assets or runtime requests.
SOURCES = {
    "oodi": (
        "赫尔辛基 Oodi 中央图书馆",
        "https://oodihelsinki.fi/en/what-is-oodi/architecture/",
        "按活动强度组织空间，入口层承担集散、服务与交谈，工作间隔开噪声，安静阅读靠上层或远端。",
    ),
    "plural": (
        "Plural 与 Totalstudio 书店咖啡馆",
        "https://www.archdaily.com/200839/bookshop-and-coffee-bar-plural-totalstudio",
        "两侧沿墙做连续陈列，中部留灵活公共区域。把办公储藏压缩在边缘，让出主要活动面积。",
    ),
    "smith": (
        "伯明翰 Smith & Pepper 工场",
        "https://www.birminghammuseums.org.uk/museum-of-the-jewellery-quarter/highlights/guided-tour",
        "生产围绕操作台与工具展开，物料管理、订单和包装另设后勤空间，避免访客穿越生产工位。",
    ),
    "maggie": (
        "爱丁堡 Maggie’s 中心",
        "https://www.maggies.org/about-us/buildings-and-architecture/edinburgh/",
        "用共享桌和开敞会客区组织交流，另设有隐私的安静小室。把面向庭院的位置留给停留者。",
    ),
    "monticello": (
        "蒙蒂塞洛住宅",
        "https://www.monticello.org/what-is-monticello/an-iconic-house/rooms-furnishings",
        "从入口厅到会客厅形成公共序列，用餐与茶叙相邻，寝居和个人工作空间避开来客动线。",
    ),
    "gainsborough": (
        "盖恩斯伯勒古庄园",
        "https://www.english-heritage.org.uk/visit/places/gainsborough-old-hall/things-to-do/",
        "聚餐大厅和备餐后勤需要近接。按宴会、集会或起居用途决定主厅留空与长桌方向。",
    ),
    "bauhaus": (
        "德绍包豪斯校舍",
        "https://bauhaus-dessau.de/en/venues/bauhaus-building/",
        "按制作、授课、集体活动、住宿分别成组。工作室争取立面采光，集中布置共用设施。",
    ),
    "jefferson": (
        "美国国会图书馆杰斐逊楼主阅览室",
        "https://loc.gov/lcm/pdf/LCM_2019_0506.pdf#page=2",
        "让读者先辨认服务点，阅览桌按组布置，保持主通道连续。用桌面照明、书柜与座席形成阅读单元。",
    ),
}


def notes():
    return {key: title + " · " + idea for key, (title, _, idea) in SOURCES.items()}


def standalone(intent):
    return bool(
        intent and intent.get("interior") and intent.get("scope") in ("object", "room")
    )


def check_ownership(intent, plan):
    if not standalone(intent):
        return
    rows = plan.get("items", [])
    building = isinstance(rows, list) and any(
        isinstance(r, dict)
        and isinstance(r.get("features"), dict)
        and "building" in r["features"]
        for r in rows
    )
    if intent.get("partition"):
        require(
            building and len(rows) == 1 and rows[0].get("count") == 1,
            "已确认独立房间或跨层需求，只能提交一个 count=1 的 building，由各楼层代理建造分室。不能用家具或隔板冒充分室。",
        )
    if not building:
        return
    require(
        plan.get("environment") == "outdoor" and len(rows) == 1,
        "这是单体内部。完整建筑只提交一个 building，置于 outdoor，保留尺寸、楼层和家具要求到 detail，室内家具不能落到楼外。若只做单个开敞空间则用 indoor 且不含 building",
    )


def study(data):
    fields(data, "sources decision technology")
    refs = data["sources"]
    require(
        isinstance(refs, list)
        and len(refs) <= 2
        and all(isinstance(k, str) and k in SOURCES for k in refs)
        and len(set(refs)) == len(refs),
        "空间依据只能引用所给案例编号，最多两个，不匹配用空数组",
    )
    require(
        isinstance(data["decision"], str) and 0 < len(data["decision"].strip()) <= 1600,
        "空间设计说明需为 1 至 1600 字",
    )
    require(
        data["technology"] in ("traditional", "modern"),
        "设备条件须为 traditional 或 modern",
    )
    return dict(
        decision=data["decision"],
        technology=data["technology"],
        sources=[
            dict(id=k, title=SOURCES[k][0], url=SOURCES[k][1], principle=SOURCES[k][2])
            for k in refs
        ],
    )


def widths(row, span, minimum=3.4):
    """Proportional widths with a minimum. Only bind rooms below the minimum."""
    result = [minimum] * len(row)
    free = list(range(len(row)))
    while free:
        unit = span / sum(row[i][1] for i in free)
        limited = [i for i in free if unit * row[i][1] < minimum]
        if not limited:
            for i in free:
                result[i] = unit * row[i][1]
            break
        span -= minimum * len(limited)
        free = [i for i in free if i not in limited]
    return result


def depth_share(north, south):
    """Default double-row depth follows relative programme weights."""

    def total(row):
        return sum(
            r[1]
            for r in row
            if isinstance(r, list)
            and len(r) >= 2
            and type(r[1]) in (int, float)
            and 1 <= r[1] <= 10
        )

    n, s = total(north), total(south)
    return max(0.2, min(0.8, n / (n + s))) if n and s else 0.5


# Conservative projected envelopes include chairs, trim and handles.
SIZES = {
    "archive": (1.94, 0.66),
    "locker": (1.94, 0.70),
    "washroom": (2.44, 1.08),
    "kitchen": (1.98, 1.12),
    "bed": (2.12, 2.18),
    "desk": (1.88, 1.48),
    "screen": (1.88, 1.48),
    "reception": (1.88, 1.48),
    "checkout": (1.80, 0.80),
    "coffeeBar": (2.10, 0.88),
    "floorLamp": (0.48, 0.48),
    "lab": (1.88, 0.88),
    "workbench": (2.16, 1.04),
    "meeting": (1.90, 2.08),
    "dining": (1.90, 2.08),
    "reading": (3.18, 2.08),
    "pair": (1.08, 2.04),
    "divider": (1.94, 0.60),
    "stage": (1.84, 1.38),
    "altar": (1.84, 1.38),
    "lounge": (1.98, 1.90),
    "fitness": (1.08, 2.10),
    "garden": (1.98, 1.16),
}
BACK = ("archive", "locker", "washroom", "kitchen", "bed", "stage")
COUNTERS = ("reception", "checkout", "coffeeBar")


def accessible(width, depth, footprints):
    """Can the entrance reach a use side of every conservative footprint?"""
    radius = 0.36
    free = sh.box(0.5, 0.5, width - 0.5, depth - 0.5)
    start = sh.Point(width / 2, 0.55)
    targets = []
    obstacles = []
    for (l, f, r, t), kind, turn in footprints:
        obstacles.append(sh.box(l - radius, f - radius, r + radius, t + radius))
        if kind in (
            "archive",
            "locker",
            "washroom",
            "kitchen",
            *COUNTERS,
            "stage",
            "workbench",
        ):
            # Storage, lecterns and counters must present a usable face.
            x = r if turn == 1 else l if turn == -1 else (l + r) / 2
            targets.append(sh.Point(x, t if turn == 2 else (f + t) / 2 if turn else f))
        else:
            targets.append(sh.box(l, f, r, t))
    reach = next(
        (
            g
            for g in sh.get_parts(free.difference(sh.union_all(obstacles)))
            if g.contains(start)
        ),
        None,
    )
    return reach is not None and bool(sh.dwithin(reach, targets, 0.53).all())


# x, y and quarter turns relative to the entrance. Positive local y faces the back.
def placements(room, cap):
    if "stations" in room:
        return [tuple(row) for row in room["stations"]["poses"][:cap]]
    if "entrySlots" in room:
        return [tuple(row) for row in room["entrySlots"][:cap]]
    if "lineSlots" in room:
        return [tuple(row) for row in room["lineSlots"][:cap]]
    if "serviceSlots" in room:
        return [tuple(row) for row in room["serviceSlots"][:cap]]
    rows = _arrange(
        tuple(room["boundsM"]),
        room["arrangement"],
        room["northDoor"],
        (room["fixture"], *room["suite"]),
        tuple(room.get("quantities", ())),
        cap,
        tuple(map(tuple, room.get("anchors", ()))),
        tuple((v["kit"], v["groups"]) for v in room.get("capacity", ())),
        room.get("capacityFirst", False),
    )
    if room.get("activityBanks"):
        rows = activity_banks(
            tuple(room["boundsM"]),
            room["northDoor"],
            rows,
            tuple(map(tuple, room.get("anchors", ()))),
        )
    if room.get("relations"):
        from .room_relations import solve

        rows = solve(
            tuple(room["boundsM"]),
            room["northDoor"],
            room["arrangement"],
            rows,
            tuple(map(tuple, room.get("anchors", ()))),
            tuple(map(tuple, room["relations"])),
        )
    return list(rows)


SMALL = {"reception": (1.32, 0.74), "dining": (1.34, 1.86), "meeting": (1.34, 1.86)}


def line_kinds(room):
    """Explicit repetitions on one wall or one line constrain the whole set."""
    fixed = Counter((k, side) for k, side in room.get("anchors", []) if side != "any")
    return (
        set(room.get("singleRow", []))
        | {
            r["kit"]
            for r in room.get("capacity", [])
            if r.get("singleRow") and r["groups"] > 1
        }
        | {
            k
            for (k, _), n in fixed.items()
            if n > 1 and sum(1 for t, _ in fixed if t == k) == 1
        }
    )


def line_misses(room, rows):
    failed = []
    for kind in line_kinds(room):
        points = [(x, y) for k, x, y, _ in rows if k == kind]
        if len(points) > 1 and all(
            max(vals) - min(vals) > 0.08 for vals in zip(*points)
        ):
            failed.append(kind)
    return sorted(failed)


def fit_line(room):
    """Reserve a complete row before filling the remaining space with other kits."""
    lines = line_kinds(room)
    if len(lines) != 1:
        return False
    kind = next(iter(lines))
    counts = Counter()
    for k, n in zip([room["fixture"], *room["suite"]], room["quantities"]):
        counts[k] += n
    n = counts.pop(kind, 0)
    if n < 2:
        return False
    anchors = room.get("anchors", [])
    sides = {side for k, side in anchors if k == kind and side != "any"}
    if len(sides) > 1:
        return False
    north = room["northDoor"]
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    facing = {
        "north": 2 if north else 0,
        "south": 0 if north else 2,
        "east": -1,
        "west": 1,
    }
    turns = [facing[next(iter(sides))]] if sides else [0, 1, -1]
    sizes = [SIZES[kind]]
    if kind == "workbench":
        sizes.extend([(1.33, 0.78), (1.16, 0.78)])
    best = None
    for index, (width, depth) in enumerate(sizes):
        for turn in turns:
            side = abs(turn) == 1
            span, across = (h, w) if side else (w, h)
            step = (span - 0.22) / n
            if step < width + 0.17 - 1e-6 or across < depth + 1.25:
                continue
            offset = 0.21 + depth / 2
            offset = offset if turn in (1, 2) else across - offset
            footprints = []
            slots = []
            dx, dy = (depth / 2, width / 2) if side else (width / 2, depth / 2)
            for j in range(n):
                mid = 0.11 + step * (j + 0.5)
                x, y = (offset, mid) if side else (mid, offset)
                slots.append((kind, a + x, e - y if north else b + y, turn))
                footprints.append(((x - dx, y - dy, x + dx, y + dy), kind, turn))
            if any(
                f < 1.5 and l < w / 2 + 0.7 and r > w / 2 - 0.7
                for (l, f, r, _), _, _ in footprints
            ):
                continue
            if not accessible(w, h, footprints):
                continue
            if counts:
                slots = _place(
                    room["boundsM"],
                    room["arrangement"],
                    north,
                    tuple(counts.items()),
                    16,
                    [(k, wall) for k, wall in anchors if k != kind],
                    initial=(slots, footprints),
                )
            if best is None or len(slots) > len(best[0]):
                best = slots, index
    if best is None:
        return False
    prior = Counter(v[0] for v in placements(room, 16))
    actual = Counter(v[0] for v in best[0])
    if any(
        actual[k] < min(prior[k], total)
        for k, total in Counter(k for k, _ in anchors).items()
    ):
        return False
    room["lineSlots"] = [list(v) for v in best[0]]
    if best[1]:
        room["compactBench"] = True
        if best[1] == 2:
            room["shortTop"] = True
    return True


def recover_width(rooms):
    """Shift one shared divider only when a required activity gains actual places."""

    def score(room):
        groups = Counter(k for k, *_ in placements(room, 16))
        demand = sum(
            max(0, req["groups"] - groups[req["kit"]])
            for req in room.get("capacity", ())
        )
        for kind in line_kinds(room):
            demand += max(
                0, sum(k == kind for k, _ in room.get("anchors", [])) - groups[kind]
            )
        errors = sum(
            max(0, n - groups[k])
            for k, n in zip([room["fixture"], *room["suite"]], room["quantities"])
        )
        return demand + len(line_misses(room, placements(room, 16))), errors

    for i, room in enumerate(rooms):
        if not (room.get("capacity") or line_kinds(room)) or not score(room)[0]:
            continue
        prior = score(room)
        best = None
        for j in (i + 1, i - 1):
            if j < 0 or j >= len(rooms):
                continue
            other = rooms[j]
            a, b = room["boundsM"], other["boundsM"]
            edge = 2 if i < j else 0
            if a[1::2] != b[1::2] or a[edge] != b[2 - edge]:
                continue
            slack = b[2] - b[0] - (2.8 if line_kinds(room) else 3.4)
            if slack <= 0.01:
                continue
            for shift in sorted({slack, min(slack, 0.35), min(slack, 0.7)}):
                left, right = (
                    dict(room, boundsM=a.copy()),
                    dict(other, boundsM=b.copy()),
                )
                left["boundsM"][edge] = right["boundsM"][2 - edge] = round(
                    a[edge] + (shift if edge else -shift), 6
                )
                for candidate in (left, right):
                    candidate.pop("lineSlots", None)
                    candidate.pop("serviceSlots", None)
                    candidate.pop("compactBench", None)
                    candidate.pop("shortTop", None)
                    fit_service(candidate)
                result = score(left)
                if (
                    result[0] >= prior[0]
                    or result[1] > prior[1]
                    or score(right) != (0, 0)
                ):
                    continue
                rank = (*result, shift)
                if best is None or rank < best[0]:
                    best = rank, left, other, right
        if best:
            _, left, other, right = best
            for target, source in ((room, left), (other, right)):
                target.clear()
                target.update(source)


def fit_service(room):
    """Use compact equipment only after a full-size activity has lost places."""
    kinds = [room["fixture"], *room["suite"]]
    amounts = room.get("quantities", [])
    if line_kinds(room) and fit_line(room):
        return
    compact = dict(SMALL, workbench=(1.33, 0.78))
    if not room.get("capacity") or not set(kinds) & compact.keys() or sum(amounts) > 6:
        return
    if any(wall != "any" for _, wall in room.get("anchors", ())):
        return
    if len(placements(room, 16)) == sum(amounts):
        return
    if "workbench" in kinds and not any(
        need["kit"] == "workbench"
        and need["groups"] > sum(v[0] == "workbench" for v in placements(room, 16))
        for need in room["capacity"]
    ):
        return
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    full = room.get("opening") == "open"
    # Only the actual full-width opening can use the continuous exterior passage
    # as its approach. No furniture may project into it.
    approach = 1.04 if full else 0
    queue = [k for k, n in zip(kinds, amounts) for _ in range(n)]
    queue.sort(key=lambda k: -compact.get(k, SIZES[k])[0] * compact.get(k, SIZES[k])[1])
    limit = 180

    def search(rows, footprints):
        nonlocal limit
        limit -= 1
        if len(rows) == len(queue):
            return rows
        k = queue[len(rows)]
        width, depth = compact.get(k, SIZES[k])
        for turn in (0, 1, -1):
            sx, sy = (depth, width) if turn else (width, depth)
            xs = [0.2 + sx / 2, w - 0.2 - sx / 2, w / 2]
            ys = [h - 0.22 - sy / 2, 0.19 + sy / 2]
            if k in COUNTERS:
                ys.reverse()
            for (l, f, r, t), _, _ in footprints:
                xs.extend((r + 0.25 + sx / 2, l - 0.25 - sx / 2))
                ys.extend((f - approach - 0.78 - sy / 2, t - approach + 0.78 + sy / 2))
            for y in dict.fromkeys(ys):
                for x in dict.fromkeys(xs):
                    if limit <= 0:
                        return None
                    l, r = x - sx / 2, x + sx / 2
                    f, t = y - sy / 2, y + sy / 2
                    if min(l, w - r, f, h - t) < 0.18:
                        continue
                    if (
                        f < 1.5
                        and l < w / 2 + (0.36 if full else 0.7)
                        and r > w / 2 - (0.36 if full else 0.7)
                    ):
                        continue
                    rect = (l, f + approach, r, t + approach)
                    if any(
                        not (
                            r + 0.17 <= u
                            or l >= s + 0.17
                            or rect[3] + 0.17 <= v
                            or rect[1] >= q + 0.17
                        )
                        for (u, v, s, q), _, _ in footprints
                    ):
                        continue
                    trial = footprints + [(rect, k, turn)]
                    if not accessible(w, h + approach, trial):
                        continue
                    found = search(
                        rows
                        + [[k, a + x, e - y if room["northDoor"] else b + y, turn]],
                        trial,
                    )
                    if found:
                        return found
        return None

    # Try one row of stations looking into a shared aisle along the long wall.
    if set(queue) == {"workbench"} and len(queue) >= 2:
        n = len(queue)
        for turn, span in ((1, h), (0, w)):
            step = (span - 0.24) / n
            if step < 1.48:
                continue
            xy = [
                (0.60, 0.12 + (j + 0.5) * step)
                if turn
                else (0.12 + (j + 0.5) * step, h - 0.60)
                for j in range(n)
            ]
            dx, dy = (0.39, 0.665) if turn else (0.665, 0.39)
            rects = [
                (
                    (x - dx, y - dy + approach, x + dx, y + dy + approach),
                    "workbench",
                    turn,
                )
                for x, y in xy
            ]
            if accessible(w, h + approach, rects):
                room["serviceSlots"] = [
                    ["workbench", a + x, e - y if room["northDoor"] else b + y, turn]
                    for x, y in xy
                ]
                room["compactBench"] = True
                return
    if slots := search([], []):
        room["serviceSlots"] = slots
        if "workbench" in kinds:
            room["compactBench"] = True


@lru_cache(maxsize=256)
def activity_banks(bounds, north, rows, anchors):
    """Reserve a centre aisle and distribute the largest repeated activity.

    Preserve group indices for component addresses. Never replace a verified
    arrangement with one that loses a place or blocks a service face.
    """
    from .room_relations import footprint

    a, b, d, e = bounds
    w, h = d - a, e - b
    fixed = {k for k, wall in anchors if wall != "any"}
    mobile = {
        "workbench",
        "reading",
        "desk",
        "screen",
        "lab",
        "meeting",
        "dining",
        "pair",
        "fitness",
        "archive",
    } - fixed
    counts = Counter(k for k, *_ in rows if k in mobile)
    if w < 8 or h < 6 or not counts:
        return rows
    kind, n = counts.most_common(1)[0]
    if n < 4:
        return rows
    sx, sy = SIZES[kind]
    keep = [
        footprint((k, x - a, e - y if north else y - b, t))
        for k, x, y, t in rows
        if k != kind
    ]
    obstacles = [r[0] for r in keep] + [(w / 2 - 0.7, 0, w / 2 + 0.7, 1.5)]
    grids = []
    for cols in range(2, n + 2, 2):
        if w < cols * (sx + 0.8) + 0.6:
            break
        for levels in range(max(2, ceil(n / cols)), ceil(n / cols) + 3):
            if h < levels * (sy + 0.8) + 0.4:
                continue
            pitch = (w - 0.6) / cols
            step = (h - 0.4) / levels
            cost = abs(pitch / (sx + 0.8) - step / (sy + 0.8)) + 0.28 * (
                levels * cols - n
            )
            grids.append((cost, cols, levels, pitch, step))
    for _, cols, levels, pitch, step in sorted(grids):
        slots = []
        for j in range(levels):
            y = 0.2 + (j + 0.5) * step
            for i in range(cols // 2):
                for sign in (-1, 1):
                    x = w / 2 + sign * (0.3 + (i + 0.5) * pitch)
                    row = (kind, x, y, 0)
                    (l, f, r, t), _, _ = footprint(row)
                    if all(
                        r + 0.2 <= u or s + 0.2 <= l or t + 0.2 <= v or q + 0.2 <= f
                        for u, v, s, q in obstacles
                    ):
                        slots.append(row)
        if len(slots) < n:
            continue
        chosen = [slots[round(i * (len(slots) - 1) / (n - 1))] for i in range(n)]
        if accessible(w, h, [*keep, *map(footprint, chosen)]):
            positions = iter(
                (k, a + x, e - y if north else b + y, t) for k, x, y, t in chosen
            )
            return tuple(next(positions) if r[0] == kind else r for r in rows)
    return rows


@lru_cache(maxsize=256)
def _arrange(
    bounds,
    mode,
    north,
    kits,
    quantities,
    cap,
    anchors=(),
    capacity=(),
    capacity_first=False,
):
    counts = quantities or (1,) * len(kits)
    request = tuple(zip(kits, counts))
    best = _place(bounds, mode, north, request, cap, anchors)
    if capacity:
        # Retain named wall assignments, then try the requested user load
        # before spending the remaining frontage on optional fittings.
        explicit = Counter(k for k, _ in anchors)
        needed = {k: min(n, dict(request).get(k, 0)) for k, n in capacity}
        priority = anchors + tuple(
            (k, "any") for k, n in needed.items() for _ in range(n - explicit[k])
        )

        def quality(rows):
            delivered = Counter(k for k, *_ in rows)
            return (
                sum((delivered & explicit).values()),
                sum(min(n, delivered[k]) for k, n in needed.items()),
                len(rows),
            )

        orders = [priority]
        if capacity_first:
            # Keep wall constraints first, try repeated work places together
            # before assigning movable storage. Never lose named furniture.
            orders.append(
                tuple(
                    sorted(priority, key=lambda a: (a[1] == "any", a[0] not in needed))
                )
            )
        for order, strategy in [
            (order, strategy) for order in orders for strategy in ("back", "side")
        ]:
            if quality(best)[1] == sum(needed.values()) and len(best) == sum(counts):
                break
            trial = _place(bounds, mode, north, request, cap, order, packing=strategy)
            if quality(trial) > quality(best):
                best = trial
        return best
    if len(best) >= min(sum(counts), cap) or len(set(kits)) <= 1:
        return best

    # A small desk can take the only usable edge for a communal table.
    # Retry the same programme by envelope area and by wall dependence.
    def area(entry):
        w, d = SIZES[entry[0]]
        return w * d

    large = sorted(request, key=area, reverse=True)
    alternatives = (
        large,
        sorted(large, key=lambda x: x[0] not in BACK),
        sorted(request, key=lambda x: x[0] not in BACK),
    )
    for order in dict.fromkeys(map(tuple, alternatives)):
        if order == request:
            continue
        trial = _place(bounds, mode, north, order, cap, anchors)
        if len(trial) > len(best) and Counter(k for k, *_ in best) <= Counter(
            k for k, *_ in trial
        ):
            best = trial
        if len(best) >= min(sum(counts), cap):
            break
    return best


def _place(
    bounds, mode, north, request, cap, anchors=(), *, packing=None, initial=None
):
    a, b, d, e = bounds
    width, depth = d - a, e - b
    mid = width / 2
    placed = []
    footprints = []
    occupied = [(mid - 0.7, 0, mid + 0.7, 1.5)]
    if initial:
        placed, footprints = map(list, initial)
        occupied.extend(v[0] for v in footprints)
    # Place one of each requested kit before repetitions. Extra floor area
    # does not imply extra demand for desks, lecterns or display stands.
    reserved = Counter(k for k, _ in anchors)
    kinds = list(anchors) + [
        (kind, "any")
        for j in range(max(n for _, n in request))
        for kind, n in request
        if j < n - reserved[kind]
    ]
    failed = set()
    for i, (kind, wall) in enumerate(kinds):
        if len(placed) >= cap:
            break
        if (kind, wall) in failed:
            continue
        w, h = SIZES[kind]
        options = []
        # Front is at -Y. Turn side-wall units so their fronts face inward.
        # Door-relative Y is reflected in the south row. X is never reflected.
        facing = {
            "west": 1,
            "east": -1,
            "north": 2 if north else 0,
            "south": 0 if north else 2,
        }
        for turn in (facing[wall],) if wall in facing else (0, 1, -1):
            sx, sy = (h, w) if abs(turn) == 1 else (w, h)
            left, right = 0.20 + sx / 2, width - 0.20 - sx / 2
            low, high = 0.22 + sy / 2, depth - 0.22 - sy / 2
            if right < left or high < low:
                continue
            rear = kind in BACK
            side = (rear or kind in ("desk", "lab")) and mode == "perimeter"
            anchor = (
                high if rear else low + 1.36 if kind in COUNTERS else (low + high) / 2
            )
            xs = [left, right, mid]
            ys = [high, low, (low + high) / 2, anchor]
            for l, f, r, t in occupied:
                xs.extend([l - 0.38 - sx / 2, r + 0.38 + sx / 2])
                ys.extend([f + 0.78 + sy / 2, t + 0.78 + sy / 2])
            if abs(turn) == 1:
                xs = [left if turn == 1 else right]
            elif wall in facing:
                ys = [low if turn == 2 else high]
            for x in sorted(set(xs)):
                for y in sorted(set(ys)):
                    if not (left <= x <= right and low <= y <= high):
                        continue
                    l, f, r, t = x - sx / 2, y - sy / 2, x + sx / 2, y + sy / 2
                    if any(
                        not (
                            r + 0.17 <= u
                            or l >= s + 0.17
                            or t + 0.17 <= v
                            or f >= q + 0.17
                        )
                        for u, v, s, q in occupied
                    ):
                        continue
                    # Keep a continuous approach at least to the rear furniture.
                    if (
                        mode in ("paired", "perimeter")
                        and width >= 5.5
                        and f < depth - 2.45
                        and l < mid + 0.56
                        and r > mid - 0.56
                    ):
                        continue
                    edge = min(x - left, right - x)
                    score = abs(y - anchor) + (
                        edge if mode in ("paired", "perimeter") else abs(x - mid)
                    )
                    if turn:
                        score += -3 if side else 3.5
                        score += abs(y - depth / 2) * 0.1
                    if mode == "offset":
                        score += abs(x - (left if i % 2 else right))
                    if packing and i < len(anchors) and wall == "any":
                        score = (
                            (high - y) * 2
                            + edge
                            + (3.5 if bool(turn) == (packing == "back") else 0)
                        )
                    options.append((score, x, y, turn, (l, f, r, t)))
        for _, x, y, turn, rect in sorted(options):
            candidate = (rect, kind, turn)
            if accessible(width, depth, [*footprints, candidate]):
                occupied.append(rect)
                footprints.append(candidate)
                placed.append((kind, a + x, e - y if north else b + y, turn))
                break
        else:
            failed.add((kind, wall))
            if not placed and kind == "reading" and wall == "any":
                kinds.insert(i + 1, ("meeting", "any"))
    return tuple(placed)
