"""Compose-1 viewing suggestions, root ENU metres. No navigation guarantees."""

import numpy as np

from . import block, public_space


def stage(source):
    """Use the open side of a room or the approach to a landmark."""
    plan = source.get("plan", {})
    site = source.get("site") or {}
    if plan.get("environment") == "indoor":
        side = site.get("window") if isinstance(site, dict) else None
        offset = {"west": 0.24, "east": -0.24}.get(side, 0.095)
        return dict(stageDirection=[offset, -1, 0.66], windowSide=side)
    if campus := source.get("campusSite"):
        view = dict(stageDirection=[0.46, -1, 0.82])
        if campus.get("paths"):
            route = campus["paths"][0]["pointsM"]
            if len(route) >= 2:
                a, b = route[:2]
                distance = float(np.linalg.norm(np.subtract(b[:2], a[:2])))
                if distance > 1:
                    step = min(0.2, 0.5 / distance)
                    view["streetCamera"] = dict(
                        eye=[
                            a[0] + step * (b[0] - a[0]),
                            a[1] + step * (b[1] - a[1]),
                            1.65,
                        ],
                        target=[*b[:2], 1.65 + distance * 0.035],
                    )
        return view
    design = source.get("design")
    if (
        isinstance(design, dict)
        and design.get("version") == block.VERSION
        and design.get("lots")
    ):
        return street(design)
    place = plan.get("publicSpace")
    if place:
        side = place["water"] if place["water"] != "none" else place["path"]
        direction = {
            "south": [0.34, -1, 0.67],
            "north": [-0.34, 1, 0.67],
            "west": [-1, -0.34, 0.67],
            "east": [1, 0.34, 0.67],
        }
        if side in direction:
            view = dict(stageDirection=direction[side], pedestrianSite=True)
            if place["path"] != "none" and plan.get("size"):
                section = public_space.Section(plan)
                if section.length >= 7 and section.width >= 1 and section.height >= 1.8:
                    u = 0.075 * section.length
                    v = section.start + 0.38 * section.width
                    forward = min(section.length * 0.48, 8)
                    x, y = section.xy(u, v)
                    a, b = section.xy(u + forward, v + 0.24 * forward)
                    view["streetCamera"] = dict(
                        eye=[x, y, 1.60], target=[a, b, 1.60 - 0.092 * forward]
                    )
            return view
    return {}


def street(design):
    """Start in the carriageway and face the first fitted shop, along the grade."""
    lots = [row for row in design["lots"] if row.get("gatePose")]
    if not lots:
        return {}
    lot = min(
        lots,
        key=lambda r: (
            not r.get("fitout"),
            r.get("mode") != "retail",
            r.get("column", 0),
        ),
    )
    x_axis = design["axis"] == "x"
    x, y, z, _ = lot["gatePose"]
    u = x if x_axis else y
    approach = -1 if u <= design["alongM"] * 0.5 else 1
    side = lot["side"]
    # Stand between the corner trees and face the shop across the pedestrian strip.
    begin = max(
        0.2, min(design["alongM"] - 0.2, u + approach * min(6, design["walkM"] * 0.7))
    )
    lateral = design["centerM"] + block.offset(design.get("path"), begin)
    height = z
    if grade := design.get("grade"):
        coordinates = np.asarray(grade["pointsM"])
        height = float(np.interp(begin, *coordinates.T))
    elif rows := design.get("shelves"):
        height = min(rows, key=lambda r: abs((r[0] + r[1]) / 2 - begin))[2]
    along, across = approach, -0.45 * side
    eye = [begin, lateral] if x_axis else [design["acrossM"] - lateral, begin]
    vector = [along, across] if x_axis else [-across, along]
    distance = 1.6 * approach
    target = [x - distance, y] if x_axis else [x, y - distance]
    return dict(
        stageDirection=[*vector, 0.74],
        streetCamera=dict(
            eye=[*eye, height + 1.66],
            target=[*target, z + 2.55],
        ),
    )
