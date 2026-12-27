"""PartFinish-1. Restrict a finish to named Mesh-1 regions, without changing geometry."""

from . import finish_brief
from .common import canonical, digest, fields, require, uid
from .composition import grain
from .parametric.kit import EDIT_COLORS, surface
from .scene import Scene, table

GUIDE = """ 只修改指定部位材质时，优先单独返回 {"finishes":{"部位名":"材质键"}}。键严格取自 parts，值取自 colors。同一色槽的不同部位可以单独改，不能用 color 或 secondary 代替。保留的部位不列出。只支持选中范围内全部同名部位，不能把针对单件的要求扩大到全组。"""


def menu(rows, assets):
    """Expose only named mesh regions shared by every member of a single family."""
    if len({o["kind"] for o in rows}) != 1:
        return {}
    options = {}
    for obj in rows:
        geo = obj["geometry"]
        if any(
            geo.get(k) for k in ("external", "architecture", "landRegions", "envelope")
        ):
            return {}
        parts = assets[obj["assetRef"]].mesh["parts"]
        labels = {p["name"] for p in parts}
        if not 1 < len(labels) <= 48 or options and options.keys() != labels:
            return {}
        for part in parts:
            default = obj["materialSlots"][part["slot"]]
            color = geo.get("partColors", {}).get(str(part["first"]), default)
            options.setdefault(part["name"], set()).add(color)
    return {key: sorted(values) for key, values in options.items()}


def check(text, answer, options):
    fields(answer, "finishes problem" if "problem" in answer else "finishes")
    require(
        not answer.get("problem", "") and isinstance(answer.get("problem", ""), str),
        "无法独立修改该部位 " + str(answer.get("problem", ""))[:140],
    )
    patch = answer["finishes"]
    require(
        isinstance(patch, dict)
        and patch
        and patch.keys() <= options.keys()
        and all(isinstance(c, str) and c in EDIT_COLORS for c in patch.values()),
        "finishes 仅填写 parts 中的部位名和 colors 中的材质",
    )
    finish_brief.check(text, list(patch.values()))
    changes = {
        k: c
        for k, c in patch.items()
        if [v.removeprefix("boards_") for v in options[k]] != [c]
    }
    if not changes:
        finish_brief.unchanged(text, patch.values())
    require(changes, "所选部位已使用该材质")
    return dict(finishes=changes)


def apply(flow, data, selection, rows, options, patch):
    selected = selection["id"]
    before = {k: "、".join(options[k]) for k in patch}
    summary = f"{selection['name']} · {len(rows)} 件 · " + "、".join(patch)
    require(
        flow.confirm(dict(target=selected, scope=summary, before=before, after=patch)),
        "修改已取消",
    )
    run = flow.run
    targets = {o["id"]: o["assetRef"] for o in rows}
    task = run.delegate(
        None,
        "局部饰面 " + selection["name"],
        list(targets),
        data["settings"]["layoutRef"],
    )
    changed = 0
    receipts = {}
    approved = {}
    for obj in rows:
        old = canonical(obj)
        geo = obj["geometry"]
        colors = geo.setdefault("partColors", {})
        mesh = flow.assets[obj["assetRef"]].mesh
        board_keys = {str(p["first"]) for p in mesh["parts"] if p["name"] == "木地板"}
        painted = "木地板" in patch and grain.set_board(
            data, obj, mesh, board_keys, patch["木地板"]
        )
        for part in mesh["parts"]:
            color = patch.get(part["name"])
            if color is None:
                continue
            key = str(part["first"])
            if painted and key in board_keys:
                colors.pop(key, None)
                changed += 1
                continue
            default = obj["materialSlots"][part["slot"]]
            if color == colors.get(key, default):
                continue
            if color == default:
                colors.pop(key, None)
            else:
                colors[key] = color
            changed += 1
        if not colors:
            geo.pop("partColors")
        updated = canonical(obj)
        receipts[obj["id"]] = digest(updated)
        if old != updated:
            approved[obj["id"]] = receipts[obj["id"]]
    require(changed, "所选部位材质没有变化")
    missing = set(patch.values()) - table(data["materials"]).keys()
    data["materials"].extend(surface(c) for c in sorted(missing))
    flow.component_evidence = dict(
        version="PartFinish-1",
        target=selected,
        finishes=patch,
        instances=len(rows),
        spans=changed,
        geometryUnchanged=True,
    )
    run.deliver(task, task.brief(), receipts, uid())
    return grain.bind(
        Scene(
            data,
            flow.assets,
            group_writes=approved if selection["kind"] == "group" else None,
        )
    ), True
