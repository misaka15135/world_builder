"""MapBespoke-2. Auditable exterior construction in a local 100-unit design box.

The result is a static WIR-C2 prototype, metres, RH +Z up, street front -Y,
centred footprint and ground at zero. No scripts, external assets or interiors.
"""

import json
import math
import re
from functools import lru_cache

import numpy as np

from wb.common import Invalid, digest, number, require, vector
from wb.composition import geometry
from wb.composition.flow import instruction
from wb.geometry import mesh_bytes, validate_mesh
from wb.parametric.kit import COLORS, TAU, Mesh, Y, Z, rot
from wb.scene import solids

from .building_parts import box, entrance, octagon, row

VERSION = "MapBespoke-2"
TRI_LIMIT = 8800
_HISTORICAL = {
    **{key: "ochre" for key in COLORS if key.startswith("neon_")},
    "asphalt": "stone",
    "road": "paving",
    "steel": "walnut",
    "zinc": "copper",
    "midglass": "glass",
    "work_light": "cream",
}
_AGRICULTURE = re.compile(
    r"谷仓|粮仓|马厩|畜舍|农舍|农庄|农场|农家|农院|牧场|仓房|\b(?:barn|stables?|farm(?:house|stead)?|ranch|granary)\b",
    re.I,
)
_CIVIC = re.compile(
    r"市政厅|市政府|议事厅|议会|公所|法院|法庭|会堂|公会厅|大会堂|大礼堂|图书馆|博物馆|展览馆|文化馆|剧院|音乐厅|公共大厅|"
    r"\b(?:(?:city|town|guild|concert) hall|courthouse|parliament|civic cent(?:er|re)|library|museum|opera house|theat(?:er|re))\b",
    re.I,
)
_HOUSE = re.compile(
    r"民房|民居|村舍|山舍|宅邸|小屋|旅店|旅馆|别墅|商住|公寓|宿舍|住宅|商业楼|连排|排屋|交易所|驿站|会所|\b(?:cottage|residence|inn|dormitory|villa|townhouse|lodge)\b",
    re.I,
)
_HISTORIC_ROOF = re.compile(
    r"坡顶|山墙|木骨架|瓦顶|斜顶|人字顶|gable|pitched|timber", re.I
)
_FLAT = re.compile(
    r"平屋顶|平顶|玻璃幕墙|办公|研究|实验|宿舍|公寓|医院|教学|图书馆|flat roof|library|hospital|research|campus|dormitory|laboratory|apartment|office",
    re.I,
)
TOOLS = {
    "box": "方体",
    "block": "八角削角体",
    "gable": "南北屋脊坡顶",
    "vault": "南北拱筒顶",
    "cylinder": "立柱圆筒",
    "drum": "圆盘正面朝街",
    "cone": "尖塔",
    "taper": "上窄下宽圆台",
    "dome": "半球穹顶",
    "ball": "椭球",
    "bowl": "碗形体",
    "pyramid": "角锥",
    "ring": "水平圆环",
    "hoop": "正面竖环",
    "arch": "上半圆拱圈",
    "column": "带柱头立柱",
    "frame": "矩形边框，最薄轴为法线",
    "facade": "街面多格玻璃窗",
    "grille": "百叶",
    "panel": "镶框立面板",
    "cross": "正面交叉支撑",
    "stairs": "临街上行台阶",
    "rail": "沿X护栏",
    "gear": "正面齿轮",
    "clock": "带时针刻度的竖向钟面",
    "wheel": "中空辐条竖轮",
    "beam": "两点间斜梁",
    "profile": "任意凸截面实体",
}
GUIDE = """你是地图设施建模师，单独设计 purpose 所述原创主体的外观。结合 intent、district、style 选材，按 sizeM 米制比例推算尺寸。
从远处可由轮廓识别功能，正面与侧后有专属细节，构件真实搭接。结合用途设计基座、结构、设备或营业面、顶部收口和非对称部件。禁止通用盒子换色冒充、无关装饰、漂浮和完全包埋的特征。
只返回 {"form":"building","feature":"一句可从网格观察的用途特征","parts":["..."]}。form 按实际主体选 building 房屋或场馆、structure 架塔或构筑物、object 设备或地物。给出10至16条简短指令，重复件用阵列，直接列结果，避免逐项解释。局部宽深高各按0到100等比分配，中心X50 Y50，地面Z0，临街负Y，左右X。前脸在较小Y处。尺寸按各轴换算，整体自动拟合。材质优先 palette，且仅可用 materials。
首层直接落地。保持主体占满设计框，顶部接近Z100，避免用高台抬高主体。普通基础厚度不超过0.4米。居住或工作空间按每层约3至4米安排，正面入口不低于2.2米。building 的大体块会自动增加门窗、沿口和构造细节，请亲自设计用途识别部件并放在临街可见处。牌面、钟表、转轮的厚度沿Y，背面刚好贴墙，不能埋入墙体。悬挑板必有承托，塔架四角要有竖柱。树、路、地形另建，本次只做目标单体。
每条字符串按空格分隔：工具 材质 中心X 中心Y 中心Z 宽 深 高。可追加 x 或 y 或 z 或 orbit、整数份数、间距，三项以空格分开，首件已计入。orbit 围绕(50,50)旋转，间距0。
后续可按实建形状开辟室内。building 的主厅优先用一个连续落地墙体表达，屋顶、设备和附翼另做。主厅宽深尽量各不少于6米，檐下高至少3.5米，多层按每层约3.6米叠加。各轴指令尺寸=目标米数÷该轴sizeM×100。低矮地坪可与主墙体相交。负Y临街面中央留出宽1.6米高2.5米的入口，门前通路避开水轮、台架、护栏。仅设备、桥门、构架或室外景物务必用 object 或 structure，保持真实结构。
数量硬限制：parts 严禁超过16条，整份回答控制在900字以内。同排同款只占一条，严禁逐窗、逐层、逐柱、逐根栏杆列举。多格窗 facade 已含玻璃与窗棂，rail 已带整排横竖杆。示例片段 ["box stone 50 52 30 90 72 60","facade brass 18 16 32 12 3 24 x 5 16"] 用两条表达主体及五组窗。按自身用途设计，勿照抄。仅保留最影响识别的部件。
特殊工具 beam 单条格式为 beam 材质 起点X 起点Y 起点Z 终点X 终点Y 终点Z 粗细。profile 只可写成数组 ["profile","材质",中心Y,深度,[[X,Z],[X,Z],[X,Z],...]]，沿轮廓有序给出3至12个凸多边形顶点。总展开不超过96件，至少两种工具和两种材质。所有构件组成单一连通体，招牌与附件背面贴实，阵列要有连续承托。"""


GUIDE += """
第一条先做落地主体。后续每条都要产生可见的新轮廓或表面。重复指令、埋在主墙内的薄盒、同色叠盒不构成窗、翼楼或门廊。临街面的实际Y是主体中心Y减一半进深；正面窗、门廊和雨棚须跨过这条线。附翼的一侧须超出主体边缘，另一侧与主体搭接。历史场景用当地石木、灰泥、瓦或金属包边，避开现代路面和灯牌。
附有 envelopePlan 表示本区需为进入和分层留足空间。mainSizeM 给出主楼米制目标，mainSize100 是落地可用主体在设计框内所需的宽深高，含所有楼层。选 building，先建足够大的连续实心主楼，底面Z0，不逐层堆叠有缝的盒子。允许相交的L形附翼、退台或多边形，保留由地面贯通顶层的主截面。圆形主体需放大直径补偿内接空间。负Y门前留通路，windowBandM 为每层楼板至窗台和窗顶的米数。系统会按实高和 levels 在墙面制作分层窗带，勿再用跨层大面板遮蔽。"""


GUIDE += """
圆筒 cylinder 材质 中心X 中心Y 中心Z 直径X 直径Y 高，两个直径均非半径，正圆可合写一个直径。圆弧表面与檐条、窗框等应至少嵌合0.1米，不可把饰件放到包围盒四角。线性阵列间距必须为正，绕轴重复写 orbit 份数 0。profile 也可写成单个字符串，末尾点列必须为严格 JSON 数组。"""


@lru_cache(maxsize=len(TOOLS))
def _template(tool):
    """Compact faceted shapes for repeated game scenery, shared joinery tools."""
    m = Mesh()
    c = "base"
    if tool == "box":
        m.box(c, (0, 0, 0), (1, 1, 1))
    elif tool == "block":
        octagon(m, c, 0, 0, 0, 1, 1, 1, 0.118)
    elif tool == "vault":
        m.profile(
            c,
            [
                (math.cos(i * math.pi / 12), math.sin(i * math.pi / 12))
                for i in range(13)
            ],
            0,
            1,
        )
    elif tool in ("cylinder", "drum", "cone", "taper"):
        m.turn(
            c,
            (0, 0, 0),
            [(1, 0), ({"cone": 0.027, "taper": 0.62}.get(tool, 1), 1)],
            20,
            Y if tool == "drum" else Z,
        )
    elif tool == "dome":
        m.turn(
            c,
            (0, 0, 0),
            [
                (max(0.024, math.cos(i * math.pi / 14)), math.sin(i * math.pi / 14))
                for i in range(8)
            ],
            20,
        )
    elif tool == "ball":
        m.ball(c, (0, 0, 0), (1, 1, 1), 12)
    elif tool == "column":
        m.turn(
            c,
            (0, 0, 0),
            [
                (1, 0),
                (1, 0.064),
                (0.738, 0.13),
                (0.686, 0.87),
                (0.978, 0.936),
                (0.978, 1),
            ],
            12,
        )
    elif tool == "panel":
        m.box(c, (0, 0.014, 0), (0.943, 0.086, 0.943))
        for s in (-1, 1):
            m.box("brass", (s * 0.469, 0, 0), (0.062, 0.122, 1))
            m.box("brass", (0, 0, s * 0.469), (0.89, 0.122, 0.062))
    elif tool in ("ring", "arch", "hoop"):
        m.arc(
            c,
            (0, 0, 0),
            1,
            0.19,
            0.24,
            math.pi if tool == "arch" else TAU,
            12 if tool == "arch" else 24,
            axis=Z if tool == "ring" else (0, -1, 0),
        )
    elif tool == "rail":
        for x in range(9):
            m.box(c, (x, 0, 1), (0.126, 0.13, 2))
        for z in (0.11, 1.89):
            m.box(c, (4, 0, z), (8.22, 0.17, 0.14))
    elif tool in ("clock", "wheel"):
        m.arc(c, (0, 0, 0), 0.91, 0.18, 0.27, TAU, 24)
        if tool == "clock":
            m.rod("ivory", (0, -0.081, 0), (0, 0.086, 0), 0.842, 24)
            for j in range(12):
                r = TAU * j / 12
                m.box(
                    "ink",
                    (0.716 * math.cos(r), -0.092, 0.716 * math.sin(r)),
                    (0.118, 0.031, 0.044),
                    rot(-r, Y),
                )
            m.beam("ink", (0, -0.11, 0), (-0.359, -0.11, 0.21), 0.085)
            m.beam("ink", (0, -0.11, 0), (0.224, -0.11, 0.592), 0.062)
        else:
            for j in range(6):
                x, z = (
                    0.887 * math.cos(j * math.pi / 6),
                    0.887 * math.sin(j * math.pi / 6),
                )
                m.beam(c, (-x, 0, -z), (x, 0, z), 0.066, 0.128)
        m.rod("brass", (0, -0.177, 0), (0, 0.19, 0), 0.116, 12)
    elif tool == "gear":
        m.arc(c, (0, 0, 0), 0.815, 0.231, 0.22, TAU, 24)
        m.rod(c, (0, -0.2, 0), (0, 0.2, 0), 0.22, 12)
        for i in range(12):
            angle = TAU * i / 12
            x, z = math.cos(angle), math.sin(angle)
            m.box(c, (x * 0.96, 0, z * 0.96), (0.213, 0.173, 0.182), rot(-angle, Y))
            if i % 2 == 0:
                m.beam(c, (0, 0, 0), (x * 0.816, 0, z * 0.816), 0.136)
    else:
        return geometry.prototype(tool)[0]
    return m


def _parse(raw):
    if isinstance(raw, str) and raw.split()[:1] == ["profile"]:
        tokens = raw.split(maxsplit=4)
        require(
            len(raw) <= 320 and len(tokens) == 5,
            "profile 须为材质、中心Y、深度和截面点列",
        )
        try:
            raw = tokens[:2] + [
                float(tokens[2]),
                float(tokens[3]),
                json.loads(tokens[4]),
            ]
        except ValueError:
            raise Invalid("profile 深度和 JSON 点列无效") from None
    if isinstance(raw, str) and raw.split()[:1] == ["cylinder"]:
        tokens = raw.split()
        if len(tokens) in (7, 10):
            require(len(raw) <= 140, "每条构件指令必须是短字符串")
            raw = " ".join([*tokens[:5], tokens[5], *tokens[5:]])
    if isinstance(raw, list) and raw[:1] == ["cylinder"] and len(raw) in (7, 10):
        raw = [*raw[:5], raw[5], *raw[5:]]
    if isinstance(raw, str) and raw.split()[:1] == ["beam"]:
        tokens = raw.split()
        require(len(raw) <= 140 and len(tokens) == 9, "beam 须为两端点和粗细")
        try:
            raw = tokens[:2] + [float(v) for v in tokens[2:]]
        except ValueError:
            raise Invalid("beam 坐标须为数字") from None
    if isinstance(raw, list) and len(raw) == 11:
        raw = [*raw[:8], raw[8:]]
    op = instruction(raw)
    require(len(op) >= 2 and isinstance(op[0], str) and op[0] in TOOLS, "工具未登记")
    tool, mat = op[:2]
    require(isinstance(mat, str) and mat in COLORS, "请使用 materials 中的材质键")
    if tool == "beam":
        require(
            len(op) == 9
            and vector(op[2:8], 6, -20, 120)
            and number(op[8], 0.2, 35)
            and math.dist(op[2:5], op[5:8]) > 0.2,
            "斜梁端点或粗细无效",
        )
    elif tool == "profile":
        require(
            len(op) == 5
            and number(op[2], -20, 120)
            and number(op[3], 0.2, 120)
            and isinstance(op[4], list)
            and 3 <= len(op[4]) <= 12
            and all(vector(p, 2, -20, 120) for p in op[4]),
            "截面顶点或深度无效",
        )
        # Every other vertex must be strictly on one side of each edge.
        pts = np.array(op[4], float)
        edges = np.roll(pts, -1, axis=0) - pts
        delta = pts[None, :, :] - pts[:, None, :]
        cross = edges[:, None, 0] * delta[:, :, 1] - edges[:, None, 1] * delta[:, :, 0]
        keep = np.eye(len(pts), dtype=bool)
        areas = cross[~(keep | np.roll(keep, 1, axis=1))]
        require(
            np.all(areas > 0.01) or np.all(areas < -0.01),
            "截面须按轮廓排列且严格凸，无重复或共线点",
        )
        if areas[0] < 0:
            op = [*op[:4], op[4][::-1]]
    else:
        require(
            len(op) in (8, 9)
            and vector(op[2:5], 3, -20, 120)
            and vector(op[5:8], 3, 0.2, 120),
            "请检查建模中心与宽深高",
        )
        if len(op) == 9:
            pattern = op[8]
            require(
                isinstance(pattern, list) and len(pattern) == 3,
                "阵列应为轴、份数和间距",
            )
            axis, n, step = pattern
            require(
                axis in ("x", "y", "z", "orbit")
                and type(n) is int
                and 2 <= n <= 24
                and number(step, 0, 110),
                "阵列参数无效",
            )
            if axis == "orbit":
                require(step == 0 and op[2:4] != [50, 50], "环形阵列首件须偏心，间距0")
            else:
                j = 2 + "xyz".index(axis)
                require(step > 0, "线性阵列步长必须为正")
                span = (n - 1) * step
                if op[j] + span > 120:
                    # Some designers give the centre of a whole window row.
                    # Recover the first centre without dropping or resizing units.
                    first = op[j] - span / 2
                    require(
                        first >= -20 and first + span <= 120, "线性阵列超出局部范围"
                    )
                    op = [*op[:j], first, *op[j + 1 :]]
    return op


def _repair_array(raw):
    """Recover only arrays that describe exactly the same positions."""
    # Some replies append a spare zero after the complete (axis,count,step)
    # tuple. Accept exactly one redundant zero and revalidate the full prefix.
    if isinstance(raw, str):
        tokens = raw.split()
        if (
            len(raw) <= 140
            and len(tokens) == 12
            and tokens[8] in ("x", "y", "z", "orbit")
            and re.fullmatch(r"[+-]?0(?:\.0+)?", tokens[-1])
        ):
            return _parse(" ".join(tokens[:-1])), "arraySuffix"
    if (
        isinstance(raw, list)
        and len(raw) == 12
        and raw[8] in ("x", "y", "z", "orbit")
        and number(raw[-1], 0, 0)
    ):
        return _parse(raw[:-1]), "arraySuffix"
    if (
        isinstance(raw, list)
        and len(raw) == 9
        and isinstance(raw[-1], list)
        and len(raw[-1]) == 4
        and number(raw[-1][-1], 0, 0)
    ):
        return _parse([*raw[:8], raw[-1][:3]]), "arraySuffix"
    op = instruction(raw)
    if len(op) == 11:
        op = [*op[:8], op[8:]]
    require(
        len(op) == 9 and isinstance(op[8], list) and len(op[8]) == 3, "阵列格式无效"
    )
    axis, n, step = op[8]
    require(
        axis in ("x", "y", "z")
        and type(n) is int
        and 1 <= n <= 24
        and number(step, -110, 110),
        "阵列参数无效",
    )
    start = _parse(op[:8])
    if n == 1 or step == 0:
        return start, "linearArray"
    j = 2 + "xyz".index(axis)
    require(step < 0 and start[j] + (n - 1) * step >= -20, "阵列范围无效")
    start[j] += (n - 1) * step
    return _parse([*start, [axis, n, -step]]), "linearArray"


def _roof_is_flat(purpose, setting):
    if _HISTORIC_ROOF.search(purpose) or setting == "preindustrial":
        return False
    return bool(_FLAT.search(purpose) or setting in ("contemporary", "futuristic"))


def _building_subject(purpose):
    """Disambiguate an individual agricultural building inside an open site."""
    area, _, feature = purpose.partition("·")
    first = re.split(r"[，,。；;]", area, maxsplit=1)[0]
    if not re.search(
        r"农田|果园|庄稼|田圃|牧地|农场|农庄|farmland|orchard|pasture", first, re.I
    ):
        return purpose
    target = re.search(
        r"谷仓|粮仓|马厩|农舍|畜舍|仓房|\b(?:barn|stable|farmhouse|granary)\b",
        feature,
        re.I,
    )
    if target and not re.search(
        "远处|通往|旁边|附近|不要|不建", feature[: target.start()]
    ):
        return f"{target[0]} · {purpose}"
    return purpose


def _complete_mass(ops, purpose, palette, setting, size):
    """Preserve the designer's occupied box and complete its street frontage."""
    if not all(op[0] == "box" for op in ops) or not 4 <= len(ops) <= 96:
        return None
    single = [op for op in ops if len(op) == 8]
    if not single:
        return None
    main = max(single, key=lambda op: math.prod(op[5:8]))
    _, mat, x, y, z, w, d, h = main
    front, top = y - d / 2, z + h / 2
    if (
        min(w, d, h) < 36
        or max(w, d) > 110
        or top > 108
        or front < 0
        or abs(z - h / 2) > 1
    ):
        return None
    # Preserve real annexes and protrusions. A pile of opaque pieces fully
    # inside the original box has no visible or structural effect.
    low = np.array(main[2:5]) - np.array(main[5:8]) / 2
    high = low + main[5:8]
    result = [main]
    for op in ops:
        if op == main:
            continue
        a = np.array(op[2:5]) - np.array(op[5:8]) / 2
        b = a + op[5:8]
        if len(op) == 9:
            axis, n, step = op[8]
            if axis == "orbit":
                result.append(op)
                continue
            b["xyz".index(axis)] += (n - 1) * step
        if np.any(a < low) or np.any(b > high):
            result.append(op)
    if len(result) > 16:
        return None
    flat = _roof_is_flat(purpose, setting)
    trim = (
        {"teal", "steel", "slate", "cobalt", "mist"}
        if flat
        else {"walnut", "oak", "brick", "stone"}
    )
    edge = next(
        (
            k
            for k in [*palette, "stone", "walnut", "steel", "slate"]
            if k != mat and k in trim
        ),
        "stone",
    )
    if flat:
        result.extend(
            [
                ["box", edge, x, y, top + 1, w + 3, d + 3, 2],
                [
                    "block",
                    mat,
                    x - w * 0.23,
                    y + d * 0.13,
                    top + 4,
                    w * 0.33,
                    d * 0.44,
                    6,
                ],
            ]
        )
    else:
        result.append(
            [
                "gable",
                "slate" if mat != "slate" else "clay",
                x,
                y,
                top + 8,
                w + 4,
                d + 4,
                18,
            ]
        )
    porch = min(h * 0.88, (top + (7 if flat else 17)) * 2.98 / size[2])
    result.extend(
        [
            ["box", edge, x, front - 3, porch, w * 0.31, 8, 1.8],
            [
                "column",
                edge,
                x - w * 0.13,
                front - 5,
                porch / 2,
                1.4,
                1.4,
                porch,
                ["x", 2, w * 0.26],
            ],
        ]
    )
    if re.search(r"附翼|翼楼|侧翼|annex|wing", purpose, re.I):
        s = -1 if re.search("西侧|西翼|左侧|west", purpose, re.I) else 1
        u = x + s * w * 0.565
        result.extend(
            [
                ["box", mat, u, y, h * 0.30, w * 0.21, d * 0.69, h * 0.6],
                ["box", edge, u, y, h * 0.6, w * 0.22, d * 0.73, 2],
            ]
        )
    return result


def _prepare(lines, form, purpose, palette, setting, size):
    """Normalise model replies only. Stored WIR operations remain strict."""
    if not isinstance(lines, list) or not 4 <= len(lines) <= 96:
        return lines, []
    ops = []
    repairs = []
    for i, line in enumerate(lines, 1):
        try:
            op = _parse(line)
        except Invalid:
            try:
                op, repair = _repair_array(line)
            except Invalid:
                # Retain original indices for the model's informed retry.
                return lines, []
            repairs.append(dict(type=repair, line=i))
        if setting == "preindustrial" and op[1] in _HISTORICAL:
            op = [op[0], _HISTORICAL[op[1]], *op[2:]]
            repairs.append(dict(type="material", line=i, to=op[1]))
        if op in ops:
            repairs.append(dict(type="duplicate", line=i))
        else:
            ops.append(op)
    if form == "building":
        result = _complete_mass(ops, purpose, palette, setting, size)
        if result:
            ops = result
            repairs.append(dict(type="completeMass"))
    return ops, repairs


def _expand(op):
    tool, mat = op[:2]
    if tool == "beam":
        m = Mesh()
        m.beam(mat, op[2:5], op[5:8], op[8])
        yield m
    elif tool == "profile":
        m = Mesh()
        m.profile(mat, op[4], op[2], op[3])
        yield m
    else:
        template = _template(tool)
        if tool == "frame":
            template = geometry.orient_frame(template, op[5:8])
        axis, n, step = op[8] if len(op) == 9 else ("x", 1, 0)
        for i in range(n):
            m = Mesh()
            pos = np.array(op[2:5], float)
            angle = 0
            if axis == "orbit":
                angle = TAU * i / n
            else:
                pos["xyz".index(axis)] += i * step
            geometry.append_fit(
                m, template, pos, op[5:8], mat, angle, np.array([50, 50, 0])
            )
            yield m


def _bodies(mesh, size):
    data, slots = mesh.buffers()
    xyz = validate_mesh(data, len(slots))
    w, d, h = size
    require(
        np.allclose(xyz.min(0), [-w / 2, -d / 2, 0], rtol=0, atol=1e-6)
        and np.allclose(xyz.max(0), [w / 2, d / 2, h], rtol=0, atol=1e-6),
        "拟合后地基或外廓超出分配框",
    )
    require(len(data["indices"]) // 3 <= TRI_LIMIT, "细部过多，请减少重复构件")
    parts = [p for group in solids(data, xyz) for p in group.decompose()]
    require(
        len(parts) <= 480 and all(p.volume() > 0 for p in parts),
        "实体超预算或存在反向壳",
    )
    return parts, data


def _islands(parts):
    """Test actual closed solids, including holes in archways and rings."""
    boxes = np.array([p.bounding_box() for p in parts])
    lo, hi = boxes[:, :3], boxes[:, 3:]
    cross = (lo[:, None] <= hi[None, :] + 1e-6).all(2)
    near = cross & cross.T
    pending = np.ones(len(parts), bool)
    groups = []
    while pending.any():
        seed = np.flatnonzero(pending)[0]
        pending[seed] = False
        queue = [seed]
        group = []
        while queue:
            i = queue.pop()
            group.append(i)
            for j in np.flatnonzero(near[i] & pending):
                if parts[i].min_gap(parts[j], 0.01) <= 1e-6:
                    pending[j] = False
                    queue.append(j)
        groups.append(group)
    return groups, lo, hi


def _bracket(mesh, size, parts, groups, lo, hi, material="steel"):
    """Fit a short strut only where a ray hits a real adjacent surface."""
    low = np.array([-size[0] / 2, -size[1] / 2, 0.0])
    high = low + size
    order = sorted(groups, key=lambda g: sum(parts[i].volume() for i in g))
    for ids in order[:-1]:
        others = np.ones(len(parts), bool)
        others[ids] = False
        best = None
        for i in ids:
            gap = np.maximum(np.maximum(lo - hi[i], lo[i] - hi), 0)
            target = np.flatnonzero(
                others & (np.linalg.norm(gap / size, axis=1) < 0.095)
            )
            if not len(target):
                continue
            pts = parts[i].to_mesh64().vert_properties[:, :3]
            for axis in (2, 1, 0):
                for direction in (-1, 1):
                    ends = np.argsort(-direction * pts[:, axis])[:8]
                    delta = np.eye(3)[axis] * size[axis] * direction * 0.095
                    for p in pts[ends]:
                        q = p + delta
                        for j in target:
                            if (np.maximum(p, q) < lo[j]).any() or (
                                np.minimum(p, q) > hi[j]
                            ).any():
                                continue
                            hits = parts[j].ray_cast(p, q)
                            if not hits:
                                continue
                            distance = hits[0].distance
                            if best is None or distance < best[0]:
                                best = (
                                    distance,
                                    p.copy(),
                                    np.array(hits[0].position),
                                    axis,
                                )
        if best:
            _, p, q, axis = best
            width = min(0.28, min(size) * 0.018)
            pad = np.full(3, width * 0.5)
            pad[axis] = width * 0.14
            a = np.maximum(low, np.minimum(p, q) - pad)
            b = np.minimum(high, np.maximum(p, q) + pad)
            mesh.box(material, (a + b) / 2, b - a)
            return dict(
                type="bracket", fromM=p.round(6).tolist(), toM=q.round(6).tolist()
            )
    raise Invalid("存在离开主体或落在开孔中的构件，请加真实立柱、连接梁或背板")


def _fold_runs(lines):
    """Recover verbose replies only when exact, consecutive arrays preserve all parts."""
    ops = [_parse(line) for line in lines]
    folded = []
    i = 0
    while i < len(ops):
        head = ops[i]
        folded.append(head)
        i += 1
        if i == len(ops) or len(head) != 8:
            continue
        second = ops[i]
        if second[:2] != head[:2] or second[5:] != head[5:]:
            continue
        axes = [j for j in range(2, 5) if second[j] != head[j]]
        if len(axes) != 1:
            continue
        axis = axes[0]
        step = second[axis] - head[axis]
        if not 0 < step <= 110:
            continue
        n = 1
        while i < len(ops) and n < 24:
            probe = head.copy()
            probe[axis] += n * step
            if ops[i] != probe:
                break
            i += 1
            n += 1
        if n > 1:
            folded[-1] = [*head, ["xyz"[axis - 2], n, step]]
    return folded


class _Finish:
    """Apply architectural details to exterior faces in metres, inside the original budget."""

    def __init__(self, mesh):
        self.mesh = mesh
        self.counts = {}
        self.rooms = 454 - sum(map(len, mesh.blocks.values()))
        self.faces = (
            TRI_LIMIT
            - 60
            - sum(len(f) for rows in mesh.blocks.values() for _, f, _ in rows)
        )

    def attach(self, key, m):
        count = sum(map(len, m.blocks.values()))
        cost = sum(len(f) for rows in m.blocks.values() for _, f, _ in rows)
        if count > self.rooms or cost > self.faces:
            return False
        self.rooms -= count
        self.faces -= cost
        for mat, rows in m.blocks.items():
            self.mesh.blocks[mat].extend(rows)
        self.counts[key] = self.counts.get(key, 0) + 1
        return True


def _roof_edges(finish, parts):
    for tool, mat, lo, hi in parts:
        w, d, h = hi - lo
        x, y, z = (lo + hi) / 2
        if min(w, d) < 2.2 or h < 0.36:
            continue
        m = Mesh()
        if tool == "gable":
            rim = "walnut" if mat in ("clay", "red", "tile", "oak", "wine") else "slate"
            for s in (-1, 1):
                box(m, rim, x + s * w * 0.496, y, lo[2] - 0.102, 0.181, d + 0.24, 0.196)
                for t in (-1, 1):
                    yy = y + t * d / 2
                    m.beam(
                        rim, (x + s * w / 2, yy, lo[2]), (x, yy, hi[2]), 0.186, 0.224
                    )
                for yy in row(min(6, max(2, round(d / 3))), d, y):
                    m.beam(
                        rim, (x + s * w / 2, yy, lo[2]), (x, yy, hi[2]), 0.075, 0.066
                    )
            box(m, rim, x, y, hi[2] - 0.07, 0.204, d + 0.28, 0.152)
            finish.attach("roof", m)
        elif tool == "dome":
            rim = "steel" if mat in ("glass", "sky", "white", "ivory") else "brass"
            for i in range(0, 20, 5):
                radial = (
                    np.array(
                        [w * math.cos(TAU * i / 20), d * math.sin(TAU * i / 20), 0]
                    )
                    * 0.5
                )
                base = np.array([x, y, lo[2]])
                last = base + radial
                for j in range(1, 8):
                    angle = j * math.pi / 14
                    p = (
                        base
                        + radial * max(0.024, math.cos(angle))
                        + [0, 0, h * math.sin(angle)]
                    )
                    m.beam(rim, last, p, 0.116)
                    last = p
            finish.attach("ribs", m)
        elif tool == "cylinder" and h > min(w, d) * 0.55:
            for r in (0.092, 0.91):
                geometry.append_fit(
                    m,
                    _template("cylinder"),
                    (x, y, lo[2] + r * h),
                    (w + 0.15, d + 0.15, min(0.2, h * 0.04)),
                    "silver" if mat == "steel" else "steel",
                )
            finish.attach("bands", m)


def _platforms(finish, parts, grade):
    """Reinforce raised platforms which otherwise hang off a single brace."""
    for tool, mat, lo, hi in parts:
        w, d, h = hi - lo
        bottom = lo[2]
        if (
            tool not in ("box", "block")
            or min(w, d) < 3.0
            or bottom - grade < max(3.0, min(w, d) * 0.74)
            or h > min(w, d) * 0.31
        ):
            continue
        if any(
            t
            in (
                "box",
                "block",
                "cylinder",
                "taper",
                "vault",
                "gable",
                "profile",
                "column",
                "arch",
            )
            and h2[2] >= bottom - 0.05
            and l2[2] < bottom - 0.25
            and (
                np.minimum(hi, h2)[:2] - np.maximum(lo, l2)[:2] > min(w, d) * 0.25
            ).all()
            for t, _, l2, h2 in parts
        ):
            continue
        braces = sum(
            t == "beam"
            and h2[2] >= bottom - 0.23
            and l2[2] <= grade + max(0.5, (bottom - grade) * 0.25)
            for t, _, l2, h2 in parts
        )
        if braces < 2:
            continue
        center = (lo + hi) * 0.5
        span = bottom - grade
        r = max(0.18, min(1.45, min(w, d) * 0.056))
        frame = (
            "iron" if mat in ("steel", "zinc", "silver", "white", "ink") else "walnut"
        )
        m = Mesh()
        for s in (-1, 1):
            for t in (-1, 1):
                x, y = center[:2] + [s * w * 0.368, t * d * 0.368]
                box(m, frame, x, y, grade - 0.007, r, r, span + 0.04)
                box(
                    m,
                    "stone",
                    x,
                    y,
                    grade - 0.006,
                    1.8 * r,
                    1.8 * r,
                    min(0.47, span / 8),
                )
            for level in np.linspace(
                grade + 0.16, bottom - 0.071, min(14, max(3, round(span / 5)))
            ):
                box(
                    m,
                    mat,
                    center[0],
                    center[1] + s * d * 0.368,
                    level,
                    w * 0.736 + r,
                    r * 0.7,
                    r * 0.56,
                )
                box(
                    m,
                    mat,
                    center[0] + s * w * 0.368,
                    center[1],
                    level,
                    r * 0.7,
                    d * 0.736,
                    r * 0.56,
                )
        finish.attach("stanchions", m)
        break


def _surface_details(finish, parts, form, plan=None):
    if form != "building" and (
        form != "auto" or not any(t in ("gable", "vault", "facade") for t, *_ in parts)
    ):
        return
    walls = []
    for i, (tool, mat, lo, hi) in enumerate(parts):
        w, d, h = hi - lo
        if (
            tool in ("box", "block")
            and min(w, d) >= 2.1
            and max(w, d) > 3
            and h >= 2.42
            and (lo[2] <= 0.65 or (min(w, d) > 4.5 and h > min(w, d) * 0.18))
        ):
            walls.append((i, w * d * h))
    door = False
    ranked = sorted(walls, key=lambda pair: -pair[1])[:6]
    for pos, (index, _) in enumerate(ranked):
        tool, mat, lo, hi = parts[index]
        w, d, h = hi - lo
        z = lo[2]
        timber = mat in (
            "oak",
            "maple",
            "walnut",
            "burr",
            "ash",
            "cherry",
            "mahogany",
            "brick",
        )
        metal = mat in (
            "steel",
            "iron",
            "white",
            "zinc",
            "orange",
            "silver",
            "gray",
            "teal",
            "ink",
        )
        frame = (
            ("oak" if mat == "walnut" else "walnut")
            if timber
            else "steel"
            if mat != "steel"
            else "ink"
        )
        trim = (
            "ash"
            if timber
            else "silver"
            if metal
            else "limestone"
            if mat != "limestone"
            else "stone"
        )
        pane = "warm_window" if timber else "glass"
        floors = max(1, min(8, round(h / 3.66)))
        pitch = h / floors
        datum = z
        if plan:
            main = z <= 0.65 and (pos == 0 or h >= plan["mainSizeM"][2] * 0.92)
            datum = 0.04 if z <= 0.65 else z
            available = hi[2] - datum - 0.14
            goal = plan["levels"] if main else round(available / plan["pitchM"])
            floors = max(1, min(goal, int((available + 1e-6) / 2.8), 16))
            pitch = available / floors
        reserve = (len(ranked) - pos - 1) * min(
            55, max(0, finish.rooms // (len(ranked) - pos + 1))
        )
        for axis, sign in ((1, -1), (0, 1), (0, -1), (1, 1)):
            face = lo[axis] if sign < 0 else hi[axis]
            span = (w if axis == 1 else d) * (0.715 if tool == "block" else 1)
            mid = (lo[1 - axis] + hi[1 - axis]) / 2
            if span < 1.68 or finish.rooms - reserve < 6:
                continue
            # Occupied wall patches include the authored signage and other wings.
            blocked = [
                (a[1 - axis], b[1 - axis], a[2], b[2])
                for j, (_, _, a, b) in enumerate(parts)
                if j != index
                and (a[axis] - 0.38 <= face <= b[axis] + 0.38)
                and (face - a[axis] if sign < 0 else b[axis] - face) > 0.023
            ]

            def free(x, width, bottom, top, blocked=blocked):
                return not any(
                    a < x + width / 2 and b > x - width / 2 and c < top and e > bottom
                    for a, b, c, e in blocked
                )

            def plate(
                m, c, x, z, width, depth, height, axis=axis, face=face, sign=sign
            ):
                y = face + sign * (depth / 2 - 0.029)
                if axis == 1:
                    box(m, c, x, y, z, width, depth, height)
                else:
                    box(m, c, y, x, z, depth, width, height)

            if not door and axis == 1 and sign < 0 and z <= 0.58 and span > 2.6:
                width = min(2.38, span * 0.372)
                height = min(pitch * 0.864, 2.57)
                for f in (0, -0.224, 0.224, -0.343, 0.343):
                    x = mid + span * f
                    if abs(x - mid) + width / 2 + 0.1 > span / 2 or not free(
                        x, width + 0.28, z + 0.21, z + height
                    ):
                        continue
                    m = Mesh()
                    entrance(
                        m,
                        x,
                        face + 0.018,
                        z,
                        width,
                        height,
                        frame,
                        pane,
                        "brass" if timber else trim,
                    )
                    box(
                        m,
                        frame,
                        x,
                        face - 0.429,
                        z + height + 0.134,
                        width + 0.75,
                        0.93,
                        0.158,
                    )
                    box(
                        m,
                        trim,
                        x,
                        face - 0.82,
                        z + height + 0.16,
                        width + 0.86,
                        0.201,
                        0.146,
                    )
                    steps = math.ceil(z / 0.18) if z > 0.025 else 0
                    for i in range(steps):
                        box(
                            m,
                            trim,
                            x,
                            face - 0.59 - 0.31 * i,
                            0,
                            width + 0.5,
                            0.339,
                            z * (1 - i / steps),
                        )
                    if finish.attach("entry", m):
                        blocked.append(
                            (
                                x - width / 2 - 0.31,
                                x + width / 2 + 0.31,
                                z,
                                z + height + 0.28,
                            )
                        )
                        door = True
                    break
            m = Mesh()
            plate(m, trim, mid, z + 0.06, span + 0.127, 0.165, 0.187)
            plate(m, frame, mid, z + h - 0.275, span + 0.167, 0.18, 0.132)
            for s in (-1, 1):
                plate(m, frame, mid + s * (span / 2 - 0.127), z, 0.18, 0.154, h)
            for i in range(1, floors):
                plate(
                    m, trim, mid, datum + pitch * i - 0.096, span + 0.169, 0.179, 0.192
                )
            finish.attach("cornice", m)
            cols = max(1, min(6, int(span / 3.8)))
            if plan:
                budget = finish.rooms - reserve - 4 * (floors + 3)
                cols = min(cols, max(1, budget // (20 * floors)))
            opening = min(2.16, span / cols * 0.526)
            for j in range(floors):
                base = z + j * pitch + min(0.92, pitch * 0.26)
                clear = min(pitch * 0.57, 2.16)
                if plan:
                    sill, head = plan["windowBandM"]
                    base = datum + j * pitch + sill
                    clear = min(head, pitch - 0.32) - sill
                for k, x in enumerate(row(cols, span - 0.43, mid)):
                    if finish.rooms - reserve < 5 or not free(
                        x, opening + 0.2, base, base + clear
                    ):
                        continue
                    m = Mesh()
                    glazing = pane if (k + j) % 4 or timber else "sky"
                    plate(
                        m, frame, x, base - 0.084, opening + 0.18, 0.136, clear + 0.165
                    )
                    plate(m, glazing, x, base, opening, 0.176, clear)
                    plate(m, frame, x, base, 0.074, 0.234, clear)
                    plate(m, frame, x, base + clear * 0.659, opening, 0.224, 0.063)
                    plate(m, trim, x, base - 0.139, opening + 0.367, 0.378, 0.127)
                    finish.attach("window", m)


def _wall_shells(blocks, parts, grade, changes):
    """Support glazed facades when an authored roof omits the enclosing walls."""
    panes = [(a, b) for t, _, a, b in parts if t == "facade"]
    if not panes:
        return
    for t, _, a, b in parts[:]:
        w, d, _ = b - a
        if t != "gable" or min(w, d) < 4 or a[2] - grade < 2.8:
            continue
        if not any(
            a[0] < (u[0] + v[0]) / 2 < b[0]
            and abs(a[1] - v[1]) < 0.22 * d
            and u[2] < a[2]
            for u, v in panes
        ):
            continue
        if any(
            host in ("box", "block", "profile", "column", "arch", "cylinder", "taper")
            and u[2] < a[2] - max(1.0, (a[2] - grade) * 0.36)
            and v[2] >= a[2] - 0.42
            and (np.minimum(b, v)[:2] - np.maximum(a, u)[:2] > 0.1).all()
            for host, _, u, v in parts
        ):
            continue
        mat = next(
            (
                k
                for t2, k, u, v in parts
                if t2 == "box" and u[2] <= grade and v[0] - u[0] > w / 2
            ),
            "stone",
        )
        wall = Mesh()
        box(wall, mat, 0, 0, 0, 1, 1, 1)
        blocks.append(wall)
        parts.append(
            (
                "box",
                mat,
                np.array([a[0] + w * 0.04, a[1] + d * 0.04, grade]),
                np.array([b[0] - w * 0.04, b[1] - d * 0.04, a[2] + 0.03]),
            )
        )
        changes.append(dict(type="wallShell", material=mat))


def _back_glazing(finish, parts, grade):
    """A projecting bay needs a solid back and sill even where a row overhangs its wing."""
    walls = [
        (mat, u, v)
        for t, mat, u, v in parts
        if t in ("box", "block", "profile") and v[2] - u[2] > 2.3
    ]
    if not walls:
        return
    material = max(walls, key=lambda wall: np.prod(wall[2] - wall[1]))[0]
    for t, _, a, b in parts:
        if t != "facade" or a[2] < grade + 0.75:
            continue
        x, y, z = (a + b) / 2
        if any(
            u[0] <= x <= v[0] and u[1] <= b[1] + 0.2 and v[1] >= y and u[2] <= z <= v[2]
            for _, u, v in walls
        ):
            continue
        width = b[0] - a[0] + 0.25
        depth = min(2.8, max(0.38, width * 0.57))
        back = b[1] + depth / 2 - 0.06
        m = Mesh()
        box(m, material, x, back, grade - 0.01, width, depth, b[2] - grade + 0.09)
        box(m, "slate", x, back, b[2] + 0.06, width + 0.21, depth + 0.3, 0.17)
        box(m, "stone", x, back, a[2] - 0.13, width + 0.12, depth + 0.37, 0.14)
        finish.attach("bay", m)


def _detail(blocks, names, combined, size, form, changes, plan=None):
    lo, hi = geometry.bounds(combined)
    scale = np.array(size) / (hi - lo)
    shift = np.array([0, 0, size[2] / 2]) - (lo + hi) / 2 * scale
    parts = [
        (t, next(iter(m.blocks)), a * scale + shift, b * scale + shift)
        for t, m in zip(names, blocks)
        for a, b in [geometry.bounds(m)]
    ]
    h = size[2]
    level = 0.0
    # Dome centres sometimes coincide with the slab top. Expose their full
    # curved faces when the only geometry below a broad floor is glazing.
    for t, _, a, b in parts:
        if (
            t == "box"
            and 0.1 < a[2] < 0.31 * h
            and b[2] < 0.43 * h
            and np.all((b - a)[:2] > np.asarray(size[:2]) * 0.65)
            and all(k == "dome" or p[2] >= a[2] - 0.001 for k, _, p, _ in parts)
        ):
            for k, _, p, q in parts:
                if k == "dome" and p[2] < a[2] and q[2] > b[2] + 0.3:
                    p[2] = b[2] - 0.03
                    changes.append(dict(type="domeSeat"))
            a[2] = 0.0
            break
    # A broad floor plate can occupy a large share of a loosely drawn
    # bounding box. Compress only the continuous lower stack of shallow slabs.
    for t, _, a, b in sorted(parts, key=lambda p: p[2][2]):
        w, d, th = b - a
        if (
            t in ("box", "block", "cylinder")
            and a[2] <= level + 0.055
            and (not plan or th < 1.2)
            and b[2] <= h * (0.445 if level > 0.055 and th <= 0.125 * h else 0.365)
            and w > size[0] * 0.45
            and d > size[1] * 0.45
            and th <= min(w, d) * 0.33
        ):
            level = max(level, b[2])
    grade = min(level, min(0.39, max(0.16, h * 0.017)))
    if level - grade > 0.01:
        changes.append(
            dict(
                type="plinth", fromM=round(float(level), 6), toM=round(float(grade), 6)
            )
        )
        for _, _, a, b in parts:
            a[2], b[2] = np.interp([a[2], b[2]], [0, level, h], [0, grade, h])
    if form in ("auto", "building"):
        _wall_shells(blocks, parts, grade, changes)
    base = Mesh()
    for src, (t, mat, a, b) in zip(blocks, parts):
        if t in ("facade", "gear", "hoop", "grille", "panel", "clock", "wheel", "drum"):
            # Bring thin inserts to the actual shell when an opaque wall
            # completely buries their south face.
            for host, _, u, v in parts:
                if host not in ("box", "block") or u[1] > a[1] or v[1] < b[1] - 0.03:
                    continue
                if (
                    u[0] <= ((a[0] + b[0]) / 2) <= v[0]
                    and u[2] <= ((a[2] + b[2]) / 2) <= v[2]
                ):
                    if b[1] - a[1] > 0.6 * (v[1] - u[1]):
                        continue
                    gap = b[1] - u[1] - 0.067
                    if gap > 0:
                        a[1] -= gap
                        b[1] -= gap
                        changes.append(
                            dict(type="face", tool=t, offsetM=round(float(gap), 6))
                        )
        geometry.append_fit(base, src, (a + b) / 2, b - a)
    finish = _Finish(base)
    if form == "building" or (form == "auto" and "gable" in names):
        _back_glazing(finish, parts, grade)
    _platforms(finish, parts, grade)
    _roof_edges(finish, parts)
    _surface_details(finish, parts, form, plan)
    if finish.counts:
        changes.append(dict(type="finish", counts=finish.counts))
    mesh = Mesh()
    geometry.append_fit(mesh, base, [0, 0, h / 2], size)
    return mesh


def _compile(lines, size, form="auto", *, plan=None, setting=None):
    require(vector(size, 3, 0.1, 1600), "地图定制设施须有米制三维尺寸")
    if plan is not None:
        require(
            form == "building"
            and isinstance(plan, dict)
            and plan.get("version") == "MapEnvelope-1"
            and plan.get("front") == "-Y"
            and type(plan.get("levels")) is int
            and 1 <= plan["levels"] <= 16
            and number(plan.get("pitchM"), 2.8, 6)
            and vector(plan.get("mainSizeM"), 3, 0.1, 155)
            and vector(plan.get("mainSize100"), 3, 1, 100)
            and vector(plan.get("windowBandM"), 2, 0.5, 3)
            and plan["windowBandM"][0] <= 1.2
            and plan["windowBandM"][1] >= 1.8,
            "定制建筑分层设计无效",
        )
    if isinstance(lines, list) and 24 < len(lines) <= 96:
        lines = _fold_runs(lines)
    require(
        isinstance(lines, list) and 4 <= len(lines) <= 24,
        "请压缩为4至16条建模指令，重复件用阵列",
    )
    ops = []
    blocks = []
    names = []
    triangles = 0
    for index, line in enumerate(lines, 1):
        try:
            op = _parse(line)
            require(op not in ops, "与已有指令重复")
            ops.append(op)
            for block in _expand(op):
                blocks.append(block)
                names.append(op[0])
                triangles += sum(
                    len(f) for group in block.blocks.values() for _, f, _ in group
                )
                require(
                    len(blocks) <= 96 and triangles <= TRI_LIMIT,
                    "展开超过96个构件或8800面，请减少重复件",
                )
        except Invalid as exc:
            raise Invalid(f"第{index}条指令，{exc}") from exc
    require(
        len({op[0] for op in ops}) >= 2 and len({op[1] for op in ops}) >= 2,
        "至少用两种工具、两种材质表现专属结构和外部细节",
    )
    starts = [geometry.bounds(m)[0] for m in blocks]
    geometry.connect(blocks)
    changes = []
    combined = Mesh()
    for i, (src, block) in enumerate(zip(starts, blocks)):
        delta = geometry.bounds(block)[0] - src
        # A small fitting can be snapped to its supporting face. A large
        # detached mass may be a second building and must be redesigned.
        thin = (
            names[i] in ("panel", "frame", "facade", "grille", "rail", "box")
            and min(geometry.bounds(block)[1] - geometry.bounds(block)[0]) <= 5
        )
        limit = (
            18
            if form == "building" and thin and np.count_nonzero(abs(delta) > 0.001) == 1
            else 10
        )
        require(abs(delta).max() <= limit, "构件相距过远，请添加实际承托")
        if np.linalg.norm(delta) > 0.00001:
            changes.append(
                dict(type="snap", part=i + 1, offset100=delta.round(6).tolist())
            )
        for key, items in block.blocks.items():
            combined.blocks[key].extend(items)
    if form in ("legacy", "object"):
        mesh = Mesh()
        geometry.append_fit(mesh, combined, [0, 0, size[2] / 2], size)
    else:
        mesh = _detail(blocks, names, combined, size, form, changes, plan)
    if setting == "preindustrial":
        # Detail passes also choose trim, lintels, railings and foundation
        # materials. Apply the period restriction to the complete prototype.
        for old, new in _HISTORICAL.items():
            if old in mesh.blocks:
                mesh.blocks[new].extend(mesh.blocks.pop(old))
                changes.append(dict(type="material", original=old, replacement=new))
    for attempt in range(5):
        parts, data = _bodies(mesh, size)
        groups, lo, hi = _islands(parts)
        if len(groups) == 1:
            return (
                mesh,
                ops,
                changes,
                len(data["indices"]) // 3,
                digest(mesh_bytes(data)),
            )
        require(
            len(groups) <= 5 and attempt < 4, "主体存在过多分离部分，请把悬挑件接入主体"
        )
        changes.append(
            _bracket(
                mesh,
                size,
                parts,
                groups,
                lo,
                hi,
                "iron" if setting == "preindustrial" else "steel",
            )
        )
    raise Invalid("主体尚未连接")


def _covered(purpose, palette, plan, size, setting=None):
    """Keep a structural wall mass, street entry and a roof on occupied sites."""
    historic = setting == "preindustrial"
    farm = bool(_AGRICULTURE.search(re.split(r"[·，,。；;]", purpose, maxsplit=1)[0]))
    walls = {
        "white",
        "cream",
        "limestone",
        "stone",
        "brick",
        "ivory",
        "mist",
        "oak",
        "walnut",
        "clay",
        "paving",
        "ash",
        "gray",
    }
    wall = next(
        (mat for mat in palette if mat in walls),
        "cream" if historic or farm else "white",
    )
    skin = ("walnut" if wall != "walnut" else "oak") if historic or farm else "steel"
    cover = next(
        (
            mat
            for mat in palette
            if mat in ("rust", "tile", "clay", "slate", "patina", "copper")
        ),
        "clay" if historic else "slate",
    )
    height = max(78, plan["mainSize100"][2] if plan else 78)
    plinth = max(0.2, min(2, 14 / size[2]))
    base = f"box stone 50 50 {plinth / 2} 100 100 {plinth}"
    body = f"box {wall} 50 51 {height / 2} 91 87 {height}"
    subject = purpose.split("·", 1)[0]
    if farm and not re.search(r"农舍|农家|farmhouse", subject, re.I):
        return "木构农舍与侧披檐、双扇仓门", [
            base,
            f"box {wall} 44 51 {height / 2} 74 84 {height}",
            f"gable {cover} 44 51 {(height + 100) / 2} 81 91 {100 - height}",
            f"box {skin} 44 8 {height - 1} 78 4 3",
            f"box {skin} 10 8 {height / 2} 3 4 {height} x 4 22.5",
            f"box {skin} 35 7 {height * 0.26} 17 5 {height * 0.52} x 2 18",
            f"cross oak 35 4 {height * 0.26} 16 2 {height * 0.46} x 2 18",
            f"box {cover} 88 52 {height * 0.6} 22 73 3",
            f"box {skin} 97 19 {height * 0.3} 2.7 3 {height * 0.6} y 4 22",
        ]
    if re.search(
        "天文|观测|圆形|圆顶|穹顶|planetarium|observatory|dome", subject, re.I
    ):
        drum = min(height, 66) if not plan or plan["levels"] == 1 else height
        return "环窗圆顶主厅", [
            base,
            f"cylinder {wall} 50 50 {drum / 2} 94 94 {drum}",
            f"cylinder {skin} 50 50 {drum} 97 97 3",
            f"dome limestone 50 50 {(drum + 100) / 2} 92 92 {100 - drum}",
            f"box glass 50 3 {drum * 0.27} 12 4 {drum * 0.5}",
            f"box {skin} 50 3 {drum * 0.53} 18 6 3",
            f"box glass 50 3 {drum * 0.77} 10 3 16 orbit 16 0",
        ]
    if re.search(
        "锯齿|工厂|厂房|工坊|作坊|车间|仓库|sawtooth|workshop|factory|warehouse",
        subject,
        re.I,
    ):
        roof = [
            [
                "profile",
                skin,
                51,
                90,
                [[x, height - 1], [x + 23, height - 1], [x + 23, 100]],
            ]
            for x in (4, 27, 50, 73)
        ]
        return "锯齿采光顶生产大厅", [
            base,
            body,
            *roof,
            f"box glass 27 51 {(100 + height) / 2} 1 86 {(100 - height) * 0.78} x 3 23",
            f"box {skin} 4 51 {height - 1} 2 91 3 x 5 23",
        ]
    if _CIVIC.search(subject):
        # Leave a generous central approach and the original main-storey
        # reservation. The tower sits off-axis, outside the entrance bay.
        porch = min(height * 0.64, 405 / size[2])
        public = [
            base,
            f"box {wall} 50 56 {height / 2} 89 80 {height}",
            f"column limestone 20 8 {porch / 2} 5 5 {porch} x 4 20",
            f"box limestone 50 12 {porch} 72 16 3",
            f"gable {cover} 50 12 {porch + 5} 54 16 8",
        ]
        if _roof_is_flat(purpose, setting):
            return "公共大厅、四柱门廊与屋顶采光带", [
                *public,
                f"box {skin} 50 56 {height} 94 83 3",
                f"block glass 50 56 {(height + 98) / 2} 62 38 {98 - height}",
                "box limestone 50 56 99 64 40 2",
            ]
        return "四柱门廊、山花与侧钟楼公共大厅", [
            *public,
            f"gable {cover} 50 56 {(height + 94) / 2} 95 84 {94 - height}",
            "box limestone 78 24 45 19 26 90",
            "clock brass 78 10 74 15 4 15",
            "box stone 78 24 89 22 28 3",
            "pyramid slate 78 24 95 23 29 10",
        ]
    if _roof_is_flat(purpose, setting):
        accent = next(
            (
                mat
                for mat in palette
                if mat in ("teal", "steel", "cobalt", "slate", "mist") and mat != wall
            ),
            "steel",
        )
        floors = plan["levels"] if plan else max(1, min(16, round(size[2] / 3.7)))
        height = max(90, height)
        pitch = height / floors
        porch = min(height * 0.8, 292 / size[2])
        return "带窗、平屋顶、入口柱廊与退台附翼", [
            base,
            f"box {wall} 42 51 {height / 2} 78 83 {height}",
            f"box {accent} 42 51 {height} 81 86 2",
            f"block {wall} 28 63 {(height + 100) / 2} 29 29 {100 - height}",
            f"box {wall} 87 58 {height * 0.31} 22 62 {height * 0.62}",
            f"box {accent} 87 58 {height * 0.62} 24 65 2",
            f"box {accent} 42 7 {porch} 27 11 1.3",
            f"column {wall} 31 4 {porch / 2} 1.6 3 {porch} x 2 22",
            *[
                f"box glass {x} 9 {pitch * 0.51} 22 1.7 {pitch * 0.43}"
                + (f" z {floors} {pitch}" if floors > 1 else "")
                for x in (17, 67)
            ],
        ]
    if _HOUSE.search(subject) or farm:
        bays = (
            min(5, max(1, round(size[0] / 8)))
            if re.search("连排|成排|排屋|row house|terrace", purpose, re.I)
            else 1
        )
        span = 96 / bays
        chimney = min(96, height + 8)
        return "山墙住宅与外露梁柱、砖砌烟囱", [
            base,
            body,
            f"gable {cover} {2 + span / 2} 51 {(height + 100) / 2} {span} 92 {100 - height}"
            + (f" x {bays} {span}" if bays > 1 else ""),
            f"box {skin} 50 7 {height - 2} 94 4 4",
            f"box {skin} 7 7 {height / 2} 2.5 4 {height} x 4 {86 / 3}",
            f"box brick 79 68 {(height + chimney) / 2} 5 7 {chimney - height + 4}",
            f"box stone 79 68 {chimney + 2} 6 8 2",
        ]
    return "分层开窗的坡顶主楼", [
        base,
        body,
        f"box {skin} 50 51 {height} 95 90 2",
        f"gable {cover} 50 51 {(height + 100) / 2} 98 93 {100 - height}",
        f"box {skin} 79 70 {height + 2} 6 8 14",
    ]


def _fallback(purpose, size, palette):
    """Named substitute silhouettes, used only after failed design responses."""
    accent = next((key for key in palette if key in COLORS), "brass")
    base = "box stone 50 50 3 100 100 6"
    if re.search("门|关隘|牌坊|gateway|archway", purpose.split("·", 1)[0], re.I):
        return "双柱拱门", [
            base,
            "block limestone 16 51 33 21 52 56 x 2 68",
            "arch stone 50 51 74 85 42 30",
            "box walnut 50 51 90 95 53 6",
            f"gable {accent} 50 51 96 100 67 8",
            "frame brass 50 24 90 33 4 6",
        ]
    if re.search("天文|星象|观测|穹顶|planetarium|observatory", purpose, re.I):
        return "圆顶观测亭", [
            base,
            "cylinder limestone 50 55 30 82 78 49",
            "cylinder steel 50 55 56 86 82 5",
            f"dome {accent} 50 55 78 81 77 44",
            "frame brass 50 17 23 23 8 35",
            "panel ink 50 16 23 19 5 33",
            "stairs stone 50 9 8 27 16 6",
            "hoop steel 50 24 66 18 18 24",
        ]
    if re.search(r"风车|风磨|windmill", purpose, re.I):
        return "锥形磨坊与四臂风轮", [
            base,
            "taper limestone 50 54 42 52 57 76",
            "cone clay 50 54 89 42 48 22",
            "drum brass 50 27 61 11 18 11",
            "beam walnut 13 20 26 87 20 96 4",
            "beam walnut 13 20 96 87 20 26 4",
        ]
    if re.search(r"钟楼|钟塔|clock tower|belfry", purpose, re.I):
        return "带钟面与檐廊的尖顶钟楼", [
            base,
            "box limestone 50 51 39 62 62 72",
            "box walnut 50 51 75 78 77 5",
            "clock brass 50 18 59 40 6 22",
            "pyramid slate 50 51 88 72 72 24",
            "panel walnut 50 19 17 18 4 24",
        ]
    if re.search(r"水塔|蓄水|储罐|水罐|水箱|water tower|tank|cistern", purpose, re.I):
        return "梁架支承的圆形储罐", [
            base,
            "column iron 25 25 31 7 7 52 x 2 50",
            "column iron 25 75 31 7 7 52 x 2 50",
            "cross iron 50 25 31 51 4 50",
            "cylinder stone 50 50 58 88 88 5",
            f"cylinder {accent} 50 50 77 79 79 36",
            "cone slate 50 50 97 84 84 6",
        ]
    if re.search("塔|灯标|灯台|导航|beacon|tower", purpose, re.I) or size[
        2
    ] > 1.75 * max(size[:2]):
        return "带灯室的信标塔", [
            base,
            "block limestone 50 50 12 68 68 14",
            "taper ivory 50 50 45 55 55 55",
            f"cylinder {accent} 50 50 74 67 67 5",
            "cylinder warm_window 50 50 82 41 41 13",
            "cone slate 50 50 94 61 61 12",
            "box steel 50 29 82 3 3 13 orbit 8 0",
            "panel walnut 50 16 12 15 4 13",
        ]
    if re.search("机械|动力|能源|工厂|发电|发动|engine|power", purpose, re.I):
        return "齿轮动力设备", [
            base,
            f"block {accent} 50 54 38 92 78 66",
            "gear brass 32 14 39 43 15 41",
            "grille steel 72 13 38 24 9 46",
            "cylinder slate 37 63 84 20 19 32 x 2 30",
            "cylinder copper 37 63 94 24 23 4 x 2 30",
        ]
    if re.search(r"井台|水井|古井|辘轳|\bwell\b", purpose, re.I):
        return "砌石井栏与双柱辘轳", [
            base,
            "ring stone 50 50 19 74 74 28",
            "column walnut 12 50 41 6 6 70 x 2 76",
            "beam oak 10 50 55 90 50 55 6",
            "gable clay 50 50 87 100 73 26",
        ]
    if re.search(r"码头|栈桥|栈道|平台|看台|jetty|dock|deck|platform", purpose, re.I):
        return "架空木平台与双侧护栏", [
            "column stone 10 10 20 6 6 40 y 4 26",
            "column stone 90 10 20 6 6 40 y 4 26",
            "box walnut 50 50 43 100 100 8",
            "box oak 50 5 48 98 5 3 y 12 8",
            "box walnut 5 5 74 3 4 52 y 6 18",
            "box walnut 95 5 74 3 4 52 y 6 18",
            f"box {accent} 5 50 98 4 95 4 x 2 90",
        ]
    covered = bool(
        re.search(r"棚|廊|市场|摊位|站台|canopy|shelter|market|stall", purpose, re.I)
    )
    return ("双列柱廊与连檐" if covered else "待细化的开放承重框架"), [
        base,
        "column walnut 8 10 43 5 6 76 y 4 26",
        "column walnut 92 10 43 5 6 76 y 4 26",
        "box oak 50 10 81 96 6 5 y 4 26",
        f"box {accent} 8 50 85 6 94 5 x 2 84",
        *(["gable slate 50 50 93 100 98 14"] if covered else []),
    ]


def _clear_lane(mesh, size):
    """Keep the local street axis unobstructed over a low paving course."""
    half = min(0.9, size[0] / 6)
    for parts in mesh.blocks.values():
        for vertices, _, _ in parts:
            lower, upper = vertices.min(axis=0), vertices.max(axis=0)
            require(
                upper[2] <= 0.20
                or lower[2] >= 2.25
                or lower[0] >= half
                or upper[0] <= -half,
                "街巷中央通道被挡住，请把门窗和栏杆移到两侧。铺地不高于0.2米，通道上方留2.25米。",
            )


def generate(run, task, context):
    """Build one E-owned prototype. Network, authentication and cancellation errors propagate."""
    from .bespoke_rooms import envelope, occupied, reservation, street

    purpose = context.get("purpose")
    size = context.get("sizeM")
    require(
        isinstance(purpose, str) and purpose.strip() and vector(size, 3, 0.1, 1600),
        "定制地标缺少用途或米制尺寸",
    )
    palette = [
        k for k in context.get("palette", []) if isinstance(k, str) and k in COLORS
    ]
    setting = context.get("setting")
    historic = setting == "preindustrial"
    allowed = COLORS.keys() - _HISTORICAL.keys() if historic else COLORS.keys()
    if historic:
        palette = list(dict.fromkeys(_HISTORICAL.get(k, k) for k in palette))
    route = street(purpose)
    ctx = dict(context, palette=palette, materials=sorted(allowed), tools=TOOLS)
    original = purpose
    if not route:
        purpose = _building_subject(purpose)
    if route:
        ctx["subject"] = (
            "主体为室外街巷。用 structure，地面沿Y贯通，中央至少三分之一宽度留空，只在两侧布置沿街构件。不建封闭房屋。"
        )
    failures = []
    check = getattr(run, "check", lambda: None)
    cp = getattr(run, "checkpoint", None)
    key = cp.identity("E", "build", GUIDE, ctx, task) if cp else None
    saved = cp.take(key) if cp else None
    guide = GUIDE
    omitted = None
    repairs = []
    preserved = None
    fit = None
    plan = None if route else context.get("envelopePlan")
    for attempt in (1, 2):
        check()
        resumed = attempt == 1 and saved is not None
        # Count malformed transport envelopes against the same two-call budget.
        # In particular, never silently repeat a length-limited request.
        try:
            reply = (
                saved
                if resumed
                else run.ask("E", "build", guide, ctx, task, retry=False)
            )
        except Invalid as exc:
            if not str(exc).startswith(
                (
                    "模型响应被截断",
                    "模型回复格式错误",
                    "字段不匹配，要求 action arguments",
                )
            ):
                raise
            check()
            failures.append(str(exc)[:200])
            note = "上次响应未完整交付。简短重写，仅6至9条核心指令和一句特征，整份回复不超过600字。用整数和阵列，避免过程说明。"
            guide = (
                GUIDE.replace("10至16条", "6至9条")
                .replace("超过16条", "超过9条")
                .replace("900字", "600字")
                + "\n"
                + note
            )
            ctx = dict(ctx, correction=failures[-1] + "。" + note)
            continue
        check()
        try:
            require(isinstance(reply, dict), "请提交含 parts 的对象")
            form = reply.get("form", "auto")
            require(
                not plan or form == "building",
                "分层规划要求 form=building 和封闭的落地主体",
            )
            require(
                not route or form == "structure",
                "室外街巷须使用 structure，留出中央通路",
            )
            require(
                form in ("building", "structure", "object", "auto"),
                "form 必须为 building、structure 或 object",
            )
            lines, repairs = _prepare(
                reply.get("parts", reply.get("ops")),
                form,
                purpose,
                palette,
                setting,
                size,
            )
            if resumed:
                repairs = reply.get("repairs", repairs)
            mesh, ops, changes, count, mesh_id = _compile(
                lines,
                size,
                form,
                plan=plan if form == "building" else None,
                setting=setting,
            )
            if route:
                _clear_lane(mesh, size)
            feature = reply.get("feature", "")
            feature = feature[:180] if isinstance(feature, str) else ""
            if any(r.get("type") == "completeMass" for r in repairs):
                feature = "沿用原主体尺寸，补建门廊、屋顶和分层采光立面"
        except Invalid as exc:
            repairs = []
            failures.append(str(exc)[:200])
            # Give the repair agent the failed coordinates, not only a generic error.
            previous = reply.get("parts") if isinstance(reply, dict) else None
            # A malformed accessory need not discard a valid independent body.
            # Keep the original principal part and retry the full mesh proof once.
            issue = re.match(r"第(\d+)条指令，", str(exc))
            if (
                attempt == 2
                and preserved is None
                and issue
                and isinstance(previous, list)
                and 8 <= len(previous) <= 24
                and 1 < int(issue[1]) <= len(previous)
            ):
                index = int(issue[1]) - 1
                try:
                    mesh, ops, changes, count, mesh_id = _compile(
                        previous[:index] + previous[index + 1 :],
                        size,
                        form,
                        plan=plan if form == "building" else None,
                        setting=setting,
                    )
                    if route:
                        _clear_lane(mesh, size)
                except Invalid:
                    pass
                else:
                    omitted = index + 1
                    feature = "保留已校验构件，单条无效指令未进入网格"
                    if hasattr(run, "warnings"):
                        run.warnings.append(
                            f"{purpose[:48]}的第{omitted}条构件指令无效，已保留其余实建部分。"
                        )
                    break
            ctx = dict(
                ctx,
                priorParts=previous if len(str(previous)) <= 3600 else None,
                correction=failures[-1]
                + "。保留主体结构，删去远离主体的小件，核对上下构件的接触范围，横梁或拱的两端都要接触立柱。阵列以第一件中心为起点。请重发修正后的完整 parts。",
            )
            continue
        if form == "building" or preserved is not None:
            target = plan["mainSize100"] if plan else reservation(purpose, size)
            if target:
                candidate = dict(
                    version=VERSION,
                    form=form,
                    ops=ops,
                    meshId=mesh_id,
                    sizeM=size,
                    purpose=purpose,
                    feature=feature,
                    envelopePlan=plan,
                )
                room = envelope(candidate, mesh=mesh.buffers()[0])
                fit = bool(
                    form == "building"
                    and room
                    and (not plan or plan["levels"] in room["levels"])
                )
                if not fit and not resumed and (attempt == 1 or preserved is not None):
                    if attempt == 1:
                        preserved = (
                            mesh,
                            ops,
                            changes,
                            count,
                            mesh_id,
                            feature,
                            repairs,
                        )
                    note = (
                        "实测未找到容纳目标层数的封闭主楼。保留题材、风格和标志性构件，重新提交 form=building。"
                        f"主体使用一个落地 box，宽深高各至少 {target}（0到100坐标），底面 Z0。"
                        "将屋顶与设备放在主墙体上方，附翼另做，门前不得设障碍。"
                    )
                    failures.append(note)
                    ctx = dict(ctx, priorParts=ops, correction=note)
                    continue
        if cp and not resumed:
            cp.save(key, dict(feature=feature, parts=ops, form=form, repairs=repairs))
        break
    else:
        if preserved is not None:
            # Failed optional space repair must not discard the first valid design.
            mesh, ops, changes, count, mesh_id, feature, repairs = preserved
            form = "building"
            if cp:
                cp.save(
                    key, dict(feature=feature, parts=ops, form=form, repairs=repairs)
                )
        else:
            repairs = []
            if route:
                form = "structure"
                feature, lines = (
                    "石板巷道与两侧沿街廊架",
                    [
                        "box stone 50 50 .5 100 100 1",
                        "box brick 5 50 45 10 98 90 x 2 90",
                        "column steel 21 10 42 4 4 83 y 5 20",
                        "column steel 79 10 42 4 4 83 y 5 20",
                        "box slate 12 50 85 24 100 6 x 2 76",
                        "gable slate 6 50 95 12 100 10 x 2 88",
                    ],
                )
            elif (
                plan
                or occupied(purpose)
                or _AGRICULTURE.search(re.split(r"[·，,。；;]", purpose, maxsplit=1)[0])
                or _HOUSE.search(re.split(r"[·，,。；;]", purpose, maxsplit=1)[0])
                or _CIVIC.search(re.split(r"[·，,。；;]", purpose, maxsplit=1)[0])
            ):
                form = "building"
                feature, lines = _covered(purpose, palette, plan, size, setting)
            else:
                form = "auto"
                feature, lines = _fallback(purpose, size, palette)
            lines, repairs = _prepare(lines, form, purpose, palette, setting, size)
            mesh, ops, changes, count, mesh_id = _compile(
                lines, size, form, plan=plan, setting=setting
            )
            if hasattr(run, "warnings"):
                run.warnings.append(
                    f"{purpose[:48]}的定制造型未通过，采用{feature}作为替代。原因是{failures[-1]}"
                )
    check()
    fallback = len(failures) == 2 and omitted is None and preserved is None
    record = dict(
        version=VERSION,
        form=form,
        source="fallback"
        if fallback
        else "partial"
        if omitted or any(r["type"] == "completeMass" for r in repairs)
        else "agent",
        omitted=omitted,
        fallback=fallback,
        reason=failures[-1] if fallback else "",
        failures=failures,
        **(dict(repairs=repairs) if repairs else {}),
        **(dict(setting=setting) if historic else {}),
        attempts=attempt,
        purpose=purpose if form == "building" else original,
        **(
            dict(sitePurpose=original)
            if form == "building" and original != purpose
            else {}
        ),
        feature=feature,
        **(dict(interiorFit=fit) if fit is not None else {}),
        **(dict(envelopePlan=plan) if plan and form == "building" else {}),
        sizeM=list(size),
        materials=list(mesh.blocks),
        ops=ops,
        triangles=count,
        adjustments=changes,
        meshId=mesh_id,
        units="m",
        axes="RH ENU -Y front",
        limits="静态外观，指令按各轴百分数拟合。未建室内，未检查结构强度或设备功能。",
    )
    if form == "building" and (fallback or omitted):
        room = envelope(record, mesh=mesh.buffers()[0])
        fit = bool(room and (not plan or plan["levels"] in room["levels"]))
        record["interiorFit"] = fit
    if fit is False and hasattr(run, "warnings"):
        run.warnings.append(
            f"{purpose[:48]}保留了已验证的外观，实测未找到足够容纳目标楼层的室内净区。"
        )
    return mesh, list(size), record


def restore(record):
    """Rebuild from the versioned operation list without model access."""
    require(
        isinstance(record, dict) and record.get("version") in (VERSION, "MapBespoke-1"),
        "定制地标配方版本无效",
    )
    size = record.get("sizeM")
    form = record.get("form", "auto") if record["version"] == VERSION else "legacy"
    mesh, _, changes, count, mesh_id = _compile(
        record.get("ops"),
        size,
        form,
        plan=record.get("envelopePlan"),
        setting=record.get("setting"),
    )
    require(
        record.get("triangles") == count
        and record.get("materials") == list(mesh.blocks)
        and record.get("adjustments") == changes
        and record.get("meshId") == mesh_id,
        "定制地标的实建记录与配方不符",
    )
    return mesh, list(size)
