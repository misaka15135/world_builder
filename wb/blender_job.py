"""Trusted Blender entry point. No scripts, file names or commands from the model."""

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

job = json.loads(Path("job.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
mesh = dict(positions=[], normals=[], indices=[], parts=[])


def capture(name, slot, smooth=False):
    obj = bpy.context.object
    bpy.context.view_layer.update()
    data = obj.data
    data.calc_loop_triangles()
    start = len(mesh["indices"])
    rot = obj.matrix_world.to_3x3().inverted().transposed()
    seen = {}
    for tri in data.loop_triangles:
        for i in tri.vertices:
            v = data.vertices[i]
            normal = rot @ (v.normal if smooth else tri.normal)
            key = (i, *normal)
            if key not in seen:
                seen[key] = len(mesh["positions"]) // 3
                mesh["positions"].extend(obj.matrix_world @ v.co)
                mesh["normals"].extend(normal.normalized())
            mesh["indices"].append(seen[key])
    mesh["parts"].append(
        dict(first=start, count=len(mesh["indices"]) - start, name=name, slot=slot)
    )


def rod(label, a, b, r, slot=1):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=20,
        radius=r,
        depth=d.length,
        location=(a + b) * 0.5,
        rotation=d.to_track_quat("Z", "Y").to_euler(),
    )
    capture(label, slot)


UPRIGHT = {
    "moduleVertical",
    "cup",
    "hopper",
    "lens",
    "lensMount",
    "fineDriver",
    "microPart",
    "paintBrush",
    "paintPot",
    "ferrule",
    "bristle",
    "stockRound",
    "stockBulb",
    "wheelPlate",
    "potBody",
    "potShoulder",
    "potLip",
    "glazeCup",
}


def radial(bm, kind, w, d, h, r):
    """Extrude a closed toothed or smooth profile along its local shaft."""
    side = kind.endswith("Side")
    teeth = kind.startswith("cog")
    count = 48 if teeth else 24
    length, span = (w, d) if side else (d, w)
    lip = min(r, length * 0.2, min(span, h) * 0.04)
    rings = []
    sections = (
        (-length / 2, 1 - 2 * lip / min(span, h)),
        (-length / 2 + lip, 1),
        (length / 2 - lip, 1),
        (length / 2, 1 - 2 * lip / min(span, h)),
    )
    upright = kind in UPRIGHT
    if upright:
        span, h, length = w, d, h
        lip = min(r, length * 0.2, min(span, h) * 0.04)
        sections = (
            [
                (-0.5 * length, 0.56),
                (-0.32 * length, 0.89),
                (0, 1),
                (0.32 * length, 0.89),
                (0.5 * length, 0.56),
            ]
            if kind == "stockBulb"
            else [
                (-length / 2, 0.94),
                (-length / 2 + lip, 1),
                (length / 2 - lip, 1),
                (length / 2, 0.94),
            ]
        )
        if kind in ("potBody", "glazeCup", "potShoulder"):
            shape = {
                "potBody": [(-0.5, 0.54), (-0.41, 0.59), (0.27, 1), (0.5, 0.991)],
                "glazeCup": [(-0.5, 0.47), (-0.32, 0.68), (0.41, 1), (0.5, 0.96)],
                "potShoulder": [(-0.5, 1), (-0.25, 0.89), (0.26, 0.54), (0.5, 0.53)],
            }[kind]
            sections = [(t * length, radius) for t, radius in shape]
    for depth, f in sections:
        ring = []
        for i in range(count):
            radius = 0.5 * f * (0.79 if teeth and i % 4 >= 2 else 1)
            angle = math.tau * i / count
            a, b = radius * span * math.cos(angle), radius * h * math.sin(angle)
            ring.append(
                bm.verts.new(
                    (a, b, depth)
                    if upright
                    else (depth, a, b)
                    if side
                    else (a, depth, b)
                )
            )
        if rings:
            prev = rings[-1]
            for j in range(count):
                bm.faces.new((prev[j - 1], prev[j], ring[j], ring[j - 1]))
        rings.append(ring)
    for end in (rings[0], rings[-1]):
        center = bm.verts.new((end[0].co + end[count // 2].co) * 0.5)
        for j in range(count):
            bm.faces.new((center, end[j - 1], end[j]))


def relief(bm, kind, w, d, h):
    """Extrude the principal product profile along the wall normal."""
    sideways = kind.endswith("Side")
    tool = kind.removesuffix("Side")
    span, depth = (d, w) if sideways else (w, d)

    def vertex(u, v, q):
        x, z, y = (u - 0.5) * span, (v - 0.5) * h, (q - 0.5) * depth
        return bm.verts.new((y, x, z) if sideways else (x, y, z))

    def join(a, b):
        for j in range(len(a)):
            bm.faces.new((a[j - 1], a[j], b[j], b[j - 1]))

    if tool == "hoop":
        rings = [
            [
                vertex(
                    0.5 + radius * math.cos(i * math.tau / 24),
                    0.5 + radius * math.sin(i * math.tau / 24),
                    q,
                )
                for i in range(24)
            ]
            for radius, q in ((0.5, 0), (0.5, 1), (0.436, 1), (0.436, 0))
        ]
        for j in range(len(rings)):
            join(rings[j - 1], rings[j])
        return
    if tool == "waist":
        curve = [
            (0.25, 0),
            (0.389, 0.035),
            (0.473, 0.117),
            (0.5, 0.23),
            (0.474, 0.326),
            (0.397, 0.425),
            (0.333, 0.501),
            (0.319, 0.593),
            (0.383, 0.717),
            (0.386, 0.836),
            (0.32, 0.949),
            (0.18, 1),
        ]
        plane = [(0.5 + x, z) for x, z in curve] + [
            (0.5 - x, z) for x, z in reversed(curve)
        ]
    else:
        plane = [(0, 0), (0.092, 0), (1, 0.908), (1, 1), (0.908, 1), (0, 0.092)]
        if tool == "fallBar":
            plane = [(1 - u, z) for u, z in plane]
    a, b = ([vertex(x, z, q) for x, z in plane] for q in (0, 1))
    bm.faces.new(a)
    bm.faces.new(b)
    join(a, b)


def architecture():
    """Generate bevelled solids in metres. Ray cast against the final BMesh triangles."""
    import bmesh
    from mathutils.bvhtree import BVHTree

    cache = {}
    vertices = []
    faces = []
    instances = []
    panes = set()
    for _, tool, color, x, y, z, w, d, h, r, taper in job["cells"]:
        profile = (
            tool
            if tool in UPRIGHT
            or tool.removesuffix("Side")
            in (
                "cog",
                "dial",
                "roller",
                "moduleRound",
                "flange",
                "waist",
                "hoop",
                "riseBar",
                "fallBar",
            )
            else ""
        )
        gable = tool if tool in ("gable", "crossGable") else ""
        key = (w, d, h, r, taper, profile, gable)
        if key not in cache:
            bm = bmesh.new()
            if profile:
                if profile.removesuffix("Side") in (
                    "waist",
                    "hoop",
                    "riseBar",
                    "fallBar",
                ):
                    relief(bm, profile, w, d, h)
                else:
                    radial(bm, profile, w, d, h, r or 0.001)
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            else:
                bmesh.ops.create_cube(bm, size=1)
                for v in bm.verts:
                    f = taper if v.co.z > 0 else 1
                    fx = 1 if gable == "crossGable" else f
                    fy = 1 if gable == "gable" else f
                    v.co = (v.co.x * w * fx, v.co.y * d * fy, v.co.z * h)
                if r > 0:
                    bmesh.ops.bevel(
                        bm,
                        geom=list(bm.edges),
                        offset=r,
                        segments=2 if taper < 1 or r > 0.016 else 1,
                        affect="EDGES",
                        profile=0.5,
                    )
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            # BMesh bevel on wide tapered roofs can overshoot a supporting
            # plane. Fit once in prototype space, before both BVH and export.
            for axis, extent in enumerate((w, d, h)):
                low = min(v.co[axis] for v in bm.verts)
                high = max(v.co[axis] for v in bm.verts)
                if low < -extent / 2 - 1e-7 or high > extent / 2 + 1e-7:
                    for v in bm.verts:
                        v.co[axis] = ((v.co[axis] - low) / (high - low) - 0.5) * extent
            bm.verts.index_update()
            cache[key] = [
                len(cache),
                [list(v.co) for v in bm.verts],
                [[v.index for v in f.verts] for f in bm.faces],
            ]
            bm.free()
        ident, verts, tris = cache[key]
        instances.append(ident)
        start = len(vertices)
        vertices.extend((x + a, y + b, z + c) for a, b, c in verts)
        if tool == "glazing" and color == "display_glass":
            panes.update(range(len(faces), len(faces) + len(tris)))
        faces.extend((start + a, start + b, start + c) for a, b, c in tris)
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    # Only window sight lines see through display glass. A physical clearance
    # probe (door, stair, etc.) always checks the complete, solid geometry.
    window_tree = (
        BVHTree.FromPolygons(
            vertices,
            [f for i, f in enumerate(faces) if i not in panes],
            all_triangles=True,
        )
        if panes
        else tree
    )
    hits = []
    for kind, start, end in job["rays"]:
        delta = Vector(end) - Vector(start)
        probe = window_tree if kind == "window" else tree
        point, _, _, distance = probe.ray_cast(
            Vector(start), delta.normalized(), delta.length
        )
        if point is not None:
            hits.append([kind, list(point), distance])
    return dict(
        version=bpy.app.version_string,
        prototypes=list(cache.values()),
        instances=instances,
        hits=hits,
        probes=len(job["rays"]),
    )


if job["tool"] == "architecture":
    Path("result.json").write_text(json.dumps(architecture(), allow_nan=False))
elif job["tool"] == "cube":
    bpy.ops.mesh.primitive_cube_add(size=1)
    capture("cube", 0)
else:
    p = job["parameters"]
    r, t = p["ring_radius_m"], p["tube_radius_m"]
    z = t - p["drop_m"]
    bpy.ops.mesh.primitive_torus_add(
        major_segments=96,
        minor_segments=20,
        major_radius=r,
        minor_radius=t,
        location=(0, 0, z),
    )
    capture("ring", 0, True)
    rod("cap", (0, 0, 0), (0, 0, -0.06), 0.08, 0)
    rod("hub", (0, 0, z - t * 0.8), (0, 0, z + t * 0.8), 0.036, 0)
    for label, n in (("rib", p["rib_count"]), ("cable", 3)):
        for i in range(n):
            a = math.tau * i / n
            end = (r * math.cos(a), r * math.sin(a), z)
            rod(
                label + str(i),
                (0, 0, z if label == "rib" else -0.04),
                end,
                min(t * 0.45, 0.009 if label == "rib" else 0.005),
            )
if job["tool"] != "architecture":
    Path("result.json").write_text(
        json.dumps(dict(version=bpy.app.version_string, mesh=mesh), allow_nan=False)
    )
