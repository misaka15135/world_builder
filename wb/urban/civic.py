"""Settlement-1. Metric ENU road, river and enclosure reservations shared by all builders."""

import math
import random
import re

import numpy as np
import shapely as sh

from wb.common import fields, number, require

from . import civil, highland, layout, plan, relief, site, terraces
from .forms import Shapes

BRIEF = """ 另加 civic 对象 {"preindustrial":false,"roundWall":false,"river":false,"dense":false}。依据语义独立判断是否前工业时代、是否要求环形城墙、是否有贯穿河道和高密度。按原文指定的时代选择材料与交通设施，不根据行业推断时代。没有明确夜景时日景。城墙、城门、水门和河流为跨区结构，绝不能写入 landmarks。环城场地优先接近正方形，未指定时建议 520–690 米，场高 55–90 米；密集低层 lotM 14–18 米。保留各具名机构，独立列出，明确用途和相对尺度。主要公共建筑应显著高于周围住宅，大厅宜高18–25米，教堂含尖塔宜高35–50米。环城外围保留农田和林地，全场覆盖目标含郊野，宜取0.18–0.22。"""
ROUTES = """D 为步行城镇规划道路与跨区接口。返回 {"spokes":6,"interval":3,"mainM":6,"laneM":3,"bridges":3}。spokes 选4、6或8条放射街（无环墙时为纵街数），interval 每隔2至5排设置主巷，主街宽4至9米，次巷宽2至4米。bridges 是跨河桥数1到5，无河填0。环路和街巷、桥、墙门应共享路网预留。"""
STREET = """你负责跨区城防、道路、桥和街景。返回 {"pavement":"sand","wall":"limestone","gateRoof":"tile","wallHeightM":13,"towers":24,"bridge":"stone","groves":1.0,"treeType":"mixed"}。路面选sand 砂土、paving 铺砖、stone 石板、ochre 夯土、road 灰褐碎石，按时代和地表决定，乡村宜使用土径，不能有现代道路标线，墙选limestone、stone、brick、ivory，塔顶选tile、clay、slate、brick、patina，墙高7至20米，塔数10至40，桥选stone或oak。根据气候决定建成区外的树种 treeType，针叶林 pine、阔叶林 broad、混交林 mixed、棕榈 palm、无树 none。groves 仅指背景林地覆盖密度0至1.6，干旱环境宜无树或稀疏，专门的果园另行设计。按题材决定，未要求城墙或河流时相关值不执行。"""
FACADE = """你是本区建造 E。按本区技能和题材决定外墙和木构用色，低层建筑为主，返回 {"walls":["cream","ivory"],"timber":"walnut","pitchM":3.3}。墙面选2至4种不同颜色，限 ivory,cream,limestone,stone,brick,clay,linen,white,ochre,sand,oak,slate,maple，梁柱选 oak,walnut,mahogany,cherry,brick,stone，层高2.7到5米。"""
WALL = re.compile(r"城墙|城垣|城防围墙|环墙|city walls?", re.I)
PARCELS = """ 前工业聚落只将单栋建筑和独立广场列为地标。灯、招牌和廊架由街景处理，不得列入。未要求逐栋数量尺寸的居住区、街区、片区由 B 分区派生，禁止将整片分区放入地标。露天公共广场使用 type=plaza、size=[宽,深,0.1]、finish=paving，预留空地，勿建楼。"""


def check_brief(p, text=""):
    c = p.get("civic")
    if c is None:
        return
    fields(c, "preindustrial roundWall river dense")
    require(all(type(v) is bool for v in c.values()), "civic 必须使用布尔值")
    if re.search(
        r"(?:圆形|环形|圆环|环城).{0,3}(?:城墙|城垣|围墙)|circular (?:city )?walls?",
        text,
        re.I,
    ) and not re.search(r"(?:无|不要|不设|不需要).{0,4}城墙", text):
        require(c["roundWall"], "应将圆形城墙写入 civic.roundWall")
    if c["roundWall"] or c["preindustrial"]:
        for role in ("商会", "冒险者[工公]会", "教堂"):
            if re.search(role, text) and not re.search(
                r"(?:取消|不要|不建|无|去掉).{0,3}" + role, text
            ):
                require(
                    any(re.search(role, a["name"]) for a in p["landmarks"]),
                    "地标清单应保留 " + role,
                )
        if c["roundWall"]:
            require(min(p["size"][:2]) >= 160, "圆形城墙需要场地短边至少160米")
        require(
            not any(WALL.search(a["name"]) for a in p["landmarks"]),
            "城墙是跨区围合结构，不能作为单个地标",
        )
        require(
            all(a["type"] in ("building", "plaza") for a in p["landmarks"]),
            "步行城镇只接受独立建筑和露天广场，街景由跨区 E 处理",
        )
        for a in p["landmarks"]:
            require(
                not (
                    a["count"] == 1
                    and re.search(
                        r"(居民区|住宅区|居住区|街区|住宅片区|residential district)$",
                        a["name"],
                        re.I,
                    )
                ),
                "请将整片分区交给 B，不可作为单栋地标。若明确要求单栋，请填写该建筑名称",
            )
    if c["preindustrial"]:
        require(
            all(
                a["finish"] not in ("glass", "steel", "asphalt")
                and not a["finish"].startswith("neon")
                for a in p["landmarks"]
            ),
            "请使用时代相符的天然墙面材料",
        )


def facade(r):
    fields(r, "walls timber pitchM")
    plan.choices(
        r["walls"],
        "ivory cream limestone stone brick clay linen white ochre sand oak slate maple".split(),
    )
    require(
        r["timber"] in "oak walnut mahogany cherry brick stone".split()
        and number(r["pitchM"], 2.7, 5),
        "木构颜色或层高不符",
    )
    return r


def street(r, *, fortress=True, crossing=True):
    # Unbuilt structures do not impose material or height requirements on a street.
    require(isinstance(r, dict), "街景参数须为对象")
    if not fortress:
        r = dict(r, wall="stone", gateRoof="tile", wallHeightM=10, towers=12)
    if not crossing:
        r = dict(r, bridge="stone")
    fields(
        r,
        "pavement wall gateRoof wallHeightM towers bridge groves"
        + (" treeType" if "treeType" in r else ""),
    )
    require(
        r["pavement"] in ("sand", "paving", "stone", "road", "ochre")
        and r["wall"] in ("limestone", "stone", "brick", "ivory")
        and r["gateRoof"] in ("tile", "clay", "slate", "brick", "patina")
        and r["bridge"] in ("stone", "oak")
        and number(r["wallHeightM"], 7, 20)
        and type(r["towers"]) is int
        and 10 <= r["towers"] <= 40
        and number(r["groves"], 0, 1.6)
        and r.get("treeType", "pine") in ("pine", "broad", "mixed", "palm", "none"),
        "请核对城防和路面参数",
    )
    return r


def disk(cx, cy, r):
    return sh.Point(cx, cy).buffer(r, quad_segs=48)


def _parcel_centers(free, dx, dy, tx, ty):
    """Sample each block in the space left for the centre, including narrow fits."""
    parts = sh.get_parts(free)
    bounds = sh.bounds(parts)
    lo, hi = bounds[:, :2] + [dx, dy], bounds[:, 2:] - [dx, dy]
    fits = (lo <= hi).all(axis=1)
    lo, hi = lo[fits], hi[fits]
    if not len(lo):
        return np.empty((0, 2))
    # A preferred location and nine samples per block are cheap. The final
    # polygon test still excludes interior holes, bends and slivers of water.
    grid = np.array([(x, y) for x in (0.04, 0.5, 0.96) for y in (0.04, 0.5, 0.96)])
    samples = lo[:, None, :] + (hi - lo)[:, None, :] * grid
    return np.vstack((np.clip([tx, ty], lo, hi), samples.reshape(-1, 2)))


def _place_landmarks(
    p, free, plots, core, rng, water=None, *, pairs=(), receipt=None, bridges=()
):
    from . import adjacency
    from .waterfront import beside

    w, d, _ = p["size"]
    requests = [(spec, j) for spec in p["landmarks"] for j in range(spec["count"])]

    # Site the most constrained footprints first, then restore the confirmed
    # order used by object IDs, material design and public-square indices.
    def priority(i):
        spec, _ = requests[i]
        centered = core and spec.get("use") == "keep" and spec["zone"] == "center"
        return (not centered, -math.prod(spec["size"][:2]))

    ordered = sorted(range(len(requests)), key=priority)
    lots = np.asarray([(x, y) for x, y, *_ in plots]).reshape(-1, 2)
    targets = []
    for spec, j in requests:
        zone = spec["zone"]
        if zone == "flanks":
            zone = "west" if j % 2 == 0 else "east"
        u, v = dict(
            center=(0.5, 0.5),
            west=(0.28, 0.5),
            east=(0.72, 0.5),
            north=(0.5, 0.72),
            south=(0.5, 0.28),
            free=(rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.7)),
        )[zone]
        targets.append((w * u, d * v))
    initial = free
    for spacious in (True, False):
        free = initial
        positions = {}
        if pairs and spacious:
            positions, free = adjacency.reserve(
                pairs,
                requests,
                targets,
                free,
                lots,
                water,
                lambda name: beside(p, name),
                _parcel_centers,
                bridges,
            )
        if receipt is not None:
            receipt[:] = adjacency.evidence(pairs, positions)
        for i in ordered:
            if i in positions:
                continue
            spec, j = requests[i]
            a, b, _ = spec["size"]
            tx, ty = targets[i]
            sh.prepare(free)
            dx, dy = a / 2 + 1, b / 2 + 1
            points = np.vstack((lots, _parcel_centers(free, dx, dy, tx, ty)))
            distances = np.hypot(points[:, 0] - tx, points[:, 1] - ty)
            by_water = (
                water is not None and not water.is_empty and beside(p, spec["name"])
            )
            if by_water:
                distances = distances * 0.13 + sh.distance(sh.points(points), water)
            points = points[distances.argsort(kind="stable")]
            x, y = points.T
            boxes = sh.box(x - dx, y - dy, x + dx, y + dy)
            ok = np.flatnonzero(sh.covers(free, boxes))
            if not len(ok):
                # Retry without optional forecourts before rejecting the layout.
                if spacious:
                    break
                require(
                    False,
                    f"道路间距不足以容纳地标 {spec['name']}（宽 {a} 米，深 {b} 米），请增大巷道间隔或减少辐射街",
                )
            idx = ok[0]
            plaza = boxes[idx]
            if (
                spacious
                and not by_water
                and not p.get("rural")
                and spec["type"] != "plaza"
                and not (core and spec.get("use") == "keep")
            ):
                # Prefer an open forecourt only near the best feasible location.
                near = ok[
                    np.hypot(x[ok] - tx, y[ok] - ty)
                    <= math.hypot(x[idx] - tx, y[idx] - ty) + 8
                ]
                for margin in (6, 3):
                    fronts = sh.box(
                        x[near] - a / 2 - margin,
                        y[near] - b / 2 - 1.6 * margin,
                        x[near] + a / 2 + margin,
                        y[near] + b / 2 + 0.6 * margin,
                    )
                    good = np.flatnonzero(sh.covers(free, fronts))
                    if len(good):
                        idx = near[good[0]]
                        plaza = fronts[good[0]]
                        break
            cx, cy = map(float, points[idx])
            square = spec["type"] == "plaza"
            if square:
                plaza = sh.box(cx - a / 2, cy - b / 2, cx + a / 2, cy + b / 2)
            positions[i] = ((spec, cx, cy, j), plaza)
            free = free.difference(plaza.buffer(3 if square else 2))
        else:
            break
    areas = [positions[i][1] for i in range(len(requests))]
    fixed = [
        positions[i][0]
        for i, (spec, _) in enumerate(requests)
        if spec["type"] != "plaza"
    ]
    squares = [i for i, (spec, _) in enumerate(requests) if spec["type"] == "plaza"]
    return fixed, areas, squares, free


def village_paths(ds, span, length, xy, t, routes, rng, bend):
    """One through route with connected, terminating branches to district centres."""
    site_spec = t["site"]
    low, high = 0.11, 0.89
    if site_spec["kind"] == "coast":
        setback = max(site_spec["shorePct"]) / 100 + 0.055
        if site_spec["side"] == "low":
            low = max(low, setback)
        else:
            high = min(high, 1 - setback)
    phase = rng.uniform(0, math.tau)
    scale = min(span * (high - low) * 0.23, length * 0.14) * bend
    main = relief.arc(
        [
            xy(
                span * (low + high) / 2
                + scale * math.sin(phase + i * 1.3) * rng.uniform(0.65, 1.23),
                length * i / 9,
            )
            for i in range(10)
        ]
    )
    lines = [main]
    for district in ds:
        u, v = xy(*district["center"])
        endpoint = np.array(
            xy(
                span * min(high, max(low, u / 100)),
                length * min(0.9, max(0.1, v / 100)),
            )
        )
        path = sh.shortest_line(sh.union_all(lines), sh.Point(endpoint))
        if path.length < 14:
            continue
        start = np.asarray(path.coords[0])
        axis = endpoint - start
        normal = np.array([-axis[1], axis[0]]) * rng.uniform(0.12, 0.22) * bend
        line = relief.arc(
            [
                start,
                start + axis * 0.32 + normal,
                start + axis * 0.72 - normal,
                endpoint,
            ]
        )
        lines.append(line)
    return [
        dict(
            pointsM=[list(q) for q in line.coords],
            widthM=routes["laneM"] if i else routes["mainM"],
        )
        for i, line in enumerate(lines)
    ]


def cluster(lots, bearings, ds, ways, water, p, rng, reserves=()):
    """Keep near-lane homes in groups, leaving residual land free of housing."""
    params = p["rural"]
    width, depth = p["size"][:2]
    coords = np.asarray([lot[:2] for lot in lots])
    points = sh.points(coords)
    lane = sh.distance(points, ways)
    cost = lane * 1.5 + np.asarray([rng.uniform(0, 12) for _ in lots])
    pattern = params.get("pattern", "grouped")
    near_land = next(
        (
            sh.box(*rect)
            for a, rect in zip(p.get("openAreas", []), reserves)
            if a["name"] == params.get("nearLand")
        ),
        None,
    )
    if near_land is not None:
        cost += sh.distance(points, near_land) * 1.2
    if not water.is_empty:
        cost += np.minimum(sh.distance(points, water), min(width, depth) * 0.55) * 0.2
    centers = []
    for j in range(min(len(lots), params["clusters"])):
        target = np.asarray(ds[j % len(ds)]["center"]) * [width / 100, depth / 100]
        score = cost + np.linalg.norm(coords - target, axis=1) * 0.52
        if centers:
            near = np.min([np.linalg.norm(coords - c, axis=1) for c in centers], axis=0)
            score += np.maximum(0, min(width, depth) * 0.27 - near) * 3
        centers.append(coords[score.argmin()])
    distance = np.min([np.linalg.norm(coords - c, axis=1) for c in centers], axis=0)
    if pattern == "scattered":
        # A lane still matters. Discourage adjacent lots when unused sites remain.
        keep = []
        min_dist = np.full(len(lots), np.inf)
        target_spacing = min(
            math.sqrt(width * depth / params["homes"]) * 0.65,
            np.median([max(v[2:4]) for v in lots]) * 3.5,
        )
        preference = distance * 0.25 + cost
        for _ in range(min(len(lots), params["homes"])):
            score = preference + np.maximum(0, target_spacing - min_dist) * 5
            score[keep] = np.inf
            i = int(score.argmin())
            keep.append(i)
            min_dist = np.minimum(min_dist, np.linalg.norm(coords - coords[i], axis=1))
    elif pattern == "linear":
        keep = np.argsort(lane * 4 + cost + distance * 0.10)[: params["homes"]]
    else:
        keep = np.argsort(distance + cost)[: params["homes"]]
    return (
        [lots[i] for i in keep],
        [bearings[i] for i in keep],
        np.round(centers, 3).tolist(),
    )


def route_candidate(p, terrain):
    """A small walking network. The caller must run full site validation."""
    rural = bool(p.get("rural"))
    bridges = (1 if rural else 3) if terrain["waterM"] else 0
    row = dict(
        spokes=4 if rural else 6,
        interval=4 if rural else 3,
        mainM=4 if rural else 6,
        laneM=2 if rural else 3,
        bridges=bridges,
    )
    return (
        f"改用{row['spokes']}条主街、{bridges}座跨河桥的步行路网，保留已确认地形并复核地块",
        row,
    )


def prepare(p, ds, t, r, channel=None, *, traits=None, bend=1, pairs=()):
    traits = traits or {}
    rural = p.get("rural")
    winding = "bends" in traits or bool(rural)
    fields(r, "spokes interval mainM laneM bridges")
    if "moat" in traits and not t["waterM"] and r["bridges"] == 2:
        # The two gate bridges are implicit. D counts only river crossings.
        r = dict(r, bridges=0)
    require(
        type(r["spokes"]) is int and r["spokes"] in (4, 6, 8),
        "spokes 须为整数 4、6 或 8",
    )
    require(
        type(r["interval"]) is int and 2 <= r["interval"] <= 5,
        "interval 须为 2 至 5 的整数",
    )
    require(
        number(r["mainM"], 4, 9) and number(r["laneM"], 2, 4),
        "主街 mainM 须为4至9米，次巷 laneM 须为2至4米",
    )
    require(
        type(r["bridges"]) is int
        and (1 <= r["bridges"] <= 5 if t["waterM"] else r["bridges"] == 0),
        "已生成河道，bridges 须为1至5的整数"
        if t["waterM"]
        else "地形无贯穿河道，bridges 必须为0",
    )
    w, d, h = p["size"]
    cx, cy = w / 2, d / 2
    size = min(w, d)
    ring = p["civic"]["roundWall"]
    dense = p["civic"]["dense"]
    rad = size * 0.425
    flip = t["axis"] == "x"
    span, length = (d, w) if flip else (w, d)
    rng = random.Random(t["site"]["seed"])

    def xy(u, v):
        return (v, u) if flip else (u, v)

    center = relief.arc(
        [xy(span * f / 100, length * i / 4) for i, f in enumerate(t["spine"])]
    )
    land = sh.box(0, 0, w, d)
    water = (
        center.buffer(t["waterM"] / 2, cap_style="square").intersection(land)
        if t["waterM"]
        else sh.Polygon()
    )
    coast = site.sea(t, w, d)
    city = disk(cx, cy, rad - 7) if ring else land.buffer(-size * 0.065)
    roads = []

    def road(line, width):
        roads.append(dict(pointsM=[list(pt) for pt in line.coords], widthM=width))

    pitch = max(
        size / 48,
        math.sqrt(w * d / 2050) if not ring else 0,
        min(p["lotM"] * (0.8 if dense else 1), size * 0.075, 15 if dense else 36),
    )
    if rural:
        pitch = min(pitch, 19)
        r = dict(
            r,
            spokes=min(r["spokes"], max(2, rural["clusters"])),
            interval=max(r["interval"], 4),
            mainM=min(3.2 if rural.get("pattern") == "scattered" else 4.5, r["mainM"]),
            laneM=min(2.1 if rural.get("pattern") == "scattered" else 2.7, r["laneM"]),
        )
    # u spans the longitudinal lanes, v follows them. Preserve ENU dimensions
    # even when the terrain's coordinate frame is transposed.
    across = int(flip)
    widest = max(p["landmarks"], key=lambda a: a["size"][across], default=None)
    diagonal = max((math.hypot(*a["size"][:2]) for a in p["landmarks"]), default=0)
    if "court" in traits:
        pitch = max(pitch, min(26, size * 0.058))
    r = dict(r, interval=max(r["interval"], math.ceil((diagonal + 9) / pitch)))
    core = 0
    if (
        ring
        and not t["waterM"]
        and any(
            a.get("use") == "keep" and a["zone"] == "center" for a in p["landmarks"]
        )
    ):
        core = (
            max(
                math.hypot(*a["size"][:2]) / 2
                for a in p["landmarks"]
                if a.get("use") == "keep"
            )
            + 10
        )
        require(core < rad - 13, "天守及环街超出城墙")
    plots = []
    if ring:
        n = max(3, round((rad - 7) / pitch))
        step = (rad - 7) / n
        for i in range(1, n):
            a, b = i * step, (i + 1) * step
            count = max(6, int(math.tau * a / (step * rng.uniform(0.8, 1.12))))
            offset = rng.random() * math.tau
            width = 2 * a * math.tan(math.pi / count)
            depth = step - (
                r["laneM"] + 1.25
                if i % r["interval"] in (0, r["interval"] - 1)
                else 1.05
            )
            for j in range(count):
                angle = offset + math.tau * j / count
                x, y = (
                    cx + (a + b) * 0.5 * math.cos(angle),
                    cy + (a + b) * 0.5 * math.sin(angle),
                )
                plots.append((x, y, width * 0.95, depth, angle + math.pi / 2))
            if i % r["interval"] == 0 and a > core + 5:
                road(disk(cx, cy, a).exterior, r["laneM"])
        if core:
            road(disk(cx, cy, core).exterior, r["laneM"])
        for j in range(r["spokes"]):
            angle = math.tau * j / r["spokes"]
            # Two cross-town axes end at dry gates. Other lanes meet the patrol walk.
            if j in (0, r["spokes"] // 2):
                continue
            # Keep endpoints fixed on both ring streets while bending the approach.
            reach = rad - 9 - core
            offsets = [0, 0]
            if winding:
                shift = reach * 0.078 * bend * (-1 if j % 2 else 1)
                offsets = [0, shift, -shift * 0.85, shift * 0.74, 0]
            path = []
            for i, q in enumerate(offsets):
                rho = core + reach * i / (len(offsets) - 1)
                path.append(
                    xy(
                        span / 2 + rho * math.cos(angle) - q * math.sin(angle),
                        length / 2 + rho * math.sin(angle) + q * math.cos(angle),
                    )
                )
            road(relief.arc(path) if winding else sh.LineString(path), r["laneM"])
        road(disk(cx, cy, rad - 9).exterior, r["laneM"])
    else:
        r["spokes"] = max(
            1, min(r["spokes"], int(span / (diagonal + 14 + span * 0.036)) - 1)
        )

        def side_lane(j):
            u = span * j / (r["spokes"] + 1)
            if widest and r["spokes"] == 1 and not t["waterM"]:
                # A single median lane can split the only usable block in two.
                # Move the lane, not the confirmed footprint or its orientation.
                width = widest["size"][across]
                clearance = r["laneM"] / 2 + 0.018 * span + 2
                if width + clearance > span / 2 - size * 0.065:
                    upper = widest["zone"] == ("north" if flip else "east")
                    if t["site"]["kind"] == "coast":
                        upper = t["site"]["side"] == "low"
                    shift = min(span * 0.37, width / 2 + clearance)
                    u += -shift if upper else shift
            if not winding:
                return [
                    xy(u + rng.uniform(-0.018, 0.018) * span, length * i / 5)
                    for i in range(6)
                ]
            amplitude = min(span / (r["spokes"] + 1) * 0.22, length * 0.047) * bend
            return [
                xy(
                    u + amplitude * rng.choice((-1, 1)) * rng.uniform(0.58, 1.14),
                    length * (i + (rng.uniform(-0.3, 0.3) if 0 < i < 8 else 0)) / 8,
                )
                for i in range(9)
            ]

        if rural and not t["waterM"]:
            roads = village_paths(ds, span, length, xy, t, r, rng, bend)
        else:
            for j in range(1, r["spokes"] + 1):
                road(
                    relief.arc(side_lane(j)),
                    r["laneM"],
                )
        for j, y in enumerate(np.arange(pitch, d, pitch)):
            offset = rng.random() * pitch
            while offset < w:
                step = pitch * rng.uniform(0.78, 1.24)
                x = offset + step * 0.5
                offset += step
                plots.append(
                    (
                        float(x),
                        float(y),
                        step * 0.92,
                        pitch * 0.91,
                        rng.uniform(-0.06, 0.06),
                    )
                )
    # The main road passes through both dry gates. Keep all other crossings inside.
    offsets = sorted(
        [0]
        + [
            (-1 if i % 2 else 1) * math.ceil(i / 2) * rad * 0.31
            for i in range(
                1, r["bridges"] or max(3, int(length / (pitch * r["interval"])))
            )
        ]
    )
    if not ring and not t["waterM"]:
        # Account for the unused 14% at each end before counting street intervals.
        along = max((a["size"][1 - across] for a in p["landmarks"]), default=0)
        count = min(
            round(length / (pitch * r["interval"])),
            1 + int(0.72 * length / (along + 16)),
        )
        offsets = [
            float(f)
            for f in np.linspace(
                -length * 0.36,
                length * 0.36,
                max(2, count),
            )
        ]
    bridges = []
    if rural and not ring and not t["waterM"]:
        offsets = []
    for off in offsets:
        if ring and abs(off) > rad * 0.78:
            continue
        extent = (
            span * 0.5 if not ring or not off else math.sqrt((rad - 9) ** 2 - off**2)
        )
        v = length / 2 + off
        line = sh.LineString([xy(span / 2 - extent, v), xy(span / 2 + extent, v)])
        if winding and not ring and not t["waterM"]:
            amp = min(length * 0.034, span * 0.035) * bend
            line = relief.arc(
                [
                    xy(
                        span * (i + (rng.uniform(-0.3, 0.3) if 0 < i < 7 else 0)) / 7,
                        v + amp * rng.choice((-1, 1)) * rng.uniform(0.45, 1.15),
                    )
                    for i in range(8)
                ]
            )
        width = r["mainM"] if off == 0 else r["laneM"] + 1
        if core and abs(off) < core:
            for part in sh.get_parts(line.difference(disk(cx, cy, core))):
                road(part, width)
        else:
            road(line, width)
        if t["waterM"]:
            cross = line.intersection(water.buffer(2))
            require(
                cross.geom_type == "LineString" and not cross.is_empty,
                "道路没有跨过两岸",
            )
            bridges.append(
                dict(ends=[list(cross.coords[0]), list(cross.coords[-1])], widthM=width)
            )
    # Only run both embankment lanes when they do not sever requested
    # natural banks. The existing village side lanes still join the bridges.
    open_bank = rural and any(a.get("bank") == "river" for a in p.get("openAreas", []))
    if t["waterM"] and not open_bank:
        for side in (-1, 1):
            for line in sh.get_parts(
                center.offset_curve(side * (t["waterM"] / 2 + 5)).intersection(city)
            ):
                if line.geom_type == "LineString":
                    road(line, r["laneM"])
    reserves = []
    # A village has one through path. Select reserves from the remaining
    # parcels below, since clipping that single path disconnects its branches.
    if (
        p.get("openAreas")
        and not rural
        and not (ring or channel or t["waterM"] or p["landmarks"] or not coast.is_empty)
    ):
        from wb.open_land import blocks

        reserves, _ = blocks(city, p)
        if reserves:
            keep = sh.union_all([sh.box(*b) for b in reserves])
            roads = [
                dict(pointsM=list(segment.coords), widthM=row["widthM"])
                for row in roads
                for segment in sh.get_parts(
                    sh.LineString(row["pointsM"]).difference(
                        keep.buffer(row["widthM"] / 2 + 1)
                    )
                )
                if segment.length > 2
            ]
    ways = sh.union_all(
        [sh.LineString(row["pointsM"]).buffer(row["widthM"] / 2) for row in roads]
    ).intersection(land)
    shore = water.union(coast).buffer(2)
    usable = city.difference(shore.buffer(1))
    free = usable.difference(ways.buffer(0.25))
    if reserves:
        free = free.difference(keep.buffer(0.7))
    if channel:
        from .aqueduct import reserve

        strip, route = reserve(p["size"], usable, ways, channel, not flip)
        free = free.difference(strip)
    # Site civic buildings before the housing lots, without treating a road as a parcel.
    pair_receipt = []
    fixed, areas, squares, free = _place_landmarks(
        p,
        free,
        plots,
        core,
        rng,
        water.union(coast),
        pairs=pairs,
        receipt=pair_receipt,
        bridges=bridges,
    )
    if p.get("openAreas") and not reserves and not ring:
        from wb.open_land import blocks

        reserves, free = blocks(
            free, p, dict(river=water.difference(coast), shore=coast)
        )
    sh.prepare(free)
    lots = []
    bearings = []
    for x, y, a, b, angle in plots:
        for scale in (1, 0.83, 0.68, 0.54):
            dx, dy = a * scale, b * scale
            if min(dx, dy) < 6:
                break
            poly = sh.Polygon(terraces.pad(x, y, angle, dx, dy))
            if free.covers(poly):
                lots.append([x, y, dx, dy, layout.nearest(ds, x, y, p)])
                bearings.append(angle)
                break
    shared = None
    if rural and rural.get("common"):
        from . import commons

        shared = commons.reserve(p, ds, free, ways, rng)
    require(lots or shared, "没有可建住宅的地块")
    if shared:
        lots, bearings, path, common = shared
        roads.append(path)
        centers = [common["centerM"]]
    elif rural:
        lots, bearings, centers = cluster(
            lots, bearings, ds, ways, water.union(coast), p, rng, reserves
        )
    paths = [sh.LineString(row["pointsM"]) for row in roads]
    graph = dict(
        junctions=sum(a.intersects(b) for i, a in enumerate(paths) for b in paths[:i]),
        blocks=len(relief.polygons(usable.difference(ways))),
        riverCrossings=len(bridges),
        gradeSeparated=0,
        ramps=0,
        levels=1,
    )
    net = dict(
        version="Settlement-1",
        terrain=t,
        centerM=list(center.coords),
        roads=roads,
        bridges=bridges,
        radiusM=rad if ring else 0,
        bearingRad=bearings,
        plazas=[list(b.bounds) for b in areas],
        camera=[
            [
                *max(paths, key=lambda v: v.length)
                .interpolate(f, normalized=True)
                .coords[0],
                0,
            ]
            for f in (0.35, 0.41)
        ]
        if not offsets
        else [
            [*xy(span * 0.26, length / 2 + offsets[len(offsets) // 2]), 0],
            [*xy(span * 0.42, length / 2 + offsets[len(offsets) // 2]), 0],
        ],
    )
    if ring and "moat" in traits:
        inner = rad + size * 0.025
        outer = rad + size * 0.052
        net["moat"] = dict(
            innerRadiusM=inner, outerRadiusM=outer, widthM=round(outer - inner, 3)
        )
        for sign in (-1, 1):
            bridges.append(
                dict(
                    ends=[
                        xy(span / 2 + sign * r, length / 2)
                        for r in (inner - 2, outer + 2)
                    ],
                    widthM=r["mainM"],
                )
            )
    if rural:
        positions = np.asarray([lot[:2] for lot in lots])
        separation = np.linalg.norm(
            positions[:, None, :] - positions[None, :, :], axis=-1
        )
        np.fill_diagonal(separation, np.inf)
        net["rural"] = dict(
            pattern=rural.get("pattern", "grouped"),
            medianNearestM=round(float(np.median(separation.min(axis=1))), 3)
            if len(lots) > 1
            else None,
            centersM=centers,
            homes=len(lots),
            lotsM=[[*lot[:4], a] for lot, a in zip(lots, bearings)],
        )
        if shared:
            net["rural"]["common"] = common
    if pairs:
        net["sitePairs"] = dict(
            version="SitePair-1", requested=pairs, placed=pair_receipt
        )
    if squares:
        net["squares"] = squares
    if reserves:
        net["openBlocksM"] = reserves
        if rural and not channel:
            margins = [
                dict(plot=i, bank=a["bank"], use=a["use"])
                for i, a in enumerate(p.get("openAreas", []))
                if a.get("bank") in ("river", "shore")
                and a["use"] in ("sand", "wetland")
            ]
            if margins:
                net["bankMargins"] = margins
    if channel:
        net["aqueduct"] = route
        graph["aqueductCrossings"] = route["crossings"]
    if rural and (traits or {}).get("upland"):
        from . import hillside

        hillside.grade(net, p["size"], water)
    return r, (net, graph, fixed, lots)


def curtain(m, size, net, street, water):
    w, d, h = size
    radius = net["radiusM"]
    count = street["towers"]
    height = min(street["wallHeightM"], h * 0.54, radius * 0.12)
    thickness = min(5, max(2, radius * 0.016))
    color = street["wall"]
    steps = count * max(4, round(math.tau * radius / (count * 6)))
    pts = [
        (
            w / 2 + radius * math.cos(math.tau * i / steps),
            d / 2 + radius * math.sin(math.tau * i / steps),
        )
        for i in range(steps)
    ]
    dry = sh.LineString(
        [(0, d / 2), (w, d / 2)]
        if net["terrain"]["axis"] == "y"
        else [(w / 2, 0), (w / 2, d)]
    )
    # Dry gates sit on the transverse axis; water gates follow the actual banks.
    openings = []
    for i, a in enumerate(pts):
        line = sh.LineString((a, pts[(i + 1) % steps]))
        openings.append(
            "water"
            if not water.is_empty and line.distance(water) < thickness + 2
            else "gate"
            if line.distance(dry) < thickness + 3
            else ""
        )
    gates = [i for i, k in enumerate(openings) if k and k != openings[i - 1]]
    require(
        sum(openings[i] == "gate" for i in gates) == 2
        and sum(openings[i] == "water" for i in gates) == (0 if water.is_empty else 2),
        "门洞与河岸没有分开",
    )
    towers = 0
    for i, (x, y) in enumerate(pts):
        u, v = pts[(i + 1) % steps]
        a = math.atan2(v - y, u - x)
        length = math.hypot(u - x, v - y)
        z = height * 0.62 if openings[i] else 0

        def block(
            col,
            bottom,
            top,
            depth,
            offset=0,
            span=None,
            x=x,
            y=y,
            u=u,
            v=v,
            a=a,
            length=length,
        ):
            m.box(
                col,
                (
                    (x + u) / 2 + offset * math.cos(a),
                    (y + v) / 2 + offset * math.sin(a),
                    (top + bottom) / 2,
                ),
                (span or length + 0.32, depth, top - bottom),
                a,
            )

        block(color, z, height, thickness)
        block("stone", height, height + 0.48, thickness + 0.36)
        for j in (-1, 0, 1):
            block(
                color,
                height + 0.48,
                height + 1.34,
                thickness * 0.82,
                j * length / 3,
                length * 0.17,
            )
        if openings[i] != openings[i - 1] or (
            not openings[i] and i % (steps // count) == 0
        ):
            towers += 1
            r = thickness * 0.93
            m.rod(color, (x, y, 0), (x, y, height * 1.25), r, 8)
            m.rod("stone", (x, y, height * 1.19), (x, y, height * 1.27), r * 1.15, 8)
            m.rod(
                street["gateRoof"],
                (x, y, height * 1.27),
                (x, y, height * 1.65),
                r * 1.24,
                8,
                top=0.08,
            )
    return dict(
        radiusM=radius,
        segments=steps,
        heightM=height,
        towers=towers,
        landGates=2,
        waterGates=len(gates) - 2,
        gateStartsM=[list(pts[i]) for i in gates],
    )


def terrain(net, size, street, seed):
    w, d, h = size
    m = Shapes()
    land = sh.box(0, 0, w, d)
    t = net["terrain"]
    river = civil.river(net, land)
    water = river
    if moat := net.get("moat"):
        outer = disk(w / 2, d / 2, moat["outerRadiusM"])
        inner = disk(w / 2, d / 2, moat["innerRadiusM"])
        water = water.union(outer.difference(inner))
    ways = sh.union_all(
        [
            sh.LineString(row["pointsM"]).buffer(row["widthM"] / 2)
            for row in net["roads"]
        ]
    ).intersection(land)
    if net.get("quayLinks"):
        ways = ways.union(
            sh.union_all(
                [sh.LineString(line).buffer(1.08) for line in net["quayLinks"]]
            )
        )
    shore = water.buffer(1.5).intersection(land)
    dry = land.difference(shore)
    cuts = sh.Polygon()
    if net.get("millRaces"):
        from . import millrace

        channels = []
        for row in net["millRaces"]:
            if row["connected"]:
                channels.append(millrace.channel(row))
                millrace.pour(m, row)
        if channels:
            cuts = sh.union_all(channels, grid_size=0.002)
            water = water.union(cuts)
            dry = dry.difference(cuts)
    m.block("stone", w / 2, d / 2, -2.25, w, d, 0.5)
    civil.extrude(m, "water", water, -2, -0.85)
    civil.extrude(m, "sand", shore.difference(water), -2, -0.45)
    rad = net["radiusM"]
    natural = highland.Surface(size, t, net["centerM"]).natural
    occupied = []
    lifted = False
    if rural := net.get("rural"):
        occupied = [
            sh.Polygon(terraces.pad(x, y, a, dx, dy))
            for x, y, dx, dy, a in rural["lotsM"]
        ]
        occupied += [sh.box(*q) for q in [*net["plazas"], *net.get("openBlocksM", [])]]
        if common := rural.get("common"):
            from . import commons

            occupied.append(commons.footprint(common))
            commons.build(m, common, h, street["pavement"])
        if net.get("bankMargins"):
            from wb import shore_land

            for color, strip in shore_land.fringes(net, size, dry, ways, occupied):
                civil.extrude(m, color, strip, -2, 0)
                dry = dry.difference(strip)
                occupied.append(strip)
        lifted = bool(t["hills"] and not rad)
    grade = None
    if lifted and rural.get("grade"):
        from . import hillside

        grade = hillside.Field(net)
    peak = 0.0
    if lifted:
        # Keep the actual reservations at datum. Preserve the authored landform
        # between clusters, not just in a strip along the outside of the map.
        fixed = [*occupied, ways, shore]
        spatial = sh.STRtree(fixed)
        graded = sh.union_all(
            [v.buffer(0.65, quad_segs=2) for v in fixed], grid_size=0.001
        )

    def surface(x, y):
        nonlocal peak
        if lifted:
            points = sh.points(np.asarray(x).reshape(-1), np.asarray(y).reshape(-1))
            ids = spatial.nearest(points)
            distance = sh.distance(points, spatial.geometries[ids]).reshape(np.shape(x))
            run = np.maximum(0, distance - 0.7)
            height = np.minimum(
                np.minimum(h * 0.44, natural(x, y)), run * 0.52
            ) * highland.smooth(run / 7)
            if grade is not None:
                height = np.maximum(height, grade(x, y))
            peak = max(peak, float(np.max(height, initial=0)))
            return height
        dist = (
            np.hypot(x - w / 2, y - d / 2) - rad - 7
            if rad
            else min(w, d) * 0.06
            - np.minimum(np.minimum(x, w - x), np.minimum(y, d - y))
        )
        return np.minimum(h * 0.44, natural(x, y)) * highland.smooth(
            dist / (min(w, d) * 0.06)
        )

    tiles = [
        sh.box(x, y, x + 40, y + 40)
        for x in range(0, math.ceil(w), 40)
        for y in range(0, math.ceil(d), 40)
    ]
    # Triangles must not interpolate a distant hillside through a flat house lot.
    plateau = disk(w / 2, d / 2, rad + 5) if rad else land.buffer(-min(w, d) * 0.06)
    if lifted:
        plateau = graded
    base = "sand" if t["surface"] == "sand" else "grass"
    if base == street["pavement"]:
        # Keep packed-earth lanes distinct from the surrounding desert.
        base = "ochre"
    # Recess the plaza bedding. Two surfaces at z=0 caused speckling around
    # every courtyard, especially visible when approaching from above.
    pads = sh.union_all([sh.box(*b) for b in net["plazas"]])
    flat = dry.intersection(plateau)
    if grade is not None:
        grade.ground(m, base, flat, pads, ways, tiles)
    else:
        civil.extrude(m, base, flat, -2, -0.08 if rad or not pads.is_empty else 0)
    terraces.terrain_patch(m, base, dry.difference(plateau), tiles, surface, -2, 0)
    if rad:
        # A packed earth core and riverside greens inside the patrol walk.
        core = disk(w / 2, d / 2, rad - 13).difference(shore.buffer(6))
        civil.extrude(m, base, flat.difference(core).difference(pads), -0.08, 0)
        civil.extrude(
            m,
            "road" if street["pavement"] == "sand" else "sand",
            core.difference(pads),
            -0.08,
            0,
        )
    elif grade is None and not pads.is_empty:
        civil.extrude(m, base, flat.difference(pads), -0.08, 0)

    paved = ways.difference(shore)
    terraces.terrain_patch(
        m, street["pavement"], paved, tiles, surface, -2 if grade else -0.14, 0.045
    )
    for index, (x, y, u, v) in enumerate(net["plazas"]):
        # Only open squares can rise above the grass. Foundations start at z=0.
        z = -0.025 if index in net.get("squares", ()) else -0.05
        finish = base if rural and index not in net.get("squares", ()) else "paving"
        if not cuts.is_empty and cuts.intersects(sh.box(x, y, u, v)):
            civil.extrude(
                m, finish, sh.box(x, y, u, v).difference(cuts), z - 0.05, z + 0.05
            )
        else:
            m.block(finish, (x + u) / 2, (y + v) / 2, z, u - x, v - y, 0.1)
    for bridge in net["bridges"]:
        (x, y), (u, v) = bridge["ends"]
        a = math.atan2(v - y, u - x)
        length = math.hypot(u - x, v - y) + 0.65
        width = bridge["widthM"]
        m.box(
            street["bridge"],
            ((x + u) / 2, (y + v) / 2, -0.16),
            (length, width, 0.44),
            a,
        )
        for side in (-1, 1):
            px, py = (
                (x + u) / 2 - math.sin(a) * width * 0.47 * side,
                (y + v) / 2 + math.cos(a) * width * 0.47 * side,
            )
            m.box(street["bridge"], (px, py, 0.52), (length, 0.27, 0.92), a)
            for pos in (-0.27, 0.27):
                m.box(
                    "stone",
                    (
                        px + length * pos * math.cos(a),
                        py + length * pos * math.sin(a),
                        -0.56,
                    ),
                    (1.1, 0.6, 1.25),
                    a,
                )
    if rad:
        net["enclosure"] = curtain(m, size, net, street, river)
    green = dry.difference(ways.buffer(1)).difference(
        disk(w / 2, d / 2, rad + 7) if rad else land.buffer(-min(w, d) * 0.06)
    )
    if rural:
        green = dry.difference(ways.buffer(1.5)).difference(
            sh.union_all(occupied).buffer(1.2)
        )
        green = green.difference(water.buffer(6))
    # Fields and groves occupy only the unbuilt margin.
    rng = random.Random(seed)
    fields_count = 0
    pitch = max(15, min(w, d) / 19)
    plots = []
    if t["surface"] != "sand" and not net.get("rural"):
        sh.prepare(green)
        for x in np.arange(2, w, pitch):
            for y in np.arange(2, d, pitch):
                rect = sh.box(x, y, x + pitch - 1, y + pitch - 1)
                if green.covers(rect) and rng.random() < 0.54:
                    plots.append(rect)
                    terraces.terrain_patch(
                        m,
                        rng.choice(["olive", "lime", "sand", "ochre"]),
                        rect,
                        [rect],
                        surface,
                        -0.04,
                        0.08,
                    )
                    fields_count += 1
    species = street.get("treeType", "none" if t["surface"] == "sand" else "pine")
    trees = terraces.grove(
        m,
        green.difference(sh.union_all(plots)),
        surface,
        size,
        seed,
        street["groves"],
        species,
    )
    net["countryside"] = dict(fields=fields_count, trees=trees, treeType=species)
    if lifted:
        net["countryside"]["peakSampleM"] = round(peak, 3)
    return m
