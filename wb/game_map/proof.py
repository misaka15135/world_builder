"""MapAccess-1. WIR-C2 ENU metre inspection of static routes against final meshes.

Support is sampled at most 1.8 m apart in three longitudinal tracks. Independent
swept-path tests check scenery boxes and overhead crossings. No vehicle dynamics.
"""

import math
from collections import Counter

import numpy as np
import shapely as sh

from wb.common import number, require, vector

from . import VERSION
from .plan import title

CLEARANCE = {"walk": (0.9, 1.95), "drive": (2.5, 3.5), "ride": (1.5, 2.85)}
TOLERANCE = 0.085


def _chain(points, dimension, limits):
    return (
        isinstance(points, list)
        and 2 <= len(points) <= limits
        and all(vector(p, dimension) for p in points)
    )


def validate(game, settings):
    require(
        isinstance(game, dict)
        and game.get("version") == VERSION
        and title(game.get("name"))
        and game.get("theme") in ("harbor", "frontier", "neon", "custom")
        and game.get("time") in ("day", "night", "sunset")
        and vector(game.get("sizeM"), 2, 320, 1600)
        and game["sizeM"] == settings["sizeM"][:2]
        and vector(game.get("spawnM")),
        "地图坐标、时段或版本无效",
    )
    profile = game.get("verticalProfileM")
    require(
        _chain(profile, 2, 20)
        and all(
            a[0] < b[0] and abs(a[1] - b[1]) <= 0.175 * (b[0] - a[0])
            for a, b in zip(profile, profile[1:])
        ),
        "台地高程或坡度无效",
    )
    for key, n in (("roads", 600), ("water", 32), ("routes", 16), ("places", 24)):
        require(
            isinstance(game.get(key), list) and len(game[key]) <= n,
            "地图明细错误 " + key,
        )
        if key in ("routes", "places"):
            require(
                game[key]
                and all(
                    isinstance(a, dict) and title(a.get("name")) and title(a.get("id"))
                    for a in game[key]
                )
                and len(set(a["id"] for a in game[key])) == len(game[key]),
                "路线或地点标识无效",
            )
    require(
        all(_chain(p, 2, 2048) and len(p) >= 3 for p in game["water"]), "水面多边形无效"
    )
    require(
        game["roads"]
        and all(
            isinstance(a, dict)
            and _chain(a.get("pointsM"), 3, 128)
            and number(a.get("widthM"), 1, 42)
            and a.get("kind")
            in ("avenue", "street", "trail", "alley", "viaduct", "bridge")
            for a in game["roads"]
        ),
        "道路数据无效",
    )
    require(
        game.get("focus", game["places"][0]["id"]) in {p["id"] for p in game["places"]},
        "地图缺少指定的首选观察点",
    )
    require(
        all(
            vector(p.get("pointM"))
            and vector(p.get("lookAtM"))
            and title(p.get("object"))
            for p in game["places"]
        ),
        "地标观察点缺失",
    )
    total = 0
    for route in game["routes"]:
        require(
            _chain(route.get("pointsM"), 3, 600)
            and route.get("mode") in tuple(CLEARANCE)
            and type(route.get("loop")) is bool
            and number(route.get("lengthM"), 1, 60000),
            "路线数据无效",
        )
        p = np.array(route["pointsM"])
        delta = np.diff(p, axis=0)
        horizontal = np.linalg.norm(delta[:, :2], axis=1)
        length = np.linalg.norm(delta, axis=1).sum()
        require(
            (p >= 0).all()
            and (p <= settings["sizeM"]).all()
            and horizontal.min() > 0.001
            and abs(length - route["lengthM"]) < 0.015
            and (not route["loop"] or np.array_equal(p[0], p[-1])),
            "路线长度、边界或闭合校验失败 " + route["name"],
        )
        total += length
    require(
        total <= 90000 and any(a["loop"] for a in game["routes"]),
        "地图缺少闭合路线或路线过长",
    )


def sample(path, width, profile):
    start, end = path[:-1], path[1:]
    diff = end - start
    steps = np.ceil(np.linalg.norm(diff, axis=1) / 1.8).astype(int)
    centre = np.concatenate(
        [
            a + np.arange(n + 1)[:, None] * (b - a) / n
            for a, b, n in zip(start, end, steps)
        ]
    )
    tangent = diff[:, :2] / np.linalg.norm(diff[:, :2], axis=1)[:, None]
    lateral = np.repeat(
        tangent[:, ::-1] * [-0.5 * width, 0.5 * width], steps + 1, axis=0
    )
    lateral = np.column_stack((lateral, np.zeros(len(lateral))))
    left, right = centre + lateral, centre - lateral
    if profile:
        y, z = np.asarray(profile).T
        for flank in (left, right):
            flank[:, 2] += np.interp(flank[:, 1], y, z) - np.interp(centre[:, 1], y, z)
    return np.concatenate((centre, left, right))


class Surface:
    def __init__(self, scene, vertices, *, bounds=None):
        tops = []
        self.items = []
        self.keys = []
        self.overhead = []
        self.gates = set()
        self.quantities = Counter()
        self.water = 0.0
        self.relief = []
        for o in scene.data["objects"]:
            key, kind = o["id"], o["kind"]
            if key not in vertices:
                continue
            points = vertices[key]
            if kind in ("floor", "item_viaduct", "item_bridge"):
                mesh = scene.assets[o["assetRef"]].mesh
                tri = points[np.reshape(mesh["indices"], (-1, 3))]
                a, b, c = tri.transpose(1, 0, 2)
                normal = np.cross(b - a, c - a)
                slope = normal[:, 2] > 0.82 * np.linalg.norm(normal, axis=1)
                if kind != "item_bridge":
                    tops.append(tri[slope])
                if kind != "floor":
                    self.overhead.append((key, tri))
                else:
                    mats = np.repeat(
                        [
                            o["materialSlots"][p["slot"]] == "water"
                            for p in mesh["parts"]
                        ],
                        [p["count"] // 3 for p in mesh["parts"]],
                    )
                    self.water += float(normal[slope & mats, 2].sum()) / 2
                    self.relief.extend(
                        (float(tri[slope, :, 2].min()), float(tri[slope, :, 2].max()))
                    )
            else:
                if kind == "item_precinctGate":
                    mesh = scene.assets[o["assetRef"]].mesh
                    tri = points[np.reshape(mesh["indices"], (-1, 3))]
                    self.overhead.append((key, tri))
                    self.gates.add(len(self.keys))
                self.keys.append(key)
                box = (
                    bounds[key]
                    if bounds is not None
                    else (points.min(0), points.max(0))
                )
                self.items.append(np.hstack(box))
            self.quantities[kind.removeprefix("item_")] += 1
        require(tops and self.items, "地图缺少可通行的实建地表或地物")
        self.items = np.array(self.items)
        self.obstacles = sh.STRtree(sh.box(*self.items[:, [0, 1, 3, 4]].T))
        self.tris = np.vstack(tops)
        self.index = sh.STRtree(sh.polygons(self.tris[:, :, :2]))
        self.structures = []
        for key, tri in self.overhead:
            lo, hi = tri.min(1), tri.max(1)
            self.structures.append(
                (
                    key,
                    lo,
                    hi,
                    sh.STRtree(sh.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1])),
                )
            )

    def support(self, samples):
        # Use actual triangle barycentrics to avoid treating a full object box as a road.
        idx, tri = self.index.query(sh.points(samples[:, :2]))
        a, b, c = self.tris[tri].transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        uv = samples[idx, :2] - a[:, :2]
        u = (uv[:, 0] * (c[:, 1] - a[:, 1]) - uv[:, 1] * (c[:, 0] - a[:, 0])) / normal[
            :, 2
        ]
        v = ((b[:, 0] - a[:, 0]) * uv[:, 1] - (b[:, 1] - a[:, 1]) * uv[:, 0]) / normal[
            :, 2
        ]
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        inside = (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1.0000001)
        diffs = np.full(len(samples), np.inf)
        np.minimum.at(diffs, idx[inside], abs(z[inside] - samples[idx[inside], 2]))
        return diffs

    def clear(self, path, width, height):
        areas = sh.buffer(
            sh.linestrings(np.stack((path[:-1, :2], path[1:, :2]), axis=1)),
            width * 0.5 + 0.003,
        )
        bot = np.minimum(path[:-1, 2], path[1:, 2]) + 0.05
        top = np.maximum(path[:-1, 2], path[1:, 2]) + height
        for name, lo, hi, index in [
            (None, self.items[:, :3], self.items[:, 3:], self.obstacles),
            *self.structures,
        ]:
            i, j = index.query(areas, predicate="intersects")
            bad = np.flatnonzero((hi[j, 2] > bot[i]) & (lo[j, 2] < top[i]))
            if name is None and self.gates:
                bad = [b for b in bad if j[b] not in self.gates]
            if len(bad):
                return name or self.keys[j[bad[0]]]
        return None


def inspect(value, vertices, *, bounds=None):
    from .survey import survey

    cfg = value.data["settings"]
    game = cfg.get("gameMap")
    validate(game, cfg)
    surface = Surface(value, vertices, bounds=bounds)
    # The route can remain usable while an edited building is floating above it.
    # Check a low contact vertex against real ground, plinth or water geometry.
    feet = np.array(
        [vertices[key][np.argmin(vertices[key][:, 2])] for key in surface.keys]
    )
    errors = surface.support(feet)
    bad = np.argmax(errors)
    require(errors[bad] <= TOLERANCE, "地物未接触承载面 " + surface.keys[bad])
    routes = []
    visit = set()
    for route in game["routes"]:
        path = np.array(route["pointsM"])
        width, height = CLEARANCE[route["mode"]]
        samples = sample(
            path, width, game["verticalProfileM"] if route["id"] != "high" else None
        )
        gaps = surface.support(samples)
        worst = np.argmax(gaps)
        require(
            gaps[worst] <= TOLERANCE,
            f"路线缺少地面支撑 {route['name']} · {samples[worst].round(2).tolist()}",
        )
        obstacle = surface.clear(path, width, height)
        require(obstacle is None, f"路线净空受阻 {route['name']} · {obstacle}")
        delta = np.diff(path, axis=0)
        grade = float((abs(delta[:, 2]) / np.linalg.norm(delta[:, :2], axis=1)).max())
        require(grade <= 0.175, "地图路线坡度过大")
        via = []
        for place in game["places"]:
            distances = np.linalg.norm(path - place["pointM"], axis=1)
            if distances.min() <= 0.01:
                via.append((int(distances.argmin()), place["name"]))
                visit.add(place["id"])
        routes.append(
            dict(
                id=route["id"],
                name=route["name"],
                mode=route["mode"],
                loop=route["loop"],
                lengthM=route["lengthM"],
                stops=[name for _, name in sorted(via)],
                widthM=width,
                headM=height,
                maxGrade=round(grade, 4),
                samples=len(samples),
                maxStepM=round(float(gaps[worst]), 4),
                clear=True,
            )
        )
    stations = []
    for place in game["places"]:
        key = place["object"]
        require(
            key in vertices and place["id"] in visit,
            "路线没有抵达指定地标 " + place["name"],
        )
        obj = vertices[key]
        lo, hi = bounds[key] if bounds is not None else (obj.min(0), obj.max(0))
        aim = np.array(place["lookAtM"])
        require(
            (lo - 0.5 <= aim).all() and (hi + 0.5 >= aim).all(),
            "观察目标已偏离地标 " + place["name"],
        )
        coast = min(
            (sh.box(*lo[:2], *hi[:2]).distance(sh.Polygon(w)) for w in game["water"]),
            default=None,
        )
        stations.append(
            dict(
                name=place["name"],
                id=key,
                role=place["id"],
                shoreDistanceM=round(coast, 1) if coast is not None else None,
                atM=((lo[:2] + hi[:2]) / 2).round(2).tolist(),
                sizeM=(hi - lo).round(2).tolist(),
                fromM=place["pointM"],
                distanceM=round(math.dist(aim[:2], place["pointM"][:2]), 2),
            )
        )
    require(
        any(np.allclose(game["spawnM"], p["pointM"]) for p in game["places"]),
        "起点不在地标观察位",
    )
    return dict(
        version="MapAccess-1",
        **survey(value, vertices, game),
        routes=routes,
        places=stations,
        contacts=len(errors),
        maxContactErrorM=round(float(errors[bad]), 5),
        waterM2=round(surface.water, 1),
        counts=dict(surface.quantities),
        surfaceReliefM=round(max(surface.relief) - min(surface.relief), 2),
        limits="按实建三角面每隔至多1.8米抽测中心与两侧支承，按连续线段与地物包围盒检查静态净空。未模拟转弯半径、车辆物理或行人行为。",
    )
