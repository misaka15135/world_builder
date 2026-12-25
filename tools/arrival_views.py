"""ArrivalViews-1. Compare the street, doorway and inner lobby in one WIR-C2.

Measures in local east/north/up metres, perspective angles in degrees.
Use --without-arrival to rebuild the same plan in memory without Arrival-1.
Street view includes the neighbourhood. Other views isolate the chosen building.
"""

import argparse
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION, architecture, components, geometry
from wb.common import canonical, require
from wb.parametric.kit import surface
from wb.project import ProjectFile
from wb.scene import points, table, world
from wb.urban.observer import png


def without_lobby(scene, obj):
    """The source WIR and other buildings retain their original assets."""
    recipe = obj["geometry"]["architecture"]
    require(
        recipe.get("arrival")
        and not recipe.get("overrides")
        and not obj["geometry"].get("partColors"),
        "需要设有公共入口且没有构件覆盖的建筑",
    )
    clean = {k: v for k, v in recipe.items() if k != "arrival"}
    builder = geometry.detect()
    require(builder, "需要 Blender")
    asset, slots, report = architecture.realize(
        components.restore(clean), geometry.BlenderBuilder(builder), lambda: True
    )
    require(not report["blocked"] and not report["overlaps"], "移除门厅后建筑不再有效")
    scene.assets[asset.id] = asset
    obj.update(assetRef=asset.id, materialSlots=slots)
    obj["geometry"]["architecture"] = clean
    known = {v["id"] for v in scene.data["materials"]}
    scene.data["materials"].extend(surface(k) for k in slots if k not in known)


def capture(folder, destination, target, without_arrival=False):
    doc, scene = ProjectFile(folder).read()
    obj = table(scene.data["objects"])[target]
    recipe = obj["geometry"].get("architecture")
    require(recipe and recipe["plan"]["door"], "需要带正门的实体建筑")
    if without_arrival:
        without_lobby(scene, obj)
    matrix = world(scene.data)[target]
    meshes = list(surfaces(scene))
    local = [s for s in meshes if s[0]["id"] == target]
    info = dict(
        tool="ArrivalControl-1" if without_arrival else "ArrivalViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        target=target,
        units=doc["units"],
        axes=doc["axes"],
        widthPx=840,
        lighting="StreetViews-1",
        views={},
    )
    destination.mkdir(parents=True, exist_ok=False)
    _, d, _ = recipe["sizeM"]
    y = -d / 2 + 0.58

    def save(key, start, end, hfov=78, isolated=True):
        eye, aim = points(matrix, np.array([start, end], float))
        rgb, counts = view(
            local if isolated else meshes, eye, aim, width=840, hfov=hfov
        )
        info["views"][key] = dict(
            eyeM=eye.tolist(),
            aimM=aim.tolist(),
            hfovDeg=hfov,
            isolated=isolated,
            pixels=counts,
        )
        (destination / (key + ".png")).write_bytes(png(rgb))

    save("street", [4, y - 10, 1.65], [0, y, 2.5], 78, False)
    save("portal", [2.9, y - 5.5, 1.65], [0, y, 2.14])
    save("threshold", [0, y - 1.90, 1.65], [0, y + 3, 1.53], 86)
    if recipe["plan"]["rooms"]:
        save("passage", [0, y + 0.74, 1.81], [0, y + 5, 1.55], 90)
        for side, name in [(-1, "west"), (1, "east")]:
            save(name, [0, y + 0.94, 1.81], [side * 4.6, y + 3.8, 1.28], 86)
        for i, r in enumerate(recipe.get("subdivision", {}).get("level1", []), 1):
            if "entrySlots" in r:
                continue
            x0, y0, x1, y1 = r["boundsM"]
            x = (x0 + x1) / 2
            door = y1 + 0.48 if r["northDoor"] else y0 - 0.48
            save(f"room{i}", [x, door, 1.76], [x, (y0 + y1) / 2, 1.13], 78)
    (destination / "views.json").write_bytes(canonical(info))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("target")
    p.add_argument("--without-arrival", action="store_true")
    capture(**vars(p.parse_args()))
