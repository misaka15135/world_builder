"""FarmViews-1. WIR-C2, right-handed ENU metres. Static diagnostic cutaways."""

import argparse
from pathlib import Path

import numpy as np

from tools.street_views import clip, surfaces, view
from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import points, world
from wb.urban.observer import png


def capture(source, destination):
    doc, scene = ProjectFile(source).read()
    require(
        scene and scene.data["settings"]["generator"] in ("Urban-1", "Compose-1"),
        "需要已提交的街区场景",
    )
    cfg = scene.data["settings"]["parametric"]
    meshes = list(surfaces(scene))
    table = {v[0]["id"]: v for v in meshes}
    matrices = world(scene.data)
    destination.mkdir(parents=True, exist_ok=False)
    data = dict(
        tool="FarmViews-1",
        sourceHash=doc["contentHash"],
        version=VERSION,
        axes=doc["axes"],
        units=doc["units"],
        widthPx=840,
        lighting="StreetViews-1",
        views={},
    )

    def save(key, parts, eye, aim, span=None, cut=None):
        rgb, px = view(parts, eye, aim, width=840, hfov=84, span=span)
        data["views"][key] = dict(
            eyeM=list(eye),
            aimM=list(aim),
            spanM=span,
            hfovDeg=None if span else 84,
            triangleBandM=cut,
            pixels=px,
        )
        (destination / (key + ".png")).write_bytes(png(rgb))

    halls = cfg.get("farmsteads", [])
    if scene.data["settings"]["generator"] == "Compose-1":
        halls = [
            dict(id=o["id"], use=o["geometry"]["envelope"]["recipe"]["use"])
            for o in scene.data["objects"]
            if o["geometry"].get("envelope", {}).get("recipe", {}).get("version")
            == "Farmstead-1"
        ]
    for i, row in enumerate(halls, 1):
        key = row["id"]
        name = f"hall{i}"
        o, tri, colors = table[key]
        matrix = matrices[key].copy()
        w, d, h = o["transform"]["scale"]
        matrix[:3, :3] /= np.array([w, d, h])

        def at(a, matrix=matrix):
            return points(matrix, np.array([a], dtype=float))[0]

        save(name + "-entry", meshes, at([0, -d / 2 - 2.6, 1.65]), at([0, 0, 1.45]))
        save(
            name + "-inside",
            meshes,
            at([0, -d / 2 + 2.42, 1.77]),
            at([-w * 0.32, d * 0.21, 1.05]),
        )
        save(
            name + "-aisle",
            meshes,
            at([0.27, -d / 2 + 2.54, 1.70]),
            at([w * 0.32, 0.12 * d, 1.10]),
        )
        levels = [(-0.03, min(2.08, h * 0.37))]
        if row["use"] == "hostelry":
            save(
                name + "-gallery",
                meshes,
                at([-w * 0.35, -d * 0.15, h * 0.38 + 1.57]),
                at([w * 0.08, d * 0.31, h * 0.38 + 1.02]),
            )
            save(
                name + "-parlor",
                meshes,
                at([0, -d * 0.15, 1.71]),
                at([-w * 0.12, d * 0.31, 1.10]),
            )
            levels.append((h * 0.38 - 0.2, h * 0.38 + 2.2))
        for j, (low, high) in enumerate(levels, 1):
            pieces, tints = clip(tri, colors, low + matrix[2, 3])
            pieces = pieces.copy()
            pieces[:, :, 2] *= -1
            pieces, tints = clip(pieces, tints, -high - matrix[2, 3])
            pieces[:, :, 2] *= -1
            cut = [(o, pieces, tints)]
            save(
                name + f"-deck{j}",
                cut,
                at([0, 0, h + 32]),
                at([0, 0, 0]),
                max(1.16 * w, 1.81 * d),
                [low, high],
            )
            save(
                name + f"-side{j}",
                cut,
                at([13, -22, 22]),
                at([0, 0, low + 0.8]),
                max(w, d) * 1.79,
                [low, high],
            )

    def near(key, pos, offset, span):
        aim = np.array(pos, dtype=float)
        save(key, meshes, aim + offset, aim, span)

    for i, r in enumerate(cfg.get("waterEvidence", {}).get("instances", [])):
        if r["kind"] != "pier":
            continue
        near("bank" + str(i), [*r["originM"], 0], [28, -24, 19], 63)
        near("quay" + str(i), [*r["originM"], 0], [8, -13, 7], 29)
    for i, r in enumerate(cfg.get("openEvidence", [])):
        if r.get("centersM"):
            near("land" + str(i), [*r["centersM"][0], 0], [7, -19, 82], 154)
    houses = [o for o, _, _ in meshes if o["kind"] == "item_tower"]
    if houses:
        high = max(houses, key=lambda o: matrices[o["id"]][2, 3])
        near("slope", matrices[high["id"]][:3, 3], [45, -54, 22], 112)
    (destination / "views.json").write_bytes(canonical(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "destination"):
        parser.add_argument(key, type=Path)
    capture(**vars(parser.parse_args()))
