"""FloorLoad-3. Estimate room rows and furniture before confirming a shell. ENU m."""

import math
from collections import Counter

from .common import fields, require
from .interior_design import SIZES, placements

GUIDE = """在确认建筑外廓前，分别核对每层分室数量与底层前后区的实物，不设计外观。仅返回 {"fixed":"","front":[],"rear":[],"roomLoad":[]}，四个字段均必填。用户已指定外廓、面积、尺寸或必须沿用已有场地时，fixed 逐字摘录该限制，不再估算。指定层数不是固定尺寸。其余情况若同一底层明确分前后两区，把原话点名的底层家具分别列入前区 front 或后区 rear。每项为 {"quote":"含实物和数量的原文","kit":"家具键","count":1}。只列明确需求，未指定数量填1，成组桌椅算一组。原话指明在门口或紧靠总入口的物件也属于前区，计入 front 并给对应每项增加 door=true。入口并列物品不能遗漏。普通前区不填 door。不要把房间当家具，不能根据用途猜数量。没有前后分区就都留空。"""


ROOM_GUIDE = """ roomLoad 独立于 front、rear。按楼层统计用户逐字指定的具名房间数，先核对 partition 中全部房间。每项 {"level":1,"count":3,"quote":"该层分室要求连续原文"}。
同一房名指多间时按实际间数计。楼梯、走廊、家具、开放活动区、推测房间不计。每个有具名房间的楼层都要报，即使没有家具或前后区。只有未明确具名房间或有固定尺寸时才可为空。
用户仅指定层数不属于固定尺寸。外窗、门和遮阳构造不占室内家具位置。"""


def room_demand(rows, text):
    require(isinstance(rows, list) and len(rows) <= 16, "roomLoad 按楼层提交，最多16层")
    result = {}
    for row in rows:
        fields(row, "level count quote")
        level, n, quote = row["level"], row["count"], row["quote"]
        require(
            type(level) is int
            and 1 <= level <= 16
            and level not in result
            and type(n) is int
            and 1 <= n <= 40
            and isinstance(quote, str)
            and quote.strip()
            and quote in text,
            "各层仅报一次，给出实际房间数和连续原文",
        )
        if n >= 2:
            result[level] = n
    return result


def reserve_rooms(budget, demand):
    if not demand:
        return budget
    peak = max(demand.values())
    # At ground level only one bay fits on either side of the entry.
    columns = max(
        n if n <= 4 else max(4, n - 2 if level == 1 else math.ceil(n / 2))
        for level, n in demand.items()
    )
    width = math.ceil(4.45 + 3.4 * min(columns, 8))
    depth = 14 if peak >= 5 else 10
    hint = dict(budget or {})
    hint.update(
        widthM=max(width, hint.get("widthM", 0)),
        depthM=max(depth, hint.get("depthM", 0)),
        roomsByLevel={str(k): v for k, v in demand.items()},
    )
    return hint


def check_plate(estimate, size):
    """Reject only demonstrably impossible room counts on an unconstrained plate."""
    from .interiors import space
    from .venue_layout import budget

    demand = estimate["roomsByLevel"]
    levels = max(int(k) for k in demand)
    a, b, d, e = space(size, "east", levels)
    for level, n in demand.items():
        if n > (10 if int(level) == 1 else 12):
            continue
        limits = budget(
            (a, b, d, e), int(level), {"technology": "modern"}, 2.8 if n <= 4 else 3.4
        )
        require(
            n <= limits["maxRooms"],
            f"第{level}层扣除交通后净宽{d - a:.2f}米、净深{e - b:.2f}米，无法分出{n}间。核对 floorLoad，单栋建议宽{estimate['widthM']}米、进深{estimate['depthM']}米。保留用户明确的尺寸与房间数。",
        )


def load(row, text):
    fields(row, "fixed front rear" + (" roomLoad" if "roomLoad" in row else ""))
    require(
        isinstance(row["fixed"], str) and row["fixed"] in text, "固定外廓依据须摘录原话"
    )
    if row["fixed"]:
        return None
    result = []
    doorway = Counter()
    for band in ("front", "rear"):
        items = row[band]
        require(isinstance(items, list) and len(items) <= 8, "按前后区分别给出实物清单")
        counts = Counter()
        for item in items:
            require(isinstance(item, dict), "每项实物须为对象")
            fields(item, "quote kit count" + (" door" if "door" in item else ""))
            require(
                isinstance(item["quote"], str)
                and item["quote"].strip()
                and item["quote"] in text
                and isinstance(item["kit"], str)
                and item["kit"] in SIZES
                and type(item["count"]) is int
                and 1 <= item["count"] <= 200,
                "使用原话、有效工具键和正整数数量",
            )
            require(
                type(item.get("door", False)) is bool
                and (not item.get("door") or band == "front"),
                "door 仅用于前区入口物件",
            )
            if item.get("door"):
                doorway[item["kit"]] += item["count"]
            counts[item["kit"]] += item["count"]
        result.append(counts)
    return result + ([doorway] if doorway else []) if all(result) else None


def room(counts, width, depth, front):
    kinds = list(counts)
    trial = dict(
        fixture=kinds[0],
        suite=kinds[1:],
        quantities=list(counts.values()),
        boundsM=(0, 0, width, depth),
        northDoor=front,
        arrangement="perimeter",
    )
    return len(placements(trial, 16)) == sum(counts.values())


def estimate(rows):
    if not rows or any(sum(r.values()) > 16 or len(r) > 4 for r in rows):
        return None
    # Reserve both stair landing and main entrance even before the exact
    # staircase side is chosen. Width of the larger front room is W/2 - 1.6.
    front, rear = rows[:2]
    entry = rows[2] if len(rows) > 2 else {}
    # Main door and stair have separate no-build strips. A wide counter can
    # occupy the unobstructed side, a second kit must fit on the landing side.
    sizes = sorted([SIZES[k] for k, n in entry.items() for _ in range(n)], reverse=True)
    if len(sizes) > 2:
        return None
    reserve = max((d + 0.3 for _, d in sizes), default=0)
    doorway_span = max(
        (2 * (0.7 + 1.55 + i * 3.05 + width) for i, (width, _) in enumerate(sizes)),
        default=0,
    )
    demand = [
        sum((SIZES[k][0] + 0.85) * (SIZES[k][1] + 0.85) * n for k, n in r.items())
        for r in rows
    ]
    span = math.ceil(
        max(
            4.45 + math.sqrt(demand[1] * 1.4),
            2 * (1.6 + math.sqrt(demand[0] * 1.35)),
            11,
            doorway_span,
        )
    )
    for width in range(span, span + 7, 2):
        for depth in range(5, 12):
            if room(front, width / 2 - 1.6, depth, True) and room(
                rear, width - 4.45, depth, False
            ):
                return dict(
                    widthM=width,
                    depthM=math.ceil(3 + 1.8 + 2 * depth + reserve),
                    **(dict(atEntrance=dict(entry)) if entry else {}),
                    front=dict(front),
                    rear=dict(rear),
                )
    return None


def advise(run, propose, text):
    if not (
        getattr(run.model, "room_relations", False)
        and (run.intent or {}).get("partition")
    ):
        return None
    door = []
    demand = {}

    def checked(r):
        require(
            isinstance(r, dict) and "roomLoad" in r,
            "缺少 roomLoad，请逐层核对同层房间总数。无具名房间时交空数组",
        )
        data = load(r, text)
        if not r["fixed"]:
            demand.update(room_demand(r["roomLoad"], text))
        if data:
            door[:] = [dict(item) for item in r["front"] if item.get("door")]
        return data

    rows = propose(
        run,
        "A",
        "propose",
        GUIDE + ROOM_GUIDE,
        dict(intent=text, partition=run.intent["partition"], kits=list(SIZES)),
        checked,
        alternative=lambda _: None,
    )
    budget = reserve_rooms(estimate(rows), demand)
    run.entry_reservation = (text, door if budget else [])
    if budget:
        run.log("floor_load", **budget)
    else:
        run.log("floor_load_skipped", reason="未形成可用容量建议")
    return budget
