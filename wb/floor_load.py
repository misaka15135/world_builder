"""FloorLoad-1. Estimate a two-band brief before A proposes the envelope. ENU m."""

import math
from collections import Counter

from .common import fields, require
from .interior_design import SIZES, placements

GUIDE = """你只核对建筑入口至后部的空间需求，不设计外观。仅返回 {"fixed":"","front":[],"rear":[]}。用户已指定外廓、面积、尺寸或必须沿用已有场地时，fixed 逐字摘录该限制，不再估算。其余情况若同一底层明确分前后两区，把原话点名的底层家具分别列入前区 front 或后区 rear。每项为 {"quote":"含实物和数量的原文","kit":"家具键","count":1}。只列明确需求，未指定数量填1，成组桌椅算一组。不要把房间当家具，不能根据用途猜数量。没有前后分区就都留空。"""


def load(row, text):
    fields(row, "fixed front rear")
    require(
        isinstance(row["fixed"], str) and row["fixed"] in text, "固定外廓依据须摘录原话"
    )
    if row["fixed"]:
        return None
    result = []
    for band in ("front", "rear"):
        items = row[band]
        require(isinstance(items, list) and len(items) <= 8, "按前后区分别给出实物清单")
        counts = Counter()
        for item in items:
            fields(item, "quote kit count")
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
            counts[item["kit"]] += item["count"]
        result.append(counts)
    return result if all(result) else None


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
    front, rear = rows
    demand = [
        sum((SIZES[k][0] + 0.85) * (SIZES[k][1] + 0.85) * n for k, n in r.items())
        for r in rows
    ]
    span = math.ceil(
        max(
            4.45 + math.sqrt(demand[1] * 1.4),
            2 * (1.6 + math.sqrt(demand[0] * 1.35)),
            11,
        )
    )
    for width in range(span, span + 7, 2):
        for depth in range(5, 12):
            if room(front, width / 2 - 1.6, depth, True) and room(
                rear, width - 4.45, depth, False
            ):
                return dict(
                    widthM=width,
                    depthM=math.ceil(3 + 1.8 + 2 * depth),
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
    rows = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(intent=text, kits=list(SIZES)),
        lambda r: load(r, text),
        alternative=lambda _: None,
    )
    budget = estimate(rows)
    if budget:
        run.log("floor_load", **budget)
    return budget
