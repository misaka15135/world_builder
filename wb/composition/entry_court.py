"""EntryCourt-1. Detached, flat site. Local metres, +Y from gate toward building."""

from math import cos, sin

from wb.common import fields, number, require
from wb.scene import trs

from . import courts
from .block import PALETTE

VERSION = "EntryCourt-1"
GUIDE = """ 对单栋独立建筑，若用户原话明确要求附着在主入口外的门廊、侧翼、庭院或花架，在 zones 同级加 entryCourt。只要求明确入口朝向、入口醒目或室内前厅时不要加 entryCourt，由建筑师设计门套与引导。没有附体要求时省略该键。格式 {"gate":"open","wing":"porch","hand":"right","setbackM":3.8,"color":"oak","quote":"需求引文"}。quote 为 intent 中相关连续原文。gate 选 open 无围栏、wall 院墙、hedge 绿篱、picket 木栅。wing 选 porch 柱廊与顶盖、bay 侧屋、pergola 花架或 none。hand 是从外面看向正门时附体偏左 left 或偏右 right。setbackM 是3至6米的门前净地块进深，color 选 courtPalette。只能依附主立面，后院或其他位置不可改为前院。"""


def eligible(run, p, site, specs):
    if not (
        getattr(run.model, "shop_program", False)
        and p["environment"] == "outdoor"
        and len(specs) == 1
        and not any(p.get("aisle", []))
        and not ("upland" in site or "terrain" in site)
    ):
        return False
    it = next(iter(specs.values()))
    return (
        it["count"] == 1
        and "building" in it["features"]
        and it["size"][0] >= 6.8
        and it["size"][2] >= 3.2
    )


def fit(row, text, plan, specs, poses):
    fields(row, "gate wing hand setbackM color quote")
    require(row["color"] in PALETTE, "color 只可选 " + str(list(PALETTE)))
    require(
        number(row["setbackM"], 3, 6),
        "setbackM 为3至6的米数，场地不足可扩大，不能缩窄门前净空",
    )
    require(
        row["gate"] in ("open", "wall", "hedge", "picket")
        and row["wing"] in ("porch", "pergola", "bay", "none")
        and row["hand"] in ("left", "right"),
        "gate 仅 open、wall、hedge、picket。wing 仅 porch、pergola、bay、none。hand 仅 left、right。没有指定入口外附体时删除 entryCourt",
    )
    q = row["quote"]
    require(
        isinstance(q, str) and 0 < len(q.strip()) <= 96 and q in text,
        "入口附体须有明确的原话依据，否则省略",
    )
    k = next(iter(specs))
    w, d, h = specs[k]["size"]
    x, y, z, yaw = poses[k][0]
    size = list(plan["size"])
    a, b = cos(yaw), sin(yaw)
    reach = d / 2 + row["setbackM"]
    outward = (b, -a)
    tangent = (a, b)
    moved = []
    for i, origin in enumerate((x, y)):
        # Include fence caps at the sides and clearance beyond the far wall.
        t = abs(tangent[i]) * (w / 2 + 0.92)
        ends = [outward[i] * dist for dist in (-d / 2 - 0.2, reach + 0.2)]
        low = t - min(ends)
        high = t + max(ends)
        if plan.get("fixedSite") and size[i] < low + high - 1e-6:
            return None
        if not plan.get("fixedSite"):
            size[i] = max(size[i], low + high)
        moved.append(max(low, min(origin, size[i] - high)))
    pose = [*moved, z, yaw]
    gate = [moved[i] + outward[i] * reach for i in (0, 1)] + [z, yaw]
    court = dict(
        row,
        version=VERSION,
        key=k,
        sizeM=[w, d, h],
        gatePose=gate,
        housePose=pose,
        rearDepthM=0,
        goods="none",
    )
    return court, dict(plan, size=size), {k: [pose]}


def add(world, court):
    key = "entry_court"
    world.define(key, courts.court(court))
    x, y, z, yaw = court["gatePose"]
    return world.put(
        key, [x, y, z], "site", yaw=yaw, kind="forecourt", name="主入口前场"
    )


def verify(value, court):
    mesh, _ = courts.court(court).pack("entry_court", "compose")
    if "housePose" not in court:
        return dict(meshMatched=False)
    building = court["housePose"]
    gate = court["gatePose"]
    if not any(
        o["kind"] == "item_" + court["key"]
        and o["transform"] == trs(building[:3], building[3])
        for o in value.data["objects"]
    ):
        return dict(meshMatched=False)
    for obj in value.data["objects"]:
        if obj["kind"] != "forecourt":
            continue
        pos = obj["transform"]
        if obj["assetRef"] == mesh.id and pos == trs(gate[:3], gate[3]):
            return dict(
                id=obj["id"],
                wing=court["wing"],
                gate=court["gate"],
                setbackM=court["setbackM"],
                meshMatched=True,
            )
    return dict(meshMatched=False)
