"""Open-ended MapBrief-1. A site type controls geometry, not the subject.

WIR-C2 ENU metres, up to six independent districts. Their names, uses,
landmarks, street ensembles and siting come from the brief at run time.
"""

import math
import re
from heapq import nsmallest
from itertools import product

from wb.common import fields, number, require, vector
from wb.parametric.kit import COLORS

LAYOUTS = dict(blocks="街巷网络", campus="园区环线", valley="山野路径")
SITING = dict(
    north="北",
    south="南",
    east="东",
    west="西",
    southwest="西南",
    southeast="东南",
    northwest="西北",
    northeast="东北",
    center="中央",
    water="滨水",
    edge="外围",
    any="按动线",
)
BRIEF = """先判断列出的常规配件是否能完整表达题意。只要原文有自定义建筑、设施、环境、使用方式、指定方位、自然主题、年代或风格不适合常规分区，优先采用开放式方案 theme=custom。普通现代港城、未来都市、西部荒野的常规需求仍可选上述相应主题。
custom 不受 cityRoles 或 countryRoles 限制。仍保留 size, time, water, density, viaduct, kind, name，增加 style（48字内的主题、气候、材质与时代）和 layout（blocks 需要城市街道、campus 独立设施与环形步道、valley 自然野外与起伏山路）。仅 blocks 可有高架。districts 是 3 到 6 个独立功能区，按先后每项严格为 {role:"zone1",name:"地点名",purpose:"48字内可辨认的主体造型与该区用途",siting:"any"}，第二项 role 为 zone2，以此递增。siting 仅从 north/south/west/east/southwest/southeast/northwest/northeast/center/water/edge/any 选。保留复合方位，如明确从西南侧出发用 southwest。仅要求临水、岸边、码头时使用 water。没有方位时用 any。不要把路径本身、桥梁、行程拆成独立建筑分区，交通由路网负责。地标由各区独立建模，无需附会预制功能。避免擅加与需求冲突的地物。"""
DESIGN = """根据用户原文重建目标区的具体使用逻辑、地标尺度和配套设施。返回 {sizeM:[宽,深,高],signature:材质键,feature:60字内地标的轮廓和组成,grouping:排布方式,objects:[周围地物键],intensity:密度}。地标由独立建模步骤原创。sizeM 为地标主体自身的实际米制外廓。先算门宽 1 米、檐高、开间数量和跨度，考虑使用人数、用途尺度。常见小型单体宽深约 6 到 12 米，高约 4 到 8 米；公共建筑每开间约4米，楼层高约4米；结构设备和标志塔按合理比例或用户要求单独计算，民用塔一般约20至35米。包含地标才是这一区域，sizeM 不得填写整个地块面积。objects 选择0至6个周围地物键，仅使用给出的 kinds 字典中的英文键，不用中文，不得另造词。不要放置与时代、环境、功能不符的配件。grouping 选 crescent 弧形、rows 成列、scatter 聚簇或 avenue 沿街。intensity 0.65至1.35。signature 从 palette 中选。
住宅、营业和工作建筑要为后续室内建设留出完整首层。先推算主楼连续墙体的宽、深、檐高，再另加台阶、挑檐、附属设备和屋顶所占外廓。除非用户指定更小尺寸，单间小屋的主墙体宜至少6×6×3.5米，含屋顶门廊通常需要约8×9×5.5米。公共或多层建筑按用途另计。塔尖、烟囱、院落和设备不计入主楼净区。室外地物和纯设备按自身尺度。"""
LIGHT = """为这个世界制定一致的美术风格，选材必须为给定的英文材质键。只交付 {accent:主色,counter:对比色,ground:主地表,soil:土石层,rock:山体颜色,cap:山顶颜色,surface:地面,trail:路面色,trees:植被种类,flora:[自然物键]}。trees 选 oak/pine/palm，flora 最多四种，从 nature 中选，可为空。无人荒漠或冰原不强制植树。材质应有明暗对比，颜色适合季节、用途与时段。"""
NATURE = ("pine", "palm", "oak", "scrub", "rock", "cactus")
PALETTE = [
    k
    for k in (
        "white",
        "mist",
        "snow",
        "ink",
        "slate",
        "stone",
        "granite",
        "limestone",
        "clay",
        "rust",
        "oak",
        "maple",
        "cream",
        "ash",
        "ivory",
        "copper",
        "gold",
        "brass",
        "iron",
        "steel",
        "teal",
        "jade",
        "red",
        "blue",
        "cobalt",
        "orange",
        "honey",
        "ochre",
        "wine",
        "gray",
        "hay",
        "sward",
        "loam",
        "turf",
        "asphalt",
        "trail_edge",
        "paving",
        "sand",
        "walnut",
        "mahogany",
        "neon_gold",
        "neon_rose",
        "neon_cyan",
        "neon_mint",
        "neon_violet",
        "brick",
    )
    if k in COLORS
]


BRIEF += """
每个地点的 purpose 开头先写核心主体及用途，分别保留原文给该楼指定的层数、楼层功能和外廓尺寸。区分需进入的封闭建筑与露天构筑物。为可入住建筑保留临街入口、连续主楼、分层采光立面和通达附翼的空间。"""
DESIGN += """
额外返回 levels（可用地上层数，1至16，非房屋填0），房屋可再给 pitchM（层高3至6米）。只取本区要求，屋顶、塔尖不计层。先由容纳人数、设备、动线与楼梯定主楼进深和面宽。多层主体宜至少8×8米，外廓高度需包含全部楼层、楼板余量和屋顶。feature 指明负Y临街面的入口位置、按层开窗的墙段及附翼关系。"""


def validate(p, title):
    require(
        p["layout"] in LAYOUTS
        and title(p["style"])
        and (p["layout"] == "blocks" or not p["viaduct"]),
        "请按题材选择布局、风格，高架仅用于街巷网络",
    )
    ds = p["districts"]
    require(isinstance(ds, list) and 3 <= len(ds) <= 6, "需三到六个独立地点")
    for i, row in enumerate(ds, 1):
        fields(row, "role name purpose siting")
        require(
            row["role"] == "zone" + str(i)
            and title(row["name"])
            and title(row["purpose"])
            and row["siting"] in SITING,
            "每项按顺序使用 zone1 至 zone6 标识、简明地名、用途与有效方位",
        )
    require(len(set(d["name"] for d in ds)) == len(ds), "每个地点要有自己的名称")
    return p


def art(row):
    keys = "accent counter ground soil rock cap surface trail"
    fields(row, keys + " trees flora")
    require(
        all(row[k] in PALETTE for k in keys.split())
        and row["accent"] != row["counter"]
        and row["trees"] in NATURE[:3]
        and isinstance(row["flora"], list)
        and len(row["flora"]) <= 4
        and all(k in NATURE for k in row["flora"]),
        "从 palette 和 nature 选择有效的材质与地物",
    )
    return row


def details(row, kinds):
    require(isinstance(row, dict), "请返回含主体尺度和地物的对象")
    keys = "sizeM signature feature grouping objects intensity"
    fields(row, keys + "".join(" " + k for k in ("levels", "pitchM") if k in row))
    if "levels" in row:
        require(
            type(row["levels"]) is int and 0 <= row["levels"] <= 16,
            "建筑层数为1至16，非房屋填0",
        )
    if "pitchM" in row and not row.get("levels"):
        row.pop("pitchM")
    if "pitchM" in row:
        require(number(row["pitchM"], 2.8, 6), "地上层高应在2.8至6米之间")
    size = row["sizeM"]
    require(
        vector(size, 3, 0.35, 155) and max(size[:2]) <= 64,
        "sizeM 应为三维米制数字，宽深0.35至64米，高0.35至155米",
    )
    require(row["signature"] in PALETTE, "signature 须为 palette 中的单个英文材质键")
    require(
        row["grouping"] in ("crescent", "rows", "scatter", "avenue")
        and number(row["intensity"], 0.65, 1.35),
        "grouping 必须是 crescent、rows、scatter、avenue，intensity 取0.65至1.35数字",
    )
    require(
        isinstance(row["feature"], str) and 0 < len(row["feature"]) <= 180,
        "地标 feature 应为180字内的造型描述",
    )
    keys = row["objects"]
    require(
        isinstance(keys, list)
        and len(keys) <= 6
        and all(isinstance(k, str) for k in keys),
        "objects 只填至多六个配景英文键的数组，无适用者用空数组",
    )
    aliases = {v: k for k, v in kinds.items()}
    # An optional prop outside the vocabulary must never block site construction.
    usable = [aliases.get(k, k) for k in keys if aliases.get(k, k) in kinds]
    if len(usable) != len(keys):
        row["unresolved"] = [k for k in keys if aliases.get(k, k) not in kinds]
    row["objects"] = usable
    return row


def envelope_plan(district, row, intent):
    """Reserve a main wing before siting. This is a design target, never a fit claim."""
    from wb.retrofit import requested_levels

    from .bespoke_rooms import _SINGLE, occupied, reservation, street

    purpose = district["purpose"]
    feature = row["feature"]
    size = row["sizeM"]
    if street(purpose):
        row["levels"] = 0
        row.pop("pitchM", None)
        return None
    if row.get("levels") == 0 or not occupied(purpose + " · " + feature):
        return None
    w, d, h = size
    specified = requested_levels(purpose) or requested_levels(feature)
    levels = (
        specified
        or row.get("levels")
        or (1 if _SINGLE.search(purpose) else max(1, round(h * 0.81 / 3.6)))
    )
    levels = min(16, levels)
    pitch = row.get("pitchM", 3.6 if levels > 1 else 3.5)
    # Do not resize a brief with explicit dimensions. Other sites can reserve
    # roof space after computing the section instead of squeezing the floors.
    scope = re.sub(r"\d+\s*米(?:见方|的?地图|的?游戏地图|范围)", "", intent)
    if not re.search(r"\d\s*(?:米|[mM]\b|[×xX*])", scope + " " + purpose):
        w, d = max(w, 11 if levels > 1 else 8), max(d, 11 if levels > 1 else 9)
        h = max(h, round((levels * pitch + 0.18) / 0.81, 3))
        row["sizeM"] = [w, d, h]
    if not reservation(purpose, row["sizeM"]):
        return None
    main = [
        round(min(0.89 * span, max(0.76 * span, 8 if levels > 1 else 6)), 3)
        for span in (w, d)
    ]
    main.append(round(min(0.89 * h, max(0.77 * h, levels * pitch + 0.18)), 3))
    row["levels"] = levels
    row["pitchM"] = pitch
    return dict(
        version="MapEnvelope-1",
        units="m",
        axes="RH ENU",
        front="-Y",
        levels=levels,
        pitchM=pitch,
        mainSizeM=main,
        mainSize100=[math.ceil(100 * a / b) for a, b in zip(main, row["sizeM"])],
        windowBandM=[1.0, min(2.46, round(pitch - 0.32, 3))],
        doorWidthM=1.32,
    )


def assign(net, sites, fixed=None):
    """Solve simultaneous siting requests on connected vertices of the network."""
    brief = {d["role"]: d["siting"] for d in net.plan["districts"]}
    rows = net.spec["order"]
    fixed = fixed or {}
    sites = list(dict.fromkeys([*sites, *fixed.values()]))
    held = {rows.index(role): sites.index(slot) for role, slot in fixed.items()}
    available = [i for i in range(len(sites)) if i not in held.values()]
    xy = [(net.nodes[k][0] / net.w, net.nodes[k][1] / net.d) for k in sites]

    def score(pt, s):
        x, y = pt
        u = math.hypot(x - 0.5, y - 0.5)
        return dict(
            north=1 - y,
            south=y,
            east=1 - x,
            west=x,
            southwest=math.hypot(x, y),
            southeast=math.hypot(1 - x, y),
            northwest=math.hypot(x, 1 - y),
            northeast=math.hypot(1 - x, 1 - y),
            center=u,
            edge=0.75 - u,
            water=abs(y - (net.river_y if net.river else 0.11)),
            any=0,
        )[s]

    costs = [
        [
            score(pt, brief[role]) * 7 + (0 if held else abs(i - j) * 0.032)
            for j, pt in enumerate(xy)
        ]
        for i, role in enumerate(rows)
    ]
    across = [(rows.index(a), rows.index(b)) for a, b in net.spec.get("crossWater", ())]
    shore = [net.river and y > net.river_y for x, y in xy]
    ends = {}
    if net.river:
        lookup = {k: i for i, k in enumerate(sites)}
        for e in net.edges:
            a, b = lookup.get(e["a"]), lookup.get(e["b"])
            if a is not None and b is not None and shore[a] != shore[b]:
                ends[a], ends[b] = b, a

    def candidates(i, bank):
        if i in held:
            return [held[i]] if shore[held[i]] == bank else []
        pool = [j for j in available if shore[j] == bank]
        shortlist = nsmallest(8, pool, key=costs[i].__getitem__)
        return shortlist + [j for j in pool if j in ends and j not in shortlist]

    # Enumerate the bank of each stop first (at most 2**6). Keep each
    # feasible pattern independent, so a mandatory crossing cannot be
    # pruned by a cheap but geographically impossible prefix.
    banks = (False, True) if net.river else (False,)
    choices = [{b: candidates(i, b) for b in banks} for i in range(len(rows))]
    best_cost, best = math.inf, None
    for pattern in product(banks, repeat=len(rows)):
        if any(pattern[a] == pattern[b] for a, b in across):
            continue
        beam = [(0, ())]
        for i, bank in enumerate(pattern):
            moves = []
            for cost, ids in beam:
                for j in choices[i][bank]:
                    if j in ids:
                        continue
                    value = cost + costs[i][j]
                    if ids:
                        prev = ids[-1]
                        value += math.dist(xy[prev], xy[j]) * (1.1 if held else 0.36)
                        if shore[prev] != bank:
                            requested = (i - 1, i) in across or (i, i - 1) in across
                            if requested and ends:
                                value += 0.85 if ends.get(prev) != j else 0
                            elif across:
                                value += 2.1
                    if value < best_cost:
                        moves.append((value, (*ids, j)))
            beam = nsmallest(24, moves)
            if not beam:
                break
        if beam:
            best_cost, best = beam[0]
    require(best is not None, "多项跨河要求矛盾，无法把指定起终点放在两岸")
    net.roles = {role: sites[i] for role, i in zip(rows, best)}


def campus(n):
    """A curving perimeter with a cross-campus walking path at the middle."""
    y = 0.245 if n.coast else 0.145
    high = 0.819
    mid = 0.56 if n.river else 0.495
    inset = {"grid": 0.01, "bend": 0.11, "fan": 0.155}[n.layout]
    for key, x, b in (
        ("sw", 0.21 + inset, y),
        ("s", 0.52, y - 0.03),
        ("se", 0.83, y + 0.025),
        ("e", 0.85, mid),
        ("ne", 0.81, high),
        ("n", 0.49, high + 0.062),
        ("nw", 0.17, high),
        ("w", 0.15, mid),
        ("c", 0.48, mid),
    ):
        n.node(key, 1 - x if n.mirror else x, b)
    n.ring = ["sw", "s", "se", "e", "ne", "n", "nw", "w", "sw"]
    for a, b in zip(n.ring, n.ring[1:]):
        x, y = n.nodes[a]
        u, v = n.nodes[b]
        bend = n.spec["turn"] * (-1 if n.mirror else 1)
        n.connect(
            a,
            b,
            n.width,
            "avenue",
            [
                (
                    (x + u) * 0.5 + 0.25 * (v - y) * bend,
                    (y + v) * 0.5 - 0.25 * (u - x) * bend,
                )
            ],
        )
    for k in ("w", "n", "e", "s"):
        n.connect(k, "c", max(3.2, n.width * 0.62), "trail")
    n.express = ["sw", "s", "se", "e", "ne", "n"]
    n.shortcut = ["w", "c", "e"]
    n.shortlinks = [("w", "c"), ("c", "e")]
    assign(n, ["sw", "s", "se", "e", "n", "nw", "w", "c"])
