"""FloorLoad-1. Estimate a two-band brief before A proposes the envelope. ENU m."""

import math
from collections import Counter

from .common import fields, require
from .interior_design import SIZES, placements

GUIDE = """你只核对建筑入口至后部的空间需求，不设计外观。仅返回 {"fixed":"","front":[],"rear":[]}。用户已指定外廓、面积、尺寸或必须沿用已有场地时，fixed 逐字摘录该限制，不再估算。其余情况若同一底层明确分前后两区，把原话点名的底层家具分别列入前区 front 或后区 rear。每项为 {"quote":"含实物和数量的原文","kit":"家具键","count":1}。只列明确需求，未指定数量填1，成组桌椅算一组。原话指明在门口或紧靠总入口的物件也属于前区，计入 front 并给对应每项增加 door=true。入口并列物品不能遗漏。普通前区不填 door。不要把房间当家具，不能根据用途猜数量。没有前后分区就都留空。"""


def load(row, text):
    fields(row, "fixed front rear")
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

    def checked(r):
        data = load(r, text)
        if data:
            door[:] = [dict(item) for item in r["front"] if item.get("door")]
        return data

    rows = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(intent=text, kits=list(SIZES)),
        checked,
        alternative=lambda _: None,
    )
    budget = estimate(rows)
    run.entry_reservation = (text, door if budget else [])
    if budget:
        run.log("floor_load", **budget)
    return budget
