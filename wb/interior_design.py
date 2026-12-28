"""Interior-2. Local precedent notes and furniture planning in room-local metres."""

from collections import Counter
from functools import lru_cache
from math import ceil

import shapely as sh

from . import seating, venue_fixtures
from .common import fields, require

# Independent design exercises. No copied measurements, assets or runtime requests.
SOURCES = {
    "castleford": (
        "卡斯尔福德罗马浴场",
        "https://historicengland.org.uk/listing/the-list/list-entry/1428421",
        "遗址外廓约23×13米。按场地和人流选择主厅与配套区比例，穹顶高度不计入普通楼层。",
    ),
    "ravenglass": (
        "雷文格拉斯罗马浴场",
        "https://www.english-heritage.org.uk/visit/places/ravenglass-roman-bath-house/history/",
        "区分更衣、冷浴和温热浴区，以过渡空间连接干湿活动；不要把公共浴场简化为住宅盥洗间。",
    ),
    "bb103": (
        "英国教育部 BB103 小学教室面积示例",
        "https://assets.publishing.service.gov.uk/media/5f23ec238fa8f57acac33720/BB103_Area_Guidelines_for_Mainstream_Schools.pdf#page=14",
        "参考约55平方米的班级活动空间，给教学面、课桌排间、储物与活动分别留位，按实际人数调整。",
    ),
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
    **venue_fixtures.SIZES,
}
BACK = (
    "archive",
    "locker",
    "washroom",
    "kitchen",
    "bed",
    "stage",
    *venue_fixtures.BACK,
)
COUNTERS = ("reception", "checkout", "coffeeBar")
DOUBLE_SIDED = ("merchandiseRack", "retailAisle")
ISLANDS = (
    *DOUBLE_SIDED,
    "billiardTable",
    "boutiqueDisplay",
    "garmentRail",
    "boothDining",
)


def accessible(width, depth, footprints):
    """Can the entrance reach a use side of every conservative footprint?"""
    radius = 0.36
    free = sh.box(0.5, 0.5, width - 0.5, depth - 0.5)
    start = sh.Point(width / 2, 0.55)
    targets = []
    obstacles = []
    for (l, f, r, t), kind, turn in footprints:
        if kind == "billiardTable":
            # Cue strokes reserve clear floor against *other* fixtures. A
            # player can walk through that floor and approach all four rails.
            l, f, r, t = l + 1.4, f + 1.4, r - 1.4, t - 1.4
        elif kind == "tableTennis":
            # Walkable player clearances still exclude other furniture.
            dx, dy = (0.82, 1.34) if abs(turn) == 1 else (1.34, 0.82)
            l, f, r, t = l + dx, f + dy, r - dx, t - dy
        obstacles.append(sh.box(l - radius, f - radius, r + radius, t + radius))
        if kind in seating.PLACES:
            # Reach behind *each* individual chair. Students face -Y in
            # kit-local coordinates. Shared tables have users on both sides.
            sides = (-1, 1) if kind in ("readingRow", "diningRow") else (1,)
            n = seating.PLACES[kind] // len(sides)
            for side in sides:
                for i in range(n):
                    frac = (i + 0.5) / n
                    if abs(turn) == 1:
                        targets.append(
                            sh.Point(l if side == turn else r, f + frac * (t - f))
                        )
                    else:
                        targets.append(
                            sh.Point(
                                l + frac * (r - l),
                                t if (side == 1) == (turn == 0) else f,
                            )
                        )
        elif kind == "tableTennis":
            if abs(turn) == 1:
                targets.extend(sh.Point((l + r) / 2, y) for y in (f, t))
            else:
                targets.extend(sh.Point(x, (f + t) / 2) for x in (l, r))
        elif kind == "billiardTable" or kind in DOUBLE_SIDED:
            if kind == "billiardTable" or abs(turn) == 1:
                targets.extend([sh.Point(x, (f + t) / 2) for x in (l, r)])
            if kind == "billiardTable" or abs(turn) != 1:
                targets.extend([sh.Point((l + r) / 2, y) for y in (f, t)])
        elif kind in (
            "archive",
            "locker",
            "washroom",
            "kitchen",
            *COUNTERS,
            "stage",
            "workbench",
            *venue_fixtures.KITS,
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
    result = _placements(room, cap)
    windows = room.get("spatialPlan", {}).get("windowsM")
    if windows and not any(
        k in room
        for k in ("stations", "entrySlots", "lineSlots", "serviceSlots", "compactBench")
    ):
        from .daylight import clear_shelves

        return list(map(tuple, clear_shelves(room, result, windows)))
    return result


def _placements(room, cap):
    if "stations" in room:
        return [tuple(row) for row in room["stations"]["poses"][:cap]]
    if "entrySlots" in room:
        return [tuple(row) for row in room["entrySlots"][:cap]]
    if "lineSlots" in room:
        return [tuple(row) for row in room["lineSlots"][:cap]]
    if "serviceSlots" in room:
        return [tuple(row) for row in room["serviceSlots"][:cap]]
    # Do not let a speculative link turn one chair away from its stage.
    # Explicit directions, quoted links and prescribed lines keep their solver.
    kinds = (room["fixture"], *room["suite"])
    if "singleBed" in kinds and not (
        any(side != "any" for _, side in room.get("anchors", ()))
        or any(q for *_, q in room.get("relations", ()))
        or line_kinds(room)
    ):
        from .lodging_layout import arrange

        if poses := arrange(room):
            return poses[:cap]
    if seating.PLACES.keys() & set(kinds) and not (
        any(side != "any" for _, side in room.get("anchors", ()))
        or any(q for *_, q in room.get("relations", ()))
        or line_kinds(room)
    ):
        from .seating_layout import arrange

        quantities = room.get("quantities") or (1,) * len(kinds)
        poses = arrange(
            tuple(room["boundsM"]),
            room["northDoor"],
            tuple(zip(kinds, quantities)),
            16,
            tuple(room.get("spatialPlan", {}).get("daylightEdges", ())),
        )
        if poses:
            return list(poses[:cap])
    if ("badmintonCourt" in kinds or "tableTennis" in kinds) and not (
        room.get("anchors")
        or any(q for *_, q in room.get("relations", ()))
        or line_kinds(room)
    ):
        from .sport_fixtures import playing_area

        quantities = room.get("quantities") or (1,) * len(kinds)
        request = Counter()
        for kind, quantity in zip(kinds, quantities):
            request[kind] += quantity
        result = playing_area(
            room["boundsM"],
            room["northDoor"],
            request,
            cap,
            accessible,
        )
        if result:
            return result
    if (
        (room.get("galleryLayout") or room.get("spatialPlan"))
        and not line_kinds(room)
        and not any(wall != "any" for _, wall in room.get("anchors", ()))
        and not any(quote for *_, quote in room.get("relations", ()))
    ):
        quantities = room.get("quantities", ()) or (1,) * len(kinds)
        args = (
            tuple(room["boundsM"]),
            room["northDoor"],
            tuple(zip(kinds, quantities)),
            cap,
        )
        islands = ()
        plan = room.get("spatialPlan")
        if plan and plan.get("version") == "InteriorPlan-1":
            from .interior_plan import aisles, sleeping

            light = tuple(plan["daylightEdges"])
            if "bed" in kinds and plan.get("companions") == "Companions-1":
                islands = sleeping(*args, light)
            if not islands:
                islands = aisles(*args, light)
        if not islands and room.get("galleryLayout") == "Aisles-1":
            islands = infill_rows(*args)
        if not islands and room.get("galleryLayout"):
            islands = gallery_rows(*args)
        if islands:
            return list(islands)
    if (
        any(k in kinds for k in (*ISLANDS, "cinemaScreen", "audienceBank"))
        and not any(side != "any" for _, side in room.get("anchors", ()))
        and not line_kinds(room)
        and all(
            not q
            or (
                op == "face"
                and a in ("audienceBank", "audienceRow")
                and b in ("cinemaScreen", "proscenium", "stage")
            )
            for a, op, b, q in room.get("relations", ())
        )
    ):
        counts = room.get("quantities", (1,) * len(kinds))
        layout = venue_banks(
            tuple(room["boundsM"]), room["northDoor"], tuple(zip(kinds, counts)), cap
        )
        if layout:
            return list(layout)
    if (
        any(k in kinds for k in ("audienceRow", "pew", "chalkboard", "prayerRug"))
        and not any(q for *_, q in room.get("relations", ()))
        and not any(side != "any" for _, side in room.get("anchors", ()))
        and not line_kinds(room)
    ):
        counts = tuple(room.get("quantities", (1,) * len(kinds)))
        focal = focal_rows(
            tuple(room["boundsM"]), room["northDoor"], tuple(zip(kinds, counts)), cap
        )
        if focal:
            return list(focal)
    rows = _arrange(
        tuple(room["boundsM"]),
        room["arrangement"],
        room["northDoor"],
        kinds,
        tuple(room.get("quantities", ())),
        cap,
        tuple(map(tuple, room.get("anchors", ()))),
        tuple((v["kit"], v["groups"]) for v in room.get("capacity", ())),
        room.get("capacityFirst", False),
        room.get("compactEntry", False),
        bool(room.get("spatialPlan")),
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


@lru_cache(maxsize=256)
def infill_rows(bounds, north, request, cap):
    """Pack mixed activity rows in a retained shell, in door-local metres.

    Keep storage against the back wall. Split work and waiting rows across a
    central aisle. Different service units can share a single counter line.
    Return nothing if we cannot place *every* unit and reach its use face.
    """
    from .room_relations import footprint

    a, b, d, e = bounds
    width, depth = d - a, e - b
    if min(width, depth) < 5 or not 3 <= sum(n for _, n in request) <= cap:
        return ()
    storage = {"archive", "storageRack", "locker", "garmentRail"}
    service = {*COUNTERS, "foodCounter", "ticketBooth"}
    waiting = {"waitingBench", "lounge"}
    free = {
        "reading",
        "desk",
        "lab",
        "dining",
        "pair",
        "workbench",
        "fitness",
        "displayCase",
        "boutiqueDisplay",
        "meeting",
    }
    if any(k not in storage | service | waiting | free for k, _ in request):
        return ()
    wall, counters, groups = [], [], []
    for k, n in request:
        if k in storage:
            wall.extend([k] * n)
        elif k in service:
            counters.extend([k] * n)
        else:
            groups.append([k] * n)
    if not groups or not (wall or counters):
        return ()
    # Small gaps between wall units, full approaches between freestanding units.
    rows = []
    limit = depth - 0.84
    if wall:
        span = sum(SIZES[k][0] for k in wall) + 0.28 * (len(wall) - 1)
        if span > width - 0.56:
            return ()
        x = (width - span) / 2
        for k in wall:
            w, h = SIZES[k]
            rows.append((k, x + w / 2, depth - 0.23 - h / 2, 0))
            x += w + 0.28
        limit = depth - 0.23 - max(SIZES[k][1] for k in wall) - 1.15
    aisle = min(2.4, max(1.4, width * 0.11))
    bank = (width - aisle) / 2 - 0.85
    lines = []
    for group in groups + ([counters] if counters else []):
        step = max(SIZES[k][0] for k in group)
        across = 2 * int((bank + 0.9) / (step + 0.9))
        if not across:
            return ()
        n = ceil(len(group) / across)
        for j in range(n):
            line = group[j * len(group) // n : (j + 1) * len(group) // n]
            gap = 1.25 if not lines else 1.65 if line[0] in service else 0.97
            lines.append((line, gap, max(SIZES[k][1] for k in line)))
    spare = limit - sum(gap + h for _, gap, h in lines)
    if spare < 0:
        return ()
    y = 0
    for j, (line, gap, h) in enumerate(lines):
        y += gap + spare / (len(lines) + 1) + h / 2
        for side in (0, 1):
            units = line[(side + j) % 2 :: 2]
            if not units:
                continue
            pitch = (bank + 0.9) / len(units)
            for i, k in enumerate(units):
                offset = (i + 0.5) * pitch - 0.45
                if len(units) == 1 and k in free:
                    offset = min(offset, SIZES[k][0] / 2 + 0.48)
                x = width / 2 + (2 * side - 1) * (aisle / 2 + offset)
                rows.append((k, x, y, 2 if counters and k in waiting else 0))
        y += h / 2
    if not accessible(width, depth, list(map(footprint, rows))):
        return ()
    return tuple((k, a + x, e - y if north else b + y, t) for k, x, y, t in rows)


@lru_cache(maxsize=256)
def gallery_rows(bounds, north, request, cap):
    """Public floor layout in entrance coordinates, using full activity envelopes.

    Keep a through aisle between two banks. Waiting seats look towards service,
    while casework, desks and equipment present their usable side to the entry.
    Infeasible programmes fall back intact to the existing placement solvers.
    """
    from .room_relations import footprint

    a, b, d, e = bounds
    width, depth = d - a, e - b
    counts = Counter()
    for kind, amount in request:
        counts[kind] += amount
    service = {*COUNTERS, "foodCounter", "ticketBooth"}
    waiting = {"waitingBench", "lounge"}
    shelving = {"archive", "locker", "storageRack", "garmentRail"}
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
        "examBed",
        "displayCase",
        "boutiqueDisplay",
        "boothDining",
        *DOUBLE_SIDED,
    }
    if (
        min(width, depth) < 8
        or width * depth < 95
        or not 4 <= sum(counts.values()) <= cap
        or not counts.keys() <= (service | waiting | shelving | mobile)
        or max(counts.values()) < 2
    ):
        return ()
    main = min(3.2, max(1.85, width * 0.09))
    bank = (width - main) / 2 - 0.92
    # Work in distinct activity bands. In a service hall the last waiting row
    # faces the counter across a queue, leaving space behind it for staff.
    counter = bool(service.intersection(counts))
    priority = {
        k: 0 if k in waiting else 2 if k in service else 3 if k in shelving else 1
        for k in counts
    }
    groups = sorted(counts, key=priority.get)
    # Choose the number of parallel rows for each activity by its share of
    # usable floor, balancing empty seats per row against crowded approaches.
    weights = {k: counts[k] * (SIZES[k][0] + 1) * (SIZES[k][1] + 1.2) for k in groups}
    levels = {}
    minima = {}
    for k in groups:
        sx, sy = SIZES[k]
        gap = 1.25 if k in DOUBLE_SIDED or k in service else 0.9
        across = 2 * int((bank + gap) / (sx + gap))
        if not across:
            return ()
        min_rows = ceil(counts[k] / across)
        budget = depth * weights[k] / sum(weights.values())
        best = min_rows
        best_cost = float("inf")
        for n in range(min_rows, max(min_rows, ceil(counts[k] / 2)) + 1):
            cols = ceil(counts[k] / (2 * n))
            cost = abs(bank / cols / (sx + gap) - budget / n / (sy + 1.25)) + 0.12 * (
                2 * cols * n - counts[k]
            )
            if cost < best_cost:
                best, best_cost = n, cost
        levels[k] = best
        minima[k] = min_rows
    # Full-depth clearance at the entrance, queue and rear circulation. These
    # spaces are in addition to any seats or working zones included in SIZES.
    while True:
        lines = [
            (k, counts[k] // levels[k] + int(j < counts[k] % levels[k]))
            for k in groups
            for j in range(levels[k])
        ]
        gaps = [
            1.65 if i == 0 else 1.9 if k in service else 1.2
            for i, (k, _) in enumerate(lines)
        ]
        spare = depth - 1.08 - sum(gaps) - sum(SIZES[k][1] for k, _ in lines)
        if spare >= 0:
            break
        options = [k for k in groups if levels[k] > minima[k]]
        if not options:
            return ()
        levels[max(options, key=lambda k: SIZES[k][1])] -= 1
    if lines[-1][0] in service:
        # Leave an independent staff route behind the island, even where
        # there are no shelves or other fittings at the far end of the room.
        spare -= min(spare * 0.45, depth * 0.15)
    step = spare / (len(lines) + 1)
    y = 0
    rows = []
    for j, (k, n) in enumerate(lines):
        sx, sy = SIZES[k]
        y += gaps[j] + step + sy / 2
        for s in (-1, 1):
            count = n // 2 + int(n % 2 and s == (-1 if j % 2 else 1))
            if not count:
                continue
            gap = 1.25 if k in DOUBLE_SIDED or k in service else 0.9
            pitch = min((bank + gap) / count, sx + 3.2)
            inset = min(1.0, (bank - sx - (count - 1) * pitch) / 2)
            for i in range(count):
                offset = (
                    (sx / 2 + inset + i * pitch)
                    if count > 1
                    else max(sx / 2, bank * 0.4)
                )
                x = width / 2 + s * (main / 2 + offset)
                rows.append((k, x, y, 2 if counter and k in waiting else 0))
        y += sy / 2
    if not accessible(width, depth, list(map(footprint, rows))):
        return ()
    return tuple((k, a + x, e - y if north else b + y, t) for k, x, y, t in rows)


def _banks_with_extras(bounds, north, rows, demand, cap):
    """Accept only a reachable layout that still holds all auxiliary groups."""
    from .room_relations import footprint

    a, b, d, e = bounds
    boxes = list(map(footprint, rows))
    if not accessible(d - a, e - b, boxes):
        return ()
    placed = tuple((k, a + x, e - y if north else b + y, t) for k, x, y, t in rows)
    if not demand:
        return placed
    complete = _place(
        bounds,
        "perimeter",
        north,
        tuple(demand.items()),
        cap,
        (),
        initial=(placed, boxes),
    )
    return complete if len(complete) == len(rows) + sum(demand.values()) else ()


@lru_cache(maxsize=256)
def venue_banks(bounds, north, request, cap):
    """Venue-2. New kits opt into hall layouts. Older WIR keeps its solver."""
    demand = Counter()
    for k, count in request:
        demand[k] += count
    a, b, d, e = bounds
    w, h = d - a, e - b
    if demand["cinemaScreen"] or demand["audienceBank"]:
        focus = next(
            (k for k in ("cinemaScreen", "proscenium", "stage") if demand[k] == 1), None
        )
        seat = "audienceBank" if demand["audienceBank"] else "audienceRow"
        if not focus or not demand[seat]:
            return ()
        n = demand.pop(seat)
        del demand[focus]
        n = min(n, cap - 1 - sum(demand.values()))
        fw, fd = SIZES[focus]
        sw, sd = SIZES[seat]
        if w < fw + 0.4 or n < 1:
            return ()
        # Try full banks first. In shallow rooms choose fewer facing rows
        # rather than letting the general wall solver turn a bank backwards.
        designs = []
        for cols in (2, 4, 6, 1):
            if n < cols:
                continue
            span = sw + 1.94 if cols == 1 else cols * sw + (cols - 2) * 0.38 + 2.20
            if span > w:
                continue
            start = 1.72 if cols == 1 else 0.24
            depth = h - start - 0.24 - fd
            levels = min(ceil(n / cols), int((depth - 0.95) / (sd + 0.81)))
            if levels < 1:
                continue
            count = min(n, cols * levels)
            # In a very wide room prefer seats near the axis of the picture.
            penalty = abs(span / w - levels * (sd + 0.81) / depth) + (cols == 1)
            designs.append((-count, penalty, cols, levels, depth))
        for neg_count, _, cols, levels, depth in sorted(designs):
            spare = depth - levels * sd - (levels - 1) * 0.81
            gap = min(5.0, 1.76 + (spare - 1.76) * 0.66)
            pitch = sd + min(1.55, (spare - gap) / max(1, levels - 1) + 0.81)
            y = h - 0.24 - fd - gap - sd / 2
            rows = [(focus, w / 2, h - 0.24 - fd / 2, 0)]
            for i in range(-neg_count):
                j, k = divmod(i, cols)
                dx = 0 if cols == 1 else 0.9 + sw / 2 + (k // 2) * (sw + 0.38)
                rows.append(
                    (seat, w / 2 + (-dx if k % 2 == 0 else dx), y - j * pitch, 2)
                )
            if result := _banks_with_extras(bounds, north, rows, demand, cap):
                return result
        return ()

    kind = max(ISLANDS, key=lambda k: (demand[k], SIZES[k][0] * SIZES[k][1]))
    n = demand.pop(kind, 0)
    if not n or sum(demand.values()) + n > cap:
        return ()
    sw, sd = SIZES[kind]
    # Distribute cases across the entire usable rectangle. Aisles may run
    # across or along the room. Each double-sided case needs two approaches.
    pool = kind == "billiardTable"
    options = []
    for turn in (0, 1):
        xsize, ysize = (sd, sw) if turn else (sw, sd)
        edge = 0.21 if pool else 1.0
        front = 0.31 if pool else 1.72
        spacing = 0.24 if pool else 1.05
        for cols in range(1, n + 1):
            levels = ceil(n / cols)
            if w < cols * xsize + (cols - 1) * spacing + 2 * edge:
                continue
            if h < levels * ysize + (levels - 1) * spacing + edge + front:
                continue
            # Minimise wasted slots and unequal circulation bands.
            side = (w - cols * xsize) / (cols + 1)
            end = (h - levels * ysize) / (levels + 1)
            cost = abs(side - end) + 0.55 * (cols * levels - n)
            options.append(
                (cost, cols, levels, turn, xsize, ysize, front, edge, spacing)
            )
    for _, cols, levels, turn, xsize, ysize, front, edge, spacing in sorted(options):
        dx = (w - 2 * edge + spacing) / cols
        dy = (h - edge - front + spacing) / levels
        rows = []
        for i in range(n):
            j, k = divmod(i, cols)
            offset = k - (min(n - j * cols, cols) - 1) / 2
            x = w / 2 + offset * dx
            y = front - spacing / 2 + (j + 0.5) * dy
            rows.append((kind, x, y, turn))
        if result := _banks_with_extras(bounds, north, rows, demand, cap):
            return result
    return ()


@lru_cache(maxsize=256)
def focal_rows(bounds, north, request, cap):
    """Place full, forward-facing banks. Retain normal packing for small rooms."""
    from .room_relations import footprint

    demand = Counter()
    for k, n in request:
        demand[k] += n
    if sum(demand.values()) > cap:
        return ()
    for focus, seat in (
        ("proscenium", "audienceRow"),
        ("stage", "audienceRow"),
        ("shrine", "pew"),
        ("chalkboard", "desk"),
        ("archive", "prayerRug"),
    ):
        if demand[focus] == 1 and demand[seat]:
            break
    else:
        return ()
    n = demand.pop(seat)
    del demand[focus]
    a, b, d, e = bounds
    w, h = d - a, e - b
    fw, fd = SIZES[focus]
    sw, sd = SIZES[seat]
    if w < fw + 0.4:
        return ()
    # Keep a 1.8 m centre aisle clear all the way to the presentation area.
    # A single narrow bank needs a side aisle and its own door landing.
    designs = []
    for cols in (1, 2, 4, 6):
        if cols > n:
            break
        count = ceil(n / cols)
        span = sw + 1.94 if cols == 1 else cols * sw + (cols - 2) * 0.36 + 2.2
        start = 1.72 if cols == 1 else 0.24
        free = h - 0.24 - fd - start - count * sd
        if span > w or free < 0.85 * count:
            continue
        cost = abs(span / w - (h - free + count * 0.85) / h) + 0.1 * (cols * count - n)
        designs.append((cost + 0.55 * (cols == 1), cols, free, count))
    for _, cols, free, count in sorted(designs):
        gap = min(1.25, (free - 0.85) / max(1, count - 1))
        y = h - 0.24 - fd - min(2.35, free - gap * (count - 1)) - sd / 2
        rows = [(focus, w / 2, h - 0.24 - fd / 2, 0)]
        for i in range(n):
            j, k = divmod(i, cols)
            dx = 0 if cols == 1 else 0.90 + sw / 2 + (k // 2) * (sw + 0.36)
            x = w / 2 + (-dx if k % 2 == 0 else dx)
            rows.append((seat, x, y - j * (sd + gap), 2))
        boxes = list(map(footprint, rows))
        if not accessible(w, h, boxes):
            continue
        placed = tuple(
            (k, x + a, e - y if north else b + y, turn) for k, x, y, turn in rows
        )
        if not demand:
            return placed
        complete = _place(
            bounds,
            "perimeter",
            north,
            tuple(demand.items()),
            cap,
            (),
            initial=(placed, boxes),
        )
        if len(complete) == len(placed) + sum(demand.values()):
            return complete
    return ()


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
        compact = room.get("spatialPlan", {}).get("balance")
        if not (room.get("capacity") or line_kinds(room) or compact):
            continue
        prior = score(room)
        if not prior[0] and not (compact and prior[1]):
            continue
        if not prior[0]:
            retained = Counter(k for k, *_ in placements(room, 16))
        best = None
        for j in (i + 1, i - 1):
            if j < 0 or j >= len(rooms):
                continue
            other = rooms[j]
            if not prior[0] and not other.get("spatialPlan", {}).get("balance"):
                continue
            a, b = room["boundsM"], other["boundsM"]
            edge = 2 if i < j else 0
            if a[1::2] != b[1::2] or a[edge] != b[2 - edge]:
                continue
            slack = b[2] - b[0] - (2.8 if line_kinds(room) else 3.4)
            if slack <= 0.01:
                continue
            shifts = {slack, min(slack, 0.35), min(slack, 0.7)}
            if compact:
                shifts.update((min(slack, 0.10), min(slack, 0.2), min(slack, 0.3)))
            for shift in sorted(shifts):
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
                    (result[0] >= prior[0] if prior[0] else result >= prior)
                    or result[1] > prior[1]
                    or score(right) != (0, 0)
                ):
                    continue
                if not prior[0] and retained - Counter(
                    k for k, *_ in placements(left, 16)
                ):
                    continue
                rank = (*result, shift)
                if best is None or rank < best[0]:
                    best = rank, left, other, right
                if rank[:2] == (0, 0):
                    break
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
    a, b, d, e = room["boundsM"]
    w, h = d - a, e - b
    spatial = (
        room.get("spatialPlan")
        and min(w, h) < 5.8
        and w * h < 48
        and not set(kinds)
        & {
            "workbench",
            "billiardTable",
            "audienceRow",
            "chalkboard",
            "cinemaScreen",
            "audienceBank",
        }
        and not room.get("singleRow")
        and not room.get("equipment")
        and not room.get("anchors")
        and not room.get("capacity")
        and 2 <= sum(amounts) <= 5
    )
    if not spatial and (
        not room.get("capacity") or not set(kinds) & compact.keys() or sum(amounts) > 6
    ):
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
    compact_entry=False,
    measured=False,
):
    counts = quantities or (1,) * len(kits)
    request = tuple(zip(kits, counts))
    best = _place(bounds, mode, north, request, cap, anchors)
    if compact_entry and len(best) < min(sum(counts), cap):
        # The door is 1.04 m. With the furniture buffer on each side,
        # a 1.20 m landing still leaves 1.54 m clear. Check reachability
        # and keep every existing group before accepting a tighter layout.
        trial = _place(bounds, mode, north, request, cap, anchors, landing=0.60)
        pinned = Counter(k for k, _ in anchors)
        before = Counter(k for k, *_ in best)
        after = Counter(k for k, *_ in trial)
        if before < after or (before & pinned) < (after & pinned):
            best = trial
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
    if measured and not anchors and sum(counts) <= 5:
        priority = tuple((k, "any") for k, n in request for _ in range(n))
        for strategy in ("back", "side"):
            trial = _place(
                bounds, mode, north, request, cap, priority, packing=strategy
            )
            if len(trial) == sum(counts):
                return trial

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
    bounds,
    mode,
    north,
    request,
    cap,
    anchors=(),
    *,
    packing=None,
    initial=None,
    landing=0.7,
):
    a, b, d, e = bounds
    width, depth = d - a, e - b
    mid = width / 2
    placed = []
    footprints = []
    occupied = [(mid - landing, 0, mid + landing, 1.5)]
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
            margin_x = 1.0 if kind in DOUBLE_SIDED and abs(turn) == 1 else 0.20
            margin_y = 1.0 if kind in DOUBLE_SIDED and abs(turn) != 1 else 0.22
            left, right = margin_x + sx / 2, width - margin_x - sx / 2
            low, high = margin_y + sy / 2, depth - margin_y - sy / 2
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
