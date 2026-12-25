"""Site-1. ENU metres, XY controls in percent. Store realised controls in WIR."""

import random
import re

import shapely as sh

from wb.common import fields, require

GUIDE = """你是 B，根据需求选择地貌，只返回 {"kind":"plain","axis":"y","river":false,"side":"low","surface":"grass"}。kind 选 plain 平原、hills 丘陵、mountain 山地、coast 海岸。城邦宜平原或丘陵，山林宜山地，海港须海岸。码头和港区可在内河，河谷、运河或河岸聚落若没有开阔水岸依据，使用内陆地貌与河流，不得另建海岸。axis 是河或海岸延伸轴 x 东西或 y 南北。side 为海所在一侧，low 西或南，high 东或北。river 仅明确有河流时为 true。surface 选 grass sand slabs concrete。"""


def base_choice(plan, traits):
    """A recovery proposal only. Apply all ordinary terrain checks before offering it."""
    civic = plan.get("civic", {})
    water = plan.get("waterfront") or {}
    from wb import shore_land

    banks = shore_land.domains(plan.get("openAreas", []))
    river = civic.get("river", False) or "river" in banks
    coast = (
        "shore" in traits
        or "shore" in banks
        or water.get("water") == "shore"
        or (water.get("items") and not river and water["water"] == "any")
    )
    return dict(
        kind="coast" if coast else "hills" if "upland" in traits else "plain",
        river=river,
        axis="x" if plan["size"][0] > plan["size"][1] else "y",
        side="low",
        surface="grass",
    )


def generate(choice, p, seed, *, upland=False):
    fields(choice, "kind axis river side surface")
    kind, axis = choice["kind"], choice["axis"]
    require(
        kind in ("plain", "hills", "mountain", "coast")
        and axis in ("x", "y")
        and choice["side"] in ("low", "high")
        and type(choice["river"]) is bool
        and choice["surface"] in ("grass", "sand", "slabs", "concrete"),
        "地貌参数无效",
    )
    rng = random.Random(seed)
    w, d, h = p["size"]
    span = min(w, d)
    cross = w if axis == "y" else d

    def draw(a, b):
        return round(rng.uniform(a, b), 3)

    def ridges(n, low, high):
        return [
            [draw(3, 97), draw(3, 97), draw(span * 0.13, span * 0.32), draw(low, high)]
            for _ in range(n)
        ]

    hills = []
    if kind == "mountain":
        hills = ridges(5, max(3, h * 0.21), h * 0.56)
    elif kind == "hills":
        hills = ridges(rng.randint(2, 4), 3, max(4, min(h * 0.24, span * 0.07)))
    site = dict(version="Site-1", seed=seed, kind=kind, side=choice["side"])
    site["wave"] = [draw(4, 10), draw(4, 10), draw(0, 6.28), draw(0, 6.28)]
    if kind == "coast":
        site["shorePct"] = [draw(10, 21) for _ in range(9)]
        if upland:
            # Keep each ridge centre inland, independent of shoreline orientation.
            hills = ridges(rng.randint(2, 4), 3, max(4, min(h * 0.24, span * 0.07)))
            for hill in hills:
                inset = max(site["shorePct"]) + hill[2] * 100 / cross
                offset = draw(inset, 97)
                hill[0 if axis == "y" else 1] = (
                    offset if site["side"] == "low" else 100 - offset
                )
    return dict(
        axis=axis,
        surface=choice["surface"],
        hills=hills,
        waterM=draw(6, cross * 0.11) if choice["river"] else 0,
        spine=[draw(41, 59) for _ in range(5)],
        site=site,
    )


def sea(t, w, d):
    site = t.get("site", {})
    if site.get("kind") != "coast":
        return sh.Polygon()
    flip = t["axis"] == "x"
    width, length = (d, w) if flip else (w, d)

    def point(pct, f):
        u = width * (pct if site["side"] == "low" else 100 - pct) / 100
        return (length * f, u) if flip else (u, length * f)

    return sh.Polygon(
        [
            point(0, 0),
            *[point(v, i / 8) for i, v in enumerate(site["shorePct"])],
            point(0, 1),
        ]
    )


def choose(reply, p, text, seed, *, traits=None):
    from .relief import HILL_FEATURES, feature_requirement, validate

    traits = traits or {}
    hills = feature_requirement(text, HILL_FEATURES)
    upland = hills if hills is not None else "upland" in traits
    terrain = generate(reply, p, seed, upland=upland)
    if "shore" in traits:
        require(
            reply["kind"] == "coast", "场地需有开阔水岸，请选 coast，可同时生成陆地山坡"
        )
    if upland:
        require(
            terrain["hills"], "请保留陆地高差，有岸线时选择 coast，否则选择丘陵或山地"
        )
    coast_need = feature_requirement(
        text.lower(),
        r"海岸|海港|海边|海湾|沿海|临海|入海|出海|海面|海洋|coast|seaport|seaside|ocean",
    )
    if re.search(r"不临海|不靠海|不要海|无海岸|不沿海", text):
        coast_need = False
    inland = reply["river"] or re.search(
        r"内河|河岸|河港|河谷|运河|江畔|river|canal", text, re.I
    )
    if coast_need or (
        not inland
        and re.search("港口|harbou?r", text, re.I)
        and coast_need is not False
    ):
        require(reply["kind"] == "coast", "海港需选择海岸")
    elif (
        (inland or coast_need is False)
        and "shore" not in traits
        and not any(a.get("bank") == "shore" for a in p.get("openAreas", []))
        and not re.search("湖岸|湖边|滨湖|湖畔|湖面|lakeside", text, re.I)
    ):
        require(
            reply["kind"] != "coast",
            "没有开阔水岸依据。内河码头使用内陆地貌，不能额外生成海岸",
        )
    coast = re.search("([东西南北])(?:侧|边|面|部)?(?:临海|靠海|是海|为海|海岸)", text)
    if coast and reply["kind"] == "coast":
        axis, side = {
            "西": ("y", "low"),
            "东": ("y", "high"),
            "南": ("x", "low"),
            "北": ("x", "high"),
        }[coast[1]]
        require(
            (reply["axis"], reply["side"]) == (axis, side),
            "海岸方向不符，应取 " + axis + " " + side,
        )
    if re.search("曲流|蜿蜒|弯曲河道|河道弯曲", text):
        terrain["spine"][1:4] = [41, 59, 41] if seed % 2 else [59, 41, 59]
    for group in re.findall(
        r"((?:[东西][南北][和及与、或]*)+)(?:有|设有|布置|是|各有)?(?:绿色|的|两处|两座|两片|两侧)*(?:山坡|山丘|丘陵)",
        text,
    ):
        positions = re.findall(r"([东西])([南北])", group)
        if terrain["hills"]:
            while len(terrain["hills"]) < min(4, len(positions)):
                terrain["hills"].append(terrain["hills"][0].copy())
        for hill, (x, y) in zip(terrain["hills"], positions):
            hill[0] = (50 if x == "东" else 0) + hill[0] / 2
            hill[1] = (50 if y == "北" else 0) + hill[1] / 2
    return validate(terrain, p, text)
