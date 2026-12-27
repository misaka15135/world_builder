"""StreetBrief-1. Reconcile the uphill direction and assign quoted obligations by lot."""

import re

from wb.common import fields, number, require

VERSION = "StreetBrief-1"
EQUIPMENT = """ 本轮仅处理 thisLot 的室内设备。intent 是整条街的原文。以 building.name 和 detail 识别本户，thisLot.inside 是本户明确指定的室内要求。全街时代、共用条件和本户业态仍适用。不得移用邻店的名称、商品或设备。原文未逐户点名时按本户确认的业态判断适用性，不因未点名就要求改为街中另一家店。不要回传上下文字段。"""


def equipment(row):
    brief = row.get("brief", {})
    return dict(
        id=row["id"],
        operation=brief.get("operation", "other"),
        inside=brief.get("inside", []),
    )


def retain_exterior(row, item):
    """Prioritize a confirmed exterior over incidental variation between shops."""
    from wb.frontage import cloth

    if (fabric := cloth(item)) and row["mode"] != "plain":
        row.update(fabric=fabric, shade="cloth")
    text = item["name"] + " " + item.get("detail", "")
    if re.search(
        r"坡屋(?:顶|面)|坡顶|斜屋顶|pitched roof", text, re.I
    ) and not re.search(
        r"平顶|平屋顶|平屋面|混合|不.{0,6}坡|无坡|flat roof", text, re.I
    ):
        row["pitched"] = True
        if row["roof"] in ("keep", "flat", "parapet"):
            row["roof"] = "crossGable" if row["column"] % 2 else "gable"


GUIDE = """在完成主街朝向与地块分配后，单独核对原话中的纵坡、门外及店内要求。本步只做任务分配，不设计立面或设备。提交 {"riseM":0,"slope":"","lots":{"地块id":{"entry":"none","outside":"","inside":[],"operation":"other","product":"","character":"本户独特的屋面轮廓、材料与院落建议"}}}。
slope 逐字摘录涉及地形起伏、坡路的连续短语，包括作为建筑位置定语的坡地。未提或只要求平面斜向则留空并令 riseM=0。明确坡地须填写非零纵坡高差。沿 axis 正方向终点减起点，向东、向北上坡为正，向东、向北下坡为负。未指定数值按街长给合理米数，限制 -8 至8。
lots 覆盖所有地块。仅当原话要求门外有休息座位或花箱时，entry 选 bench 一张长凳、pair 两张、garden 一张长凳和花箱、planter 花箱，outside 逐字摘录相应短句。两家都要求或未限定单户的共同要求分配给每户。只指定在公共街边的休憩地、小型花园等不属于任何一户入口，不要分给门前。独立设施清单 props 已有的物件禁止重复。其余 entry=none 并令 outside 为空。门廊或单纯院子不算座位。
inside 为本户原话明确要求的室内用途、分室、设备、陈设、活动的连续引文数组。判断指代和共同要求。不要把街具、门前屋外要求、其他楼内需求、建筑物名称、楼层数和推断配套当作本户室内需求。未指定则空数组。inside 只能引用 intent 原话。
operation 按用户原话分别指定 goods 销售或挑选成品、make 制造或手工、service 服务或维修或餐饮，其余为 other。单纯出售商品不要当作生产维修。product 为 goods 店铺正在卖的一种代表性实际商品名，即使原文只给行业名也要选择其中一种明确有形状、材料和尺寸的代表品。只填一个具体物件，禁止照抄行业大类，不能填货架、展柜、包装或行业名。其他可空。character 简述本户外观构思，建议与对面和邻户在屋顶方向、墙面、遮篷或退界上拉开差异，受同一时代和街区风格约束，必须保留原话指定的统一样式。"""


def verify(reply, lots, text):
    fields(reply, "riseM slope lots")
    delta = reply["riseM"]
    slope = reply["slope"]
    require(
        isinstance(slope, str)
        and slope in text
        and len(slope) <= 128
        and number(delta, -8, 8)
        and bool(slope.strip()) == bool(delta),
        "纵坡高差须与坡地原话同时提供，无纵坡时均留空或零",
    )
    rows = reply["lots"]
    require(
        isinstance(rows, dict) and rows.keys() == {lot["id"] for lot in lots},
        "lots 逐一列出分配的地块 id",
    )
    for key, row in rows.items():
        fields(row, "entry outside inside operation product character")
        require(
            row["operation"] in ("goods", "service", "make", "other")
            and isinstance(row["product"], str)
            and len(row["product"]) <= 40
            and (row["operation"] != "goods" or row["product"].strip())
            and isinstance(row["character"], str)
            and len(row["character"]) <= 100,
            "核对经营类型、主货品和外观建议。销售成品须给具体商品名",
        )
        quote, inside = row["outside"], row["inside"]
        require(
            row["entry"] in ("none", "bench", "garden", "pair", "planter")
            and isinstance(quote, str)
            and quote in text
            and len(quote) <= 120
            and bool(quote.strip()) == (row["entry"] != "none"),
            key + " 核对 entry 与 outside，须连续引用原话，不要改写",
        )
        require(
            isinstance(inside, list)
            and len(inside) <= 16
            and all(
                isinstance(q, str) and 0 < len(q.strip()) <= 220 and q in text
                for q in inside
            ),
            key + " inside 逐条引用原话，无法归属或未指定则留空",
        )
    return dict(reply, version=VERSION)


def reconcile(run, street, lines, specs, text, propose):
    lots = [lot for line in lines.values() for lot in line]
    ctx = dict(
        intent=text,
        axis=street["axis"],
        lots=[
            dict(id=l["id"], name=specs[l["key"]]["name"], side=l["side"]) for l in lots
        ],
        props=[o["name"] for o in specs.values() if "building" not in o["features"]],
    )
    brief = propose(
        run,
        "D",
        "propose",
        GUIDE,
        ctx,
        lambda r: verify(r, lots, text),
        alternative=lambda exc: None,
    )
    if not brief:
        run.log("street_brief_unavailable")
        return street
    run.log("street_brief", assignment=brief, priorRiseM=street["riseM"])
    # Do not silently erase a previously requested slope on ambiguous evidence.
    corrected = dict(street, riseM=brief["riseM"] or street["riseM"])
    if brief["slope"]:
        corrected["slopeQuote"] = brief["slope"]
    for l in lots:
        l["brief"] = brief["lots"][l["id"]]
    return corrected
