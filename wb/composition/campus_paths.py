"""CampusPaths-1. Flat, static ENU walking routes in WIR metres.

Terminals use the local -Y frontage of the approved building or playing field.
Links are measured to the facade line, not through doors or indoor spaces.
"""

import heapq
import math
from dataclasses import dataclass

import shapely as sh


@dataclass
class Front:
    key: str
    ident: str
    shape: sh.Polygon
    door: tuple
    normal: tuple
    width: float
    main: bool
    field: bool

    def approach(self, distance):
        return tuple(a + distance * b for a, b in zip(self.door, self.normal))


def footprints(specs, positions, brief):
    footprints = []
    fronts = []
    for key, rows in positions.items():
        spec = specs[key]
        w, d, _ = spec["size"]
        field = key in brief.get("sports", ())
        for i, (x, y, z, yaw) in enumerate(rows, 1):
            c, s = round(math.cos(yaw), 9), round(math.sin(yaw), 9)
            a = (abs(c) * w + abs(s) * d) / 2
            b = (abs(c) * d + abs(s) * w) / 2
            box = sh.box(x - a, y - b, x + a, y + b)
            footprints.append(box)
            if z == 0 and (
                "building" in spec["features"] or field or key == brief.get("main")
            ):
                fronts.append(
                    Front(
                        key,
                        f"item_{key}_{i:04}",
                        box,
                        (x + s * d / 2, y - c * d / 2),
                        (s, -c),
                        w,
                        key == brief.get("main"),
                        field,
                    )
                )
    fronts.sort(key=lambda f: (not f.main, f.field, -f.width, f.ident))
    if fronts:
        fronts[0].main = True
    return footprints, fronts


def entrance(w, d, occupied, fronts, brief):
    """Prefer the main axis, then the nearest unobstructed south frontage."""
    target = brief.get("gateM") or (fronts[0].door if fronts else (w / 2, 0))
    if brief.get("gateM") and 0 < target[0] < w:
        return round(target[0], 4), 0.0
    margin = min(w * 0.3, 9)
    x = max(margin, min(w - margin, target[0]))
    candidates = [x, w / 2]
    for geom in sh.get_parts(
        sh.box(margin, 0, w - margin, min(d, 8)).difference(occupied)
    ):
        a, b, c, e = geom.bounds
        candidates.extend(((a + c) / 2, a + 5, c - 5))
    for geom in sh.get_parts(occupied):
        a, _, b, _ = geom.bounds
        candidates.extend([a - 3.1, b + 3.1])
    for step in range(1, math.ceil(min(250, w))):
        candidates.append(w * step / min(250, math.ceil(w)))
    candidates = [u for u in candidates if margin <= u <= w - margin]
    for span in (6.5, 3, 1.25):
        possible = [
            u
            for u in candidates
            if not occupied.intersects(sh.box(u - span, 0, u + span, min(d, 7.2)))
        ]
        if possible:
            x = min(possible, key=lambda u: abs(u - x))
            # A wide activity area may stand across the whole visual axis.
            # Test entrances beside its flanks before committing to a costly
            # detour along the south boundary. Preserve a clear central axis.
            if fronts and brief.get("network", True) and d > 14:
                main = fronts[0]
                aim = main.approach(2.58)
                ray = sh.LineString([(x, 0), aim])
                if ray.distance(occupied) < 2.5:
                    candidates = sorted(set(possible), key=lambda u: abs(u - x))
                    gaps = sh.box(margin, 0, w - margin, max(aim[1], 7)).difference(
                        occupied
                    )
                    cuts = [x]
                    for part in sh.get_parts(occupied):
                        a, _, b, _ = part.bounds
                        cuts.extend([a - 3.1, b + 3.1])
                    entries = {
                        (min(candidates, key=lambda u: abs(u - k)), 6.8) for k in cuts
                    }
                    joins = [
                        (pt, [pt])
                        for pt in sorted(entries)
                        if gaps.covers(sh.Point(pt))
                    ]
                    answer = _walk(
                        aim, joins, (w, d), list(sh.get_parts(occupied)), 2.42
                    )
                    if answer:
                        x = answer[1][0][0]
            break
    return round(x, 4), 0.0


def _walk(start, joins, bounds, blockers, radius):
    """Rectilinear A* over obstacle corners, independent of the site's scale."""
    w, d = bounds
    keep = sh.box(radius, radius, w - radius, d - radius)
    start = tuple(round(v, 6) for v in start)
    if not keep.covers(sh.Point(start)):
        return
    shapes = [b.buffer(radius, join_style="mitre") for b in blockers]
    outside = sh.union_all(shapes)
    sh.prepare(outside)
    if outside.intersects(sh.Point(start)):
        return
    goals = {}
    for pt, prefix in joins:
        if keep.covers(sh.Point(pt)) and not outside.intersects(sh.Point(pt)):
            # Validate the part inherited from the gate too. A clean first
            # junction can hide a blocked threshold or an earlier narrow turn.
            if len(prefix) > 1 and outside.intersects(sh.LineString(prefix)):
                continue
            # Existing paving costs less to reuse but still takes time to
            # walk. A zero-cost join can otherwise send the visitor around
            # three sides of a field to a court close to the gate.
            key = tuple(round(v, 6) for v in pt)
            via = 0.56 * sum(math.dist(a, b) for a, b in zip(prefix, prefix[1:]))
            if key not in goals or via < goals[key][0]:
                goals[key] = (via, prefix)
    if not goals:
        return
    xs, ys = ({p[i] for p in [start, *goals]} for i in (0, 1))
    for b in shapes:
        x, y, u, v = b.bounds
        xs.update(round(a, 6) for a in (x - 0.08, u + 0.08) if radius < a < w - radius)
        ys.update(round(a, 6) for a in (y - 0.08, v + 0.08) if radius < a < d - radius)
    xs, ys = sorted(xs), sorted(ys)
    first = (xs.index(start[0]), ys.index(start[1]), -1)
    queue = [(0, 0, first)]
    prev = {first: None}
    best = {first: 0}
    optimal = math.inf
    result = None
    estimates = {}
    while queue:
        bound, cost, node = heapq.heappop(queue)
        if bound >= optimal:
            break
        if cost > best[node]:
            continue
        i, j, axis = node
        pt = (xs[i], ys[j])
        if pt in goals and cost + goals[pt][0] < optimal:
            path = []
            link = node
            while link is not None:
                a, b, _ = link
                path.append((xs[a], ys[b]))
                link = prev[link]
            optimal = cost + goals[pt][0]
            result = list(goals[pt][1])[:-1], path
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if not (0 <= a < len(xs) and 0 <= b < len(ys)):
                continue
            next_node = (a, b, abs(di))
            dest = (xs[a], ys[b])
            turning = axis >= 0 and axis != abs(di)
            total = cost + math.dist(pt, dest) + (2.4 if turning else 0)
            if total >= best.get(next_node, math.inf):
                continue
            if outside.intersects(sh.LineString([pt, dest])):
                continue
            best[next_node] = total
            prev[next_node] = node
            if dest not in estimates:
                estimates[dest] = min(
                    abs(dest[0] - x) + abs(dest[1] - y) + via
                    for (x, y), (via, _) in goals.items()
                )
            heapq.heappush(queue, (total + estimates[dest], total, next_node))
    return result


def _joins(paths, start, gate, clearance):
    root = (gate[0], clearance)
    yield root, [gate, root]
    target = sh.Point(start)
    for line in paths:
        points = list(line.coords)
        for i, (a, b) in enumerate(zip(points, points[1:])):
            yield b, points[: i + 2]
            segment = sh.LineString([a, b])
            offset = segment.project(target)
            if 0.35 < offset < segment.length - 0.35:
                join = tuple(segment.interpolate(offset).coords[0])
                yield join, [*points[: i + 1], join]


def layout(size, blockers, fronts, gate):
    """Grow a connected tree from the entrance. Reuse each built segment."""
    paths = []
    records = []
    strips = []
    terminals = []
    missing = []
    for front in fronts:
        for width in (4.6, 3.4, 2.4, 1.6) if front.main else (2.8, 2.2, 1.6):
            radius = width / 2 + 0.12
            start = front.approach(radius + 0.1)
            joins = _joins(paths, start, gate, max(3.1, radius + 0.1))
            result = _walk(start, joins, size[:2], blockers, radius)
            if not result:
                continue
            prefix, branch = result
            branch.append(front.door)
            full = sh.LineString([*prefix, *branch]).simplify(0.001)
            trail = sh.LineString(branch if paths else full.coords).simplify(0.001)
            paths.append(full)
            strips.append((trail, width))
            landing = sh.LineString(
                [front.door, front.approach(4.6 if front.main else 3.2)]
            )
            terminals.append(
                landing.buffer(min(7.4, front.width * 0.34), cap_style="flat")
            )
            if front.main and front.width >= 12:
                # Widen the head of the public axis into a meeting court.
                r = min(7.8, front.width * 0.19)
                terminals.append(sh.Point(front.approach(r)).buffer(r, quad_segs=8))
            if front.field:
                # Add a spectator circuit only where the whole loop can be
                # built. The pitch, runoff and goals stay untouched.
                circuit = sh.LineString(front.shape.buffer(2.5, quad_segs=4).exterior)
                margin = circuit.buffer(1.16, quad_segs=3)
                if sh.box(0, 0, *size[:2]).covers(margin) and all(
                    margin.disjoint(b) for b in blockers
                ):
                    strips.append((circuit, 2.1))
            records.append(
                dict(
                    id=front.ident,
                    widthM=width,
                    lengthM=round(full.length, 3),
                    pointsM=[[round(x, 4), round(y, 4), 0] for x, y in full.coords],
                )
            )
            break
        else:
            missing.append(front.ident)
    return strips, terminals, records, missing
