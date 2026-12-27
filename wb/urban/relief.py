"""Relief-1. ENU metres. A local valley frame maps either major drainage axis."""

import math
import re
from itertools import combinations

import numpy as np
import shapely as sh
from shapely import LineString, Point, box

from wb.common import Invalid, fields, number, require, vector

from . import density, highland, landmarks, layout

LAND = """你是地形规划 B。根据城市功能、尺度、地理和用户方向选择谷地、河道与山坡，留出可建的街区。只返回含 axis、spine、waterM、hills、surface 的对象。axis 是河流或谷地延伸方向，y南北、x东西。spine 为沿该轴 0,25,50,75,100% 五处的横向中心百分数，均在28到72，相邻差≤20，要求蜿蜒时中心百分数宜有15至23的总摆幅，自然转折。waterM 为河宽米，0表示无河，否则6至横向宽度的16%。hills 为0至5组山坡 [世界x百分数,世界y百分数,半径米,高度米]，西南为(0,0)，东北为(100,100)，北侧y大于50。选河道两侧或边缘，半径12至场地短边的35%，高度3至场高。surface 可选 grass sand slabs concrete。保留明确要求的山坡、河道，不要把自然地物放入地标清单。"""
ROUTES = """你是跨区交通 D。根据 B 的地形、用途、地标留出空间。只输出含 along, across, fly, liftM 四个字段的对象。针对当前河谷设计，横线弓高可取场地纵深的4%至8%，交替偏转，避免只弯几米。along 为顺河曲线道路，每项[横向位置百分数,宽度米]，位置在7至93，严格递增至少差7，在50两侧各有至少一条。across 为跨河线路，每项[起点纵向百分数,终点纵向百分数,宽度米,曲线弓高米]，从横向0延伸到100%，起终点在8至92，从左至右依次列出，所有第一列自小到大，所有第二列也必须自小到大，禁止反序，弓高绝对值小于纵深的10%。每方向2到8条、宽5至16米。优先留足可建空间，道路中心间距宜85至130米。适当错开，避免均匀棋盘。fly 指定一条跨区高架，从1开始计数，优先中部。无需高架时 fly 和 liftM 均为0，否则桥面抬升6到14米。立交需包含一条高架。其余横线在跨水处为平桥。"""


def wants(text):
    return bool(
        re.search(
            r"山坡|起伏|依山|沿坡|半山|盘山|山脊|等高线|山地|山城|坡地|地形|丘陵|山谷|山脚|滨水|河|江|桥梁|高架|立交|曲线|不规则|弯曲|沿岸|river|canal|hilly|hill|terrain|viaduct|interchange|curved|irregular",
            text,
            re.I,
        )
    )


HILL_FEATURES = "山坡|丘陵|山丘|起伏|依山|沿坡|山地|山城|盘山|山脊|等高线"


def feature_requirement(text, feature):
    if re.search(
        r"(?:不要|没有|无需|禁止|不设|不含|不需要|无)(?:设置|修建)?(?:" + feature + ")",
        text,
    ):
        return False
    return True if re.search(feature, text) else None


def validate(t, p, text):
    fields(t, "axis spine waterM hills surface" + (" site" if "site" in t else ""))
    axis = t["axis"]
    require(
        axis in ("x", "y") and t["surface"] in ("grass", "sand", "slabs", "concrete"),
        "地形轴或材质无效",
    )
    w, d, h = p["size"]
    cross = w if axis == "y" else d
    s = t["spine"]
    require(
        vector(s, 5, 28, 72) and all(abs(x - y) <= 20 for x, y in zip(s, s[1:])),
        "河道控制点须有5个，位于28–72且相邻差不超过20",
    )
    require(
        number(t["waterM"], 6, cross * 0.16) or number(t["waterM"], 0, 0),
        "河宽超出场地",
    )
    require(
        isinstance(t["hills"], list)
        and len(t["hills"]) <= 5
        and all(
            vector(a, 4, 0)
            and max(a[:2]) <= 100
            and 12 <= a[2] <= min(w, d) * 0.35
            and 3 <= a[3] <= h
            for a in t["hills"]
        ),
        "山坡半径、高度或位置无效",
    )
    for feature, present in [
        (r"河道|河流|跨河|沿河|运河", t["waterM"] > 0),
        (HILL_FEATURES, bool(t["hills"])),
    ]:
        requested = feature_requirement(text, feature)
        if requested is False:
            require(not present, "请移除用户排除的地形要素")
        elif requested:
            require(present, "需要保留 " + feature)
    for directions in re.findall(
        r"((?:[东西][南北][和及与、或]*)+)(?:有|设有|布置|是|各有)?(?:绿色|的|两处|两座|两片|两侧)*(?:山坡|山丘|丘陵)",
        text,
    ):
        for xx, yy in re.findall(r"([东西])([南北])", directions):
            require(
                any(
                    (x - 50) * (1 if xx == "东" else -1) > 0
                    and (y - 50) * (1 if yy == "北" else -1) > 0
                    for x, y, _, _ in t["hills"]
                ),
                xx + yy + "需要山坡，西南(0,0)，东北(100,100)",
            )
    if re.search("南北(?:走向|向)?(?:的)?(?:河|运河|江)", text):
        require(axis == "y", "河流须为南北向")
    if re.search("东西(?:走向|向)?(?:的)?(?:河|运河|江)", text):
        require(axis == "x", "河流须为东西向")
    if re.search(r"曲流|蜿蜒|弯曲河道|河道弯曲", text):
        require(
            max(s) - min(s) >= 8
            and max(abs(x - (s[0] + (s[4] - s[0]) * i / 4)) for i, x in enumerate(s))
            >= 5,
            "河道需要可见的弯曲，请在中段明显转向，不能只有斜直线",
        )
    return t


def sample(line, step=6):
    return [
        line.interpolate(float(x))
        for x in np.linspace(0, line.length, max(3, math.ceil(line.length / step) + 1))
    ]


def arc(controls):
    points = np.asarray(controls)
    for _ in range(3):
        mid = (points[1:] + points[:-1]) / 2
        points = np.vstack(
            [
                points[0],
                np.stack(
                    [(points[:-1] + mid) * 0.5, (mid + points[1:]) * 0.5], 1
                ).reshape(-1, 2),
                points[-1],
            ]
        )
    return LineString(points)


def polygons(geom):
    return [g for g in sh.get_parts(geom) if g.geom_type == "Polygon" and g.area > 0.01]


def xyz(line, z):
    return [[round(x, 5), round(y, 5), round(z, 5)] for x, y in line.coords]


def graph(routes, ramps, blocks, water):
    """Only at-grade intersections connect directly. Ramps connect different layers."""
    nodes = []
    edges = []
    cuts = [[0.0, line.length] for line, _, _ in routes]
    junctions = 0
    over = 0

    def node(x, y, z):
        point = [round(x, 4), round(y, 4), round(z, 4)]
        if point not in nodes:
            nodes.append(point)
        return nodes.index(point)

    for a, b in combinations(range(len(routes)), 2):
        la, _, za = routes[a]
        lb, _, zb = routes[b]
        for pt in sh.get_parts(la.intersection(lb)):
            if pt.geom_type != "Point":
                continue
            if za != zb:
                over += 1
                continue
            junctions += 1
            cuts[a].append(la.project(pt))
            cuts[b].append(lb.project(pt))
    for ramp in ramps:
        i, j = ramp["join"]
        for k, pt in [(i, ramp["path"][0]), (j, ramp["path"][-1])]:
            cuts[k].append(routes[k][0].project(Point(pt[:2])))
        edges.append([node(*ramp["path"][0]), node(*ramp["path"][-1]), ramp["widthM"]])
    for (line, width, z), rows in zip(routes, cuts):
        ids = [node(*line.interpolate(t).coords[0], z) for t in sorted(set(rows))]
        edges.extend([a, b, width] for a, b in zip(ids, ids[1:]) if a != b)
    reached = {0}
    while True:
        before = len(reached)
        for a, b, _ in edges:
            if a in reached or b in reached:
                reached.update((a, b))
        if len(reached) == before:
            break
    require(len(reached) == len(nodes), "跨区域路网未连通，请调整跨线与匝道")
    return dict(
        nodesM=nodes,
        edges=edges,
        junctions=junctions,
        gradeSeparated=over,
        blocks=len(blocks),
        ramps=len(ramps),
        riverCrossings=sum(1 for line, _, _ in routes if line.intersects(water)),
    )


def connections(routes, fly, n, extent, water):
    if fly < 0:
        return []
    deck, width, lift = routes[fly]
    ramps = []
    # Opposite directional approaches. Endpoints lie on real centre lines.
    for hand, indices in [(-1, range(n)), (1, reversed(range(n)))]:
        for k in indices:
            road, _, _ = routes[k]
            crossing = deck.intersection(road)
            if crossing.geom_type != "Point" or crossing.is_empty:
                continue
            u, v = deck.project(crossing), road.project(crossing)
            if (u - deck.length / 2) * hand < 0:
                continue
            run = max(55, lift * 9.8)
            options = []
            for direction in (-1, 1):
                end = road.interpolate(
                    max(2, min(road.length - 2, v + direction * run))
                )
                for side in (-hand, hand):
                    start = deck.interpolate(
                        max(3, min(deck.length - 3, u + side * run))
                    )
                    if min(start.distance(crossing), end.distance(crossing)) < 18:
                        continue
                    curve = arc([start.coords[0], crossing.coords[0], end.coords[0]])
                    if (
                        not extent.covers(curve.buffer(2.4))
                        or curve.distance(water) < 3
                    ):
                        continue
                    if curve.length < lift * 6:
                        continue
                    if any(
                        curve.distance(LineString([p[:2] for p in other["path"]])) < 6
                        for other in ramps
                    ):
                        continue
                    pts = sample(curve, 3)
                    # Keep the slip lane level until the entire ribbon clears the deck.
                    last = len(pts) - 1
                    merge = max(
                        i
                        for i, pt in enumerate(pts)
                        if deck.distance(pt) < width / 2 + 2.2
                    )
                    descent = curve.length * (last - merge) / last
                    if descent < lift * 6:
                        continue
                    path = [
                        [pt.x, pt.y, lift * min(1, (last - i) / (last - merge))]
                        for i, pt in enumerate(pts)
                    ]
                    options.append(
                        (
                            curve.length,
                            dict(
                                path=path,
                                widthM=4.4,
                                join=[fly, k],
                                grade=round(lift / descent, 4),
                            ),
                        )
                    )
            if options:
                ramps.append(max(options, key=lambda q: q[0])[1])
                break
    require(ramps, "匝道长度不足，降低高架高度或移到场地中央")
    return ramps


def solve(p, t, r, text, *, park=None):
    dense = density.requested(text, p)
    protect_bank = dense and re.search(
        r"绿带|公园|林荫|滨水绿地|岸边绿地|greenway|park", text, re.I
    )
    fields(r, "along across fly liftM")
    along, across = r["along"], r["across"]
    w, d, h = p["size"]
    flip = t["axis"] == "x"
    W, D = (d, w) if flip else (w, d)

    def xy(u, v):
        return (v, u) if flip else (u, v)

    require(
        isinstance(along, list)
        and 2 <= len(along) <= 8
        and all(vector(a, 2, 5, 93) and a[0] >= 7 and a[1] <= 16 for a in along)
        and along[0][0] < 50 < along[-1][0]
        and all(b[0] - a[0] >= 7 for a, b in zip(along, along[1:])),
        "纵线位置或宽度无效",
    )
    require(
        isinstance(across, list)
        and 2 <= len(across) <= 8
        and all(
            vector(a, 4)
            and min(a[:2]) >= 8
            and max(a[:2]) <= 92
            and 5 <= a[2] <= 16
            and abs(a[3]) <= 0.1 * D
            for a in across
        ),
        "横线参数超限",
    )
    require(
        all(a[0] < b[0] and a[1] < b[1] for a, b in zip(across, across[1:])),
        "跨河线路起终点应分别递增",
    )
    require(
        type(r["fly"]) is int
        and 0 <= r["fly"] <= len(across)
        and (
            number(r["liftM"], 6, min(14, h - 1.5))
            if r["fly"]
            else number(r["liftM"], 0, 0)
        ),
        "桥面高程或高架索引无效",
    )
    fly = len(along) + r["fly"] - 1 if r["fly"] else -1
    if re.search(
        r"(?:不要|没有|无需|不用|禁止|不建|不设|不含|不需要|无)(?:设置|修建)?高架|no (?:flyover|viaduct)",
        text,
        re.I,
    ):
        require(fly < 0, "用户明确排除了高架")
    elif re.search(r"立交|高架|viaduct|interchange", text, re.I):
        require(fly >= 0, "需要高架桥和匝道")
    boundary = box(0, 0, w, d)
    center = arc([xy(a * W / 100, i * D / 4) for i, a in enumerate(t["spine"])])
    if "site" in t:
        center = LineString([pt[:2] for pt in xyz(center, 0)])
    water = (
        center.buffer(t["waterM"] / 2, cap_style="square").intersection(boundary)
        if t["waterM"]
        else sh.Polygon()
    )
    from .site import sea

    coast = sea(t, w, d)
    lower, upper = 0, W
    if not coast.is_empty:
        water = water.union(coast)
        setback = (
            max(t["site"]["shorePct"]) * W / 100 + max(r[2] for r in across) / 2 + 3
        )
        if t["site"]["side"] == "low":
            lower = setback
        else:
            upper = W - setback
    peaks = [(x * w / 100, y * d / 100, radius, z) for x, y, radius, z in t["hills"]]

    surface = highland.Surface(p["size"], t, center.coords)

    def dodge(x, y, axis):
        return sum(
            math.tanh(3 * ((x, y)[axis] - (a, b)[axis]) / radius)
            * radius
            * 0.26
            * math.exp(-((x - a) ** 2 + (y - b) ** 2) / radius**2)
            for a, b, radius, _ in peaks
        )

    routes = []
    for j, (pct, width) in enumerate(along):
        coords = []
        for pt in sample(center, 10):
            u, v = xy(pt.x, pt.y)
            sign = -1 if pct < 50 else 1
            margin = t["waterM"] * 0.65 + width / 2 + 5 if t["waterM"] else 0
            side = u - lower if sign < 0 else upper - u
            u += sign * (margin + abs(pct - 50) / 50 * (side - margin))
            u += dodge(*xy(u, v), int(flip)) + min(7, W * 0.014) * math.sin(
                5 * v / D + j
            )
            coords.append(xy(min(W - 6, max(6, u)), v))
        line = arc(highland.contour(coords, surface, int(flip), min(9, W * 0.022)))
        require(
            line.distance(water)
            > width / 2 + (min(11, W * 0.035) if protect_bank else 1)
            if not water.is_empty
            else True,
            "沿岸道路侵入水面，向外移动",
        )
        routes.append((line, width, 0))
    for i, (a, b, width, bow) in enumerate(across):
        coords = []
        for k in range(17):
            f = k / 16
            v = D * (a * (1 - f) + b * f) / 100 + math.sin(math.pi * f) * bow
            v += dodge(*xy(f * W, v), int(not flip))
            coords.append(xy(lower + f * (upper - lower), min(D - 7, max(7, v))))
        routes.append(
            (
                arc(highland.contour(coords, surface, int(not flip), min(8, D * 0.02))),
                width,
                r["liftM"] if len(along) + i == fly else 0,
            )
        )
    n = len(along)
    for family in (routes[:n], routes[n:]):
        for (x, m, _), (y, q, _) in combinations(family, 2):
            require(x.distance(y) > (m + q) / 2 + 2, "同向辅路合并或减少，曲线间距不足")
    ramps = connections(routes, fly, n, boundary, water)
    if re.search(r"两岸.{0,8}匝道|匝道.{0,8}两岸", text):
        require(len(ramps) == 2, "须在两岸各预留匝道长度，调整纵线位置或降低高架")
    upper = None
    if fly >= 0 and highland.stacked(text):
        upper = highland.interchange(routes, ramps, fly, n, boundary, water, full=dense)
        require(routes[-1][2] + 1.5 <= h, "三层立交需要足够场高")
    corridor = sh.union_all(
        [line.buffer(width / 2 + 2.5) for line, width, _ in routes]
        + [LineString([a[:2] for a in ramp["path"]]).buffer(4) for ramp in ramps]
    )
    bank = min(park or 13, W * 0.042) if dense and not water.is_empty else 5
    reserved = sh.union_all([corridor, water.buffer(bank)])
    raw = boundary.buffer(-0.5).difference(reserved)
    blocks = polygons(raw)
    require(blocks, "场地内没有可用街坊")
    g = graph(routes, ramps, blocks, water)
    # The whole site is buildable subject to water and corridor reservations.
    hills = [dict(center=[x, y], radiusM=r, heightM=z) for x, y, r, z in peaks]
    usable = raw
    records = [
        dict(pointsM=xyz(line, z), widthM=width, liftM=z) for line, width, z in routes
    ]
    g["levels"] = len(set(z for _, _, z in routes))
    view = routes[n if n != fly else n + 1][0]
    eye = view.interpolate(0.15, normalized=True)
    target = view.interpolate(0.15 * view.length + 20)
    design = dict(
        version="Relief-2",
        upperOver=upper,
        **(dict(districtVersion="District-1", parkM=bank) if dense else {}),
        terrain=t,
        centerM=xyz(center, 0),
        roads=records,
        ramps=ramps,
        hills=hills,
        fly=fly,
        blocks=[list(b.exterior.coords) for b in blocks],
        camera=[list(eye.coords[0]), list(target.coords[0])],
    )
    return design, g, usable, water, peaks


class LandmarkSpace(Invalid):
    """A valid street network has no contiguous parcel for a confirmed footprint."""


def allot(p, ds, data, *, phase=0, fine=1):
    """Place hard assignments first. Inscribe rotated lots in the remaining polygons."""
    design, g, usable, water, peaks = data
    W, D, _ = p["size"]
    fixed = []
    bookings = [(a, j) for a in p["landmarks"] for j in range(a["count"])]
    anchors = p.get("anchorNames", ())
    if anchors:
        streets = []
        obstacles = [water.buffer(3)] + [
            LineString(r["path"]).buffer(4) for r in design["ramps"]
        ]
        for i, road in enumerate(design["roads"]):
            stroke = LineString([pt[:2] for pt in road["pointsM"]]).buffer(
                road["widthM"] / 2
            )
            if road["liftM"]:
                obstacles.append(stroke.buffer(2))
            else:
                streets.append((i, stroke))
        pavement = sh.union_all([s for _, s in streets])
        blocked = sh.union_all(obstacles)
    for a, j in sorted(bookings, key=lambda item: -math.prod(item[0]["size"][:2])):
        zone = a["zone"]
        dx, dy = [v / 2 + 0.5 for v in a["size"][:2]]
        tx, ty = {
            "north": (0.5, 0.8),
            "south": (0.5, 0.2),
            "west": (0.2, (j + 1) / (a["count"] + 1)),
            "east": (0.8, (j + 1) / (a["count"] + 1)),
            "flanks": (0.2 if j % 2 == 0 else 0.8, 0.28 if j % 4 < 2 else 0.72),
        }.get(zone, (0.5, 0.5))
        step = max(1, min(W, D) / 140)
        yy, xx = np.mgrid[dy : D - dy : step, dx : W - dx : step]
        ok = sh.contains_xy(usable, xx, yy)
        for s in (-1, 1):
            for t in (-1, 1):
                ok &= sh.contains_xy(usable, xx + s * dx, yy + t * dy)
        if zone in ("west", "east", "flanks"):
            ok &= abs(xx / W - tx) < 0.21
        if zone in ("north", "south"):
            ok &= abs(yy / D - ty) < 0.17
        if zone == "center":
            ok &= (abs(xx / W - 0.5) < 0.23) & (abs(yy / D - 0.5) < 0.23)
        from .waterfront import beside

        scores = ((xx / W - tx) ** 2 + (yy / D - ty) ** 2)[ok]
        anchor = a["name"] in anchors and a["type"] == "building"
        if anchor:
            # Favour the block edge with room for a forecourt. Test the full
            # route below, including other landmarks and the real road bends.
            fronts = sh.points(xx[ok], yy[ok] - a["size"][1] / 2)
            scores += 0.004 * np.abs(sh.distance(fronts, pavement) - 9)
        if beside(p, a["name"]) and not water.is_empty:
            scores = scores * 0.12 + sh.distance(
                sh.points(xx[ok], yy[ok]), water
            ) / min(W, D)
        table = sorted(zip(scores, xx[ok], yy[ok]))
        sh.prepare(usable)
        for _, cx, cy in table:
            pad = box(cx - dx, cy - dy, cx + dx, cy + dy)
            if usable.covers(pad):
                if anchor:
                    access = landmarks.approach(
                        streets,
                        a["name"],
                        float(cx),
                        float(cy),
                        *a["size"][:2],
                        blocked,
                    )
                    if not access:
                        continue
                    design.setdefault("approaches", []).append(access)
                    pad = pad.union(landmarks.mask([access]).buffer(1))
                fixed.append((a, float(cx), float(cy), j))
                usable = usable.difference(pad)
                if anchors:
                    blocked = blocked.union(pad)
                break
        else:
            raise LandmarkSpace(
                f"{zone} 区无法容纳 {a['name']}，需减少道路，留出 {dx * 2 + 6:.1f} × {dy * 2 + 6:.1f} 米街坊"
            )
    if p.get("openAreas") and not design.get("districtVersion"):
        from wb import shore_land
        from wb.open_land import blocks

        waters = (
            shore_land.sources(design, p["size"])
            if shore_land.domains(p["openAreas"])
            else None
        )
        protected, usable = blocks(usable, p, waters)
        if protected:
            design["openBlocksM"] = protected
    lots = []
    rotations = []
    if design.get("districtVersion"):
        for item, yaw in density.divide(usable, p, ds, phase, fine):
            lots.append(item)
            rotations.append(yaw)
        design["division"] = dict(
            seed=phase, pitchScale=fine, usableM2=round(usable.area, 2), plots=len(lots)
        )
    for poly in [] if lots else polygons(usable):
        if poly.area < 85:
            continue
        rect = poly.minimum_rotated_rectangle
        origin, a, b = np.asarray(rect.exterior.coords)[:3]
        u, v = a - origin, b - a
        width, depth = map(float, map(np.linalg.norm, (u, v)))
        if min(width, depth) < 7:
            continue
        theta = math.atan2(u[1], u[0]) % math.pi
        index = layout.nearest(ds, *poly.centroid.coords[0], p)
        pitch = max(p["lotM"] * ds[index]["plot"], math.sqrt(W * D / 240))
        nx, ny = [max(1, round(l / pitch)) for l in (width, depth)]
        poly = poly.buffer(0.00001)
        sh.prepare(poly)
        for i in range(nx):
            for j in range(ny):

                def quad(
                    fx, fy, ox, oy, i=i, j=j, u=u, v=v, origin=origin, nx=nx, ny=ny
                ):
                    return sh.Polygon(
                        [
                            origin
                            + (i + 0.5 + ox + s * fx / 2) * u / nx
                            + (j + 0.5 + oy + t * fy / 2) * v / ny
                            for s, t in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                        ]
                    )

                for x, y, ox, oy in (
                    [
                        (x, y, 0, 0)
                        for x, y in [
                            (1, 1),
                            (0.96, 0.96),
                            (0.82, 0.95),
                            (0.95, 0.82),
                            (0.78, 0.78),
                        ]
                    ]
                    + [
                        (x, y, s * (1 - x) * 0.49, t * (1 - y) * 0.49)
                        for x, y in [
                            (0.8, 0.94),
                            (0.94, 0.8),
                            (0.73, 0.73),
                            (0.55, 0.75),
                            (0.75, 0.55),
                        ]
                        for s in (-1, 1)
                        for t in (-1, 1)
                    ]
                    + [
                        (x, y, 0, 0)
                        for x, y in [
                            (0.58, 0.87),
                            (0.87, 0.58),
                            (0.58, 0.58),
                            (0.44, 0.54),
                        ]
                    ]
                ):
                    if min(x * width / nx, y * depth / ny) < 7:
                        continue
                    if poly.covers(quad(x, y, ox, oy)):
                        cx, cy = (
                            origin + (i + 0.5 + ox) * u / nx + (j + 0.5 + oy) * v / ny
                        )
                        lots.append(
                            (
                                float(cx),
                                float(cy),
                                x * width / nx,
                                y * depth / ny,
                                layout.nearest(ds, cx, cy, p),
                            )
                        )
                        rotations.append(theta)
                        break
    require(lots and len(lots) <= 600, "地块划分失败，请减少支路")
    design["bearingRad"] = rotations
    design["bankDistancesM"] = (
        []
        if water.is_empty
        else [round(water.distance(Point(x, y)), 3) for x, y, *_ in lots]
    )
    return design, g, fixed, lots


def revise(run, source, text, review):
    """Run a paired B/D redesign. Caller retains last valid world atomically."""
    from wb.composition.flow import propose

    old = source["relief"]["terrain"]
    p = source["plan"]
    ctx = dict(
        intent=text,
        brief=p,
        terrain=old,
        roads=source["roads"],
        revision=review["revision"],
        priority=review["priority"],
        orders=review.get("orders", []),
        comparison=review.get("comparison"),
    )

    def check(v):
        fields(v, "spine")
        return validate(dict(old, spine=v["spine"]), p, text)

    terrain = propose(
        run,
        "B",
        "propose",
        LAND
        + " 本轮根据 Q 的画面意见调整，只返回含 spine 一个字段的对象。保留原轴、河宽和山坡，若批评过直应显著增加摆幅。",
        ctx,
        check,
        alternative=lambda _: old,
    )

    def fit(r):
        require(bool(r.get("fly")) == bool(source["roads"]["fly"]), "保持原有高架要求")
        return fit_network(run, p, source["districts"], terrain, r, text)

    return propose(
        run,
        "D",
        "propose",
        ROUTES
        + guidance(p, terrain)
        + " 根据 Q 的画面意见和新谷线重新设计，保留高架有无，街坊疏密和角度应有显著变化。原布局紧凑或建筑面积不足时应减少次路，避免道路挤占街坊，勿新增密集跨河桥。",
        dict(ctx, terrain=terrain),
        fit,
    )


def _fit_curves(run, p, ds, terrain, request, text):
    """Project bows away from neighbouring streets before returning to D."""
    try:
        return request, allot(p, ds, solve(p, terrain, request, text))
    except Invalid as exc:
        if "曲线间距不足" not in str(exc):
            raise
    # Blend neighbouring bow amplitudes, then smooth endpoint spacing if necessary.
    across = request["across"]
    mean = sum(a[3] for a in across) / len(across)
    for factor, redistribute in ((0.78, 0), (0.55, 0), (0.4, 0.34), (0.22, 0.55)):
        run.check()
        fitted = []
        for j, (a, b, width, bow) in enumerate(across):
            mid = 8 + 84 * (j + 0.5) / len(across)
            fitted.append(
                [round(t + (mid - t) * redistribute, 3) for t in (a, b)]
                + [width, round(mean + (bow - mean) * factor, 3)]
            )
        r = dict(request, across=fitted)
        try:
            result = allot(p, ds, solve(p, terrain, r, text))
        except Invalid as exc:
            if "曲线间距不足" not in str(exc):
                raise
            continue
        run.log(
            "curve_fit",
            initial=request,
            adjusted=r,
            reason="缓和相邻曲线，保留道路数量、宽度与桥面高程",
        )
        return r, result
    raise Invalid("同向道路相距过近，减少沿岸道路数并将横线弓高减半")


def fit_network(run, p, ds, terrain, request, text):
    if p.get("anchorNames") and re.search(
        r"(?:保留|保持|固定|不得调整|不改变|不改动)(?:原有|现有|原)?(?:路网|街网|道路位置|街道位置)"
        r"|(?:路网|街网|道路位置|街道位置)(?:不变|固定)|fixed (?:streets|road network)",
        text,
        re.I,
    ):
        return request, allot(p, ds, solve(p, terrain, request, text))
    try:
        return _align_network(run, p, ds, terrain, request, text)
    except LandmarkSpace as conflict:
        for row in landmarks.reroute(p, terrain, request):
            run.check()
            try:
                result = _align_network(run, p, ds, terrain, row, text)
            except Invalid:
                continue
            run.log(
                "landmark_clearance",
                initial=request,
                adjusted=result[0],
                reason=str(conflict),
            )
            return result
        # Only adjust model-inferred streets. Do not remove explicit infrastructure.
        if re.search(
            r"路|街|桥|立交|匝道|高架|road|street|bridge|avenue|lane|highway|interchange|viaduct",
            re.sub(r"街区|街道区域|neighbou?rhood", "", text, flags=re.I)
            if p.get("anchorNames")
            else text,
            re.I,
        ):
            raise
        for candidate in sparser_networks(request):
            for row in (candidate, *landmarks.reroute(p, terrain, candidate)):
                run.check()
                try:
                    result = _align_network(run, p, ds, terrain, row, text)
                except Invalid:
                    continue
                run.log(
                    "landmark_clearance",
                    initial=request,
                    adjusted=result[0],
                    reason=str(conflict),
                )
                return result
        raise


def sparser_networks(request):
    """Retain outer access and the main crossing while trying fewer internal cuts."""
    along, across = request["along"], request["across"]
    for count in (5, 4, 3, 2):
        if max(len(along), len(across)) <= count:
            continue

        def indices(rows, limit=count):
            n = min(len(rows), limit)
            return [round(i * (len(rows) - 1) / (n - 1)) for i in range(n)]

        longitudinal = [along[i] for i in indices(along)]
        transverse = indices(across)
        fly = request["fly"] - 1
        if fly >= 0 and fly not in transverse:
            transverse.append(fly)
            transverse.sort()
        yield dict(
            request,
            along=longitudinal,
            across=[across[i] for i in transverse],
            fly=transverse.index(fly) + 1 if fly >= 0 else 0,
        )


def _align_network(run, p, ds, terrain, request, text):
    """Pair opposite ports in geographical order. Keep the requested elevated spine."""
    try:
        return _fit_curves(run, p, ds, terrain, request, text)
    except Invalid as exc:
        if "起终点应分别递增" in str(exc):
            rows = request["across"]
            ends = sorted(r[1] for r in rows)
            paired = [[a, end, w, bow] for (a, _, w, bow), end in zip(rows, ends)]
            aligned = dict(request, across=paired)
            require(aligned != request, "起点必须递增，端点不得重合")
            run.log("align_ports", initial=request, adjusted=aligned)
            return _align_network(run, p, ds, terrain, aligned, text)
        if "沿岸道路侵入水面" not in str(exc):
            raise
    # Move the inner lanes towards their bank, preserving the order and widths.
    for clearance in (6, 10, 14):
        along = [row.copy() for row in request["along"]]
        for direction, indices in [
            (-1, reversed(range(len(along)))),
            (1, range(len(along))),
        ]:
            offset = clearance
            for j in indices:
                pos = along[j][0]
                if (1 if pos >= 50 else -1) != direction:
                    continue
                offset = max(offset, abs(pos - 50))
                along[j][0] = 50 + direction * offset
                offset += 7
        if along[0][0] < 7 or along[-1][0] > 93:
            continue
        shifted = dict(request, along=along)
        try:
            result = _fit_curves(run, p, ds, terrain, shifted, text)
        except Invalid as exc:
            run.check()
            if "沿岸道路侵入水面" not in str(exc):
                raise
            continue
        run.log("bank_clearance", initial=request, adjusted=shifted)
        return result
    raise Invalid("沿岸道路侵入水面，减少沿线和增大岸边间距")


def guidance(p, terrain):
    # Communicate useful densities to D without prescribing the actual layout.
    x, y = p["size"][:2]
    if terrain["axis"] == "x":
        x, y = y, x

    def budget(extent):
        return max(2, min(8, round(extent / max(96, p["lotM"] * 3.5))))

    return f" 根据场地尺度与目标覆盖，建议沿线约{budget(x)}条，跨线约{budget(y)}条。避免桥位密集或挤占街坊。若要求多层立交，fly 取中段，liftM 宜7到9，保留至少4条沿岸纵线。系统自动择优增加上层纵向快速路并搜索连接匝道。"
