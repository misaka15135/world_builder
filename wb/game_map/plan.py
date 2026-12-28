"""GameMap-1 planning contracts. Distances are metres, north is +Y."""

from wb.common import fields, number, require, vector

from . import creative, program

ROLES = {
    "port": ("码头", ("crane", "warehouse")),
    "industry": ("工厂仓储", ("warehouse", "waterTower")),
    "core": ("城市中心", ("tower", "neonTower")),
    "homes": ("居住片区", ("apartment", "neonBlock")),
    "market": ("市集", ("market", "shop", "neonBlock")),
    "station": ("交通站", ("station",)),
    "square": ("开放广场", ("billboard", "shop", "market")),
    "park": ("林地公园", ("oak", "pine", "waterTower")),
    "town": ("边地集镇", ("saloon", "cabin")),
    "ranch": ("农牧场", ("barn", "windmill")),
    "mine": ("矿区", ("mine",)),
    "bluff": ("观景岩峰", ("spire", "rock")),
    "grove": ("荒野林地", ("pine", "oak")),
}
COUNTRY = ("town", "ranch", "mine", "bluff", "grove")
CITY = tuple(k for k in ROLES if k not in COUNTRY)
ZH = dict(
    custom="自定义世界",
    harbor="现代城市",
    neon="未来都会",
    frontier="乡野边地",
    coast="海岸",
    river="河谷",
    dry="陆地",
    day="白天",
    night="夜间",
    sunset="夕照",
    light="疏朗",
    balanced="适中",
    dense="密集",
)
A = """为用户规划一张原创开放世界可探索游戏地图。用作品名作气氛参考，不移植现有地图、角色、名称或标识。只提交 JSON 对象，字段 kind 固定 gameMap，name 原创地名，theme 在 harbor 现代都市（可无水）、neon 未来都市、frontier 西部或乡野中选，size 为 [东西米,南北米]，time 为 day/night/sunset，water 为 coast/river/dry，viaduct 布尔值代表高架快速路，density 为 light/balanced/dense，districts 是分区数组。每个分区只有 name 和 role。保留点名地点和用途，选择 3 到 6 个互不重复的 role，第一项作为出发地。港务与工业仓库分开；有小广场需 square，车站用 station，地标塔 core，牧场与矿场分别指定。使用原文给定尺寸，范围 320 到 1600 米，长宽比不超过 2.5，默认城市 720 米、荒野 1000 米。frontier 仅支持 countryRoles 中 3 到 5 项，不用高架，默认有河流。城市只用 cityRoles。港口需要水面，未来城建议夜景，明确时间优先。没有要求高架时不默认添加，现代港城以地面大道为主；没有提及水面和码头的密集城市优先 dry。能力仅限室外实景、静态地物、行进路线和地图标注。"""
B = """你是场地与水文设计师。依据题材、河岸与起伏只提交 {wave:[数值],riseM:数值,skew:数值,seed:整数,layout:字符串,entry:字符串}。wave 是沿东西方向等距七个采样的水岸横向偏移，单位为南北边长的百分数，每个范围 -4 到 4，要蜿蜒时有正负且总摆幅至少 5。riseM 是北端台地相对南岸高差，荒野 8 至 32 米，城市 0 至 9 米；核心平地与水面另做净空。skew 为街道横向变化幅度，范围 0.15 到 1，避免全部同向；seed 为 1 到 999999 的整数。按地域选择独立构图。layout 选 grid（规整棋盘或传统山谷）、fan（滨水扇形街坊或开阔山野）、bend（错动的街道与狭窄山径）；entry 选 west 或 east，影响起始交通站、集镇及核心功能区的相对方位。"""
C = """你负责光色和地貌识别。只返回 {accent:主点色键,counter:对比色键,trees:树种键,surface:地表键}。从上下文各键取值。结合时段、气候和建筑材质，灯光要有冷暖层次，荒野尊重土壤与植被。"""
D = """你是关卡与交通设计师。按行进节奏、街巷宽度及分区设计，保留用户指定先后顺序。只返回 {avenueM:主路宽,blockM:街区间隔,loopName:大环线名,cutName:近路名,order:[分区role],turn:数字}。order 取 districts 的全部 role 各一次，第一处是出生点。特别重视原文从哪里经哪里到哪里的顺序；穿行路线可越过支路。turn 决定沿途主弯道形状，范围 0.3 到 1。外圈环线是地面道路，勿命名为高架桥。不要抄袭已有游戏地图。"""
E = """独立设计你负责片区的街头与远景关系，结合相邻功能与主色、动线，选择能辨识用途的实物。只给 {anchor:从 allowed 中选择的地标键,variant:0 到 2 的整数,intensity:0.65 到 1.35 的数值,signature:从 accents 选一种强调色,feature:一句简短的场景重点}。码头优先岸吊，西部集镇优先酒馆，城市核心按时代选塔楼。intensity 调节周边建筑高度、密度或植被。不能增删任务或声称已调整几何。"""


def title(t):
    return (
        isinstance(t, str)
        and 0 < len(t.strip()) <= 48
        and not any(ord(i) < 32 or i in "<>" for i in t)
    )


def proposal(p):
    """Canonicalise optional briefing notes before opening the editable plan."""
    require(isinstance(p, dict), "需要一份地图方案")
    if p.get("compound") is None:
        p.pop("compound", None)
    if p.get("theme") in ("frontier", "neon", "harbor") and isinstance(
        p.get("districts"), list
    ):
        # Some models repeat the free-form branch's descriptions on stock roles.
        # Only the declared, validated fields can reach the compiler.
        for k in ("style", "layout", "setting"):
            if isinstance(p.get(k), str):
                p.pop(k)
        for d in p["districts"]:
            if isinstance(d, dict):
                for k in ("purpose", "siting", "description"):
                    if isinstance(d.get(k), str):
                        d.pop(k)
    if p.get("theme") == "custom" and isinstance(p.get("districts"), list):
        import re

        # Roads and water crossings already belong to the connected graph.
        # Do not commission a second isolated bridge as a building on dry land.
        ds = p["districts"]
        if all(isinstance(d, dict) and title(d.get("name")) for d in ds):
            sites = [
                d
                for d in ds
                if not re.search(
                    r"(?:桥|大道|道路|山路|步道|步行道|环路|跑道|小径|小路|通路|林道|捷径|骑行道|\bbridge|\broad|\btrail|\bpath|\btrack)$",
                    d["name"],
                    re.I,
                )
            ]
            if 3 <= len(sites) < len(ds):
                c = p.get("compound")
                if isinstance(c, dict):
                    for i, d in enumerate(sites, 1):
                        if d.get("role") == c.get("role"):
                            c["role"] = "zone" + str(i)
                            break
                    else:
                        p.pop("compound")
                p["districts"] = [
                    dict(d, role="zone" + str(i)) for i, d in enumerate(sites, 1)
                ]
    return check_plan(p)


def check_plan(p):
    custom = isinstance(p, dict) and p.get("theme") == "custom"
    fields(
        p,
        "kind name theme size time water viaduct density districts"
        + (
            " style layout"
            + "".join(" " + k for k in ("setting", "compound") if k in p)
            if custom
            else ""
        ),
    )
    require(
        p["kind"] == "gameMap"
        and title(p["name"])
        and p["theme"] in ("harbor", "frontier", "neon", "custom"),
        "需要原创地图名称和有效主题",
    )
    require(
        vector(p["size"], 2, 320, 1600) and max(p["size"]) <= min(p["size"]) * 2.5,
        "场地每边 320 至 1600 米，长宽比至多 2.5",
    )
    require(
        p["time"] in ("day", "night", "sunset")
        and p["density"] in ("light", "balanced", "dense")
        and p["water"] in ("coast", "river", "dry")
        and type(p["viaduct"]) is bool,
        "时段、密度、水体或高架格式不符",
    )
    if custom:
        return program.validate(creative.validate(p, title))
    rural = p["theme"] == "frontier"
    require(not rural or not p["viaduct"], "边地使用地面道路和过河桥梁")
    choices = COUNTRY if rural else CITY
    ds = p["districts"]
    require(
        isinstance(ds, list) and 3 <= len(ds) <= min(6, len(choices)),
        "请按主题安排三至六个不同分区",
    )
    for d in ds:
        require(
            isinstance(d, dict) and set(d) == {"name", "role"},
            '常规区只应包含 name 和 role 两字段，例如 {"name":"滨岸","role":"port"}，不得附加其他键',
        )
        require(
            title(d["name"]) and d["role"] in choices,
            "分区功能需从此主题选择 " + str(choices),
        )
        require(d["role"] != "port" or p["water"] != "dry", "港区需要海岸或河道")
    require(
        all(len({d[k] for d in ds}) == len(ds) for k in ("name", "role")),
        "分区名称和类型不能重复",
    )
    return p


def summary(p):
    if p["theme"] == "custom":
        return dict(
            p,
            description={
                "世界主题": p["style"],
                **program.description(p),
                "组织方式": creative.LAYOUTS[p["layout"]],
                "地表": ZH[p["water"]],
                "时段": ZH[p["time"]],
                "地点与功能": "、".join(
                    d["name"] + " · " + d["purpose"] for d in p["districts"]
                ),
                "交付范围": "独立建模的室外地标、配景与可预览的连续路线。无建筑内部与角色行为。",
            },
        )
    return dict(
        p,
        description={
            "地图类型": ZH[p["theme"]],
            "地表": ZH[p["water"]],
            "时段": ZH[p["time"]],
            "建设密度": ZH[p["density"]],
            "交通": "道路环线、步行近路" + ("、高架" if p["viaduct"] else ""),
            "探索区域": "、".join(
                d["name"] + "（" + ROLES[d["role"]][0] + "）" for d in p["districts"]
            ),
            "交付范围": "可编辑室外场景、地标与可预览路线。静态物件，不含角色、任务及驾驶物理。",
        },
    )


def site(p, row):
    rural = p["theme"] == "frontier"
    if p.get("water") == "dry" and not row.get("wave"):
        row = dict(row, wave=[0] * 7)
    fields(row, "wave riseM skew seed layout entry")
    require(
        row["layout"] in ("grid", "fan", "bend") and row["entry"] in ("west", "east"),
        "请指定 layout 以及 entry",
    )
    low, high = (0, 32) if p["theme"] == "custom" else (8, 32) if rural else (0, 9)
    require(
        vector(row["wave"], 7, -4, 4),
        "wave 必须恰好是 7 个 -4 至 4 的数值，干地可填七个 0",
    )
    require(number(row["riseM"], low, high), f"该场地 riseM 只能取 {low} 至 {high} 米")
    require(number(row["skew"], 0.15, 1), "skew 必须是 0.15 至 1 的数值")
    require(
        type(row["seed"]) is int and 1 <= row["seed"] <= 999999,
        "seed 必须为 1 至 999999 的整数，不能用八位日期",
    )
    return row


def road_bounds(p):
    if p.get("layout") in ("campus", "valley") or p.get("setting") == "preindustrial":
        return (4, 12), (40, 160)
    if p["theme"] == "frontier":
        return (5, 9), (85, 142)
    return (12, 20), (68, 128)


def road_guide(p):
    width, block = road_bounds(p)
    guide = (
        D
        + f"仅遵守本场地的范围。avenueM {width[0]}至{width[1]}米，blockM {block[0]}至{block[1]}米。大环线是地面道路。"
    )
    if p["theme"] == "custom":
        guide += ' 还必须给出 mode 键，选 walk 步行、ride 骑行或 drive 车行，按 zone 编号安排 order。增加 returnToStart 布尔值，原文要求返回起点时为 true。增加 crossWater 数组，原文要求过桥或渡河从某区到另一区时填必须分处河流两岸的编号对，例如 [["zone1","zone2"]]。仅 river 可以填写，其他填空数组。'
    return guide


def traffic(p, row):
    if p["theme"] == "custom":
        row.setdefault("crossWater", [])
        row.setdefault("returnToStart", False)
        fields(
            row,
            "avenueM blockM loopName cutName order turn mode crossWater returnToStart",
        )
        pairs = row["crossWater"]
        choices = {d["role"] for d in p["districts"]}
        require(
            type(row["returnToStart"]) is bool
            and isinstance(pairs, list)
            and len(pairs) <= 6
            and (p["water"] == "river" or not pairs)
            and all(
                isinstance(pair, list)
                and len(pair) == 2
                and pair[0] != pair[1]
                and all(isinstance(k, str) and k in choices for k in pair)
                for pair in pairs
            ),
            "returnToStart 为布尔值，crossWater 仅用河流两侧的分区编号对，非河流用空数组",
        )
        require(
            row["mode"] in ("walk", "ride", "drive"), "选择通行方式 walk、ride 或 drive"
        )
    else:
        fields(row, "avenueM blockM loopName cutName order turn")
    width, block = road_bounds(p)
    for k, bounds in (("avenueM", width), ("blockM", block), ("turn", (0.3, 1))):
        require(
            number(row[k], *bounds), f"{k} 需要介于 {bounds[0]} 与 {bounds[1]} 的数字"
        )
    require(
        isinstance(row["order"], list)
        and all(isinstance(k, str) for k in row["order"])
        and sorted(row["order"]) == sorted(d["role"] for d in p["districts"])
        and title(row["loopName"])
        and title(row["cutName"]),
        "路线名须简短，order 使用全部 role 各一次",
    )
    return row


def palette(p):
    if p["theme"] == "custom":
        return dict(
            palette=program.palette(p, creative.PALETTE), nature=list(creative.NATURE)
        )
    return dict(
        accents={
            "harbor": [
                "red",
                "teal",
                "blue",
                "ochre",
                "cobalt",
                "orange",
                "jade",
                "cream",
            ],
            "neon": [
                "neon_cyan",
                "neon_rose",
                "neon_gold",
                "neon_violet",
                "neon_mint",
                "neon_red",
            ],
            "frontier": [
                "rust",
                "clay",
                "ochre",
                "wine",
                "red",
                "teal",
                "ash",
                "honey",
            ],
        }[p["theme"]],
        trees=["pine", "oak"] if p["theme"] == "frontier" else ["palm", "pine", "oak"],
        surfaces=["sand", "hay", "sward", "turf"]
        if p["theme"] == "frontier"
        else ["paving", "stone", "slate", "gray"],
    )


def art(options, row):
    fields(row, "accent counter trees surface")
    require(
        row["accent"] in options["accents"]
        and row["counter"] in options["accents"]
        and row["accent"] != row["counter"]
        and row["trees"] in options["trees"]
        and row["surface"] in options["surfaces"],
        "主点色和对比色须不同，请从指定键选择",
    )
    return row


def check_zone(d, options, row):
    fields(row, "anchor variant intensity signature feature")
    require(
        row["anchor"] in ROLES[d["role"]][1]
        and type(row["variant"]) is int
        and 0 <= row["variant"] <= 2
        and number(row["intensity"], 0.65, 1.35)
        and row["signature"] in options["accents"]
        and isinstance(row["feature"], str)
        and len(row["feature"]) <= 160,
        "请核对地标、变体、色键、建设强度和场景重点",
    )
    return row
