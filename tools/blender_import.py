"""Executed by an isolated Blender process. Receives a temporary folder only."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def limits(obj):
    points = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    return [op(p[i] for p in points) for op in (min, max) for i in range(3)]


def check(folder, expected, suffix):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = str(folder / ("lab." + suffix))
    if suffix == "glb":
        bpy.ops.import_scene.gltf(filepath=name)
    else:
        bpy.ops.wm.obj_import(filepath=name, forward_axis="Y", up_axis="Z")
    bpy.context.view_layer.update()
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    assert len(objects) == len(expected), (suffix, len(objects))
    remaining = [limits(obj) for obj in objects]
    errors = []
    for key, target in expected.items():
        error, index = min(
            (max(abs(a - b) for a, b in zip(bound, target)), i)
            for i, bound in enumerate(remaining)
        )
        assert error <= 0.01, (key, error, target, remaining[index])
        if key == "shelf_01":
            # The west face of the first shelf is 1 m east of the origin.
            assert abs(remaining[index][0] - 1) <= 0.01
        errors.append(error)
        remaining.pop(index)
    assigned = sum(bool(obj.data.materials) for obj in objects)
    if suffix == "glb":
        assert assigned == len(objects)
    return dict(meshes=len(objects), maxBoundErrorM=max(errors), withMaterial=assigned)


root = Path(sys.argv[sys.argv.index("--") + 1])
reference = json.loads((root / "bounds.json").read_text("utf-8"))
result = dict(blender=bpy.app.version_string)
for ext in ("glb", "obj"):
    result[ext] = check(root, reference, ext)
(root / "results.json").write_text(json.dumps(result), "utf-8")
