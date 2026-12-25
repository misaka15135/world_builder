"""DistrictViews-1. Daylight WIR-C2 geometry evidence in right-handed ENU metres."""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import points, world
from wb.urban.observer import png


def street_sample(scene, cfg, matrices):
    """Longest row by nearest ground road and signed side, in station order."""
    roads = {}
    for i, road in enumerate((cfg.get("relief") or {}).get("roads", [])):
        if road["liftM"] or len(road["pointsM"]) < 2:
            continue
        line = np.array(road["pointsM"], dtype=float)
        delta = np.diff(line[:, :2], axis=0)
        distance = np.r_[0, np.cumsum(np.linalg.norm(delta, axis=1))]
        if distance[-1] >= 32:
            roads[i] = (line, delta, distance)
    rows = defaultdict(list)
    plans = cfg.get("galleryPlans", [])
    for obj in scene.data["objects"]:
        if obj["kind"] != "item_tower" or not roads:
            continue
        position = matrices[obj["id"]][:2, 3]

        def nearest(i, position=position):
            line, delta, dist = roads[i]
            offset = position - line[:, :2]
            sq = (offset**2).sum(axis=1)
            k = int(sq.argmin())
            dx, dy = delta[min(k, len(delta) - 1)]
            return (
                float(sq[k]),
                i,
                int(dx * offset[k, 1] - dy * offset[k, 0] > 0),
                float(dist[k]),
            )

        separation, i, side, station = min(map(nearest, roads))
        if separation > 55**2:
            continue
        key = scene.assets[obj["assetRef"]].tool.split(".")[-1]
        form = cfg["forms"][key]
        if form[0] == "Gallery-1":
            signature = [form[0], plans[form[1]], form[2]]
        else:
            signature = form[:3]
        rows[i, side].append(dict(instance=obj["id"], stationM=station, form=signature))
    if not rows:
        return {}, []
    i, side = max(rows, key=lambda k: len(rows[k]))
    row = sorted(rows[i, side], key=lambda r: r["stationM"])
    line, _, dist = roads[i]
    shots = []
    for fraction in (0.08, 0.37, 0.68):

        def at(s):
            return [float(np.interp(s, dist, v)) for v in line.T]

        eye = at(fraction * dist[-1])
        aim = at(fraction * dist[-1] + 15)
        eye[2] += 1.65
        aim[2] += 2.55
        shots.append((eye, aim))
    return dict(road=i, left=bool(side), row=row), shots


def capture(source, destination):
    doc, scene = ProjectFile(source).read()
    require(
        scene and scene.data["settings"]["generator"] == "Urban-1",
        "需要已提交的 Urban-1 场景",
    )
    cfg = scene.data["settings"]["parametric"]
    matrices = world(scene.data)
    meshes = list(surfaces(scene))
    table = {o["id"]: (o, v, c) for o, v, c in meshes}
    destination.mkdir(parents=True, exist_ok=False)
    w, d, h = scene.data["settings"]["sizeM"]
    record = dict(
        tool="DistrictViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        sizeM=[w, d, h],
        topExceedsFrame=w > 650 or d > 390,
        views={},
    )

    def save(label, parts, eye, aim, span=None, target=None):
        rgb, counts = view(
            parts, eye, aim, width=900 if span else 760, hfov=80, span=span
        )
        record["views"][label] = dict(
            eyeM=list(eye),
            aimM=list(aim),
            spanM=span,
            hfovDeg=None if span else 80,
            target=target,
            visiblePixels=counts,
        )
        (destination / (label + ".png")).write_bytes(png(rgb))

    save("plan", meshes, [w / 2, d / 2, h + 150], [w / 2, d / 2, 0], 650)
    save("overview", meshes, [w / 2 + 220, d / 2 - 350, 370], [w / 2, d / 2, 5], 650)

    record["street"], shots = street_sample(scene, cfg, matrices)
    for j, (eye, aim) in enumerate(shots, 1):
        save(f"walk{j}", meshes, eye, aim)

    def local(label, key, size, context):
        _, depth, height = size
        matrix = matrices[key].copy()
        matrix[:3, :3] /= np.linalg.norm(matrix[:3, :3], axis=0)
        eye, aim, top, center = points(
            matrix,
            np.array(
                [
                    [-2, -depth / 2 - 13, 1.65],
                    [0, -depth / 2, 3.25],
                    [35, -50, 34],
                    [0, 0, 7],
                ]
            ),
        )
        save(label + "-front", [table[key]], eye, aim, target=key)
        save(label + "-form", [table[key]], top, center, 54, key)
        if context:
            save(label + "-entry", meshes, eye, aim, target=key)
            save(label + "-context", meshes, top, center, 110, key)

    for i, row in enumerate(cfg["landmarks"][:3]):
        local("hub" + str(i + 1), row["id"], row["size"], not i)
    if cfg.get("galleries"):
        item = cfg["galleries"][0]
        local("gallery", item["instance"], item["sizeM"], True)
        matrix = matrices[item["instance"]].copy()
        matrix[:3, :3] /= np.linalg.norm(matrix[:3, :3], axis=0)
        z = item["deckM"] + 1.65
        eye, aim = points(
            matrix, np.array([[-0.30 * item["sizeM"][0], 0, z], [0, 0, z - 0.14]])
        )
        save(
            "gallery-deck", [table[item["instance"]]], eye, aim, target=item["instance"]
        )
        selected = next((g for g in cfg["galleries"] if g.get("arrival")), None)
        if selected:
            ident = selected["instance"]
            matrix = matrices[ident].copy()
            matrix[:3, :3] /= np.linalg.norm(matrix[:3, :3], axis=0)
            z = selected["deckM"] + 1.65
            width = selected["sizeM"][0]
            eye, aim = points(
                matrix, np.array([[-0.3 * width, 0, z], [0, 0, z - 0.14]])
            )
            save("arrival-deck", [table[ident]], eye, aim, target=ident)
            eye, aim = points(
                matrix, np.array([[0.22 * width, -0.3, z], [0.48 * width, 0, z - 0.32]])
            )
            save("arrival-outlook", meshes, eye, aim, target=ident)
    elif arcades := [o for o, _, _ in meshes if o["kind"] == "item_focus_arcade"]:
        local("arcade", arcades[0]["id"], arcades[0]["transform"]["scale"], True)
    (destination / "views.json").write_bytes(canonical(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    capture(**vars(parser.parse_args()))
