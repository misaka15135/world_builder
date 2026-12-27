"""Access-1. Static first-floor approach measurement, WIR-C2 local ENU metres."""

from collections import Counter, defaultdict
from math import ceil, floor

import numpy as np
import shapely

from . import activity_space, components, interiors
from .common import Invalid, fields, require

VERSION = "Access-1"
STEP = 0.10
MAX_SAMPLES = 2_500_000
HEIGHT = 1.80
TOOLS = ("approach", "shared")
REQUEST = """你是独立的通行检查员。按实际使用者与可用高度选择一个具体使用面叶件和一次通行工具。只交 {"tool":"shared","surface":"从 surfaces 复制一个完整叶件路径","widthM":0.6,"reason":"使用者要到哪里、从哪侧接近及选择依据"}。reason 限120字，禁止代填站位、通行结果或罗列坐标。approach 从实测南门到该使用面的正面站位，同时检查各室门内。shared 另列周边设备正面站位坐标，两者都保留邻区通行检查。宽度只选 0.6、0.75 或 0.9 米，为抽查方形包络，不是法规。给出更宽要求时不能据较窄结果判合格。front 是实建布置坐标的正面方向。不能用旁边空地或背面代替正面。"""
GUIDE = """ access 是通行工具结果，与视线分开。reached 只证明测量宽度的方形包络从南门到达使用面所属零件正面附近的站位，不能证明实际操作、人体姿势或无障碍合规。blocked 是本次包络受阻。unverified 是证据不足。后两者不得判已到达。crossingsM 是经过的房间前缘和双排间隔中线。没有双排实测时不得推断满足指定的双排分区。neighbors 是同宽度门内及设备组正面抽样，不能损失既有通行。"""
REVISE = """ 可选择仅平移目标室中一个 movable 所列实物组，尤其在无法重排时。仅交 {"group":"实物组完整path","deltaM":[向东米数,向北米数],"reason":"依据阻挡和邻区提出的修订"}。位移各轴至多3米，保留朝向和高度。根据实测 boxM、入口、站位与邻物自行确定，不能移动门框、墙、保留设施或侵入其他组。locked 为 true 禁动。含 leaves 的键是可独立移动的落地组件，以该键作 group 时整簇同步移动。若阻挡来自同组，整体平移不能改变内部间隔。若 previous 有 continuation，允许在其实际布局上追加一次单组移动，额外交 baseStep 为该试案步号，从其 movable 选组。否则相对初稿移动。row 为空时禁止重排。若无可行方案，交空 order、keep 和原因。"""


def fronts(c):
    """Recover the construction frame, including mirrored rows and quarter turns."""
    result = {}
    for room in c.subdivision["level1"]:
        if "exchangeSite" in room:
            result[room["id"] + "/exchangeRack1"] = {
                "north": "south",
                "south": "north",
                "east": "west",
                "west": "east",
            }[room["exchangeSite"]["wall"]]
        for i, kit in enumerate(room.get("assemblies", []), 1):
            result[f"{room['id']}/assembly{i}"] = {
                "east": "west",
                "west": "east",
                "north": "south",
                "south": "north",
            }[kit["site"]["wall"]]
        if room.get("placement") != interiors.VERSION or "suite" not in room:
            continue
        counts = Counter()
        for kind, _, _, turn in interiors.groups(
            room, c.repeat_limits.get("level1", 16)
        ):
            counts[kind] += 1
            path = f"{room['id']}/{kind}{counts[kind]}"
            if path in c.index.nodes:
                reverse = room.get("northDoor")
                result[path] = {
                    0: "north" if reverse else "south",
                    2: "south" if reverse else "north",
                    1: "east",
                    -1: "west",
                }[turn]
    return result


def geometry(c, asset):
    """Bind actual triangle extents, not room names or furniture presets."""
    mesh = asset.mesh
    spans = components.binding(c, mesh)["spans"]
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(mesh["indices"])
    boxes = {}
    for path, (start, count) in spans.items():
        points = xyz[indices[start : start + count]]
        boxes[path] = np.round([*points.min(0), *points.max(0)], 5).tolist()
    return boxes


def rect(box):
    x, y, _, u, v, _ = box
    return x, y, u, v


def envelope(rows):
    a = np.asarray(rows)
    return [*a[:, :2].min(0).tolist(), *a[:, 2:].max(0).tolist()]


def standing(bounds, side, radius):
    """Centres in a narrow band in front of the actual contact part."""
    x, y, u, v = bounds
    dx = min(0.1, (u - x) / 4)
    dy = min(0.1, (v - y) / 4)
    return {
        "west": [x - radius - 0.2, y + dy, x - radius, v - dy],
        "east": [u + radius, y + dy, u + radius + 0.2, v - dy],
        "north": [x + dx, v + radius, u - dx, v + radius + 0.2],
        "south": [x + dx, y - radius - 0.2, u - dx, y - radius],
    }[side]


class Walk:
    """Four-connected cells. Step < body width guarantees swept edges are covered."""

    def __init__(self, slab, portal, obstacles, width):
        self.r = width / 2
        require(0.6 <= width <= 0.9, "通行宽度超出测量范围")
        x, y, u, v = slab
        a, b = portal["xM"]
        self.start = [(a + b) / 2, min(y, portal["yM"][0]) - self.r - 0.02]
        self.domain = [x + self.r, y + self.r, u - self.r, v - self.r]
        i0 = ceil((self.domain[0] - self.start[0]) / STEP)
        i1 = floor((self.domain[2] - self.start[0]) / STEP)
        ny = floor((v - y - width) / STEP) + 1
        require(
            i0 <= 0 <= i1 and ny > 0 and (i1 - i0 + 1) * ny <= MAX_SAMPLES,
            "入口或通行抽样范围不可用",
        )
        self.x = np.round(self.start[0] + np.arange(i0, i1 + 1) * STEP, 6)
        self.y = np.round(y + self.r + np.arange(ny) * STEP, 6)
        self.entry = (0, -i0)
        self.ids = list(obstacles)
        self.blocks = np.array(list(obstacles.values()), dtype=float).reshape(-1, 4)
        self.expanded = self.blocks + np.array([-self.r, -self.r, self.r, self.r])
        self.entrance = self.hits([*self.start, self.start[0], self.y[0]])
        if b - a < width:
            self.entrance = portal["jambs"]
        bad = np.zeros((ny, len(self.x)), bool)
        for l, f, h, t in self.expanded:
            bad[
                np.searchsorted(self.y, f) : np.searchsorted(self.y, t, "right"),
                np.searchsorted(self.x, l) : np.searchsorted(self.x, h, "right"),
            ] = True
        # One padded grid prevents stepping across row boundaries. Keep a
        # distance and one predecessor index per cell, including large venues.
        self.stride = len(self.x) + 2
        dist = np.full((ny + 2, self.stride), -2, dtype=np.int32)
        self.dist = dist[1:-1, 1:-1]
        self.dist[~bad] = -1
        self.prev = np.full(dist.size, -1, dtype=np.int32)
        if self.entrance or bad[self.entry]:
            return
        self.dist[self.entry] = 0
        flat = dist.ravel()
        frontier = np.array([self.stride + 1 - i0], dtype=np.int32)
        steps = np.array([self.stride, -1, 1, -self.stride], dtype=np.int32)
        depth = 0
        while frontier.size:
            depth += 1
            adjacent = (frontier[:, None] + steps).ravel()
            free = np.flatnonzero(flat[adjacent] == -1)
            # Match north, west, east, south FIFO ordering even at ties.
            first = np.unique(adjacent[free], return_index=True)[1]
            edges = free[np.sort(first)]
            following = adjacent[edges]
            self.prev[following] = frontier[edges // 4]
            flat[following] = depth
            frontier = following

    def hits(self, area):
        a, b, d, e = area
        x, y, u, v = self.expanded.T
        ids = np.flatnonzero((x <= d) & (u >= a) & (y <= e) & (v >= b))
        return [self.ids[i] for i in ids]

    def destination(self, band):
        a, b, d, e = band
        # A station occupies only a small fraction of a public floor.
        x0, x1 = np.searchsorted(self.x, a), np.searchsorted(self.x, d, "right")
        y0, y1 = np.searchsorted(self.y, b), np.searchsorted(self.y, e, "right")
        area = self.dist[y0:y1, x0:x1]
        y, x = np.where(area >= 0)
        if not len(x):
            return None
        k = np.argmin(area[y, x])
        return int(y0 + y[k]), int(x0 + x[k])

    def bottleneck(self, path):
        x, y, u, v = self.blocks.T
        best = None
        for index, (p, q) in enumerate(zip(path, path[1:])):
            gap = np.maximum.reduce(
                [
                    np.minimum(p[0], q[0]) - u,
                    x - np.maximum(p[0], q[0]),
                    np.minimum(p[1], q[1]) - v,
                    y - np.maximum(p[1], q[1]),
                ]
            )
            if gap.size:
                i = int(np.argmin(gap))
                if best is None or gap[i] < best[0]:
                    best = (gap[i], index, self.ids[i])
        return (
            None
            if not best
            else dict(
                segment=best[1], obstacle=best[2], widthM=round(2 * float(best[0]), 5)
            )
        )

    def first_hit(self, p, q):
        # First expanded obstacle along the local probe toward the stand.
        segment = shapely.LineString([p, q])
        if not segment.length:
            return None
        origin = shapely.Point(p)
        zones = shapely.box(*self.expanded.T)
        hits = np.flatnonzero(shapely.intersects(zones, segment))
        if not len(hits):
            return None
        distance, index = min(
            (origin.distance(segment.intersection(zones[i])), i) for i in hits
        )
        point = segment.interpolate(distance)
        return dict(
            obstacle=self.ids[index], centerM=[round(point.x, 5), round(point.y, 5)]
        )

    def trace(self, band):
        node = self.destination(band)
        data = dict(standBandM=np.round(band, 5).tolist(), entryM=self.start)
        if node is None:
            if self.entrance:
                return dict(
                    data,
                    firstHit=self.first_hit(self.start, [self.start[0], self.y[0]]),
                    status="blocked",
                    bottleneckStage="entry",
                    blockers=self.entrance[:8],
                )
            # Confirm a geometric disconnection independently of raster spacing.
            free = shapely.box(*self.domain).difference(
                shapely.union_all(shapely.box(*self.expanded.T))
            )
            goal = shapely.box(*band)
            start = shapely.Point(self.start[0], self.y[0])
            reachable = next(
                (g for g in shapely.get_parts(free) if g.covers(start)), None
            )
            disconnected = (
                reachable is not None and reachable.intersection(goal).area <= 1e-10
            )
            a, b, d, e = band
            blocked = self.hits([a + 1e-6, b + 1e-6, d - 1e-6, e - 1e-6])
            at = "stand" if free.intersection(goal).area <= 1e-10 else "passage"
            nearest = None
            j, i = np.where(self.dist >= 0)
            if len(i):
                center = np.mean(np.reshape(band, (2, 2)), axis=0)
                k = np.argmin(
                    (self.x[i] - center[0]) ** 2 + (self.y[j] - center[1]) ** 2
                )
                nearest = [float(self.x[i[k]]), float(self.y[j[k]])]
                around = self.hits(
                    [
                        nearest[0] - STEP,
                        nearest[1] - STEP,
                        nearest[0] + STEP,
                        nearest[1] + STEP,
                    ]
                )
                blocked = blocked + around if at == "stand" else around + blocked
                first = self.first_hit(nearest, center)
                if first:
                    data["firstHit"] = first
                    blocked.insert(0, first["obstacle"])
            return dict(
                data,
                status="blocked" if disconnected else "unverified",
                bottleneckStage=at,
                nearestM=nearest,
                blockers=list(dict.fromkeys(blocked))[:8],
            )
        points = []
        while True:
            j, i = node
            point = [float(self.x[i]), float(self.y[j])]
            if len(points) >= 2 and any(
                points[-2][k] == points[-1][k] == point[k] for k in (0, 1)
            ):
                points.pop()
            points.append(point)
            if node == self.entry:
                break
            parent = int(self.prev[(j + 1) * self.stride + i + 1])
            row, column = divmod(parent, self.stride)
            node = row - 1, column - 1
        path = [self.start, *reversed(points)]
        return dict(
            data,
            status="reached",
            pathM=path,
            standingM=path[-1],
            lengthM=round(
                sum(
                    abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(path, path[1:])
                ),
                5,
            ),
            bottleneck=self.bottleneck(path),
        )


def ask(run, task, built, focus):
    c, asset = built[:2]
    physical = focus["physical"]
    surfaces = physical["surfacePaths"]
    boxes = geometry(c, asset)
    context = dict(
        hard=focus["hard"],
        activity=focus["design"]["activity"],
        group=physical["path"],
        front=fronts(c).get(physical["path"]),
        surfaces={p: boxes[p] for p in surfaces},
        components=physical["components"],
    )
    reply = run.ask("Q", "assess", REQUEST, context)
    req = arguments(reply)
    try:
        validate(req, physical)
    except Invalid as exc:
        run.log(
            "access_retry", task=task.id, version=VERSION, request=req, error=str(exc)
        )
        reply = run.ask(
            "Q", "assess", REQUEST, dict(context, invalid=req, error=str(exc))
        )
        req = arguments(reply)
    if req != reply:
        run.log(
            "access_discard",
            task=task.id,
            version=VERSION,
            ignored=sorted(set(reply) - set(req)),
        )
    run.log("access_request", task=task.id, version=VERSION, request=req, **context)
    validate(req, physical)
    return req


def arguments(reply):
    """Only consume typed tool arguments. Discard any model-provided measurements."""
    require(isinstance(reply, dict), "通行请求无效")
    return {k: reply[k] for k in ("tool", "surface", "widthM", "reason") if k in reply}


def validate(req, physical):
    fields(req, "tool surface widthM reason")
    require(
        req["tool"] in TOOLS
        and req["surface"] in physical["surfacePaths"]
        and req["widthM"] in (0.6, 0.75, 0.9)
        and isinstance(req["reason"], str)
        and 0 < len(req["reason"].strip()) <= 500,
        "通行工具、使用面或宽度无效",
    )


def groups_in(boxes, frames):
    groups = defaultdict(list)
    for path, b in boxes.items():
        parent = path.rpartition("/")[0]
        if parent in frames and b[2] < 2:
            groups[parent].append(rect(b))
    return {k: envelope(v) for k, v in groups.items()}


def neighbors(walk, space, frames, groups, target):
    result = {}
    stations = {}
    for front in space["plannedFronts"]:
        x, u = front["xM"]
        y = front["yM"]
        # Probe through the actual opening, on the interior side of the front.
        place = standing(
            [x, y, u, y],
            "south" if front["side"] == "north" else "north",
            walk.r + 0.12,
        )
        if front["opening"] != "open":
            mid = (x + u) / 2
            place[0], place[2] = mid - 0.18, mid + 0.18
        result[front["room"]] = walk.destination(place) is not None
    for path, bounds in groups.items():
        if path != target:
            node = walk.destination(standing(bounds, frames[path], walk.r))
            result[path] = node is not None
            if node:
                stations[path] = [float(walk.x[node[1]]), float(walk.y[node[0]])]
    return result, stations


def crossings(path, fronts, passage):
    lines = {f["room"]: (f["yM"], f["xM"]) for f in fronts}
    if passage:
        lines["betweenRows"] = (sum(passage["yM"]) / 2, None)
    result = {}
    for p, q in zip(path, path[1:]):
        if p[1] == q[1]:
            continue
        for name, (y, limits) in lines.items():
            if min(p[1], q[1]) <= y <= max(p[1], q[1]) and (
                not limits or limits[0] <= p[0] <= limits[1]
            ):
                result.setdefault(name, [p[0], round(y, 5)])
    return result


def measure(built, focus, request):
    c, asset = built[:2]
    physical = focus["physical"]
    validate(request, physical)
    target = physical["path"]
    frames = fronts(c)
    side = frames.get(target)
    base = dict(
        version=VERSION,
        assetHash=asset.id,
        localENU="m",
        target=target,
        front=side,
        request=request,
        stepM=STEP,
        heightM=HEIGHT,
        routeVerified=False,
        neighbors={},
    )
    if not side:
        return dict(base, status="unverified", reason="无可复核的组朝向")
    space = activity_space.snapshot(c, asset, focus)
    boxes = geometry(c, asset)
    from . import journey

    result = trace(c, physical, request, side, frames, space, boxes, base)
    return journey.attach(c, focus, result)


def trace(c, physical, request, side, frames, space, boxes, base):
    """Same route contract for measured meshes and explicit translated forecasts."""
    width = request["widthM"]
    target = physical["path"]
    portals = [
        p for p in space["measuredPortals"] if p["owner"].startswith("structure/")
    ]
    slabs = [
        b
        for p, b in boxes.items()
        if p.startswith("level1/") and c.index.nodes[p]["kind"] == "slab"
    ]
    if len(portals) != 1 or len(slabs) != 1:
        return dict(base, status="unverified", reason="需要唯一实测南门和连续首层楼板")
    slab = slabs[0]
    low = slab[5]
    surface = boxes[request["surface"]]
    base.update(
        slabM=slab,
        portal=portals[0],
        surfaceBoxM=surface,
        crossPassage=space["plannedCrossPassage"],
    )
    if surface[2] >= low + HEIGHT or surface[5] <= low:
        return dict(base, status="unverified", reason="使用面超出站立抽查高度")
    obstacles = {
        k: rect(b)
        for k, b in boxes.items()
        if b[5] > low + 0.025 and b[2] < low + HEIGHT
    }
    walk = Walk(rect(slab), portals[0], obstacles, width)
    band = standing(rect(surface), side, walk.r)
    rooms = c.subdivision["level1"]
    exclusions = {
        r["id"]: r["boundsM"]
        for r in rooms
        if r["id"] != physical["room"] and "entrySlots" not in r
    }
    # Adjacent activities cannot be used as shortcut corridors.
    restricted = (
        Walk(rect(slab), portals[0], {**obstacles, **exclusions}, width)
        if exclusions
        else walk
    )
    route = restricted.trace(band)
    if route["status"] == "reached":
        crossings_m = crossings(
            route["pathM"], space["plannedFronts"], space["plannedCrossPassage"]
        )
        route["crossingsM"] = crossings_m
        if physical["room"] not in crossings_m:
            route.update(status="unverified", reason="未核实经过目标房间前缘")
    groups = groups_in(boxes, frames)
    base["neighbors"], stations = neighbors(walk, space, frames, groups, target)
    if request["tool"] == "shared":
        base["neighborStandsM"] = stations
    if route.get("blockers"):
        base["reservedRoomsM"] = {
            key: exclusions[key] for key in route["blockers"] if key in exclusions
        }
        base["obstacleBoxesM"] = {
            key: boxes[key] for key in route["blockers"] if key in boxes
        }
    base["routeVerified"] = route["status"] == "reached"
    return dict(base, **route)


def observe(run, task, built, focus, request, step):
    try:
        result = measure(built, focus, request)
        if result["routeVerified"] and focus.get("selection", {}).get("exact"):
            from .fixture_review import station

            view, picture = station(built, focus, result)
            result["stationView"] = view
            if hasattr(run, "capture"):
                run.capture(f"fixture-{task.id}-trial{step}", dict(station=picture))
    except Invalid as exc:
        result = dict(
            version=VERSION,
            assetHash=built[1].id,
            localENU="m",
            request=request,
            status="unverified",
            reason=str(exc)[:180],
            neighbors={},
            routeVerified=False,
        )
    run.log("access_observation", task=task.id, step=step, **result)
    return result


def islands(boxes):
    """Connected parts by physical contact. No equipment-name assumptions."""
    pending = set(boxes)
    while pending:
        member = min(pending)
        pending.remove(member)
        cluster = [member]
        for p in cluster:
            a = np.asarray(boxes[p])
            for q in sorted(pending):
                b = np.asarray(boxes[q])
                if np.all(np.maximum(a[:3], b[:3]) - np.minimum(a[3:], b[3:]) <= 0.003):
                    pending.remove(q)
                    cluster.append(q)
        yield sorted(cluster)


def movable(c, room_id, focus=None):
    room = next(r for r in c.subdivision["level1"] if r["id"] == room_id)
    if c.overrides or any(
        k in room
        for k in (
            "entrySlots",
            "lineSlots",
            "serviceSlots",
            "stations",
            "workroom",
            "extras",
            "assemblies",
            "equipment",
        )
    ):
        return {}
    frames = fronts(c)
    boxes = {}
    for i in c.index.members(room_id):
        v = c.cells[i]
        center = np.array(v[3:6])
        half = np.array(v[6:9]) / 2
        boxes[c.index.paths[i]] = np.round([*(center - half), *(center + half)], 6)
    groups = groups_in(boxes, frames)
    fixed = {kind for kind, anchor in room.get("anchors", []) if anchor != "any"}
    result = {}
    for k, b in groups.items():
        locked = c.index.nodes[k]["kind"] in fixed
        result[k] = dict(boxM=np.round(b, 5).tolist(), front=frames[k], locked=locked)
        if locked or not focus or k != focus["physical"]["path"]:
            continue
        parts = {p: v for p, v in boxes.items() if components.within(p, k)}
        if len(parts) > 120:
            continue
        protected = set(
            focus["physical"]["corePaths"] + focus["physical"]["surfacePaths"]
        )
        for leaves in islands(parts):
            if (
                not protected.isdisjoint(leaves)
                or abs(min(parts[p][2] for p in leaves) - 0.16) > 0.002
            ):
                continue
            bounds = envelope([rect(parts[p]) for p in leaves])
            result[leaves[0]] = dict(parent=k, leaves=leaves, boxM=bounds, locked=False)
    return result


def shift_boundaries(c, room_id, key, groups):
    """Shared by E's range query and the authoritative edit check."""
    room = next(r for r in c.subdivision["level1"] if r["id"] == room_id)
    a, b, d, e = room["boundsM"]
    mid = (a + d) / 2
    door = e if room.get("northDoor") else b
    area = [a + 0.12, b + 0.12, d - 0.12, e - 0.12]
    item = groups[key]
    walls = {"door": [mid - 0.70, door - 1.2, mid + 0.70, door + 1.2]}
    for other, data in groups.items():
        if other == key or data.get("parent") == key or other == item.get("parent"):
            continue
        x, y, u, v = data["boxM"]
        walls[other] = [x - 0.04, y - 0.04, u + 0.04, v + 0.04]
    return area, walls


def shift(c, room_id, edit, allowed):
    fields(edit, "group deltaM reason")
    key = edit["group"]
    delta = edit["deltaM"]
    require(
        isinstance(key, str)
        and key in allowed
        and not allowed[key]["locked"]
        and isinstance(delta, list)
        and len(delta) == 2
        and all(type(n) in (float, int) and -3 <= n <= 3 for n in delta)
        and any(delta)
        and isinstance(edit["reason"], str)
        and edit["reason"].strip(),
        "单组位移越权或无效",
    )
    x, y, u, v = allowed[key]["boxM"]
    dx, dy = delta
    x, y, u, v = x + dx, y + dy, u + dx, v + dy
    (a, b, d, e), walls = shift_boundaries(c, room_id, key, allowed)
    require(x >= a and y >= b and u <= d and v <= e, "平移越过分室安全边界")
    for other, (left, bottom, right, top) in walls.items():
        if x >= right or u <= left or y >= top or v <= bottom:
            continue
        require(other != "door", "平移侵入门前")
        raise Invalid(
            f"平移侵入相邻实物组 {other}。改后平面范围 {[round(n, 3) for n in (x, y, u, v)]}，邻组范围 {allowed[other]['boxM']}，需留0.04米。"
        )
    return {path: dict(moveM=[dx, dy, 0]) for path in allowed[key].get("leaves", [key])}


def check_access(before, after):
    require(
        before["request"] == after["request"]
        and before.get("target") == after.get("target"),
        "使用面或宽度发生变化",
    )
    lost = [
        k
        for k, ok in before["neighbors"].items()
        if ok and not after["neighbors"].get(k)
    ]
    require(not lost, "损失原有通行 " + ",".join(lost[:4]))
    require(after["routeVerified"], "试建未能到达指定使用面")
    if "stationView" in before or "stationView" in after:
        require(
            after.get("stationView", {}).get("sampled"), "到达站位未能观察指定使用面"
        )
    if before.get("journey"):
        require(after.get("journey", {}).get("passed"), "指定区域顺序或方位未证实")


def decision_input(record):
    """Keep diagnostic camera data in logs, outside walk-only acceptance."""
    focus = record.get("activityEvidence", {})
    if not focus.get("accessOnly") or "access" not in record:
        return record
    result = {
        k: v
        for k, v in record.items()
        if k not in ("views", "beforeViews", "verification", "widthPx")
    }
    result["query"] = dict(
        record["query"],
        tool=record["access"]["request"]["tool"],
        reason=record["access"]["request"]["reason"],
    )
    selection = {
        k: v for k, v in focus["selection"].items() if k not in ("tool", "reason")
    }
    result["activityEvidence"] = dict(focus, selection=selection)
    return result


def shared_state(built, width):
    """Sample all original stations and room openings without inventing a target."""
    c, asset = built[:2]
    space = activity_space.snapshot(c, asset, None)
    boxes = geometry(c, asset)
    walk = entrance_walk(c, space, boxes, width)
    frames = fronts(c)
    result, stations = neighbors(walk, space, frames, groups_in(boxes, frames), None)
    return dict(assetHash=asset.id, widthM=width, neighbors=result, stationsM=stations)


def entrance_walk(c, space, boxes, width, *, excluded=None):
    portals = [
        p for p in space["measuredPortals"] if p["owner"].startswith("structure/")
    ]
    slabs = [
        b
        for path, b in boxes.items()
        if path.startswith("level1/") and c.index.nodes[path]["kind"] == "slab"
    ]
    require(len(slabs) == len(portals) == 1, "邻区检查缺少可复核入口或楼板")
    slab = slabs[0]
    obstacles = {
        k: rect(b)
        for k, b in boxes.items()
        if b[5] > slab[5] + 0.025 and b[2] < slab[5] + HEIGHT
    }
    return Walk(rect(slab), portals[0], {**obstacles, **(excluded or {})}, width)
