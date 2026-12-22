"""Parametric-1 semantic contract. Numeric inputs are metres and unit counts."""

import json

from wb.common import fields, require, vector

VERSION = "Parametric-1"
EXAMPLES = {
    "hall": "高精度双层阅览厅，14×20×9.8米，胡桃木和酒红色，24组书架、4张长桌、24把椅子、12盏阅读灯、6盏吊灯，保留地毯和浑仪。",
    "town": "生成一座424×240米的大型滨水城镇，运河两岸有260栋商住楼、4座石桥、20艘船、钟楼、两座穹顶礼堂和24个摊位，蓝灰色屋顶。",
}
DEFAULTS = {
    "hall": dict(
        name="星盘阅览厅",
        size=[14, 20, 9.8],
        desks=6,
        seats=36,
        lamps=18,
        cases=24,
        pendants=9,
        carpet=True,
        armillary=True,
    ),
    "town": dict(
        name="晴湾运河城",
        size=[320, 240, 48],
        houses=208,
        bridges=3,
        boats=24,
        markets=24,
        tower=True,
        domes=2,
        levels=0,
    ),
}
FINISHES = {
    "hall": {
        "classic": "胡桃木、孔雀绿",
        "burgundy": "胡桃木、酒红色",
        "light": "浅橡木、象牙色",
        "navy": "深木、藏蓝色",
    },
    "town": {
        "classic": "多色陶瓦",
        "terracotta": "赤陶屋顶",
        "slate": "蓝灰屋顶",
        "ivory": "象牙白墙、蓝灰屋顶",
    },
}
LABELS = {
    "desks": "长桌",
    "seats": "座椅",
    "lamps": "阅读灯",
    "cases": "书架",
    "pendants": "吊灯",
    "carpet": "地毯",
    "armillary": "浑仪",
    "houses": "商住楼",
    "bridges": "石桥",
    "boats": "船",
    "markets": "摊位",
    "tower": "钟楼",
    "domes": "穹顶礼堂",
    "levels": "楼层数",
}
KINDS = {
    "desks": "desk",
    "seats": "seat",
    "lamps": "banker",
    "cases": "case",
    "pendants": "chandelier",
    "carpet": "rug",
    "armillary": "globe",
    "houses": "house",
    "bridges": "bridge",
    "boats": "vessel",
    "markets": "market",
    "tower": "bell",
    "domes": "church",
}
GUIDE = f"""根据语义选一个完整方案，禁止混合字段。
明确要求双层图书馆阅览厅可采用 hall（双层书墙、回廊、拱窗）。明确要求传统运河城可采用 town（两岸街坊、静态建筑外观）。其他高精度需求一律使用前述 compose。这两类按下列格式提交参数，只写用户明确指定的覆盖项，其他用默认值。用户指定的数值必须原样保留，允许换算单位，不要截断。不要擅自添加限制。无法支持的明确要求写入 problem。
{json.dumps([dict(kind=k, **v, finish="auto", problem="") for k, v in DEFAULTS.items()], ensure_ascii=False)}
size 为宽深高米，town 的 48 是垂直场地范围。hall 的 lamps 是桌面灯，pendants 是吊灯。每桌默认6座3灯，少桌时相应减少。town 中 houses 仅为商住楼数量，levels=0 表示混合2至4层，markets 是摊位数。布尔值控制有无。finish 取 auto 或对应风格代码 {json.dumps(FINISHES, ensure_ascii=False)}。
明确要求常规研究室、基础盒体家具、命名资产或黄铜环形灯时走以下常规方案（无 kind）。下文灯具、家具、颜色限制仅适用于常规方案。"""


def normalize(raw):
    kind = raw["kind"]
    require(kind in ("hall", "town"), "不支持的场景类别")
    require(raw.get("problem", "") == "", "无法满足要求 " + str(raw.get("problem")))
    defaults = DEFAULTS[kind]
    p = {**defaults, "kind": kind, "finish": "auto", "problem": "", **raw}
    fields(p, "kind finish problem " + " ".join(defaults))
    require(
        isinstance(p["name"], str) and 0 < len(p["name"].strip()) <= 64, "场景名称无效"
    )
    require(p["finish"] in ["auto", *FINISHES[kind]], "该风格未注册")
    require(vector(p["size"], 3, 1, 640), "场地尺寸无效")
    w, d, h = p["size"]
    for k, v in defaults.items():
        if type(v) in (int, bool):
            require(type(p[k]) is type(v), LABELS[k] + "类型不符")
    if kind == "hall":
        require(
            12 <= w <= 18 and 18 <= d <= 25 and 8 <= h <= 12,
            "阅览厅宽 12–18、深 18–25、高 8–12 米",
        )
        n = p["desks"]
        if "seats" not in raw:
            p["seats"] = 6 * n
        if "lamps" not in raw:
            p["lamps"] = 3 * n
        limits = dict(desks=6, seats=6 * n, lamps=3 * n, cases=24, pendants=9)
    else:
        require(
            256 <= w <= 640 and 192 <= d <= 360 and h == 48,
            "城镇宽 256–640、深 192–360 米，垂直范围固定 48 米",
        )
        require(p["levels"] in (0, 2, 3, 4), "楼层仅支持 2–4 层或混合")
        n = max(6, min(10, round((w - 8) / 52)))
        p["columns"] = n
        capacity = 8 * (6 * n - 10)
        if "houses" not in raw:
            p["houses"] = capacity
        if "boats" not in raw:
            p["boats"] = 4 * n
        limits = dict(houses=capacity, boats=4 * n, markets=24, domes=2, bridges=n // 2)
    for key, maximum in limits.items():
        start = 1 if key in ("bridges", "houses") else 0
        require(
            start <= p[key] <= maximum,
            f"{LABELS[key]}应为 {start}–{maximum}，请调整数量或场地尺寸",
        )
    return p


def quantities(p):
    return {
        kind: int(p[key]) * (7 if key == "carpet" else 1)
        for key, kind in KINDS.items()
        if key in p
    }


def summary(p):
    details = {
        LABELS[k]: ("有" if v else "无")
        if type(v) is bool
        else "混合"
        if k == "levels" and not v
        else v
        for k, v in p.items()
        if k in LABELS
    }
    if p["kind"] == "town":
        details["街坊"] = 6 * p["columns"]
        details["河宽 (m)"] = round(p["size"][1] * 28 / 240, 3)
    else:
        details["中轴净宽 (m)"] = round(p["size"][0] * 2.6 / 14, 3)
    details["风格"] = FINISHES[p["kind"]].get(p["finish"], "按描述自动选择")
    return dict(**p, description=details)
