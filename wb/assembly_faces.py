"""Assembly-2 contacts. Visitor-local X right, Y toward wall, Z up, metres."""

from .common import number, require

# Outward axis and sign, followed by the two positive tangent axes.
AXES = {
    "top": (2, 1, 0, 1),
    "bottom": (2, -1, 0, 1),
    "front": (1, -1, 0, 2),
    "back": (1, 1, 0, 2),
    "left": (0, -1, 1, 2),
    "right": (0, 1, 1, 2),
}


def turn(wall, x, y):
    return {"north": (x, y), "south": (-x, -y), "west": (-y, x), "east": (y, -x)}[wall]


def local_point(point, origin, wall):
    """Invert turn and translation, both expressed in the building frame."""
    u, v = turn(wall, point[0] - origin[0], point[1] - origin[1])
    if wall in ("west", "east"):
        u, v = -u, -v
    return u, v, point[2] - origin[2]


def local_cell(cell, site, floor):
    wall = site["wall"]
    center = local_point(cell, [*site["centerM"][:2], floor], wall)
    w, d, h = cell[3:6]
    if wall in ("west", "east"):
        w, d = d, w
    return *center, w, d, h


def normal(wall, face):
    axis, sign, _, _ = AXES[face]
    n = [0, 0, 0]
    n[axis] = sign
    return [*turn(wall, *n[:2]), n[2]]


def check_contact(part, base, face="top"):
    require(isinstance(face, str) and face in AXES, "无效的装配面")
    k, sign, a, b = AXES[face]
    gap = sign * (part[k] - base[k]) - (part[k + 3] + base[k + 3]) / 2
    require(
        abs(gap) <= 3e-6
        and all(abs(part[j] - base[j]) <= base[j + 3] / 2 + 3e-6 for j in (a, b)),
        "部件中心须在所选面内并贴合",
    )
    lengths = [
        min(part[j] + part[j + 3] / 2, base[j] + base[j + 3] / 2)
        - max(part[j] - part[j + 3] / 2, base[j] - base[j + 3] / 2)
        for j in (a, b)
    ]
    require(min(lengths) > 0, "装配面无有效接触")
    return round(lengths[0] * lengths[1], 8)


def bounds(center, size):
    return [round(c + s * t / 2, 6) for t in (-1, 1) for c, s in zip(center, size)]


def resolve(parent, face, uv, size, limit, site):
    """Resolve only the submitted alignment. Ranges exclude sibling obstacles."""
    if site:
        require(site.get("available", True) is True, "观察位不可装配，请先选可用空区")
    require(isinstance(face, str) and face in AXES, "无效的装配面")
    require(parent or face == "top", "地面仅允许top")
    k, sign, a, b = AXES[face]
    base = parent["center"] if parent else [0, 0, 0]
    span = parent["size"] if parent else [*limit[:2], 0]
    center = list(base)
    plane = base[k] + sign * span[k] / 2
    center[k] = plane + sign * size[k] / 2
    ranges = []
    for j, ratio in zip((a, b), uv):
        slack = max(0, span[j] - size[j]) / 2
        center[j] = round(base[j] + ratio * slack, 6)
        ranges.append([round(base[j] + t * slack, 6) for t in (-1, 1)])
    edge = (limit[2] if sign > 0 else 0) if k == 2 else sign * limit[k] / 2
    info = dict(
        face=face,
        axes="XYZ"[a] + "XYZ"[b],
        centerRangesM=ranges,
        maxThicknessM=round(sign * (edge - plane), 6),
        localBoundsM=bounds(center, size),
    )
    if site and "wall" in site and "centerM" in site:
        wall = site["wall"]
        origin = site["centerM"]
        require(
            isinstance(origin, (list, tuple))
            and len(origin) in (2, 3)
            and all(number(v) for v in origin),
            "装配原点须为楼内 XY 或支承面 XYZ 米制坐标",
        )
        # Legacy room sites specify XY on the ground slab. A selected portable
        # rectangle already carries the absolute top elevation in building ENU.
        floor = origin[2] if len(origin) == 3 else 0.16
        x, y = turn(wall, *center[:2])
        w, d = turn(wall, *size[:2])
        info.update(
            normalBuilding=normal(wall, face),
            buildingBoundsM=bounds(
                [x + origin[0], y + origin[1], center[2] + floor],
                [abs(w), abs(d), size[2]],
            ),
        )
    return center, info


def world_evidence(value):
    """Measure packed mesh vertices after final WIR parent transforms, including edits."""
    import numpy as np

    from .scene import world

    transforms = None
    for obj in value.data["objects"]:
        recipe = (obj.get("geometry") or {}).get("architecture") or {}
        for room in (recipe.get("subdivision") or {}).get("level1", []):
            for idx, kit in enumerate(room.get("assemblies", []), 1):
                if transforms is None:
                    transforms = world(value.data)
                m = transforms[obj["id"]]
                to_normal = np.linalg.inv(m[:3, :3]).T
                mesh = value.assets[obj["assetRef"]].mesh
                xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
                indices = np.asarray(mesh["indices"])
                path = room["id"] + f"/assembly{idx}"
                parts = []
                for i, row in enumerate(kit["parts"], 1):
                    key = path + f"/module{i}"
                    start, count = mesh["components"]["spans"][key]
                    points = (
                        xyz[indices[start : start + count]] @ m[:3, :3].T + m[:3, 3]
                    )
                    face = row[7] if len(row) == 10 else "top"
                    n = to_normal @ normal(kit["site"]["wall"], face)
                    parts.append(
                        dict(
                            id=i,
                            parent=row[1],
                            face=face,
                            normalWorld=(n / np.linalg.norm(n)).round(7).tolist(),
                            worldBoundsM=np.r_[points.min(0), points.max(0)]
                            .round(6)
                            .tolist(),
                        )
                    )
                yield dict(
                    version=kit["version"],
                    objectId=obj["id"],
                    assetHash=obj["assetRef"],
                    path=path,
                    axes="ENU",
                    units="m",
                    parts=parts,
                )


def travel(boxes, root, limit, tangent):
    """One-axis endpoint intervals in u or v, holding all other branches fixed.

    A mounted subtree translates rigidly. Internal conflicts are unchanged and
    remain in overlapsM. This is neither motion planning nor a placement search.
    """
    k = AXES[root["face"]][2 + tangent]
    lo, hi = root["centerRangesM"][tangent]
    if hi - lo < 1e-6:
        return []
    initial = root["center"][k]
    low, high = lo - initial, hi - initial
    moving = {root["id"]}
    for box in boxes:
        if box["parent"] in moving:
            moving.add(box["id"])
    boundary = [-limit[0] / 2, -limit[1] / 2, 0, limit[0] / 2, limit[1] / 2, limit[2]]
    forbidden = []
    for box in boxes:
        if box["id"] not in moving:
            continue
        b = box["localBoundsM"]
        for j in range(3):
            if j != k and (
                b[j] < boundary[j] - 1e-6 or b[j + 3] > boundary[j + 3] + 1e-6
            ):
                return []
        low = max(low, boundary[k] - b[k])
        high = min(high, boundary[k + 3] - b[k + 3])
        for fixed in boxes:
            if fixed["id"] in moving:
                continue
            f = fixed["localBoundsM"]
            if all(
                min(b[j + 3], f[j + 3]) - max(b[j], f[j]) > 1e-6
                for j in range(3)
                if j != k
            ):
                forbidden.append((f[k] - b[k + 3], f[k + 3] - b[k]))
    result = []

    def record(a, b):
        if a <= b + 1e-9:
            result.append(
                [round(2 * (initial + t - lo) / (hi - lo) - 1, 6) for t in (a, b)]
            )

    for a, b in sorted(forbidden):
        if b <= low:
            continue
        if a >= high:
            break
        record(low, a)
        low = max(low, b)
    record(low, high)
    return result


def clearance(boxes, overlaps, outside, limit):
    """Report only relevant branches, including movable ancestors."""
    affected = {row[0] for row in outside}
    for a, b, *_ in overlaps:
        affected.update((a, b))
    for box in reversed(boxes):
        if box["id"] in affected:
            affected.add(box["parent"])
    return [
        dict(id=b["id"], u=travel(boxes, b, limit, 0), v=travel(boxes, b, limit, 1))
        for b in boxes
        if b["id"] in affected
    ]
