"""Scene-level intent, before selecting a generator. No WIR schema changes."""

import re

from .common import fields, require

GUIDE = """先分析用户描述，暂不画图或选择预设。只输出以下字段：
{"scope":"object","interior":false,"network":"optional","links":[{"from":"起点","to":"终点","mode":"walk"}],"special":"none","quote":"","traits":{}}
每个对象的每个键只能写一次。多条联系在 links 数组里分成多个对象。同一特征有多处证据时，只选一段最有代表性的原文，不重复键。
仅对 district 在 traits 中用逐字原文短语列出明确特征。键 historic 汽车普及前的历史聚落、moat 围绕城防的护城河、court 内院住宅、bends 曲折街巷、activity 主要活动或产业（不限行业）、floating 整座建于海面浮台。例 {"historic":"中世纪","court":"内院式住宅"}。不要推断未提及或否定的特征，没有则空对象。步行街巷与水上栈桥也属于 district。
district 还需分别检查两项可共存的地形条件。若明确要求场地与开阔水域共用岸线，traits.shore 填对应原文（单独一条河、运河、壕沟不算）。若明确要求陆地有坡度或高差，traits.upland 填对应原文。没有要求的键省略。
scope 按任务的实际范围取 object 单体、room 单个室内、site 设施群、district 成片聚落或城市、landscape 纯景观。地名、背景、单体所在位置不扩大任务范围。
若主体是自然地貌、林野、无需房屋的公园或耕地，且不要求楼房、道路网、人工构筑物，选 landscape，interior=false，special=none，traits 为空。不得为自然环境强行增建房屋。包含民居或城市街区和大片非建筑用地的混合聚落选 district。河岸不等于开阔海岸，单独一条河不填 shore。
interior 表示还要建造可进入的内部。network 指地面道路需求，取 forbidden 明确禁路、optional 未要求、crossing 跨区线路、streets 需要街巷路网。
由少数独立设施构成、无成片街区的场景按 site 处理。相互连接的密封舱必须明确列 mode=sealed，舱与舱同类相连也要列。
先列出能体现用途和空间结构的起点、终点、关系。links 0至8项，不需要连接可空。mode 选 walk 步行、road 车行、water 水运、sealed 密封连接、span 架空跨越、enclose 围合、adjacent 相邻。
传统城镇明确需要跨区供水的引水渠或渡槽时，用一条 mode=aqueduct 标明取水端和配水端，按实际要求写方向。水运、排水沟、运河和普通水景不属于此类。根据用途合理推断的联系只是设计建议，不可当作用户的强制要求。不要预设公路。
special 仅用户明确要求传统运河城、双层阅览厅、常规研究室或命名资产时分别填 town、hall、basic。只有明确要求相互密封连接的标准舱群外观，且设施可用生活舱、科研舱、穹顶、太阳能板、停机坪、钻采架、储罐和通信塔表达时才填 habitat。明确指定舱体尺寸、方位或其他类型时使用 none。选专用流程须填写对应 special 并用 quote 逐字摘录依据，否则必须为 none 且 quote 为空。临水、贸易、图书馆或古城本身都不足以指定预设。"""

MODES = dict(
    walk="步行",
    road="车行",
    water="水运",
    aqueduct="架空引水渠",
    sealed="密封通道",
    span="跨越",
    enclose="围合",
    adjacent="相邻",
)
NETWORKS = dict(
    forbidden="禁止铺路", optional="按需连接", crossing="跨区线路", streets="街巷路网"
)
SCOPES = dict(
    object="单体",
    room="室内",
    site="设施群",
    district="城镇",
    landscape="自然与开放用地",
)
TRAITS = dict(
    historic="历史街区",
    moat="护城河",
    court="内院住宅",
    bends="曲巷",
    activity="主要活动",
    floating="海上浮台",
    shore="开阔水岸",
    upland="陆地起伏",
)


def _label(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 64


def decide(row, text):
    fields(
        row,
        "scope interior network links special quote"
        + (" traits" if "traits" in row else ""),
    )
    traits = row.get("traits", {})
    require(
        isinstance(traits, dict)
        and all(k in TRAITS and _label(v) and v in text for k, v in traits.items()),
        "特征须使用规定键和用户原文",
    )
    scope, network, links = row["scope"], row["network"], row["links"]
    if scope in ("city", "settlement", "town"):
        scope = "district"
    require(not traits or scope == "district", "仅城镇任务使用 traits")
    require(
        isinstance(scope, str) and scope in SCOPES and type(row["interior"]) is bool,
        "scope 只能是 object、room、site、district 或 landscape，interior 必须是布尔值",
    )
    require(isinstance(network, str) and network in NETWORKS, "道路策略无效")
    require(isinstance(links, list) and len(links) <= 8, "空间联系应为0到8项")
    for link in links:
        fields(link, "from to mode")
        require(
            _label(link["from"])
            and _label(link["to"])
            and isinstance(link["mode"], str)
            and link["mode"] in MODES,
            "请核对空间联系的端点和通行方式",
        )
    channels = [link for link in links if link["mode"] == "aqueduct"]
    require(
        len(channels) <= 1 and all(link["from"] != link["to"] for link in channels),
        "目前只支持一条引水渠，请分别标明取水端和配水端",
    )
    special, quote = row["special"], row["quote"]
    require(
        special in ("none", "town", "hall", "basic", "habitat")
        and isinstance(quote, str)
        and (quote == "" if special == "none" else _label(quote) and quote in text),
        "专用流程必须提供用户原文依据，未明确指定请用 none",
    )
    from .composition.landscape import road_limits

    limits = road_limits(text)
    if limits["ban"]:
        network = "forbidden"
    modes = {r["mode"] for r in links}
    if special == "habitat":
        require(
            scope in ("site", "district")
            and "sealed" in modes
            and not row["interior"]
            and network in ("optional", "forbidden"),
            "标准舱群仅用于无街网的室外密封设施",
        )
    # City generators require a street network and cannot build interiors.
    urban = (
        scope == "district"
        and not row["interior"]
        and (network != "forbidden" or "floating" in traits)
        and not limits["blocked"]
        and "sealed" not in modes
    )
    require(not channels or urban, "架空引水渠需要传统城镇街区流程，无法在此方案中预留")
    if scope == "landscape":
        require(
            not row["interior"]
            and special == "none"
            and network in ("forbidden", "optional")
            and not modes.intersection({"sealed", "road", "span"}),
            "纯景观无需建筑和车行路网",
        )
        route = "landscape"
    elif urban:
        route = "urban"
        if (
            special == "town"
            and not traits
            and not channels
            and re.search(r"运河|canal", quote, re.I)
            and "enclose" not in modes
        ):
            route = "town"
    elif scope == "room" and special in ("hall", "basic"):
        route = special
    else:
        route = "compose"
    return dict(row, scope=scope, network=network, route=route)


def classify(run, text, propose):
    result = propose(
        run,
        "A",
        "propose",
        GUIDE,
        dict(intent=text),
        lambda row: decide(row, text),
        recovery_title="A · 需求与连接方式",
        default=(
            "按原文重拟通用组合方案，可能缺少街区路网或专用连接，确认后再建造",
            dict(
                scope="site",
                interior=False,
                network="optional",
                links=[],
                special="none",
                quote="",
            ),
        ),
    )
    run.intent = result
    run.log("scene_intent", **result)
    return result["route"]


def describe(intent):
    return {
        **{TRAITS[k] + "依据": v for k, v in intent.get("traits", {}).items()},
        "任务范围": SCOPES[intent["scope"]],
        "道路策略": NETWORKS[intent["network"]],
        "建议联系": "；".join(
            f"{x['from']} → {x['to']}（{MODES[x['mode']]}）" for x in intent["links"]
        )
        or "无",
    }
