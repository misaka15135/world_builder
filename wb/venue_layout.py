"""Venue-1. Measured row capacities and functional room proposals, local ENU m."""

import re
from itertools import combinations

from . import furniture_brief

ROW_LIMIT = 8
FLOOR_LIMIT = 12


def budget(bounds, level, study, minimum=3.4):
    a, b, d, e = bounds
    compact = bool(study and furniture_brief.separated(study, level) and e - b < 10)
    depth = 3.4 if compact else 4.1 if study else 4.8
    double = e - b + 1e-6 >= depth * 2 + 1.8 and bool(level > 1 or study)
    rear = min(ROW_LIMIT if study else 4, int((d - a + 1e-6) / minimum))
    sides = int(-a >= 4.3) + int(d >= 4.3)
    front = (sides if level == 1 else rear) if double else 0
    if (
        level == 1
        and double
        and (study or {}).get("landmark")
        and min(d - a, e - b) >= 22
    ):
        # Reserve both full wings of the entrance for independent bays.
        axis = min(8.4, max(4.2, (d - a) * 0.095))
        front = min(ROW_LIMIT, 2 * max(1, int((min(-a, d) - axis / 2) / minimum)))
    return dict(
        maxPerRow=rear,
        maxSouth=front,
        maxRooms=min(FLOOR_LIMIT if study else 5, rear + front),
        doubleRow=double,
        entranceRooms=sides if study else 0,
        minRoomWidthM=minimum,
        minDepthM=depth,
    )


def reflow(spec, limits, study, level):
    """Repair row overflow without dropping or merging any room or changing a kit."""
    north, south = spec["north"], spec["south"]
    n, s = limits["maxPerRow"], limits["maxSouth"]
    if not isinstance(north, list) or not isinstance(south, list):
        return spec
    if 0 < len(north) <= n and len(south) <= s:
        return spec
    rooms = north + south
    if not 1 <= len(rooms) <= limits["maxRooms"] or study.get("journey"):
        return spec
    if not all(
        isinstance(r, list) and len(r) >= 5 and isinstance(r[0], str) for r in rooms
    ):
        return spec
    bands = {
        req.get("name") or req.get("room"): req["band"]
        for req in (*study.get("spaces", ()), *study.get("requirements", ()))
        if req["level"] == level and req.get("band")
    }

    def cost(front):
        score = 0
        for i, room in enumerate(rooms):
            band = bands.get(room[0])
            if band and (i in front) != (band == "front"):
                return float("inf")
            if (i in front) != (i >= len(north)):
                score += 4
            if i in front:
                if re.search(r"售票|入口|接待|候诊|更衣|门厅|前台|冲洗", room[0]):
                    score -= 3
                if re.search(r"主厅|浴池|舞台|病房|寝室|诊疗", room[0]):
                    score += 2
        return score

    options = (
        f
        for count in range(max(0, len(rooms) - n), min(len(rooms) - 1, s) + 1)
        for f in combinations(range(len(rooms)), count)
    )
    best = min(options, key=cost, default=None)
    if best is None or cost(best) == float("inf"):
        return spec
    return dict(
        spec,
        north=[r for i, r in enumerate(rooms) if i not in best],
        south=[rooms[i] for i in best],
    )


def _room(name, weight, finish, mode, opening, **fixtures):
    return [
        name,
        weight,
        finish,
        mode,
        list(fixtures),
        list(fixtures.values()),
        opening,
    ]


def bath(bounds, limits, level):
    """Prefer a dry front and a deeper wet zone. A narrow core shares functions."""
    a, b, d, e = bounds
    w, h = d - a, e - b
    front = []
    changing = _room(
        "更衣寄存室", 3, "walnut", "perimeter", "door", changingBench=2, locker=2
    )
    rinse = _room(
        "入浴冲洗间",
        3,
        "limestone",
        "perimeter",
        "door",
        rinseStation=2,
        changingBench=1,
    )
    hot = _room("蒸浴室", 3, "oak", "perimeter", "door", steamBench=2, rinseStation=1)
    cold = _room("冷水浴室", 3, "marble", "axial", "door", plungePool=1, rinseStation=1)
    pool = _room(
        "温水主浴厅",
        7,
        "limestone",
        "axial",
        "wide",
        bathPool=max(1, min(4, int(w * h / 85))),
        rinseStation=2,
        steamBench=2,
    )
    if limits["maxSouth"] >= 2 and h >= 11.2 and w >= 10:
        front = [changing, rinse]
        rear = ([cold] if w >= 15 else []) + [pool] + ([hot] if w >= 11 else [])
    elif w >= 11 and h >= 5:
        rear = [changing, pool, cold if w >= 15 else hot]
        if w >= 16 and h >= 6:
            rear.append(hot)
    elif w >= 8.4 and h >= 5:
        rear = [changing, pool]
    else:
        compact = w < 4.5 or h < 4.9
        rear = [
            _room(
                "浸浴与冲洗区",
                7,
                "limestone",
                "axial",
                "door",
                **{
                    "plungePool" if compact else "bathPool": 1,
                    "rinseStation": 1,
                    "changingBench": 1,
                },
            )
        ]
    return dict(level=level, north=rear, south=front, northShare=0.60)


def lodging(bounds, limits, level):
    """Group private rooms along the corridor, off the public reception area."""
    a, b, d, e = bounds
    w, h = d - a, e - b
    desk = _room("入住接待区", 5, "walnut", "perimeter", "wide", reception=1, lounge=1)
    wash = _room("盥洗间", 4, "limestone", "perimeter", "door", washroom=1)
    south, north = [], []
    free = w
    if h >= 10.4 and limits["maxSouth"] >= 2:
        south = [desk, wash]
    elif w >= 8.4 and h >= 4.8:
        north = [desk]
        free -= 4.6
        if w >= 13:
            north.append(wash)
            free -= 4
    count = max(1, min(limits["maxPerRow"] - len(north), int(free / 3.95)))
    for index in range(count):
        north.append(
            _room(
                f"客房{index + 1}",
                5,
                "oak",
                "perimeter",
                "door",
                bed=1,
                locker=1,
            )
        )
    return dict(level=level, north=north, south=south)


def _sport(profile, bounds, limits, level):
    """Leave one uninterrupted playing area before adding service rooms."""
    a, b, d, e = bounds
    w, h = d - a, e - b
    studio = profile["kind"] == "fitness"
    games = not studio and profile["anchors"][0] == "badmintonCourt"
    front = []
    court = games and ((w >= 16.42 and h >= 9.7) or (h >= 16.42 and w >= 10.1))
    if (
        limits["doubleRow"]
        and h >= (16.55 if court else 12.6)
        and (not court or w >= 16.42)
    ):
        if limits["maxSouth"] >= 1:
            front.append(
                _room(
                    "更衣与寄存",
                    4,
                    "maple",
                    "perimeter",
                    "door",
                    changingBench=2,
                    locker=2,
                )
            )
        if limits["maxSouth"] >= 2:
            front.append(
                _room(
                    "器材管理室", 4, "oak", "perimeter", "door", storageRack=2, locker=1
                )
            )
    if court:
        kits = dict(badmintonCourt=1)
        if w >= 22.8:
            kits["bleachers"] = 4 if w >= 25 and h >= 18 else 2
        main = _room("室内羽毛球场", 9, "maple", "axial", "wide", **kits)
    elif not studio and min(w, h) >= 4.55 and max(w, h) >= 6.4:
        kits = dict(tableTennis=max(1, min(6, int(w * h / 38))))
        if w >= 12 and h >= 9:
            kits["bleachers"] = 1
        main = _room("乒乓球训练厅", 9, "oak", "axial", "wide", **kits)
    else:
        n = max(1, min(6, int(w * h / 24)))
        main = _room(
            "体能训练区",
            9,
            "cobalt",
            "paired",
            "wide",
            treadmill=n,
            weightBench=max(1, n // 2),
        )
    result = dict(level=level, north=[main], south=front)
    if front:
        result["northShare"] = 0.74 if court else 0.65
    return result


def reference(profile, bounds, limits, level):
    """A feasible starting point for the planner, not a second set of user demands."""
    if not profile:
        return None
    if profile["kind"] == "bath":
        return bath(bounds, limits, level)
    if profile["kind"] == "hotel":
        return lodging(bounds, limits, level)
    if profile["kind"] in ("gym", "fitness"):
        return _sport(profile, bounds, limits, level)
    a, b, d, e = bounds
    w, h = d - a, e - b
    area = w * h
    n = max(1, min(10, int(area / 12)))
    kind = profile["kind"]
    # Small buildings combine compatible activities, with an entry-side service
    # room only when the remaining main room can still hold the principal use.
    uses = {
        "bookshop": (
            "选书区",
            dict(archive=max(2, n // 2), reception=1),
            "试读区",
            dict(reading=1, archive=1),
        ),
        "dorm": (
            "集体寝室",
            dict(bed=max(2, n // 2), locker=max(1, n // 3)),
            "盥洗间",
            dict(washroom=1),
        ),
        "warehouse": ("物资收发与存储", dict(storageRack=n, workbench=1), None, {}),
        "school": (
            "授课教室",
            dict(chalkboard=1, desk=n),
            "备课资料室",
            dict(archive=2, desk=1),
        ),
        "library": (
            "藏书阅览厅",
            dict(archive=min(6, n), reading=max(1, n // 2)),
            "借还咨询区",
            dict(reception=1, archive=2),
        ),
        "theatre": (
            "演出观众厅",
            dict(proscenium=1, audienceRow=n),
            "售票前厅",
            dict(ticketBooth=1, waitingBench=2),
        ),
        "temple": ("礼拜正厅", dict(shrine=1, pew=n), None, {}),
        "mosque": (
            "礼拜大厅",
            dict(prayerRug=max(1, n // 2 * 2), archive=1),
            "洗沐间",
            dict(rinseStation=2),
        ),
        "clinic": (
            "诊察室",
            dict(examBed=max(1, n // 4), desk=1, divider=1),
            "候诊登记区",
            dict(waitingBench=2, reception=1),
        ),
        "station": ("候车厅", dict(waitingBench=n), "售票区", dict(ticketBooth=2)),
        "market": ("集市交易厅", dict(marketStall=n), None, {}),
        "smithy": (
            "炉火锻造间",
            dict(forge=1, workbench=max(1, n // 3)),
            "备料间",
            dict(locker=2, workbench=1),
        ),
        "museum": (
            "藏品展厅",
            dict(displayCase=max(2, n // 2)),
            "参观接待厅",
            dict(reception=1, waitingBench=1),
        ),
        "council": (
            "议事正厅",
            dict(meeting=max(1, n // 3), stage=1),
            "档案室",
            dict(desk=1, archive=2),
        ),
        "lab": (
            "实验区",
            dict(lab=max(1, n // 2), locker=1),
            "记录室",
            dict(desk=2, archive=1),
        ),
        "dining": (
            "用餐厅",
            dict(dining=max(1, n // 2)),
            "备餐间",
            dict(kitchen=2, locker=1),
        ),
        "office": ("办公区", dict(desk=n), "会议室", dict(meeting=1, archive=1)),
        "workshop": ("制作间", dict(workbench=max(1, n // 2), locker=2), None, {}),
        "shop": ("店堂", dict(marketStall=max(1, n // 3), reception=1), None, {}),
        "home": ("起居餐厨", dict(dining=1, kitchen=1), "卧室", dict(bed=1, locker=1)),
    }
    if kind not in uses:
        return None
    name, kits, side, extras = uses[kind]
    if kind == "theatre" and w < 6:
        kits = dict(stage=1, audienceRow=n)
    if kind == "school" and w >= 24 and h >= 8 and limits["maxPerRow"] >= 3:
        # This reference is used only for unprescribed teaching floors. Give
        # each group its own presentation wall, entrance and central aisle.
        groups = min(limits["maxPerRow"] - 1, limits["maxRooms"] - 1, int((w - 5) / 9))
        from .interior_design import focal_rows, widths

        for desks in (10, 8, 6, 4):
            row = [
                _room(name, 6, "oak", "paired", "door", chalkboard=1, desk=desks)
                for _ in range(groups)
            ] + [_room(side, 3, "walnut", "perimeter", "door", **extras)]
            span = min(widths(row, w, limits["minRoomWidthM"])[:-1])
            if focal_rows(
                (0, 0, span, h), False, (("chalkboard", 1), ("desk", desks)), 16
            ):
                return dict(level=level, north=row, south=[])
    rooms = []
    if side and w >= 10 and h >= 4.8:
        rooms.append(
            _room(
                side,
                3,
                "walnut",
                "perimeter",
                "door"
                if kind
                in ("home", "lab", "dining", "council", "office", "dorm", "mosque")
                else "wide",
                **extras,
            )
        )
    elif kind == "home":
        name, kits = "紧凑起居室", dict(bed=1, kitchen=1, pair=1)
    elif side and kind in ("station", "theatre", "library", "clinic", "dining"):
        kits[next(iter(extras))] = 1
    rooms.append(
        _room(
            name,
            7,
            "oak",
            "paired",
            "door" if kind == "clinic" or "bed" in kits else "wide",
            **kits,
        )
    )
    return dict(level=level, north=rooms, south=[])


def guidance(study, text, item, floors, level):
    """Only infer defaults where the user left the programme open."""
    profile = study.get("venue")
    if not profile or (
        profile["kind"] in ("home", "shop") and not item.get("retainedExterior")
    ):
        return None
    if item.get("districtRooms") or item.get("streetScope") or study.get("journey"):
        return None
    if any(
        r["level"] == level
        for key in ("requirements", "spaces", "capacity")
        for r in study.get(key, ())
    ):
        return None
    scope = re.sub(
        r"(?:无需|不(?:要|用|必|需|允许|需要)?|禁止)(?:重新)?(?:改变|改动|修改|调整|重建|改|动)(?:现有|原有|原)?(?:外观|外墙|外形|屋顶|外立面|立面|尺寸|轮廓)",
        "",
        text,
    )
    if study.get("unsupported") or re.search(
        r"只要|仅|不[要设加放含需]|无需|禁止|别放|空房|空置|不带|不做|不建|不允许|去掉|排除|留空|without|\bno\b|only|empty|"
        r"(?:\d+|[一二两三四五六七八九十]+)\s*(?:间|个(?:房间|分区|池)|张|组|套|排|人|室|rooms?\b)|"
        r"严格|必须|限定|恰好|只做|只生成|取消|改作",
        scope,
        re.I,
    ):
        return None
    if len(floors) > 1:
        # Respect different uses across levels. Never clone the same main hall.
        from .venue import brief

        matching = [
            i
            for i, f in enumerate(floors, 1)
            if (brief(f["name"]) or {}).get("kind") == profile["kind"]
        ]
        if not matching and profile["kind"] == "bath":
            matching = [
                i
                for i, f in enumerate(floors, 1)
                if re.search(r"浸浴|泡浴|沐浴|温浴|冷浴|热浴|主浴", f["name"])
            ]
        if not matching:
            matching = [
                i
                for i, f in enumerate(floors, 1)
                if not re.search(
                    r"接待|门厅|前厅|大堂|更衣|服务|后勤|休息|仓储|员工|值班|配套|机房",
                    f["name"],
                )
            ]
        if level != next(iter(matching), None):
            return None
    return profile


FOCAL_USE = {
    "school": ("chalkboard", "desk"),
    "theatre": ("proscenium", "audienceRow"),
    "temple": ("shrine", "pew"),
    "mosque": ("archive", "prayerRug"),
}


def orient_optional_rows(profile, room, entry):
    """Trade only inferred seats for a usable sightline. Keep requested counts."""
    from .interior_design import focal_rows

    pair = FOCAL_USE.get(profile["kind"])
    if not pair or not set(pair) <= set(entry[4]):
        return
    index = entry[4].index(pair[1])
    counts = list(entry[5])
    while counts[index] > 0:
        request = tuple(zip(entry[4], counts))
        if focal_rows(tuple(room["boundsM"]), room["northDoor"], request, 16):
            room["quantities"] = entry[5] = counts
            return
        counts[index] -= 1


def recognizable(profile, proposed, example):
    """Compare usable furniture, not room labels or the requested inventory."""
    from .interior_design import placements

    placed = [placements(room, 16) for rooms in proposed.values() for room in rooms]
    actual = {k for row in placed for k, *_ in row}
    for aggregate, function in (("readingRow", "reading"), ("diningRow", "dining")):
        if aggregate in actual:
            actual.add(function)
    baseline = {k for row in example["north"] + example["south"] for k in row[4]}
    pair = FOCAL_USE.get(profile["kind"])
    if pair and set(pair) <= baseline:
        focus, seat = pair
        audience = {seat, "studyRow", "studyBank"} if seat == "desk" else {seat}
        for row in placed:
            turns = {turn for k, _, _, turn in row if k in audience}
            if turns and any(
                k == focus and turns == {(turn + 2) % 4} for k, _, _, turn in row
            ):
                return True
        return False
    keys = profile["anchors"]
    if profile["kind"] in ("gym", "fitness"):
        essentials = baseline.intersection(
            {"badmintonCourt", "tableTennis", "weightBench", "treadmill"}
        )
        if not essentials or not essentials <= actual:
            return False
        if "bleachers" in baseline and not actual.intersection(
            {"bleachers", "audienceRow", "audienceBank"}
        ):
            return False
        service = {"changingBench", "locker", "storageRack"}
        return not (baseline & service) or bool(actual & service)
    if profile["kind"] == "bath":
        if not actual.intersection({"bathPool", "plungePool"}):
            return (
                not baseline.intersection({"bathPool", "plungePool"})
                and "rinseStation" in actual
            )
        return {"changingBench", "rinseStation"}.intersection(baseline) <= actual
    if profile["kind"] in (
        "theatre",
        "temple",
        "station",
        "school",
        "library",
        "mosque",
        "hotel",
    ):
        return set(keys[:2]).intersection(baseline) <= actual
    return keys[0] in actual or keys[0] not in baseline
