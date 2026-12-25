"""Doorstep-1. Local metre coordinates, gate at origin, +Y toward the building."""

from math import ceil

from wb.common import require
from wb.scene import trs

VERSION = "Doorstep-1"
GUIDE = """ 同时提交 doorsteps，对象的键仅为本侧实际需要门前设施的地块id。必须落实原话要求的入口外坐歇，不可用店内座位或远处街角替代。若为两户共用的描述且未限定某一户，分别布置。值为 ["bench","left","原话依据"]，依据摘录 intent 中连续原文。bench 一张带靠背长凳，garden 一张长凳和一座花箱，pair 两张长凳，planter 一座花箱。位置 left 或 right 为从外向门看时长凳所在一侧，双凳分列左右。全部需要院界 open、面宽至少6.8米、前退至少2.3米，若有门廊 porch 则前退至少3.8米，其他附体和室外滚筒不可同时占用。禁植不得选 garden 或 planter。不得重复 otherProps 已单列的座椅或花箱。无要求交空对象。"""


ASSIGNED = """ lots 里各地块 brief.entry 由道路和室内要求独立核对，bench 一张带靠背长凳，pair 两张，garden 一张长凳和花箱，planter 单花箱，none 不放。非 none 时该地块须选院界 open、附体 none 且退距至少2.3米，或附体 porch 退距至少3.8米。不得摆室外滚筒。另交 doorsteps 对象，用相应地块 id 为键，值仅 left 或 right，决定长凳设在面对入口的哪一侧。若无要求无需交。门外设施不算店内座位。"""


def assign(reply, lots, text, street):
    """Validate against the actual land reservation before committing E's choice."""
    uses = reply.get("doorsteps", {})
    require(
        isinstance(uses, dict) and uses.keys() <= {l["id"] for l in lots},
        "doorsteps 只能包含本侧地块",
    )
    for lot in lots:
        if "brief" in lot:
            brief = lot["brief"]
            if brief["entry"] == "none":
                continue
            if lot["sizeM"][0] < 6.8:
                lot["deferredDoorstep"] = brief["entry"]
                continue
            hand = uses.get(lot["id"], lot["hand"])
            data = [brief["entry"], hand, brief["outside"]]
        elif lot["id"] not in uses:
            continue
        else:
            data = uses[lot["id"]]
        require(
            isinstance(data, list) and len(data) == 3,
            "门前设施须逐户提交用途、方位和依据",
        )
        use, hand, q = data
        require(
            use in ("bench", "garden", "pair", "planter")
            and hand in ("left", "right")
            and isinstance(q, str)
            and 0 < len(q.strip()) <= 120
            and q in text,
            "核对门前设施与 intent 原话",
        )
        require(
            use not in ("garden", "planter")
            or street.get("planting", "none") != "none"
            or "brief" in lot,
            "未选择植物，不放花箱",
        )
        require(
            lot["sizeM"][0] >= 6.8
            and lot["gate"] == "open"
            and lot["wing"] in ("none", "porch")
            and lot["setbackM"] >= (3.8 if lot["wing"] == "porch" else 2.3)
            and lot["goods"] != "drums",
            lot["id"]
            + " 门前设施需要 open、有门廊前退3.8米、无附体前退2.3米，面宽至少6.8米。核对附体和前退。",
        )
        lot["doorstep"] = dict(version=VERSION, use=use, hand=hand, quote=q)
    return lots


def furnish(mesh, box, row):
    """Paved apron, backed timber seats and low planters outside a clear centre."""
    use = row["doorstep"]["use"]
    side = 1 if row["doorstep"]["hand"] == "right" else -1
    w = row["sizeM"][0]
    span = w / 2 - 0.62
    back = row["setbackM"]
    col = row["color"]
    for sign in (-1, 1):
        # Side courses end before the facade and stay clear of porch plinths.
        d = 1.65 if row["wing"] == "porch" else back - 0.44
        n = ceil(span / 0.68)
        for j in range(n):
            x = sign * (0.84 + (j + 0.5) * span / n)
            for r in range(2):
                box(
                    "stone" if (j + 2 * r) % 5 == 0 else "paving",
                    x,
                    (r + 0.5) * d / 2,
                    0,
                    span / n - 0.015,
                    d / 2 - 0.012,
                    0.052,
                )
        x = sign * min(3.15, 0.84 + span / 2)
        y = 1.09
        if (use == "planter" and sign == side) or (use == "garden" and sign != side):
            box("stone", x, y, 0.052, 1.44, 0.54, 0.10)
            box("clay", x, y, 0.152, 1.52, 0.6, 0.29)
            box("limestone", x, y, 0.442, 1.60, 0.65, 0.085)
            box("walnut", x, y, 0.527, 1.44, 0.51, 0.026)
            for j in range(-2, 3):
                u = x + j * 0.28
                top = 0.84 + 0.046 * ((j + 2) % 3)
                for s in (-1, 1):
                    mesh.ball(
                        ("leaf", "olive", "pine")[j % 3],
                        [u + 0.045 * s, y + s * 0.09, 0.68],
                        [0.17, 0.14, 0.19],
                        n=7,
                        flat=True,
                    )
                    mesh.rod("pine", [u, y, 0.553], [u + s * 0.075, y, top], 0.014, 6)
                    for k in (-1, 1):
                        mesh.ball(
                            "rose" if j % 2 else "honey",
                            [u + s * 0.075, y + 0.043 * k, top],
                            [0.078, 0.064, 0.074],
                            n=6,
                            flat=True,
                        )
        elif use == "pair" or (use != "planter" and sign == side):
            for s in (-1, 1):
                u = x + s * 0.74
                box("iron", u, y, 0.052, 0.112, 0.57, 0.058)
                for v in (-0.19, 0.19):
                    box("iron", u, y + v, 0.11, 0.062, 0.068, 0.27)
                box("iron", u, y, 0.38, 0.08, 0.54, 0.08)
                box("iron", u, y + 0.27, 0.46, 0.061, 0.06, 0.58)
                box("iron", u, y - 0.20, 0.52, 0.048, 0.054, 0.16)
                box(col, u, y - 0.04, 0.68, 0.07, 0.39, 0.05)
            for j in range(5):
                box(
                    "oak" if j != 1 else "walnut",
                    x,
                    y + (j - 2) * 0.095,
                    0.46,
                    1.88,
                    0.086,
                    0.06,
                )
            for j in range(3):
                box(
                    "oak" if j != 1 else col,
                    x,
                    y + 0.21,
                    0.74 + j * 0.103,
                    1.88,
                    0.06,
                    0.089,
                )
                for s in (-1, 1):
                    mesh.rod(
                        "gold",
                        [x + s * 0.74, y + 0.18, 0.78 + j * 0.103],
                        [x + s * 0.74, y + 0.169, 0.78 + j * 0.103],
                        0.016,
                        8,
                    )


def verify(objects, row):
    """An edited or detached forecourt cannot certify the initial seat count."""
    from .courts import court

    spec = row["doorstep"]
    gate = row["gatePose"]
    obj = objects.get(row["courtId"], {})
    built, _ = court(row).pack("court_" + row["id"], "compose")
    matched = obj.get("assetRef") == built.id and obj.get("transform") == trs(
        gate[:3], gate[3]
    )
    if not matched:
        return dict(meshMatched=False)
    use = spec["use"]
    return dict(
        meshMatched=True,
        backedBenches=2 if use == "pair" else int(use != "planter"),
        planters=int(use in ("planter", "garden")),
        hand=spec["hand"],
        quote=spec["quote"],
    )
