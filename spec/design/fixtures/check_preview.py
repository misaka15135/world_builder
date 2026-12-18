"""Regression checks for the two bundled Preview-1 examples, using only Python's standard library."""

import json
import math
from pathlib import Path


def check(condition, message):
    if not condition:
        raise ValueError(message)


def vector_difference(a, b):
    return tuple(x - y for x, y in zip(a, b, strict=True))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def hit_distance(origin, direction, a, b, c):
    """Nearest positive ray parameter for one two-sided triangle."""
    ab = vector_difference(b, a)
    ac = vector_difference(c, a)
    normal = cross(direction, ac)
    det = dot(ab, normal)
    if abs(det) < 1e-10:
        return math.inf
    offset = vector_difference(origin, a)
    u = dot(offset, normal) / det
    q = cross(offset, ab)
    v = dot(direction, q) / det
    distance = dot(ac, q) / det
    if u < 0 or v < 0 or u + v > 1 or distance <= 0:
        return math.inf
    return distance


def transform(matrix, point):
    return tuple(dot(matrix[i::4], (*point, 1)) for i in range(3))


def index_by(items, key):
    indexed = {item[key]: item for item in items}
    check(len(indexed) == len(items), f"Duplicate {key}")
    return indexed


def inspect(kind, diameter, distance, candidate_id, snapshot_id):
    path = Path(__file__).with_name(f"preview-{kind}.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    check(data["format"] == "Preview-1", "Unexpected format")
    check((data["projectId"], data["revision"]) == ("lab-demo", 1), "Invalid project")
    check((data["candidateId"], data["snapshotId"]) == (candidate_id, snapshot_id), "Invalid view")
    check(data["units"] == {"length": "m", "angle": "rad"}, "Invalid units")
    check(data["axes"] == dict(handedness="right", x="east", y="north", z="up"), "Invalid axes")
    meshes = index_by(data["meshes"], "meshId")
    materials = index_by(data["materials"], "materialId")
    objects = index_by(data["objects"], "objectId")
    check(len(objects) == 6 and sum(o["selectable"] for o in objects.values()) == 4, "Instance count")
    eye = data["camera"]["eye"]
    view = vector_difference(data["camera"]["target"], eye)
    ray = tuple(x / math.hypot(*view) for x in view)
    nearest = (math.inf, "")
    total = 0
    for name, obj in objects.items():
        matrix = obj["worldMatrix"]
        check(len(matrix) == 16 and all(map(math.isfinite, matrix)), f"{name}: invalid matrix")
        mesh = meshes[obj["meshId"]]
        pos, normals, indices = (mesh[k] for k in ("positions", "normals", "indices"))
        check(len(pos) == len(normals) and len(pos) % 3 == 0, f"{name}: vertex data")
        check(all(map(math.isfinite, pos + normals)), f"{name}: nonfinite vertex")
        for i in range(0, len(normals), 3):
            check(abs(math.hypot(*normals[i:i + 3]) - 1) < 0.001, f"{name}: normal length")
        vertices = [transform(matrix, pos[i:i + 3]) for i in range(0, len(pos), 3)]
        if name == "lamp_01":
            xs = [p[0] for p in vertices]
            check(abs(max(xs) - min(xs) - diameter) < 1e-5, "Unexpected lamp diameter")
            check(abs(min(p[2] for p in vertices) - 3.2) < 1e-5, "Unexpected lamp base")
        slots = obj["materialIds"]
        check(set(slots) <= materials.keys(), f"{name}: missing material")
        end = 0
        for part in sorted(mesh["parts"], key=lambda p: p["first"]):
            check(0 <= part["slot"] < len(slots), f"{name}: slot")
            check(part["first"] == end and part["count"] % 3 == 0, f"{name}: index partition")
            end += part["count"]
        check(end == len(indices), f"{name}: incomplete partition")
        check(all(type(i) is int and 0 <= i < len(vertices) for i in indices), f"{name}: index")
        for i in range(0, len(indices), 3):
            tri = (vertices[n] for n in indices[i:i + 3])
            nearest = min(nearest, (hit_distance(eye, ray, *tri), name))
            total += 1
    check(total == 2316, "Triangle count")
    check(nearest[1] == "lamp_01" and abs(nearest[0] - distance) < 0.001, "Center pick")
    print(f"{kind}   {total} triangles   {nearest[1]} at {nearest[0]:.3f} m   diameter {diameter:.2f} m")
    return objects, meshes, materials, data["camera"]


def main():
    old, meshes, materials, camera = inspect("formal", 0.68, 8.218, None, "s1")
    new, updated, other, camera2 = inspect("candidate", 0.88, 8.122, "c1", "s2")
    check(camera == camera2 and materials == other, "Unexpected camera or material edit")
    check(len(meshes) == 3 and updated == {**meshes, "ring40": updated["ring40"]}, "Shared mesh edit")
    check(new == {**old, "lamp_01": {**old["lamp_01"], "meshId": "ring40"}}, "Unexpected object edit")
    check(all(old[f"lamp_{i:02}"]["meshId"] == "ring30" for i in (1, 2, 3)), "Expected shared ring")
    print("PASS   only lamp_01 changed from ring30 to ring40")


if __name__ == "__main__":
    main()
