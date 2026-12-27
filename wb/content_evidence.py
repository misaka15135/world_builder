"""ContentTrial-1. Bound tabletop observations. WIR-C2 local ENU m, FOV degrees."""

from collections import Counter

import numpy as np

from . import (
    access,
    assembly_faces,
    components,
    portable,
    responsibility,
    sight,
    use_routes,
)
from .common import canonical, digest, require

VERSION = "ContentTrial-1"


def contacts(boxes, point):
    """List solids actually touching the top, not all contents of the same room."""
    base = boxes[point]
    return [
        path
        for path, box in boxes.items()
        if path != point
        and abs(box[2] - base[5]) < 2e-5
        and all(
            min(box[i + 3], base[i + 3]) > max(box[i], base[i]) + 1e-5 for i in (0, 1)
        )
    ]


def inventory(c):
    boxes = use_routes.construction(c)
    frames = access.fronts(c)
    screen = use_routes.survey(c, boxes)
    rooms = {r["id"]: r for r in c.subdivision["level1"]}
    points = {}
    for path, b in boxes.items():
        if not responsibility.horizontal(b, path, frames):
            continue
        parent = path.rpartition("/")[0]
        room = rooms[parent.rpartition("/")[0]]
        if any(k in room for k in ("entrySlots", "portableKit", "shelfStock")):
            continue
        on = contacts(boxes, path)
        children = Counter(c.index.nodes[p]["kind"] for p in on)
        sites = portable.rects(boxes, path, frames[parent])
        points[path] = dict(
            room=room["name"],
            front=frames[parent],
            reachedGroup=screen["neighbors"].get(parent, False),
            touch=dict(children),
            free=len(sites),
            boxM=b,
        )
    return points


def route(c, boxes, point):
    group, _, leaf = point.rpartition("/")
    room = next(
        r for r in c.subdivision["level1"] if r["id"] == group.rpartition("/")[0]
    )
    return use_routes.examine(c, boxes, room, [group], leaf)["routes"][group]


def edge_routes(c, boxes, point):
    """Supplement the physical front with separately measured sides of the SAME leaf."""
    group = point.rpartition("/")[0]
    face = access.fronts(c)[group]
    room = group.rpartition("/")[0]
    space = use_routes.space_for(c, boxes)
    walk = use_routes.room_walk(c, space, boxes, room)
    result = {}
    for side in portable.WALL:
        if side == face:
            continue
        band = access.standing(access.rect(boxes[point]), side, walk.r)
        trace = walk.trace(band)
        trace.update(surface=point, boxM=boxes[point], front=face, observedFrom=side)
        if trace["status"] == "reached":
            crossing = access.crossings(trace["pathM"], space["plannedFronts"], None)
            if room in crossing:
                trace["crossingM"] = crossing[room]
            else:
                trace.update(status="unverified", reason="未经过目标室前缘")
        result[side] = trace
    return result


def cameras(boxes, face, site, trace):
    x, y, z = site["centerM"]
    w, d, h = site["limitM"]
    aim = [x, y, z + min(0.12, h / 2)]
    shots = dict(station=[[*trace["standingM"], 1.62], aim, 86])
    dist = max(0.52, w * 1.12, d * 1.5)
    for name, u, rise in (
        ("front", 0, 0.24),
        ("left", -0.64, 0.40),
        ("right", 0.64, 0.40),
        ("high", 0, 0.78),
    ):
        dx, dy = assembly_faces.turn(portable.WALL[face], u * dist, -dist)
        eye = [x + dx, y + dy, aim[2] + rise * dist]
        if not any(
            all(b[i] < eye[i] < b[i + 3] for i in range(3)) for b in boxes.values()
        ):
            shots[name] = [eye, aim, 61]
    return shots


def frames(built, point, shots, paths):
    """Full scene occlusion with per-leaf triangle masks, no inserted labels."""
    views, images, _ = project(built, point, shots, paths)
    return views, images


def project(built, point, shots, paths, *, samples=None):
    """Same raster as frames. IDs are -1 elsewhere, 0 on support, 1..N on paths."""
    group = point.rpartition("/")[0]
    lookup = {path: i for i, path in enumerate([point, *paths], 1)}
    require(
        len(lookup) == len(paths) + 1
        and all(components.within(p, group) for p in paths),
        "逐件编号重复或跨承载组",
    )
    parts = sight.partition(*built[:3], group, individual=True)
    labels = np.array([0] + [lookup.get(part["id"], 0) for part, _, _ in parts])
    if samples is not None:
        sources = [None] + [p["id"] for p, _, _ in parts]
        selected = {row[0]["id"]: row for row in parts if row[0]["id"] in lookup}
    require(set(lookup.values()) <= set(labels), "缺少承载面或内容的逐件网格")
    views = {}
    images = {}
    masks = {}
    for name, (eye, aim, hfov) in shots.items():
        rgb, ids = sight.raster(parts, eye, aim, sight.WIDTH, hfov)
        visible = labels[ids]
        pixels = np.bincount(visible.ravel(), minlength=len(lookup) + 1)[1:].tolist()
        masks[name] = visible - 1
        if samples is not None:
            # Keep the unlabelled surface under a reported point, including neighbours.
            samples[name] = (rgb, ids, sources, selected)
        images[name] = sight.png(rgb)
        views[name] = dict(
            supportPx=pixels[0],
            partPx=pixels[1:],
            cameraMdeg=[eye, aim, hfov],
            widthPx=sight.WIDTH,
            hash=digest(images[name]),
        )
    return views, images, masks


def measure(built, point, kit=None, *, edge=None):
    c, asset = built[:2]
    boxes = access.geometry(c, asset)
    checked = dict(
        assetHash=asset.id,
        cellsHash=digest(canonical(c.cells)),
        support=point,
        boxM=boxes[point],
        touch=contacts(boxes, point),
        route=route(c, boxes, point),
        neighbors=access.shared_state(built[:2], 0.6)["neighbors"],
    )
    if edge:
        checked["frontRoute"] = checked["route"]
        checked["route"] = edge_routes(c, boxes, point)[edge]
    require(checked["route"]["status"] == "reached", "未证实该承载面观察站位可达")
    if kit:
        place = kit["placements"][0]
        paths = kit["sourcePaths"]
        require(
            place["support"] == point and paths[0] in checked["touch"],
            "底件未接触所选表面",
        )
        checked.update(
            paths=paths, parts=measured_parts(built, kit, paths, place, boxes)
        )
    return checked


def measured_parts(built, kit, paths, place, boxes):
    c = built[0]
    colors = dict(zip(c.index.paths, [r[2] for r in c.cells]))
    dims = portable.measure(kit, place, paths, boxes, colors)
    profiles = portable.silhouettes(built, kit, paths, place)
    return [
        dict(
            id=i,
            parent=row[1],
            face=row[7],
            localM=shape,
            profile=profile,
            material=row[-1],
        )
        for i, (row, shape, profile) in enumerate(zip(kit["parts"], dims, profiles), 1)
    ]


def preserve(before, after):
    require(
        before["support"] == after["support"] and before["boxM"] == after["boxM"],
        "承载面已改变",
    )
    require(
        before["route"]["standingM"] == after["route"]["standingM"], "使用站位发生变化"
    )
    lost = [
        k for k, v in before["neighbors"].items() if v and not after["neighbors"].get(k)
    ]
    require(not lost, "损失原通道或邻组站位 " + str(lost[:4]))


def guard(state, built):
    """Reject downstream changes to retained solids or their proven views."""
    c = built[0]
    kit = state["kit"]
    support = state["proof"]["support"]
    group = support.rpartition("/")[0]
    require(c.size == state["built"][0].size, "后续方案改变外廓")
    require(
        not any(
            components.within(k, group)
            for k in components.difference(state["built"][0], c)
        ),
        "后续改动覆盖已保留内容或承载组",
    )
    fresh = measure(
        built, support, kit, edge=state["proof"]["route"].get("observedFrom")
    )
    preserve(state["proof"], fresh)
    views, _ = frames(built, support, state["shots"], kit["sourcePaths"])
    for name, view in views.items():
        prior = state["proof"]["views"][name]
        require(
            view["supportPx"] >= prior["supportPx"]
            and all(x >= y for x, y in zip(view["partPx"], prior["partPx"])),
            "后续布局遮住已核实内容",
        )
    return dict(fresh, views=views)
