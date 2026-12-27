"""SectionProof-1. Measure only the final bound building mesh, local ENU metres.

Slabs are reported as unions of projected leaf envelopes, ignoring tiny edge
bevels. Head clearance is conservative over the central metre of a static
flight. Neither figure is a certification of gross floor area or egress.
"""

from collections import defaultdict

import numpy as np
import shapely as sh

from . import components
from .common import Invalid, require

VERSION = "SectionProof-1"
EPS = 0.0001
COLUMNS = [
    "zM",
    "southM",
    "northM",
    "inS",
    "inN",
    "mainM2",
    "sideM2",
    "voidX",
    "voidY",
    "guardM",
    "toNext",
    "headM",
]


def _bounds(mesh):
    tree = mesh["components"]
    components.validate(tree, len(mesh["indices"]))
    nodes = {n["id"]: n for n in tree["nodes"]}
    order = sorted(tree["spans"], key=lambda path: tree["spans"][path][0])
    starts = [tree["spans"][path][0] for path in order]
    xyz = np.asarray(mesh["positions"], dtype=float).reshape(-1, 3)
    idx = np.asarray(mesh["indices"])
    require(
        idx.ndim == 1
        and idx.dtype.kind in "iu"
        and idx.size
        and 0 <= idx.min()
        and idx.max() < len(xyz)
        and np.isfinite(xyz).all(),
        "无法量测终稿网格",
    )
    # Read one coordinate at a time. Avoid a triangle soup copy of a large mall.
    boxes = np.empty((len(order), 6))
    for axis in range(3):
        v = xyz[idx, axis]
        boxes[:, axis] = np.minimum.reduceat(v, starts)
        boxes[:, axis + 3] = np.maximum.reduceat(v, starts)
    return nodes, order, boxes


def _footprints(rows):
    return sh.union_all(
        [sh.box(a, b, d, e) for a, b, _, d, e, _ in rows], grid_size=EPS
    )


def _plate(slabs, landings):
    z = float(slabs[0][5])
    require(all(abs(s[5] - z) < EPS for s in slabs), "楼板高程不一致")
    sheet = _footprints(slabs)
    main = max(sh.get_parts(sheet), key=lambda p: p.area)
    require(main.area > 0 and len(main.interiors) <= 1, "楼板主跨无法确定")
    court = None
    if main.interiors:
        hole = sh.Polygon(main.interiors[0])
        require(abs(hole.area - hole.envelope.area) < EPS, "非矩形中庭")
        court = hole.bounds
    sides = [r for r in landings if abs(r[5] - z) < EPS]
    side_area = sh.union(sheet, _footprints(sides), grid_size=EPS).area - main.area
    return z, main, court, max(0.0, side_area)


def _guard_length(court, z, guards):
    if not court:
        return 0
    length = 0.0
    for foot in guards["guardShoe"]:
        k = 0 if foot[3] - foot[0] > foot[4] - foot[1] else 1
        across = 1 - k
        if abs(foot[2] - z) > EPS or not any(
            abs(foot[i] - court[j]) < EPS
            for i, j in ((across, across + 2), (across + 3, across))
        ):
            continue
        # A base alone is not evidence of a guard. Check the matching cap
        # and the vertical fill between them on this edge.
        for cap in guards["guardCap"]:
            if (
                abs(cap[k] - foot[k]) > EPS
                or abs(cap[k + 3] - foot[k + 3]) > EPS
                or cap[5] - z < 1.0
                or cap[across] < foot[across] - EPS
                or cap[across + 3] > foot[across + 3] + EPS
            ):
                continue
            for panel in guards["glazing"] + guards["guardPier"]:
                if (
                    panel[across] >= foot[across] - EPS
                    and panel[across + 3] <= foot[across + 3] + EPS
                    and abs(panel[2] - foot[5]) < EPS
                    and abs(panel[5] - cap[2]) < EPS
                ):
                    length += max(
                        0,
                        min(court[k + 2], foot[k + 3], panel[k + 3])
                        - max(court[k], foot[k], panel[k]),
                    )
            break
    return length


def _flight(parts, lower, upper, boxes):
    """Require both platforms, continuous tread surfaces and real slab access."""
    decks, steps, edges, bodies = (
        sorted(parts[k], key=lambda b: b[5])
        for k in ("entryDeck", "stepPlate", "stepEdge", "escalatorStep")
    )
    if len(decks) != 2 or not (len(steps) == len(edges) == len(bodies) > 1):
        return None
    sign = 1 if decks[1][0] > decks[0][0] else -1
    run = [decks[0]]
    for tread, edge, body in zip(steps, edges, bodies, strict=True):
        left, right = (edge, tread) if sign > 0 else (tread, edge)
        if (
            abs(left[3] - right[0]) > EPS
            or abs(edge[5] - tread[5]) > EPS
            or abs(left[0] - body[0]) > EPS
            or abs(right[3] - body[3]) > EPS
            or abs(body[5] - tread[2]) > EPS
            or abs(body[5] - edge[2]) > EPS
            or not EPS < tread[5] - run[-1][5] <= 0.21
            or not np.allclose(tread[[1, 4]], edge[[1, 4]], rtol=0, atol=EPS)
            or not np.allclose(tread[[1, 4]], body[[1, 4]], rtol=0, atol=EPS)
        ):
            return None
        run.append([left[0], tread[1], body[2], right[3], tread[4], tread[5]])
    if abs(run[-1][5] - decks[1][5]) > EPS:
        return None
    run.append(decks[1])
    if any(
        abs((a[3] - b[0]) if sign > 0 else (b[3] - a[0])) > EPS
        for a, b in zip(run, run[1:])
    ):
        return None
    near, far = max(b[1] for b in run), min(b[4] for b in run)
    if far - near < 1 - EPS:
        return None
    y = (near + far) / 2
    for deck, floor, end in zip(decks, (lower, upper), (-sign, sign), strict=True):
        x = deck[3] if end > 0 else deck[0]
        approach = sh.box(x, y - 0.5, x + end, y + 0.5)
        if abs(deck[5] - floor[0]) > 0.02 or not floor[1].buffer(EPS).covers(approach):
            return None
        run.append([min(x, x + end), near, 0, max(x, x + end), far, floor[0]])
    # Include all other bound leaves in this building. Ignore only surface
    # markings up to 5 mm above a tread or platform.
    cross = boxes[(boxes[:, 1] < y + 0.5 - EPS) & (boxes[:, 4] > y - 0.5 + EPS)]
    head = float("inf")
    for x0, _, _, x1, _, z in run:
        obstacles = cross[
            (cross[:, 0] < x1 - EPS)
            & (cross[:, 3] > x0 + EPS)
            & (cross[:, 5] > z + 0.005)
        ]
        if len(obstacles):
            head = min(head, max(0.0, float(obstacles[:, 2].min() - z)))
    return head


def _arrow(marks, deck):
    """Read a centred shaft and three tapering head strips from a landing."""
    strips = sorted(
        (
            m
            for m in marks
            if abs(m[2] - deck[5]) < EPS
            and m[5] > m[2] + EPS
            and m[0] >= deck[0]
            and m[3] <= deck[3]
            and m[1] >= deck[1]
            and m[4] <= deck[4]
            and abs(m[1] + m[4] - deck[1] - deck[4]) < EPS
        ),
        key=lambda m: m[0],
    )
    if len(strips) != 4 or any(
        abs(a[3] - b[0]) > EPS for a, b in zip(strips, strips[1:])
    ):
        return 0
    for direction, bands in ((1, strips), (-1, strips[::-1])):
        shaft, base, middle, tip = [b[4] - b[1] for b in bands]
        if (
            base > middle > tip > EPS
            and 0 < shaft < middle
            and bands[0][3] - bands[0][0] > max(b[3] - b[0] for b in bands[1:]) + EPS
        ):
            return direction
    return 0


def _travel(parts):
    """A lane name cannot establish direction. Require agreement at both ends."""
    low, high = sorted(parts["entryDeck"], key=lambda p: p[5])
    heading = _arrow(parts["directionMark"], low)
    if not heading or heading != _arrow(parts["directionMark"], high):
        return 0
    return heading if high[0] > low[0] else -heading


def _atrium(plates, boxes):
    if len(plates) < 2 or plates[1][2]:
        return None
    holes = [plates[i][2] for i in range(2, len(plates) + 1)]
    if not all(holes) or not np.allclose(holes, holes[0], atol=EPS, rtol=0):
        return None
    opening = sh.box(*holes[0])
    if not plates[1][1].covers(opening):
        return None
    # A slab opening may still be bridged by another solid. Verify a clear
    # central 1 m square through all levels up to the last slab's top face.
    x, y = opening.centroid.coords[0]
    if np.any(
        (boxes[:, 0] < x + 0.5 - EPS)
        & (boxes[:, 3] > x - 0.5 + EPS)
        & (boxes[:, 1] < y + 0.5 - EPS)
        & (boxes[:, 4] > y - 0.5 + EPS)
        & (boxes[:, 2] < plates[len(plates)][0] - EPS)
        & (boxes[:, 5] > plates[1][0] + EPS)
    ):
        return None
    upper = "2F" if len(plates) == 2 else f"2F至{len(plates)}F"
    return f"1F地坪承接中庭，voidX=0表示底板完整。{upper}楼板洞口同轴贯通，中心1米见方通高。"


def _measure(mesh, ref):
    nodes, paths, boxes = _bounds(mesh)
    slabs = defaultdict(list)
    landings = []
    guards = defaultdict(lambda: defaultdict(list))
    flights = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for path, box in zip(paths, boxes, strict=True):
        node = nodes[path]
        kind, parent = node["kind"], node["parentId"]
        if kind == "slab" and parent and parent.startswith("level"):
            slabs[int(parent[5:])].append(box)
        elif kind == "landing" and path.startswith("structure/stairs/"):
            landings.append(box)
        elif "/atrium/" in path and parent:
            level = int(path.split("/", 1)[0][5:])
            owner = nodes[parent]["kind"]
            if owner == "guards":
                guards[level][kind].append(box)
            elif owner in ("escalatorUp", "escalatorDown"):
                flights[level][parent][kind].append(box)
    require(slabs and sorted(slabs) == list(range(1, len(slabs) + 1)), "楼板层序不完整")
    plates = {k: _plate(slabs[k], landings) for k in sorted(slabs)}
    _, front, _, rear = plates[1][1].bounds
    levels = {}
    up_down = {}
    for number, plate in plates.items():
        z, main, court, sides = plate
        _, south, _, north = main.bounds
        x, y, u, v = court or (0, 0, 0, 0)
        rails = _guard_length(court, z, guards[number])
        links = []
        if number + 1 in plates:
            upper = plates[number + 1]
            require(upper[0] > z, "楼板实测高程颠倒")
            directions = []
            for parts in flights[number].values():
                head = _flight(parts, plate, upper, boxes)
                if head is not None:
                    links.append(head)
                    directions.append(_travel(parts))
            if any(directions):
                up_down[f"{number}F-{number + 1}F"] = [
                    directions.count(1),
                    directions.count(-1),
                ]
        lengths = [
            z,
            south,
            north,
            south - front,
            rear - north,
            main.area,
            sides,
            u - x,
            v - y,
            rails,
        ]
        levels[f"{number}F"] = [round(float(t), 2) for t in lengths] + [
            len(links),
            round(min(links), 2) if links and np.isfinite(min(links)) else None,
        ]
    proof = dict(
        version=VERSION,
        mesh=ref[:16],
        columns=COLUMNS,
        levels=levels,
        basis="终稿本体局部ENU米。南北内收相对首层。主跨板件投影包络扣中庭洞口，楼梯带边条和平台另计。护栏按有玻璃或立柱的边长。通向上层静态扶梯按踏板连续及两端接板计，净高取中央1米内包络最小值。",
    )
    if atrium := _atrium(plates, boxes):
        proof["atrium"] = atrium
    if up_down:
        proof["upDown"] = up_down
        proof["basis"] += "upDown按两端实测箭头与接板高差计[上行数,下行数]。"
    return proof


def section_proof(value, obj):
    """Return None for legacy buildings, missing bindings or unmeasurable geometry."""
    if not obj.get("geometry", {}).get("architecture", {}).get("landmarkMassing"):
        return None
    ref = obj.get("assetRef")
    asset = value.assets.get(ref)
    if not asset or asset.id != ref:
        return None
    return asset_proof(asset)


def asset_proof(asset):
    """Measure after layer preservation and component binding."""
    try:
        return _measure(asset.mesh, asset.id)
    except (
        Invalid,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        sh.errors.GEOSException,
    ):
        return None
