"""Venue-1. Design estimates in metres, local ENU, not building regulations."""

import re

VERSION = "Venue-1"

# Match specific uses before generic shells. A compact envelope is the practical
# low end for a small example, not a licence to resize an existing instance.
# The third dimension is one storey, excluding roof and foundation.
_PROFILES = (
    (
        "bath",
        "公共浴场",
        r"浴场|浴池|浴堂|浴馆|澡堂|温泉馆|温泉会所|汤屋|浴舍|洗浴中心|浴室中心|bath[ -]?house|thermae|hammam|public baths?",
        (13, 11, 3.8),
        (23, 17, 5),
        "入口干区更衣与收纳，冲洗过渡，湿区以主浴池为中心，冷热池分开，蒸浴靠后。避免从入口直视更衣位。",
        "bathPool changingBench rinseStation steamBench plungePool",
    ),
    (
        "bookshop",
        "书店",
        r"书店|书铺|书局|书屋|bookstore|bookshop",
        (8, 8, 3.1),
        (13, 10, 3.8),
        "沿墙连续陈列图书，中央留浏览路径，收款靠近入口，试读区靠窗。",
        "archive reception reading",
    ),
    (
        "dorm",
        "集体宿舍",
        r"宿舍|宿营|兵营|营房|宿舎|barracks|dormitory",
        (10, 9, 3.1),
        (17, 12, 3.5),
        "床组靠两侧，床间与中轴连续通行，个人用品随床位存放，盥洗单独分室。",
        "bed locker washroom",
    ),
    (
        "warehouse",
        "仓库",
        r"货仓|仓库|仓储|货栈|物资库|warehouse|storehouse",
        (9, 9, 3.8),
        (19, 14, 5),
        "收发清点区临入口，两侧集中储物，主通道连续，货架与验收桌留出装卸空间。",
        "storageRack workbench",
    ),
    (
        "library",
        "图书馆",
        r"图书馆|图书.{0,4}(?:楼|中心)|藏书阁|阅览室|藏书楼|library",
        (10, 9, 3.4),
        (19, 15, 4.2),
        "入口借还与咨询，书架沿周边成组，阅览席靠光且远离入口。",
        "archive reading reception",
    ),
    (
        "fitness",
        "健身房",
        r"健身房|健身馆|健身中心|健身室|体能训练|力量训练|健身俱乐部|fitness (?:club|centre|center|studio)|weight room|workout room",
        (9, 9, 3.5),
        (19, 14, 4.2),
        "器械区分开有氧与力量训练。跑步机前向一致，卧推区留出保护和配重更换空间。更衣与寄存放在入口两侧。",
        "treadmill weightBench changingBench locker",
    ),
    (
        "gym",
        "体育馆",
        r"体育馆|体育中心|运动馆|综合球馆|训练馆|室内球场|羽毛球馆|乒乓球馆|文体馆|风雨操场|gymnasium|sports? (?:centre|center|hall|arena)|(?:badminton|table tennis) (?:hall|court|room)|\bgym\b",
        (20, 15, 6.5),
        (32, 23, 9),
        "主厅保持连续大跨度，按净空安排羽毛球场或乒乓球台，观众席在场外面向比赛区。两侧布置器材库及更衣寄存区，运动路径与看台通道分离。",
        "badmintonCourt tableTennis bleachers changingBench storageRack",
    ),
    (
        "school",
        "学校",
        r"学校|学堂|小学|中学|校舍|教室|教学楼|书院|学院|school|classroom",
        (11, 10, 3.4),
        (23, 15, 3.8),
        "课堂以板面为焦点，成组学习席面向前方，讲授区留空，廊道通向教室与备课间。",
        "chalkboard desk archive",
    ),
    (
        "clinic",
        "诊所",
        r"医院|诊所|医馆|医疗中心|卫生院|卫生站|急诊|病房|hospital|clinic|infirmary",
        (12, 10, 3.4),
        (21, 16, 4),
        "候诊靠入口，诊察室有门和检查床，治疗与备品靠内，避免候诊人流穿过诊察位。",
        "examBed waitingBench desk divider",
    ),
    (
        "theatre",
        "剧院",
        r"剧院|剧场|戏院|戏楼|礼堂|影院|音乐厅|演艺厅|theat(?:re|er)|cinema|auditorium",
        (14, 13, 5),
        (24, 21, 7),
        "前厅售票，主厅通高，座席分列于中走道两侧并朝向舞台，后勤在侧。",
        "proscenium audienceRow ticketBooth",
    ),
    (
        "mosque",
        "清真寺",
        r"清真寺|清真礼拜|礼拜厅与宣礼塔|mosque|masjid",
        (12, 11, 4.5),
        (20, 17, 6),
        "入口与洗沐区分离，礼拜毯同向并排，外围设置收纳和经书架，不放排椅与神龛。朝向按用户指定。",
        "prayerRug archive rinseStation",
    ),
    (
        "temple",
        "礼拜建筑",
        r"教堂|礼拜堂|神庙|神殿|寺庙|大殿|寺院|圣堂|庙宇|church|chapel|cathedral|temple|shrine",
        (11, 12, 4.5),
        (17, 23, 7),
        "主入口至供台保持中轴，仪式核心靠后，侧席朝向核心，前后区高低有别。",
        "shrine pew",
    ),
    (
        "station",
        "客运站",
        r"火车站|车站|客运站|候车|候船|客运码头|航站楼|railway station|train station|terminal",
        (13, 10, 3.8),
        (25, 17, 5),
        "入口售票，在主通道两侧候车，检票方向留连续人流通道。",
        "ticketBooth waitingBench",
    ),
    (
        "market",
        "市集",
        r"市场|市集|集市|菜场|商贸大厅|bazaar|market",
        (12, 10, 3.5),
        (21, 16, 4.6),
        "摊位成排朝向公共走道，后侧收货与存放分开，入口不被遮挡。",
        "marketStall locker",
    ),
    (
        "smithy",
        "铁匠铺",
        r"铁匠|铸造|锻造|冶铁|smithy|blacksmith|forge",
        (9, 8, 3.5),
        (14, 11, 4.5),
        "炉膛靠外侧，锻造和修整台邻近，材料架与等候区远离炉口。",
        "forge workbench locker",
    ),
    (
        "workshop",
        "工坊",
        r"工坊|工场|作坊|车间|厂房|工厂|workshop|factory",
        (9, 8, 3.4),
        (15, 12, 4.2),
        "收料、储料、操作、成品按工序相接，沿墙留出连续工作面。",
        "workbench locker",
    ),
    (
        "museum",
        "展馆",
        r"博物馆|展览|展厅|美术馆|展馆|museum|gallery",
        (11, 10, 3.8),
        (20, 16, 5),
        "接待靠入口，展品形成有视线停顿的环线，展台间留参观距离。",
        "displayCase reception",
    ),
    (
        "hotel",
        "旅馆",
        r"酒店|客栈|宾馆|旅馆|旅店|客舍|旅舍|hotel|\binn\b|hostel",
        (11, 10, 3.1),
        (18, 14, 3.6),
        "接待靠入口，客房沿安静走廊排列，床位与盥洗避开大堂视线。",
        "bed reception washroom",
    ),
    (
        "dining",
        "餐饮",
        r"餐厅|酒馆|饭店|食堂|餐馆|食肆|酒楼|咖啡|茶馆|restaurant|tavern|café|cafe",
        (9, 8, 3.2),
        (14, 11, 3.8),
        "餐席靠窗成组，入口与服务通道分开，备餐台贴近餐区后侧。",
        "dining kitchen",
    ),
    (
        "council",
        "议事建筑",
        r"议事|市政厅|议会|政务厅|城主府|公会|council|town hall|city hall",
        (12, 10, 3.8),
        (20, 15, 5),
        "入口接待，与会席围绕中心或面向发言位，档案在后。",
        "meeting stage archive",
    ),
    (
        "lab",
        "实验楼",
        r"实验室|实验楼|研究所|科研楼|laboratory",
        (10, 9, 3.4),
        (17, 14, 4),
        "收样与准备靠入口，实验台留操作面，资料与观察工位靠边。",
        "lab desk",
    ),
    (
        "office",
        "办公楼",
        r"办公|写字楼|office",
        (10, 9, 3.2),
        (18, 14, 3.8),
        "入口接待，工位利用外墙采光，会议与档案独立或靠边。",
        "desk meeting",
    ),
    (
        "shop",
        "商铺",
        r"商铺|店铺|商店|杂货|书店|药店|商场|店面|shop|storefront",
        (7, 7, 3.1),
        (10, 9, 3.6),
        "门旁服务，沿墙陈列，留贯通入口与后场的顾客动线。",
        "marketStall reception",
    ),
    (
        "home",
        "住宅",
        r"住宅|民居|公寓|别墅|民宅|宅邸|村居|住屋|房屋|居民楼|住宅楼|民房|小屋|\bhouse\b|residen|apartment|villa",
        (7.6, 7.6, 3),
        (11, 9, 3.3),
        "起居靠入口，备餐邻近用餐，寝居盥洗偏内并保证隐私。",
        "bed dining kitchen",
    ),
)


def brief(name):
    if not isinstance(name, str):
        return None
    for kind, use, pattern, small, target, flow, kits in _PROFILES:
        if name == use or re.search(pattern, name or "", re.I):
            if kind == "gym" and re.search(r"乒乓|table tennis", name, re.I):
                kits = "tableTennis bleachers changingBench storageRack"
                flow = "乒乓球台两端留挥拍区域，观众与更衣、器材服务设在训练区之外。"
                small, target = (11, 9, 3.8), (20, 15, 5.5)
            return dict(
                version=VERSION,
                kind=kind,
                use=use,
                minM=list(small),
                targetM=list(target),
                flow=flow,
                anchors=kits.split(),
            )
    return None


def compact_catalog():
    return [
        dict(kind=k, use=u, minM=list(s), targetM=list(t))
        for k, u, _, s, t, *_ in _PROFILES
    ]


# Ignore only paired dimensions explicitly attributed to the whole settlement.
# A parcel, fixed boundary, or separate building measurement still takes priority.
_CITY = r"(?:城镇|城市|小镇|古镇|村庄|村落|聚落|古城|城邦|乡镇|县城|城池|城区|\b(?:town|city|village)\b)"
_LENGTH = (
    r"(?:\d+(?:\.\d+)?|[零一二三四五六七八九十百千两]+)\s*(?:米|m(?:eters?|etres?)?)?"
)
_EXTENT = (
    rf"(?:{_LENGTH}\s*(?:[x×*乘]|by)\s*{_LENGTH}"
    rf"|(?:东西|南北)?(?:长|宽)\s*{_LENGTH}\s*[,，、]?\s*(?:东西|南北)?(?:深|长|宽)\s*{_LENGTH})"
)
_CITY_SIZE = re.compile(
    rf"{_CITY}\s*(?:总?尺寸|大小|占地|范围|规模)?\s*(?:约为|约|为|是|[：:])?\s*{_EXTENT}(?=$|[，,。；;.!?])"
    rf"|{_EXTENT}\s*的?\s*{_CITY}(?=$|[，,。；;.!?\s]|里|内|中(?!心)|中心(?:设|建|布置|规划)|包含|有|规划|布局)",
    re.I,
)


def explicit_size(text):
    if re.search(
        r"(?:固定|锁定|保留原|保持原|不得超出|不可超出|不许超出)(?:有|来|的)?(?:场地|边界|范围|地块|用地|红线)"
        r"|(?:场地|边界|地块|用地|红线)(?:尺寸|大小)?(?:固定|不变|不可扩大)|fixed (?:site|boundary|lot|plot)",
        text,
        re.I,
    ):
        return True
    return bool(
        re.search(
            r"微缩|袖珍|迷你|缩小|模型比例|按比例|微型|miniature|dollhouse|"
            r"(?:\d|[零一二三四五六七八九十百千两半])\s*(?:[x×*乘]\s*\d|(?:平方|立方|厘|毫|千)?米|公尺|公分|㎡|[ckm]?m(?![a-z])|m[²³23]|m(?:eters?|etres?)\b|ft\b|feet\b)",
            _CITY_SIZE.sub(" ", text),
            re.I,
        )
    )


def for_item(item, text):
    """The selected building owns its use unless the user asks for a conversion."""
    if item.get("publicSite"):
        # A campus title is context, not the programme for each of its buildings.
        # Never pick a use from an incidental room or a neighbouring building.
        name = item["name"]
        for _, _, pattern, *_ in _PROFILES:
            if match := re.search(pattern, text, re.I):
                prefix = match[0]
                if name.lower().startswith(prefix.lower()) and len(name) > len(prefix):
                    suffix = name[len(prefix) :].strip()
                    if brief(suffix):
                        return brief(suffix)
        return brief(name)
    conversion = re.search(
        r"(?:改成|改为|改造为|改造成|变成|做成|用作|转为|作为|convert .{0,24} (?:to|into) )([^，。；]{1,48})",
        text,
        re.I,
    )
    if conversion and not re.search(
        r"不要|禁止|不必|别把|不可|不许",
        text[max(0, conversion.start() - 10) : conversion.start()],
    ):
        if use := brief(conversion[1]):
            return use
    return brief(item.get("name")) or brief(item.get("detail", "").split("场景风格")[0])


def site_context(plan):
    """Bind each use to its confirmed object rather than the whole prompt."""
    refs = {}
    for item in plan.get("items", []):
        if "building" not in item.get("features", {}):
            continue
        if info := brief(item.get("name")):
            refs[item["id"]] = dict(
                use=info["use"],
                sizeM=item["size"],
                flow=info["flow"],
                storeyM=info["targetM"][2],
            )
    return dict(buildingUses=refs) if refs else {}


def levels(text):
    from .occupancy import count

    values = [
        count(n)
        for n in re.findall(
            r"(?<![第0-9一二两三四五六七八九十])([0-9一二两三四五六七八九十]+)\s*(?:层|楼(?!梯)|storeys?\b|floors?\b)",
            text,
            re.I,
        )
    ]
    return max((n for n in values if 1 <= n <= 16), default=1)


def reserve(plan, text):
    """Reserve an expandable shell before placement and before user approval."""
    if (
        plan.get("fixedSite")
        or explicit_size(text)
        or plan.get("environment") != "outdoor"
    ):
        return []
    changes = []
    for item in plan.get("items", []):
        if item.get("features") != {"building": 1} or "use" in item:
            continue
        profile = brief(item.get("name"))
        old = item.get("size")
        if (
            not profile
            or not isinstance(old, list)
            or len(old) != 3
            or not all(type(x) in (float, int) and 0 < x <= 1_000_000 for x in old)
        ):
            continue
        w, d, pitch = profile["minM"]
        if (w < d) != (old[0] < old[1]):
            w, d = d, w
        description = text if len(plan["items"]) == 1 else str(item.get("detail", ""))
        floors = levels(description)
        if floors > 1:
            w = max(w, 8.4)
        size = [
            max(old[0], w),
            max(old[1], d),
            max(old[2], round(pitch * floors + 0.28, 3)),
        ]
        if size != old:
            changes.append(
                dict(name=item["name"], fromM=old, toM=size, use=profile["use"])
            )
            item["size"] = size
    return changes
