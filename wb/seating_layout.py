"""Seating-1. Static furniture in metres, X east, Z up.

Solve in a door-local frame (+Y away from the door), then reflect into the
building's ENU floor. Access is a clear-floor test, not an evacuation model.
"""

import re
from collections import Counter
from functools import lru_cache

from .interior_design import SIZES, accessible
from .room_relations import footprint
from .seating import PLACES as SEATS

ORIGINAL = {"desk": 1, "meeting": 4, "dining": 4, "reading": 6, "pair": 2, **SEATS}
SUPPORT = {
    "chalkboard",
    "archive",
    "locker",
    "storageRack",
    "foodCounter",
    "coffeeBar",
    "reception",
    "checkout",
    "displayCase",
    "floorLamp",
    "stage",
}


def _head(extras, width, depth):
    """Keep the presentation surface centred; flank it with secondary units."""
    focus = "chalkboard" if "chalkboard" in extras else None
    line = sorted(extras, key=lambda k: -SIZES[k][0])
    if focus:
        line.remove(focus)
    sides = [[], []]
    spans = [0.0, 0.0]
    for kind in line:
        side = int(spans[0] > spans[1])
        sides[side].append(kind)
        spans[side] += SIZES[kind][0] + 0.24
    if focus:
        x = (width - SIZES[focus][0]) / 2 - spans[0]
    else:
        x = (width - sum(spans) + 0.24) / 2
    result = []
    for k in [*reversed(sides[0]), *([focus] if focus else []), *sides[1]]:
        w, d = SIZES[k]
        if x < 0.16 or x + w > width - 0.16:
            return
        result.append((k, x + w / 2, depth - 0.18 - d / 2, 0))
        x += w + 0.24
    return sorted(result, key=lambda p: p[0] != focus)


def _columns(line, width, side_entry, shared):
    """Distribute extra space between banks without losing the entrance aisle."""
    spacing = 0.52 if shared else 0.18
    if side_entry:
        margin = 1.2
        available = width - margin - 0.16
        # Each studyRow already has its own 46 mm separation between desks.
        # Continue that pitch in compact banks, preserving the full access
        # strip behind every chair. No one has to enter between two desks.
        if not shared and len(line) > 1:
            free = available - sum(SIZES[k][0] for k in line)
            spacing = max(0.01, min(spacing, free / (len(line) - 1)))
        halves = [line]
    else:
        margin = 0.70
        available = width / 2 - margin - 0.14
        halves = [[], []]
        for kind in line:
            short = min(halves, key=lambda row: sum(SIZES[k][0] + spacing for k in row))
            short.append(kind)
    for side, units in enumerate(halves):
        if not units:
            continue
        spare = available - sum(SIZES[k][0] for k in units) - spacing * (len(units) - 1)
        if spare < -1e-6:
            return
        gap = min(1.4, spare / (len(units) + 1))
        pos = margin + gap * 0.58 + max(0, spare - (len(units) + 1) * gap) / 2
        for kind in units:
            w = SIZES[kind][0]
            offset = pos + w / 2
            x = (
                width - offset
                if side_entry
                else width / 2 + (1 if side else -1) * offset
            )
            yield kind, x
            pos += w + spacing + gap


def _templates(modules, extras, width, depth, daylight):
    shared = modules[0] in ("readingRow", "diningRow")
    sd = SIZES[modules[0]][1]
    front = max((SIZES[k][1] + 0.18 for k in extras), default=0)
    stage = 1.28 if "chalkboard" in extras else 1.1 if extras else 0.94
    if "chalkboard" in extras:
        front = max(SIZES["chalkboard"][1] + 0.18, front - 0.20)
    gap = 0.86 if shared else 0.76
    for axis in (0, 1, -1):
        u, v = (depth, width) if axis else (width, depth)
        head = _head(extras, u, v)
        if head is None:
            continue
        for count in range(1, len(modules) + 1):
            remaining = v - front - stage - 0.92 - sd * count - gap * (count - 1)
            if remaining < -1e-6:
                break
            lines = [[] for _ in range(count)]
            for k in modules:
                shortest = min(lines, key=lambda row: sum(SEATS[i] for i in row))
                shortest.append(k)
            step = min(1.45, gap + remaining * 0.74 / max(1, count - 1))
            slack = remaining - (step - gap) * (count - 1)
            y = v - front - stage - slack * 0.45 - sd / 2
            poses = list(head)
            for line in lines:
                slots = list(_columns(line, u, axis, shared))
                if len(slots) != len(line):
                    break
                poses.extend((k, x, y, 2) for k, x in slots)
                y -= sd + step
            else:
                # Prefer a central aisle and avoid a presentation board across
                # a daylight edge. Side entry handles shallow and rotated rooms.
                edge = "east" if axis == 1 else "west" if axis == -1 else "back"
                imbalance = max(map(len, lines)) * count - len(modules)
                cost = (
                    (1.2 if axis else 0)
                    + (1 if head and edge in daylight else 0)
                    + 0.4 * imbalance
                    + abs(remaining - 0.32 * count) / v
                )
                if axis:
                    poses = [
                        (
                            k,
                            y if axis == 1 else width - y,
                            depth - x,
                            axis if turn == 2 else -axis,
                        )
                        for k, x, y, turn in poses
                    ]
                yield cost, poses


@lru_cache(maxsize=512)
def arrange(bounds, north, request, cap, daylight=()):
    """Return only complete, individually approachable seat rows, or nothing."""
    extras, modules = [], []
    if not request or sum(n for k, n in request) > cap:
        return ()
    for k, n in request:
        if k not in SEATS and k not in SUPPORT:
            return ()
        (modules if k in SEATS else extras).extend([k] * n)
    if not modules or len({SIZES[k][1] for k in modules}) > 1:
        return ()
    modules.sort(key=lambda k: -SEATS[k])
    a, b, c, d = bounds
    w, h = c - a, d - b
    edges = set(daylight)
    if ("south" if north else "north") in edges:
        edges.add("back")
    options = _templates(modules, extras, w, h, edges)
    for _, poses in sorted(options, key=lambda pair: pair[0]):
        if accessible(w, h, list(map(footprint, poses))):
            return tuple(
                (k, round(a + x, 6), round(d - y if north else b + y, 6), t)
                for k, x, y, t in poses
            )
    return ()


def _use(room, kinds):
    name = room["name"]
    if re.search(
        r"私人|家庭|包间|包厢|备课|办公|工位|教师|备餐|后厨|书库|实验|工坊|舞蹈|音乐|体育|"
        r"储藏|准备|器材|后勤|机房|美术|创作|值班|前台|借还|"
        r"private|staff|office|kitchen|laboratory|workshop|storage|workstation",
        name,
        re.I,
    ):
        return
    if re.search(
        r"餐厅|就餐|用餐|食堂|餐饮|cafeteria|canteen|dining|refectory", name, re.I
    ):
        return "dining"
    if re.search(r"阅览|自习|阅读|共读|读书|查阅|reading|study hall", name, re.I):
        return "reading"
    if re.search(
        r"课室|教室|授课|课堂|培训|讲堂|教学区|classroom|training|lecture", name, re.I
    ) or ("chalkboard" in kinds and kinds.keys() & {"desk", "studyRow", "studyBank"}):
        return "teaching"
    if re.search(
        r"研讨|会议|讨论|协作学习|学习区|seminar|meeting|conference", name, re.I
    ):
        return "seminar"
    # Vague room labels may inherit a use only when the room has the
    # corresponding furniture. The floor name alone must never opt in.
    if not re.fullmatch(
        r"主厅|主区|大厅|公共区|主空间|多功能厅|主活动区|main hall", name, re.I
    ):
        return
    purpose = room.get("purpose", "")
    if kinds.keys() & {"reading", "readingRow"} and re.search(
        r"阅览|自习|阅读|图书", purpose
    ):
        return "reading"
    if kinds.keys() & {"dining", "diningRow"} and re.search(
        r"食堂|餐厅|用餐|就餐", purpose
    ):
        return "dining"
    if kinds.keys() & {"desk", "studyRow", "studyBank"} and re.search(
        r"授课|教室|培训|课堂", purpose
    ):
        return "teaching"


PROTECTED = re.compile(
    r"(?:[零一二两三四五六七八九十百\d]+)\s*(?:列|座位|张|排|组|套|席|把|桌|人|名学生)"
    r"|一对一|环形|围坐|靠墙|朝[东西南北]|留白|留空|稀疏|空旷|[Uu]形|"
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:seats?|chairs?|tables?|desks?|pupils?|students?|people|rows?)\b",
    re.I,
)


def _suggest(room, level, study):
    if (
        room.get("technology") == "traditional"
        or any(
            k in room
            for k in (
                "capacity",
                "equipment",
                "stations",
                "entrySlots",
                "serviceSlots",
                "lineSlots",
                "workroom",
                "singleRow",
                "compactBench",
                "publicBay",
            )
        )
        or any(side != "any" for _, side in room.get("anchors", ()))
        or any(q for *_, q in room.get("relations", ()))
    ):
        return
    counts = Counter()
    for k, n in zip([room["fixture"], *room["suite"]], room.get("quantities", ())):
        counts[k] += n
    if (
        not counts
        or counts.keys() - SUPPORT - ORIGINAL.keys()
        or not (use := _use(room, counts))
    ):
        return
    fixed = [
        r
        for r in (*study.get("requirements", ()), *study.get("capacity", ()))
        if r.get("level") == level and (not r.get("room") or r["room"] in room["name"])
    ]
    if any(r.get("kit") in ORIGINAL for r in fixed):
        return
    a, b, c, d = room["boundsM"]
    area = (c - a) * (d - b)
    if area < 35 or min(c - a, d - b) < 4.25:
        return
    support = {k: n for k, n in counts.items() if k in SUPPORT}
    if use == "teaching":
        support.setdefault("chalkboard", 1)
    if any(r.get("kit") in support and r.get("kit") not in counts for r in fixed):
        return
    limit = 16 - sum(support.values())
    if limit <= 0:
        return
    prior = sum(ORIGINAL.get(k, 0) * n for k, n in counts.items())
    # A full class may already have enough desks but lack the teaching
    # surface. Correct the omission without discarding a single place.
    board_missing = use == "teaching" and "chalkboard" not in counts
    minimum = max(6, prior if board_missing else prior + 1)
    daylight = tuple(room.get("spatialPlan", {}).get("daylightEdges", ()))
    if use == "teaching":
        goal = min(56, round(area / 2.35), limit * 4)
        if area <= 134:
            goal = min(44, goal)
        candidates = (
            {
                k: n
                for k, n in (("studyBank", banks), ("studyRow", units - 2 * banks))
                if n
            }
            for units in range(goal // 2, 1, -1)
            for banks in range(units // 2, max(0, units - limit) - 1, -1)
        )
    else:
        kind = "diningRow" if use == "dining" else "readingRow"
        cost = {"dining": 1.95, "reading": 3.15, "seminar": 4.0}[use]
        maximum = min(limit, round(area / cost / SEATS[kind]))
        candidates = ({kind: n} for n in range(maximum, 0, -1))
    for rows in candidates:
        seats = sum(SEATS[k] * n for k, n in rows.items())
        if seats < minimum:
            break
        proposed = {**support, **rows}
        if len(proposed) > 4:
            continue
        poses = arrange(
            tuple(room["boundsM"]),
            room["northDoor"],
            tuple(proposed.items()),
            16,
            daylight,
        )
        if poses:
            return proposed, use, prior, seats


def refine(batch, study, text):
    """Opt in new, flexible room briefs. Never reinterpret a saved pose ledger."""
    from .interior_plan import RESTRICTED

    changes = []
    if (
        not study
        or study.get("technology") == "traditional"
        or (study.get("venue") or {}).get("kind") == "home"
        or study.get("unsupported")
        or PROTECTED.search(text)
        or RESTRICTED.search(text)
    ):
        return changes
    for level, rooms in batch.items():
        for room in rooms:
            if proposal := _suggest(room, int(level[5:]), study):
                counts, use, prior, seats = proposal
                first, *others = counts
                room.update(
                    fixture=first,
                    suite=others,
                    quantities=list(counts.values()),
                    arrangement="paired",
                )
                # No grounded relation can enter this path. Inferred links
                # referenced the previous furniture and must not survive it.
                room.pop("relations", None)
                room.pop("anchors", None)
                changes.append(
                    dict(
                        version="Seating-1",
                        room=room["id"],
                        use=use,
                        groups=counts,
                        previousSeats=prior,
                        seats=seats,
                    )
                )
    return changes
