"""ArtLayout-1. Preserve D's selected WIR-C2 build, local ENU m, HFOV deg, opaque px."""

from copy import deepcopy

import numpy as np

from . import access, components, layout_followup, sight, use_routes
from .common import canonical, digest, require, vector

VERSION = "ArtLayout-1"


def bind(initial, selection, checkpoint, protected):
    """Accept only the paired outputs from the last layout_followup.follow call."""
    c, asset = initial[:2]
    require(
        isinstance(selection, dict) and isinstance(checkpoint, dict),
        "布局选稿与实建检查点须成对提供",
    )
    state = checkpoint.get("measurement")
    require(
        isinstance(state, dict)
        and asset.id == checkpoint.get("assetHash") == state.get("assetHash")
        and digest(canonical(c.cells))
        == selection.get("cellsHash")
        == checkpoint.get("cellsHash"),
        "布局选稿、实建检查点或网格已过期",
    )
    target = selection.get("target")
    paths = checkpoint.get("paths")
    groups = checkpoint.get("groups")
    require(
        isinstance(target, str)
        and isinstance(paths, list)
        and isinstance(groups, list)
        and all(isinstance(p, str) and p in c.index.nodes for p in paths)
        and target in paths
        and target in groups
        and paths == selection.get("paths")
        and target.rpartition("/")[0] == checkpoint.get("room")
        and state.get("widthM") == selection.get("widthM") == 0.6
        and isinstance(state.get("neighbors"), dict)
        and isinstance(state.get("stationsM"), dict),
        "布局重点或站位范围不匹配",
    )
    prior = state.get("useRoutes")
    route = selection.get("route", {})
    require(
        isinstance(route, dict) and route.get("status") == "reached",
        "布局重点没有已证实的活动站位",
    )
    if prior is not None:
        require(
            isinstance(prior, dict)
            and isinstance(prior.get("routes"), dict)
            and set(prior["routes"]) == set(paths)
            and isinstance(prior.get("surface"), str)
            and prior.get("widthM") == state["widthM"]
            and isinstance(prior.get("components"), list)
            and all(
                isinstance(g, list) and all(p in paths for p in g)
                for g in prior["components"]
            )
            and all(
                isinstance(v, dict) and v.get("surface") == p + "/" + prior["surface"]
                for p, v in prior["routes"].items()
            ),
            "原活动使用面不完整",
        )
        use = prior["routes"][target]
        require(
            use.get("status") == "reached" and use["surface"] == route.get("surface"),
            "布局实建未证实原使用面",
        )
        station, leaf = use.get("standingM"), use["surface"]
    else:
        require(
            "useRoutes" not in selection and "surface" not in route,
            "布局使用面证明缺失",
        )
        station, leaf = state["stationsM"].get(target), None
    require(
        vector(station, 2) and station == route.get("standingM"),
        "活动站位与布局选稿不符",
    )
    views = selection.get("views")
    require(
        isinstance(views, dict) and isinstance(views.get("camerasMdeg"), dict),
        "缺少布局机位",
    )
    poses = views["camerasMdeg"]
    use_pose = poses.get("use")
    entry = sight.entry_cameras(c.size[1])["passage"]
    require(
        canonical(poses.get("entry")) == canonical(entry)
        and isinstance(use_pose, (list, tuple))
        and len(use_pose) == 3
        and use_pose[0] == [*station, 1.76]
        and vector(use_pose[1])
        and use_pose[2] == 90,
        "原布局机位与活动站位不符",
    )
    pair = state.get("basePair", {})
    require(
        isinstance(pair, dict)
        and isinstance(pair.get("groups", []), list)
        and pair == selection.get("basePair", {}),
        "布局测量对象对不符",
    )
    required = [selection["changedGroup"]] if "changedGroup" in selection else paths
    require(all(p in groups for p in required), "检查点丢失已选布局的保护组")
    if "basePair" in state:
        ends = pair.get("groups", [])
        require(
            prior
            and len(ends) == 2
            and ends[0] == target
            and ends[1] in paths
            and ends[1] != target
            and pair.get("surfaces") == [prior["routes"][p]["surface"] for p in ends]
            and isinstance(state.get("comparison"), dict)
            and isinstance(selection.get("comparison"), dict)
            and state["comparison"].get("metric")
            and state["comparison"]["metric"] == selection["comparison"].get("metric"),
            "布局对象对的重点、使用面或指标已变化",
        )
    roots = [*protected, *groups, *pair.get("groups", [])]
    require(
        all(isinstance(p, str) and p and c.index.members(p) for p in roots),
        "受保护路径未绑定实物",
    )
    room = next(
        (r for r in c.subdivision["level1"] if r["id"] == checkpoint["room"]), None
    )
    require(room and "entrySlots" not in room, "布局目标室无法同机位核验")
    return dict(
        version=VERSION,
        target=target,
        surface=leaf,
        stationM=station,
        protected=sorted(set(roots)),
        widthM=state["widthM"],
        camerasMdeg=deepcopy(
            dict(entry=entry, room=sight.room_camera(room), use=use_pose)
        ),
    )


def check_position(c, boxes, state, contract):
    """A nearby stand cannot substitute for the exact D-approved point."""
    room = contract["target"].rpartition("/")[0]
    space = use_routes.space_for(c, boxes)
    if contract["surface"]:
        walk = use_routes.room_walk(c, space, boxes, room)
    else:
        walk = access.entrance_walk(c, space, boxes, state["widthM"])
    xy = contract["stationM"]
    require(walk.destination([*xy, *xy]) is not None, "布局原活动站位不可达")
    if contract["surface"]:
        box = boxes[contract["surface"]]
        center = [(a + b) / 2 for a, b in zip(box[:3], box[3:])]
    else:
        l, b, r, t = access.groups_in(boxes, access.fronts(c))[contract["target"]]
        center = [(l + r) / 2, (b + t) / 2, 1.02]
    require(
        np.allclose(center, contract["camerasMdeg"]["use"][1], atol=1e-4, rtol=0),
        "原活动机位未对准已选实物",
    )


def measure(run, task, initial, built, checkpoint, contract, step):
    """Rebind the protected leaves, then observe D's cameras independently of C."""
    c, asset, slots = built[:3]
    state = checkpoint["measurement"]
    fresh = layout_followup.protect(checkpoint, initial, built)
    if "basePair" in state:
        require(
            fresh.get("basePair") == state["basePair"]
            and fresh.get("comparison", {}).get("improved") is True,
            "未复验 D 的同对布局收益",
        )
    if built is initial:
        require(
            all(state.get(k) == fresh.get(k) for k in ("stationsM", "neighbors")),
            "原站位证明与网格复测不符",
        )
        if "useRoutes" in state:
            old = state["useRoutes"]["routes"]
            new = fresh["useRoutes"]["routes"]
            require(
                all(
                    all(
                        row.get(k) == new[p].get(k)
                        for k in ("status", "surface", "standingM", "boxM", "front")
                    )
                    for p, row in old.items()
                ),
                "原活动测量与实物不符",
            )
    boxes = access.geometry(c, asset)
    check_position(c, boxes, state, contract)
    locked = {
        c.index.paths[i]: [c.cells[i], boxes[c.index.paths[i]]]
        for p in contract["protected"]
        for i in c.index.members(p)
    }
    pieces = sight.partition(c, asset, slots, contract["target"], individual=True)
    views, images = observe(pieces, contract, run.check)
    if hasattr(run, "capture"):
        run.capture(f"art-{task.id}-layout-{step}", images)
    return dict(
        assetHash=asset.id,
        protectedHash=digest(canonical(locked)),
        leafCount=len(locked),
        widthPx=sight.WIDTH,
        views=views,
        measurementHash=digest(canonical(fresh)),
        comparison=fresh.get("comparison"),
    )


def observe(pieces, contract, check):
    target, leaf = contract["target"], contract["surface"]
    ids = [
        i for i, (p, _, _) in enumerate(pieces, 1) if components.within(p["id"], target)
    ]
    index = {p["id"]: i for i, (p, _, _) in enumerate(pieces, 1)}
    require(ids and (not leaf or leaf in index), "布局重点未绑定实物")
    views, images = {}, {}
    for key, (eye, aim, hfov) in contract["camerasMdeg"].items():
        check()
        rgb, hits = sight.raster(pieces, eye, aim, sight.WIDTH, hfov)
        images[key] = sight.png(rgb)
        views[key] = dict(
            groupPx=int(np.isin(hits, ids).sum()),
            surfacePx=int((hits == index[leaf]).sum()) if leaf else None,
            imageHash=digest(images[key]),
        )
    return views, images


def preserve(before, after):
    require(before["protectedHash"] == after["protectedHash"], "受保护叶件发生变化")
    for key, row in before["views"].items():
        now = after["views"][key]
        for metric in ("groupPx", "surfacePx"):
            if key == "use" or row[metric]:
                require(
                    row[metric] is None or (row[metric] and now[metric]),
                    f"布局重点缺少原机位可见依据 {key} {metric}",
                )
