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


def architecture():
    """Generate bevelled solids in metres. Ray cast against the final BMesh triangles."""
    import bmesh
    from mathutils.bvhtree import BVHTree

    cache = {}
    vertices = []
    faces = []
    instances = []
    for _, _, _, x, y, z, w, d, h, r, taper in job["cells"]:
        key = (w, d, h, r, taper)
        if key not in cache:
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            for v in bm.verts:
                f = taper if v.co.z > 0 else 1
                v.co = (v.co.x * w * f, v.co.y * d * f, v.co.z * h)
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
        faces.extend((start + a, start + b, start + c) for a, b, c in tris)
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    hits = []
    for kind, start, end in job["rays"]:
        delta = Vector(end) - Vector(start)
        point, _, _, distance = tree.ray_cast(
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
