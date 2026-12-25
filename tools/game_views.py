"""GameViews-2. Fixed local ENU metre frames for WIR-C2 building comparisons."""

import argparse
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import table, trs
from wb.urban.observer import png, render


def capture(source, destination, target, component=None, wide=False):
    doc, scene = ProjectFile(source).read()
    require(scene is not None, "需要已提交的场景")
    obj = table(scene.data["objects"])[target]
    ref = obj["assetRef"]
    mesh = scene.assets[ref].mesh
    require("components" in mesh, "单体对照需要带构件索引的建筑网格")
    spans = mesh["components"]["spans"]
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    faces = np.asarray(mesh["indices"]).reshape(-1, 3)
    slots = np.repeat(
        [r["slot"] for r in mesh["parts"]],
        [r["count"] // 3 for r in mesh["parts"]],
    )
    footprint = [24, 24] if wide else [16, 18]
    frames = [("house", "", [*footprint, 10])]
    front = "structure/facade/south/level1"
    if any(path.startswith(front + "/") for path in spans):
        frames.append(("front", front, [footprint[0], 2, 5]))
    levels = sorted({k.split("/")[0] for k in spans if k.startswith("level")})
    for level in levels:
        require(level[5:].isdigit(), "楼层编号无效")
        frames.append((level, level, [*footprint, 4.5]))
    if component:
        frames.append(("detail", component, [2.45, 1.4, 2]))
    manifest = dict(
        tool="GameViews-2",
        renderer="Render-2",
        version=VERSION,
        sourceHash=doc["contentHash"],
        target=target,
        units=doc["units"],
        axes=doc["axes"],
        space="mesh-local",
        widthPx=620,
        lighting="default",
        views=[],
    )
    destination.mkdir(parents=True, exist_ok=False)
    for label, prefix, size in frames:
        mask = np.full(len(faces), not prefix)
        for path, (first, count) in spans.items():
            if path == prefix or path.startswith(prefix + "/"):
                mask[first // 3 : (first + count) // 3] = True
        require(mask.any(), f"构件未找到 {prefix}")
        corners = xyz[faces[mask]].reshape(-1, 3)
        center = (corners.min(axis=0) + corners.max(axis=0)) / 2
        extent = np.ptp(corners, axis=0)
        cache = {ref: (xyz - center + np.array(size) / 2, faces[mask], slots[mask])}
        single = dict(obj, transform=trs([0, 0, 0]), parentId=None)
        view = SimpleNamespace(
            data=dict(
                scene.data, settings={"sizeM": size}, objects=[single], rootId=target
            )
        )
        manifest["views"].append(
            dict(
                label=label,
                path=prefix,
                frameM=size,
                centerM=center.tolist(),
                extentM=extent.tolist(),
                exceedsFrame=bool((extent > size).any()),
            )
        )
        for suffix, top in (("top", True), ("side", False)):
            rgb = render(view, top, lambda: None, cache, width=620, reverse=not top)[0]
            (destination / f"{label}-{suffix}.png").write_bytes(png(rgb))
        if label in ("detail", "house"):
            # Keep the camera and the scale fixed. Rotate the selected geometry
            # around its local vertical, retaining triangle winding.
            rear = (xyz - center) * [-1, -1, 1] + np.array(size) / 2
            cache = {ref: (rear, faces[mask], slots[mask])}
            rgb = render(view, False, lambda: None, cache, width=620, reverse=True)[0]
            (destination / f"{label}-back.png").write_bytes(png(rgb))
            manifest["views"][-1]["backRotationRad"] = math.pi
    (destination / "views.json").write_bytes(canonical(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("target")
    parser.add_argument("--component")
    parser.add_argument(
        "--wide", action="store_true", help="Use 24 m × 24 m for house and floor views"
    )
    capture(**vars(parser.parse_args()))
