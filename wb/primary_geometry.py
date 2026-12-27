"""Primary-1. Replace one furniture envelope. WIR-C2 ENU m, rad. No design choices."""

from copy import deepcopy
from math import pi

import numpy as np
from shapely import union_all

from . import assetlib_scene as bridge
from . import components
from . import primary_carry as carry
from .common import digest, require
from .geometry import Asset
from .scene import Scene, points, table, world

VERSION = "Primary-4"
DECK = "@floor"
TOL = 1e-6


def floor_faces(value, host):
    """Coplanar finished boards. Close at most 4 mm finish joints, not floor openings."""
    require(table(value.data["objects"])[host]["kind"] == "floor", "仅适用于地面")
    groups = {}
    for rec, p in bridge._planes(value, host):
        groups.setdefault(rec["zM"], []).append(p)
    for z, polys in groups.items():
        area = union_all(polys)
        cover = area.buffer(0.002, join_style="mitre").buffer(
            -0.002, join_style="mitre"
        )
        if cover.is_empty:
            continue
        yield (
            dict(
                scene=bridge.stamp(value),
                host=host,
                path=DECK,
                assetRef=rec["assetRef"],
                patch=digest(area.normalize().wkb),
                zM=z,
                boundsXY_M=list(cover.bounds),
                areaM2=cover.area,
                holes=sum(
                    len(p.interiors)
                    for p in getattr(cover, "geoms", [cover])
                    if p.geom_type == "Polygon"
                ),
            ),
            cover,
        )


def _bounds(xyz):
    return np.array([xyz.min(axis=0), xyz.max(axis=0)])


def _dims(bounds):
    return (bounds[1] - bounds[0]).round(6).tolist()


def side_distances(value, row):
    """Four horizontal gaps in front of the middle 60% of an independent envelope."""
    if row["path"] is not None:
        return None
    low, high = np.asarray(row["boundsM"])
    a, b, c, d = row["site"]["boundsXY_M"]
    result = {}
    loc = world(value.data)
    blocks = []
    for o in value.data["objects"]:
        if (
            o["id"] == row["owner"]
            or not o.get("assetRef")
            or not o["kind"].startswith("item_")
        ):
            continue
        xyz = points(
            loc[o["id"]],
            np.reshape(value.assets[o["assetRef"]].mesh["positions"], (-1, 3)),
        )
        lo, hi = _bounds(xyz)
        if hi[2] > low[2] + 0.04 and lo[2] < high[2]:
            blocks.append((o["id"], lo, hi))
    for axis, sign, direction, edge in [
        (0, 1, "E", c),
        (1, 1, "N", d),
        (0, -1, "W", a),
        (1, -1, "S", b),
    ]:
        u = 1 - axis
        trim = (high[u] - low[u]) * 0.2
        origin = high[axis] if sign == 1 else low[axis]
        distances = [(max(0, sign * (edge - origin)), "floorEdge")]
        for key, lo, hi in blocks:
            if hi[u] <= low[u] + trim or lo[u] >= high[u] - trim:
                continue
            proj = sorted([sign * (p[axis] - origin) for p in (lo, hi)])
            if proj[1] > 0:
                distances.append((max(0, proj[0]), key))
        gap, block = min(distances)
        result[direction] = dict(gapM=float(round(gap, 4)), limit=block)
    return result


def subjects(value, owners, *, buildings=True, thin=False, targets=None):
    """Bind floor-standing instances or intact room units.

    Optional targets map owner → {room unit path: kit}. These are complete
    replacements, so do not split a specialist fixture at a horizontal trim.
    """
    objs = table(value.data["objects"])
    blocked = {o["parentId"] for o in objs.values()}
    blocked.update(
        h[k] for h in value.data["relations"] for k in ("hostId", "objectId")
    )
    locations = world(value.data)
    floors = [o for o in objs.values() if o["kind"] == "floor" and o["assetRef"]]
    result = {}
    if len(floors) != 1:
        return result

    def add(o, path, title, bounds, site, features):
        dims = _dims(bounds)
        if min(dims) < 0.04 and not (
            thin and path is None and min(dims[:2]) >= 0.04 and 0.001 <= dims[2] < 0.04
        ):
            return
        row = dict(
            owner=o["id"],
            path=path,
            name=title,
            boundsM=bounds.tolist(),
            sizeM=dims,
            sourceMesh=o["assetRef"],
            features=features,
            site=site,
        )
        if path and targets is None:
            carry.detect(mesh, xyz, row)
        result["m" + str(len(result) + 1)] = row

    deck = None
    for key in sorted(owners):
        selected = None if targets is None else targets.get(key, {})
        if selected is not None and not selected:
            continue
        if key not in objs or key in blocked:
            continue
        o = objs[key]
        if not o["kind"].startswith("item_") or not o["assetRef"] or o.get("anchors"):
            continue
        asset = value.assets[o["assetRef"]]
        mesh = asset.mesh
        xyz = points(locations[key], np.reshape(mesh["positions"], (-1, 3)))
        g = o["geometry"]
        if (
            selected is None
            and set(g) == {"type"}
            and asset.tool.startswith("compose.shape_")
            and value.data["settings"]["parametric"]["plan"]["environment"] == "indoor"
        ):
            if deck is None:
                deck = [r for r, _ in floor_faces(value, floors[0]["id"])]
            bounds = _bounds(xyz)
            site = next((r for r in deck if abs(bounds[0, 2] - r["zM"]) <= TOL), None)
            if site:
                add(
                    o,
                    None,
                    o["name"],
                    bounds,
                    site,
                    list(dict.fromkeys(p["name"] for p in mesh["parts"]))[:20],
                )
            continue
        if (
            not buildings
            or not g.get("architecture")
            or "components" not in mesh
            or g.get("partColors")
        ):
            continue
        tree = mesh["components"]
        components.validate(tree, len(mesh["indices"]))
        nodes = table(tree["nodes"])
        indices = np.array(mesh["indices"])
        slabs = {}
        levels = None if selected is None else {p.split("/")[0] for p in selected}
        finishes = {}
        if selected is not None:
            # Public bays can stand on a single raised finish. Never borrow a
            # neighbouring room's support or treat a tiled wet floor as one slab.
            for level in levels:
                for room in g["architecture"]["subdivision"].get(level, ()):
                    if not room.get("publicBay"):
                        continue
                    prefix = room["id"] + "/fittings/pavingStone"
                    if (
                        prefix + "1" in tree["spans"]
                        and prefix + "2" not in tree["spans"]
                    ):
                        finishes[room["id"]] = prefix + "1"
            # A finish already supplies its own verified support token. Avoid
            # hashing the whole building again for slabs we will never use.
            levels = {
                path.split("/")[0]
                for path in selected
                if path.rpartition("/")[0] not in finishes
            }
        for path, n in nodes.items():
            if levels is not None and n["parentId"] not in levels:
                continue
            if n["kind"] == "slab" and path in tree["spans"]:
                for site in bridge.surfaces(value, key, path):
                    slabs.setdefault(n["parentId"], []).append(site)
        for path, n in nodes.items():
            if selected is not None and selected.get(path) != n["kind"]:
                continue
            parent = nodes.get(n["parentId"], {})
            if (
                any(
                    rec["path"] == path
                    for rec in g["architecture"].get("libraryOmissions", [])
                )
                or parent.get("kind") != "room"
                or n["kind"] == "fittings"
                or path in tree["spans"]
            ):
                continue
            group = {
                p: r for p, r in tree["spans"].items() if components.within(p, path)
            }
            if not group:
                continue
            bounds = _bounds(
                xyz[np.concatenate([indices[i : i + j] for i, j in group.values()])]
            )
            floor = next(
                (
                    s
                    for s in slabs.get(parent["parentId"], [])
                    if abs(bounds[0, 2] - s["zM"]) <= TOL
                ),
                None,
            )
            if floor is None and parent["id"] in finishes:
                for site in bridge.surfaces(value, key, finishes[parent["id"]]):
                    a, b, d, e = site["boundsXY_M"]
                    if (
                        abs(bounds[0, 2] - site["zM"]) <= TOL
                        and bounds[0, 0] >= a - TOL
                        and bounds[1, 0] <= d + TOL
                        and bounds[0, 1] >= b - TOL
                        and bounds[1, 1] <= e + TOL
                    ):
                        floor = site
                        break
            if floor:
                add(
                    o,
                    path,
                    parent["name"] + " · " + n["name"],
                    bounds,
                    floor,
                    list(
                        dict.fromkeys(
                            nodes[p]["name"].rstrip("0123456789 ").strip()
                            for p in group
                        )
                    )[:24],
                )
    return result


def remove_unit(value, row, child, moves=None, chains=()):
    """Remove only complete indexed leaves, retaining every other material and semantic path."""
    key, path = row["owner"], row["path"]
    data = deepcopy(value.data)
    obj = table(data["objects"])[key]
    require(obj["assetRef"] == row["sourceMesh"], "建筑版本已变")
    old = value.assets[obj["assetRef"]]
    src = old.mesh
    tree = src["components"]
    nodes = table(tree["nodes"])
    require(
        path in nodes
        and nodes[nodes[path]["parentId"]]["kind"] == "room"
        and nodes[path]["kind"] != "fittings",
        "房间主体范围错误",
    )
    idx = np.asarray(src["indices"])
    moves = moves or {}
    keep = np.ones(len(idx), dtype=bool)
    spans = {}
    offset = 0
    for k, (i, n) in sorted(tree["spans"].items(), key=lambda item: item[1][0]):
        if components.within(k, path) and k not in moves:
            keep[i : i + n] = False
        else:
            spans[k] = [offset, n]
            offset += n
    require(0 < offset < len(idx), "空替换范围")
    used, new = np.unique(idx[keep], return_inverse=True)
    parts = []
    offset = 0
    for p in src["parts"]:
        n = int(keep[p["first"] : p["first"] + p["count"]].sum())
        if n:
            parts.append(dict(p, first=offset, count=n))
        offset += n
    tree = dict(
        tree,
        nodes=[
            n
            for k, n in nodes.items()
            if not components.within(k, path)
            or any(components.within(p, k) for p in moves)
        ],
        spans=spans,
    )
    components.validate(tree, len(new))
    mesh = dict(src, indices=new.tolist(), parts=parts, components=tree)
    for name, width in [("positions", 3), ("normals", 3), ("uv0", 2)]:
        if name in src:
            array = np.reshape(src[name], (-1, width))
            if moves and name == "positions":
                array = carry.translated(src, array.astype(float), moves)
            mesh[name] = array[used].ravel().tolist()
    asset = Asset(mesh, old.tool, deepcopy(old.parameters), old.version)
    obj["assetRef"] = asset.id
    omission = dict(path=path, instance=child, priorMesh=old.id)
    if row.get("floorPeers"):
        omission["floorPeers"] = row["floorPeers"]
    if moves:
        omission.update(retained=moves)
        if chains:
            omission.update(stacks=chains)
    ledger = obj["geometry"]["architecture"].setdefault("libraryOmissions", [])
    by_id = table(data["objects"])
    for prior in ledger:
        require(prior["path"] != path and prior["instance"] != child, "重复替换")
        linked = by_id[prior["instance"]]
        support = linked["geometry"]["external"]["support"]
        require(
            linked["parentId"] == key
            and support["host"] == key
            and support["assetRef"] == old.id
            and support["path"] in spans
            and not components.within(support["path"], path),
            "既有支承已变",
        )
        support["assetRef"] = asset.id
    ledger.append(omission)
    return Scene(data, {**value.assets, asset.id: asset})


def fit(size, actual, angle):
    require(
        type(angle) is int and angle in (0, 90, 180, 270),
        "水平转角须为 0、90、180 或 270",
    )
    goal = list(size)
    if angle % 180:
        goal[0], goal[1] = goal[1], goal[0]
    require(min(actual) > 0, "原件无实测厚度")
    scale = [g / a for g, a in zip(goal, actual, strict=True)]
    return dict(sizeM=goal, stretch=round(max(scale) / min(scale), 5), scale=scale)


def replace(
    catalog, value, row, revision, angle, child=None, *, offsets_m=None, stacks=()
):
    key = row["owner"]
    require(
        table(value.data["objects"])[key]["assetRef"] == row["sourceMesh"], "原件已变"
    )
    assembly = row["path"] is not None
    source = bridge.stamp(value)
    if assembly:
        require(child and child not in table(value.data["objects"]), "缺少独立构件地址")
    moves, chains = carry.offsets(
        value, row, {} if offsets_m is None else offsets_m, stacks
    )
    peers = row.get("floorPeers", [])
    require(not set(peers).intersection(moves), "不得重排同组落地件")
    preserved = dict(moves)
    preserved.update({k: [0, 0, 0] for k in peers})
    base = remove_unit(value, row, child, preserved, chains) if assembly else value
    if stacks and "tierM" in stacks[0]:
        recipe = table(base.data["objects"])[key]["geometry"]["architecture"]
        recipe["libraryOmissions"][-1]["layer"] = deepcopy(stacks[0])
    site = dict(row["site"], scene=bridge.stamp(base))
    if assembly:
        site["assetRef"] = table(base.data["objects"])[key]["assetRef"]
    center = np.mean(row["boundsM"], axis=0)[:2].tolist()
    proposed, receipt = bridge.trial(
        catalog,
        base,
        instance=revision["instance"],
        version=revision["version"],
        site=site,
        xy_m=center,
        yaw_rad=angle * pi / 180,
        clearances=bridge._protected(value, ()),
        target=None if assembly else key,
        object_id=child if assembly else None,
        replace_shape=not assembly,
    )
    require(
        np.allclose(receipt["worldBoundsM"], row["boundsM"], atol=TOL, rtol=0),
        "主体实际尺寸、落地位置或占地与原稿不符",
    )
    require(
        proposed.diff(value.data)
        == sorted(
            [
                key,
                child,
                *[
                    entry["instance"]
                    for entry in table(value.data["objects"])[key]["geometry"][
                        "architecture"
                    ].get("libraryOmissions", [])
                ],
            ]
            if assembly
            else [key]
        )
        and bridge.stamp(value) == source,
        "原型替换越界",
    )
    receipt.update(
        replaced=dict(
            owner=key, path=row["path"], mesh=row["sourceMesh"], sourceScene=source
        ),
        matchedBounds=True,
    )
    if peers:
        receipt["floorPeers"] = peers
    if moves:
        top = row["originalBoundsM"][1][2]
        obj = table(proposed.data["objects"])[key]
        mesh = proposed.assets[obj["assetRef"]].mesh
        xyz = points(world(proposed.data)[key], np.reshape(mesh["positions"], (-1, 3)))
        top = max(
            top, max(v[1, 2] for v in carry.bounds(mesh, xyz, row["path"]).values())
        )
        frame = deepcopy(row["originalBoundsM"])
        frame[1][2] = float(top)
        receipt.update(
            transfer=dict(
                groups=carry.brief(row)["groups"],
                paths=sorted(moves),
                offsetsM=offsets_m or {},
                stacks=list(stacks),
                support="verified",
                frameM=frame,
                originalBoundsM=row["originalBoundsM"],
            )
        )
    return proposed, receipt
