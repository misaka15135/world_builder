"""ValleyViews-1. Read-only WIR-C2 daylight diagnostics in local ENU metres."""

import argparse
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import project
from wb.urban.observer import png


def capture(source, destination):
    doc, scene = ProjectFile(source).read()
    cfg = scene.data["settings"]
    source = cfg["parametric"]
    meshes = list(surfaces(scene))
    destination.mkdir(parents=True, exist_ok=False)
    data = dict(
        tool="ValleyViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        widthPx=840,
        lighting="StreetViews-1",
        views={},
    )

    def save(key, aim, offset, span, hfov=78):
        aim = np.asarray(aim, float)
        eye = aim + offset
        rgb, px = view(meshes, eye, aim, width=840, span=span, hfov=hfov)
        data["views"][key] = dict(
            eyeM=eye.tolist(),
            aimM=aim.tolist(),
            spanM=span,
            hfovDeg=hfov if not span else None,
            pixels=px,
        )
        (destination / (key + ".png")).write_bytes(png(rgb))

    w, d, h = cfg["sizeM"]
    save("plan", [w / 2, d / 2, 0], [0, 0, h + 40], max(w, d / 0.6) * 1.04)
    preview = project(scene, doc)["camera"]
    save(
        "preview",
        preview["target"],
        np.subtract(preview["eye"], preview["target"]),
        None,
        float(np.degrees(2 * np.arctan(np.tan(preview["fovY"] / 2) / 0.6))),
    )
    if cfg["generator"] == "Compose-1":
        require(source.get("plan", {}).get("terrain"), "需要内河场地")
        axis = source["plan"]["terrain"]["axis"]
        for i, (_, tri, _) in enumerate(
            (
                row
                for row in meshes
                if row[0]["kind"] == "landing" or "landing" in row[0]["kind"]
            )
        ):
            xyz = tri.reshape(-1, 3)
            center = (xyz.min(0) + xyz.max(0)) / 2
            save(f"quay{i}", center, [17, -23, 14], 39)
            delta = np.array([0.0, -1.0, 0.0] if axis == "x" else [-1.0, 0.0, 0.0])
            center[2] = 1.65
            start = center + delta * (source["plan"]["terrain"]["waterM"] / 2 + 3.4)
            save(
                f"walk{i}",
                center + delta * 2 - [0, 0, 1.35],
                start - center - delta * 2 + [0, 0, 1.35],
                None,
            )
    else:
        obj, tri, _ = next(m for m in meshes if m[0]["kind"] == "floor")
        info = obj["geometry"]["landRegions"]
        spans = scene.assets[obj["assetRef"]].mesh["components"]["spans"]
        for k, (first, count) in spans.items():
            band = tri[first // 3 : (first + count) // 3]
            a, b, c = band.transpose(1, 0, 2)
            area = np.cross(b - a, c - a)[:, 2]
            centers = band.mean(axis=1)
            target = np.average(centers, weights=np.maximum(area, 0), axis=0)
            anchor = centers[
                np.argmin(
                    np.linalg.norm(centers[:, :2] - target[:2], axis=1)
                    + np.where(area > 0, 0, 1e6)
                )
            ]
            if k == "water":
                save("bend", anchor, [58, -93, 52], max(74, w * 0.34))
                save(
                    "channel",
                    anchor,
                    [85, -13, 53] if source["plan"]["axis"] == "x" else [13, -85, 53],
                    116,
                )
                continue
            stats = info["measurements"]["regions"][int(k[4:]) - 1]
            if stats.get("focusM"):
                anchor = stats["focusM"]
            save(k, anchor, [36, -51, 34], 74)
            if stats["use"] == "rock":
                save(
                    k + "-face", anchor, [w / 2 - anchor[0], d / 2 - anchor[1], 48], 68
                )
            if "trailViewM" in stats:
                eye, aim = map(np.array, stats["trailViewM"])
                save(k + "-trail", aim + [0, 0, 1.15], eye - aim + [0, 0, 0.5], None)
    (destination / "views.json").write_bytes(canonical(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    capture(args.project, args.output)
