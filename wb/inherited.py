"""Retained-1. Inscribed room block in local ENU metres, immutable exterior."""

import re

import manifold3d as mf
import numpy as np

from .common import require
from .geometry import Asset
from .scene import matrix, points, solids, world


def deck_space(solids_bounds):
    """Find a supported, covered, obstacle-free rectangle under an open frame."""
    from .interiors import can_partition

    best = None
    floor = min(lo[2] for lo, hi in solids_bounds)
    for low, high in solids_bounds:
        if (
            low[2] > floor + 1e-4
            or high[2] - low[2] > 0.65
            or min((high - low)[:2]) < 4.8
        ):
            continue
        roofs = [
            a[2]
            for a, b in solids_bounds
            if a[2] >= high[2] + 3.10
            and np.all(a[:2] <= low[:2] + 0.01)
            and np.all(b[:2] >= high[:2] - 0.01)
        ]
        if not roofs:
            continue
        z = high[2]
        top = min(min(roofs) - 0.01, z + 4.8)
        for height in sorted({3.10, top - z}):
            blocks = [
                (np.maximum(low[:2], a[:2]), np.minimum(high[:2], b[:2]))
                for a, b in solids_bounds
                if a[2] < z + height
                and b[2] > z + 1e-6
                and np.all(a[:2] < high[:2])
                and np.all(b[:2] > low[:2])
            ]
            if len(blocks) > 160:
                continue
            # Sweep pairs of obstacle edges and subtract their blocked Y intervals.
            for x0 in sorted({low[0], *(b[0] for a, b in blocks)}):
                for x1 in sorted({high[0], *(a[0] for a, b in blocks)}):
                    if x1 - x0 < 4.8:
                        continue
                    y0 = low[1]
                    cuts = sorted(
                        (a[1], b[1]) for a, b in blocks if a[0] < x1 and b[0] > x0
                    )
                    for y1, end in [*cuts, (high[1], high[1])]:
                        size = np.round([x1 - x0 - 0.08, y1 - y0 - 0.08, height], 6)
                        score = (size[0] * size[1], height)
                        if can_partition(size, 1) and (not best or score > best[0]):
                            best = (
                                score,
                                size,
                                np.array([(x0 + x1) / 2, (y0 + y1) / 2, z]),
                            )
                        y0 = max(y0, end)
    return best[1:] if best else None


def _solid_core(solid):
    """Inscribed axis-aligned volume, before reserving the retained skin."""
    lo, hi = np.reshape(solid.bounding_box(), (2, 3))
    span = hi - lo
    if min(span[:2]) < 4.28:
        return None
    if abs(solid.volume() - np.prod(span)) < 1e-7:
        return lo, hi
    # A drum or octagonal hall has a vertical wall. Roof cones, domes and
    # pitched roofs are not floor space. Use real facets, not a nominal radius.
    if span[2] < 0.5 or solid.num_vert() > 256:
        return None
    mesh = solid.to_mesh64()
    vertices = mesh.vert_properties[:, :3]
    if np.any((vertices[:, 2] > lo[2] + 1e-7) & (vertices[:, 2] < hi[2] - 1e-7)):
        return None
    faces = vertices[mesh.tri_verts]
    normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    walls = np.linalg.norm(normal[:, :2], axis=1) > 1e-9
    if not walls.any() or np.any(np.abs(normal[walls, 2]) > 1e-8):
        return None
    # Expand a centred rectangle at the measured aspect ratio to the first
    # wall contact. Then prove containment with a solid difference, so an
    # open court or an internal void cannot be mistaken for an enclosed hall.
    center = (hi + lo) * 0.5
    sides = normal[walls, :2]
    distance = (sides * (faces[walls, 0, :2] - center[:2])).sum(axis=1)
    half = span[:2] * 0.5
    half *= min(1.0, np.min(distance / (np.abs(sides) @ half)))
    if min(half) < 2.14:
        return None
    left = np.r_[center[:2] - half, lo[2]]
    right = np.r_[center[:2] + half, hi[2]]
    probe = mf.Manifold.cube(right - left - 0.02).translate(left + 0.01)
    outside = probe - solid
    if outside.status() == mf.Error.NoError and outside.is_empty():
        return left, right
    return None


def partition_levels(size, *, sheltered=False):
    """Use actual ceiling and stair dimensions. Feasible counts can have gaps."""
    from . import architecture, interiors

    if not interiors.can_partition(size, 1):
        return {}
    multiple = not sheltered and interiors.can_partition(size, 2)
    clear_depth = 2 * ((size[1] - 0.52) / 2 - 0.32)
    result = {}
    for roof, cap in architecture.roof_caps(size).items():
        levels = []
        for n in range(1, 17 if multiple else 2):
            pitch = (size[2] - cap) / n
            if pitch < 2.8:
                break
            if n == 1 or architecture.stair_geometry(clear_depth, pitch)[2] >= 0.20:
                levels.append(n)
        if levels:
            result[roof] = levels
    return result


def _usable_core(candidates, use, text):
    """Prefer a floor that can serve its purpose over a tall narrow shaft."""
    from . import interiors, occupancy

    # This is a preference between existing wings, never authority to choose
    # the number of floors. Keep a high core for an explicitly requested level.
    requested = max(
        (
            occupancy.count(n)
            for n in re.findall(
                r"([0-9一二两三四五六七八九十]+)\s*(?:层|楼|storeys?\b|floors?\b)",
                text,
                re.I,
            )
        ),
        default=0,
    )

    def rank(pair):
        size = np.round(pair[1] - pair[0] - [0.28, 0.28, 0.18], 6)
        levels = {n for row in partition_levels(size).values() for n in row}

        def area(n):
            a, b, d, e = interiors.space(size, "east", n)
            return (d - a) * (e - b) * n

        fits = use is None or (
            np.all(np.sort(size[:2]) >= sorted(use["minM"][:2]))
            and size[2] >= use["minM"][2] + 0.28
        )
        floors = (
            area(requested)
            if requested in levels
            else max((area(n) for n in levels), default=area(1))
        )
        return bool(levels), requested in levels, fits, floors, size[2]

    return max(candidates, key=rank)


def _block(data, obj, asset, scale, text="", use=None):
    from . import landmark_skin, static_building
    from .group_edit import source

    mesh = asset.mesh
    require(
        not mesh.keys() - {"positions", "indices", "normals", "parts", "uv0"},
        "特殊网格不能按实心建筑改造，已保留原建筑",
    )
    xyz = np.reshape(mesh["positions"], (-1, 3)) * scale
    room = None
    if data["settings"].get("generator") == "GameMap-1":
        from . import retrofit

        room = retrofit.map_room(data, obj, asset, scale, text, use)
        require(room and room["levels"], retrofit.limitation(room))
    parts = solids(mesh, xyz)
    core = (
        landmark_skin.measured_core(mesh, xyz)
        if static_building.landmark(data, obj)
        else None
    )
    if room:
        groups = [s.decompose() for s in parts]
        boxes = []
    elif core is not None:
        # Each remaining material group lies outside the structural block.
        # Keep the facade intact instead of decomposing thousands of fins.
        groups = [[s] for s in parts]
        boxes = [core]
    else:
        groups = [s.decompose() for s in parts]
        boxes = []
        for group in groups:
            for s in group:
                if (box := _solid_core(s)) is not None:
                    boxes.append(box)
    candidates = []
    for lo, hi in boxes:
        if lo[2] > xyz[:, 2].min() + 0.001:
            continue
        for a, b in sorted(boxes, key=lambda pair: pair[0][2]):
            if a[2] > hi[2] + 1e-7 or b[2] <= hi[2] or a[2] <= lo[2]:
                continue
            left, right = np.maximum(lo[:2], a[:2]), np.minimum(hi[:2], b[:2])
            if min(right - left) < 4.28:
                continue
            candidates.append((lo, hi))
            lo, hi = np.r_[left, lo[2]], np.r_[right, b[2]]
        candidates.append((lo, hi))
    candidates = [(a, b) for a, b in candidates if b[2] - a[2] >= 3.26]
    frame = None
    raised = False
    if not candidates and not room:
        form = source(data["settings"].get("parametric") or {}, obj, asset)
        wings = form["recipe"].get("wings", []) if form else []
        if any(len(w) == 7 and w[6] in ("vented", "stilt") for w in wings):
            candidates = raised_chambers(boxes)
            raised = bool(candidates)
        if not candidates and any(len(w) == 7 and w[6] == "frame" for w in wings):
            bounds = [
                np.reshape(s.bounding_box(), (2, 3)) for group in groups for s in group
            ]
            frame = deck_space(bounds)
    if not (candidates or room or core or frame) and static_building.building(
        obj, data["settings"].get("generator")
    ):
        from . import retrofit
        from .game_map import bespoke_rooms

        purpose = static_building.original_use(data, obj, asset) or obj["name"]
        if row := bespoke_rooms.measure(
            mesh, scale, purpose=purpose, text=text, use=use
        ):
            room = retrofit.inset(
                np.asarray(row["sizeM"]),
                np.asarray(row["originM"]),
                purpose,
                row["recommended"],
                text,
                row,
            )
    require(
        room or candidates or frame, "未找到足够大的实心主楼或有顶净区，已保留原建筑"
    )
    if room:
        size = np.asarray(room["coreM"])
        pivot = np.asarray(room["originM"])
    elif frame:
        size, pivot = frame
    else:
        lo, hi = _usable_core(candidates, use, text)
        size = np.round(hi - lo - [0.28, 0.28, 0.18], 6)
        pivot = (hi + lo) / 2
        pivot[2] = lo[2] + 0.04
    if not (room or frame or raised or core) and data["settings"].get("generator") in (
        "Urban-1",
        "Compose-1",
        "Habitat-1",
        "Showcase-1",
    ):
        from . import retrofit

        # The upright structural core is already proven by _solid_core. Do not
        # cut an arbitrary entrance in an old building with unknown frontage.
        choices = retrofit.levels(size)
        if choices and not static_building.landmark(data, obj):
            purpose = static_building.original_use(data, obj, asset) or obj["name"]
            preferred = max(
                1,
                round(
                    float(size[2])
                    / max(3.4, (use or {}).get("targetM", [0, 0, 3.6])[2])
                ),
            )
            room = retrofit.inset(size, pivot, purpose, preferred, text, {})
    base = round(float(lo[2] - xyz[:, 2].min()), 6) if raised else None
    return size, pivot, xyz, groups, room, core, frame, base


def survey(data, obj, asset, scale):
    """Measure using the same solid-selection rules without cutting any faces."""
    size, _, _, _, room, _, frame, _ = _block(data, obj, asset, scale)
    if room:
        return {k: room[k] for k in ("coreM", "levels", "recommended", "entrance")}
    options = partition_levels(size, sheltered=bool(frame))
    return dict(
        coreM=size.tolist(),
        levels=sorted({n for choices in options.values() for n in choices}),
    )


def carve(
    data, obj, asset, metric, text="", use=None, survey_faces=None, *, windows=()
):
    mesh = asset.mesh
    scale = np.linalg.norm(world(data)[obj["id"]][:3, :3], axis=0)
    size, pivot, xyz, groups, room, core, frame, base = _block(
        data, obj, asset, scale, text, use
    )
    metric["translationM"] = points(matrix(obj["transform"]), pivot / scale).tolist()
    origin = pivot - size * [0.5, 0.5, 0] - 0.01
    extent = size + 0.02
    end = origin + extent
    cutter = mf.Manifold.cube(extent).translate(origin)
    door = None
    if room and room["entrance"]:
        # A single connected void through all facade layers, including the
        # original solid door leaf. Keep the porch and existing steps below.
        x = pivot[0] + room["doorX"]
        width = room["doorWidthM"]
        depth = room["entranceDepthM"] + 0.03
        start = max(xyz[:, 1].min() - 0.01, origin[1] - depth)
        low = np.array([x - width / 2, start, pivot[2] - 0.01])
        high = np.array([x + width / 2, origin[1] + 0.05, pivot[2] + 2.41])
        door = mf.Manifold.cube(high - low).translate(low)
        room["doorM"] = [(low - pivot).tolist(), (high - pivot).tolist()]
        origin = np.minimum(origin, low)
        cutter = cutter + door
    colors = obj["geometry"].get("partColors", {})
    if windows:
        from .daylight import aperture

        cuts = [cutter]
        for window in windows:
            left, right = aperture(window)
            origin = np.minimum(origin, left + pivot)
            end = np.maximum(end, right + pivot)
            cuts.append(mf.Manifold.cube(right - left).translate(left + pivot))
        cutter = mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
    layers = []
    for i, (p, group) in enumerate(zip(mesh["parts"], groups)):
        color = colors.get(str(p["first"]), obj["materialSlots"][p["slot"]])
        triangles = []
        for s in group:
            # Mullions, eaves and other exterior pieces can number in the
            # thousands. Keep disjoint solids intact, with no CSG round trip.
            a, b, c, x, y, z = s.bounding_box()
            if survey_faces is not None and room:
                survey_faces.append(
                    (color, np.array([a, b, c]) - pivot, np.array([x, y, z]) - pivot)
                )
            exterior = (
                (core is not None and i > 0)
                or a >= end[0]
                or b >= end[1]
                or c >= end[2]
                or x <= origin[0]
                or y <= origin[1]
                or z <= origin[2]
            )
            hollow = s if frame or exterior else s - cutter
            require(hollow.status() == mf.Error.NoError, "原建筑开腔失败")
            if hollow.is_empty():
                continue
            m = hollow.to_mesh64()
            triangles.append(m.vert_properties[m.tri_verts, :3] - pivot)
        if not triangles:
            continue
        tri = np.concatenate(triangles)
        v = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        length = np.linalg.norm(v, axis=1)
        require(length.min() > 0, "开腔产生退化面")
        normals = np.repeat(v / length[:, None], 3, axis=0)
        layers.append(
            (
                f"outer/{i}_{p['name']}",
                tri.flatten().tolist(),
                normals.flatten().tolist(),
                list(range(len(normals))),
                color,
            )
        )
    return dict(
        version="Retained-1",
        source=asset.id,
        tool=asset.tool,
        coreM=size.tolist(),
        **(dict(infill=room, entrance=room["entrance"]) if room else {}),
        **(
            dict(uvProjection=dict(originM=pivot.tolist(), scale=scale.tolist()))
            if "uv0" in mesh
            else {}
        ),
        **(dict(raisedBaseM=base) if base is not None else {}),
        **(dict(sheltered=True) if frame else {}),
        materials=list(dict.fromkeys(g[-1] for g in layers)),
    ), layers


def raised_chambers(boxes):
    """A raised core needs a thin, supporting deck directly below its footprint."""
    return [
        (lo, hi)
        for lo, hi in boxes
        if hi[2] - lo[2] >= 3.26
        and any(
            0 < b[2] - a[2] <= 0.2 * (hi[2] - lo[2])
            and -0.0001 <= b[2] - lo[2] <= min(0.05, (b[2] - a[2]) * 0.12)
            and np.all(a[:2] <= lo[:2])
            and np.all(b[:2] >= hi[:2])
            for a, b in boxes
        )
    ]


def join(asset, slots, recipe, meta, layers):
    from .components import exterior

    mesh = {
        k: list(asset.mesh[k]) for k in ("positions", "normals", "indices", "parts")
    }
    slots = slots.copy()
    for name, verts, normals, indices, color in layers:
        if color not in slots:
            slots.append(color)
        mesh["parts"].append(
            dict(
                first=len(mesh["indices"]),
                count=len(indices),
                name=name,
                slot=slots.index(color),
            )
        )
        base = len(mesh["positions"]) // 3
        mesh["positions"].extend(verts)
        mesh["normals"].extend(normals)
        mesh["indices"].extend(base + j for j in indices)
    mesh["components"] = exterior(asset.mesh["components"], mesh)
    if (
        "uv0" in asset.mesh
        or "uvProjection" in meta
        or any(key in ("brick", "marble", "black_marble") for key in slots)
    ):
        from .composition.surfaces import project_uv

        mesh["uv0"] = project_uv(mesh)
        if projection := meta.get("uvProjection"):
            # Static shells use metre box projection in the source asset frame.
            # Restore that frame for retained faces after rebasing the interior.
            first = len(asset.mesh["positions"])
            scale = np.asarray(projection["scale"])
            coords = (
                np.reshape(mesh["positions"][first:], (-1, 3)) + projection["originM"]
            ) / scale
            normals = np.reshape(mesh["normals"][first:], (-1, 3)) * scale
            mesh["uv0"][first // 3 * 2 :] = project_uv(
                dict(positions=coords, normals=normals)
            )
    recipe["retained"] = meta
    return Asset(mesh, asset.tool, asset.parameters, asset.version), slots


def carry(obj, original, recipe, asset, slots):
    from copy import deepcopy

    from . import daylight
    from .architecture import split_layers

    meta = obj["geometry"]["architecture"].get("retained")
    if not meta:
        return asset, slots
    colors = {
        p["name"]: obj["materialSlots"][p["slot"]] for p in original.mesh["parts"]
    }
    meta = deepcopy(meta)
    result, colors = join(
        asset,
        slots,
        recipe,
        meta,
        [(*g, colors[g[0]]) for g in split_layers(original.mesh)["outer"]],
    )
    room = meta.get("infill", {})
    if windows := room.get("windowsM"):
        room["windowCheck"] = daylight.audit(result.mesh, colors, windows)
    return result, colors
