"""RoomEvidence-1. Actual WIR poses, matched cameras and conservative 0.60 m access.

World ENU metres. A connected floor component proves travel from an edge
reservation, never the existence of an exterior door. Opaque entry ID buffer.
"""

from copy import deepcopy
from io import BytesIO

import numpy as np
from shapely import Point, box, union_all

from . import assetlib_scene as bridge
from . import primary_layout as layout
from . import primary_pair as pair
from .common import digest, require
from .projection import shade, view
from .scene import points, table, world

WIDTH = 0.60
CLEAR = "world envelope of keep_clear"


def surfaces(value, stock):
    from .assetlib_preview import _shade

    materials = table(value.data["materials"])
    matrices = world(value.data)
    for obj in value.data["objects"]:
        if not obj.get("assetRef"):
            continue
        mesh = value.assets[obj["assetRef"]].mesh
        xyz = points(matrices[obj["id"]], np.reshape(mesh["positions"], (-1, 3)))
        tri = xyz[np.reshape(mesh["indices"], (-1, 3))]
        overrides = obj["geometry"].get("partColors", {})
        colors = [
            materials[overrides.get(str(p["first"]), obj["materialSlots"][p["slot"]])][
                "baseColor"
            ][:3]
            for p in mesh["parts"]
        ]
        rgb = np.repeat(colors, [p["count"] // 3 for p in mesh["parts"]], axis=0)
        colors = shade(tri, rgb)
        bound = stock.get(obj["id"])
        if bound and bound[0] == obj["assetRef"] and "uv0" in mesh:
            uv = np.reshape(mesh["uv0"], (-1, 2))[
                np.reshape(mesh["indices"], (-1, 3))
            ].mean(1)
            normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            for part in mesh["parts"]:
                start = part["first"] // 3
                cut = slice(start, start + part["count"] // 3)
                colors[cut] = _shade(bound[1], part["slot"], uv[cut], normals[cut])
        yield obj, tri, colors


def current(value, rows, moves):
    """Re-read every world envelope from the trial, including the untouched pieces."""
    out = deepcopy(rows)
    scene = bridge.stamp(value)
    mats = world(value.data)
    objs = table(value.data["objects"])
    turns = {m["id"]: m["turn"] for m in moves}
    for k, r in out.items():
        ref = r["sourceMesh"]
        require(objs[r["owner"]]["assetRef"] == ref, "主体网格变更，旧观察无效")
        xyz = points(
            mats[r["owner"]], np.reshape(value.assets[ref].mesh["positions"], (-1, 3))
        )
        r["site"]["scene"] = scene
        r["boundsM"] = [xyz.min(0).tolist(), xyz.max(0).tolist()]
        r["sizeM"] = np.ptp(xyz, axis=0).round(6).tolist()
        r["front"] = pair.rotated(r["front"], turns.get(k, 0))
    return out


def threshold(site, protected):
    floor = np.array(site["boundsXY_M"]).reshape((2, 2))
    entries = []
    for p in protected:
        if (
            p["basis"] != CLEAR
            or p["minM"][2] > site["zM"] + 0.04
            or p["maxM"][2] < site["zM"] + 1.6
        ):
            continue
        zone = np.array([p["minM"][:2], p["maxM"][:2]])
        zone[0] = np.maximum(zone[0], floor[0])
        zone[1] = np.minimum(zone[1], floor[1])
        if min(zone[1] - zone[0]) < WIDTH:
            continue
        edges = np.argwhere(np.abs(zone - floor) < 0.012)
        if len(edges) != 1:
            continue
        end, axis = edges[0]
        origin = zone.mean(0)
        origin[axis] = floor[end, axis] + (1 - 2 * end) * (WIDTH / 2 + 0.01)
        entries.append(
            dict(
                zone=p["id"],
                startM=origin.tolist(),
                eye=[*origin.tolist(), site["zM"] + 1.55],
                aim=[*floor.mean(0).tolist(), site["zM"] + 0.95],
                hfov=88,
            )
        )
    return entries[0] if len(entries) == 1 else None


def access(area, rows, protected, camera):
    if not camera:
        return None
    z = next(iter(rows.values()))["site"]["zM"]
    blocks = [np.asarray(r["boundsM"]) for r in rows.values()]
    blocks.extend(
        np.asarray([s["minM"], s["maxM"]]) for s in protected if s["basis"] != CLEAR
    )
    radius = WIDTH / 2
    obstacles = [
        box(*low[:2], *high[:2]).buffer(radius, join_style="mitre")
        for low, high in blocks
        if high[2] > z + 0.04 and low[2] < z + 1.8
    ]
    free = area.buffer(-radius, join_style="mitre").difference(union_all(obstacles))
    origin = Point(camera["startM"])
    part = next(
        (
            p
            for p in getattr(free, "geoms", [free])
            if p.geom_type == "Polygon" and p.contains(origin)
        ),
        None,
    )
    result = {}
    for k, r in rows.items():
        bounds = np.array(r["boundsM"])[:, :2]
        sides = {}
        for j, side in enumerate(layout.SIDES):
            axis = j % 2
            pos = bounds.mean(0)
            pos[axis] = bounds[int(j < 2), axis] + (1 if j < 2 else -1) * (
                radius + 0.01
            )
            if part is not None and part.contains(Point(pos)):
                sides[side] = pos.round(4).tolist()
        result[k] = sides
    return dict(
        zone=camera["zone"],
        widthM=WIDTH,
        startM=camera["startM"],
        originFree=part is not None,
        standingM=result,
    )


def facts(value, rows, protected, camera):
    site = next(iter(rows.values()))["site"]
    route = (
        access(bridge._region(value, site), rows, protected, camera) if camera else None
    )
    data = layout.describe(value, rows)
    for k, r in rows.items():
        data[k].update(
            front=r["front"],
            frontSource=r.get("frontSource", "unverified"),
            objectId=r["owner"],
        )
        if r["sizeM"][2] < 0.04:
            data[k]["thinFloor"] = True
        if route:
            data[k]["reachable"] = list(route["standingM"][k])
    axes(data)
    return dict(scene=bridge.stamp(value), items=data, access=route)


LENSES = {
    "A": ("front", "S"),
    "B": ("north", "N"),
    "C": ("side", "E"),
    "D": ("west", "W"),
}


def face_views(value, rows, stock, k):
    """Cardinal cameras labelled by physical lens, never by a requested direction."""
    from PIL import Image, ImageDraw, ImageFont

    photos = layout.inspect(
        value,
        rows,
        key=k,
        stock=stock,
        views=[view for view, _ in LENSES.values()] + ["iso"],
        isolate=True,
    )
    data = profile(value, rows[k])
    readings = {}
    panels = []
    for j, (key, (_, face)) in enumerate(LENSES.items()):
        img = Image.open(BytesIO(photos[j]))
        if j % 2 == 0:
            pair_img = Image.new("RGB", (img.width * 2 + 4, img.height + 40), "#192733")
        dx = (j % 2) * (img.width + 4)
        pair_img.paste(img, (dx, 40))
        ImageDraw.Draw(pair_img).text(
            (dx + img.width // 2, 20),
            key,
            font=ImageFont.load_default(size=26),
            fill="white",
            anchor="mm",
        )
        if j % 2 == 1:
            buf = BytesIO()
            pair_img.save(buf, format="PNG")
            panels.append(buf.getvalue())
        readings[key] = dict(
            heightM=data["heightM"][face], upperSkin=data["upperSkin"][face]
        )
    return [*panels, photos[-1]], readings


def profile(value, row):
    low, high = np.asarray(row["boundsM"])
    xyz = points(
        world(value.data)[row["owner"]],
        np.reshape(value.assets[row["sourceMesh"]].mesh["positions"], (-1, 3)),
    )
    rel = (xyz - low) / (high - low)
    heights = {}
    for i, side in enumerate(layout.SIDES):
        pos = rel[:, i % 2]
        edge = pos >= 0.82 if i < 2 else pos <= 0.18
        heights[side] = round(float(xyz[edge, 2].max() - low[2]), 5)
    return dict(
        sizeM=row["sizeM"],
        heightM=heights,
        upperSkin=layout.describe(value, {"s": row})["s"]["upperSkin"],
    )


def axes(data):
    for k, row in data.items():
        row.pop("useSide", None)
        row.pop("firstAhead", None)
        if row["front"] not in tuple(layout.SIDES):
            continue
        j = layout.SIDES.index(row["front"])
        rear = layout.SIDES[(j + 2) % 4]
        row["useSide"] = dict(
            side=row["front"],
            gapM=row["gapM"][row["front"]],
            rear=rear,
            rearGapM=row["gapM"][rear],
        )
        if "reachable" in row:
            row["useSide"]["standingReachable"] = row["front"] in row["reachable"]
        candidates = []
        for key, other in data.items():
            if key == k or other.get("thinFloor"):
                continue
            rel = pair.relation(data, (k, key))[k]
            if rel["aligned"]:
                candidates.append((rel["axialGapM"], key))
        row["firstAhead"] = min(candidates)[1] if candidates else None


def regressions(before, after):
    problems = []
    for k, old in before["items"].items():
        new = after["items"][k]
        face = new["front"]
        if face in tuple(layout.SIDES) and old["front"] in tuple(layout.SIDES):
            gap = new["gapM"][face]
            if gap + 1e-5 < min(0.4, old["gapM"][old["front"]]):
                problems.append(f"{k} 使用侧只剩 {gap} 米")
            if old["front"] in old.get("reachable", []) and face not in new.get(
                "reachable", []
            ):
                problems.append(f"{k} 原使用侧可达，现 {face} 侧站位不可证")
        if (
            not old.get("thinFloor")
            and old.get("reachable")
            and not new.get("reachable")
        ):
            problems.append(f"{k} 原有到达路径全部丢失")
    return problems


def frames(value, rows, stock, camera, report):
    from PIL import Image

    views = layout.inspect(
        value,
        rows,
        stock=stock,
        views=("top", "iso") if camera else ("top", "iso", "reverse"),
    )
    if camera:
        rgb, ids = view(
            list(surfaces(value, stock)),
            camera["eye"],
            camera["aim"],
            width=720,
            hfov=camera["hfov"],
        )
        buf = BytesIO()
        Image.fromarray(rgb).save(buf, format="PNG")
        views.append(buf.getvalue())
        report["camera"] = camera
        report["entryPixels"] = {k: ids.get(r["owner"], 0) for k, r in rows.items()}
    report["frames"] = list(map(digest, views))
    return views


def compare(original, trial):
    from PIL import Image

    result = []
    for a, b in zip(original, trial, strict=True):
        left, right = Image.open(BytesIO(a)), Image.open(BytesIO(b))
        require(left.size == right.size, "比较视角尺寸不一致")
        panel = Image.new("RGB", (left.width * 2 + 4, left.height), (50, 50, 50))
        panel.paste(left, (0, 0))
        panel.paste(right, (left.width + 4, 0))
        buf = BytesIO()
        panel.save(buf, format="PNG")
        result.append(buf.getvalue())
    return result
