"""Scene-level intent, before selecting a generator. No WIR schema changes."""

import re

from .common import Invalid, fields, require

GUIDE = """先分析用户描述，暂不画图或选择预设。只输出以下字段：
{"scope":"object","interior":false,"partition":"","network":"optional","links":[{"from":"起点","to":"终点","mode":"walk"}],"special":"none","quote":"","traits":{}}
每个对象的每个键只能写一次。多条联系在 links 数组里分成多个对象。同一特征有多处证据时，只选一段最有代表性的原文，不重复键。
仅对 district 在 traits 中用逐字原文短语列出明确特征。键 historic 汽车普及前的历史聚落、moat 围绕城防的护城河、court 内院住宅、bends 曲折街巷、activity 主要活动或产业（不限行业）、floating 整座建于海面浮台。例 {"historic":"中世纪","court":"内院式住宅"}。不要推断未提及或否定的特征，没有则空对象。成片街巷与大型水上聚落属于 district，单条步行街上明确列全的几栋楼属于 site。
district 还需分别检查两项可共存的地形条件。若明确要求场地与开阔水域共用岸线，traits.shore 填对应原文（单独一条河、运河、壕沟不算）。若明确要求陆地有坡度或高差，traits.upland 填对应原文。没有要求的键省略。
scope 按任务的实际范围取 object 单体、room 单个室内、site 设施群、district 成片聚落或城市、landscape 纯景观。地名、背景、单体所在位置不扩大任务范围。
要求整栋含内部、指定楼层或门面外观时用 object、interior=true。仅描述屋里陈设、家具、动线或采光的单个开敞空间（包括商用空间和工作室）用 room、interior=true。靠窗、街角位置或入口留空不等于要求建筑外壳。原话未写室内但点名楼内家具、台面器具或分区活动也应 interior=true。
单栋内部若有不同楼层、独立分室、前厅与后勤房间等空间分隔，必须 scope=object、interior=true、special=none，partition 逐字摘录说明分室或楼层的原文（至多160字）。单栋里的多个房间不属于 site。单个开敞房间中的功能区、家具间相邻、遮挡屏风不要求独立房间。其他任务 partition 填空字符串。
若主体是自然地貌、林野、无需设施的公园或耕地，且不要求楼房、道路网、人工构筑物，选 landscape，interior=false，special=none，traits 为空。纯景观无法建造座椅和灯具。若要求带独立街具或树列的小型步行场地、广场、休憩公园或滨水步道，无房屋、山坡、跨河或路网，选 scope=site，special=plaza，interior=false，network=optional，quote 摘录公共场地原文。不得为自然环境强行增建房屋。包含民居或城市街区和大片非建筑用地的混合聚落选 district。河岸不等于开阔海岸，单独一条河不填 shore。
interior 表示还要建造可进入的内部。network 指地面道路需求，取 forbidden 明确禁路、optional 未要求、crossing 跨区线路、streets 需要街巷路网。
由少数独立设施构成、无成片街区的场景按 site 处理。成片开发、规模开放、楼群密集且未逐栋列出跨越端点的地段按 district，即使包含个别重点建筑室内或普通楼间联系。已指定每栋、明确跨越端点或多排逐跨关系的有限设施群按 site。相互连接的密封舱必须明确列 mode=sealed，舱与舱同类相连也要列。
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
    farmInterior="传统乡建作业内部",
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


def decide(row, text, *, district_programs=False):
    fields(
        row,
        "scope interior network links special quote"
        + (" partition" if "partition" in row else "")
        + (" traits" if "traits" in row else "")
        + (" grounds" if "grounds" in row else "")
        + (" exploration" if "exploration" in row else ""),
    )
    traits = row.get("traits", {})
    require(isinstance(traits, dict), "traits 须为对象，没有特征时填空对象")
    for key, value in traits.items():
        require(key in TRAITS, "traits 只可选这些键 " + "、".join(TRAITS))
        require(
            _label(value) and value in text,
            f"traits.{key} 只摘录一段不超过64字的连续原文，不能拼接、概括或加标点。无依据时省略该键",
        )
    scope, network, links = row["scope"], row["network"], row["links"]
    partition = row.get("partition", "")
    require(
        isinstance(partition, str)
        and len(partition) <= 160
        and partition in text
        and (not partition or partition.strip()),
        "partition 必须是 intent 中一段不超过160字的连续原文。只摘一个说明楼层或分室的短语即可，切勿拼接多处、补写房名或更改标点。其余任务留空",
    )
    require(
        not partition
        or (scope == "object" and row["interior"] and row["special"] == "none"),
        "partition 非空时须同时选 scope=object、interior=true、special=none。多栋或无须分室时清空 partition",
    )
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
        special in ("none", "town", "hall", "basic", "habitat", "plaza")
        and isinstance(quote, str)
        and (quote == "" if special == "none" else _label(quote) and quote in text),
        "专用流程必须提供用户原文依据，未明确指定请用 none",
    )
    from .composition.landscape import road_limits

    limits = road_limits(text)
    if limits["ban"]:
        network = "forbidden"
    modes = {r["mode"] for r in links}
    if "grounds" in row:
        from .composition import grounds

        require(
            scope == "site"
            and special == "none"
            and network in ("optional", "forbidden")
            and not modes.intersection({"span", "sealed", "water", "aqueduct", "road"}),
            "公共园地只用于同一平地上的设施群，复杂跨区、街道和单体任务请省略 grounds",
        )
        row = dict(row, grounds=grounds.intent(row["grounds"], text))
    if special == "plaza":
        require(
            scope == "site"
            and not row["interior"]
            and network in ("optional", "forbidden")
            and not modes.intersection({"sealed", "road", "span", "aqueduct"}),
            "plaza 只用于没有建筑、桥与车行路网的小型公共步行场地",
        )
    if special == "habitat":
        require(
            scope in ("site", "district")
            and "sealed" in modes
            and not row["interior"]
            and network in ("optional", "forbidden"),
            "标准舱群仅用于无街网的室外密封设施",
        )
    mixed = (
        district_programs
        and special == "none"
        and not {"floating", "moat"}.intersection(traits)
        and ("historic" not in traits or "farmInterior" in traits)
    )
    urban = (
        scope == "district"
        and (not row["interior"] or mixed)
        and (network != "forbidden" or "floating" in traits)
        and not limits["blocked"]
        and not (
            limits.get("bridgeBan")
            and "floating" not in traits
            and (
                "water" in modes
                or any(
                    k in text.lower()
                    for k in (
                        "河",
                        "江",
                        "溪",
                        "水道",
                        "岸",
                        "river",
                        "canal",
                        "stream",
                    )
                )
            )
        )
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
    cue = row.get("exploration", "")
    require(
        isinstance(cue, str) and len(cue) <= 96 and cue in text,
        "exploration 须摘录明确要求游玩探索或关卡路线的原文",
    )
    if (
        cue.strip()
        and scope in ("site", "district")
        and not row["interior"]
        and special == "none"
        and network != "forbidden"
        and not modes.intersection({"sealed", "enclose", "aqueduct"})
    ):
        route = "gameMap"
    return dict(row, scope=scope, network=network, route=route)


BLOCK_SCOPE = """核对场景规模。仅需沿一条街道或交叉口布置总数明确的少量建筑（2至16座），无须填充周边城区时，返回 {"kind":"frontage","quote":"原文中限定范围与数量的连续引文","count":建筑总数}。只算建筑，不把树、设备、家具、候车棚算作房屋。
城市名称、地貌、车辆、建筑风格不等于要求制作整片城市。若需要多街区或片区填充、古镇聚落、自然用地、跨水构筑物、区域基础设施，或明确的数量只是地标子集，请保留原判，只返回 {"kind":"district"}。"""


def verify_scope(r, text):
    if r.get("kind") == "district":
        return None
    fields(r, "kind quote count")
    require(
        r["kind"] == "frontage"
        and isinstance(r["quote"], str)
        and r["quote"].strip()
        and r["quote"] in text
        and type(r["count"]) is int
        and 2 <= r["count"] <= 16,
        "沿街小场地须有原话依据及可核对的建筑总数",
    )
    return r


def classify(run, text, propose):
    from . import landmark
    from .composition import grounds

    reduced = None
    mixed = getattr(getattr(run, "model", None), "district_programs", False)
    street_context = mixed and landmark.needs_neighborhood(text)

    def check(row):
        nonlocal reduced
        try:
            if (
                street_context
                and isinstance(row, dict)
                and row.get("scope") == "district"
                and row.get("interior") is True
                and row.get("special") == "none"
                and isinstance(row.get("partition"), str)
                and row["partition"] in text
            ):
                # An interior excerpt is valid evidence, but district jobs
                # carry it on the building rather than as a single-site limit.
                row = dict(row, partition="")
            result = decide(row, text, district_programs=mixed)
            if (
                result["route"] == "landscape"
                and re.search(
                    r"(?<!无)(?<!没有)(?<!不要)(?<!不设)(?:长椅|长凳|路灯|座椅|街灯|\bbenches\b|\bstreetlights?\b)",
                    text,
                    re.I,
                )
                and not re.search(
                    r"不要|不设|没有|禁止|无需|避开|不放|\b(?:no|without)\b", text, re.I
                )
            ):
                raise Invalid(
                    "纯景观不能交付点名的座椅或灯具。小型步行场地请用 site 与 plaza，其他设施组合用 site 与 none。"
                )
            return result
        except Invalid:
            # A bad optional quotation should not discard the entire site type
            # and network. Recheck the reduced draft before offering it.
            traits = row.get("traits") if isinstance(row, dict) else None
            if isinstance(traits, dict) and traits:
                valid = {
                    k: v
                    for k, v in traits.items()
                    if k in TRAITS and _label(v) and v in text
                }
                if valid != traits and row.get("special") == "none":
                    candidate = dict(row, traits=valid)
                    try:
                        decide(candidate, text, district_programs=mixed)
                    except Invalid:
                        pass
                    else:
                        reduced = candidate
            raise

    def recovery():
        if reduced:
            scope = decide(reduced, text, district_programs=mixed)["scope"]
            return (
                f"沿用已核对的{SCOPES[scope]}范围和连接方式，略去无法逐字核对的特征，确认后再建造",
                reduced,
            )
        return "按原文重拟通用组合方案，可能缺少街区路网或专用连接，确认后再建造", dict(
            scope="site",
            interior=False,
            network="optional",
            links=[],
            special="none",
            quote="",
        )

    result = propose(
        run,
        "A",
        "propose",
        GUIDE
        + (grounds.INTENT if not street_context else "")
        + " 若整片户外场地或城区明确要求玩家在多个地点间探索、第一人称漫游、沿路线驾驶或作为关卡游玩，增加 exploration 字段并摘录至多96字逐字原文。仅有步道、交通规划、游览气氛、室内动线、游戏美术风格、单个道具或未提出游玩需求的场景不得添加此字段。"
        + (
            " 用户需要大型建筑融入周围街道，必须同时规划街道、入口前场和邻栋。选 district 和 streets，partition 为空，楼内要求保留 interior。建筑仍是一栋，楼层功能不能作为独立建筑。"
            if street_context
            else ""
        )
        + (
            " 成片街区中还要求个别建筑能进入、分室时，保持 scope=district，interior=true，partition 留空，后续独立核对楼内功能。不得因一栋的室内需求舍弃整个街区。若传统聚落内所需内部仅为带廊旅店、马牛分栏饲喂、装卸草料或谷物存放，必须在 traits 中加 farmInterior，逐字摘录实际室内要求。没有这些室内要求不要加此键。"
            if mixed
            else ""
        )
        + (
            " 只描述数栋楼组成的沿街地块或单个街角且不需要背景填充时用 site，network 可选 streets。成片城区、自然用地和有公共中心的聚落仍按原规则。"
            if getattr(getattr(run, "model", None), "street_blocks", False)
            else ""
        ),
        dict(intent=text),
        check,
        recovery_title="A · 需求与连接方式",
        default=recovery,
    )
    if (
        street_context
        and result["special"] == "none"
        and result["network"] != "forbidden"
        and result["scope"] in ("object", "site", "district")
    ):
        candidate = {k: v for k, v in result.items() if k != "route"}
        candidate.update(scope="district", network="streets", partition="")
        checked = decide(candidate, text, district_programs=True)
        if checked["route"] == "urban":
            if result != checked:
                run.log("landmark_street_scope", prior=result["scope"])
            result = checked
    if (
        getattr(getattr(run, "model", None), "street_blocks", False)
        and not street_context
        and result["route"] == "urban"
        and result["special"] == "none"
        and set(result.get("traits", {}))
        <= (
            {"activity", "court", "upland", "bends", "historic"}
            if getattr(run.model, "street_design", False)
            else {"activity", "court", "upland"}
        )
        and not any(
            v["mode"] in ("water", "span", "enclose", "aqueduct")
            for v in result["links"]
        )
    ):
        check_scope = propose(
            run,
            "A",
            "propose",
            BLOCK_SCOPE,
            dict(intent=text, prior=result),
            lambda r: verify_scope(r, text),
            alternative=lambda _: None,
        )
        if check_scope:
            run.log("scope_checked", prior=result, decision=check_scope)
            result = dict(
                result,
                scope="site",
                route="compose",
                traits={},
                frontageCount=check_scope["count"],
            )
    if (
        getattr(run.model, "street_life", False)
        and (
            result["scope"] == "site"
            or (
                getattr(run.model, "street_design", False)
                and result["scope"] == "district"
                and result["network"] == "streets"
                and not any(
                    v["mode"] in ("water", "span", "enclose", "aqueduct", "sealed")
                    for v in result["links"]
                )
            )
        )
        and result["route"] == "compose"
        and not result.get("grounds")
        and (
            result["network"] == "streets"
            or (
                getattr(run.model, "trade_floor", False)
                and result["network"] == "optional"
                and any(link["mode"] in ("road", "walk") for link in result["links"])
            )
        )
        and not result.get("frontageCount")
        and result["special"] == "none"
    ):
        counted = propose(
            run,
            "A",
            "propose",
            BLOCK_SCOPE
            + " 总量与其中分项不能重复相加，未给明确总量也没有列全的场合返回 district。",
            dict(intent=text, prior=result),
            lambda r: verify_scope(r, text),
            alternative=lambda _: None,
        )
        if counted:
            run.log("scope_checked", prior=result, decision=counted)
            result = dict(result, scope="site", frontageCount=counted["count"])
    run.intent = result
    run.log("scene_intent", **result)
    return result["route"]


def describe(intent):
    return {
        **(
            {"园区构想": intent["grounds"]["activity"]} if intent.get("grounds") else {}
        ),
        **({"分室依据": intent["partition"]} if intent.get("partition") else {}),
        **{TRAITS[k] + "依据": v for k, v in intent.get("traits", {}).items()},
        "任务范围": SCOPES[intent["scope"]],
        "道路策略": NETWORKS[intent["network"]],
        "建议联系": "；".join(
            f"{x['from']} → {x['to']}（{MODES[x['mode']]}）" for x in intent["links"]
        )
        or "无",
    }
