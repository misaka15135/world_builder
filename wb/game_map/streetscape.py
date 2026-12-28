"""MapStreets-1. Select era-compatible secondary assets for custom WIR districts."""

import re

GABLED = frozenset(("guildHouse", "guildShop", "guildHall", "croft"))
TRADITIONAL = GABLED | {"eaveHouse", "terraceHouse"}
AGRICULTURE = frozenset(("fieldPlot", "orchardPlot"))
_HISTORIC = TRADITIONAL | {
    "fieldPlot",
    "orchardPlot",
    "oak",
    "pine",
    "palm",
    "scrub",
    "cactus",
    "rock",
    "spire",
    "stall",
    "bench",
    "fence",
    "wagon",
    "cabin",
    "barn",
    "cargo",
    "guidepost",
    "logPile",
    "camp",
    "hitch",
}


def kinds_for(p, kinds):
    """Constrain the vocabulary before asking the agent to design a district."""
    era = p.get("setting")
    if era == "preindustrial":
        form = _form(p.get("style", ""))
        allowed = _HISTORIC
        if form == "gabled":
            allowed = allowed - {"eaveHouse", "terraceHouse"}
        elif form:
            allowed = allowed - TRADITIONAL | {form}
        return {k: v for k, v in kinds.items() if k in allowed}
    if not era:
        return {k: v for k, v in kinds.items() if k not in TRADITIONAL | AGRICULTURE}
    return dict(kinds)


def _form(style):
    """Honor explicit roof construction before inferring any occupation."""
    if re.search(r"平屋顶|平顶|夯土|土坯|白色方屋|adobe|flat.roof", style, re.I):
        return "terraceHouse"
    if re.search(
        r"深檐|飞檐|斗拱|歇山|悬山|瓦当|町屋|江南|中式|日式|汉唐|明清|deep eaves",
        style,
        re.I,
    ):
        return "eaveHouse"
    if re.search(
        r"木骨架|半木|陡坡顶|尖顶|山墙|欧洲|欧式|中欧|北欧|西欧|东欧|哥特|罗曼式|巴洛克|德式|法式|英式|europe|gothic|half.timber|gable",
        style,
        re.I,
    ):
        return "gabled"
    return None


def fit_zone(p, d, row):
    """Recover missing street uses from district intent, without filling open land."""
    if not p.get("setting"):
        return row
    allowed = kinds_for(p, dict.fromkeys(row["objects"]))
    uses = f"{d['name']} {d['purpose']}".casefold()
    rural = re.search(
        r"农田|耕地|田园|农庄|田野|农场|麦田|农舍|农耕|庄稼|farmland|farmstead|cropland",
        uses,
    )
    village = re.search(r"村庄|村落|村舍|乡村|村镇|village|hamlet", uses)
    trade = re.search(
        r"商街|商业街|市集|集市|商贸|商铺|集镇|市场|店铺|bazaar|market|shops", uses
    )
    craft = re.search(r"作坊|工坊|手工业|匠人|工匠|workshop|artisan", uses)
    homes = re.search(
        r"民居|住宅|居民区|街屋|街坊|居住|老城|城区|街区|城镇|小镇|housing|residential|town|tenements",
        uses,
    )
    support = []
    if re.search(
        r"无人|荒芜|废弃|遗址|禁建|不建|不设|不含|不要|独栋|孤立|仅有|abandoned|uninhabited|ruins|isolated",
        uses,
    ):
        row["objects"] = list(allowed)
        return row
    if rural:
        support.append("fieldPlot")
    if re.search(r"果园|果林|果树|orchard|grove of fruit", uses):
        support.append("orchardPlot")
        rural = True
    if p["setting"] == "preindustrial":
        form = _form(p.get("style", "")) or next(
            (k for k in allowed if k in ("eaveHouse", "terraceHouse")), None
        )
        if form in ("eaveHouse", "terraceHouse"):
            if rural or village or craft or trade or homes:
                support.append(form)
        else:
            if rural or village:
                support.append("croft")
            if craft:
                support.append("guildHall")
            if trade:
                support.append("guildShop")
            if homes or trade or craft or village:
                support.append("guildHouse")
    if support and not (rural or village) and row["grouping"] == "scatter":
        row["grouping"] = "avenue"
    row["objects"] = list(dict.fromkeys([*support, *allowed]))[:6]
    return row
