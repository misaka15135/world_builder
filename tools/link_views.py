"""LinkViews-1. Fixed elevated crossing views from WIR-C2, right-handed ENU m."""

import argparse
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION
from wb.common import canonical, require
from wb.composition import skywalk
from wb.project import ProjectFile
from wb.scene import points, world
from wb.urban.observer import png


def capture(source, destination, focus=None):
    doc, scene = ProjectFile(source).read()
    require(
        scene and scene.data["settings"].get("generator") == "Compose-1",
        "需要保存后的 Compose-1 场景",
    )
    cfg = scene.data["settings"]["parametric"]
    design = cfg["design"]
    matrices = world(scene.data)
    objects = {o["id"]: o for o in scene.data["objects"]}
    meshes = list(surfaces(scene))
    w, d, h = scene.data["settings"]["sizeM"]
    destination.mkdir(parents=True, exist_ok=False)
    record = dict(
        tool="LinkViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        sizeM=[w, d, h],
        topExceedsFrame=w > 168 or d > 100.8,
        views={},
    )

    def save(label, eye, aim, span=None, target=None):
        rgb, counts = view(meshes, eye, aim, width=840, hfov=78, span=span)
        record["views"][label] = dict(
            eyeM=list(eye),
            aimM=list(aim),
            spanM=span,
            hfovDeg=None if span else 78,
            target=target,
            visiblePixels=counts,
        )
        (destination / (label + ".png")).write_bytes(png(rgb))

    save("plan", [w / 2, d / 2, h + 200], [w / 2, d / 2, 0], 168)
    save("overview", [w / 2 + 58, d / 2 - 133, 75], [w / 2, d / 2, 4], 168)

    def local(label, i, eye, aim):
        a, b = points(matrices[i], np.array([eye, aim]))
        save(label, a, b, target=i)

    for j, item in enumerate(
        (
            o
            for o in cfg["plan"]["items"]
            if "building" in o["features"] and o["id"] not in design.get("bridges", {})
        ),
        1,
    ):
        obj = next(o for o in objects.values() if o["kind"] == "item_" + item["id"])
        y = item["size"][1] / 2
        local("front" + str(j), obj["id"], [-2, -y - 14, 1.65], [0, -y, 3.45])
    linked = design.get("version") == skywalk.VERSION
    if linked:
        record["links"] = skywalk.inspect(scene)
    ids = [o["instance"] for o in record.get("links", [])] or ([focus] if focus else [])
    for j, i in enumerate(ids, 1):
        key = objects[i]["kind"][5:]
        length, _, _ = next(o["size"] for o in cfg["plan"]["items"] if o["id"] == key)
        x = length / 2
        z = matrices[i][2, 3]
        local("street" + str(j), i, [-3, -23, 1.65 - z], [0, 0, 5.4 - z])
        local("under" + str(j), i, [0, -8, 1.65 - z], [0, 5, 3.0 - z])
        if linked:
            a, b = design["bridges"][key]["deckM"]
            for sign, dz, suffix in [(1, a, "east"), (-1, b, "west")]:
                targetZ = (a + b) / 2 - z + 1.65
                local(
                    "deck" + str(j) + "-" + suffix,
                    i,
                    [-sign * (x - 0.85), 0, dz - z + 1.65],
                    [0, 0, targetZ],
                )
                local(
                    "portal" + str(j) + "-" + suffix,
                    i,
                    [-sign * (x - 2.25), 0, dz - z + 1.65],
                    [-sign * (x + 0.5), 0, dz - z + 1.25],
                )
    (destination / "views.json").write_bytes(canonical(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--focus", help="Bridge object ID in an older flat layout")
    capture(**vars(parser.parse_args()))
