"""Generate and accept a separate 1 m gauge and asymmetric axis marker in WIR-C2."""

import json
import math
import sys
from pathlib import Path

from wb.creation import attach, empty_object
from wb.export import GlbExporter
from wb.geometry import Asset, basic, material
from wb.project import Project
from wb.scene import Scene, trs, world


def calibration(destination):
    project = Project(destination / "Gauge", create=True)
    root = empty_object("reference", "坐标检具", "group", None, [0, 0, 0])
    parent = empty_object("rotated", "旋转父级", "group", "reference", [3, 2, 0])
    parent["transform"] = trs([3, 2, 0], math.pi / 2)
    objects = [root, parent]
    assets = {}
    for name, position, size, color in [
        ("metre", [0, 0, 0], [1, 1, 1], "white"),
        ("east", [1, 0, 0], [0.4, 0.1, 0.15], "clay"),
        ("north", [0, 1.5, 0], [0.1, 0.6, 0.25], "teal"),
        ("up", [0, 0, 1], [0.1, 0.1, 0.8], "blue"),
    ]:
        o = empty_object(name, name, "box", "rotated", position)
        params = dict(size=size)
        a = Asset(basic("box", params), "box", params)
        assets[a.id] = a
        attach(o, a, [color], {})
        objects.append(o)
    scene = Scene(
        dict(
            rootId="reference",
            objects=objects,
            materials=[material(c) for c in ("white", "clay", "teal", "blue")],
            styles=[dict(id="interior", parentId=None)],
            recipes=[],
            relations=[],
            constraints=[],
            settings=dict(sizeM=[6, 6, 4], counts=dict(box=4)),
        ),
        assets,
    )
    project.accept(project.offer(project.base, scene), project.base)
    return GlbExporter().write(project, destination / "Gauge.glb")


def unity_inputs(destination, source=None):
    """Generate fresh GLB 2.0 and independent WIR-C2 node expectations in metres."""
    root = Path(__file__).resolve().parents[1]
    adapter = GlbExporter()
    adapter.write(Project(root / "examples/lab"), destination / "Assets/Lab.glb")
    if not source:
        return
    project = Project(Path(source))
    report = adapter.write(project, destination / "Assets/Delivery.glb")
    scene = project.doc["scene"]
    matrices = world(scene)
    nodes = []
    for item in scene["objects"]:
        x, y, z = matrices[item["id"]][:3, 3]
        nodes.append(
            dict(
                id=item["id"],
                parent=item["parentId"],
                mesh=bool(item["assetRef"]),
                position=[-x, z, -y],  # glTFast mirrors GLB X into Unity.
            )
        )
    reference = dict(
        format="WIR-C2", coordinates="Unity m", nodes=nodes, receipt=report
    )
    (destination / "delivery.json").write_text(
        json.dumps(reference, ensure_ascii=False), "utf-8"
    )


if __name__ == "__main__":
    output = Path(sys.argv[1])
    print(calibration(output))
    if sys.argv[2:3] == ["--unity"]:
        unity_inputs(output, *sys.argv[3:])
