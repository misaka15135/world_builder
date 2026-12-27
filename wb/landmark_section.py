"""LandmarkSection-1. Programme, stepped floor plates and circulation, ENU metres."""

import re
from math import ceil

from .common import require, vector

STRATEGIES = ("cascade", "podium", "pavilion", "courtyard")
ROUTES = ("escalators", "atrium", "gallery")
SECTION_GUIDE = (
    "建筑剖面另给 massing 和 circulation。按场地、日照、入口和使用人群独立选型，"
    "massing 可选 cascade 向南逐级花园退台，podium 基座和后退的上部，"
    "pavilion 双侧收分主馆，courtyard 朝北退台与南侧深门廊。"
    "circulation 可选 escalators 共享中庭与成对静态扶梯，atrium 通高采光中庭与回廊，"
    "gallery 连续平层通廊。多层另配两侧直跑楼梯。公共客流跨层频繁时优先扶梯，"
    "安静阅览和展览考虑采光庭，需隔离的单元或传统建筑不应强加现代设备。"
    "楼板开洞与露台会占用面积，不能把整个建筑投影作为室内使用面积。"
)
NO_CORE = r"(?:不要|不用|禁止|不设|不做|取消|没有|无|去掉|移除|不需要|不加|避免|不建)(?:任何|设置|建造|安装|采用|自动|挑空|通高|中央|大|的)*"
COURT = r"(?:中庭|天井|挑空大厅|atrium)"
MOTOR = r"(?:自动扶梯|扶梯|滚梯|escalators?)"


def choice(text, program, suggestion=None):
    """The brief takes precedence over agent preferences and local defaults."""
    suggestion = suggestion or {}
    form = suggestion.get("massing")
    for pattern, key in (
        (r"逐层退|阶梯式|层层退|层叠|梯田|错落退|花园露台", "cascade"),
        (r"基座|裙楼", "podium"),
        (r"两侧退|双向退|前后退", "pavilion"),
        (r"北退|北侧退|深门廊", "courtyard"),
    ):
        if re.search(pattern, text):
            form = key
            break
    route = suggestion.get("circulation")
    has_motor = bool(re.search(MOTOR, text, re.I))
    deny_motor = bool(re.search(NO_CORE + MOTOR, text))
    deny_court = bool(re.search(NO_CORE + COURT, text))
    modern = not re.search(r"古代|中世纪|民国初年|古典时期|古罗马|传统木构|古风", text)
    if route not in ROUTES:
        kits = {a["kit"] for f in program["floors"] for a in f["activities"]}
        public = {
            "ticketBooth",
            "retailAisle",
            "cinemaScreen",
            "garmentRail",
            "boothDining",
            "boutiqueDisplay",
            "waitingBench",
            "displayCase",
        }
        closed = {"bed", "examBed", "lab", "storageRack"}
        route = (
            "gallery"
            if kits and kits <= closed
            else "escalators"
            if modern and len(public & kits) >= 2
            else "atrium"
        )
    if has_motor and not deny_motor:
        route = "escalators"
    elif re.search(COURT, text, re.I) and route == "gallery":
        route = "atrium"
    if deny_court or re.search(r"完整楼板|不挑空|只要直跑|不留洞", text):
        route = "gallery"
    if route == "escalators" and (deny_motor or (not modern and not has_motor)):
        route = "atrium"
    if not program["interior"] or len(program["floors"]) < 2:
        route = "gallery"
    result = dict(circulation=route)
    if form in STRATEGIES:
        result["massing"] = form
    if re.search(r"保持方盒|矩形直墙|不退台|不要退台|不做退台|不要错层", text):
        result["straight"] = True
    return result


def allocate(program):
    """Allow for public galleries and setbacks before the road layout is fixed."""
    if min(program["sizeM"][:2]) >= 24 and not program.get("explicitM", [None] * 3)[2]:
        height = round(min(4.5, max(2.6, program["pitchM"] * 0.68)), 2)
        program["roofAllowanceM"] = height
        program["sizeM"][2] = round(program["sizeM"][2] + height, 3)
    if program.get("specifiedArea") or program.get("fixedFootprint"):
        return
    if program["section"]["circulation"] == "gallery":
        return
    # Size for two usable wings, even on the most recessed storey. Preserve
    # programmer/user area claims, budget the largest scheduled floor first.
    ratio = program["aspect"]
    width, depth, _ = program["sizeM"]
    plate = max(program["plateM2"], width * depth)
    need = max((f["areaM2"] for f in program["floors"]), default=0)
    for _ in range(36):
        width = 2 * ceil((plate * ratio) ** 0.5 / 2)
        depth = 2 * ceil(plate / width / 2)
        usable = (width - 9) * (depth * 0.74 - 3 - min(18, depth * 0.16 + 6))
        if depth >= 50 and usable >= need:
            break
        plate *= 1.06
    program["sizeM"][:2] = [width, depth]
    program["grossM2"] = round(width * depth * program["levels"], 2)


def design(landmark, size, p, pitch, daylight, *, interior=True, retained=None):
    """Resolve a real, centred opening against the shallowest usable terrace."""
    from . import landmark_skin

    section = landmark.get("section", {})
    if p["roof"] not in ("parapet", "flat") or not p["windows"] or not p["door"]:
        return None
    n = p["levels"]
    mass = (
        None
        if section.get("straight")
        else landmark_skin.massing(
            size, n, landmark["facade"], daylight, strategy=section.get("massing")
        )
    )
    if retained is not None:
        mass = retained
    if not mass:
        mass = dict(
            version="LandmarkMassing-1",
            insetsM=[[0, 0] for _ in range(n)],
            strategy="straight",
        )
    flow = section.get("circulation", "gallery")
    result = dict(mass, circulation="gallery")
    result.pop("gallery",None)
    result.pop("courtM", None)
    result.pop("loopM", None)
    if retained is None:
        extra = min(landmark.get("roofAllowanceM", 0), max(0, (pitch - 3.3) * n))
        if extra > 0:
            result["extraRoofM"] = round(extra, 4)
        pitch = clear_pitch(pitch, n, result)
    if interior and n > 1 and min(size[:2]) >= 36 and flow in ("escalators", "atrium"):
        from .landmark_atrium import fits

        south, north = map(max, zip(*mass["insetsM"]))
        # Include a 2.5–3.5 m loop outside the balustrade, with a usable
        # room band between the loop and each stepped exterior wall.
        walk = round(min(3.5, max(2.7, size[1] * 0.043)), 2)
        margin = size[1] / 2 - max(south + 2.23, north + 0.76) - walk - 6
        y = min(14.0, max(8, size[1] * 0.165), 2 * margin)
        x = min(
            size[0] - 2 * (9 + walk),
            max(14.0, 1.8 * pitch + 3.4, min(28, size[0] * 0.285)),
        )
        if y >= 6 and x >= 12:
            x, y = round(x, 2), round(y, 2)
            powered = flow == "escalators" and fits(pitch, x, y)
            result.update(
                courtM=[x, y],
                gallery="Gallery-1",
                loopM=walk,
                circulation="escalators" if powered else "atrium",
            )
    if (
        result["strategy"] == "straight"
        and "courtM" not in result
        and not result.get("extraRoofM")
    ):
        return None
    validate(result, size, n, pitch)
    return result


def clear_pitch(pitch, n, mass):
    from .common import number

    if not mass:
        return pitch
    extra = mass.get("extraRoofM", 0)
    require(
        number(extra, 0, 5) and pitch - extra / n >= 2.8 - 1e-6, "扣除采光顶后层高不足"
    )
    return pitch - extra / n


def revised(landmark, recipe, plan, pitch, text):
    """Re-cut interior slabs only. Keep the accepted roof and the street facade."""
    managed = recipe.get("landmarkMassing")
    if (
        not landmark
        or recipe.get("landmarkFacade") in (None, "retained")
        or (
            recipe.get("strategy", {}).get("facade", "plain") != "plain"
            or recipe.get("skyPorts")
        )
    ):
        return managed
    if recipe["plan"]["rooms"] and not re.search(
        r"中庭|挑空|扶梯|滚梯|atrium|escalator", text, re.I
    ):
        return managed
    section = choice(text, dict(landmark, interior=True))
    if (
        managed
        and managed.get("circulation") == "escalators"
        and not re.search(NO_CORE + MOTOR, text)
    ):
        if section["circulation"] == "atrium":
            section["circulation"] = "escalators"
    result = design(
        dict(landmark, section=section),
        recipe["sizeM"],
        plan,
        pitch,
        recipe.get("landmarkDaylight"),
        retained=managed or {},
    )
    if result and "roofSource" not in result:
        result["roofSource"] = managed
    return result


def validate(mass, size, n, pitch):
    require(
        isinstance(mass, dict)
        and mass.get("version") == "LandmarkMassing-1"
        and mass.get("strategy") in (*STRATEGIES, "straight")
        and mass.get("circulation") in ROUTES
        and isinstance(mass.get("insetsM"), list)
        and len(mass["insetsM"]) == n
        and all(vector(v, 2, 0, size[1] * 0.21) for v in mass["insetsM"]),
        "建筑退台与楼层不匹配",
    )
    if mass["circulation"] == "gallery":
        require("courtM" not in mass, "平层交通不能同时开设中庭洞口")
        return
    from .common import number
    from .landmark_atrium import fits

    require(
        n >= 2
        and number(mass.get("loopM"), 2.5, 5)
        and vector(mass.get("courtM"), 2, 6, max(size)),
        "中庭开口或环廊尺寸无效",
    )
    x, y = mass["courtM"]
    g = mass["loopM"]
    require(
        x + 2 * g + 8 < size[0]
        and y + 2 * (g + 3 + max(max(v) for v in mass["insetsM"])) < size[1]
        and (mass["circulation"] != "escalators" or fits(pitch, x, y)),
        "中庭和跨层交通超出楼板净区",
    )


def bounds(region, mass, level):
    if not mass:
        return region
    left, front, right, rear = region
    south, north = mass["insetsM"][level - 1]
    return [left, round(front + south, 6), right, round(rear - north, 6)]


def ranges(mass):
    if mass and mass.get("courtM"):
        return round(mass["courtM"][1] / 2 + mass["loopM"], 4)
    return 0


def check_room(r, c, j):
    a, b, d, e = r["boundsM"]
    s, n = c.landmark_massing["insetsM"][j]
    ring = ranges(c.landmark_massing)
    require(
        -c.x <= a < d <= c.x
        and -c.y + s <= b < e <= c.y - n
        and (not ring or e <= -ring or b >= ring),
        "分室越过退台外墙或中庭回廊 " + r["id"],
    )


def areas(size, mass):
    """Projected floor plates minus upper voids. Includes walls and stair cores."""
    w, d, _ = size
    x, y = mass.get("courtM", (0, 0))
    return [
        round(w * (d - a - b) - (x * y if i else 0), 2)
        for i, (a, b) in enumerate(mass["insetsM"])
    ]
