"""SitePair-1. Joint rectangular reservations in a pedestrian settlement, ENU metres."""

import math

import numpy as np
import shapely as sh

from wb.common import fields, require

GUIDE = """负责空间关系，不设计建筑外观。根据 intent 和 targets，从已确认的独立建筑中找出必须共同工作的一对或多对。仅返回 {"pairs":[{"a":"主体完整名称","b":"配套完整名称","relation":"near","reason":"实际联系"}]}。使用候选原名，每栋至多一对。near 表示工艺或服务上需要紧挨、同在一块地的主体和配套设施，facing 表示两栋需要正面相对、之间必须保留无遮挡视线，a 放在北面朝南，b 放在南面朝北。优先观演与展示关系、生产与动力关系。一般的同区、都沿河或风格相似不构成必须相邻。不要合并原话要求分散、隔河、不同方位的建筑。无明确联系 pairs 为空。"""


def targets(plan):
    return [
        row
        for row in plan["landmarks"]
        if row["type"] == "building"
        and row["count"] == 1
        and not row.get("use") == "keep"
    ]


def check(reply, candidates):
    fields(reply, "pairs")
    available = {r["name"]: r for r in candidates}
    rows = reply["pairs"]
    require(isinstance(rows, list) and len(rows) <= 8, "关系须为数组，最多八对")
    for row in rows:
        fields(row, "a b relation reason")
        for name in (row["a"], row["b"]):
            require(
                isinstance(name, str) and name in available,
                "请从候选中选两栋不同建筑，不得重复使用",
            )
            del available[name]
        require(
            row["relation"] in ("near", "facing")
            and isinstance(row["reason"], str)
            and 0 < len(row["reason"].strip()) <= 120,
            "提供真实空间联系及简短理由",
        )
    return rows


def reserve(pairs, requests, targets, free, lots, water, waterside, centers):
    """Fit two pads plus the separating court in one dry, road-free block."""
    found = {}
    indices = {
        spec["name"]: i for i, (spec, _) in enumerate(requests) if spec["count"] == 1
    }
    for pair in pairs:
        ia, ib = indices[pair["a"]], indices[pair["b"]]
        a, b = requests[ia][0], requests[ib][0]
        aw, ad = a["size"][:2]
        bw, bd = b["size"][:2]
        facing = pair["relation"] == "facing"
        target = np.mean([targets[ia], targets[ib]], axis=0)
        options = []
        sh.prepare(free)
        for gap in [8, 4] if facing else [5, 3]:
            for side in ["south"] if facing else ["east", "west", "north", "south"]:
                along = side in ("east", "west")
                width, depth = (
                    (aw + bw + gap, max(ad, bd))
                    if along
                    else (max(aw, bw), ad + bd + gap)
                )
                dx, dy = width / 2 + 1, depth / 2 + 1
                points = np.vstack((lots, centers(free, dx, dy, *target)))
                if not len(points):
                    continue
                x, y = points.T
                ok = sh.covers(free, sh.box(x - dx, y - dy, x + dx, y + dy))
                if not ok.any():
                    continue
                sign = 1 if side in ("east", "north") else -1
                offset = np.array([sign, 0] if along else [0, sign])
                left = points[ok] - offset * ((bw if along else bd) + gap) / 2
                right = points[ok] + offset * ((aw if along else ad) + gap) / 2
                score = np.linalg.norm(points[ok] - target, axis=1)
                if water is not None and not water.is_empty:
                    for obj, pts in ((a, left), (b, right)):
                        if waterside(obj["name"]):
                            score += 5 * sh.distance(sh.points(pts), water)
                best = score.argmin()
                options.append(
                    (
                        score[best] - gap * 2,
                        left[best],
                        right[best],
                        points[ok][best],
                        dx,
                        dy,
                    )
                )
        if not options:
            continue
        _, left, right, (x, y), dx, dy = min(options, key=lambda row: row[0])
        for idx, spec, (u, v) in ((ia, a, left), (ib, b, right)):
            w, d = spec["size"][:2]
            pad = sh.box(u - w / 2 - 1, v - d / 2 - 1, u + w / 2 + 1, v + d / 2 + 1)
            found[idx] = ((spec, float(u), float(v), 0), pad)
        free = free.difference(sh.box(x - dx - 2, y - dy - 2, x + dx + 2, y + dy + 2))
    return found, free


def evidence(pairs, positions):
    by_name = {spec["name"]: (spec, x, y) for (spec, x, y, _), _ in positions.values()}
    rows = []
    for pair in pairs:
        if pair["a"] not in by_name or pair["b"] not in by_name:
            continue
        a, x, y = by_name[pair["a"]]
        b, u, v = by_name[pair["b"]]
        dx, dy = [
            max(0, abs(offset) - (left + right) / 2)
            for offset, left, right in zip((x - u, y - v), a["size"], b["size"])
        ]
        rows.append(
            dict(
                pair,
                gapM=round(math.hypot(dx, dy), 3),
                centersM=[[x, y], [u, v]],
                yawRad=[0, math.pi if pair["relation"] == "facing" else 0],
            )
        )
    return rows
