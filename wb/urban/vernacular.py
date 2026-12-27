"""Traditional exterior assemblies. Unit footprints are scaled to ENU metres."""

from collections import Counter
from math import dist

from wb.common import fields, require

from . import farmstead
from .forms import Shapes

MOBILITY = """单独核对原话所处时代的日常街道交通条件，不设计建筑。返回 {"mobility":"unknown","quote":""}。
判断的是汽车、沥青公路和电气化街景是否已普及，不能以工业化、工厂、铁路、机械或技术发达作为现代公路的证据。
以步行、驮运、马车为主或处于汽车普及前（包括早期机械工业时代）选 pedestrian。明确现代机动车社会选 motor。
只借用历史建筑风格的现代城市按实际交通时代，多时代共存、未说明时代或无充分依据选 unknown。禁止从行业或地貌推断时代。
quote 逐字摘录能判断时代或交通方式的原文，不超过64字，unknown 用空字符串。"""


PATTERN = """ 仅判断聚落规模和分布。只返回 {"rural":null} 或 {"rural":{"quote":"尺度原文","homes":10,"clusters":2,"pattern":"grouped","nearLand":""}}，不要返回交通、房屋设计或其他字段。大型或密集城镇、明确机动车路网、无乡野规模依据时填 null。小型聚落、自然环境中的小镇或分散农户在没有要求城市车行道路时使用 rural 对象，必须包含 quote、homes、clusters 三项。quote 逐字引用原文中的尺度或空间环境。homes 是普通背景住宅上限（整数1–180），clusters 是聚居组团数（整数1–6）。依据产业、山水和聚落规模独立决定两者，不含用户指定建筑。城镇名称或时代不决定规模。"""


PATTERN += """ rural 非空时请增加 pattern 空间格局和 nearLand 邻接用地。pattern 取 grouped 成簇、scattered 分散留空、linear 沿街成带。根据原文和住宅间隔需要决定，明确要求零散分布时不要选成簇。nearLand 仅在原话要求住宅邻近某片用地时从 areas 中抄写其 name，其余为空字符串。若只点名少量住宅，以这些民居作为住宅总量，不能另加背景住宅。小聚落的住宅数量按户数线索、生产规模与空间需求估算，不要以统一户数套用。"""


PATTERN += """ 另在 rural 内加两个可选字段。watercourse 为要求实际河道、溪流或河岸作业的逐字原文（包括依水动力生产的场地），仅有地名、干河床、池塘或海岸则留空。common 标明一组住宅围合的公共中心，tree 为一棵树、well 为水井、court 为公共空地。没有明确围合要求填空字符串。存在围合时 pattern=grouped、clusters=1，quote 必须包含围合依据。若围合的公共空地已被列为 areas 中的一块露天用地，另给 commonArea 指明同一用地的完整 name，改交住宅组团建造。独立作业地、树林或其他邻近地块不填。"""


def rural(row, text):
    if row is None:
        return None
    require(isinstance(row, dict), "聚落尺度应为对象")
    fields(
        row,
        "quote homes clusters"
        + (" pattern" if "pattern" in row else "")
        + (" nearLand" if "nearLand" in row else "")
        + (" common" if "common" in row else "")
        + (" commonArea" if "commonArea" in row else "")
        + (" watercourse" if "watercourse" in row else ""),
    )
    require(
        row.get("pattern", "grouped") in ("grouped", "scattered", "linear")
        and isinstance(row.get("nearLand", ""), str)
        and len(row.get("nearLand", "")) <= 40,
        "核对聚落分布方式和相邻用地",
    )
    require(
        isinstance(row["quote"], str)
        and 0 < len(row["quote"].strip()) <= 72
        and row["quote"] in text
        and type(row["homes"]) is int
        and 1 <= row["homes"] <= 180
        and type(row["clusters"]) is int
        and 1 <= row["clusters"] <= 6,
        "核对聚落规模、组团数及原文",
    )
    area = row.get("commonArea", "")
    require(
        isinstance(area, str)
        and len(area) <= 40
        and (not area or row.get("common") == "court"),
        "只有围合公共空地可指定同一露天用地",
    )
    river = row.get("watercourse", "")
    common = row.get("common", "")
    require(
        isinstance(river, str)
        and len(river) <= 96
        and river in text
        and (not river or river.strip()),
        "水系依据须逐字引用原话或留空",
    )
    require(
        common in ("", "tree", "well", "court")
        and (
            not common
            or (row.get("pattern", "grouped") == "grouped" and row["clusters"] == 1)
        ),
        "核对住宅共享中心与组团数",
    )
    return row


OVERLAP = """请判断 inventory 中每条建筑是不是普通住宅。系统已经根据 basis 预订了 homes 栋民居。若用户只要求一批住宅，无论命名、材质或地理修饰词如何变化，再按地标建同样数量的住宅将导致总量翻倍。找到这批普通住宅时返回 {"sameHomes":[{"index":清单中的整数编号,"quote":"从 basis 逐字摘录含数量和住宅类型的原文"}]}。只有明确独立需求或不确定时才返回 {"sameHomes":[]}。与住宅同数的工坊、独立公共设施、另列的特殊建筑、另一个组团都不算重复。没有明确数量依据、含义不明时保留，不能只因数字相等就认定。"""


def reconcile_homes(run, propose, text, rural, plan):
    """Resolve a whole-group duplicate before the user reviews the inventory."""
    if not rural or plan.get("civic", {}).get("roundWall"):
        return plan
    rows = plan["landmarks"]
    candidates = {
        i: a
        for i, a in enumerate(rows)
        if a["type"] == "building"
        and a["count"] == rural["homes"]
        and not a.get("use")
        and not a.get("nearby")
    }
    if not candidates:
        return plan

    def validate(answer):
        fields(answer, "sameHomes")
        matches = answer["sameHomes"]
        require(
            isinstance(matches, list) and len(matches) <= 1, "仅核对一组确定重复的住宅"
        )
        if not matches:
            return None
        match = matches[0]
        fields(match, "index quote")
        i, quote = match["index"], match["quote"]
        require(
            type(i) is int
            and i in candidates
            and isinstance(quote, str)
            and quote.strip()
            and quote in rural["quote"]
            and quote in text,
            "核对重复住宅编号及对应住宅原文，证据不足时留空",
        )
        return match

    match = propose(
        run,
        "A",
        "propose",
        OVERLAP,
        dict(
            intent=text,
            homes=rural["homes"],
            basis=rural["quote"],
            inventory=[dict(index=i, **a) for i, a in candidates.items()],
        ),
        validate,
        alternative=lambda _: None,
    )
    if not match:
        run.log("homes_distinct", candidates=list(candidates))
        return plan
    i = match["index"]
    run.log(
        "homes_overlap",
        name=rows[i]["name"],
        homes=rural["homes"],
        basis=match["quote"],
    )
    return dict(plan, landmarks=rows[:i] + rows[i + 1 :])


def settlement(row, text, areas=()):
    fields(row, "rural")
    value = rural(row["rural"], text)
    if value and value.get("commonArea"):
        require(
            any(a["name"] == value["commonArea"] and a["use"] == "yard" for a in areas),
            "公共空地须抄写同一露天场地名，无则留空",
        )
    return value


def mobility(row, text):
    fields(row, "mobility quote" + (" rural" if "rural" in row else ""))
    kind, quote = row["mobility"], row["quote"]
    require(
        kind in ("unknown", "pedestrian", "motor")
        and isinstance(quote, str)
        and (
            quote == ""
            if kind == "unknown"
            else 0 < len(quote.strip()) <= 64 and quote in text and len(quote) <= 64
        ),
        "交通条件必须提供时代或交通原文，无依据选 unknown 并清空 quote",
    )
    if "rural" in row:
        if kind == "motor":
            row.pop("rural")
        else:
            rural(row["rural"], text)
    return row


def resolve_mobility(traits, decision):
    """A stated transport period takes precedence over architectural appearance."""
    resolved = dict(traits)
    if decision["mobility"] == "pedestrian":
        resolved["historic"] = decision["quote"]
    elif decision["mobility"] == "motor":
        resolved.pop("historic", None)
    return resolved


USES = dict(
    keep="层叠式天守",
    mine="矿井与提升架",
    court="院落与门洞",
    temple="柱廊神庙",
    bath="浴场与穹顶",
    mosque="礼拜厅与宣礼塔",
    tower="独立塔楼",
    press="压榨场与储桶",
    stable="大门兽舍与围场",
    dragon_stable="带龙模型的兽舍与围场",
    shop="木构店铺与檐廊",
    vineyard="葡萄架与田间步道",
)
# These are optional assemblies. The planner may specify any other building
# by name and let the envelope designer choose its massing and materials.
LANDMARKS = {**farmstead.USES, **USES}
NEARBY = ("court", "shop", "stable", "vineyard")
GUIDE = (
    " 按用户描述选择代表性建筑，未要求的配套设施从简。不要为套用现有结构改变建筑用途或时代。"
    "默认按名称和功能自由设计，省略 use。仅传统聚落的独立 building 与以下结构相符时可填 use："
    + "、".join(k + " " + v for k, v in LANDMARKS.items())
    + "。选用含特定动物的结构须有用户明示。可选 nearby 表示该地标附近少量普通地块的用途，"
    "仅在明确需要成片配套时填写，选 "
    + "、".join(NEARBY)
    + "。明确要求数量的设施全部列入地标，不额外安排同类配套。"
)


def nearby(fixed, x, y, size, rank):
    """Restrict secondary uses to ordinary plots near their approved anchor."""
    if rank >= 3:
        return None
    distance, use = min(
        (
            (dist((x, y), (cx, cy)), a["nearby"])
            for a, cx, cy, _ in fixed
            if "nearby" in a
        ),
        default=(float("inf"), None),
    )
    return use if distance <= min(size[:2]) * 0.23 else None


def check(p, traits):
    c = p.get("civic", {})
    if "historic" in traits:
        require(
            c.get("preindustrial"), "历史聚落请设 preindustrial=true，使用传统步行街网"
        )
    if "moat" in traits:
        require(c.get("roundWall"), "带护城河的城防需启用 roundWall")
    counted = {a.get("use") for a in p["landmarks"]}
    for a in p["landmarks"]:
        if "nearby" in a:
            require(
                a["nearby"] not in counted,
                "配套用途与指定地标重复，请移除 nearby 以保留确认数量",
            )


def sight_correction(metrics):
    """Use actual front/reverse object masks. Never lower approved landmarks."""
    return sorted(
        {
            b["id"]
            for s in metrics["sightlines"]
            for v in s["views"]
            if v["visible"] < 0.85
            for b in v["blockers"]
            if b["id"].startswith("item_tower_") and b["pixels"] >= 4
        }
    )


def inspect(scene, above):
    cfg = scene.data["settings"]
    src = cfg["parametric"]
    traits = src.get("traits", {})
    town = src["settlement"]
    w, d, _ = cfg["sizeM"]
    height, width = above.shape
    counts = Counter()
    locations = []
    opened = 0
    for obj in scene.data["objects"]:
        if obj["kind"] not in ("item_tower", "item_landmark"):
            continue
        code = src["forms"][scene.assets[obj["assetRef"]].tool.split(".")[-1]]
        if len(code) != 6 or code[0] != "Envelope-1":
            continue
        counts[code[-1]] += 1
        if obj["kind"] == "item_landmark" and len(locations) < 12:
            locations.append(
                dict(
                    id=obj["id"],
                    use=code[-1],
                    centerM=[round(v, 2) for v in obj["transform"]["translationM"][:2]],
                )
            )
        if code[-1] == "court":
            x, y, _ = obj["transform"]["translationM"]
            i, j = round((d - y) * height / d - 0.5), round(x * width / w - 0.5)
            k = above[i, j]
            if k and scene.data["objects"][k - 1]["kind"] == "floor":
                opened += 1
    curved = 0
    for road in town["roads"]:
        pts = road["pointsM"]
        chord = dist(pts[0], pts[-1])
        if chord > 1 and sum(dist(a, b) for a, b in zip(pts, pts[1:])) > chord * 1.025:
            curved += 1
    if "court" in traits:
        require(
            opened and opened >= counts["court"] * 0.8,
            "俯视图未验证足量露天内院，请调整地块尺度",
        )
    if "bends" in traits:
        require(curved, "实测巷道缺少转折，请调整线路")
    if "historic" in traits or src.get("plan", {}).get("civic", {}).get(
        "preindustrial"
    ):
        check_street(scene.data["objects"])
    return dict(
        functions=dict(counts),
        landmarks=locations,
        openCourtCenters=opened,
        sharedOutdoorCenter=town.get("rural", {}).get("common"),
        tailraces=town.get("millRaces", []),
        windingRoutes=curved,
        streetFinish=src["street"]["pavement"],
        maxStreetWidthM=max(a["widthM"] for a in town["roads"]),
    )


def check_street(objects):
    for obj in objects:
        require(
            obj["kind"]
            not in ("item_car", "item_bus", "item_lamp", "item_bike", "item_bench")
            and not any(
                k == "asphalt" or k.startswith("neon_") for k in obj["materialSlots"]
            ),
            f"{obj['id']} 使用现代路面、霓虹或现代街具原型，请检查历史街区",
        )


def gable(m, x, y, w, d, h, roof):
    m.block("wall", x, y, h * 0.37, w * 0.94, d * 0.94, h * 0.74)
    m.profile(roof, [(x - w / 2, h * 0.74), (x + w / 2, h * 0.74), (x, h)], y, d)


def dome(m, x, y, r, z, h, roof):
    m.turn(
        roof,
        (x, y, z),
        [
            (r, 0),
            (r * 0.98, h * 0.21),
            (r * 0.8, h * 0.6),
            (r * 0.47, h * 0.88),
            (r * 0.065, h),
        ],
        16,
    )


def wyvern(m):
    # Folded membrane wings flank the ridge of the back.
    m.ball("jade", (-0.015, -0.185, 0.205), (0.18, 0.092, 0.128))
    for side in (-1, 1):
        y = -0.185 + side * 0.063
        for x in (-0.098, 0.082):
            m.ball("teal", (x, y, 0.127), (0.056, 0.047, 0.108), 8)
            m.ball("ochre", (x + 0.025, y, 0.042), (0.062, 0.034, 0.024), 8)
        elbow = (0.037, y + side * 0.053, 0.565)
        m.profile(
            "copper",
            [(-0.204, 0.257), (0.095, 0.255), (0.037, 0.565)],
            y + side * 0.053,
            0.014,
        )
        for x, z in [(-0.204, 0.257), (-0.039, 0.30), (0.095, 0.255)]:
            m.rod("teal", (x, y + side * 0.053, z), elbow, 0.012, 8)
        m.rod("jade", (0.062, y, 0.211), elbow, 0.028, 8, top=0.014)
    points = [
        (0.087, -0.185, 0.215, 0.082),
        (0.169, -0.212, 0.36, 0.059),
        (0.19, -0.24, 0.507, 0.044),
    ]
    tail = [
        (-0.12, -0.18, 0.192, 0.068),
        (-0.258, -0.155, 0.117, 0.041),
        (-0.34, -0.21, 0.069, 0.028),
        (-0.284, -0.302, 0.053, 0.008),
    ]
    for chain in (points, tail):
        for a, b in zip(chain, chain[1:]):
            m.rod("jade", a[:3], b[:3], a[3], 10, top=b[3])
            m.ball("jade", b[:3], b[3], 8)
    m.ball("jade", (0.224, -0.254, 0.51), (0.092, 0.069, 0.081))
    m.ball("teal", (0.293, -0.278, 0.482), (0.082, 0.06, 0.045))
    for side in (-1, 1):
        y = -0.254 + side * 0.044
        m.rod(
            "gold",
            (0.195, y, 0.548),
            (0.132, y + side * 0.019, 0.689),
            0.024,
            8,
            top=0.003,
        )
        m.ball("gold", (0.256, y + side * 0.015, 0.53), 0.015, 8)


def build(form, roof, bays, mirror=0, *, dragon=False):
    m = Shapes()
    b = m.block
    if form == "keep":
        for i in range(5):
            w = 1 - 0.026 * i
            b("stone", 0, 0, 0.02 + i * 0.04, w, w, 0.04)
        for i in range(4):
            w = 0.98 - 0.158 * i
            z = 0.2 + i * 0.2
            b("wall", 0, 0, z + 0.064, w * 0.79, w * 0.79, 0.128)
            b("walnut", 0, 0, z + 0.01, w * 0.81, w * 0.81, 0.02)
            for j in range(4):
                q = w * (j - 1.5) * 0.176
                for side in (-1, 1):
                    b("window", q, side * w * 0.396, z + 0.072, 0.042, 0.008, 0.047)
                    b("window", side * w * 0.396, q, z + 0.072, 0.008, 0.042, 0.047)
            for j in range(6):
                e = w * (1 - 0.122 * j)
                b(roof, 0, 0, z + 0.134 + j * 0.012, e, e, 0.012)
            for side in (-1, 1):
                b("brass", 0, side * w * 0.485, z + 0.14, w, 0.02, 0.018)
    elif form == "vineyard":
        b("sand", 0, 0, 0.025, 1, 1, 0.05)
        for x in (-0.4, -0.22, 0.22, 0.4):
            for y in (-0.41, 0, 0.41):
                b("oak", x, y, 0.48, 0.035, 0.035, 0.96)
            for y in (-0.32, -0.1, 0.12, 0.34):
                b("olive" if mirror else "leaf", x, y, 0.7, 0.129, 0.2, 0.6)
                b("wine", x + 0.06, y, 0.45, 0.04, 0.086, 0.25)
    elif form == "court":
        # Four wings, a covered entrance with a clear span and a sky-open court.
        r = 0.22 if mirror else 0.255
        for x, y, w, d, h in [
            (0, 0.25 + r / 2, 1, 0.5 - r, 1),
            (-0.25 - r / 2, 0, 0.5 - r, r * 2, 0.81),
            (0.25 + r / 2, 0, 0.5 - r, r * 2, 0.88),
            (-0.29, -0.25 - r / 2, 0.42, 0.5 - r, 0.72),
            (0.29, -0.25 - r / 2, 0.42, 0.5 - r, 0.72),
        ]:
            b("wall", x, y, (h - 0.06) / 2, w, d, h - 0.06)
            b(roof, x, y, h - 0.03, w, d, 0.06)
        b("wall", 0, -0.25 - r / 2, 0.575, 0.16, 0.5 - r, 0.17)
        b(roof, 0, -0.25 - r / 2, 0.6925, 0.16, 0.5 - r, 0.065)
        for j in range(bays):
            x = (j + 0.5) / bays - 0.5
            b("window", x, 0.499, 0.57, 0.42 / bays, 0.002, 0.22)
            if abs(x) > 0.1:
                b("window", x, -0.499, 0.4, 0.33 / bays, 0.002, 0.23)
                b("trim", x, -0.495, 0.53, 0.45 / bays, 0.01, 0.035)
        for s in (-1, 1):
            b("trim", s * 0.09, -0.494, 0.24, 0.022, 0.012, 0.48)
            b("trim", s * r, 0, 0.53, 0.025, 2 * r, 0.04)
    elif form == "mine":
        gable(m, -0.275, 0.22, 0.43, 0.55, 0.39, roof)
        for s in (-1, 1):
            for t in (-1, 1):
                m.beam(
                    "walnut",
                    (0.17 + 0.22 * s, 0.12 + 0.27 * t, 0.02),
                    (0.17 + 0.11 * s, 0.12 + 0.1 * t, 0.9),
                    0.044,
                )
            for i in range(3):
                z = 0.27 * i + 0.04
                b(
                    "oak",
                    0.17,
                    0.12 + s * (0.27 - 0.17 * i / 3),
                    z,
                    0.46 - 0.064 * i,
                    0.04,
                    0.045,
                )
                m.beam(
                    "oak",
                    (0.17 - 0.2 + 0.03 * i, 0.12 + s * (0.27 - 0.17 * i / 3), z),
                    (
                        0.17 + 0.17 - 0.03 * i,
                        0.12 + s * (0.21 - 0.17 * i / 3),
                        z + 0.27,
                    ),
                    0.032,
                )
            b("iron", 0.17 + s * 0.062, -0.18, 0.028, 0.017, 0.63, 0.026)
        b("walnut", 0.17, 0.12, 0.865, 0.36, 0.32, 0.06)
        m.rod("iron", (0.17, 0.095, 0.91), (0.17, 0.145, 0.91), 0.09, 16)
        m.rod("iron", (-0.25, 0.19, 0.38), (0.1, 0.12, 0.95), 0.009, 6)
        for j in range(9):
            b("oak", 0.17, -0.46 + j * 0.063, 0.009, 0.21, 0.031, 0.018)
        for y in (-0.34, -0.08):
            b("iron", 0.17, y, 0.089, 0.19, 0.16, 0.095)
            b("ochre", 0.17, y, 0.143, 0.146, 0.12, 0.013)
    elif form == "shop":
        gable(m, 0, 0.1, 0.97, 0.8, 0.88, roof)
        b("oak", 0, -0.304, 0.8, 0.98, 0.06, 0.4)
        b("trim", 0, -0.339, 0.8, 0.74, 0.016, 0.14)
        b(roof, 0, -0.375, 0.538, 1, 0.25, 0.05)
        for j in range(bays + 1):
            b("walnut", 0.94 * (j / bays - 0.5), -0.46, 0.26, 0.033, 0.03, 0.52)
        for j in range(bays):
            x = 0.94 * ((j + 0.5) / bays - 0.5)
            b(
                "window" if j != bays // 2 else "walnut",
                x,
                -0.28,
                0.245,
                0.73 / bays,
                0.025,
                0.31,
            )
    elif form in ("stable", "dragon_stable", "press"):
        # Leave a full-height central entrance and a loading or exercise yard.
        for s in (-1, 1):
            b("wall", s * 0.38, 0.23, 0.37, 0.2, 0.51, 0.74)
            for z in (0.08, 0.18):
                b("oak", s * 0.344, -0.47, z, 0.25, 0.02, 0.032)
            b("walnut", s * 0.219, -0.47, 0.12, 0.03, 0.03, 0.24)
            for z in (0.15, 0.38, 0.61):
                b("window", s * 0.38, -0.03, z, 0.093, 0.018, 0.117)
                b("trim", s * 0.38, -0.046, z + 0.063, 0.137, 0.037, 0.021)
            m.beam("walnut", (s * 0.3, -0.059, 0.45), (s * 0.15, -0.059, 0.667), 0.03)
            m.beam("trim", (s * 0.479, -0.054, 0.745), (0, -0.054, 0.986), 0.022)
        b("trim", 0, -0.055, 0.744, 0.962, 0.02, 0.034)
        b("wall", 0, 0.46, 0.37, 0.56, 0.05, 0.74)
        b("ebony", 0, 0.43, 0.32, 0.56, 0.01, 0.64)
        m.profile(roof, [(-0.49, 0.74), (0.49, 0.74), (0, 1)], 0.227, 0.54)
        b("sand", 0, -0.263, 0.009, 0.96, 0.46, 0.018)
        for s in (-1, 1):
            b("trim", s * 0.3, -0.048, 0.35, 0.04, 0.04, 0.7)
            for i in range(5):
                b("walnut", s * 0.47, -0.46 + i * 0.11, 0.105, 0.036, 0.036, 0.21)
            for h in (0.075, 0.17):
                b("oak", s * 0.47, -0.24, h, 0.023, 0.5, 0.034)
        b("oak", 0, -0.049, 0.67, 0.64, 0.05, 0.05)
        if form == "dragon_stable" or (form == "stable" and dragon):
            wyvern(m)
        if form == "press":
            for x in (-0.35, 0.35):
                for y in (-0.155, -0.345):
                    m.turn(
                        "oak",
                        (x, y, 0),
                        [(0.065, 0), (0.083, 0.104), (0.065, 0.208)],
                        10,
                    )
                    for z in (0.036, 0.16):
                        m.rod("iron", (x, y, z), (x, y, z + 0.012), 0.075, 10)
            m.turn("oak", (0, -0.18, 0.018), [(0.152, 0), (0.166, 0.155)], 16)
            for z in (0.056, 0.148):
                m.rod("iron", (0, -0.18, z), (0, -0.18, z + 0.019), 0.17, 16)
            m.rod("wine", (0, -0.18, 0.173), (0, -0.18, 0.184), 0.146, 16)
            m.rod("oak", (0, -0.18, 0.206), (0, -0.18, 0.236), 0.14, 16)
            for x in (-0.23, 0.23):
                b("walnut", x, -0.18, 0.25, 0.046, 0.046, 0.5)
            b("walnut", 0, -0.18, 0.51, 0.55, 0.06, 0.052)
            m.rod("iron", (0, -0.18, 0.2), (0, -0.18, 0.62), 0.02, 8)
    elif form == "temple":
        for i in range(3):
            b("stone", 0, 0, 0.025 + i * 0.05, 1 - i * 0.04, 1 - i * 0.04, 0.05)
        b("wall", 0, 0.05, 0.446, 0.54, 0.58, 0.592)
        for y in (-0.39, 0.39):
            for i in range(bays + 2):
                x = 0.78 * (i / (bays + 1) - 0.5)
                m.rod("limestone", (x, y, 0.15), (x, y, 0.72), 0.039, 10, top=0.033)
                b("ivory", x, y, 0.72, 0.096, 0.096, 0.048)
        b("wall", 0, 0, 0.77, 0.95, 0.95, 0.055)
        m.profile(roof, [(-0.5, 0.7975), (0.5, 0.7975), (0, 1)], 0, 1)
    elif form == "tower":
        tower(m, 0, 0, 0.46, roof)
    elif form in ("bath", "mosque"):
        b("wall", 0, 0, 0.19, 0.93, 0.83, 0.38)
        r = 0.297
        m.rod("wall", (0, 0, 0.38), (0, 0, 0.49), r, 16)
        dome(m, 0, 0, r, 0.49, 0.51 if form == "bath" else 0.31, roof)
        for s in (-1, 1):
            for t in (-1, 1):
                if form == "mosque" and t > 0:
                    tower(m, s * 0.39, 0.37, 0.092, roof)
                else:
                    dome(m, 0.34 * s, 0.32 * t, 0.137, 0.38, 0.188, roof)
        for j in range(bays + 1):
            if form == "bath" and 2 * j == bays:
                continue  # The middle of the portico is the approach to the dry lobby.
            b("limestone", 0.84 * (j / bays - 0.5), -0.45, 0.15, 0.045, 0.045, 0.3)
        b("wall", 0, -0.448, 0.326, 0.93, 0.103, 0.052)
        if form == "bath":
            # Retained exterior. Clerestories light the wet hall above sight level.
            b("limestone", 0, -0.422, 0.097, 0.135, 0.014, 0.194)
            for side in (-1, 1):
                b("walnut", side * 0.027, -0.432, 0.086, 0.052, 0.006, 0.172)
                b("brass", side * 0.008, -0.436, 0.078, 0.004, 0.002, 0.019)
                for j in range(bays):
                    y = 0.69 * ((j + 0.5) / bays - 0.5)
                    b("limestone", side * 0.468, y, 0.237, 0.006, 0.425 / bays, 0.097)
                    b("window", side * 0.473, y, 0.237, 0.004, 0.346 / bays, 0.077)
    else:
        raise ValueError("未知传统建筑功能")
    return m


def tower(m, x, y, r, roof):
    m.turn(
        "wall",
        (x, y, 0),
        [
            (r * 0.86, 0),
            (r * 0.54, 0.62),
            (r, 0.66),
            (r, 0.71),
            (r * 0.5, 0.73),
            (r * 0.49, 0.86),
        ],
        12,
    )
    m.rod(roof, (x, y, 0.86), (x, y, 1), r * 0.67, 12, top=r * 0.035)
