"""GameRuntime-1. Index a static glTF scene for game engine import.

Right-handed metres. +X east, +Y up, -Z north. Cells are a broad-phase
index, not streamed geometry. All node indices refer to the enclosing glTF.
"""

import math
from collections import defaultdict

import numpy as np

from wb.scene import points, table, world

from .proof import CLEARANCE

CELL = 96


def to_gltf(p):
    return [p[0], p[2], -p[1]]


def manifest(value):
    data = value.data
    g = data["settings"]["gameMap"]
    by_id = table(data["objects"])
    ids = {key: i for i, key in enumerate(sorted(by_id))}
    matrices = world(data)
    # Grid keys use east and north so tile addresses remain non-negative.
    tiles = defaultdict(list)
    global_nodes = []
    proxies = []
    geometry = {}
    for key, i in ids.items():
        o = by_id[key]
        ref = o["assetRef"]
        if not ref:
            continue
        kind = o["kind"]
        if ref not in geometry:
            geometry[ref] = np.reshape(value.assets[ref].mesh["positions"], (-1, 3))
        vertices = points(matrices[key], geometry[ref])
        a, b = vertices.min(0), vertices.max(0)
        # Outward quantization keeps millimetre precision and conservative extents.
        lo, hi = np.floor(a * 1000) / 1000, np.ceil(b * 1000) / 1000
        lower = [lo[0], lo[2], -hi[1]]
        upper = [hi[0], hi[2], -lo[1]]
        shape = "box"
        if kind in (
            "floor",
            "item_viaduct",
            "item_bridge",
            "item_spire",
            "item_crane",
            "item_precinctGate",
            "item_precinctTower",
        ):
            shape = "mesh"
        if kind == "floor" and "water" in o["materialSlots"]:
            shape = "water"
        if kind in ("item_scrub", "item_boat"):
            shape = "visual"
        if kind in ("item_palm", "item_oak", "item_pine"):
            shape = "trunk"
        entry = dict(node=i, kind=kind, shape=shape, minM=lower, maxM=upper)
        recipe = o["geometry"].get("architecture", {})
        if recipe.get("infill"):
            # An enclosing box would close the new opening and every room.
            entry.update(
                shape="mesh",
                levels=recipe["plan"]["levels"],
                pitchM=recipe["evidence"]["pitchM"],
            )
            if door := recipe["retained"]["infill"].get("doorM"):
                entry["entranceM"] = [
                    to_gltf(p.tolist()) for p in points(matrices[key], door)
                ]
        if shape == "trunk":
            entry["radiusM"] = round(max(0.14, min(0.65, (hi[0] - lo[0]) * 0.052)), 3)
        proxies.append(entry)
        if kind in ("floor", "item_viaduct", "item_bridge"):
            global_nodes.append(i)
            continue
        for x in range(math.floor(lo[0] / CELL), math.floor(hi[0] / CELL) + 1):
            for n in range(math.floor(lo[1] / CELL), math.floor(hi[1] / CELL) + 1):
                tiles[(x, n)].append(i)
    routes = [
        dict(
            r,
            pointsM=[to_gltf(p) for p in r["pointsM"]],
            widthM=CLEARANCE[r["mode"]][0],
            headM=CLEARANCE[r["mode"]][1],
        )
        for r in g["routes"]
    ]
    roads = [dict(r, pointsM=[to_gltf(p) for p in r["pointsM"]]) for r in g["roads"]]
    places = [
        dict(
            p,
            node=ids[p["object"]],
            pointM=to_gltf(p["pointM"]),
            lookAtM=to_gltf(p["lookAtM"]),
        )
        for p in g["places"]
    ]
    return dict(
        version="GameRuntime-1",
        source=g["version"],
        units="m",
        axes="RH +X east, +Y up, -Z north",
        name=g["name"],
        time=g["time"],
        theme=g["theme"],
        sizeEastNorthM=g["sizeM"],
        spawnM=to_gltf(g["spawnM"]),
        places=places,
        routes=routes,
        roads=roads,
        grid=dict(
            cellM=CELL,
            always=global_nodes,
            cells=[
                dict(east=x, north=z, nodes=nodes)
                for (x, z), nodes in sorted(tiles.items())
            ],
        ),
        colliders=proxies,
        limits="Static outdoor world. World AABBs and suggested collider types. No physics, navmesh, AI or streaming runtime.",
    )
