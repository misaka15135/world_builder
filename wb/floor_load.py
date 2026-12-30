"""FloorLoad-3. Estimate room rows and furniture before confirming a shell. ENU m."""

import math
import re
from collections import Counter

from .common import fields, require
from .interior_design import SIZES, placements

GUIDE = """在确认建筑外廓前，分别核对每层分室数量与底层前后区的实物，不设计外观。仅返回 {"fixed":"","front":[],"rear":[],"roomLoad":[]}，四个字段均必填。用户已指定外廓、面积、尺寸或必须沿用已有场地时，fixed 逐字摘录该限制，不再估算。指定层数不是固定尺寸。其余情况若同一底层明确分前后两区，把原话点名的底层家具分别列入前区 front 或后区 rear。每项为 {"quote":"含实物和数量的原文","kit":"家具键","count":1}。只列明确需求，未指定数量填1，成组桌椅算一组。原话指明在门口或紧靠总入口的物件也属于前区，计入 front 并给对应每项增加 door=true。入口并列物品不能遗漏。普通前区不填 door。不要把房间当家具，不能根据用途猜数量。没有前后分区就都留空。"""


ROOM_GUIDE = """ roomLoad 独立于 front、rear。按楼层统计用户逐字指定的具名房间数，先核对 partition 中全部房间。每项 {"level":1,"count":3,"quote":"该层分室要求连续原文"}。
同一房名指多间时按实际间数计。楼梯、走廊、家具、开放活动区、推测房间不计。每个有具名房间的楼层都要报，即使没有家具或前后区。固定尺寸仍须填写 roomLoad，用于检查冲突，不得擅自扩大固定尺寸。只有未明确具名房间时才可为空。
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


def check_plate(estimate, size, *, levels=1):
    """Check the actual floor plate, including a fixed building or site."""
    from .interiors import space
    from .venue_layout import budget

    demand = estimate["roomsByLevel"]
    levels = max(levels, max(int(k) for k in demand))
    a, b, d, e = space(size, "east", levels)
    for level, n in demand.items():
        limits = budget(
            (a, b, d, e), int(level), {"technology": "modern"}, 2.8 if n <= 4 else 3.4
        )
        require(
            n <= limits["maxRooms"],
            f"第{level}层扣除交通后净宽{d - a:.2f}米、净深{e - b:.2f}米，无法分出{n}间。核对 floorLoad，单栋建议宽{estimate['widthM']}米、进深{estimate['depthM']}米。保留用户明确的尺寸与房间数。",
        )


_NUMBER = r"[0-9一二两三四五六七八九十百零]+"
_PEOPLE = re.compile(
    rf"({_NUMBER})\s*(?:个?座位|人(?!民|工|行|物|口|次|造)|席|个?工位|seats?\b|people\b)",
    re.I,
)


def check_plan(plan, text, estimate=None):
    """Check explicit envelope limits before approval. Do not assign a site-wide
    requirement to a particular building unless there is exactly one.
    """
    from . import architecture, interiors, occupancy

    buildings = [
        item
        for item in plan["items"]
        if "building" in item["features"] and "use" not in item
    ]
    single = len(buildings) == 1 and buildings[0]["count"] == 1
    checks = {}
    for item in buildings:
        name, size = item["name"], item["size"]
        detail = item["detail"]
        request = text if single else detail
        rows = (estimate or {}).get("roomsByLevel", {}) if single else {}
        requested = [
            occupancy.count(n)
            for n in re.findall(
                rf"({_NUMBER})\s*(?:层(?!高)|楼(?!梯)|storeys?\b|floors?\b)",
                request + "。" + detail,
                re.I,
            )
        ]
        floors = max(1, *requested, *map(int, rows)) if requested or rows else 1
        maximum = max(architecture.capacity(size)["maxLevels"].values())
        require(
            floors <= maximum,
            f"{name}共需{floors}层，外廓高{size[2]}米，扣除屋顶后按每层至少2.8米最多建{maximum}层。请修正高度或层数。",
        )
        if rows:
            check_plate(estimate, size, levels=floors)
        loads = []
        for match in _PEOPLE.finditer(request):
            raw = match[1]
            amount = (
                int(raw) if raw.isdecimal() and len(raw) <= 8 else occupancy.count(raw)
            )
            if not amount:
                continue
            # A count tied to a room or level must fit simultaneously on that
            # level. A whole-building total is allowed to span the floors.
            before = request[: match.start()].rsplit("。", 1)[-1]
            on_floor = re.search(
                rf"(?:每层|每间|单层|单间|同层|第{_NUMBER}\s*(?:楼|层)|教室|影厅|报告厅|会议室)[^。；]*$",
                before,
            )
            if re.search(r"(?:合计|总计|全楼|整栋|共计)[^，。；]*$", before):
                on_floor = None
            loads.append((amount, 1 if on_floor else floors, match.group()))
        if not loads:
            continue
        a, b, d, e = interiors.space(size, "east", floors)
        area = max(0, d - a) * max(0, e - b)
        # This is an optimistic upper bound from supported kit footprints.
        # It is not evidence of actual capacity, which requires built seats.
        for amount, usable, quote in loads:
            unit = min(
                math.prod(SIZES[k]) / (1 if "工位" in quote else places)
                for k, places in occupancy.PLACES.items()
                if k in SIZES
            )
            require(
                area * usable + 1e-6 >= unit * amount,
                f"{name}的{quote}与可用面积冲突。{usable}层扣除交通后共{area * usable:.2f}平方米，"
                f"按可用家具最小占地仍需{unit * amount:.2f}平方米。请核对外廓、层数与容量。",
            )
        checks[name + " · 容量预检"] = (
            f"按{floors}层核对，每层可用面积上限{area:.2f} m²。"
            + "、".join(quote for _, _, quote in loads)
            + "尚待实建核实。"
        )
    return checks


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
    fixed = {}

    def checked(r):
        require(
            isinstance(r, dict) and "roomLoad" in r,
            "缺少 roomLoad，请逐层核对同层房间总数。无具名房间时交空数组",
        )
        data = load(r, text)
        (fixed if r["fixed"] else demand).update(room_demand(r["roomLoad"], text))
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
    run.fixed_floor_load = reserve_rooms(None, fixed)
    run.entry_reservation = (text, door if budget else [])
    if budget:
        run.log("floor_load", **budget)
    else:
        run.log("floor_load_skipped", reason="未形成可用容量建议")
    return budget
