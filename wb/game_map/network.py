"""Route centre lines, hydraulic crossings and room for exploration. ENU m."""

import heapq
import math
import random

import numpy as np
import shapely as sh

from wb.common import require


def smooth(points, iterations=2):
    points = np.asarray(points)
    for _ in range(iterations):
        a, b = points[:-1], points[1:]
        points = np.vstack(
            (
                points[0],
                np.stack((0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b), axis=1).reshape(
                    -1, 2
                ),
                points[-1],
            )
        )
    return points.round(4).tolist()


def xyz(x, y, z):
    return [round(float(x), 4), round(float(y), 4), round(float(z), 4)]


def pieces(path, levels):
    """Insert grade breaks before lifting horizontal polylines."""
    result = [list(path[0])]
    for (x, y), (u, v) in zip(path, path[1:]):
        cuts = [k for k in levels if min(y, v) + 0.01 < k < max(y, v) - 0.01]
        for k in sorted(cuts, reverse=y > v):
            result.append([x + (u - x) * (k - y) / (v - y), k])
        result.append([u, v])
    return result


def polygons(geom):
    if geom.geom_type == "Polygon" and not geom.is_empty:
        yield geom
    elif hasattr(geom, "geoms"):
        for child in geom.geoms:
            yield from polygons(child)


class Network:
    def __init__(self, plan, site, roads, zones=None):
        self.plan, self.site, self.spec = plan, site, roads
        self.w, self.d = plan["size"]
        self.wild = plan["theme"] == "frontier" or plan.get("layout") == "valley"
        self.campus = plan.get("layout") == "campus"
        self.custom = plan["theme"] == "custom"
        self.historic = plan.get("setting") == "preindustrial"
        self.precincts = {}
        self.planting_belts = []
        self.podium = 0.0
        self.ramp = None
        self.precinct_clearance = sh.Polygon()
        self.river_y = 0.445
        self.layout = site.get("layout", "grid")
        self.mirror = site.get("entry") == "east"
        self.quay = None
        self.coast = plan["water"] == "coast"
        self.river = plan["water"] == "river"
        self.bounds = sh.box(0, 0, self.w, self.d)
        self.width = roads["avenueM"]
        self.rng = random.Random(site["seed"])
        self.base = 5.0
        self.water_z = 1.8 if self.historic and self.river else 3.2
        relief = 0.029 if self.wild else 0.027 if plan.get("setting") else 0.013
        self.rise = round(min(site["riseM"], self.d * relief), 4)
        self.levels = [0, round(self.d * 0.585, 2), round(self.d * 0.76, 2), self.d]
        self.nodes = {}
        self.edges = []
        self.graph = {}
        self.roles = {}
        self.routes = []
        self.road_rows = []
        self.fly = None
        main = next(
            (r for r, zone in (zones or {}).items() if zone.get("precinct")), None
        )
        if main:
            from .precinct_roads import district

            district(self, main, zones[main]["precinct"]["sizeM"][:2])
        else:
            self.water = self.hydrology()
            self.layout_roads()
        if self.coast and "port" in self.roles:
            self.harbour()
        self.compose()
        self.roadbed = sh.union_all([e["area"] for e in self.edges])
        self.pavement = self.roadbed.buffer(3.25, quad_segs=2)
        self.crossings = self.water.intersection(self.roadbed)
        self.reserved = sh.union_all(
            [
                self.water,
                self.roadbed.buffer(0.4),
                self.precinct_clearance,
                *([self.fly["area"].buffer(1.5)] if self.fly else []),
            ]
        )
        sh.prepare(self.reserved)

    def layout_roads(self):
        if self.campus:
            from .creative import campus

            campus(self)
        elif self.wild:
            self.valley()
            if self.custom:
                from .creative import assign

                assign(self, ["t", "m", "h", "r", "v", "o", "b", "a"])
        else:
            self.city()

    def height(self, y):
        z = self.base + self.rise * max(
            0, min(1, (y - self.levels[1]) / (self.levels[2] - self.levels[1]))
        )
        if len(self.levels) > 4 and y > self.levels[3]:
            z -= min(self.rise / (self.d - self.levels[3]), 0.15) * (y - self.levels[3])
        return z

    def slope_band(self, south, north):
        """Return 0 on level ground, a sloping band index or -1 across a break."""
        if not self.rise:
            return 0
        if any(south < y + 0.06 and north > y - 0.06 for y in self.levels[1:-1]):
            return -1
        if self.levels[1] < south < self.levels[2]:
            return 1
        return 3 if len(self.levels) > 4 and south > self.levels[3] else 0

    def lift(self, path):
        return [xyz(x, y, self.height(y)) for x, y in pieces(path, self.levels)]

    def hydrology(self):
        if not self.river and not self.coast:
            return sh.Polygon()
        h = self.river_y if self.river else 0.097
        scale = 0.01 if self.river else 0.007
        points = smooth(
            [
                [i * self.w / 6, (h + q * scale) * self.d]
                for i, q in enumerate(self.site["wave"])
            ],
            3,
        )
        if self.river:
            radius = max(6, min(30, self.d * 0.024))
            return (
                sh.LineString(points)
                .buffer(radius, cap_style="square")
                .intersection(self.bounds)
            )
        return sh.Polygon([*points, (self.w, 0), (0, 0)])

    def harbour(self):
        """Reclaim two rectangular fingers from the coast at the actual port."""
        x, y = self.nodes[self.roles["port"]]
        half = min(81, self.w * 0.135, x - 3, self.w - x - 3)
        if half < 24:
            return
        edge = round(self.d * 0.069, 3)
        toe = round(self.d * 0.022, 3)
        body = sh.box(x - half, edge, x + half, self.d * 0.16)
        arms = [x - half * 0.68, x + half * 0.67]
        radius = round(min(14, half * 0.24), 3)
        self.quay = dict(x=x, edge=edge, half=half, toe=toe, arms=arms, radius=radius)
        reclaimed = sh.union_all(
            [body, *[sh.box(a - radius, toe, a + radius, edge) for a in arms]]
        )
        self.water = self.water.difference(reclaimed)

    def node(self, ident, fx, fy):
        self.nodes[ident] = [round(fx * self.w, 4), round(fy * self.d, 4)]
        self.graph[ident] = []

    def connect(self, a, b, width, kind, control=None):
        points = [self.nodes[a], self.nodes[b]]
        if control:
            points = smooth([points[0], *control, points[1]], 2)
        line = sh.LineString(points)
        edge = dict(
            a=a,
            b=b,
            width=width,
            kind=kind,
            line=line,
            area=line.buffer(width / 2, quad_segs=5),
        )
        self.edges.append(edge)
        self.graph[a].append((b, edge))
        self.graph[b].append((a, edge))
        self.road_rows.append(dict(pointsM=self.lift(points), widthM=width, kind=kind))

    def valley(self):
        # Two distinct crossings separate the pack trail from the wagon road.
        bend = self.spec["turn"]

        def east(x):
            return 1 - x if self.mirror else x

        widen = {"fan": 0.047, "grid": 0, "bend": -0.038}[self.layout]
        south = 0.08 if self.coast else 0
        for ident, x, y in [
            ("t", 0.246, 0.225 + south),
            ("x", 0.363, 0.225 + south),
            ("a", 0.383, 0.36),
            ("b", 0.383, 0.545),
            ("m", 0.258, 0.825),
            ("h", 0.627, 0.864),
            ("v", 0.793, 0.552),
            ("g", 0.793, 0.35),
            ("r", 0.698, 0.218 + south),
            ("o", 0.493, 0.236 + south),
        ]:
            if ident in ("b", "a", "t", "m"):
                x -= widen
            if ident in ("r", "v", "g", "h"):
                x += widen
            self.node(ident, east(x), y)
        self.roles = {
            k: n
            for k, n in (
                ("town", "t"),
                ("mine", "m"),
                ("bluff", "h"),
                ("grove", "v"),
                ("ranch", "r"),
            )
            if k in self.spec["order"]
        }
        self.ring = ["t", "x", "a", "b", "m", "h", "v", "g", "r", "o", "t"]
        self.express = ["t", "x", "a", "b", "m"]
        self.shortcut = ["m", "h", "v", "g", "r"]
        width = self.width
        foot = round(max(3.0, width * 0.58), 2)
        for a, b, kind, pts in [
            ("t", "x", "avenue", []),
            (
                "x",
                "a",
                "avenue",
                [(0.437, 0.27 + south * 0.75), (0.40, 0.299 + south * 0.4)],
            ),
            ("a", "b", "avenue", []),
            (
                "b",
                "m",
                "avenue",
                [(0.27, 0.58), (0.22 - bend * 0.08, 0.64), (0.31, 0.72), (0.24, 0.78)],
            ),
            (
                "m",
                "h",
                "trail",
                [(0.31, 0.91), (0.41, 0.91), (0.46, 0.80), (0.58, 0.78)],
            ),
            (
                "h",
                "v",
                "trail",
                [
                    (0.72, 0.88),
                    (0.72 + bend * 0.1, 0.801),
                    (0.693, 0.695),
                    (0.86, 0.63),
                ],
            ),
            ("v", "g", "trail", []),
            (
                "g",
                "r",
                "trail",
                [
                    (0.86, 0.313 + south * 0.4),
                    (0.855, 0.174 + south),
                    (0.76, 0.177 + south),
                ],
            ),
            ("r", "o", "street", [(0.624, 0.185 + south), (0.54, 0.167 + south)]),
            (
                "o",
                "t",
                "street",
                [
                    (0.411, 0.127 + south),
                    (0.237, 0.136 + south),
                    (0.192, 0.187 + south),
                ],
            ),
            ("x", "o", "street", [(0.42, 0.234 + south)]),
            (
                "b",
                "v",
                "trail",
                [(0.49, 0.574), (0.534, 0.532), (0.59, 0.569), (0.72, 0.54)],
            ),
            ("o", "g", "trail", [(0.59, 0.34), (0.663, 0.303 + south * 0.3)]),
        ]:
            self.connect(
                a,
                b,
                foot if kind == "trail" else width,
                kind,
                [(east(x) * self.w, y * self.d) for x, y in pts],
            )
        self.shortlinks = [("x", "o")]

    def city(self):
        w, d = self.w, self.d
        step = self.spec["blockM"]
        nx = min(11, max(4, round(0.84 * w / step)))
        ny = min(10, max(4, round(0.79 * d / step)))
        first = 0.235 if self.coast else 0.088
        ys = list(np.linspace(first, 0.92, ny + 1))
        if self.river:
            ys = [
                *np.linspace(0.09, 0.34, max(2, ny // 2)),
                *np.linspace(0.55, 0.92, max(3, ny - ny // 2 + 1)),
            ]
            ny = len(ys) - 1
        self.grid = (nx, ny)
        rng = self.rng
        swing = self.site["skew"] * min(22, 0.12 * min(w / nx, d / ny))
        for j, y in enumerate(ys):
            for i in range(nx + 1):
                x = 0.085 + 0.83 * i / nx
                v = (y - first) / (0.92 - first)
                if self.layout == "fan":
                    # Broad upper blocks fan out from the waterfront promenade.
                    x += (0.5 - x) * (0.21 * (1 - v) - 0.035 * v)
                    curve = math.sin(math.pi * i / nx) * math.sin(math.pi * v)
                    dy = curve * min(0.065, 0.41 / ny)
                elif self.layout == "bend":
                    x += (
                        math.sin(v * math.tau + 0.2)
                        * math.sin(math.pi * i / nx)
                        * min(0.09, 0.54 / nx)
                    )
                    dy = (
                        math.sin(x * math.tau)
                        * math.sin(math.pi * v)
                        * min(0.042, 0.32 / ny)
                    )
                else:
                    dy = 0
                if self.river:
                    dy *= 0.22
                x += swing * (math.sin(j * 1.26 + i * 0.6) + rng.uniform(-0.3, 0.3)) / w
                self.node(
                    (i, j),
                    1 - x if self.mirror else x,
                    y
                    + dy
                    + swing
                    * (math.cos(i * 1.22 + j * 0.6) + rng.uniform(-0.28, 0.28))
                    / d,
                )
        middle = max(1, min(range(1, ny), key=lambda j: abs(ys[j] - 0.545)))
        mx = nx // 2
        self.ring = [
            *((i, 0) for i in range(nx)),
            *((nx, j) for j in range(ny)),
            *((i, ny) for i in range(nx, 0, -1)),
            *((0, j) for j in range(ny, 0, -1)),
            (0, 0),
        ]
        sites = {
            "port": (1, 0 if self.coast else ny // 2 - 1),
            "core": (mx, middle),
            "station": (0, middle - 1),
            "square": (mx + 1, middle - 1),
            "homes": (nx - 1, ny),
            "market": (mx - 1, middle),
            "industry": (nx - 1, 0),
            "park": (1, ny),
        }
        self.shortlinks = []
        avenues = (0, nx, mx)
        for j in range(ny + 1):
            for i in range(nx + 1):
                for dx, dy in ((1, 0), (0, 1)):
                    if i + dx > nx or j + dy > ny:
                        continue
                    if (
                        dy
                        and self.river
                        and ys[j] < 0.45 < ys[j + 1]
                        and i not in avenues
                    ):
                        continue
                    main = i in avenues if dy else j in (0, ny, middle)
                    width = (
                        self.width
                        if main
                        else round(max(3.2, self.width * rng.uniform(0.5, 0.72)), 2)
                    )
                    self.connect(
                        (i, j), (i + dx, j + dy), width, "avenue" if main else "street"
                    )
        # Diagonal pedestrian links break long perimeter detours.
        for i, j in [
            (0, middle - 1),
            (mx, middle - 1),
            (mx - 1, 0),
            (nx - 1, ny - 1),
            (0, ny - 1),
            (nx - 1, 0),
            (mx, ny - 1),
        ]:
            if self.river and ys[j] < 0.45 < ys[j + 1]:
                continue
            a, b = (i, j), (i + 1, j + 1)
            if i == mx and j == middle - 1:
                a, b = (i, j + 1), (i + 1, j)
            if (a, b) in self.shortlinks:
                continue
            self.connect(a, b, 4.2 if self.plan["theme"] == "neon" else 4.8, "alley")
            self.shortlinks.append((a, b))
        if self.custom:
            from .creative import assign

            # Start with the original anchors for stable ordering in older
            # recipes. New scenes can use any connected intersection.
            candidates = [v for k, v in sites.items() if k != "market"]
            if self.plan.get("setting"):
                candidates.extend(self.nodes)
            assign(self, candidates)
        else:
            for role in self.spec["order"]:
                self.roles[role] = sites[role]
        self.express = self.path(self.roles.get("port", (0, 0)), (mx, middle), False)
        self.express += self.path((mx, middle), (nx, ny), False)[1:]
        self.shortcut = []
        if self.plan["viaduct"]:
            self.viaduct(ny, middle)

    def viaduct(self, ny, middle):
        w, d = self.w, self.d
        nx, _ = self.grid
        # A line parallel to a ground street can otherwise run hundreds of
        # metres without a place for a pier. Retain the selected alignment
        # whenever clear, or move it to the nearest gap between street rows.
        target = d * (0.354 if self.coast else 0.286)
        limits = (0.19 * d, (0.35 if self.river else 0.48) * d)
        if self.precincts:
            # Keep the elevated alignment on level ground between the map's
            # southern limit and the first water, slope or building footprint.
            lo = self.water.bounds[3] + 8 if self.coast else 9
            hi = min(
                next(iter(self.precincts.values()))[1] - 9,
                self.water.bounds[1] - 8 if self.river else d,
                self.levels[1] - 3,
            )
            limits = lo, max(lo, hi)
            target = sum(limits) * 0.5
        exclusions = []
        for j in range(ny + 1):
            row = [self.nodes[i, j][1] for i in range(nx + 1)]
            pad = (self.width if j in (0, ny, middle) else self.width * 0.72) / 2 + 4
            exclusions.append((min(row) - pad, max(row) + pad))
        choices = [
            target,
            *limits,
            *(p for interval in exclusions for p in interval),
        ]
        y = min(
            (p for p in choices if limits[0] <= p <= limits[1]),
            key=lambda p: (sum(a < p < b for a, b in exclusions), abs(p - target)),
        )
        y = round(float(y), 3)
        line = sh.LineString([(0, y), (w, y)])
        self.fly = dict(
            line=line,
            y=y,
            width=12.0,
            area=line.buffer(6, cap_style="flat"),
            z=15.0,
        )
        self.road_rows.append(
            dict(kind="viaduct", widthM=12.0, pointsM=[[0, y, 15.0], [w, y, 15.0]])
        )

    def path(self, source, dest, walk=True):
        import itertools

        seq = itertools.count()
        queue = [(0, next(seq), source, [source])]
        seen = set()
        while queue:
            cost, _, cur, path = heapq.heappop(queue)
            if cur in seen:
                continue
            if cur == dest:
                return path
            seen.add(cur)
            for node, e in self.graph[cur]:
                if node in seen or (not walk and e["kind"] in ("alley", "trail")):
                    continue
                factor = 0.92 if walk and e["kind"] == "alley" else 1
                heapq.heappush(
                    queue,
                    (cost + e["line"].length * factor, next(seq), node, [*path, node]),
                )
        raise ValueError("unconnected route")

    def itinerary(self, nodes):
        segments = []
        for a, b in zip(nodes, nodes[1:]):
            edge = next(e for n, e in self.graph[a] if n == b)
            segments.append((edge["line"], edge["a"] != a))
        # Compact only long itineraries. Keep every intersection, destination
        # and grade break, leaving room for a subsequent courtyard visit.
        for tolerance in (0, 0.025, 0.1, 0.25, 0.45):
            points = []
            for line, reverse in segments:
                path = list((line.simplify(tolerance) if tolerance else line).coords)
                if reverse:
                    path.reverse()
                points.extend(path[:-1])
            result = self.lift([*points, self.nodes[nodes[-1]]])
            if len(result) <= 580:
                break
        return result

    def compose(self):
        def route(ident, label, mode, path, loop=False):
            require(len(path) > 1, "道路未连接")
            self.routes.append(
                dict(
                    id=ident,
                    name=label,
                    mode=mode,
                    pointsM=path,
                    loop=loop,
                    lengthM=round(
                        sum(math.dist(a, b) for a, b in zip(path, path[1:])), 2
                    ),
                )
            )

        via = [self.roles[role] for role in self.spec["order"]]
        onfoot = [via[0]]
        for a, b in zip(via, via[1:]):
            onfoot.extend(self.path(a, b)[1:])
        returning = self.spec.get("returnToStart", False)
        if returning and onfoot[-1] != onfoot[0]:
            onfoot.extend(self.path(onfoot[-1], onfoot[0])[1:])
        names = {a["role"]: a["name"] for a in self.plan["districts"]}
        mode = self.spec.get("mode", "ride" if self.wild else "drive")
        first = self.roles[self.spec["order"][0]]
        ring = self.ring
        if first in ring:
            k = ring.index(first)
            ring = ring[k:-1] + ring[: k + 1]
        route("loop", self.spec["loopName"], mode, self.itinerary(ring), True)
        route(
            "walk",
            "步行串联 · " + names[self.spec["order"][0]] + "出发",
            "walk",
            self.itinerary(onfoot),
            returning,
        )
        route(
            "cross",
            "园区外环" if self.campus else "过谷驿路" if self.wild else "中心干道",
            mode,
            self.itinerary(self.express),
        )
        if self.wild or self.campus:
            route(
                "cut",
                self.spec["cutName"],
                "walk" if self.custom else "ride",
                self.itinerary(self.shortcut),
            )
        else:
            key = self.roles.get("port", self.roles.get("station", via[0]))
            dest = self.roles.get("square", self.roles.get("core", via[-1]))
            if key == dest:
                dest = via[1] if key != via[1] else via[0]
            nodes = self.path(key, dest)
            if not any(
                (a, b) in self.shortlinks or (b, a) in self.shortlinks
                for a, b in zip(nodes, nodes[1:])
            ):
                pair = min(
                    (pair for a, b in self.shortlinks for pair in ((a, b), (b, a))),
                    key=lambda pair: (
                        math.dist(self.nodes[pair[0]], self.nodes[key])
                        + math.dist(self.nodes[pair[1]], self.nodes[dest])
                    ),
                )
                nodes = self.path(key, pair[0]) + self.path(pair[1], dest)
            route("cut", self.spec["cutName"], "walk", self.itinerary(nodes))
        if self.fly:
            line = self.road_rows[-1]["pointsM"]
            if not float(self.w).is_integer():
                # Keep the final sample inside the micrometre-rounded WIR deck.
                line = [line[0], xyz(self.w - 0.0001, self.fly["y"], self.fly["z"])]
            route("high", "高架巡游", "drive", line)
