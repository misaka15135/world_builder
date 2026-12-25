"""Planting-1. Growth habits on bounded beds, static local ENU geometry in metres."""

import math
from collections import Counter

from .common import require

GUIDE = """ 对 crop、orchard 须按作物的生长方式额外给出 habit，取 row 地表成垄、bush 低矮灌丛、tree 成行独立乔木、cordon 沿水平线牵引的藤本、climber 沿垂线攀缘的高架作物。依据本区作物与支撑形式判断，不要把所有园地都种成乔木。仅 tree 用 trees 指明树型。bush、cordon、climber 另给 heightM（0.3 至 8 米的数，架高至少1米），rows 表示期望行数。例如 {"habit":"cordon","heightM":1.8,"trees":"none","density":0.4,"rocks":0,"rows":5,"path":false}。水田及非农用地不填 habit。"""
TRAINED = ("cordon", "climber")
HABITS = ("row", "tree", "bush", *TRAINED)


def validate(detail, use):
    if use not in ("crop", "orchard"):
        require(not detail.get("habit"), "只有旱作地与园地可选 habit")
        return detail
    habit = detail.get("habit")
    require(
        habit in HABITS,
        "作物需确定生长方式 habit，选 row、tree、bush、cordon 或 climber",
    )
    if habit in TRAINED or habit == "bush":
        h = detail.get("heightM")
        require(
            type(h) in (float, int) and (0.3 if habit == "bush" else 1) <= h <= 8,
            "请给出 heightM，灌木 0.3 至 8 米，藤架 1 至 8 米",
        )
    return detail


def specialized(detail):
    return detail.get("habit") in (*TRAINED, "bush")


def rows(mesh, rng, detail, at, width, length, desired):
    """Sample the same bed map as soil. Split rails at the middle terrain knot."""
    habit, height = detail["habit"], detail["heightM"]
    trained = habit in TRAINED
    across = min(desired, max(1, int(width / (2.2 if trained else 1.4))))
    stats = Counter(plantingRows=across)
    radius = min(width / across * 0.32, height * 0.48, 0.64)
    segments = 2 * min(6, max(1, math.ceil(length / (11 if trained else 6))))
    for i in range(across):
        u = (i + 0.5) / across
        line = [at(u, 0.06 + 0.88 * j / segments) for j in range(segments + 1)]
        if trained:
            for x, y, z in line:
                mesh.box("walnut", (x, y, z + height * 0.5), (0.12, 0.12, height))
                stats["trellisPosts"] += 1
        for a, b in zip(line, line[1:]):
            x, y, z = [(p + q) / 2 for p, q in zip(a, b)]
            span = math.dist(a, b)
            angle = math.atan2(b[1] - a[1], b[0] - a[0])
            if trained:
                for ratio in (0.48, 0.96) if habit == "cordon" else (0.98,):
                    mesh.beam(
                        "oak",
                        (*a[:2], a[2] + height * ratio),
                        (*b[:2], b[2] + height * ratio),
                        0.075,
                    )
                stats["trellisLengthM"] += span
            tint = rng.choice(("leaf", "grass", "olive"))
            if habit == "climber":
                n = max(1, min(4, round(span / 1.8)))
                for j in range(n):
                    t = (j + 0.5) / n
                    p, q, r = [v + (w - v) * t for v, w in zip(a, b)]
                    mesh.box(
                        "oak", (p, q, r + height * 0.49), (0.05, 0.05, height * 0.98)
                    )
                    mesh.ball(
                        tint,
                        (p, q, r + height * 0.52),
                        [min(radius, span / n * 0.36)] * 2 + [height * 0.48],
                        5,
                    )
                    stats["climbingPlants"] += 1
            elif habit == "cordon":
                mesh.beam("walnut", (x, y, z), (x, y, z + height * 0.73), 0.085)
                mesh.box(
                    tint,
                    (x, y, z + height * 0.71),
                    (span * 0.97, radius * 1.4, height * rng.uniform(0.38, 0.54)),
                    angle,
                )
                stats["trainedVines"] += 1
            else:
                from .parametric.kit import rot

                h = height * rng.uniform(0.82, 1)
                mesh.ball(
                    tint,
                    (x, y, z + 0.48 * h),
                    [span * 0.49, radius, h * 0.51],
                    6,
                    angle=rot(angle),
                )
                stats["cropBushes"] += 1
    if trained:
        stats["trellisLengthM"] = round(stats["trellisLengthM"], 3)
    return stats
