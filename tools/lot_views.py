"""LotViews-1. WIR-C2 street and open-room review. ENU metres, fixed day lighting."""

import argparse
from pathlib import Path

from tools.street_views import surfaces, view
from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import points, world
from wb.urban.observer import png


def capture(source, destination, targets):
    doc, scene = ProjectFile(source).read()
    require(scene is not None, "需要已提交场景")
    matrices = world(scene.data)
    meshes = list(surfaces(scene))
    objects = {o["id"]: o for o, _, _ in meshes}
    require(
        targets
        and all(
            "architecture" in objects.get(k, {}).get("geometry", {}) for k in targets
        ),
        "请指定建筑对象 id",
    )
    destination.mkdir(parents=True, exist_ok=False)
    data = dict(
        tool="LotViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        widthPx=840,
        lighting="StreetViews-1",
        views={},
    )

    def save(target, suffix, eye, aim, indoor=False):
        name = target + "-" + suffix
        matrix = matrices[target]
        eye, aim = points(matrix, [eye, aim])
        rows = [row for row in meshes if row[0]["id"] == target] if indoor else meshes
        rgb, counts = view(rows, eye, aim, width=840, hfov=82)
        data["views"][name] = dict(
            eyeM=eye.tolist(),
            aimM=aim.tolist(),
            hfovDeg=82,
            isolated=indoor,
            pixels=counts,
        )
        (destination / (name + ".png")).write_bytes(png(rgb))

    for target in targets:
        recipe = objects[target]["geometry"]["architecture"]
        w, d, h = recipe["sizeM"]
        save(target, "front", [2, -d / 2 - 9, 1.65], [0, -d / 2, min(3.2, 0.45 * h)])
        save(target, "service", [-2, d / 2 + 6, 1.65], [0, d / 2, 1.68])
        if not recipe["plan"]["rooms"]:
            continue
        save(target, "entry", [0, -d / 2 + 1, 1.81], [0, 1, 1.0], True)
        for side, sign in [("left", -1), ("right", 1)]:
            save(
                target,
                side,
                [-sign * 0.48, -0.7, 1.81],
                [sign * (w / 2 - 0.85), 0, 0.98],
                True,
            )
    (destination / "views.json").write_bytes(canonical(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("targets", nargs="+")
    capture(**vars(parser.parse_args()))
