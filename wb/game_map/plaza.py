"""MapPlaza-1. Public forecourts in WIR, right-handed ENU metres.

Only outdoor paving, static water and individual furniture are generated here.
Occupied civic buildings keep their independently modelled WIR envelopes.
"""

import math
import re

import shapely as sh

from wb.common import require
from wb.parametric.kit import Mesh, X, Z

from .building_parts import box, roof
from .frontage import sites
from .network import polygons, xyz

_SQUARE = re.compile(
    r"广场|集会场地|露天集会|开放前庭|露天市集|露天市场|\b(?:square|plaza|piazza|forecourt|marketplace|open.air market)\b",
    re.I,
)
_FOUNTAIN = re.compile(r"喷泉|喷池|喷水池|涌泉池|\bfountains?\b", re.I)
_WELL = re.compile(
    r"水井|井台|井亭|古井|村井|井泉|石井|井栏|井口|打水井|取水井|\b(?:stone |water |village |public |draw |drinking )?wells?\b(?![- ](?:lit|known|designed|maintained))",
    re.I,
)
_MARKET = re.compile(
    r"市集|集市|摊贩|摊位|市场|赶集|夜市|商贩|\b(?:market(?:place)?|bazaar|stalls?)\b",
    re.I,
)
_CIVIC = re.compile(
    r"市政厅|市政大楼|议会厅|图书馆|博物馆|音乐厅|大教堂|教堂|寺庙|剧院|展览馆|纪念堂|礼堂|车站|钟楼|town hall|city hall|library|museum|theat(?:er|re)|cathedral|church|temple|auditorium|station",
    re.I,
)
_PASSAGE = re.compile(
    r"(?:通往|途经|穿过|连接|通向|路过|面向|邻近|临近|毗邻|通达|靠近|通至|望向|\bto\b|near|toward|link(?:ing|s)?)\s*[^，。；、,.]{0,22}",
    re.I,
)
_NEGATIVE = re.compile(
    r"(?:没有|不建|去掉|不要|不含|禁止|不设|无需|避免|无|\bno\b|\bwithout\b)[^，。；、,.]{0,16}",
    re.I,
)


def classify(p, d, row):
    """The plan describes the place. A facade proposed for empty land is optional."""
    if p.get("compound", {}).get("role") == d["role"]:
        return None
    purpose = _PASSAGE.sub("", _NEGATIVE.sub("", d["purpose"]))
    name = d["name"]
    intent = name + " " + purpose
    fountain = bool(_FOUNTAIN.search(intent))
    well = bool(_WELL.search(intent))
    market = bool(_MARKET.search(intent))
    square = bool(_SQUARE.search(intent))
    exterior_market = (
        market
        and not re.search(
            r"室内|商场|市场大厅|大厅|超市|交易所|indoor|market hall|supermarket",
            intent,
            re.I,
        )
        and bool(
            re.search(
                r"市集|集市|夜市|露天|摊位|摆摊|bazaar|open.air|stalls?", intent, re.I
            )
        )
    )
    if not square and not exterior_market and not (fountain or well):
        return None
    civic = bool(_CIVIC.search(purpose)) or bool(
        _CIVIC.search(name) and not _SQUARE.search(name)
    )
    if not _SQUARE.search(name) and re.search(
        r"主楼|大楼|商店|商铺|办公楼|中心|车站|公寓|酒店|住宅|学校|校舍|医院|宫殿|工厂|building|hotel|school|apartments?|hospital",
        name,
        re.I,
    ):
        civic = True
    if re.search(
        r"室内广场|商业广场|购物广场|建筑内部|中庭喷泉|indoor plaza|shopping (?:plaza|mall)",
        intent,
        re.I,
    ):
        return None
    if civic and not square and not (fountain or well):
        return None
    width, depth = row["sizeM"][:2]
    # Keep a four-metre circulation belt around the pool and outside stall rows.
    radius = max(16 if market else 12, min(31, max(width, depth) * 0.55 + 5))
    return dict(
        version="MapPlaza-1",
        focus="hall"
        if civic
        else "fountain"
        if fountain
        else "well"
        if well
        else "square",
        market=market,
        fountain=fountain,
        well=well,
        radiusM=round(radius, 2),
    )


def _fountain():
    m = Mesh()
    m.turn("stone", (0, 0, 0), [(3.6, 0), (3.6, 0.125), (3.4, 0.205), (3.4, 0.3)], 32)
    m.arc("limestone", (0, 0, 0.47), 3.17, 0.34, 0.42, math.tau, 32, axis=Z)
    m.arc("ivory", (0, 0, 0.70), 3.17, 0.46, 0.14, math.tau, 32, axis=Z)
    m.rod("water", (0, 0, 0.29), (0, 0, 0.565), 3.04, 32)
    m.turn(
        "limestone",
        (0, 0, 0),
        [(0.94, 0.3), (0.94, 0.7), (0.59, 0.87), (0.37, 1.52), (0.37, 2.62)],
        16,
    )
    for z, r in ((1.61, 1.49), (2.79, 0.76)):
        m.turn(
            "stone",
            (0, 0, 0),
            [(r * 0.27, z - 0.29), (r * 0.91, z - 0.08), (r, z + 0.09)],
            24,
        )
        m.arc("ivory", (0, 0, z + 0.10), r - 0.065, 0.17, 0.17, math.tau, 24, axis=Z)
        m.rod("water", (0, 0, z + 0.08), (0, 0, z + 0.159), r - 0.11, 24)
    m.turn("bronze", (0, 0, 0), [(0.29, 2.86), (0.22, 3.08), (0.11, 3.3)], 16)
    # Quadratic spouts end below the receiving water surface.
    for i in range(8):
        a = i * math.pi / 4
        last = (0.0, 0.0, 3.25)
        for j in range(1, 10):
            t = j / 9
            r = 2.48 * t
            q = (r * math.cos(a), r * math.sin(a), 3.25 + 2.0 * t - 4.74 * t * t)
            m.rod("foam" if i % 2 else "water", last, q, 0.044, 6)
            last = q
    return m


def _well():
    """An accessible stone curb, water below the rim and a timber windlass."""
    m = Mesh()
    m.turn(
        "stone", (0, 0, 0), [(2.48, 0), (2.48, 0.085), (2.21, 0.15), (2.21, 0.21)], 16
    )
    m.rod("water", (0, 0, 0.20), (0, 0, 0.49), 0.93, 24)
    m.arc("stone", (0, 0, 0.61), 1.02, 0.24, 0.82, math.tau, 24, axis=Z)
    for course in range(3):
        for i in range(12):
            m.arc(
                "limestone" if (i + course) % 4 else "ash",
                (0, 0, 0.34 + 0.26 * course),
                1.04,
                0.36,
                0.253,
                math.tau / 12 - 0.012,
                3,
                axis=Z,
                start=(i + course * 0.5) * math.tau / 12,
            )
    m.arc("ivory", (0, 0, 1.065), 1.04, 0.45, 0.17, math.tau, 24, axis=Z)
    for s in (-1, 1):
        x = s * 1.43
        box(m, "stone", x, 0, 0.2, 0.47, 0.48, 0.41)
        box(m, "walnut", x, 0, 0.52, 0.22, 0.24, 2.38)
        box(m, "oak", x, 0, 2.69, 0.24, 2.07, 0.18)
        for t in (-1, 1):
            m.beam("walnut", (x, 0, 2.12), (x, t * 0.77, 2.73), 0.13)
    m.rod("oak", (-1.64, 0, 2.02), (1.82, 0, 2.02), 0.13, 12)
    m.arc("iron", (1.73, 0, 2.02), 0.36, 0.078, 0.11, math.tau, 16, axis=X)
    for y, z in ((0, 0.36), (0.36, 0)):
        m.beam("iron", (1.73, -y, 2.02 - z), (1.73, y, 2.02 + z), 0.05)
    m.rod("walnut", (1.72, 0.36, 2.02), (2, 0.36, 2.02), 0.064, 8)
    m.rod("bark", (0, 0, 2), (0, 0, 1.07), 0.027, 6)
    m.turn("oak", (0, 0, 0), [(0.18, 0.78), (0.24, 1.12)], 12)
    for z, r in ((0.83, 0.195), (1.07, 0.24)):
        m.arc("iron", (0, 0, z), r, 0.032, 0.04, math.tau, 12, axis=Z)
    roof(m, 0, 0, 2.82, 3.96, 2.29, 0.88, "oak", "slate", "walnut")
    return m


def _roundel():
    """Flush compass paving, with no roof or occupied volume above the square."""
    m = Mesh()
    m.rod("limestone", (0, 0, 0), (0, 0, 0.075), 2.8, 32)
    for r in (1.95, 2.61):
        m.arc("slate", (0, 0, 0.078), r, 0.10, 0.024, math.tau, 32, axis=Z)
    for i in range(16):
        a = i * math.pi / 8
        r = 1.02 if i % 2 else 1.27
        m.box(
            "clay" if i % 2 else "slate",
            (r * math.cos(a), r * math.sin(a), 0.078),
            (2 * r - 0.46, 0.145, 0.024),
            a,
        )
    m.rod("bronze", (0, 0, 0.07), (0, 0, 0.098), 0.38, 16)
    return m


def _register(f, kind):
    tag = kind + "_0"
    if tag not in f.models:
        mesh = {
            "plazaFountain": _fountain,
            "plazaWell": _well,
            "plazaSquare": _roundel,
        }[kind]()
        f.data.define(tag, mesh)
        f.models[tag] = mesh.pack(tag, "game")[0].parameters["size"]
    return f.models[tag]


def _free(f):
    n = f.net
    blockers = [
        n.reserved,
        *(sh.box(*b) for b in n.precincts.values()),
        *(sh.box(*u["bounds"]) for u in f.units.values()),
    ]
    return n.bounds.difference(sh.union_all(blockers))


def _passage(f, role):
    """Check the whole 2.4 m approach before committing an auxiliary marker.

    A ground-level street may be crossed. A watercourse, elevated deck,
    protected court or existing object cannot be paved over to claim access.
    """
    n = f.net
    main = f.units[f.sites[role]]
    stop = f.centres[role]
    access = sh.LineString([main["center"][:2], stop])
    door = access.intersection(sh.box(*main["bounds"])).length
    gate = access.interpolate(door + 2.3)
    obstacles = [
        n.water,
        *(sh.box(*b) for b in n.precincts.values()),
        *(sh.box(*u["bounds"]) for u in f.units.values()),
    ]
    if n.fly:
        obstacles.append(n.fly["area"])
    walkable = n.bounds.difference(sh.union_all(obstacles))
    sh.prepare(walkable)

    def candidate(point):
        for points in ([gate, point], [gate, stop, point]):
            path = sh.LineString(points)
            if path.length > 65:
                continue
            lane = path.buffer(1.2, quad_segs=3)
            if walkable.covers(lane):
                return lane
        return None

    return candidate


def _locate(f, role, kind, *, anchor):
    """Prefer clear, level ground with room for seating. Keep a hall's doorway free."""
    n = f.net
    zone = f.zones[role]
    w, d, _ = _register(f, kind)
    boundary = _free(f).boundary
    desired = math.pi / 4
    if not anchor:
        x, y = f.centres[role]
        u, v, _ = f.units[f.sites[role]]["center"]
        desired = math.atan2(v - y, u - x)
        hall = sh.Point(u, v)
        passage = _passage(f, role)
    for ratio in (1, 0.88, 0.78) if kind == "plazaWell" else (1, 0.77, 0.55):
        candidates = []
        for cost, _, u, v, _, line in sites(f, role, desired, w, d, ratio):
            margin = ratio * w * 0.5 + 0.22
            band = n.slope_band(v - margin, v + margin)
            if band < 0:
                continue
            point = sh.Point(u, v)
            gap = point.distance(boundary)
            penalty = cost + max(0, zone["plaza"]["radiusM"] - gap) * 1.58
            if not anchor:
                approach = sh.LineString([hall, point])
                penalty += approach.length * 0.78
                if approach.intersects(n.reserved):
                    penalty += 60
            candidates.append((penalty, u, v, line))
        for _, u, v, line in sorted(candidates, key=lambda a: a[0]):
            if not anchor:
                lane = passage(sh.Point(u, v))
                if lane is None:
                    continue
            ident = f.add(kind, u, v, role, v=0, scale=ratio, anchor=anchor)
            if ident:
                if anchor:
                    f.paths.append(line.buffer(2.15))
                else:
                    f.paths.append(lane)
                    f.plazas.append(lane.intersection(_free(f)))
                return ident
    return None


def place(f, role):
    zone = f.zones[role]
    focus = zone["plaza"]["focus"]
    kind = {"fountain": "plazaFountain", "well": "plazaWell", "square": "plazaSquare"}[
        focus
    ]
    ident = _locate(f, role, kind, anchor=True)
    require(ident, "广场附近没有适合布置中心景物的地块 " + zone["name"])
    f.sites[role] = ident
    x, y = f.centres[role]
    u, v, z = f.units[ident]["center"]
    return dict(
        id=role,
        name=zone["name"],
        object=ident,
        pointM=xyz(x, y, f.net.height(y)),
        lookAtM=xyz(u, v, z + f.units[ident]["size"][2] * 0.4),
    )


def furnish(f):
    """Reserve connected, walkable paving before the street infill pass."""
    for role, zone in f.zones.items():
        spec = zone.get("plaza")
        if not spec:
            continue
        marker = f.sites[role]
        if spec["focus"] == "hall":
            kind = (
                "plazaFountain"
                if spec["fountain"]
                else "plazaWell"
                if spec.get("well")
                else "plazaSquare"
            )
            marker = _locate(f, role, kind, anchor=False)
            if not marker:
                _unplaced(zone, kind)
                continue
        if spec.get("well") and spec.get("fountain"):
            if not _locate(f, role, "plazaWell", anchor=False):
                _unplaced(zone, "plazaWell")
        x, y, _ = f.units[marker]["center"]
        center = sh.Point(x, y)
        r = spec["radiusM"]
        outline = center.buffer(r, quad_segs=6)
        lot = outline.intersection(_free(f).union(sh.box(*f.units[marker]["bounds"])))
        area = next((piece for piece in polygons(lot) if piece.covers(center)), None)
        if area is None:
            continue
        f.plazas.append(area)
        # Stall fronts face the gathering space. The arrival walk remains clear.
        for radius in (r - 3.1, r * 0.59, r * 0.45):
            if radius < 6:
                break
            count = max(6, int(math.tau * radius / 5.5))
            placed = 0
            for i in range(count):
                a = i * math.tau / count
                u, v = x + radius * math.cos(a), y + radius * math.sin(a)
                if not area.contains(sh.Point(u, v).buffer(2.43, quad_segs=3)):
                    continue
                kind = "stall" if spec["market"] and i % 4 != 3 else "bench"
                if f.add(kind, u, v, role, angle=a - math.pi / 2):
                    placed += 1
            if placed >= 4:
                break
        f.paths.append(area)


def _unplaced(zone, kind):
    label = {"plazaFountain": "喷泉", "plazaWell": "水井", "plazaSquare": "广场铺心"}[
        kind
    ]
    why = f"{label}未布置，附近没有足够的安全空地和连续通道"
    issues = zone.setdefault("unresolved", [])
    if why not in issues:
        issues.append(why)
