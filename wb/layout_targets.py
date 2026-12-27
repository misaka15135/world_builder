"""LayoutTargets-1. Read-only first-floor focus references, WIR-C2 local ENU m."""

from . import interior_design, stations, studio
from .common import Invalid, canonical, digest, fields, require
from .room_relations import footprint

VERSION = "LayoutTargets-1"
GUIDE = """ 有 targets 时，layout 或 repair 另交 groupRef，逐字取 targets.eligible 的一个键，room、kit、index 须与该键一致。surface 从该室该类 surfaces 中选择。coverage 和 screen 含受保护实物，仅供观察。targets.protected 逐路径列出不能选为试排对象的原因。不要为试排而改选无关家具。
若没有适合解决原话问题的可改组，可直接交 {"mode":"stop","sourceRef":"抄 targets.sourceRef","quote":"相关连续用户原文","reason":"为何当前可改对象不适用，哪些仍未核实"} 保留原稿。此举不代表验收。若收到 correction，按其独立反馈更正一次或保留，禁止照交原答。"""

ANCHOR_GUIDE = """ 有 targets.anchorReview 时，groups 各项为已交付工位的当前墙锚、名义离墙米数与灯心相对台心偏移（建筑 ENU 米，null 未核实）。Studio-1 限名义离墙 0.20 至 0.35 米，仅为单项约束。灯心随台位生成，距东西墙至少 0.85 米，偏移可能改变。分别核对原话方位与贴墙解释，原话和确认位置不可放松。自拟分组、间距和理由不自行构成硬要求。
可保留，或用上述 refer 格式改填 issue="anchor"、owner=该室的 building，另加 sourceRef=targets.sourceRef、groups=[同室同类待核路径，取自 anchorReview.groups]、question="请上级核对哪条锚定解释或设计关系，保留哪些约束并如何复测"。只请求复核，不得提交动作或授权。保持组内装配、工序、灯具联动、入口至目标的通路及使用面。"""


def anchor_review(targets, rows, boxes, fixed):
    """Expose Studio-1 lock order only for matching as-built station centres."""
    groups = {}
    for room in rows:
        work = room.get("workroom", {})
        record = room.get("stations", {})
        if (
            work.get("version") != studio.VERSION
            or record.get("version") != stations.VERSION
            or record.get("kit") != studio.KIT
            or record.get("pattern") != "custom"
        ):
            continue
        poses = [p for p in record["poses"] if p[0] == studio.KIT]
        walls = [wall for k, wall in room.get("anchors", []) if k == studio.KIT]
        if not walls or len(walls) != len(poses):
            continue
        a, b, d, e = room["boundsM"]
        lights = work.get("lights", [])
        linked = len(lights) == len(poses) and lights == studio.lighting(poses, room)
        for i, (pose, wall) in enumerate(zip(poses, walls), 1):
            path = f"{room['id']}/{studio.KIT}{i}"
            if path not in targets["protected"] or path in fixed:
                continue
            top = boxes.get(path + "/top1")
            if not top or any(
                abs((top[j] + top[j + 3]) / 2 - pose[j + 1]) > 1e-5 for j in (0, 1)
            ):
                continue
            (x, y, u, v), _, _ = footprint(pose)
            gap = dict(west=x - a, east=d - u, south=y - b, north=e - v).get(wall)
            if gap is None:
                continue
            lamp = boxes.get(f"{room['id']}/taskLight{i}/opal1")
            offset = None
            if linked and lamp and lamp[2] > top[5]:
                center = [(lamp[j] + lamp[j + 3]) / 2 for j in (0, 1)]
                if all(abs(center[j] - lights[i - 1][j]) < 1e-5 for j in (0, 1)):
                    offset = [round(center[j] - pose[j + 1], 5) for j in (0, 1)]
            groups[path] = dict(
                wall=wall, nominalGapM=round(gap, 5), lampOffsetM=offset
            )
    if groups:
        targets["anchorReview"] = dict(version="LayoutAnchor-1", groups=groups)


def restriction(room, kind=None):
    """Shared exclusions for choices and their explanations. No semantic matching."""
    if "suite" not in room:
        return "缺少可重排家具组合"
    if room.get("extras"):
        return "有附加固定配置"
    if room.get("placement") != "Interior-2":
        return "布局版本不支持试排"
    for key in ("entrySlots", "lineSlots", "serviceSlots", "compactBench"):
        if key in room:
            return "保留专用布置 " + key
    if room.get("workroom") and not room.get("stations"):
        return "工位配置未提供独立站位"
    if kind is None:
        return ""
    sides = sorted(
        {side for k, side in room.get("anchors", []) if k == kind and side != "any"}
    )
    if sides:
        return "同类方位锚定 " + "、".join(sides)
    if kind in interior_design.line_kinds(room):
        return "同类单排或同墙约束"
    if any(quote and kind in (a, b) for a, _, b, quote in room.get("relations", [])):
        return "存在原话绑定的家具关系"
    if kind not in interior_design.SIZES:
        return "该类无试排尺寸"
    return ""


def source(rows, base):
    # Anchors or placement protections can change without a single changed cell.
    return digest(
        canonical(
            [VERSION, rows, base.subdivision["level1"], base.index.paths, base.cells]
        )
    )[:16]


def catalog(rows, base, offers, surfaces, inventory, fixed):
    token = source(rows, base)
    eligible, protected = {}, {}
    for room in rows:
        rid = room["id"]
        for kit, paths in inventory[rid].items():
            reason = restriction(room, kit)
            count = offers[rid].get(kit, 0)
            expected = [f"{rid}/{kit}{i}" for i in range(1, count + 1)]
            if not reason:
                if not count:
                    reason = "同室同类不足两组"
                elif set(expected) != set(paths):
                    reason = "当稿分组路径与布置不一致"
                elif not surfaces[rid][kit]:
                    reason = "同类没有共同实物使用面"
            for path in paths:
                if reason or path in fixed:
                    protected[path] = reason or "已核验内容的承载组"
                    continue
                ref = digest(canonical([token, path]))[:16]
                eligible[ref] = dict(
                    path=path, room=rid, kit=kit, index=expected.index(path) + 1
                )
    return dict(
        version=VERSION, sourceRef=token, eligible=eligible, protected=protected
    )


def validate(reply, targets, *, require_ref=False):
    """Legacy coordinates can only resolve to an eligible current group."""
    key = reply.get("groupRef")
    room, kit, index = (reply[k] for k in ("room", "kit", "index"))
    eligible = targets["eligible"]
    if "groupRef" in reply:
        require(
            isinstance(key, str) and key in eligible,
            "groupRef 不属于当稿可选组或已过期",
        )
    require(type(index) is int and index > 0, "index 须为从 1 起的当稿实物序号")
    path = f"{room}/{kit}{index}"
    if path in targets["protected"]:
        raise Invalid(f"{path} 不可试排 · " + targets["protected"][path])
    if "groupRef" not in reply:
        require(
            not require_ref, "更正试排对象时须回指 targets.eligible 的当稿 groupRef"
        )
        key = next((k for k, v in eligible.items() if v["path"] == path), None)
    require(key in eligible, "当稿可选组中没有该房间、种类或序号")
    require(
        all(eligible[key][k] == reply[k] for k in ("room", "kit", "index")),
        "groupRef 与所选房间、种类或序号不一致",
    )


def quote_status(reply, text):
    quote = reply.get("quote") if isinstance(reply, dict) else None
    if not isinstance(quote, str) or not quote.strip():
        return "missing"
    return "matched" if quote in text else "notInIntent"


def check_quote(reply, text):
    require(quote_status(reply, text) == "matched", "quote 须逐字摘录用户原文")
    require(len(reply["quote"].strip()) <= 300, "quote 超过 300 字")


def stop(reply, targets, text):
    fields(reply, "mode sourceRef quote reason")
    require(reply["sourceRef"] == targets["sourceRef"], "保留请求的 sourceRef 已过期")
    check_quote(reply, text)
    require(
        isinstance(reply["reason"], str) and 0 < len(reply["reason"].strip()) <= 300,
        "请说明当前可改组不适用的原因",
    )
