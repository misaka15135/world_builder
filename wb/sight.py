"""Sight-1. First-person sampling on isolated WIR-C2 architecture in local ENU metres."""

from collections import Counter, defaultdict

import numpy as np

from . import components, furniture_brief
from .common import require
from .parametric.kit import surface
from .projection import raster, shade
from .urban.observer import png

VERSION = "Sight-1"
WIDTH = 420


def entry_cameras(depth):
    """ArrivalViews-1 camera positions, horizontal FOV in degrees."""
    y = -depth / 2 + 0.58
    return {
        "threshold": ([0, y - 1.90, 1.65], [0, y + 3, 1.53], 86),
        "passage": ([0, y + 0.74, 1.81], [0, y + 5, 1.55], 90),
        **{
            name: ([0, y + 0.94, 1.81], [side * 4.6, y + 3.8, 1.28], 86)
            for side, name in [(-1, "west"), (1, "east")]
        },
    }


def cameras(depth):
    y = -depth / 2 + 0.58
    return dict(
        entry_cameras(depth), verify=([0, y + 0.60, 1.65], [0, y + 5, 1.28], 94)
    )


def inventory(c):
    """Address actual groups by their stable paths, including supported processes."""
    groups = defaultdict(list)
    for unit in furniture_brief.units(c):
        if unit["level"] != 1 or unit["kit"] == "fittings":
            continue
        key = unit["path"]
        groups[key.rpartition("/")[0]].append(
            dict(
                path=key,
                name=c.index.nodes[key]["name"],
                centerM=[round(u, 3) for u in unit["centerM"]],
                **({"process": unit["mount"]} if "mount" in unit else {}),
            )
        )
    return [
        dict(
            id=r["id"],
            name=r["name"],
            boundsM=r["boundsM"],
            opening=r.get("opening", "door"),
            groups=groups[r["id"]],
        )
        for r in c.subdivision["level1"]
    ]


def partition(
    c, asset, slots, target, *, core=None, translations=None, individual=False
):
    """Use the same opaque triangles for viewing, attribution and a target-only mask."""
    require(not individual or core is None, "逐件投影不能与使用面分组混用")
    mesh = asset.mesh
    spans = components.binding(c, mesh)["spans"]
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    triangles = xyz[np.asarray(mesh["indices"]).reshape(-1, 3)]
    palette = np.array([surface(s)["baseColor"][:3] for s in slots])
    colors = np.repeat(
        [palette[p["slot"]] for p in mesh["parts"]],
        [p["count"] // 3 for p in mesh["parts"]],
        axis=0,
    )
    bins = defaultdict(list)
    subsets = {}
    if core is not None:
        for name in ("corePaths", "primaryPaths", "surfacePaths"):
            paths = core[name]
            require(
                paths
                and len(paths) == len(set(paths))
                and all(p in spans and components.within(p, target) for p in paths),
                "核心构件不属于目标实物",
            )
            subsets[name] = set(paths)
        require(subsets["primaryPaths"] <= subsets["corePaths"], "首要内容未绑定核心")
    tags = {}
    kinds = (
        {c.index.paths[i]: c.cells[i][1] for i in c.index.members(target)}
        if core
        else {}
    )
    for path, (start, count) in spans.items():
        # Indexing xyz by the triangle index array above made a private copy.
        if translations:
            for root, edit in translations.items():
                if components.within(path, root):
                    triangles[start // 3 : (start + count) // 3] += edit["moveM"]
                    break
        group = path.rpartition("/")[0]
        key = target if components.within(path, target) else group
        if core is not None and key == target:
            roles = tuple(k for k, v in subsets.items() if path in v)
            kind = kinds[path] if "corePaths" in roles else ""
            key = target + "/@" + kind + "/" + "+".join(roles)
            tags[key] = dict(target=target, roles=roles, kind=kind)
        if group.endswith("/fittings") or (individual and key == target):
            key = path
        bins[key].append(slice(start // 3, (start + count) // 3))
    require(
        target in bins
        or tags
        or (individual and any(components.within(k, target) for k in bins)),
        "复测目标缺少已绑定网格",
    )
    pieces = []
    for key, ranges in bins.items():
        tri = np.concatenate([triangles[r] for r in ranges])
        tint = np.concatenate([colors[r] for r in ranges])
        meta = {"id": key} if key not in tags else dict(id=key, **tags[key])
        pieces.append((meta, tri, shade(tri, tint)))
    return pieces


def measure(pieces, target, camera, width=WIDTH):
    eye, aim, hfov = camera
    selected = {
        i: p[0]["roles"]
        for i, p in enumerate(pieces, 1)
        if p[0].get("target") == target
    }
    source = [
        p
        for i, p in enumerate(pieces, 1)
        if p[0]["id"] == target or "corePaths" in selected.get(i, ())
    ]
    require(source, "需要实物组或核心构件")
    rgb, ids = raster(pieces, eye, aim, width, hfov)
    _, mask = raster(source, eye, aim, width, hfov)
    counts = np.bincount(ids[mask > 0], minlength=len(pieces) + 1)
    hits = Counter()
    extra = {}
    if selected:

        def pixels(role):
            return sum(int(counts[i]) for i, roles in selected.items() if role in roles)

        total = np.bincount(ids.ravel(), minlength=len(pieces) + 1)
        by_kind = Counter()
        for i, roles in selected.items():
            if "corePaths" in roles:
                by_kind[pieces[i - 1][0]["kind"]] += int(counts[i])
        extra = dict(
            corePx=dict(by_kind),
            groupPx=sum(int(total[i]) for i in selected),
            primaryPx=pixels("primaryPaths"),
            surfacePx=sum(
                int(total[i]) for i, r in selected.items() if "surfacePaths" in r
            ),
        )
    for i in np.flatnonzero(counts):
        if not i:
            continue
        key = pieces[i - 1][0]["id"]
        if i in selected:
            key = target if "corePaths" in selected[i] else target + "/other"
        hits[key] += int(counts[i])
    visible = hits.pop(target, 0)
    return dict(
        **extra,
        visiblePx=visible,
        projectedPx=int(np.count_nonzero(mask)),
        blockers=hits.most_common(3),
    ), png(rgb)


def observe(run, task, c, asset, slots, target, step, *, core=None):
    pieces = partition(c, asset, slots, target, core=core)
    poses = cameras(c.size[1])
    views, frames = {}, {}
    for name, pose in poses.items():
        run.check()
        views[name], frames[name] = measure(pieces, target, pose)
    run.log(
        "sight_observation",
        version=VERSION,
        task=task.id,
        step=step,
        assetHash=asset.id,
        target=target,
        localENU="m",
        widthPx=WIDTH,
        camerasMdeg=poses,
        componentMasks=core,
        views=views,
    )
    if hasattr(run, "capture"):
        run.capture(f"sight-{task.id}-{step}", frames)
    return views, frames


def room_camera(room):
    """Use the measured opening, independent of list order or room name."""
    a, b, d, e = room["boundsM"]
    x = (a + d) / 2
    door = e + 0.48 if room.get("northDoor") else b - 0.48
    return [x, door, 1.76], [x, (b + e) / 2, 1.13], 78


def room_probe(run, task, c, asset, slots, room, tool, *, suffix="probe"):
    """Measure packed component groups; optionally sample the door view."""
    keys = {u["path"] for u in room["groups"]}
    require(
        keys and tool in ("dimensions", "doorway"), "需要实建家具组与已授权观察工具"
    )
    meshes = partition(c, asset, slots, min(keys))
    bounds = []
    for obj, tri, _ in meshes:
        if obj["id"] in keys:
            xyz = tri.reshape(-1, 3)
            bounds.append(
                dict(
                    path=obj["id"],
                    minM=xyz.min(0).round(4).tolist(),
                    maxM=xyz.max(0).round(4).tolist(),
                )
            )
    require({b["path"] for b in bounds} == keys, "复验组网格不完整")
    observation = dict(tool=tool, id=room["id"], groups=bounds)
    frames = None
    if tool == "doorway":
        actual = next(r for r in c.subdivision["level1"] if r["id"] == room["id"])
        require("entrySlots" not in actual, "预留通道没有分室门口")
        pose = room_camera(actual)
        rgb, ids = raster(meshes, *pose[:2], WIDTH, pose[2])
        counts = np.bincount(ids.ravel(), minlength=len(meshes) + 1)
        pixels = {
            p[0]["id"]: int(counts[i])
            for i, p in enumerate(meshes, 1)
            if p[0]["id"] in keys
        }
        observation.update(cameraMdeg=pose, widthPx=WIDTH, visiblePx=pixels)
        frame = png(rgb)
        if hasattr(run, "capture"):
            run.capture(f"sight-{task.id}-{suffix}", dict(doorway=frame))
        if getattr(run.model, "vision", False):
            frames = [frame]
    run.log(
        "room_observation",
        version=VERSION,
        task=task.id,
        assetHash=asset.id,
        localENU="m",
        **observation,
    )
    return observation, frames
