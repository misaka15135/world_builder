"""Landmark-1. Brief, usable floor areas and gross massing. Local ENU, m and m²."""

import re
from copy import deepcopy
from math import ceil, sqrt

from . import landmark_section
from .common import require

VERSION = "Landmark-1"
# Concept design ranges. Areas refer to a representative gross plate, not
# the sum of all rooms or a statutory minimum. Per-use targets inform ratios.
_TYPES = (
    (
        "商业综合体",
        r"购物中心|大[型]?商场|商场|商业综合体|百货大楼|百货商店|购物广场|shopping (?:centre|center|mall)|\bmall\b",
        6600,
        4,
        5.4,
        "glass",
    ),
    ("图书馆", r"图书馆|藏书楼|library", 2950, 4, 4.8, "frame"),
    (
        "文化展馆",
        r"博物馆|展览馆|展馆|美术馆|艺术中心|科技馆|museum|gallery",
        5200,
        3,
        6.0,
        "civic",
    ),
    (
        "会议展览中心",
        r"会展|会议中心|展览中心|展销|convention|conference cent",
        6900,
        3,
        6.5,
        "terrace",
    ),
    (
        "演艺建筑",
        r"大剧院|剧院|剧场|歌剧院|音乐厅|影城|theatre|theater",
        3800,
        2,
        6.3,
        "arcade",
    ),
    ("医疗中心", r"医院|医疗中心|hospital|medical cent", 3250, 5, 4.5, "frame"),
    (
        "公共交通建筑",
        r"客运站|火车站|航站楼|车站|枢纽站|railway station|terminal",
        5700,
        2,
        6.2,
        "glass",
    ),
    ("教育建筑", r"学校|教学楼|学院|中学|大学|school|college", 2000, 4, 4.1, "brick"),
    (
        "研发办公",
        r"研发中心|科研中心|实验楼|办公楼|办公大厦|写字楼|office|research cent",
        2400,
        5,
        4.3,
        "frame",
    ),
    (
        "住宿建筑",
        r"酒店|宾馆|旅馆|宿舍|饭店大楼|hotel|dormitory",
        2000,
        5,
        3.8,
        "terrace",
    ),
    (
        "产业建筑",
        r"工厂|厂房|制造中心|仓库|物流中心|warehouse|factory",
        4100,
        2,
        5.5,
        "brick",
    ),
)
# Every activity can be reused independently on any floor of any building.
_ACTIVITIES = (
    (
        "精品零售",
        r"奢侈品|精品店|精品零售|珠宝|首饰|腕表|luxury|boutique",
        740,
        "boutiqueDisplay",
    ),
    (
        "自选购物",
        r"超市|超商|自选购物|生鲜|食品卖场|supermarket|grocery",
        2350,
        "retailAisle",
    ),
    (
        "服饰陈列",
        r"服装|时装|服饰|成衣|潮牌|时尚|clothing|fashion",
        1100,
        "garmentRail",
    ),
    ("电影放映", r"电影院?|影城|放映|影厅|cinema|movie", 1080, "cinemaScreen"),
    (
        "台球运动",
        r"台球[厅室馆]?|桌球[厅室馆]?|斯诺克|撞球|billiards?|snooker",
        640,
        "billiardTable",
    ),
    (
        "餐饮",
        r"餐饮|餐厅|美食|饭馆|餐馆|餐区|餐食|食堂|用餐|restaurant|food court|dining",
        1250,
        "boothDining",
    ),
    ("饮品轻食", r"咖啡|饮品|茶座|甜品|café|cafe|coffee", 320, "coffeeBar"),
    ("阅读", r"阅览|阅读|自习|学习|reading|study", 680, "reading"),
    ("图书借阅", r"图书|藏书|书库|书店|借阅|books?", 940, "archive"),
    (
        "报告演出",
        r"报告厅|阶梯教室|剧场|剧院|演出|演艺|音乐厅|礼堂|表演|auditorium|theat(?:er|re)",
        1100,
        "proscenium",
    ),
    (
        "展陈",
        r"展厅|展览|展馆|常设展|特展|陈列|展陈|美术|文物|藏品|展区|艺术品|exhibit|gallery",
        1180,
        "displayCase",
    ),
    ("教学", r"教室|上课|授课|培训|教学|classroom", 180, "chalkboard"),
    ("检验实验", r"实验|研发|化验|研究室|labora", 385, "lab"),
    ("医疗诊察", r"门诊|诊疗|诊室|检查室|问诊|诊察|clinic", 250, "examBed"),
    ("候等", r"候车|候机|候诊|等候|候乘|waiting", 580, "waitingBench"),
    ("票务", r"购票|售票|票务|ticket", 210, "ticketBooth"),
    (
        "接待",
        r"接待|登记|服务台|办证|借还|大堂|门厅|咨询|reception|lobby",
        300,
        "reception",
    ),
    ("会议", r"会议|会谈|研讨|会客|conference|meeting", 330, "meeting"),
    ("办公", r"办公|行政|工作区|office", 500, "desk"),
    ("住宿", r"住宿|客房|病房|寝室|宿舍|guest room|bedroom", 180, "bed"),
    ("制作", r"工坊|制作|维修|工作坊|生产|手作|创客|workshop", 480, "workbench"),
    (
        "仓储",
        r"仓储|后仓|储藏|仓库|库存|物流|库房|storage|warehouse",
        1020,
        "storageRack",
    ),
    ("健身", r"健身|训练|gym|fitness", 690, "fitness"),
    ("休息", r"休息|休闲|休憩|交流|lounge", 245, "lounge"),
    ("盥洗", r"卫生间|洗手间|盥洗|厕所|restroom|washroom", 75, "washroom"),
)
_LARGE = re.compile(
    r"大型|超大|巨型|[市区]级|旗舰|地标(?:性)?|综合体|巨[大构]|large[- ]?(?:scale)?\b|landmark|flagship",
    re.I,
)
_FLOOR = re.compile(
    r"(?:第\s*)?([0-9]{1,2}|十[一二三四五六]?|[一二两三四五六七八九首底])\s*(?:楼(?!梯|层|房|栋)|层(?!高|楼|数)|[fF](?![a-zA-Z]))"
)
_LABELS = {
    "首": 1,
    "底": 1,
    "两": 2,
    **{c: i for i, c in enumerate("零一二三四五六七八九十")},
    **{"十" + c: 10 + i for i, c in enumerate("零一二三四五六", 0)},
}
_NO_INTERIOR = re.compile(
    r"仅(?:需|做|生成)?外(?:部|观)|只(?:做|要|建|生成|需要|设计)?(?:建筑)?外(?:部|观|壳)|(?:不(?:用|要|做|建|需|含)|无需|暂不)(?:生成|做|设计|建造|展开)?(?:内部|室内)|exterior only",
    re.I,
)
FACADES = ("glass", "terrace", "civic", "brick", "frame", "arcade")


def _family(text):
    # A use mentioned on a later floor (e.g. a hotel in a station) should
    # not reclassify the host. Prefer a name next to the scale cue.
    matches = []
    for row in _TYPES:
        for m in re.finditer(row[1], text, re.I):
            near = _LARGE.search(text[max(0, m.start() - 6) : m.start() + 2])
            matches.append((not near, m.start(), row))
    return min(matches)[2] if matches else None


def activities(text):
    found = []
    for label, pattern, area, kit in _ACTIVITIES:
        for m in re.finditer(pattern, text, re.I):
            if re.search(
                r"(?:不要|取消|不设|去掉|移除|不含|不需要|无须|禁止|没有|不用|不做)(?:设置|布置|建造)?$",
                text[: m.start()],
            ):
                continue
            found.append((m.start(), dict(name=m[0], use=label, areaM2=area, kit=kit)))
            break
    return [item for _, item in sorted(found, key=lambda x: x[0])]


def _schedule(text):
    tokens = list(_FLOOR.finditer(text))
    assigned, total = {}, 0
    for i, m in enumerate(tokens):
        num = int(m[1]) if m[1].isdigit() else _LABELS[m[1]]
        if not 1 <= num <= 16 or (m.start() and text[m.start() - 1].isdigit()):
            continue
        total = max(total, num)
        section = text[m.end() : tokens[i + 1].start() if i + 1 < len(tokens) else None]
        # A floor count introducing a building is not a use on its top floor.
        if re.search(
            r"共|总[计共]|合计|高|建成|设计成|一[座栋个]|有|分为",
            text[max(0, m.start() - 2) : m.start()],
        ) and not re.match(r"\s*(?:为|是|设|做|有|用作|用于)", section):
            continue
        if re.match(
            r"\s*的?(?:大型|现代|地标|建筑|商场|购物中心|博物馆|图书馆|酒店|办公楼|综合体|高[，。]|楼房)",
            section,
        ):
            continue
        section = re.split(
            r"[。；;\n]|[，,](?:外(?:立面|观)|周边|临街|周围|要求|要融入|街道|附近|同时|整体|建筑|广场|四周|入口朝|并在|屋顶|立面|与周边|占地|长\d|高\d)",
            section,
        )[0]
        section = re.split(
            r"等[，,]|[，,](?:其余|其他|大小|他的|它的|需要|保留|门口|采用|要有)",
            section,
        )[0]
        section = re.sub(
            r"^[ \t:：，,、的]*(?:(?:安排|设置|布置|规划|主要|作为|用作|用于|设计为|设计成|有|是|为|做|设|放置|放)\s*)+",
            "",
            section,
        ).strip("，、, ：:等。")
        if (
            not section
            or section in ("建筑", "内部", "内部结构", "高", "外观", "楼", "层")
            or re.match(r"^\d+[.米m]", section)
        ):
            continue
        if len(section) > 64 and not activities(section):
            continue
        assigned[num] = section[:64]
    return total, assigned


def _footprint(text):
    for m in re.finditer(
        r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:米|m)?\s*[x×*乘]\s*(\d+(?:\.\d+)?)\s*(?:米|m)?(?:\s*[x×*乘]\s*(\d+(?:\.\d+)?)\s*(?:米|m)?)?",
        text,
        re.I,
    ):
        before = text[max(0, m.start() - 14) : m.start()]
        after = text[m.end() : m.end() + 10]
        if re.search(
            r"(?:地块|城市|城镇|场地|街区|街道|区域|小镇|用地|场景|广场|site|district)(?:面积|为|宽|长|约|尺度|尺寸|大小|是|\s)*$",
            before,
            re.I,
        ) or re.match(
            r"(?:的)?(?:城市|城镇|场地|街区|地块|小镇|区域|用地|场景|广场|街道)", after
        ):
            continue
        if re.match(
            r"的?(?:房间|展柜|桌|入口|大门|窗|卧室|教室|餐桌|车位|屏幕|货架|泳池|展台|水池)",
            after,
        ):
            continue
        if not min(float(m[1]), float(m[2])) >= 4:
            continue
        return [float(x) if x else None for x in m.groups()]
    w = re.search(
        r"(?:面宽|宽|长)\s*(\d+(?:\.\d+)?)\s*(?:米|m)[，,、 ]*(?:进深|深|宽)\s*(\d+(?:\.\d+)?)\s*(?:米|m)",
        text,
    )
    if w and not re.search(
        r"街区|地块|场地|道路|街道|城市", text[max(0, w.start() - 8) : w.start()]
    ):
        return [float(w[1]), float(w[2]), None]
    return None


def _mass(program):
    rows = program["floors"]
    for row in rows:
        row["areaM2"] = round(sum(a["areaM2"] for a in row["activities"]), 1)
    demand = max((f["areaM2"] for f in rows), default=0)
    # Allow for enclosure, visitor circulation, shared access and service space.
    plate = (
        program["plateM2"]
        if program.get("specifiedArea")
        else max(program["plateM2"], demand / 0.67)
    )
    aspect = program["aspect"]
    w = 2 * ceil(sqrt(plate * aspect) / 2)
    d = 2 * ceil(plate / w / 2)
    if program.get("specifiedArea"):
        # Keep area to centimetre precision even when the designer changes
        # aspect. A derived footprint is distinct from a fixed site boundary.
        w = round(sqrt(plate * aspect), 2)
        d = round(plate / w, 2)
        if not program.get("fixedFootprint"):
            program["explicitM"] = [w, d, None]
    pitch = max(
        program["pitchM"],
        5.5
        if any(
            a["kit"] in ("cinemaScreen", "proscenium")
            for r in rows
            for a in r["activities"]
        )
        else 0,
    )
    h = round(pitch * len(rows) + 0.28, 3)
    program["levels"] = len(rows)
    program["pitchM"] = pitch
    program["sizeM"] = [
        x or y for x, y in zip(program.get("explicitM", [None] * 3), [w, d, h])
    ]
    program["grossM2"] = round(program["sizeM"][0] * program["sizeM"][1] * len(rows), 2)
    return program


def brief(text, name="", detail=""):
    """Infer a scalable programme only with a scale cue or a multilevel schedule."""
    if not isinstance(text, str) or re.search(
        r"微缩|袖珍|迷你|模型比例|miniature|dollhouse", text, re.I
    ):
        return None
    total, assigned = _schedule(text)
    family = _family(name) or _family(text)
    if not (
        _LARGE.search(text)
        or len(assigned) >= 2
        and family
        and family[0] not in ("住宿建筑", "教育建筑", "研发办公")
        or family
        and family[0] == "商业综合体"
        and (total >= 3 or "购物中心" in text)
    ):
        return None
    if not _LARGE.search(text) and re.search(
        r"小型|小楼|紧凑|迷你|小商场|小店|小馆", text
    ):
        return None
    if not (
        family
        or assigned
        or re.search(
            r"大楼|场馆|场所|建筑|地标|中心|大厦|馆|商厦|综合楼|建筑物|[宫堂院楼厂]|building|complex|hall",
            name + " " + text,
            re.I,
        )
    ):
        return None
    if (
        not family
        and not assigned
        and re.search(r"大型(?:城|小镇|街区|社区|住宅区|聚落|工业区|景观|场景)", text)
    ):
        return None
    use, _, plate, n, pitch, facade = family or (
        name or "公共建筑",
        "",
        2450,
        3,
        4.8,
        "civic",
    )
    if not _LARGE.search(text):
        plate = min(plate, 2000) if use == "商业综合体" else min(plate, 750)
    if re.search(r"超大|巨型|超大型", text):
        plate *= 1.65
    if re.search(r"红砖|砖墙|砖石|工业风", text):
        facade = "brick"
    elif re.search(r"玻璃|通透|幕墙", text):
        facade = "glass"
    elif re.search(r"退台|层叠|阶梯式|花园露台", text):
        facade = "terrace"
    elif re.search(r"拱廊|柱廊|券廊|骑楼", text):
        facade = "arcade"
    elif re.search(r"格栅|竖梃|框架", text):
        facade = "frame"
    levels = total or n
    area = re.search(
        r"(?:总建筑面积|总楼面面积|总面积|占地(?:面积)?|每层(?:建筑)?面积)(?:约|为|是|达|[:： ])*\s*([\d.]+)\s*(万?)\s*(?:平米|平方米|㎡|m²|m2)",
        text,
        re.I,
    )
    specified = False
    if (
        area
        and re.fullmatch(r"\d+(?:\.\d+)?", area[1])
        and not re.search(
            r"(?:场地|地块|街区|城市|用地|广场|园区)(?:的)?$", text[: area.start()]
        )
    ):
        value = float(area[1]) * (10000 if area[2] else 1)
        if 100 <= value <= 1000000:
            plate = value / levels if area[0].startswith("总") else value
            specified = True
    floors = []
    for i in range(1, levels + 1):
        quote = assigned.get(i)
        rows = activities(quote or "")
        floors.append(
            dict(
                level=i,
                name=quote[:32] if quote else "",
                activities=rows,
                **({"quote": quote} if quote else {}),
            )
        )
    result = dict(
        version=VERSION,
        use=use,
        plateM2=round(plate, 2),
        aspect=1.32,
        pitchM=pitch,
        facade=facade,
        interior=not _NO_INTERIOR.search(text)
        and bool(
            assigned
            or re.search(
                r"内部|室内|分室|内饰|内外|每层|楼层布局|中庭|扶梯|滚梯|挑空大厅|atrium|escalator|interior",
                text,
                re.I,
            )
        ),
        floors=floors,
    )
    if explicit := _footprint(text):
        result["explicitM"] = explicit
        result["fixedFootprint"] = True
    if specified:
        result["specifiedArea"] = True
    result["section"] = landmark_section.choice(text, result)
    return _mass(result)


def needs_neighborhood(text):
    """Require the street context only when the brief calls for its geometry."""
    return bool(
        re.search(
            r"周围街|周边街|街道区域|周边建筑|周围建筑|周边道路|周边街景|街区(?:里|中|内|规划|建|设计)|融入.{0,9}(?:街|道路)|街道.{0,5}(?:连接|衔接|融合)|(?:衔接|连通|连接).{0,6}街道|surrounding streets|neighbou?rhood|city block",
            text,
            re.I,
        )
        and not re.search(
            r"只(?:需|做|建|要|画)(?:一栋|建筑|主体|单体)|(?:不需要|不要|无需|不做|不建|不含|禁止).{0,6}(?:邻栋|街|道路|周边|背景|路网)|仅单体|standalone|no streets",
            text,
            re.I,
        )
        and brief(text)
    )


def revise(stored, text, name):
    """Carry the accepted brief through later edits without shrinking the building."""
    if not stored:
        return brief(text, name)
    if re.search(r"改成|改作|改为|转为|改建为", text) and not _FLOOR.search(text):
        if target := _family(text):
            if target[0] != stored["use"]:
                return brief("大型" + text) or stored
    _, assigned = _schedule(text)
    if not assigned:
        return stored
    update = deepcopy(stored)
    for row in update["floors"]:
        if quote := assigned.get(row["level"]):
            uses = activities(quote)
            if not uses and not re.search(r"改成|改作|改为|转为|用作", quote):
                continue
            row.update(
                name=quote[:32],
                quote=quote,
                activities=uses,
                areaM2=round(sum(a["areaM2"] for a in uses), 1),
            )
    return update


def select(text, names, program=None):
    """Bind one instruction to its owner. Never broadcast it to every backdrop."""
    request = program or brief(text)
    if not request or not names:
        return {}
    candidates = []
    for j, name in enumerate(names):
        if not isinstance(name, str) or not name:
            continue
        family = _family(name)
        if family and family[0] != request["use"]:
            continue
        if (
            not family
            and re.search(
                r"民居|住宅|背景|公寓|民宅|配套|街边|沿街小|小店|绿地|公园|广场|道路",
                name,
            )
            and not _LARGE.search(name)
        ):
            continue
        score = 4 if family and family[0] == request["use"] else 0
        if name in text:
            score += 2
        if _LARGE.search(name):
            score += 1
        if score:
            candidates.append((score, -j))
    if not candidates:
        if (
            len(names) != 1
            or _family(names[0] or "")
            and _family(text)
            or re.search(
                r"民居|住宅|公寓|背景|绿地|公园|道路|配套|小店", names[0] or ""
            )
        ):
            return {}
        return {0: deepcopy(request)}
    index = -max(candidates)[1]
    return {index: deepcopy(request)}


def advise(run, propose, text):
    """Give A a way to plan functions outside the local vocabulary before allotment."""
    request = brief(text)
    if not request or not getattr(run.model, "landmark_design", False):
        return request
    from .common import number
    from .interiors import KITS

    def check(answer):
        result = deepcopy(request)
        rows = answer.get("floors") if isinstance(answer, dict) else None
        require(
            isinstance(rows, list) and len(rows) == result["levels"],
            "按顺序提交每层，不要拆分或增加层数",
        )
        for floor, design in zip(result["floors"], rows, strict=True):
            require(
                isinstance(design, dict)
                and isinstance(design.get("name"), str)
                and 1 <= len(design["name"].strip()) <= 32,
                "每层需有具体活动名称",
            )
            zones = design.get("zones")
            require(
                isinstance(zones, list) and 1 <= len(zones) <= 6,
                "每层提交 1 至 6 组主要活动",
            )
            if not floor.get("quote"):
                floor["name"] = design["name"]
            acts = floor["activities"]
            for z in zones:
                require(
                    isinstance(z, dict)
                    and isinstance(z.get("name"), str)
                    and 1 <= len(z["name"].strip()) <= 24
                    and number(z.get("areaM2"), 20, 25000)
                    and isinstance(z.get("kit"), str)
                    and z["kit"] in KITS
                    and z["kit"] != "empty",
                    "分区须有名称、20至25000平方米使用面积、有效设施",
                )
                match = next(
                    (a for a in acts if a["kit"] == z["kit"] or a["name"] in z["name"]),
                    None,
                )
                if match:
                    match["areaM2"] = round(z["areaM2"], 1)
                    # The kit identifies the action, not the full room name.
                    # Preserve audience and qualifiers copied from this floor.
                    if (
                        z["name"] in floor.get("quote", "")
                        and match["name"] in z["name"]
                    ):
                        match["name"] = z["name"]
                elif not floor.get("quote") or z["name"] in floor["quote"] or not acts:
                    acts.append(
                        dict(
                            kit=z["kit"],
                            name=z["name"],
                            use=z["name"],
                            areaM2=round(z["areaM2"], 1),
                        )
                    )
        if answer.get("facade") in FACADES and not re.search(
            r"砖|玻璃|幕墙|通透|退台|拱廊|格栅|柱廊", text
        ):
            result["facade"] = answer["facade"]
        if number(answer.get("aspect"), 1, 2.4):
            result["aspect"] = round(answer["aspect"], 2)
        result["section"] = landmark_section.choice(text, result, answer)
        _mass(result)
        landmark_section.allocate(result)
        return result

    program = propose(
        run,
        "A",
        "propose",
        '在街区选址前先做建筑使用与面积策划。按使用者、服务规模、场地和时代考虑实际空间组织。返回 {"aspect":1.35,"facade":"glass","floors":[{"name":"功能标题","zones":[{"name":"原话用途","areaM2":600,"kit":"reading"}]}]}。'
        "按顺序每层一项，每层1至6个主活动，areaM2 是净使用面积，不含建筑公摊。保留原话用途与层数，不为凑数添加活动。同层店铺可按用途合组。结合进深与邻街方向选择宽深比1至2.4。选择最贴合活动的实际设施键，超出能力时用最近的可用工具并在后续明确差距。外观选 glass 通透、frame 格栅、civic 公共柱列、brick 砖墙、arcade 廊道或 terrace 退台。勿照搬示例。"
        + landmark_section.SECTION_GUIDE,
        dict(intent=text, landmark=request, tools=KITS),
        check,
        alternative=lambda _: request,
    )
    run.log(
        "landmark_program",
        use=program["use"],
        sizeM=program["sizeM"],
        levels=program["levels"],
        grossM2=program["grossM2"],
        section=program["section"],
    )
    return program


def scope_text(value, intent, section=None):
    """Keep unbuildable features out of a generated confirmation."""
    if not isinstance(value, str):
        return value
    # Preserve explicit exclusions in the confirmation. Replacing the noun
    # in "不设自动扶梯" would turn it into an exclusion of ordinary stairs.
    noun = (
        r"(?:自动扶梯|扶梯|滚梯|(?:客用|货运|观光|直达|垂直)?(?:电梯|升降梯)|中庭|天井)"
    )
    negative = re.compile(
        landmark_section.NO_CORE + noun + r"(?:[、和与或及]" + noun + r")*"
    )
    if negative.search(value):
        chunks = []
        last = 0
        for match in negative.finditer(value):
            chunks.extend(
                [scope_text(value[last : match.start()], intent, section), match[0]]
            )
            last = match.end()
        chunks.append(scope_text(value[last:], intent, section))
        return "".join(chunks)
    route = (section or {}).get("circulation")
    if not route and re.search(r"中庭|扶梯|滚梯|atrium|escalator", intent, re.I):
        route = ((brief(intent) or {}).get("section") or {}).get("circulation")
    if route in ("atrium", "escalators"):
        value = re.sub(
            r"(?:客用|货运|观光|直达|垂直)?(?:电梯|升降梯)", "直跑楼梯", value
        )
        if route == "atrium":
            value = re.sub(r"自动扶梯|扶梯|滚梯", "直跑楼梯", value)
        return value
    unsupported = r"自动扶梯|扶梯|电梯|升降梯|贯通中庭|挑空中庭|中庭|连通天井"
    if not re.search(unsupported, value):
        return value
    value = re.sub(
        r"(?:自动扶梯|扶梯|电梯|升降梯)(?:[、和与或及](?:自动扶梯|扶梯|电梯|升降梯))*",
        "直梯",
        value,
    )
    value = re.sub(r"贯通中庭|挑空中庭|中庭|连通天井", "公共通廊", value)
    value = re.sub(r"(楼梯|直梯)(?:[、和与或及](?:楼梯|直梯))+", "直梯", value)
    if re.search(unsupported, intent):
        value += "。本方案采用直跑楼梯和公共通廊，不模拟电梯运行。"
    return value


def owners(plan, text, program=None):
    items = [
        i
        for i in plan.get("items", [])
        if isinstance(i, dict)
        and i.get("features") == {"building": 1}
        and i.get("count", 1) == 1
        and "use" not in i
    ]
    selected = select(text, [i.get("name", "") for i in items], program)
    return {
        items[n]["id"]: b
        for n, b in selected.items()
        if isinstance(items[n].get("id"), str)
    }


def reserve(plan, text, program=None):
    if plan.get("environment") != "outdoor":
        return []
    selected = owners(plan, text, program)
    changes = []
    for it in plan.get("items", []):
        if not isinstance(it.get("id"), str) or not (p := selected.get(it["id"])):
            continue
        old = it.get("size")
        if (
            not isinstance(old, list)
            or len(old) != 3
            or not all(type(t) in (float, int) and t > 0 for t in old)
        ):
            continue
        target = p["sizeM"][:]
        fixed = p.get("explicitM", [None] * 3)
        if not fixed[0] and old[1] > old[0]:
            target[0], target[1] = target[1], target[0]
        if plan.get("fixedSite"):
            if not fixed[0]:
                target = old[:]
            if not fixed[2]:
                target[2] = old[2]
        else:
            target = [fixed[i] or max(old[i], target[i]) for i in range(3)]
        if target != old:
            changes.append(
                dict(name=it.get("name"), fromM=old, toM=target, use=p["use"])
            )
            it["size"] = target
    return changes
