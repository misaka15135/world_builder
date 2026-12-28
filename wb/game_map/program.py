"""MapProgram-1. Resolve a site brief before allocating streets and mesh budgets."""

import re

from wb.common import fields, require

SETTINGS = dict(
    preindustrial="前工业时代", contemporary="近现代", futuristic="未来", mixed="跨时代"
)
STYLES = dict(
    fortified="防御城塞", palace="宫殿建筑群", cloister="围合院落", campus="开放组团"
)

BRIEF = """
custom 还要给 setting，按整个聚落的时代选 preindustrial 前工业、contemporary 近现代、futuristic 未来或 mixed 有意混搭。旧时代聚落不用现代商业塔、信号灯、汽车或高架。写出每个分区实际要建造的主要实体，避免用通往某处的道路替代该实体。农田等开阔区以临近的单件设施作为主体。用户要求的入口或桥头可合并到所在地点。
若主地标由多个建筑围合出可以实际穿过的院子，必须用 custom，并额外给出顶层 compound:{role:该区编号,style:组团类型,courts:连续院落数1或2,high:是否位于显著高地的布尔值}。style 选 fortified 防御建筑群、cloister 修道院或回廊庭院、palace 宫殿群、campus 现代独立主楼与侧翼。只给最重要的一个组团。以其主楼为一个地点，东西翼楼、门楼、院子和围墙与主楼同区，不能另列为独立地点。普通单体、遗址、广场和整个街区不用 compound。"""

_PERIOD = re.compile(
    r"中世纪|文艺复兴|前工业|封建时代|古罗马|古希腊|古代|明清时期|维京时代|\b(?:medieval|renaissance|pre[- ]?industrial|feudal|antiquity)\b",
    re.I,
)
_MIX = re.compile(
    r"混搭|跨时代|穿越|蒸汽朋克|赛博|未来|现代|当代|cyber|steampunk|modern|futur", re.I
)
_TYPES = dict(
    fortified=r"城堡|城塞|要塞|主堡|堡垒|城寨|castle|fortress|citadel",
    cloister=r"修道院|修院|禅院|寺院|回廊庭院|monastery|abbey|cloister",
    palace=r"王宫|皇宫|宫殿群|宫城|royal palace|palace complex",
)
_HIGH = re.compile(
    r"山顶|山巅|山丘顶|丘顶|制高点|高地上|山脊上|hilltop|summit|atop", re.I
)
_DOUBLE = re.compile(
    r"(?:两|二|双|2)(?:级|重|层|进|座|个|道)?(?:庭院|院落|院子)|外(?:庭|院).{0,25}内(?:门|院|庭)|two courtyards",
    re.I,
)
_NEG = re.compile(
    r"(?:没有|不建|去掉|不要|不含|禁止|不设|无需|避免|无|\bno\b|\bwithout\b)[^，。；、,\n.]{0,18}",
    re.I,
)


def settlement(text):
    """A settlement-scale journey to an architectural ensemble."""
    if re.search(
        r"室内|内景|内部|沙盘|模型摆件|插画|桌游|海报|引水渠|护城河|运河|浮岛|禁建|不建|不要|无路|不设|无需|indoors?|interior|diorama|poster|no roads?|canal",
        text,
        re.I,
    ):
        return False
    if not re.search(
        r"城镇|小镇|城区|市镇|古城|城市|村镇|园区|聚落|\b(?:town|city|settlement|campus)\b",
        text,
        re.I,
    ):
        return False
    if not re.search(
        r"从[^。]{1,45}(?:至|到|经|通往)|沿着?.{1,40}(?:通往|抵达)|\bfrom\b.{1,84}\bto\b",
        text,
        re.I | re.S,
    ):
        return False
    if re.search(r"(?:\d+(?:\.\d+)?)\s*(?:米|[mM]\b|[×xX*])", text):
        return False
    return bool(
        re.search(
            "|".join(_TYPES.values()) + r"|建筑群|宫殿|研究中心|courtyard complex",
            text,
            re.I,
        )
    )


def infer(p, text):
    """Backfill older planner replies. Never infer a compound from a road name alone."""
    clean = _NEG.sub("", text)
    historic = bool(_PERIOD.search(clean) and not _MIX.search(clean))
    require(
        p["theme"] == "custom" or not historic,
        "明确的历史聚落须用 custom 和 preindustrial",
    )
    if p["theme"] != "custom":
        return p
    if historic:
        p.update(setting="preindustrial", viaduct=False)
    elif "setting" not in p and _PERIOD.search(p["style"]) and not _MIX.search(text):
        p.update(setting="preindustrial", viaduct=False)
    comp = p.get("compound")
    if not comp and not re.search(r"废墟|遗址|模型摆件|ruins", clean, re.I):
        scores = []
        for style, pattern in _TYPES.items():
            if not re.search(pattern, clean, re.I):
                continue
            for row in p["districts"]:
                name, purpose = row["name"], row["purpose"]
                score = 3 * bool(re.search(pattern, name, re.I)) + 2 * bool(
                    re.search(pattern, purpose[:14], re.I)
                )
                if score:
                    score += len(
                        re.findall(
                            r"主堡|门楼|庭院|院落|主殿|围墙|wing|courtyard",
                            purpose,
                            re.I,
                        )
                    )
                    scores.append((score, row["role"], style))
        if scores:
            _, role, style = max(scores)
            comp = p["compound"] = dict(role=role, style=style, courts=1, high=False)
    if comp:
        # Wing meshes already have separate identities inside the parcel.
        # Do not dispatch two more remote landmarks for the same wings.
        sites = [
            d
            for d in p["districts"]
            if d["role"] == comp["role"]
            or not re.fullmatch(
                r"(?:东|西|左|右)(?:侧|部)?[^，。]{0,10}(?:翼楼|翼馆|侧翼|配楼|厢房)|(?:east|west|left|right) (?:\w+ )?wing",
                d["name"],
                re.I,
            )
        ]
        if 3 <= len(sites) < len(p["districts"]):
            owner = next(d for d in sites if d["role"] == comp["role"])
            for i, d in enumerate(sites, 1):
                d["role"] = f"zone{i}"
            comp["role"] = owner["role"]
            p["districts"] = sites
        pattern = _TYPES.get(comp["style"], "主楼|建筑群|园区")
        if re.search(
            r"(?:中央|正中|中心位置|中心高地)[^。；.\n]{0,30}(?:" + pattern + ")",
            clean,
            re.I,
        ):
            next(d for d in p["districts"] if d["role"] == comp["role"])["siting"] = (
                "center"
            )
        if _DOUBLE.search(clean):
            comp["courts"] = 2
        if _HIGH.search(clean) and re.search(
            r"(?:山顶|山巅|山丘顶|丘顶|制高点|高地上|山脊上|hilltop|summit|atop)[^。；.\n]{0,40}(?:"
            + _TYPES.get(comp["style"], "主楼|建筑群")
            + ")",
            clean,
            re.I,
        ):
            comp["high"] = True
    return validate(p)


def source(zone):
    if "model" in zone:
        return zone["model"].get("source", "agent")
    return next(
        (key for key in ("precinct", "plaza", "gateway") if key in zone), "catalogue"
    )


def validate(p):
    if "setting" in p:
        require(
            isinstance(p["setting"], str) and p["setting"] in SETTINGS,
            "自定义年代须为 preindustrial、contemporary、futuristic 或 mixed",
        )
        require(
            p["setting"] != "preindustrial" or not p["viaduct"],
            "前工业时代不使用现代高架，需要混搭时请选择 mixed",
        )
    if "compound" in p:
        c = p["compound"]
        fields(c, "role style courts high")
        require(
            c["role"] in [d["role"] for d in p["districts"]]
            and isinstance(c["style"], str)
            and c["style"] in STYLES
            and type(c["high"]) is bool
            and type(c["courts"]) is int
            and c["courts"] in (1, 2),
            "主建筑群需给出有效的 role、style、courts（1或2）、high（布尔）",
        )
        require(
            not (p.get("setting") == "preindustrial" and c["style"] == "campus"),
            "历史建筑群请选择 fortified、cloister 或 palace",
        )
    return p


def description(p):
    out = {}
    if p.get("setting"):
        out["时代"] = SETTINGS[p["setting"]]
    if c := p.get("compound"):
        name = next(d["name"] for d in p["districts"] if d["role"] == c["role"])
        out["预留建筑群"] = f"{name} · {STYLES[c['style']]} · {c['courts']} 进院落" + (
            " · 高台" if c["high"] else ""
        )
    return out


def palette(p, colors):
    if p.get("setting") != "preindustrial":
        return colors
    return [
        k
        for k in colors
        if not k.startswith("neon_") and k not in {"asphalt", "steel", "chrome"}
    ]


def treatment(p, row, text):
    climate = text + " " + p.get("style", "")
    green = not re.search(
        r"荒凉|干旱|沙漠|荒漠|冻土|积雪|冰雪|火星|月球|无植被|无绿化|盐碱|全铺装|硬化地面|desert|arid|barren|snow|tundra|lunar|martian|no vegetation",
        climate,
        re.I,
    )
    if (
        green
        and p.get("setting")
        and (p.get("layout") == "campus" or p.get("setting") == "preindustrial")
    ):
        if row["ground"] not in ("turf", "sward", "hay", "loam"):
            row["ground"] = "turf"
        if not re.search(
            r"不种树|没有树|不要树|无树|光秃|treeless|no trees", climate, re.I
        ):
            row["flora"] = list(dict.fromkeys([row["trees"], "scrub", *row["flora"]]))[
                :4
            ]
        if p.get("layout") == "campus" and not re.search(
            r"土路|沙土|沙滩|dirt road|sand path", climate, re.I
        ):
            row["trail"] = (
                row["surface"]
                if row["surface"] in ("limestone", "paving", "stone", "asphalt")
                else "paving"
            )
    if p.get("setting") == "preindustrial":
        ok = palette(p, [v for v in row.values() if isinstance(v, str)])
        for k, alt in dict(
            ground="sward",
            soil="loam",
            surface="stone",
            trail="limestone",
            cap="slate",
            rock="stone",
            accent="clay",
            counter="cream",
        ).items():
            if row[k] not in ok:
                row[k] = alt
        if row["accent"] == row["counter"]:
            row["counter"] = "stone" if row["accent"] != "stone" else "clay"
        if green and re.search(
            r"果园|牧场|农田|草地|牧草|草甸|orchard|meadow|pasture", text, re.I
        ):
            row["ground"] = "sward"
    return row
