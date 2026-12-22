"""Settlement-1. Metric ENU road, river and enclosure reservations shared by all builders."""

import math
import random
import re

import numpy as np
import shapely as sh

from wb.common import fields, number, require

from . import civil, highland, layout, plan, relief, site, terraces
from .forms import Shapes

BRIEF = """ 另加 civic 对象 {"preindustrial":false,"roundWall":false,"river":false,"dense":false}。依据语义独立判断是否前工业时代、是否要求环形城墙、是否有贯穿河道和高密度。中世纪、异世界轻小说初始城邦等优先传统石木低层、暖色坡顶和日景，非现代场景不可用霓虹、汽车和公路。没有明确夜景时日景。城墙、城门、水门和河流为跨区结构，绝不能写入 landmarks。环城场地优先接近正方形，未指定时建议 520–690 米，场高 55–90 米；密集低层 lotM 14–18 米。保留各具名机构，独立列出，明确用途和相对尺度。主要公共建筑应显著高于周围住宅，大厅宜高18–25米，教堂含尖塔宜高35–50米。环城外围保留农田和林地，全场覆盖目标含郊野，宜取0.18–0.22。"""
ROUTES = """D 为步行城镇规划道路与跨区接口。返回 {"spokes":6,"interval":3,"mainM":6,"laneM":3,"bridges":3}。spokes 选4、6或8条放射街（无环墙时为纵街数），interval 每隔2至5排设置主巷，主街宽4至9米，次巷宽2至4米。bridges 是跨河桥数1到5，无河填0。环路和街巷、桥、墙门应共享路网预留。"""
STREET = """你负责跨区城防、道路、桥和街景。返回 {"pavement":"sand","wall":"limestone","gateRoof":"tile","wallHeightM":13,"towers":24,"bridge":"stone","groves":1.0}。路面选sand、paving、stone、road，墙选limestone、stone、brick、ivory，塔顶选tile、clay、slate、brick、patina，墙高7至20米，塔数10至40，桥选stone或oak，林地密度0.4至1.6。按题材决定，未要求城墙或河流时相关值不执行。"""
FACADE = """你是本区建造 E。按本区技能和题材决定外墙和木构用色，低层建筑为主，返回 {"walls":["cream","ivory"],"timber":"walnut","pitchM":3.3}。墙面选2至4种不同颜色，限 ivory,cream,limestone,stone,brick,clay,linen,white,ochre,sand,oak,slate,maple，梁柱选 oak,walnut,mahogany,cherry,brick,stone，层高2.7到5米。"""
WALL = re.compile(r"城墙|城垣|城防围墙|环墙|city walls?", re.I)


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
            all(a["type"] == "building" for a in p["landmarks"]),
            "步行城镇只接受独立建筑地标，街景由跨区 E 处理",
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


def street(r):
    fields(r, "pavement wall gateRoof wallHeightM towers bridge groves")
    require(
        r["pavement"] in ("sand", "paving", "stone", "road")
        and r["wall"] in ("limestone", "stone", "brick", "ivory")
        and r["gateRoof"] in ("tile", "clay", "slate", "brick", "patina")
        and r["bridge"] in ("stone", "oak")
        and number(r["wallHeightM"], 7, 20)
        and type(r["towers"]) is int
        and 10 <= r["towers"] <= 40
        and number(r["groves"], 0.4, 1.6),
        "请核对城防和路面参数",
    )
    return r


def disk(cx, cy, r):
    return sh.Point(cx, cy).buffer(r, quad_segs=48)


def prepare(p, ds, t, r):
    fields(r, "spokes interval mainM laneM bridges")
    require(
        r["spokes"] in (4, 6, 8)
        and type(r["spokes"]) is int
        and type(r["interval"]) is int
        and 2 <= r["interval"] <= 5
        and number(r["mainM"], 4, 9)
        and number(r["laneM"], 2, 4)
        and type(r["bridges"]) is int
        and (1 <= r["bridges"] <= 5 if t["waterM"] else r["bridges"] == 0),
        "检查街宽、间隔、辐射方向数和桥数",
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
    diagonal = max((math.hypot(*a["size"][:2]) for a in p["landmarks"]), default=0)
    r = dict(r, interval=max(r["interval"], math.ceil((diagonal + 9) / pitch)))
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
            if i % r["interval"] == 0:
                road(disk(cx, cy, a).exterior, r["laneM"])
        for j in range(r["spokes"]):
            angle = math.tau * j / r["spokes"]
            # Two cross-town axes end at dry gates. Other lanes meet the patrol walk.
            if j in (0, r["spokes"] // 2):
                continue
            road(
                sh.LineString(
                    [
                        xy(span / 2, length / 2),
                        xy(
                            span / 2 + (rad - 9) * math.cos(angle),
                            length / 2 + (rad - 9) * math.sin(angle),
                        ),
                    ]
                ),
                r["laneM"],
            )
        road(disk(cx, cy, rad - 9).exterior, r["laneM"])
    else:
        r["spokes"] = max(1, min(r["spokes"], int(span / (diagonal + 9)) - 1))
        for j in range(1, r["spokes"] + 1):
            u = span * j / (r["spokes"] + 1)
            road(
                relief.arc(
                    [
                        xy(u + rng.uniform(-0.018, 0.018) * span, length * i / 5)
                        for i in range(6)
                    ]
                ),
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
        offsets = [
            float(f)
            for f in np.linspace(
                -length * 0.36,
                length * 0.36,
                max(3, round(length / (pitch * r["interval"]))),
            )
        ]
    bridges = []
    for off in offsets:
        if ring and abs(off) > rad * 0.78:
            continue
        extent = (
            span * 0.5 if not ring or not off else math.sqrt((rad - 9) ** 2 - off**2)
        )
        v = length / 2 + off
        line = sh.LineString([xy(span / 2 - extent, v), xy(span / 2 + extent, v)])
        width = r["mainM"] if off == 0 else r["laneM"] + 1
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
    if t["waterM"]:
        for side in (-1, 1):
            for line in sh.get_parts(
                center.offset_curve(side * (t["waterM"] / 2 + 5)).intersection(city)
            ):
                if line.geom_type == "LineString":
                    road(line, r["laneM"])
    ways = sh.union_all(
        [sh.LineString(row["pointsM"]).buffer(row["widthM"] / 2) for row in roads]
    ).intersection(land)
    shore = water.union(coast).buffer(2)
    usable = city.difference(shore.buffer(1))
    free = usable.difference(ways.buffer(0.25))
    # Site civic buildings before the housing lots, without treating a road as a parcel.
    fixed = []
    areas = []
    for spec in p["landmarks"]:
        a, b, _ = spec["size"]
        for j in range(spec["count"]):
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
            pts = [(x, y) for x, y, *_ in plots] + [
                (rng.uniform(0.1, 0.9) * w, rng.uniform(0.1, 0.9) * d)
                for _ in range(1800)
            ]
            pts.sort(key=lambda q: math.hypot(q[0] - w * u, q[1] - d * v))
            positions = np.asarray(pts)
            boxes = sh.box(
                positions[:, 0] - a / 2 - 1,
                positions[:, 1] - b / 2 - 1,
                positions[:, 0] + a / 2 + 1,
                positions[:, 1] + b / 2 + 1,
            )
            sh.prepare(free)
            ok = np.flatnonzero(sh.covers(free, boxes))
            require(
                len(ok),
                "道路间距不足以容纳地标 "
                + spec["name"]
                + "，请增大巷道间隔或减少辐射街",
            )
            # Favour a public forecourt with a clear southern approach.
            idx = ok[0]
            plaza = boxes[idx]
            for margin in (6, 3):
                fronts = sh.box(
                    positions[ok, 0] - a / 2 - margin,
                    positions[ok, 1] - b / 2 - 1.6 * margin,
                    positions[ok, 0] + a / 2 + margin,
                    positions[ok, 1] + b / 2 + margin * 0.6,
                )
                good = np.flatnonzero(sh.covers(free, fronts))
                if len(good):
                    idx = ok[good[0]]
                    plaza = fronts[good[0]]
                    break
            x, y = pts[idx]
            fixed.append((spec, x, y, j))
            areas.append(plaza)
            free = free.difference(plaza.buffer(2))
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
    require(lots, "没有可建住宅的地块")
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
            [*xy(span * 0.26, length / 2 + offsets[len(offsets) // 2]), 0],
            [*xy(span * 0.42, length / 2 + offsets[len(offsets) // 2]), 0],
        ],
    )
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
    water = civil.river(net, land)
    ways = sh.union_all(
        [
            sh.LineString(row["pointsM"]).buffer(row["widthM"] / 2)
            for row in net["roads"]
        ]
    ).intersection(land)
    shore = water.buffer(1.5).intersection(land)
    dry = land.difference(shore)
    m.block("stone", w / 2, d / 2, -2.25, w, d, 0.5)
    civil.extrude(m, "water", water, -2, -0.85)
    civil.extrude(m, "sand", shore.difference(water), -2, -0.45)
    rad = net["radiusM"]
    natural = highland.Surface(size, t, net["centerM"]).natural

    def surface(x, y):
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
    base = "sand" if t["surface"] == "sand" else "grass"
    civil.extrude(m, base, dry.intersection(plateau), -2, -0.08 if rad else 0)
    terraces.terrain_patch(m, base, dry.difference(plateau), tiles, surface, -2, 0)
    if rad:
        # A packed earth core and riverside greens inside the patrol walk.
        core = disk(w / 2, d / 2, rad - 13).difference(shore.buffer(6))
        civil.extrude(m, base, dry.intersection(plateau).difference(core), -0.08, 0)
        civil.extrude(
            m, "road" if street["pavement"] == "sand" else "sand", core, -0.08, 0
        )

    paved = ways.difference(shore)
    terraces.terrain_patch(m, street["pavement"], paved, tiles, surface, -0.14, 0.045)
    for x, y, u, v in net["plazas"]:
        m.block("paving", (x + u) / 2, (y + v) / 2, -0.05, u - x, v - y, 0.1)
        # Timber benches and standards at the ends of a sufficiently wide forecourt.
        if u - x >= 17 and v - y >= 15:
            for side in (x + 0.68, u - 0.68):
                m.block("oak", side, y + 2, 0.53, 0.53, 2.5, 0.18)
                for yy in (y + 1.2, y + 2.8):
                    m.block("walnut", side, yy, 0.25, 0.4, 0.28, 0.5)
                m.rod("walnut", (side, y + 0.55, 0), (side, y + 0.55, 4.8), 0.09, 6)
                m.block(street["gateRoof"], side, y + 1.15, 3.5, 0.1, 1.24, 2.1)
                m.block("gold", side, y + 1.15, 2.66, 0.115, 1.26, 0.12)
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
        net["enclosure"] = curtain(m, size, net, street, water)
    green = dry.difference(ways.buffer(1)).difference(
        disk(w / 2, d / 2, rad + 7) if rad else land.buffer(-min(w, d) * 0.06)
    )
    # Fields and groves occupy only the unbuilt margin.
    rng = random.Random(seed)
    fields_count = 0
    pitch = max(15, min(w, d) / 19)
    plots = []
    if t["surface"] != "sand":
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
    trees = terraces.grove(
        m, green.difference(sh.union_all(plots)), surface, size, seed, street["groves"]
    )
    net["countryside"] = dict(fields=fields_count, trees=trees)
    return m
