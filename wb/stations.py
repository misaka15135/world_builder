"""Stations-1. Furniture groups in metres, right-handed building coordinates.

Search in the room's doorway frame. Store accepted poses in building coordinates
so subsequent edits and WIR reconstruction need no model or solver replay.
"""

from collections import Counter
from math import ceil

from . import interior_design as space
from .common import Invalid, fields, require
from .room_relations import clear, footprint

VERSION = "Stations-1"
KINDS = ("workbench", "lab", "desk", "reading", "pair", "meeting", "dining")
GUIDE = """ 本次仅在 stationInventory 所列的房间和工具可用下述协议。若用户要改已有成组工位、工作台、桌组的总数或重排，提交 change={"stations":{"kit":"workbench","count":4,"pattern":"paired"}}。kit 是该房间已有的键，count 是改变后的该种总组数，增加几张要加上现有数量。即使数量很大也须报真实目标，程序实测容量并请用户选择，不可自行减量。pattern 仅可 paired 背靠背成对、rows 分行、keep 固定原位仅追加。要求成对时总数须偶数。若选中楼层，再在 change 同级字段内写 child=房间id。使用 stations 时不得传 fixture、layout、add 或其他修改。不改变其他种类、门、隔墙和边界。不支持的要求请写 problem，不可用普通桌或空房代替工作台。"""


def inventory(room, limit=16):
    if not room or room.get("placement") != "Interior-2" or "suite" not in room:
        return {}
    if any(
        k in room for k in ("entrySlots", "lineSlots", "serviceSlots", "compactBench")
    ):
        return {}
    counts = Counter(row[0] for row in space.placements(room, limit))
    locked = {k for k, wall in room.get("anchors", []) if wall != "any"}
    locked.update(space.line_kinds(room))
    locked.update(v["kit"] for v in room.get("capacity", []))
    for a, _, b, quote in room.get("relations", []):
        if quote:
            locked.update([a, b])
    return {k: n for k, n in counts.items() if k in KINDS and k not in locked}


def local(room, slot):
    k, x, y, t = slot
    a, b, _, e = room["boundsM"]
    return k, x - a, e - y if room["northDoor"] else y - b, t


def building(room, slot):
    k, x, y, t = slot
    a, b, _, e = room["boundsM"]
    return [k, a + x, e - y if room["northDoor"] else b + y, t]


def arrays(width, depth, kind, n, pattern):
    """Back-to-back pairs with outward working faces, or teaching rows."""
    w, d = space.SIZES[kind]
    possible = min(n, int((width - 0.3) / (w + 0.45)))
    if pattern == "paired":
        if n % 2:
            return
        for cols in range(min(possible, n // 2), 0, -1):
            rows = ceil(n / 2 / cols)
            for border in (2.10, 1.32, 0.26):
                dx, dy = (width - 2 * border) / cols, (depth - 1.60) / rows
                if dx < w + 0.40 or dy < d * 2 + 1.9:
                    continue
                for shift in (0, 0.55, -0.55):
                    pairs = []
                    for j in range(n // 2):
                        row, col = divmod(j, cols)
                        x = border + (col + 0.5) * dx
                        y = 1.25 + (row + 0.5) * dy + shift
                        pairs.extend(
                            [
                                (kind, x, y - d / 2 - 0.12, 0),
                                (kind, x, y + d / 2 + 0.12, 2),
                            ]
                        )
                    yield pairs
        return
    for cols in range(possible, 0, -1):
        rows = ceil(n / cols)
        if rows * (d + 1.1) > depth - 0.6:
            continue
        for front, back in ((1.8, 1.45), (1.35, 0.28), (0.96, 0.25)):
            for margin in (1.9, 0.64, 0.24):
                inner = width - 2 * margin
                if inner < cols * w + (cols - 1) * 0.42 + (1.0 if cols > 1 else 0):
                    continue
                step = (depth - front - back) / rows
                if step < d + 0.9:
                    continue
                result = []
                for i in range(n):
                    j, c = divmod(i, cols)
                    used = min(cols, n - j * cols)
                    gap = 1.20 if used % 2 == 0 else 0
                    x = (
                        margin
                        + (inner - gap) * (c + 0.5) / used
                        + (gap if c >= used // 2 else 0)
                    )
                    y = front + step * (j + 0.5)
                    result.append((kind, x, y, 0))
                yield result


def feasible(width, depth, fixed, trial):
    """Check the approach to each unit, including every new working face."""
    occupied = [(width / 2 - 0.78, 0, width / 2 + 0.78, 1.55)]
    existing = [footprint(s) for s in fixed]
    occupied.extend(row[0] for row in existing)
    aisles = []
    for s in trial:
        rect, kind, t = footprint(s)
        l, f, r, q = rect
        if (
            l < 0.20
            or f < 0.20
            or r > width - 0.20
            or q > depth - 0.20
            or not clear(rect, occupied)
        ):
            return False
        if not clear(rect, aisles):
            return False
        service = (l, q, r, q + 0.86) if t == 2 else (l, f - 0.86, r, f)
        if (
            service[1] < 0.15
            or service[3] > depth - 0.15
            or not clear(service, occupied[1:])
        ):
            return False
        existing.append((rect, kind, t))
        occupied.append(rect)
        aisles.append(service)
    return space.accessible(width, depth, existing)


def solve(room, kind, n, pattern, limit=16):
    a, b, d, e = room["boundsM"]
    width, depth = d - a, e - b
    old = space.placements(room, limit)
    kept = [row for row in old if row[0] != kind or pattern == "keep"]
    fixed = [local(room, row) for row in kept]
    need = n - sum(row[0] == kind for row in kept)
    if need <= 0 or need + len(fixed) > limit:
        return None
    for _, x, y in room.get("workroom", {}).get("stores", []):
        fixed.append(local(room, ("locker", x, y, 0)))
    # Side furniture may prevent a regular array centred on the whole room.
    # Keep the original entrance and test a shorter run in the remaining bay.
    left, right = 0, width
    for s in fixed:
        (x, _, u, _), _, _ = footprint(s)
        if x < 0.5:
            left = max(left, u)
        if u > width - 0.5:
            right = min(right, x)
    intervals = [(0, width)]
    if (left, right) != (0, width) and right > left:
        intervals.append((left, right))
    for a, b in intervals:
        for slots in arrays(b - a, depth, kind, need, pattern):
            trial = [(k, x + a, y, t) for k, x, y, t in slots]
            if feasible(width, depth, fixed, trial):
                return [list(s) for s in kept] + [building(room, s) for s in trial]
    return None


def record(room, kind, n, pattern, poses):
    keys = [room["fixture"], *room["suite"]]
    require(keys.count(kind) == 1, "同种工位有多套配方，需单独分组")
    counts = room.setdefault("quantities", [1] * len(keys))
    counts[keys.index(kind)] = n
    if kind == "workbench" and isinstance(room.get("equipment"), list):
        mounts = room["equipment"]
        room["equipment"] = (mounts + ["none"] * n)[:n]
    room["stations"] = dict(version=VERSION, kit=kind, pattern=pattern, poses=poses)
    # Only inferred relations involving the moved kit may be retired.
    if room.get("relations"):
        room["relations"] = [
            r for r in room["relations"] if kind not in (r[0], r[2]) or r[3]
        ]


class NoFit(Invalid):
    """Valid station request with no full arrangement in the assigned room."""


def edit(recipe, room, request):
    fields(request, "kit count pattern")
    kind, n, pattern = request["kit"], request["count"], request["pattern"]
    limit = recipe.get("repeatLimits", {}).get(room["id"].split("/")[0], 16)
    available = inventory(room, limit)
    require(
        isinstance(kind, str) and kind in available,
        f"该房间可重排组数为 {available}，不得更换用途",
    )
    require(
        type(n) is int and 1 <= n <= 200 and pattern in ("paired", "rows", "keep"),
        "申请总数为1至200，排列选 paired、rows、keep",
    )
    require(pattern != "paired" or n % 2 == 0, "成对排列要求偶数组数")
    require(pattern != "keep" or n > available[kind], "原位追加的总数须大于实建数")
    require(
        not any(
            k.startswith(room["id"] + "/" + kind) for k in recipe.get("overrides", {})
        ),
        "该组已有局部改动，请保留其位置和数量",
    )
    poses = solve(room, kind, n, pattern, limit)
    if poses is None:
        raise NoFit(
            "保留其他家具、门口和操作面时排不下完整工位。保持原申请数量和排列，交由用户选择实测可用方案"
        )
    record(room, kind, n, pattern, poses)
    if kind == "workbench" and room.get("workroom", {}).get("version") == "Studio-1":
        from . import studio

        wr = room["workroom"]
        wr.pop("groups", None)
        wr.pop("passage", None)
        if piece := wr.get("piece"):
            piece["stages"] = {k: v for k, v in piece["stages"].items() if int(k) <= n}
            if not piece["stages"]:
                wr.pop("piece")
        wr["reason"] = "用户重排"
        wr["lights"] = studio.lighting(poses, room)


def measure(c, room):
    """Count real furniture subtrees and their top-level locations after rebuilding."""
    path = room["id"]
    kind = room["stations"]["kit"]
    children = sorted(
        k
        for k, v in c.index.nodes.items()
        if v["parentId"] == path
        and v["kind"] == kind
        and k.startswith(path + "/" + kind)
    )
    centers = []
    for key in children:
        cells = [c.cells[i] for i in c.index.members(key)]
        centers.append(
            [
                round(
                    (
                        min(v[j] - v[j + 3] / 2 for v in cells)
                        + max(v[j] + v[j + 3] / 2 for v in cells)
                    )
                    / 2,
                    4,
                )
                for j in (3, 4)
            ]
        )
    return dict(
        version=VERSION,
        kit=kind,
        pattern=room["stations"]["pattern"],
        count=len(children),
        centersM=centers,
    )
