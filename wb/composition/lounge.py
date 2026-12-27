"""Arrange-1. A single seating area, local ENU metres, front along local −Y.

The rug is a level static supporting surface. Its center anchor and the table's
base must coincide. No flexible contact, furniture physics or walking simulation.
"""

from math import pi

import numpy as np

from wb.common import require, vector
from wb.scene import table, world

from . import seating

GUIDE = """ 有一张双人沙发和茶几或地毯时，默认在沙发正前方居中铺毯、将茶几置于足够大的毯面上。仅当原话要求独立摆放、错开或不叠置时在 zones 同级交 lounge=false。沙发朝向按实际需求确定，架设区靠墙时朝向室内。"""


def suite(specs):
    result = {}
    for k, obj in specs.items():
        for feature in ("loveseat", "area_rug", "coffee_table"):
            if obj.get("features") == {feature: 1}:
                if feature in result or obj["count"] != 1 or obj["mount"] != "floor":
                    return {}
                result[feature] = k
    return result if "loveseat" in result and len(result) > 1 else {}


def fit(plan, specs, zones, occupied):
    if plan.get("environment") != "indoor" or not (keys := suite(specs)):
        return {}
    sofa = keys["loveseat"]
    rug = keys.get("area_rug")
    coffee = keys.get("coffee_table")
    for k in keys.values():
        zone = zones[k]
        require(
            isinstance(zone, list)
            and len(zone) == 6
            and vector(zone[:4], 4, 0, 100)
            and type(zone[4]) is int
            and zone[4] == 1
            and zone[5] in ("south", "north", "east", "west", "center"),
            k + " 单件布局需列数 1 和有效朝向",
        )
    if (
        rug
        and coffee
        and any(specs[rug]["size"][i] < specs[coffee]["size"][i] + 0.08 for i in (0, 1))
    ):
        return {}
    if rug and specs[rug]["size"][2] > 0.06:
        return {}
    size = plan["size"]
    w, d = size[:2]
    region = specs[sofa]["region"]
    face = zones[sofa][5]
    if face == "center":
        face = {"west": "east", "north": "south", "east": "west", "south": "north"}.get(
            region, "south"
        )
    index = ("south", "east", "north", "west").index(face)
    fx, fy = ((0, -1), (1, 0), (0, 1), (-1, 0))[index]
    yaw = index * pi / 2
    half = specs[sofa]["size"][1] / 2
    table_offset = half + 0.39 + (specs[coffee]["size"][1] / 2 if coffee else 0)
    rug_offset = half + 0.12 + (specs[rug]["size"][1] / 2 if rug else 0)
    if coffee and rug:
        table_offset = min(
            rug_offset,
            max(
                table_offset,
                rug_offset
                - (specs[rug]["size"][1] - specs[coffee]["size"][1]) / 2
                + 0.05,
            ),
        )
    x, y = zones[sofa][:2]
    if region in ("free", "center"):
        x, y = (
            x if not fx else (max(x, 69) if fx < 0 else min(x, 31)),
            y if not fy else (max(y, 69) if fy < 0 else min(y, 31)),
        )
    bx, by = x * w / 100, y * d / 100
    # Fit the full composition before any unrelated lamp or plant takes that space.
    for delta in (0, -0.12, 0.12, -0.28, 0.28, -0.52, 0.52, -0.82, 0.82, -1.16, 1.16):
        sx, sy = bx + delta * fx, by + delta * fy
        poses = {sofa: [sx, sy, 0, yaw]}
        if rug:
            poses[rug] = [sx + fx * rug_offset, sy + fy * rug_offset, 0, yaw]
        if coffee:
            poses[coffee] = [
                sx + fx * table_offset,
                sy + fy * table_offset,
                specs[rug]["size"][2] if rug else 0,
                yaw,
            ]
        boxes = []
        for k, pose in poses.items():
            bounds = seating.box(specs[k], pose)
            if not seating.allowed(specs[k], pose, size, 0) or not seating.fits(
                bounds, size, [*occupied, *boxes]
            ):
                break
            boxes.append(bounds)
        else:
            occupied.extend(boxes)
            return {k: [pose] for k, pose in poses.items()}
    return {}


def bind(value, specs, ids):
    keys = suite(specs)
    if "area_rug" not in keys or "coffee_table" not in keys:
        return
    rug = keys["area_rug"]
    coffee = keys["coffee_table"]
    objects = table(value.data["objects"])
    owner = objects[ids[rug][0]]
    item = objects[ids[coffee][0]]
    transform = world(value.data)
    point = (np.linalg.inv(transform[owner["id"]]) @ transform[item["id"]])[:3, 3]
    if point[2] < 1e-6:
        return
    require(abs(point[2] - specs[rug]["size"][2]) < 1e-6, "茶几底部必须接触毯面")
    owner["anchors"] = {"table": point.round(7).tolist()}
    value.data["relations"].append(
        dict(
            id="rug_support",
            type="supported_by",
            objectId=item["id"],
            hostId=owner["id"],
            anchor="table",
        )
    )
