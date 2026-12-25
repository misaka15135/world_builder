"""StreetViews-1. WIR-C2 ENU metres. Street-level perspective, fixed daytime light."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from wb import VERSION
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.scene import points, world
from wb.urban.observer import paint, png


def clip(tri, colors, near=0.17):
    """Cut crossing faces at the near plane without losing the triangles underfoot."""
    mask = tri[:, :, 2] >= near
    keep = mask.all(axis=1)
    pieces = []
    tint = []
    for i in np.flatnonzero(mask.any(axis=1) & ~keep):
        polygon = []
        for j in range(3):
            a, b = tri[i, j - 1], tri[i, j]
            if mask[i, j - 1] != mask[i, j]:
                polygon.append(a + (b - a) * ((near - a[2]) / (b[2] - a[2])))
            if mask[i, j]:
                polygon.append(b)
        for j in range(2, len(polygon)):
            pieces.append([polygon[0], polygon[j - 1], polygon[j]])
            tint.append(colors[i])
    if not pieces:
        return tri[keep], colors[keep]
    return np.concatenate((tri[keep], pieces)), np.concatenate((colors[keep], tint))


def surfaces(scene):
    mats = {m["id"]: m for m in scene.data["materials"]}
    matrices = world(scene.data)
    for o in scene.data["objects"]:
        if not o["assetRef"]:
            continue
        m = scene.assets[o["assetRef"]].mesh
        xyz = points(matrices[o["id"]], np.asarray(m["positions"]).reshape(-1, 3))
        tri = xyz[np.asarray(m["indices"]).reshape(-1, 3)]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        diffuse = np.maximum(
            0,
            n
            @ np.array([-0.42, -0.55, 0.72])
            / np.maximum(np.linalg.norm(n, axis=1), 1e-9),
        )
        overrides = o["geometry"].get("partColors", {})
        colors = [
            mats[overrides.get(str(p["first"]), o["materialSlots"][p["slot"]])][
                "baseColor"
            ][:3]
            for p in m["parts"]
        ]
        rgb = np.repeat(colors, [p["count"] // 3 for p in m["parts"]], axis=0)
        lit = np.clip(rgb * (0.55 + 0.72 * diffuse[:, None]), 0, 1)
        yield o, tri, ((lit ** (1 / 2.2)) * 255).astype(np.uint8)


def view(meshes, eye, aim, width=720, hfov=78, span=None):
    height = round(width * 0.60)
    ids = np.zeros((height, width), dtype=np.int32)
    depth = np.full_like(ids, -np.inf, dtype=float)
    glow = np.zeros_like(ids, dtype=bool)
    rgb = np.empty((height, width, 3), dtype=np.uint8)
    rgb[:] = [184, 214, 235]
    direction = np.subtract(aim, eye, dtype=float)
    direction /= np.linalg.norm(direction)
    right = np.cross(direction, [0, 0, 1])
    if np.linalg.norm(right) < 1e-7:
        right = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right)
    basis = np.stack([right, np.cross(right, direction), direction], axis=1)
    for i, (_, tri, colors) in enumerate(meshes, 1):
        frame = (tri - eye) @ basis
        if span:
            frame[:, :, :2] *= width / span
            frame[:, :, 2] *= -1
        else:
            frame, colors = clip(frame, colors)
            if not len(frame):
                continue
            frame[:, :, 2] = 1 / frame[:, :, 2]
            frame[:, :, :2] *= (
                frame[:, :, 2:] * width / (2 * np.tan(np.radians(hfov / 2)))
            )
        frame[:, :, :2] += [width / 2, height / 2]
        paint(frame, colors, i, depth, rgb, ids, glow, np.zeros(len(colors), bool))
    counts = np.bincount(ids.ravel())
    return rgb[::-1], {
        meshes[i - 1][0]["id"]: int(counts[i]) for i in np.flatnonzero(counts) if i
    }


def road_height(meshes, xy):
    z = []
    for obj, tri, _ in meshes:
        if obj["kind"] not in ("road", "bridge", "floor"):
            continue
        a, b, c = tri.transpose(1, 0, 2)
        u, v, w = b - a, c - a, xy - a[:, :2]
        det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        take = det > 1e-9
        safe = np.where(take, det, 1)
        r = (w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0]) / safe
        s = (u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]) / safe
        hits = take & (r >= -1e-6) & (s >= -1e-6) & (r + s <= 1.000001)
        if hits.any():
            z.append(float((a[:, 2] + u[:, 2] * r + v[:, 2] * s)[hits].max()))
    return max(z, default=0.0)


def capture(source, destination, span=100):
    doc, scene = ProjectFile(source).read()
    require(scene is not None, "需要已提交场景")
    s = scene.data
    cfg = s["settings"]["parametric"]
    require(s["settings"]["generator"] == "Compose-1", "目前只支持 Compose-1")
    meshes = list(surfaces(scene))
    matrices = world(s)
    w, d, h = s["settings"]["sizeM"]
    network = cfg.get("network") or {}
    link = next(iter(network.get("links", [])), {})
    horizontal = link.get("axis", "x") == "x"
    cross = link.get("offsetM", d / 2 if horizontal else w / 2)
    if network.get("version") == "StreetBlock-1" and not horizontal:
        cross = w - cross
    destination.mkdir(parents=True, exist_ok=False)
    manifest = dict(
        tool="StreetViews-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        axes=doc["axes"],
        units=doc["units"],
        spanM=span,
        siteM=[w, d, h],
        topExceedsFrame=w > span or d > span * 0.60,
        views={},
    )

    def save(name, eye, aim, ortho=False):
        rgb, counts = view(
            meshes, eye, aim, width=960 if ortho else 720, span=span if ortho else None
        )
        manifest["views"][name] = dict(
            eyeM=list(eye),
            aimM=list(aim),
            hfovDeg=None if ortho else 78,
            visiblePixels=counts,
        )
        (destination / (name + ".png")).write_bytes(png(rgb))

    save("plan", [w / 2, d / 2, h + 100], [w / 2, d / 2, 0], True)
    save("overview", [w / 2 + 42, d / 2 - 80, 58], [w / 2, d / 2, 3], True)
    for j, fraction in enumerate((0.08, 0.37, 0.68), 1):
        from wb.composition.block import offset

        path = network.get("path")
        u = (w if horizontal else d) * fraction
        drift = offset(path, u)
        shift = offset(path, u + 15) - drift
        xy = [u, cross + drift] if horizontal else [cross - drift, u]
        eye = [*xy, road_height(meshes, xy) + 1.65]
        save(
            f"street{j}",
            eye,
            np.add(eye, [15, shift, 0.9] if horizontal else [-shift, 15, 0.9]),
        )
    buildings = [o for o, _, _ in meshes if "architecture" in o["geometry"]]
    freq = Counter(o["kind"] for o in buildings)
    lots = {r.get("objectId"): r for r in cfg.get("design", {}).get("lots", [])}
    shops = [
        o
        for o in buildings
        if o["geometry"]["architecture"].get("streetFront", {}).get("mode")
        in ("retail", "work")
    ]
    for label, items in (
        ("row", [o for o in buildings if freq[o["kind"]] > 1]),
        ("focus", [o for o in buildings if freq[o["kind"]] == 1] or shops),
    ):
        if not items:
            continue
        o = items[0]
        _, depth, _ = o["geometry"]["architecture"]["sizeM"]
        eye, aim = points(
            matrices[o["id"]],
            np.array([[-2, -depth / 2 - 10, 1.65], [0, -depth / 2, 3.4]]),
        )
        save(label, eye, aim)
        manifest["views"][label]["target"] = o["id"]
        if label == "focus":
            eye, aim = points(
                matrices[o["id"]],
                np.array([[2, depth / 2 + 10, 1.65], [0, depth / 2, 3.4]]),
            )
            save("back", eye, aim)
            manifest["views"]["back"]["target"] = o["id"]
    manifest["buildings"] = []
    for o in buildings:
        a = o["geometry"]["architecture"]
        r = lots.get(o["id"], {})
        form = [
            a["sizeM"],
            a["plan"]["levels"],
            a["plan"]["roof"],
            a["plan"]["bays"],
            a.get("streetFront", {}).get("mode", "plain"),
            r.get("gate"),
            r.get("wing"),
            r.get("hand") if r.get("wing") in ("pergola", "bay") else None,
        ]
        manifest["buildings"].append(
            dict(
                id=o["id"],
                kind=o["kind"],
                form=form,
                asset=o["assetRef"],
                centerM=o["transform"]["translationM"],
            )
        )
    (destination / "views.json").write_bytes(canonical(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--span", type=float, default=100)
    capture(**vars(parser.parse_args()))
