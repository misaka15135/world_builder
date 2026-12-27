"""Arrange-1. Refine explicit wall and bedside relations in local ENU metres.

Only independent floor-mounted furniture is considered. Each replacement is
atomic. A failed fit leaves all poses in that set untouched.
"""

import re
from math import pi

from . import seating

SIDES = ("north", "west", "south", "east")
BACKED = {"wardrobe", "bookcase", "studio_shelf", "double_bed", "single_bed"}
EDGE = BACKED | {"plant", "floor_lamp"}
WALL = re.compile(
    r"靠.{0,4}墙|沿.{0,4}墙|[东南西北]墙|墙边|贴墙|against.{0,15}wall|by the wall", re.I
)
WINDOW = re.compile(r"窗[旁边下]|靠窗|临窗|近窗|by the window", re.I)
EXCEPTION = re.compile(
    r"不要|不靠|别靠|远离|避开|不贴|不放|不沿|不要靠|离墙|距墙|away from|not against|\d+\s*(?:厘米|cm)",
    re.I,
)


def align(plan, specs, poses, window):
    from .plan import bounds

    if plan["environment"] != "indoor":
        return []
    size = plan["size"]
    groups = {}
    for key, item in specs.items():
        if item["mount"] != "floor" or len(item["features"]) != 1:
            continue
        tool = next(iter(item["features"]))
        if item["features"][tool] == 1:
            groups.setdefault(tool, []).append(key)
    beds = groups.get("double_bed", []) + groups.get("single_bed", [])
    stands = groups.get("nightstand", [])
    paired = (
        len(beds) == len(stands) == 1
        and len(poses[beds[0]]) == 1
        and len(poses[stands[0]]) == 2
    )
    report = []
    for tool, keys in groups.items():
        if tool not in EDGE:
            continue
        for key in keys:
            item = specs[key]
            text = item["name"] + " " + item.get("detail", "")
            if EXCEPTION.search(text):
                continue
            wall = bool(WALL.search(text))
            side = item["region"] if wall else window if WINDOW.search(text) else None
            if side not in SIDES or side == "south":
                continue
            cabinet = None
            if paired and key == beds[0]:
                note = specs[stands[0]].get("detail", "")
                if not EXCEPTION.search(note) and re.search(
                    r"两侧|左右|两边|各一|两旁|either side|both sides", note, re.I
                ):
                    cabinet = stands[0]
            batch = {key: []}
            if cabinet:
                batch[cabinet] = []
            occupied = [
                seating.box(specs[k], p)
                for k, rows in poses.items()
                if k not in batch
                for p in rows
            ]
            if aisle := bounds(plan):
                occupied.append(aisle)
            index = SIDES.index(side)
            axis = 0 if side in ("west", "east") else 1
            gap = 0.045 if wall else 0.24
            for old in poses[key]:
                # Furniture fronts face into the room, perpendicular to their backing wall.
                pose = list(old)
                if tool in BACKED:
                    pose[3] = index * pi / 2
                box = seating.box(item, pose)
                half = (box[axis + 3] - box[axis]) / 2
                pose[axis] = (
                    size[axis] - half - gap if side in ("north", "east") else half + gap
                )
                batch[key].append(pose)
                if cabinet:
                    sw, sd, _ = specs[cabinet]["size"]
                    offset = item["size"][0] / 2 + 0.06 + sw / 2
                    for sign in (-1, 1):
                        companion = pose.copy()
                        companion[1 - axis] += sign * offset
                        companion[axis] = (
                            size[axis] - sd / 2 - gap
                            if side in ("north", "east")
                            else sd / 2 + gap
                        )
                        batch[cabinet].append(companion)
            ok = True
            for k, rows in batch.items():
                for n, p in enumerate(rows):
                    rect = seating.box(specs[k], p)
                    if not (
                        seating.allowed(specs[k], p, size, n)
                        and seating.fits(rect, size, occupied)
                    ):
                        ok = False
                        break
                    occupied.append(rect)
            if ok:
                poses.update(batch)
            report.append(
                dict(items=list(batch), side=side, fitted=ok, requestedGapM=gap)
            )
    return report
