"""Select one existing edit scope. Model replies contain no write instructions."""

import re
from collections import defaultdict
from dataclasses import dataclass

from .common import fields, require
from .composition import insertion
from .scene import world

GUIDE = """只从清单定位本次修改的单个已有对象。仅交 {"candidates":[序号],"reason":"简短理由"}。序号取 rows 首列数字，不能提交路径或修改参数。第二列为名称与所属空间，其余为种类或位置。XYZ 是场地的东、北、上，单位米。优先定位直接承载改动的最小对象。改家具的局部材料时选择该家具，改一扇门的颜色选该门。房内增设家具选房间，在已有桌上添物才选桌。整层、整栋调整分别选楼层或建筑本身。指定统一改一组同类对象时才选组。移动甲到乙附近只选甲。单件有歧义时列出2至6个可选序号供人选择。没有匹配项、需要独立修改多个不相干对象、只有“这个”而没有对象提示时返回空数组，不要擅自改整场或换对象。"""


class Unresolved(Exception):
    """No write scope has been granted."""


@dataclass(frozen=True)
class Choice:
    owner: str
    component: str | None
    label: str
    kind: str
    location: str = ""


def choices(scene, words):
    data = scene.data
    by_parent = defaultdict(list)
    matrices = world(data)
    for node in data["objects"]:
        by_parent[node["parentId"]].append(node)
    options = []
    if insertion.eligible(data, words):
        options.append(
            Choice(data["rootId"], None, "室内 · 新增一件独立落地物件", "新增物件")
        )
    for obj in data["objects"]:
        key = obj["id"]
        kind = obj["kind"]
        name = obj["name"][:72]
        if kind == "group":
            kids = by_parent[key]
            if (
                key.startswith("group_")
                and obj["parentId"] == data["rootId"]
                and len(kids) > 1
                and all(c["kind"].startswith("item_") and c["assetRef"] for c in kids)
            ):
                options.append(Choice(key, None, name + f" · {len(kids)} 件", "整组"))
            continue
        geo = obj["geometry"]
        asset = scene.assets.get(obj["assetRef"])
        if not asset:
            continue
        if geo.get("landRegions"):
            for part in asset.mesh.get("components", {}).get("nodes", ()):
                if part["kind"] == "landRegion":
                    options.append(
                        Choice(key, part["id"], part["name"][:72], "地表分区")
                    )
            continue
        if (
            kind in ("floor", "wall")
            and data["settings"].get("generator") != "Compose-1"
        ):
            continue
        x, y, z = matrices[key][:3, 3]
        location = f"{x:.2f}, {y:.2f}, {z:.2f}"
        recipe = geo.get("architecture")
        options.append(
            Choice(key, None, name, "整栋" if recipe else kind[:36], location)
        )
        if not recipe:
            continue
        # Describe editable hierarchy nodes. A subsequent scoped edit can choose
        # individual leaves from its actual component menu.
        tree = asset.mesh.get("components") or {}
        labels = {None: name}
        for node in tree.get("nodes", ()):
            path = node["id"]
            if path in tree["spans"] or path == "retained":
                continue
            parent = labels.get(node.get("parentId"), name)
            label = (
                parent
                if parent.endswith(node["name"][:52])
                else parent + " / " + node["name"][:52]
            )
            labels[path] = label
            token = node["name"].split(maxsplit=1)
            if re.fullmatch(r"level\d+(?:/[^/]+){0,2}", path) or (
                node["kind"]
                in ("door", "window", "roof", "stairs", "facade", "storey", "room")
                and ((token and token[0] in words) or node["kind"] in words)
            ):
                options.append(Choice(key, path, label, node["kind"][:32]))
    if len(options) > 150:

        def score(row):
            atoms = re.findall(r"[\u4e00-\u9fff]{2,}|[a-zA-Z]+|\d+", row.label)
            matches = sum(
                (
                    len(t) ** 2
                    if t in words
                    else sum(t[i : i + 2] in words for i in range(len(t) - 1))
                )
                for t in atoms
            )
            return row.kind == "新增物件", matches, row.kind == "整组"

        options = sorted(options, key=score, reverse=True)[:150]
    return options


def last_row(menu, candidate):
    """Mention only a surviving, unambiguous previous selection as context."""
    if not candidate or not candidate.edit_target:
        return None
    if candidate.value.membership:
        # A copy or a new item is usually the subject of the follow-up.
        # A deleted item cannot be selected through a surviving neighbour.
        indices = [
            i
            for i, row in enumerate(menu, 1)
            if row.owner in candidate.recent
            and not row.component
            and row.kind != "整组"
        ]
        return indices[0] if len(indices) == 1 else None
    return next(
        (
            i
            for i, row in enumerate(menu, 1)
            if row.owner == candidate.edit_target
            and row.component == candidate.component
        ),
        None,
    )


def resolve(run, scene, words, previous=None):
    menu = choices(scene, words)
    if not menu:
        raise Unresolved("当前场景没有可按描述定位的对象，请在层级中选择。")
    rows = [[i, row.label, row.kind, row.location] for i, row in enumerate(menu, 1)]
    guide = GUIDE
    if any(row.kind == "新增物件" for row in menu):
        guide += " 要在室内新添一件独立落地物件时，优先选种类为新增物件的行，即使旁边有现成参照物。明确复制某件同款时，选原件本身。"
    context = dict(intent=words, rows=rows)
    if last := last_row(menu, previous):
        context["lastEditedRow"] = last
        guide += " lastEditedRow 是上一轮修改或新增的对象序号。仅当本句明确接续上次修改（如“再把它的把手换成黄铜”）且部件适用时才参考。指定其他对象、数量或范围时按本句重新定位。"
    answer = run.ask("A", "propose", guide, context)
    fields(answer, "candidates reason")
    selected = answer["candidates"]
    require(
        isinstance(selected, list)
        and len(selected) <= 6
        and all(type(i) is int and 0 < i <= len(menu) for i in selected)
        and len(selected) == len(set(selected))
        and isinstance(answer["reason"], str),
        "定位结果不在当前场景范围内，请在层级中选择对象",
    )
    reason = answer["reason"][:180]
    if not selected:
        raise Unresolved("请补充对象名称或在层级中选中它。" + reason)
    index = selected[0]
    if len(selected) > 1:
        if not run.choose:
            raise Unresolved("有多个匹配对象，请指定位置或名称。")
        choices_by_key = {f"pick{i}": i for i in selected}
        labels = {
            k: menu[i - 1].label
            + (" · " + menu[i - 1].location + " m" if menu[i - 1].location else "")
            + " · "
            + menu[i - 1].owner.rsplit("_", 1)[-1]
            for k, i in choices_by_key.items()
        }
        key = run.alternative(
            "选择要修改的对象",
            reason or "有多个匹配项。坐标依次为东、北、上，单位米。",
            dict(labels, keep="返回补充描述"),
            locating=True,
            matches={
                k: dict(target=menu[i - 1].owner, component=menu[i - 1].component)
                for k, i in choices_by_key.items()
            },
        )
        if key == "keep":
            raise Unresolved("已保留原指令。可以补充方位或点击场景中的物件。")
        index = choices_by_key[key]
    selection = menu[index - 1]
    run.resolved = dict(
        target=selection.owner,
        component=selection.component,
        label=selection.label,
        reason=reason,
        location=selection.location,
    )
    run.log("resolved_edit", **run.resolved)
    return selection
