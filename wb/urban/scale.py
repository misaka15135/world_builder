"""UrbanScale-1. ENU metres. Envelope budgets for later edits, not floor plans."""

import math

import numpy as np

from wb import venue
from wb.common import AXES, UNITS

VERSION = "UrbanScale-1"
# A compact multistorey floor needs 4.45 m for walls and stairs, then a
# 3.4 m room. Allow for recesses between the lot outline and the built mesh.
HOUSE_M = 8.4
# Fraction of the fixed vernacular mesh occupied by its main room block.
# The remaining extent includes steps, colonnades, domes and roof overhangs.
MAIN_SPAN = {
    "bath": ("公共浴场", 0.93, 0.83, 0.38),
    "mosque": ("清真寺", 0.93, 0.83, 0.38),
    "temple": ("神庙", 0.54, 0.58, 0.592),
    "shop": ("商铺", 0.90, 0.80, 0.60),
    "court": ("住宅", 1, 0.245, 0.94),
}

GUIDE = (
    " 每座建筑都要能在原址继续设计内部。先按实际使用者、设备、前后场和通道确定占地，"
    "再定总高和场地。scaleGuide 是概念设计参考，宽、深、单层层高均为米，"
    "总高另计屋面。紧凑尺度可调换宽深，尊重原文明确尺寸。"
    "未指定时优先取常规尺度，预留入口和通往各房间的路线。"
    "大厅高度不等于层数，不要为了显眼把公共建筑统一拔高。不要输出参考字段。"
)
ZONING = (
    " footprintGuide 是以米计的建筑和动线预留。优先安置完整地块、临街入口和公共前场，"
    "路网避开建筑，普通住宅地块应可容纳至少约8.4米见方的房屋并留巷道。"
    "按实际层高和屋顶余量分配天际线，不可用缩小建筑代替用地调整。"
)
ENVELOPE = (
    " 按 footprintGuide 中的米制动线组织建筑。先给主要活动连续的可用厅跨，"
    "次翼承接辅助功能，入口连向街道，避免把可用进深切碎。"
    "mainBlockM 是扣除屋顶后主跨墙体的紧凑参考宽、深、高。"
    "按主体比例折算实际米数，屋面、钟塔和通高厅不计为普通楼层。预留上层梯廊和设备位置。"
)


def reference(row):
    """Keep dedicated mills, animal pens and open structures on their own sizing rules."""
    if row.get("type") != "building":
        return None
    if use := row.get("use"):
        return venue.brief(MAIN_SPAN[use][0]) if use in MAIN_SPAN else None
    return venue.brief(row["name"])


def budget(row, program=None):
    """Orient the brief to the site. A stated room programme also needs circulation."""
    if "size" not in row:
        return None
    ref = reference(row)
    floors = next(
        (
            b
            for b in (program or {}).get("buildings", [])
            if b["name"] == row["name"] and row["type"] == "building"
        ),
        None,
    )
    if not ref and not floors:
        return None
    w, d, _ = row["size"]
    a, b, pitch = ref["minM"] if ref else [HOUSE_M, HOUSE_M, 2.8]
    x, y, target_pitch = ref["targetM"] if ref else [12, 10, 3.6]
    if (w < d) != (a < b) and w != d and a != b:
        a, b = b, a
        x, y = y, x
    levels = floors["levels"] if floors else 1
    if floors:
        rooms = max(1, math.ceil(len(floors["rooms"]) / levels))
        # Allow two banks and a cross-corridor rather than a row of tiny rooms.
        a = max(a, (4.45 if levels > 1 else 1.4) + 3.4 * min(3, rooms))
        b = max(b, 13.2 if rooms > 3 else HOUSE_M)
    # Retained-1 reserves 14 cm on each side, 18 cm vertically, then
    # Architecture-1 needs 28 cm above the top storey for the inner flat cap.
    height = pitch * levels + 0.46
    block = [a + 0.28, b + 0.28, height]
    target_height = target_pitch * levels + max(1, target_pitch * 0.33)
    if span := MAIN_SPAN.get(row.get("use")):
        _, width_share, depth_share, height_share = span
        a, b = (a + 0.28) / width_share, (b + 0.28) / depth_share
        height /= height_share
        target_height = (target_pitch * levels + 0.46) / height_share
    elif not floors:
        # An exterior-only design still needs to contain a room block after
        # accounting for the roof, wall recesses and the future retained skin.
        a, b = block[0] / 0.9, block[1] / 0.9
        roof = 0.62 if ref["kind"] in {"bath", "temple"} else 0.76
        height /= roof
        target_height = max(height, target_pitch / roof)
    minimum = [math.ceil(v * 100 - 1e-6) / 100 for v in (a, b, height)]
    return dict(
        name=row["name"],
        use=ref["use"] if ref else "指定分室",
        flow=ref["flow"] if ref else "入口连接各室",
        sizeM=row["size"],
        mainBlockM=[round(v, 3) for v in block],
        minEnvelopeM=minimum,
        targetEnvelopeM=[
            max(low, round(v, 2)) for low, v in zip(minimum, (x, y, target_height))
        ],
    )


def below(size, minimum):
    return any(v + 1e-6 < m for v, m in zip(size, minimum))


def reserve(plan, text, program):
    """Prepare a visible proposal before approval. Never grow a placed building."""
    if venue.explicit_size(text):
        return plan
    changed = []
    available = math.prod(plan["size"][:2]) * plan["coverage"]
    room = available / max(1, sum(r["count"] for r in plan["landmarks"]))
    for row in plan["landmarks"]:
        guide = budget(row, program)
        if guide:
            minimum, target = guide["minEnvelopeM"], guide["targetEnvelopeM"]
            # For a small site or repeated buildings prefer the compact version.
            generous = (
                math.prod(target[:2]) <= room
                and "小型" not in text
                and "紧凑" not in text
                and "小型" not in row["name"]
            )
            size = [
                max(old, min(limit, max(low, goal) if generous else low))
                if old < low or (generous and old < goal * 0.8)
                else old
                for old, low, goal, limit in zip(
                    row["size"], minimum, target, plan["size"]
                )
            ]
            row = dict(row, size=size)
        changed.append(row)
    return dict(plan, landmarks=changed)


def report(plan, program):
    guides = [g for row in plan["landmarks"] if (g := budget(row, program))]
    return dict(
        version=VERSION,
        units=UNITS,
        axes=AXES,
        limits="概念设计外廓预留，未验证内部通行与具体分室。以重建时实测尺寸为准",
        buildings=guides,
    )


def compact(size, factor):
    """A scenic setback can reclaim space but cannot enlarge a reserved parcel."""
    return min(size, max(HOUSE_M, size * factor))


def wall_ratio(wing):
    return {
        "dome": 0.62,
        "spire": 0.56,
        "flat": 0.93,
        "vault": 0.58,
        "shell": 0.36,
        "hip": 0.73,
        "windcatcher": 0.54,
    }.get(wing[5], 0.76)


def storeys(recipe, height, pitch):
    """Compute window bands below the roof, independently of the landmark peak."""
    main = max(recipe["wings"], key=lambda wing: wing[2] * wing[3])
    usable = height * wall_ratio(main)
    count = min(round(usable / max(pitch, 2.8)), int(usable / 2.8))
    return max(1, min(4, count))


def wing_issue(row, recipe):
    """One soft correction for a fragmented footprint. Special open spans are exempt."""
    guide = budget(row)
    if not guide or "wings" not in recipe or below(row["size"], guide["minEnvelopeM"]):
        return None
    candidates = []
    for wing in recipe["wings"]:
        body = wing[6] if len(wing) > 6 else "rect"
        if body not in {"rect", "round", "octagon"}:
            continue
        ratio = 0.9 if body == "rect" else 0.66
        size = [
            round(n * s * factor / 100, 2)
            for n, s, factor in zip(
                wing[2:5], row["size"], (ratio, ratio, wall_ratio(wing))
            )
        ]
        candidates.append(size)
    if not candidates:
        return None
    need = guide["mainBlockM"]

    def fit(size):
        return min(v / target for v, target in zip(size, need))

    best = max(candidates, key=fit)
    if fit(best) < 0.76 or best[2] < 3.26:
        return (
            f"主跨可用立方体估计仅 {best} 米，{guide['use']}宜留 {need} 米。"
            "在已确认外廓内加大主跨，减小附翼或屋顶，不计入尖塔与门廊。"
        )


def measure(scene):
    """Use packed mesh spans, not the dimensions of the normalization box."""
    buildings = scene.data["settings"]["parametric"].get("footprintGuide", {})
    refs = {b["name"]: b for b in buildings.get("buildings", [])}
    cache = {}
    tight = []
    measured = []
    small = homes = 0
    for obj in scene.data["objects"]:
        if obj["kind"] not in ("item_tower", "item_landmark"):
            continue
        key = obj["assetRef"]
        if key not in cache:
            xyz = np.asarray(scene.assets[key].mesh["positions"]).reshape(-1, 3)
            cache[key] = np.ptp(xyz, axis=0)
        size = cache[key] * obj["transform"]["scale"]
        if obj["kind"] == "item_tower":
            homes += 1
            small += int(below(size, (7.85, 6.39, 3.08)))
        elif ref := refs.get(obj["name"]):
            if below(size, ref["minEnvelopeM"]):
                tight.append(obj["id"])
            if len(measured) < 12 and not any(
                r["name"] == obj["name"] for r in measured
            ):
                measured.append(dict(name=obj["name"], sizeM=size.round(3).tolist()))
    return dict(
        actual=measured,
        belowCompact=tight,
        ordinary=homes,
        limitedOrdinary=small,
    )
