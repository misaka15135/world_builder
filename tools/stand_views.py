"""StandViews-1. Ablate StandDesign-1 in memory using saved ValleyViews-1 cameras.

Read-only diagnostic on an accepted OpenLand-1 WIR-C2, local ENU metres.
No model, new WIR, user edits or alternative candidate are created.
"""

import argparse
import json
import re
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION, land_regions, stand_design
from wb.common import canonical, require
from wb.parametric.kit import surface
from wb.project import ProjectFile
from wb.urban.observer import png


def ablate(scene):
    cfg = scene.data["settings"]
    require(cfg["generator"] == "OpenLand-1", "需要独立自然场地")
    src = cfg["parametric"]
    shape = src["shape"].copy()
    require(
        shape.pop("landDesign", None) in (stand_design.VERSION, "Habitat-1"),
        "需要 StandDesign-1",
    )
    shape.pop("fieldModel", None)
    obj = next(o for o in scene.data["objects"] if o["kind"] == "floor")
    info = obj["geometry"]["landRegions"]
    require(not obj["geometry"].get("partColors"), "不能对覆盖局部颜色的地表消融")
    rows = [{k: v for k, v in a.items() if k != "habitat"} for a in info["areas"]]
    model, state = land_regions.build(
        src["plan"],
        shape,
        rows,
        src["seed"],
        info["waterColor"],
        version=info["version"],
    )
    asset, slots = model.pack("terrain", "openland")
    if "water" in state["signatures"]:
        require(
            state["signatures"]["water"] == info["signatures"]["water"], "主溪发生变化"
        )
    for old, new in zip(
        info["measurements"]["regions"], state["measurements"]["regions"], strict=True
    ):
        require(
            all(
                canonical(old.get(k)) == canonical(new.get(k))
                for k in ("name", "cells", "trailViewM", "focusM")
            ),
            "分区或步道已变化",
        )
    previous = len(scene.assets[obj["assetRef"]].mesh["indices"]) // 3
    obj.update(assetRef=asset.id, materialSlots=slots)
    obj["geometry"]["landRegions"] = state
    scene.assets[asset.id] = asset
    known = {s["id"] for s in scene.data["materials"]}
    scene.data["materials"].extend(surface(c) for c in slots if c not in known)
    return dict(
        originalTriangles=previous,
        controlTriangles=len(asset.mesh["indices"]) // 3,
        control=state["measurements"],
    )


def capture(folder, manifest, destination, names):
    doc, scene = ProjectFile(folder).read()
    data = json.loads(manifest.read_text("utf8"))
    require(
        data["sourceHash"] == doc["contentHash"] and data["tool"] == "ValleyViews-1",
        "需要同源山谷相机",
    )
    cameras = {
        name: data["views"][name]
        for name in names
        if re.fullmatch(r"[A-Za-z0-9_-]{1,150}", name) and name in data["views"]
    }
    require(cameras and len(cameras) == len(names), "无效或重复机位")
    result = ablate(scene)
    meshes = list(surfaces(scene))
    destination.mkdir(parents=True, exist_ok=False)
    for name, v in cameras.items():
        rgb, pixels = view(
            meshes,
            np.array(v["eyeM"]),
            np.array(v["aimM"]),
            width=data["widthPx"],
            span=v["spanM"],
            hfov=v["hfovDeg"] or 78,
        )
        (destination / (name + ".png")).write_bytes(png(rgb))
        v["pixels"] = pixels
    result.update(
        tool="StandViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        widthPx=data["widthPx"],
        lighting=data["lighting"],
        views=cameras,
        limits="仅关闭群落与并田。源方案、种子、步道、机位不变，非独立生成。",
    )
    (destination / "views.json").write_bytes(canonical(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("names", nargs="+")
    args = p.parse_args()
    capture(args.folder, args.manifest, args.destination, args.names)
