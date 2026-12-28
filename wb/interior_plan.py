"""InteriorPlan-1. Measured floor design for newly commissioned rooms, local ENU m.

Light edges indicate potential daylight, not illuminance. A proposed subdivision
is optional until every retained fixture fits. Saved Interior-2 layouts that do
not opt in continue to use the original placement solvers.
"""

import re
from collections import Counter
from functools import lru_cache

VERSION = "InteriorPlan-1"
EDGES = ("west", "east", "north", "south")
SERVICE = {"reception", "checkout", "coffeeBar", "foodCounter", "ticketBooth"}
HIGH = {"archive", "storageRack", "locker", "garmentRail", "merchandiseRack"}
SEATS = {"waitingBench", "lounge"}
MOBILE = {
    "reading",
    "desk",
    "screen",
    "lab",
    "workbench",
    "meeting",
    "pair",
    "dining",
    "boothDining",
    "fitness",
    "displayCase",
    "boutiqueDisplay",
    "garden",
    "floorLamp",
    "altar",
}
LIGHT_TASK = {"reading", "desk", "workbench", "lab", "pair", "dining"}
PROTECT = re.compile(
    r"不(?:要|加|分|隔|设|做|能|得|用)|无需|只(?:要|有|放|做|设|保留)|仅|禁止|严禁|必须|"
    r"开放式|开敞|通透|大开间|一体|单间|一室|整间|同一|不变|原样|留空|空旷|空白|"
    r"[零一二两三四五六七八九十\d]+\s*(?:间|室|个?(?:房间|分区|空间|区)|组|套|张|排|人|rooms?\b)|"
    r"\b(?:single|open[- ]plan|only|exactly|without|no|one room)\b",
    re.I,
)
AMOUNT = re.compile(
    r"[0-9零一二两三四五六七八九十]+\s*(?:个|件|台|把|本|座|排|道|对|套|位|列|只|柜|张|组|人|架|盏|桌|床)"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|exactly|no more than|\d+)\b",
    re.I,
)
RESTRICTED = re.compile(
    r"仅|只(?:放|要|摆|设|留|有|做|保留)|不(?:再|要|能|得|用|放|设|加|摆|需|含|增|添)|"
    r"禁止|严禁|拒绝|别(?:再|放|摆|加|设)|无需|避免|不希望|不想|不允许|不得|"
    r"无(?:家具|柜|衣柜|沙发|书桌|桌椅|床|座椅|设备)|空房|空置|原样|原有陈设|"
    r"极简|简朴|清空|去掉|移除|删掉|\b(?:only|without|no|exclude|remove|avoid|bare|not)\b",
    re.I,
)


def _companions(kinds, name, area, study):
    """Desired supporting groups, in order of utility. No added primary machines."""
    bag = set(kinds)
    traditional = study.get("technology") == "traditional"
    home = (study.get("venue") or {}).get("kind") == "home" or re.search(
        r"家庭|私人|起居|家居|居家|住宅|公寓|私宅|living room", name, re.I
    )
    if "bed" in bag:
        return dict(locker=1 + (area >= 66), desk=1, lounge=1)
    if "washroom" in bag:
        return dict(changingBench=1, locker=1, divider=1)
    if bag & {"bathPool", "plungePool", "steamBench"}:
        return dict(rinseStation=2, changingBench=2)
    if "chalkboard" in bag or (
        "desk" in bag and re.search(r"教室|课堂|讲堂|教学|授课|classroom", name, re.I)
    ):
        return dict(chalkboard=1, desk=12, locker=1)
    if bag & {"lab", "workbench", "forge"}:
        return dict(storageRack=3, locker=2, desk=1)
    if bag & {"storageRack", "locker"} and bag <= HIGH:
        return dict(locker=3, storageRack=10)
    if bag & {"examBed", "fitness", "changingBench", "rinseStation"}:
        if "examBed" in bag:
            return dict(locker=2, desk=1, divider=1)
        return dict(changingBench=2, locker=4)
    if home and "dining" in bag:
        return dict(locker=2, lounge=1, garden=1)
    if "kitchen" in bag:
        return dict(locker=2, dining=1) if "餐" in name else dict(locker=3)
    if "cinemaScreen" in bag:
        return dict(audienceBank=8)
    if "billiardTable" in bag:
        return dict(waitingBench=2, locker=1)
    if bag & {"stage", "proscenium"}:
        return dict(audienceRow=12)
    if "shrine" in bag:
        return dict(pew=10)
    if bag & {"reading", "archive"} and "desk" not in bag:
        if re.search(r"档案|书库|库房|库藏|archive|stack", name, re.I):
            return dict(archive=10, desk=1, locker=1)
        return dict(archive=6, reading=4, desk=1)
    if "desk" in bag:
        # Do not turn a study into a shared office.
        shared = re.search(r"办公区|开放办公|工位|联合办公|共享办公|cowork", name, re.I)
        return dict(archive=3, lounge=1, locker=1, desk=10 if shared else 1)
    if "meeting" in bag:
        return dict(locker=1, archive=1, pair=2)
    if "retailAisle" in bag:
        return dict(merchandiseRack=4, waitingBench=1)
    if bag & {"merchandiseRack", "boutiqueDisplay", "garmentRail", "checkout"}:
        if bag & {"boutiqueDisplay", "garmentRail"}:
            return dict(boutiqueDisplay=4, garmentRail=4, waitingBench=1)
        return dict(merchandiseRack=8, waitingBench=1)
    if bag & {"reception", "waitingBench", "ticketBooth"}:
        return dict(waitingBench=6, garden=2, locker=1)
    if bag & {"coffeeBar", "foodCounter", "dining", "boothDining"}:
        return dict(dining=5, pair=3, locker=1)
    if bag & {"displayCase", "altar"}:
        return dict(displayCase=7, waitingBench=2)
    if home and bag & {"screen", "lounge"}:
        return dict(lounge=1 + (area >= 75), archive=1, pair=1)
    if bag & {"lounge", "screen", "pair", "floorLamp", "garden"}:
        return (
            dict(lounge=2, pair=2, garden=1)
            if traditional
            else dict(lounge=2, pair=2, floorLamp=2, garden=1)
        )
    return {}


def complement(room, study, level):
    """Offer optional satellite uses only to new, unconstrained, measured rooms."""
    from .interior_design import SIZES, placements

    a, b, d, e = room["boundsM"]
    area = (d - a) * (e - b)
    if (
        area < 36
        or study.get("unsupported")
        or study.get("streetFront")
        or study.get("journey")
        or any(r.get("level") == level for r in study.get("requirements", []))
        or room.get("anchors")
        or room.get("singleRow")
        or room.get("relations")
    ):
        return False
    kinds = [room["fixture"], *room["suite"]]
    counts = dict(zip(kinds, room["quantities"], strict=True))
    if len(counts) != len(kinds):
        return False
    targets = _companions(kinds, room.get("name", ""), area, study)
    if not targets:
        return False

    def footprint(k):
        x, y = SIZES[k]
        return (x + 1.1) * (y + 1.25)

    budget = area * 0.66 - sum(footprint(k) * n for k, n in counts.items())
    # Try distinct companion uses before repeating any furniture. Every
    # accepted increment must deliver both the original and added inventory.
    for n in range(1, max(targets.values()) + 1):
        for k, count in targets.items():
            if (
                n > count
                or counts.get(k, 0) >= n
                or k not in counts
                and len(counts) >= 4
            ):
                continue
            if footprint(k) > budget or sum(counts.values()) >= 16:
                continue
            trial = counts | {k: counts.get(k, 0) + 1}
            proposal = dict(
                room,
                suite=list(trial)[1:],
                quantities=list(trial.values()),
                spatialPlan=dict(
                    room["spatialPlan"],
                    companions="Companions-1",
                    assignedKinds=room["spatialPlan"].get("assignedKinds", len(kinds)),
                ),
            )
            if Counter(row[0] for row in placements(proposal, 16)) == trial:
                room.update(proposal)
                counts = trial
                budget -= footprint(k)
    return True


@lru_cache(maxsize=128)
def sleeping(bounds, north, request, cap, daylight):
    """Bed at the quiet end, paired wardrobe and sitting bays beside the entry."""
    from .interior_design import accessible
    from .room_relations import clear, footprint

    counts = dict(request)
    if (
        counts.get("bed") != 1
        or sum(counts.values()) > cap
        or any(
            n > {"bed": 1, "locker": 2, "desk": 1, "lounge": 1}.get(k, 0)
            for k, n in counts.items()
        )
    ):
        return ()
    a, b, d, e = bounds
    w, h = d - a, e - b
    if w < 6.45 or h < 6.3:
        return ()
    # Prefer wardrobes on an internal side wall, opposite the lit work bay.
    flip = "west" in daylight and "east" not in daylight
    left = (w - 1.46) / 4
    right = w - left
    rows = [("bed", left, h - 1.42, 0)]
    if "desk" in counts:
        rows.append(("desk", right, h - 1.5, 2))
    if "lounge" in counts:
        rows.append(("lounge", right, h * 0.39, -1))
    for i in range(counts.get("locker", 0)):
        rows.append(
            (
                "locker",
                1.28 if ("east" if flip else "west") in daylight else 0.64,
                2.24 + i * 2.18,
                1,
            )
        )
    if flip:
        rows = [(k, w - x, y, -t if abs(t) == 1 else t) for k, x, y, t in rows]
    boxes = list(map(footprint, rows))
    for i, ((l, f, r, u), _, _) in enumerate(boxes):
        if (
            min(l, f, w - r, h - u) < 0.16
            or not (r <= w / 2 - 0.6 or l >= w / 2 + 0.6)
            or not clear((l, f, r, u), [other[0] for other in boxes[:i]])
        ):
            return ()
    if not accessible(w, h, boxes):
        return ()
    return tuple((k, a + x, e - y if north else b + y, t) for k, x, y, t in rows)


def roles(raw, available):
    """Optional floor annotations. Never invalidate a good programme over a hint."""
    if not isinstance(raw, list):
        return []
    result = []
    for entry in raw[:4]:
        if not isinstance(entry, list) or len(entry) != 3:
            continue
        role, name, kits = entry
        if (
            role in ("arrival", "main", "service", "private")
            and isinstance(name, str)
            and 0 < len(name.strip()) <= 24
            and isinstance(kits, list)
            and 1 <= len(kits) <= 3
            and all(isinstance(k, str) and k in available for k in kits)
        ):
            result.append([role, name.strip(), list(dict.fromkeys(kits))])
    return result


def inventory_text(text, site_overview):
    """An opening command counting the whole site does not count furniture."""
    if not site_overview:
        return text
    return re.sub(
        r"^(?:请|帮我|我要|给我|想要|做|设计|创建|生成|建造|规划|搭建|建|一个|一处|一座|\s)+",
        "",
        text,
    )


def normalize_openings(spec, study=None, text="", *, site_overview=False):
    """Repair unambiguous MAS column slips. Leave valid or unknown records intact.

    The 5/6-column legacy form already defaults to a regular door. A tool
    duplicated in the opening column supplies no additional opening intent.
    """
    if not isinstance(spec, dict):
        return spec
    options = ("door", "wide", "open")
    study = study or {}
    pinned = {
        need.get("kit")
        for key in ("requirements", "capacity")
        for need in study.get(key, ())
        if need.get("level") == spec.get("level")
    }
    private = not re.search(
        r"宽门|敞开|开放式|无门|开敞|不(?:设|要|装|用|加)门|大门洞|wide|open|no door",
        text,
        re.I,
    )
    # A count of whole premises does not specify a minimum quantity of
    # furniture inside any one of them. Preserve explicit kit and capacity locks.
    counts_text = inventory_text(text, site_overview)
    can_balance = not AMOUNT.search(counts_text) and not study.get("unsupported")
    result = spec
    for side in ("north", "south"):
        rows = spec.get(side)
        if not isinstance(rows, list):
            continue
        for i, row in enumerate(rows):
            if (
                not isinstance(row, list)
                or len(row) not in (6, 7, 8)
                or not isinstance(row[4], list)
            ):
                continue
            entry = list(row)
            if len(entry) == 6 and entry[5] in options:
                entry.insert(5, [1] * len(entry[4]))
            elif len(entry) >= 7 and entry[5] in options and isinstance(entry[6], list):
                entry[5], entry[6] = entry[6], entry[5]
            elif len(entry) == 8 and entry[7] in options and entry[6] not in options:
                entry[6], entry[7] = entry[7], entry[6]
            if len(entry) >= 7 and isinstance(entry[6], str):
                key = entry[6].strip().lower()
                if key in options:
                    entry[6] = key
                elif entry[6] in entry[4]:
                    entry[6] = "door"
                if (
                    private
                    and entry[6] in ("wide", "open")
                    and ("bed" in entry[4] or "washroom" in entry[4])
                ):
                    entry[6] = "door"
            kits, amounts = entry[4:6]
            if (
                can_balance
                and isinstance(amounts, list)
                and len(kits) == len(amounts) <= 4
                and all(isinstance(k, str) for k in kits)
                and all(type(n) is int and n >= 1 for n in amounts)
                and sum(amounts) > 16
            ):
                # Preserve all named quantities and mounted equipment. Spread
                # available places across optional tools in proposal order.
                locked = pinned | ({"workbench"} if len(entry) == 8 else set())
                balanced = [n if k in locked else 1 for k, n in zip(kits, amounts)]
                if sum(balanced) <= 16:
                    while sum(balanced) < 16:
                        kit_index = min(
                            (j for j, n in enumerate(amounts) if balanced[j] < n),
                            key=lambda j: balanced[j] / amounts[j],
                        )
                        balanced[kit_index] += 1
                    entry[5] = balanced
            if entry != row:
                if result is spec:
                    result = dict(spec)
                if result[side] is rows:
                    result[side] = list(rows)
                result[side][i] = entry
    return result


def edges(item, p):
    light = item.get("daylight") or {}
    provided = light.get("facades")
    if provided is None:
        provided = (
            [] if p.get("windows") is False and not item.get("infill") else EDGES[:3]
        )
    return [
        side
        for side in EDGES
        if side in provided and not (p.get("levels", 1) > 1 and side == p.get("stairs"))
    ]


def context(item, p, bounds, level=1):
    """Attach measurements to both MAS stages. No synthetic room requirement."""
    a, b, d, e = bounds
    w, h = d - a, e - b
    area = w * h
    front = item.get("entryXM", 0) if level == 1 and p.get("door", True) else None
    # Large landmark programmes have their own measured activity budgets.
    # A generic area rule must not exceed the room inventory limit.
    limit = 16 * min(12, max(1, int(w / 3.4)) * (2 if h >= 10 else 1))
    return dict(
        netM=[round(w, 2), round(h, 2)],
        areaM2=round(area, 1),
        defaultGroups=[]
        if item.get("landmark")
        else [min(limit, max(1, round(area / unit))) for unit in (12, 7)],
        frontXM=front,
        daylightEdges=edges(item, p),
        arrival="south" if front is not None else p.get("stairs", ""),
        activityM2=[round(area * 0.55), round(area * 0.76)]
        if area >= 75 and w >= 8.6
        else [],
        approachM=1.35 if min(w, h) >= 7 else 1.04,
    )


def mark(rooms, bounds, item, p):
    """A shared partition is not a window, even when facing a bright side."""
    a, b, d, e = bounds
    available = edges(item, p)
    for room in rooms:
        if "entrySlots" in room:
            continue
        x, y, r, t = room["boundsM"]
        distances = (x - a, d - r, e - t, y - b)
        light = [
            side
            for side, gap in zip(EDGES, distances)
            if side in available and abs(gap) < 1e-4
        ]
        room["spatialPlan"] = dict(version=VERSION, daylightEdges=light)


def can_split(item, study, level, text):
    if (
        item.get("districtRooms")
        or item.get("streetScope")
        or study.get("section")
        or study.get("landmark")
        or study.get("streetFront")
        or study.get("journey")
        or study.get("unsupported")
        or PROTECT.search(text)
    ):
        return False
    return not any(
        r.get("level") == level
        for key in ("requirements", "spaces", "capacity")
        for r in study.get(key, ())
    )


def fit_repetitions(room):
    """Try a smaller optional repetition, preserving every distinct tool.

    The caller excludes any floor with a stated quantity or space contract.
    Commit a trial only when the entire new inventory can actually be used.
    """
    from .interior_design import fit_service, placements

    counts = room.get("quantities", [])
    a, b, d, e = room["boundsM"]
    if (
        not room.get("spatialPlan")
        or ((d - a) * (e - b) > 48 and sum(counts) < 10)
        or max(counts, default=1) <= 1
        or any(
            key in room
            for key in (
                "entrySlots",
                "lineSlots",
                "capacity",
                "equipment",
                "stations",
                "anchors",
                "serviceSlots",
                "singleRow",
            )
        )
        or len(placements(room, 16)) >= sum(counts)
    ):
        return None
    quantities = list(counts)
    kits = [room["fixture"], *room["suite"]]
    placed = placements(room, 16)
    # Reduce an unplaced repetition before touching an already fitted group.
    while max(quantities) > 1:
        actual = Counter(k for k, *_ in placed)
        index = max(
            (i for i, n in enumerate(quantities) if n > 1),
            key=lambda i: (quantities[i] - actual[kits[i]], quantities[i], i),
        )
        quantities[index] -= 1
        trial = dict(room, quantities=quantities.copy())
        fit_service(trial)
        placed = placements(trial, 16)
        if len(placed) == sum(quantities):
            room.update(trial)
            return dict(room=room["name"], before=counts, after=quantities)
    return None


def _side_program(kits, counts, zones):
    """Only separate functions already represented by the room's actual fixtures."""
    bag = set(kits)
    for role, name, choices in zones:
        if role == "main":
            continue
        chosen = bag.intersection(choices)
        if (
            chosen
            and chosen != bag
            and not (
                role == "arrival"
                and len(chosen) == 1
                and sum(counts[k] for k in chosen) == 1
            )
        ):
            yield role, name, chosen
    defaults = (
        ("private", "盥洗间", {"washroom"}),
        ("private", "寝居间", {"bed", "locker"}),
        ("service", "备餐间", {"kitchen", "locker", "storageRack"}),
        ("private", "会议室", {"meeting"}),
        ("service", "物料间", {"storageRack", "locker"}),
        ("collection", "藏书区", {"archive"}),
    )
    for role, name, choices in defaults:
        chosen = bag.intersection(choices)
        if (
            not chosen
            or chosen == bag
            or name == "寝居间"
            and "bed" not in chosen
            or name == "备餐间"
            and "kitchen" not in chosen
            or name == "会议室"
            and not (bag & {"desk", "lab", "workbench"})
            or name == "物料间"
            and (
                not (bag & {"lab", "workbench", "marketStall"})
                or sum(counts[k] for k in chosen) < 2
            )
            or name == "藏书区"
            and ("reading" not in bag or counts["archive"] < 3)
        ):
            continue
        yield role, name, chosen


def subdivisions(room, bounds, level, item, zones, minimum):
    """Give a side room direct access from the existing passage. Keep all kit counts."""
    from .interior_design import SIZES

    x, y, u, v = bounds
    w, h = u - x, v - y
    if (
        w < 9
        or h < 5.2
        or w * h < 86
        or room.get("equipment")
        or room.get("anchors")
        or room.get("stations")
        or room.get("serviceSlots")
        or room.get("capacity")
    ):
        return
    kits = [room["fixture"], *room["suite"]]
    amounts = room.get("quantities", [])
    if len(kits) != len(amounts) or len(set(kits)) != len(kits):
        return
    counts = dict(zip(kits, amounts))

    def mass(k):
        a, b = SIZES[k]
        return counts[k] * (a + 1) * (b + 1.15)

    for role, name, side in _side_program(kits, counts, zones):
        main = set(kits) - side
        if (
            not main
            or not main - {"locker", "screen", "floorLamp", "garden", "divider"}
            or name == room["name"]
        ):
            continue
        if ("bed" in side and "washroom" in side) or (
            "bed" in main and "washroom" in main
        ):
            continue
        support = sum(mass(k) for k in side)
        target = max(
            minimum, min(w * 0.42, max(w * 0.22, w * support / sum(map(mass, kits))))
        )
        if (
            w - target < 4.8
            or target * h > max(26, support * 4)
            or side <= {"locker", "archive", "storageRack"}
            and sum(counts[k] for k in side) == 1
        ):
            continue

        def entry(label, group, weight, opening):
            tools = [k for k in kits if k in group]
            if {"bed", "washroom"} & group:
                opening = "door"
            return [
                label,
                round(weight, 3),
                room["color"],
                room["arrangement"],
                tools,
                [counts[k] for k in tools],
                opening,
            ]

        ratio = 10 * target / w
        left = entry(
            name, side, ratio, "door" if role in {"service", "private"} else "open"
        )
        right = entry(room["name"], main, 10 - ratio, room.get("opening", "wide"))
        # Staff bays favour the stair side, public service favours the approach.
        axis = item.get("entryXM") or 0
        first = axis <= (x + u) / 2
        if role != "arrival":
            first = not first
        yield dict(
            level=level, north=[left, right] if first else [right, left], south=[]
        )


def _bays(items, width, depth, sign, light, side_gap):
    """Pack longitudinal rows from the central aisle out to the window edge."""
    from .interior_design import SIZES

    if not items:
        return ()
    gap = 1.02
    from itertools import combinations

    options = []
    front = 1.52 if any(k in SERVICE for k in items) else 1.2
    rear = 1.08 if light or any(k in HIGH for k in items) else 0.8

    # Order from inward-facing storage towards low workstations at the windows.
    def order(k):
        return 0 if k in HIGH else 1 if k in SERVICE else 3 if k in LIGHT_TASK else 2

    units = []
    for k in sorted(items, key=order):
        sx, sy = SIZES[k]
        turn = (
            -sign
            if k in HIGH or k in SEATS and not any(t in SERVICE for t in items)
            else 0
        )
        units.append((k, sy, sx, turn) if turn else (k, sx, sy, 0))
    # At most eight units in each wing: at most 64 contiguous arrangements.
    # Test exact partitions rather than losing one table to a greedy choice.
    for lanes in range(1, min(len(items), 4) + 1):
        for breaks in combinations(range(1, len(items)), lanes - 1):
            starts = (0, *breaks)
            parts = [units[a:b] for a, b in zip(starts, (*breaks, len(items)))]
            widths = [max(row[1] for row in part) for part in parts]
            used = sum(widths) + gap * (lanes - 1)
            if used + side_gap > width:
                continue
            lengths = [
                sum(row[2] for row in part) + gap * (len(part) - 1) for part in parts
            ]
            if max(lengths) + front + rear > depth:
                continue
            # Prefer balanced occupied lengths without mixing high shelving
            # and seated work in the same lane.
            cost = abs(
                used / (width - side_gap) - max(lengths) / (depth - front - rear)
            )
            cost += (max(lengths) - min(lengths)) / depth * 0.45
            for part in parts:
                tools = {row[0] for row in part}
                if tools & HIGH and tools & LIGHT_TASK:
                    cost += 0.52
                if tools & SERVICE and tools & SEATS:
                    cost -= 0.08
            options.append((cost, parts, widths, lengths, front, rear))
    if not options:
        return None
    _, parts, widths, lengths, front, rear = min(options, key=lambda entry: entry[0])
    spare = width - sum(widths) - gap * (len(parts) - 1) - side_gap
    spacing = spare / (len(parts) + 1)
    start = spacing
    result = []
    for i, part in enumerate(parts):
        x = start + widths[i] / 2
        part.sort(key=lambda t: 0 if t[0] in SERVICE else 2 if t[0] in HIGH else 1)
        spare_y = depth - lengths[i] - front - rear
        step = spare_y / (len(part) + 1)
        y = front + step
        if part[0][0] in SERVICE:
            y = front + min(step, 0.65)
            if len(part) > 1:
                step = (spare_y - (y - front)) / len(part)
        for k, sx, sy, t in part:
            result.append((k, x * sign, y + sy / 2, t))
            y += sy + gap + step
        start += widths[i] + spacing + gap
    return result


@lru_cache(maxsize=384)
def aisles(bounds, north, request, cap, daylight):
    """Try mirrored banks in door-local axes, verifying the actual working faces."""
    from .interior_design import accessible
    from .room_relations import footprint

    x, y, u, v = bounds
    w, h = u - x, v - y
    count = sum(n for _, n in request)
    if (
        not 2 <= count <= cap
        or w < 4.2
        or h < 5.1
        or w * h < 30
        or any(k not in HIGH | SERVICE | SEATS | MOBILE for k, _ in request)
    ):
        return ()
    wings = [[], []]
    for k, n in sorted(
        request, key=lambda r: 0 if r[0] in SERVICE else 1 if r[0] in HIGH else 2
    ):
        for _ in range(n):
            i = int(len(wings[1]) < len(wings[0]))
            wings[i].append(k)
    for spine in (min(2.8, max(1.48, w * 0.115)), 1.26):
        rows = []
        for i, sign in enumerate((-1, 1)):
            side = ("west", "east")[i]
            light = side in daylight or ("south" if north else "north") in daylight
            part = _bays(
                wings[i],
                (w - spine) / 2,
                h,
                sign,
                light,
                0.95 if side in daylight else 0.38,
            )
            if part is None:
                break
            rows.extend(
                (k, w / 2 + sign * spine / 2 + dx, dy, t) for k, dx, dy, t in part
            )
        else:
            if accessible(w, h, list(map(footprint, rows))):
                return tuple(
                    (k, x + dx, v - dy if north else y + dy, t) for k, dx, dy, t in rows
                )
    return ()
