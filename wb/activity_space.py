"""ActivitySpace-1. Read-only first-floor boundaries. Local ENU metres, WIR-C2."""

from collections import defaultdict

import numpy as np

from . import activity, components, sight
from .common import require
from .projection import raster

VERSION = "ActivitySpace-1"


def cross_passage(rows):
    """Design gap between opposing room fronts. Not a measured walkable path."""
    north = [r for r in rows if not r.get("northDoor")]
    south = [r for r in rows if r.get("northDoor")]
    if not north or not south:
        return None
    y0 = max(r["boundsM"][3] for r in south)
    y1 = min(r["boundsM"][1] for r in north)
    return dict(
        yM=[y0, y1],
        gapM=round(y1 - y0, 5),
        south=[r["id"] for r in south],
        north=[r["id"] for r in north],
    )


def face_counts(pieces, pose, width):
    """Visible sides of axis-aligned contact triangles, using the renderer's backface culling."""
    eye, aim, hfov = pose
    labels = ("west", "east", "south", "north", "down", "up", "other")
    layers = []
    selected = {}
    for obj, triangles, colors in pieces:
        if "surfacePaths" not in obj.get("roles", ()):
            layers.append((obj, triangles, colors))
            continue
        span = np.ptp(triangles, axis=1)
        sides = np.full(len(triangles), 6)
        for axis in range(3):
            planar = span[:, axis] <= 1e-6
            sides[planar] = axis * 2 + (triangles[planar, 0, axis] < eye[axis])
        for index in np.unique(sides):
            mask = sides == index
            layers.append((obj, triangles[mask], colors[mask]))
            selected[len(layers)] = labels[index]
    require(selected, "视角没有绑定使用面")
    _, ids = raster(layers, eye, aim, width, hfov)
    hits = np.bincount(ids.ravel(), minlength=len(layers) + 1)
    result = dict.fromkeys(labels, 0)
    for i, label in selected.items():
        result[label] += int(hits[i])
    return result


def snapshot(c, asset, focus, *, slots=None):
    """Rebind the selected leaves. Reject stale IDs before deriving a shared record."""
    physical = (
        activity.refresh((c, asset), focus)["physical"] if focus is not None else None
    )
    rows = [r for r in c.subdivision["level1"] if "entrySlots" not in r]
    spans = components.binding(c, asset.mesh)["spans"]
    xyz = np.asarray(asset.mesh["positions"]).reshape(-1, 3)
    indices = np.asarray(asset.mesh["indices"])

    def bounds(path):
        start, count = spans[path]
        points = xyz[indices[start : start + count]]
        return np.round([*points.min(0), *points.max(0)], 5).tolist()

    portals, fronts = openings(c, rows, bounds)
    if physical is None:
        require(slots is None, "无目标不能测使用面视角")
        return dict(
            version=VERSION,
            assetHash=asset.id,
            localENU="m",
            measuredPortals=portals,
            plannedFronts=fronts,
        )
    return focused(c, asset, slots, focus, physical, bounds, rows, portals, fronts)


def openings(c, rows, bounds):
    """Use identical jamb and opening rules for mesh and cell measurements."""
    rooms = {r["id"] + "/fittings": r for r in rows}
    frames = defaultdict(list)
    fallback = defaultdict(list)
    for path, cell in zip(c.index.paths, c.cells):
        if cell[1] not in ("doorcase", "jamb"):
            continue
        group = path.rpartition("/")[0]
        if group not in rooms and not group.startswith(
            "structure/facade/south/level1/"
        ):
            continue
        if cell[1] == "jamb" and c.index.nodes[group].get("kind") != "door":
            continue
        x, y, z, u, v, w = bounds(path)
        if w - z > max(u - x, v - y):
            source = frames if cell[1] == "doorcase" else fallback
            source[group].append((x, u, y, v, path))
    for owner, legs in fallback.items():
        frames.setdefault(owner, legs)
    portals = []
    for group, legs in sorted(frames.items()):
        if len(legs) != 2:
            continue
        left, right = sorted(legs)
        if min(left[3], right[3]) <= max(left[2], right[2]) or left[1] >= right[0]:
            continue
        portals.append(
            dict(
                owner=rooms[group]["id"] if group in rooms else group,
                jambs=[left[4], right[4]],
                xM=[left[1], right[0]],
                yM=[max(left[2], right[2]), min(left[3], right[3])],
                gapM=round(right[0] - left[1], 5),
            )
        )
    fronts = []
    for room in rows:
        x, y, u, v = room["boundsM"]
        reverse = bool(room.get("northDoor"))
        fronts.append(
            dict(
                room=room["id"],
                opening=room.get("opening", "door"),
                xM=[x, u],
                yM=v if reverse else y,
                side="north" if reverse else "south",
            )
        )
    return portals, fronts


def focused(c, asset, slots, focus, physical, bounds, rows, portals, fronts):
    surfaces = {path: bounds(path) for path in physical["surfacePaths"]}
    require(surfaces, "使用面构件缺失")
    views = {}
    if slots is not None:
        pieces = sight.partition(
            c, asset, slots, physical["path"], core=activity.masks(focus)
        )
        poses = sight.cameras(c.size[1])
        views = dict(
            camerasMdeg=poses,
            widthPx=sight.WIDTH,
            surfaceSidePx={
                name: face_counts(pieces, pose, sight.WIDTH)
                for name, pose in poses.items()
            },
        )
    return dict(
        **views,
        version=VERSION,
        assetHash=asset.id,
        localENU="m",
        level=1,
        measuredPortals=portals,
        plannedFronts=fronts,
        plannedCrossPassage=cross_passage(rows),
        target=physical["path"],
        surfaceBoxesM=surfaces,
        standingStrips=physical["standingStrips"],
        routeVerified=False,
    )
