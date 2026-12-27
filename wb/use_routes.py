"""UseRoutes-1. Door to component fronts and in-room connections. Local ENU, metres."""

from collections import deque

import numpy as np

from . import access, activity_space
from .common import require

VERSION = "UseRoutes-1"


def construction(c):
    boxes = {}
    for path, row in zip(c.index.paths, c.cells):
        xyz, half = np.array(row[3:6]), np.array(row[6:9]) / 2
        boxes[path] = np.round([*(xyz - half), *(xyz + half)], 6).tolist()
    return boxes


def space_for(c, boxes):
    rows = [r for r in c.subdivision["level1"] if "entrySlots" not in r]
    portals, fronts = activity_space.openings(c, rows, boxes.__getitem__)
    return dict(measuredPortals=portals, plannedFronts=fronts)


def room_walk(c, space, boxes, room):
    reserved = {
        r["id"]: r["boundsM"]
        for r in c.subdivision["level1"]
        if "entrySlots" not in r and r["id"] != room
    }
    return access.entrance_walk(c, space, boxes, 0.6, excluded=reserved)


def connections(walk, bounds, stations):
    """Spanning paths between measured stands, never exiting this room."""
    x, y, u, v = bounds
    r = walk.r
    allowed = (
        (walk.dist >= 0)
        & ((walk.x >= x + r) & (walk.x <= u - r))[None, :]
        & ((walk.y >= y + r) & (walk.y <= v - r))[:, None]
    )
    pending = dict(stations)
    components, links = [], []
    while pending:
        key = next(iter(pending))
        origin = pending.pop(key)
        if not allowed[origin]:
            continue
        queue = deque([origin])
        parent = {origin: None}
        while queue:
            j, i = queue.popleft()
            for node in ((j - 1, i), (j + 1, i), (j, i - 1), (j, i + 1)):
                a, b = node
                if (
                    0 <= a < len(walk.y)
                    and 0 <= b < len(walk.x)
                    and allowed[node]
                    and node not in parent
                ):
                    parent[node] = (j, i)
                    queue.append(node)
        peers = [k for k, n in pending.items() if n in parent]
        components.append([key, *peers])
        for peer in peers:
            path = []
            node = pending.pop(peer)
            while node is not None:
                j, i = node
                p = [float(walk.x[i]), float(walk.y[j])]
                if len(path) > 1 and any(
                    path[-2][k] == path[-1][k] == p[k] for k in (0, 1)
                ):
                    path.pop()
                path.append(p)
                node = parent[node]
            links.append(dict(start=peer, end=key, pathM=path))
    return dict(components=components, links=links)


def examine(c, boxes, room, paths, surface, *, origin=None):
    """Use the same D-selected leaf on every instance. Never substitute another leaf."""
    faces = access.fronts(c)
    space = space_for(c, boxes)
    walk = room_walk(c, space, boxes, room["id"])
    routes = {}
    stands = {}
    for path in paths:
        leaf = path + "/" + surface
        require(leaf in boxes and path in faces, "同组实物缺少对应使用面 " + leaf)
        rect = access.rect(boxes[leaf])
        band = access.standing(rect, faces[path], walk.r)
        route = walk.trace(band)
        route.update(surface=leaf, boxM=boxes[leaf], front=faces[path])
        if route["status"] == "reached":
            crossing = access.crossings(route["pathM"], space["plannedFronts"], None)
            if room["id"] in crossing:
                stands[path] = walk.destination(band)
                route["crossingM"] = crossing[room["id"]]
            else:
                route.update(status="unverified", reason="未经过目标室前缘")
        routes[path] = route
    # The spanning paths have one root per component. Anchor the chosen pair
    # there so its distance is a direct BFS result, never a detour via a third stand.
    if origin in stands:
        stands = {origin: stands[origin], **stands}
    links = connections(walk, room["boundsM"], stands)
    return dict(
        version=VERSION,
        widthM=0.6,
        stepM=access.STEP,
        heightM=access.HEIGHT,
        surface=surface,
        routes=routes,
        **links,
    )


def survey(c, boxes):
    """Group screening only. Surface identity and the trial belong to the agents."""
    return floor_screen(c, boxes)[0]


def floor_screen(c, boxes):
    """Retain the same entrance grid for a read-only floor plan."""
    space = space_for(c, boxes)
    faces = access.fronts(c)
    groups = access.groups_in(boxes, faces)
    walk = access.entrance_walk(c, space, boxes, 0.6)
    neighbors, stations = access.neighbors(walk, space, faces, groups, None)
    rows = {}
    for path, rect in groups.items():
        info = dict(front=faces[path], boxM=rect, reached=neighbors[path])
        if path in stations:
            info["standM"] = stations[path]
        else:
            band = access.standing(rect, faces[path], walk.r)
            hits = walk.hits(band)
            info["obstacles"] = sorted(
                {v.rpartition("/")[0] for v in hits if not v.startswith(path + "/")}
            )[:8]
        rows[path] = info
    return dict(groups=rows, neighbors=neighbors), walk


def reached(data):
    return {k for k, v in data["routes"].items() if v["status"] == "reached"}


def linked(data):
    return {
        (a, b) for group in data["components"] for a in group for b in group if a <= b
    }


def preserve(before, after):
    require(not (reached(before) - reached(after)), "失去原有使用面站位")
    require(not (linked(before) - linked(after)), "原有室内连通关系丢失")


def ordered_crossings(walk, space, path, rooms):
    """Check one continuous swept square, leaving the first room before entering the second."""
    fronts = {v["room"]: v for v in space["plannedFronts"]}
    portals = {v["owner"]: v for v in space["measuredPortals"]}
    require(
        len(rooms) == 2 and rooms[0] != rooms[1] and len(path) >= 2, "需跨室连续路径"
    )
    events = []
    x, y, u, v = walk.domain
    for a, b in zip(path, path[1:]):
        require(a[0] == b[0] or a[1] == b[1], "路径不沿通行网格")
        require(all(x <= i <= u and y <= j <= v for i, j in (a, b)), "路径越出楼板")
        require(
            not walk.hits([*np.minimum(a, b), *np.maximum(a, b)]), "拼接路径扫过障碍"
        )
        if a[1] == b[1]:
            continue
        require(all(rid in fronts for rid in rooms), "缺少端点房间前缘")
        for rid in sorted(rooms, key=lambda key: abs(fronts[key]["yM"] - a[1])):
            front = fronts[rid]
            edge = front["yM"]
            l, r = front["xM"]
            if not (min(a[1], b[1]) <= edge < max(a[1], b[1]) and l <= a[0] <= r):
                continue
            portal = portals.get(rid)
            require(portal or front["opening"] == "open", "未能复核实际门洞")
            left, right = portal["xM"] if portal else (l, r)
            require(left + walk.r <= a[0] <= right - walk.r, "所选宽度未穿过开口")
            outward = (b[1] > a[1]) == (front["side"] == "north")
            events.append(
                dict(
                    room=rid,
                    direction="exit" if outward else "enter",
                    centerM=[a[0], round(edge, 5)],
                    openingM=[left, right],
                    jambs=portal["jambs"] if portal else [],
                )
            )
    require(
        [(e["room"], e["direction"]) for e in events]
        == [(rooms[0], "exit"), (rooms[1], "enter")],
        "未按起点出室、终点入室的顺序穿过前缘",
    )
    return events
