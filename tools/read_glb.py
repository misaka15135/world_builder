"""Independent Blender glTF importer check, no WIR, model, UI or exporter dependencies."""

import json
import sys
from pathlib import Path

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
path = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
results = {}
for name in ["lamp_01", "lamp_02", "lamp_03", "shelf_01", "desk_01", "floor"]:
    obj = bpy.data.objects[name]
    vertices = [obj.matrix_world @ v.co for v in obj.data.vertices]
    bounds = [
        [round(fn(v[i] for v in vertices), 5) for i in range(3)] for fn in (min, max)
    ]
    results[name] = dict(
        parent=obj.parent.name,
        boundsM=bounds,
        materials=sorted(set(m.name for m in obj.data.materials)),
    )
    if name.startswith("lamp"):
        assert obj.parent.name == "lights"
        assert (
            abs(bounds[1][0] - bounds[0][0] - (0.88 if name == "lamp_01" else 0.68))
            < 1e-4
        )
        assert abs(bounds[0][2] - 3.2) < 1e-4
        assert set(results[name]["materials"]) == {"brass", "bronze"}
    if name == "floor":
        assert bounds == [[0, 0, -0.12], [8, 6, 0]]
print(
    "GLB_READ_OK",
    json.dumps(dict(blender=bpy.app.version_string, axes="RH Z-up", objects=results)),
)
