"""PublicFacade-1. Editable enclosure detailing for multi-building sites.

Local ENU metres. The street faces -Y. The original structural grid, storey
pitch, load-bearing core and door clearance remain authoritative. Roof
equipment is static exterior detail, without shafts or utility simulation.
"""

import re
from math import floor

from . import public_roofs
from .common import fields, require

VERSION = "PublicFacade-1"
GUIDE = """这是公共园区的一栋，结合 publicSite 风格与本栋功能独立选择开间、女儿墙、低坡屋顶或高侧窗。教学和办公需要成组采光，住宿重视分户与遮挡，实验设施重视遮阳与设备区，公共大厅入口突出。普通楼层宜留3.25米以上，剧院主厅至少5米，体育馆主厅至少6.5米，按功能另留约1.5至4米给高窗、分段屋脊或退台顶亭。不要机械套用同一开间、屋顶和古典线脚。优先场地中明确的风格、颜色和楼层要求。"""

# Distinct uses can share a construction system. Classify each occupied
# building by its own name first so adjacent facilities cannot take over.
_TYPES = {
    "housing": r"宿舍|公寓|住宅|客舍|旅馆|宿营|招待所|dormitor|residence|apartment|hostel|lodging",
    "research": r"实验(?!学校|初中|高中|中学|小学|学院)|科研|研究|实训|技术中心|工程中心|工作坊|车间|工坊|生产|厂房|laborator|research|workshop|\blab\b|technical|factory",
    "hall": r"图书|阅览|礼堂|报告厅|展馆|展览|博物|剧院|剧场|影院|美术馆|音乐厅|会堂|会议中心|(?:社区|文体|文化|艺术|会展|教育)(?:园区?)?(?:综合)?(?:主楼|场馆|馆|大楼|展厅|大厅|中心|综合体)|library|museum|gallery|auditorium|theat(?:re|er)|assembly|conference|cultural cent",
    "commons": r"食堂|餐厅|餐饮|活动中心|会所|服务中心|接待中心|游客中心|cafeteria|canteen|dining|restaurant|visitor cent|clubhouse",
    "sport": r"体育馆|运动馆|球馆|游泳馆|训练馆|健身|体育中心|gymnasium|sports hall|arena|aquatic",
    "work": r"教室|教学|教研|教学区|学部|学院楼|教务|综合楼|办公|行政|管理楼|培训|诊疗|门诊|医技|门房|门卫|classroom|teaching|academic|office|administ|training|clinic|gatehouse",
}
_TONES = dict(
    housing="clay",
    research="teal",
    hall="bronze",
    commons="ochre",
    sport="steel",
    work="cobalt",
)
_TRADITIONAL = re.compile(
    r"古典|传统|仿古|民国|中式|古代|木构(?!点缀|装饰|件|细节|线脚)|古风|文艺复兴|中世纪|哥特|巴洛克|维多利亚|复古|traditional|historic|classical|medieval|gothic|victorian",
    re.I,
)
_RESTRICTED = re.compile(
    r"素面|不加装饰|无需装饰|不要雨[棚篷]|不设雨[棚篷]|不开窗|无窗|不设窗|无门|白模|纯色|仅白色|全白|不加颜色|undecorated|unadorned|windowless|monochrome",
    re.I,
)


def select(item, text, plan, shared=None):
    """Select a stable profile once, before the first geometry pass."""
    style = item.get("publicSite")
    if (
        not isinstance(style, str)
        or not style
        or not plan["windows"]
        or not plan["door"]
    ):
        return None
    name = item["name"]
    detail = str(item.get("detail", ""))
    brief = " ".join((style, text, name, detail))
    if (
        _TRADITIONAL.search(brief)
        or _RESTRICTED.search(brief)
        or plan["roof"] == "battlement"
    ):
        return None
    for subject in (name, re.split(r"[，。；,;]", detail, maxsplit=1)[0]):
        for role, pattern in _TYPES.items():
            if re.search(pattern, subject, re.I):
                profile = dict(version=VERSION, role=role)
                if shared and "accent" in shared:
                    profile["sharedAccent"] = True
                return profile
    return None


def validate(spec):
    names = "version role"
    if isinstance(spec, dict) and spec.get("sharedAccent") is True:
        names += " sharedAccent"
    if isinstance(spec, dict) and "roof" in spec:
        public_roofs.validate(spec["roof"])
        names += " roof"
    fields(spec, names)
    require(
        spec["version"] == VERSION
        and isinstance(spec["role"], str)
        and spec["role"] in _TYPES,
        "公共建筑立面类型无效",
    )


def roof_color(spec, item, text, plan, shared=None):
    """Replace the example's clay roof only on unspecified modern flat decks."""
    brief = " ".join((text, item["publicSite"], item.get("detail", "")))
    color = plan["roofColor"]
    if (
        (shared and "roofColor" in shared)
        or plan["roof"] not in ("flat", "parapet")
        or color != "tile"
        or not re.search(r"现代|当代|未来|modern|contemporary|futur", brief, re.I)
        or re.search(
            r"瓦|陶|砖红|暖色|橘|橙|红色|统一色|同色|tile|terracotta|orange|red roof",
            brief,
            re.I,
        )
    ):
        return color
    return dict(
        hall="slate",
        work="mist",
        sport="zinc",
        research="steel",
        commons="paving",
        housing="stone",
    )[spec["role"]]


def opening(role, step, pitch):
    """Keep returns on each side for reveals, fins and existing pilasters."""
    fraction, limit, sill, head = {
        "work": (0.77, 3.2, 0.96, 0.56),
        "research": (0.68, 2.85, 1.10, 0.62),
        "housing": (0.55, 1.58, 1.07, 0.49),
        "hall": (0.79, 3.6, 0.63, 0.43),
        "commons": (0.81, 3.25, 0.69, 0.50),
        "sport": (0.77, 3.35, 1.53, 0.56),
    }[role]
    width = min(fraction * step, limit, step - 0.72)
    low = min(pitch * 0.40, sill)
    if role == "sport" and pitch >= 5.4:
        return width, pitch * 0.54, pitch - head
    return (
        width,
        low,
        min(pitch - head, low + (6.6 if role in ("hall", "commons") else 3.15)),
    )


def decorate(c, panel, role, side, i, u, step, z, width, low, high):
    """Frame one bay without occupying either of the two measured view rays."""
    accent = c.p["accent"]
    tone = accent if c.public_profile.get("sharedAccent") else _TONES[role]
    door = not low
    central = not side and i == c.p["bays"] // 2
    front = not (side % 2)
    h = high - low
    frame = tone if central or role in ("research", "sport") else accent
    # Each element inherits this aperture's editable component path.
    for s in (-1, 1):
        panel(
            "trim",
            frame,
            u + s * (width / 2 + 0.045),
            0.062,
            z + (high + low) / 2 + (0.09 if door else 0),
            0.09,
            0.124,
            h - (0.18 if door else 0),
            0.005,
        )
    if door:
        panel(
            "canopy",
            frame,
            u,
            0.13,
            z + high + 0.107,
            min(step - 0.10, width + 1.63),
            0.26,
            0.214,
            0.012,
        )
        panel(
            "lintel",
            accent,
            u,
            0.072,
            z + high + 0.255,
            min(step - 0.12, width + 0.82),
            0.144,
            0.082,
        )
        if c.pitch > high + 1:
            panel(
                "panel",
                tone,
                u,
                0.07,
                z + (c.pitch + high) / 2 + 0.1,
                min(step - 0.43, width + 0.8),
                0.14,
                c.pitch - high - 0.60,
                0.008,
            )
        return
    # A tall central spine, residential punched openings, clerestories, or
    # grouped ribbon windows share the same strip of structural wall below.
    sill_color = tone if central or role in ("commons", "housing") else accent
    panel(
        "sill", sill_color, u, 0.103, z + low - 0.065, width + 0.23, 0.206, 0.13, 0.008
    )
    header = min(step - 0.43, width + 0.56) if role == "housing" else step - 0.43
    panel("lintel", frame, u, 0.095, z + high + 0.073, header, 0.19, 0.146, 0.008)
    if central or role in ("work", "research", "sport", "commons"):
        band = min(0.47, low - 0.39)
        panel(
            "panel",
            tone if central or role != "work" else accent,
            u,
            0.03,
            z + low - 0.15 - band / 2,
            header,
            0.06,
            band,
            0.004,
        )
    if role in ("research", "hall", "sport") and front:
        for s in (-1, 1):
            panel(
                "fin",
                frame,
                u + s * (width / 2 + 0.129),
                0.124,
                z + (low + high) / 2,
                0.055,
                0.248,
                h,
                0.004,
            )
    if role in ("research", "commons", "sport"):
        # A narrow upper shade leaves the main opening completely clear.
        panel("canopy", accent, u, 0.128, z + high + 0.19, header, 0.256, 0.065, 0.006)
    if low > 2:
        for s in (-1, 1):
            panel(
                "pilaster",
                tone,
                u + s * width * 0.43,
                0.11,
                z + (low - 0.48) / 2,
                0.16,
                0.22,
                low - 1.02,
            )
        panel("panel", accent, u, 0.05, z + 0.46, width * 0.74, 0.10, 0.30)
    if h > 4:
        for s in (-1, 1):
            panel(
                "mullion",
                "bronze",
                u + s * (width + 0.055) / 4,
                -0.11,
                z + low + 0.79 * h,
                (width - 0.055) / 2,
                0.08,
                0.073,
                0.005,
            )
    if width > 2.16:
        for s in (-1, 1):
            panel(
                "mullion",
                "bronze",
                u + s * width * 0.36,
                -0.023,
                z + (low + high) / 2,
                0.042,
                0.046,
                h,
                0.002,
            )


def roof(c, role, z):
    """Use the area inside an existing parapet, never extra building height."""
    w, d, _ = c.size
    if min(w, d) < 5:
        return
    top = z + 0.28
    accent = c.p["accent"]
    # Roof service banks and raised glass monitors have different access
    # footprints. Exclude the outer 0.75 m maintenance strip.
    if role in ("hall", "work", "sport"):
        count = 2 if role == "sport" and d > 9 else 1
        width = min(w - 1.6, w * (0.62 if role == "hall" else 0.44))
        depth = min((d - 2) / count, d * 0.28)
        n = max(2, min(12, round(width / 1.48)))
        for j in range(count):
            y = (j - (count - 1) / 2) * d * 0.43
            c.box("curb", accent, 0, y, top + 0.115, width + 0.19, depth + 0.19, 0.23)
            c.box("panel", "glass", 0, y, top + 0.30, width, depth, 0.14)
            for k in range(n + 1):
                c.box(
                    "roofPost",
                    "steel",
                    width * (k / n - 0.5),
                    y,
                    top + 0.404,
                    0.065,
                    depth + 0.07,
                    0.068,
                    0.006,
                )
    else:
        n = min(5 if role == "research" else 3, max(1, floor((w - 2) / 2.65)))
        for i in range(n):
            x = (i - (n - 1) / 2) * 2.5
            y = d * 0.15
            c.box("curb", "steel", x, y, top + 0.072, 1.94, 1.36, 0.144)
            c.box("panel", "mist", x, y, top + 0.326, 1.84, 1.26, 0.364)
            for k in range(5):
                c.box(
                    "grille",
                    "slate",
                    x + (k - 2) * 0.31,
                    y,
                    top + 0.536,
                    0.15,
                    1.01,
                    0.056,
                    0.004,
                )
