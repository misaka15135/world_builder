"""Section-1. Agent-selected bays and roof sections. Local XY unit span, Z up."""

import math

import numpy as np

from wb.common import fields, require

from . import apparatus, hearth

BODIES = (
    "works",
    "frame",
    "stalls",
    "stage",
    "rake",
    "flue",
    "furnace",
    "kiln",
    "bell",
    "lancet",
    "tower",
    "taper",
    "stilt",
    "vented",
)
CAPS = ("saw", "monitor", "swept", "tiered", "rim")
LOCAL_OPTIONS = """可增加以下承重方式和屋面。body 选 frame 仅通透柱架与斜撑、stalls 通透柱架与两侧服务柜台和陈列货品、stage 架高台基和三面开放的表演台、rake 逐排升高的看席、flue 收分无窗空口筒体、bell 悬钟与开敞钟架、lancet 尖拱采光高厅。cap 选 swept 四角起翘曲檐、tiered 重檐、rim 开口压顶。flue 只能配 rim，勿给排烟筒加住宅窗。新主体可配常规屋顶，曲檐也可搭配 rect 或 portico。"""
LOCAL_OPTIONS += " stilt 为底层架空、上层围护的柱上建筑。taper 为下宽上窄、带检修门窗和封闭顶盖的圆锥台塔身，适合收分的高置动力塔、灯标或储藏筒仓，单翼即可，不套 flue。taper 可配 hip、dome、spire 或 flat。tower 为有外挑环廊和上层小室的竖向塔身，可选 flat、dome、spire 或 hip。确保结构清单 features 得到落实。court 代表用数翼围出露天内院，绝不能盖住院心。highPoint 代表本栋的主厅另有突出窄塔翼，高于主跨至少四分之一，不可用尖屋顶代替，也不得借用独立地标。"
LOCAL_OPTIONS += hearth.GUIDE
# The reference supplies principles, not a copied plan or region-specific style.
LOCAL_OPTIONS += """ vented 为架高隔潮、带板条通风面和装卸廊的封闭干储空间。参考加利西亚 hórreo 的抬高仓室与通风围护原理，按当地材料与工序改造。需要干藏、晾制或防潮存放农产品时优先评估 vented，普通住宅、湿作业和要求车辆直入的库房不适用。配 gable、hip 或 swept，主体宜占足宽深及高度，装卸廊与阶梯已在主翼南侧，附翼不得堵门。"""
OPTIONS = (
    LOCAL_OPTIONS
    + " 工业构造还可选 body 为 works 大跨度高窗厂厅及装卸门，cap 为 saw 连续锯齿采光跨、monitor 通长双侧高窗。"
)
GUIDE = (
    """你是该建筑的剖面设计师。结合 intent、target 的实际尺寸和 building 提供的设计依据，找出最能从外部体现本栋用途的主跨。只返回 {"reason":"与该栋功能直接相关的空间或采光依据","body":"auto","cap":"auto","features":[]}。只决策主跨，附翼、具体位置和造型由后续独立建筑师决定。无突出结构特征时两项用 auto，不要为住宅硬套行业设施。各项均可单独选 auto 表示不约束。常规 body 还可选 rect、round、octagon、portico、terrace，常规 cap 可选 gable、hip、flat、vault、shell、dome、spire、windcatcher。用户指定的造型和用途优先，切勿把别栋的钟、烟囱、舞台、观众席等照搬进来。"""
    + OPTIONS
    + ' 另加 features 字符串数组，记录本栋必须留空的内院 court 和附属于本栋的高塔 highPoint，如 ["court"]。根据原话和 target 识别，建筑有高塔且塔没有独立分派时必须填 highPoint，已有独立塔时忽略。不要凭风格臆造高塔。仅独立塔可直接用 tower 作主跨。明确要求架空时，居住接待用 stilt、防潮干储用 vented。无附加要求填 []。'
    + " 若用途明确依赖无遮挡视线、露天通风、分层就座等，请明确选择相应的开放主体，不能只给 cap。观看席优先 rake，台前表演优先 stage，纯通道及空作业棚用 frame，有交易、展示或服务摊位的场所用 stalls。"
)


GUIDE += apparatus.GUIDE
GUIDE += """ 先独立判断本栋主功能是否为易受潮物资的晾制、通风干燥、隔潮储存。若是，且没有指定地面装卸、筒仓或其他冲突构造，则主跨 body 选 vented。auto 与 rect 不含防潮架空和通风板墙，stilt 是有住宅窗的架空居室，不得只在 reason 声称有功能而使用不支持的主体。只有本栋独立承担该活动时才使用，普通厂房中的物料间无需改变整栋。"""

TECHNOLOGY = """ 本场为步行聚落。先按原文和当地建造技术判断本栋能否使用工业厂房构造。另给 industrialBasis，默认空字符串。只有原话明确要求工业化生产、机器厂房、相应时代的工业建筑或指定这些构造时才逐字摘录对应依据。手工业、作坊、货物交易、自然采光需求本身不足为据。空依据时所有翼均禁用 works 大窗装卸厂厅、saw 连续锯齿天窗、monitor 连续玻璃采光带。请从场地与工序推导适合的采光通风和装卸办法，如露天院落、通透檐廊、分进的高低屋架。"""


def check_technology(body, cap, basis):
    require(
        basis or (body != "works" and cap not in ("saw", "monitor")),
        "缺少工业构造依据。手作空间可用 frame、rect、portico 等与露天作业面组合，各翼均不用 works、saw、monitor",
    )


def local_section(row, text):
    require(isinstance(row, dict), "剖面回复须为对象")
    data = dict(row)
    basis = data.pop("industrialBasis", "")
    require(
        isinstance(basis, str) and len(basis) <= 96 and basis in text,
        "industrialBasis 须是原文中的连续短语或空字符串",
    )
    brief = check(data)
    check_technology(brief["body"], brief["cap"], basis.strip())
    return dict(brief, industrialBasis=basis.strip())


def compatible(body, cap):
    require(
        body != "vented" or cap in ("auto", "gable", "hip", "swept"),
        "vented 需要带挑檐的坡屋顶 gable、hip 或 swept",
    )
    require(
        body not in ("taper", "tower")
        or cap in ("auto", "flat", "dome", "spire", "hip"),
        "taper 和 tower 的屋面应为 flat、dome、spire 或 hip",
    )
    require(
        body not in ("flue", "furnace") or cap == "rim", "flue 和 furnace 仅配开口 rim"
    )
    require(body != "kiln" or cap in ("rim", "dome"), "kiln 仅配 dome 或 rim")
    require(
        cap != "rim" or body in ("flue", "furnace", "kiln"),
        "rim 仅适用于 flue、furnace 或 kiln",
    )
    require(cap != "windcatcher" or body in ("rect", "auto"), "通风塔仅用直墙")
    require(
        cap not in CAPS or body not in ("round", "octagon", "terrace"),
        "连续屋面和曲檐请用直墙、柱架或大厅，勿用圆厅或退台",
    )


def check(r):
    from . import massing

    fields(
        r,
        "reason body cap"
        + (" features" if "features" in r else "")
        + (" apparatus" if "apparatus" in r else ""),
    )
    if r.get("apparatus") is not None:
        apparatus.check(r["apparatus"])
        require(
            r["body"] != "flue",
            "机构的主跨不能用空口烟筒代替，请按轴高选择封闭塔身、大厅或柱架",
        )
    features = r.get("features", [])
    require(
        isinstance(features, list)
        and len(features) <= 2
        and all(s in ("highPoint", "court") for s in features)
        and len(features) == len(set(features)),
        "附加结构仅可选择 highPoint 和 court",
    )
    require(
        isinstance(r["reason"], str)
        and 0 < len(r["reason"].strip()) <= 180
        and r["body"] in ("auto", *massing.ALL_BODIES)
        and r["cap"]
        in (
            "auto",
            "gable",
            "hip",
            "flat",
            "dome",
            "spire",
            "windcatcher",
            *massing.CURVED,
            *CAPS,
        ),
        "检查主跨的用途依据、主体与屋面结构，不填写材质",
    )
    compatible(r["body"], r["cap"])
    require(
        not features or r["body"] not in ("flue", "bell", "tower", "furnace", "kiln"),
        "院落或带塔建筑请指定主厅剖面，附属高塔另用 highPoint",
    )
    return r


def enforce(rows, brief, others=()):
    # Exterior stairs occupy the centre of the south elevation even when the
    # architect, rather than the section brief, selected the raised structure.
    for row in rows:
        wings = row.get("wings", [])
        for main in wings:
            if len(main) != 7 or main[6] not in ("vented", "stilt"):
                continue
            x, y, w, d = main[:4]
            for other in wings:
                if other is main:
                    continue
                require(
                    abs(other[0] - x) >= other[2] * 0.5 + w * 0.13
                    or other[1] - other[3] * 0.5 >= y - d * 0.20
                    or other[1] + other[3] * 0.5 < y - d * 0.5 - 1,
                    "架空主跨已有南侧中央楼梯，附翼不能占用楼梯和入口净空。移除叠加门廊，侧翼放到两侧或北面。",
                )
    if brief and brief.get("apparatus"):
        require(rows and rows[0].get("wings"), "有附装机构时须给出主跨翼楼")
        wings = rows[0]["wings"]
        main = max(wings, key=lambda w: w[2] * w[3] * w[4])
        require(
            main[-1] != "flue",
            "外露机构须落在主跨、封闭 taper 塔或支架，不能装在烟筒上",
        )
        if brief["apparatus"]["kind"] == "sails":
            require(
                main[4] >= 85 and abs(main[0] - 50) <= 16,
                "风力主轴需高置，主跨高度至少85%，中心x在34到66之间",
            )
    if brief and rows:
        if "industrialBasis" in brief:
            for row in rows:
                for wing in row.get("wings", []):
                    check_technology(
                        wing[6] if len(wing) == 7 else "rect",
                        wing[5],
                        brief["industrialBasis"],
                    )
        reserved = {other["body"] for other in others} & {
            "bell",
            "flue",
            "stage",
            "rake",
        }
        for wing in rows[0].get("wings", []):
            if len(wing) == 7 and wing[6] != brief["body"]:
                require(
                    wing[6] not in reserved,
                    f"{wing[6]} 已有独立建筑交付，不得在本栋重复",
                )
    if not brief or (
        brief["body"] == brief["cap"] == "auto" and not brief.get("features")
    ):
        return
    require(rows and rows[0].get("wings"), "必须把已确认的剖面落实在建筑主跨")
    wings = rows[0]["wings"]
    if "court" in brief.get("features", []):
        require(
            has_court(wings),
            "必须由多翼围出至少占外廓6%、净宽深均不小于16%的露天内院，不准用屋顶覆盖院心",
        )
    if "highPoint" in brief.get("features", []):
        require(
            has_tower(wings),
            "需附属的 tower 窄塔翼，高度100%，底面宽深分别不超过38%，其他翼高不超过80%",
        )
    area = max(w[2] * w[3] for w in wings)
    require(
        any(
            brief["body"] in ("auto", w[6] if len(w) == 7 else "rect")
            and brief["cap"] in ("auto", w[5])
            and (
                w[2] * w[3] >= area * 0.6
                or (
                    brief["body"] in ("flue", "bell")
                    and w[4] >= 97
                    and w[2] * w[3] >= area * 0.09
                )
            )
            for w in wings
        ),
        f"主跨要落实 body={brief['body']}、cap={brief['cap']}（auto 可自由选），占地至少是最大翼的六成。flue、bell 可按竖向构筑物设计，高度须达97%，底面至少为最大翼的9%",
    )
    if brief["body"] in ("stage", "rake", "frame", "stalls", "kiln", "furnace"):
        front = max(
            (w for w in wings if len(w) == 7 and w[6] == brief["body"]),
            key=lambda w: w[2] * w[3],
        )
        for other in wings:
            if other is front:
                continue
            in_view = (
                abs(other[0] - front[0]) < other[2] * 0.5 + front[2] * 0.27
                and other[1] - other[3] * 0.5 < front[1]
                and other[4] > 0.21 * front[4]
            )
            require(
                not in_view,
                "主跨朝南的中央视线和入口必须通畅，移除前方遮挡，可将配楼放在两侧或北面",
            )


def has_court(wings):
    """Find enclosed open sky, allowing narrow door gaps between the enclosing wings."""
    import shapely as sh

    solids = sh.union_all(
        [sh.box(x - w / 2, y - d / 2, x + w / 2, y + d / 2) for x, y, w, d, *_ in wings]
    )
    for block in sh.get_parts(solids.buffer(2, join_style="mitre")):
        for ring in block.interiors:
            gap = sh.Polygon(ring)
            if gap.area >= 600 and not gap.buffer(-8).is_empty:
                return True
    return False


def has_tower(wings):
    tall = [w for w in wings if len(w) == 7 and w[6] == "tower"]
    halls = [w for w in wings if w not in tall]
    return bool(
        halls
        and max(w[4] for w in halls) <= 80
        and any(w[4] >= 99 and 7 <= w[2] <= 38 and 7 <= w[3] <= 38 for w in tall)
    )


def fallback(brief):
    """Recover the selected section and required open space before dropping detail."""
    body = brief["body"] if brief and brief["body"] != "auto" else "rect"
    if (
        brief
        and brief.get("apparatus", {})
        and brief["body"] == "auto"
        and brief["cap"] == "auto"
        and brief["apparatus"]["kind"] == "sails"
    ):
        body = "taper"
    cap = (
        brief["cap"]
        if brief and brief["cap"] != "auto"
        else ("hip" if body in ("tower", "taper") else "gable")
    )
    features = brief.get("features", []) if brief else []
    tower = "highPoint" in features
    h = 62 if tower else 100
    width = 80 if tower else 100
    wings = [[width / 2, 50, width, 100, h, cap, body]]
    if "court" in features:
        wings = [
            [width / 2, 83, width, 34, h, cap, body],
            [width / 2, 10, width, 20, h * 0.71, "flat", "portico"],
            [10, 43, 20, 46, h * 0.78, "flat", "rect"],
            [width - 10, 43, 20, 46, h * 0.78, "flat", "rect"],
        ]
    if tower:
        wings.append([90, 23, 20, 20, 100, "hip", "tower"])
    return dict(
        variants=[
            dict(
                wings=wings,
                roof="slate",
                detail="plain",
                bays=4,
            )
        ]
    )


def taper(m, z):
    """Battered drum with a service entrance, bands and recessed inspection bays."""
    m.turn("wall", (0, 0, 0), [(0.455, 0), (0.28, z)], 16)
    for height in (0, 0.3, 0.62, 0.95):
        radius = 0.455 - 0.175 * height + 0.022
        m.turn(
            "trim",
            (0, 0, height * z),
            [(radius, 0), (radius - 0.004, z * (0.05 if not height else 0.024))],
            16,
        )
    m.block("walnut", 0, -0.434, z * 0.12, 0.19, 0.078, z * 0.24)
    m.block("trim", 0, -0.428, z * 0.24, 0.22, 0.077, z * 0.025)
    for h in (0.17, 0.46, 0.78):
        r = 0.455 - 0.175 * h
        for sign in (-1, 1):
            m.block("trim", sign * r, 0, z * h, 0.054, 0.11, z * 0.126)
            m.block("window", sign * (r + 0.027), 0, z * h, 0.014, 0.078, z * 0.09)
            if h > 0.2 or sign > 0:
                m.block("window", 0, sign * r, z * h, 0.084, 0.046, z * 0.086)


def tower(m, z):
    """A solid shaft, projecting gallery with a parapet and a narrower lantern."""
    m.block("wall", 0, 0, z * 0.36, 0.69, 0.69, z * 0.72)
    m.block("trim", 0, 0, z * 0.035, 0.82, 0.82, z * 0.07)
    for sign in (-1, 1):
        for level in (0.22, 0.46):
            m.block("window", 0, sign * 0.347, z * level, 0.105, 0.015, z * 0.097)
            m.block("window", sign * 0.347, 0, z * level, 0.015, 0.105, z * 0.097)
        for x in (-0.305, 0.305):
            m.block("trim", x, sign * 0.348, z * 0.364, 0.047, 0.027, z * 0.596)
        for i in range(5):
            x = (i - 2) * 0.19
            m.block("trim", x, sign * 0.388, z * 0.663, 0.064, 0.122, z * 0.06)
            m.block("trim", sign * 0.388, x, z * 0.663, 0.122, 0.064, z * 0.06)
    m.block("trim", 0, 0, z * 0.714, 0.97, 0.97, z * 0.049)
    m.block("wall", 0, 0, z * 0.866, 0.48, 0.48, z * 0.268)
    for s in (-1, 1):
        m.block("wall", 0, s * 0.438, z * 0.779, 0.94, 0.058, z * 0.082)
        m.block("wall", s * 0.438, 0, z * 0.779, 0.058, 0.818, z * 0.082)
        m.block("window", 0, s * 0.244, z * 0.897, 0.224, 0.016, z * 0.128)
        m.block("window", s * 0.244, 0, z * 0.897, 0.016, 0.224, z * 0.128)
    m.block("trim", 0, 0, z * 0.985, 0.67, 0.67, z * 0.03)


def vented(m, z, n):
    """Dry store with pier caps, ventilated cladding and a loading gallery."""
    # Unit footprint, chamber above a full supported deck. Keep clear of the
    # middle loading bay so that subsequent interior edits retain the stair.
    count = min(6, max(3, n))
    for x in np.linspace(-0.385, 0.385, count):
        for y in (-0.234, 0.08, 0.394):
            m.block("stone", x, y, 0.082 * z, 0.047, 0.055, 0.164 * z)
            m.block("stone", x, y, 0.179 * z, 0.098, 0.103, 0.03 * z)
        m.block("trim", x, 0.077, 0.206 * z, 0.056, 0.746, 0.024 * z)
    m.block("oak", 0, 0.075, 0.237 * z, 0.934, 0.75, 0.038 * z)
    m.block("wall", 0, 0.08, 0.628 * z, 0.86, 0.70, 0.744 * z)
    # Thin spaced slats and recessed horizontal bands, not domestic glazing.
    for side in (-1, 1):
        m.block("oak", side * 0.295, -0.345, 0.237 * z, 0.344, 0.09, 0.038 * z)
        x = side * 0.438
        for y in np.linspace(-0.26, 0.42, count + 1):
            m.block("trim", x, y, 0.63 * z, 0.032, 0.029, 0.74 * z)
        for line in range(7):
            m.block("oak", x, 0.08, z * (0.342 + 0.092 * line), 0.013, 0.696, 0.057 * z)
        for y in (-0.356, 0.415):
            m.block("trim", side * 0.399, y, 0.629 * z, 0.032, 0.033, 0.742 * z)
        for line in range(7):
            m.block(
                "oak",
                side * 0.283,
                -0.278,
                z * (0.342 + 0.092 * line),
                0.27,
                0.018,
                0.057 * z,
            )
        m.block("walnut", side * 0.071, -0.283, 0.532 * z, 0.138, 0.024, 0.552 * z)
        for level in (0.29, 0.759):
            m.block("trim", side * 0.071, -0.302, level * z, 0.138, 0.016, 0.032 * z)
        m.beam(
            "trim",
            (side * 0.012, -0.304, 0.302 * z),
            (side * 0.129, -0.304, 0.74 * z),
            0.016,
        )
        m.beam(
            "trim",
            (side * 0.399, -0.356, 0.76 * z),
            (side * 0.24, -0.356, 0.977 * z),
            0.021,
        )
    for line in range(7):
        m.block("oak", 0, 0.439, z * (0.342 + 0.092 * line), 0.86, 0.015, 0.057 * z)
    m.block("trim", 0, -0.355, 0.973 * z, 0.918, 0.054, 0.054 * z)
    for i in range(8):
        m.block(
            "stone",
            0,
            -0.5 + (i + 0.5) * 0.025,
            z * (i + 1) * 0.016,
            0.224,
            0.025,
            z * (i + 1) * 0.032,
        )


def raised(m, z, n):
    """Stilt frame with a ventilated undercroft, balcony, stair and braced supports."""
    for y in (-0.265, 0.319):
        for x in np.linspace(-0.385, 0.385, n + 1):
            m.block("wall", x, y, z * 0.029, 0.067, 0.07, z * 0.058)
            m.block("trim", x, y, z * 0.194, 0.037, 0.043, z * 0.388)
            m.beam("trim", (x, y, z * 0.233), (x, 0.58 * y, z * 0.376), 0.023)
        m.block("trim", 0, y, z * 0.382, 0.91, 0.06, z * 0.048)
    m.block("oak", 0, 0.028, z * 0.422, 0.938, 0.853, z * 0.055)
    m.block("wall", 0, 0.108, z * 0.724, 0.85, 0.65, z * 0.552)
    for s in (-1, 1):
        for x in (-0.29, 0.29):
            m.block("window", x, 0.108 + s * 0.326, z * 0.737, 0.165, 0.019, z * 0.279)
            m.block("trim", x, -0.363, z * 0.723, 0.032, 0.032, z * 0.554)
        for y in (-0.067, 0.26):
            m.block("window", s * 0.427, y, z * 0.737, 0.024, 0.154, z * 0.27)
        m.block("trim", s * 0.258, -0.39, z * 0.56, 0.367, 0.016, z * 0.029)
        for j in range(5):
            m.block(
                "trim", s * (0.092 + j * 0.078), -0.39, z * 0.5, 0.012, 0.015, z * 0.112
            )
    m.block("walnut", 0, -0.22, z * 0.639, 0.154, 0.021, z * 0.386)
    for j in range(8):
        m.block(
            "oak", 0, -0.49 + j * 0.031, z * (j + 0.5) * 0.056, 0.14, 0.02, z * 0.056
        )
    for x in (-0.054, 0.054):
        m.beam("trim", (x, -0.47, z * 0.04), (x, -0.247, z * 0.422), 0.025)


def truss(m, z, span):
    for y in (-0.38, 0.38):
        m.block("trim", 0, y, z * 0.935, span * 2 + 0.055, 0.055, z * 0.065)
        for side in (-1, 1):
            x = side * span
            m.block("wall", x, y, z * 0.47, 0.05, 0.052, z * 0.94)
            m.block("trim", x, y, z * 0.08, 0.08, 0.081, z * 0.16)
            m.beam("trim", (x, y, z * 0.66), (x - side * 0.14, y, z * 0.91), 0.024)
    for side in (-1, 1):
        m.block("trim", side * span, 0, z * 0.965, 0.055, 0.84, z * 0.07)


def open_span(m, body, z, n):
    truss(m, z, 0.417)
    if body == "rake":
        for j in range(n + 2):
            depth = 0.84 / (n + 2)
            y = -0.42 + (j + 0.5) * depth
            h = z * (0.075 + 0.48 * j / (n + 1))
            m.block("wall", 0, y, h / 2, 0.79, depth * 0.995, h)
            for x in (-0.211, 0.211):
                m.block("oak", x, y, h + 0.017, 0.32, depth * 0.62, 0.034)
                m.block("trim", x, y + depth * 0.31, h + 0.056, 0.32, 0.018, 0.079)
    elif body == "stage":
        m.block("trim", 0, 0, z * 0.086, 0.92, 0.82, z * 0.172)
        m.block("oak", 0, 0, z * 0.19, 0.94, 0.84, z * 0.04)
        for j in range(3):
            m.block(
                "trim",
                0,
                -0.488 + j * 0.027,
                z * 0.035 * (j + 1),
                0.38,
                0.024,
                z * 0.07 * (j + 1),
            )
        m.block("wall", 0, 0.286, z * 0.55, 0.746, 0.168, z * 0.70)
        for x in (-0.31, -0.235, 0.235, 0.31):
            m.block("trim", x, 0.188, 0.55 * z, 0.022, 0.031, 0.69 * z)
        for j in range(n):
            m.block(
                "walnut",
                ((j + 0.5) / n - 0.5) * 0.75,
                -0.379,
                z * 0.854,
                0.72 / n,
                0.035,
                z * 0.084,
            )
    else:
        m.block("trim", 0, 0, z * 0.022, 0.94, 0.925, z * 0.044)
        if body == "stalls":
            pitch = 0.84 / n
            for j in range(n):
                y = -0.42 + (j + 0.5) * pitch
                for sign in (-1, 1):
                    x = sign * 0.216
                    m.block("walnut", x, y, z * 0.118, 0.112, pitch * 0.74, z * 0.148)
                    m.block("oak", x, y, z * 0.209, 0.14, pitch * 0.82, z * 0.034)
                    for index in (-1, 1):
                        h = z * (0.056 if index * sign > 0 else 0.081)
                        m.block(
                            "wall" if j % 2 else "trim",
                            x,
                            y + pitch * index * 0.19,
                            z * 0.226 + h / 2,
                            0.094,
                            pitch * 0.27,
                            h,
                        )
        for y in np.linspace(-0.38, 0.38, n + 1)[1:-1]:
            for sign in (-1, 1):
                m.block("wall", sign * 0.417, y, z * 0.47, 0.04, 0.04, z * 0.94)
            m.block("trim", 0, y, z * 0.95, 0.86, 0.04, z * 0.05)


def vertical(m, body, z):
    if body == "flue":
        m.block("wall", 0, 0, 0.055, 0.89, 0.89, 0.11)
        m.block("trim", 0, 0, 0.115, 0.95, 0.95, 0.03)
        m.turn(
            "wall",
            (0, 0, 0),
            [
                (0.417, 0.13),
                (0.389, 0.185),
                (0.253, 0.87),
                (0.276, 0.90),
                (0.276, 0.935),
            ],
            24,
        )
        for level in (0.31, 0.57, 0.815):
            r = 0.39 - (level - 0.185) * 0.20 + 0.008
            m.rod("iron", (0, 0, level), (0, 0, level + 0.014), r, 24)
        m.rod("walnut", (0, 0, 0.935), (0, 0, 0.941), 0.251, 24)
        m.arc(
            "wall",
            (0, 0, 0.966),
            0.233,
            0.09,
            0.068,
            angle=math.tau,
            n=24,
            axis=(0, 0, 1),
        )
        m.arc(
            "trim",
            (0, 0, 0.948),
            0.276,
            0.040,
            0.031,
            angle=math.tau,
            n=24,
            axis=(0, 0, 1),
        )
        return
    m.block("wall", 0, 0, z * 0.26, 0.77, 0.77, z * 0.52)
    for h in (0.025, 0.47, 0.515, 0.98):
        m.block("trim", 0, 0, z * h, 0.91, 0.91, z * 0.04)
    for x in (-0.36, 0.36):
        for y in (-0.36, 0.36):
            m.block("wall", x, y, z * 0.734, 0.093, 0.093, z * 0.47)
    m.turn(
        "bronze",
        (0, 0, 0),
        [
            (0.251, z * 0.632),
            (0.251, z * 0.658),
            (0.175, z * 0.726),
            (0.128, z * 0.857),
            (0.078, z * 0.878),
            (0.047, z * 0.977),
        ],
        16,
    )
    m.rod("bronze", (0, 0, z * 0.586), (0, 0, z * 0.64), 0.04, 10)


def hall(m, body, z, n):
    # A full-height work floor has one structural bay rhythm, not residential storeys.
    m.block("wall", 0, 0, z * 0.5, 0.914, 0.90, z)
    m.block("trim", 0, 0, z * 0.055, 0.944, 0.926, z * 0.11)
    m.block("trim", 0, 0, z * 0.976, 0.974, 0.953, z * 0.048)
    for side in (-1, 1):
        for i in range(n + 1):
            x = 0.89 * (i / n - 0.5)
            m.block("wall", x, side * 0.462, z * 0.516, 0.105 / n, 0.052, z * 0.872)
            m.block("wall", side * 0.467, x, z * 0.516, 0.049, 0.105 / n, z * 0.872)
        for i in range(n):
            x = 0.89 * ((i + 0.5) / n - 0.5)
            u = 0.59 / n
            for lateral in (False, True):

                def panel(
                    mat,
                    dx,
                    h,
                    w,
                    depth,
                    height,
                    offset=0.46,
                    lateral=lateral,
                    x=x,
                    side=side,
                ):
                    if lateral:
                        m.block(
                            mat,
                            side * (offset + 0.007),
                            x + dx,
                            h * z,
                            depth,
                            w,
                            height * z,
                        )
                    else:
                        m.block(mat, x + dx, side * offset, h * z, w, depth, height * z)

                if not lateral and i == n // 2:
                    panel("walnut", 0, 0.329, u * 1.20, 0.045, 0.658)
                    panel("trim", 0, 0.65, u * 1.31, 0.07, 0.058)
                    panel("iron", 0, 0.32, u * 0.042, 0.025, 0.64, 0.478)
                    continue
                height = 0.54 if body == "lancet" else 0.495
                panel("window", 0, 0.48, u, 0.018, height)
                if body == "lancet":
                    from wb.parametric.kit import X, Y

                    a, b = x - u / 2, x + u / 2
                    m.profile(
                        "window",
                        [(a, z * 0.75), (b, z * 0.75), (x, z * 0.92)],
                        side * (0.467 if lateral else 0.460),
                        0.018,
                        axis=X if lateral else Y,
                    )
                panel("trim", 0, 0.472, u * 0.055, 0.014, height, 0.474)
                for h in (0.27, 0.49, 0.695):
                    panel("trim", 0, h, u, 0.015, 0.025, 0.475)


def daylight(m, color, z, n, monitor):
    rise = 1 - z
    pitch = 1 / n
    for j in range(n):
        left = -0.5 + j * pitch
        right = left + pitch * 0.997
        if monitor:
            m.block(
                color,
                (left + right) / 2,
                0,
                z + 0.06 * rise,
                pitch * 0.996,
                0.985,
                0.12 * rise,
            )
            m.block(
                "window",
                left + 0.5 * pitch,
                0,
                z + 0.44 * rise,
                0.53 * pitch,
                0.94,
                0.68 * rise,
            )
            m.profile(
                color,
                [
                    (left + 0.14 * pitch, z + 0.74 * rise),
                    (left + 0.86 * pitch, z + 0.74 * rise),
                    (left + 0.50 * pitch, 1),
                ],
                0,
                0.993,
            )
        else:
            high = left + pitch * 0.812
            m.profile(color, [(left, z), (right, z), (high, 1)], 0, 0.989)
            # Glazing follows the steep face. Keep its upper edge within the envelope.
            m.profile(
                "window",
                [
                    (right - 0.018 * pitch, z + 0.042 * rise),
                    (right - 0.002 * pitch, z + 0.042 * rise),
                    (high + 0.015 * pitch, z + 0.979 * rise),
                    (high - 0.004 * pitch, z + 0.979 * rise),
                ],
                0,
                0.937,
            )
            for y in np.linspace(-0.47, 0.47, 7):
                m.profile(
                    "trim",
                    [
                        (right - 0.025 * pitch, z + 0.012 * rise),
                        (right, z + 0.012 * rise),
                        (high + 0.023 * pitch, z + 0.99 * rise),
                        (high - 0.013 * pitch, z + 0.99 * rise),
                    ],
                    y,
                    0.015,
                )


def eaves(m, color, z, top, width):
    """Closed hipped roof with varying eave height and a shallow concave pitch."""
    rise = top - z
    vertices = []
    for radius, height, lift in (
        (1, 0, 0.22),
        (0.76, 0.155, 0.09),
        (0.50, 0.45, 0.04),
        (0.06, 0.94, 0),
    ):
        for side in range(4):
            for p in np.linspace(-1, 1, 8, endpoint=False):
                x, y = [(p, -1), (1, p), (-p, 1), (-1, -p)][side]
                vertices.append(
                    (
                        x * width * (0.415 * radius + 0.078),
                        y * width * radius * 0.493,
                        z + rise * (height + lift * abs(p) ** 3),
                    )
                )
    faces = []
    for k in range(3):
        for i in range(32):
            a, b = k * 32 + i, k * 32 + (i + 1) % 32
            faces.extend([(a, b, b + 32), (a, b + 32, a + 32)])
    vertices.extend([(0, 0, z - 0.01 * rise), (0, 0, top)])
    for i in range(32):
        j = (i + 1) % 32
        faces.extend([(128, j, i), (129, 96 + i, 96 + j)])
    m.add(color, vertices, faces)
    for i in range(32):
        m.beam("trim", vertices[i], vertices[(i + 1) % 32], 0.011)
    for i in range(0, 32, 8):
        for j in range(3):
            a = i + j * 32
            m.beam("trim", vertices[a], vertices[a + 32], 0.011)
