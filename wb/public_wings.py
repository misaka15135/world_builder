"""PublicWings-1. Connected front wings in local ENU metres, front at -Y.

The approved bounding box includes the court. The original bar keeps its
depth. Wing rooms share its landing, floor pitch and editable room tree.
"""

import re
from math import ceil

from . import venue
from .common import fields, number, require

VERSION = "PublicWings-1"
FORMS = ("court", "east", "west")
USES = {
    "reading": ("共读室", "reading", "archive"),
    "studio": ("讨论室", "meeting", "archive"),
    "common": ("共享休息厅", "lounge", "pair"),
    "exhibit": ("成果展厅", "displayCase", "waitingBench"),
    "dining": ("庭院餐室", "dining", "dining"),
    "meeting": ("小组会议室", "meeting", "screen"),
}
GUIDE = """若 building.wingBrief 不为空，size 中已含前翼 projectionM。正面至少5个开间，主入口位于两翼间或单翼侧边，门窗须保留。给出 wingUses 数组，按西到东每翼选择一种辅助用途 reading 共读、studio 协作讨论、common 休息、exhibit 展廊、dining 餐室、meeting 会议。翼楼与主楼共用走廊、楼梯和层高，不单独计层。主楼保留完整教学、生产、就诊等功能。优先 parapet 或 flat。"""
GUIDE += """按功能安排翼楼高度与庭院采光，可写成 wingUses=[{"use":"meeting","levels":2},{"use":"common","levels":1,"lengthM":8}]。每翼至少1层，比主体低至少1层，主体单层时同高。单翼或西翼使用全部 projectionM，双翼东翼可短至6.5米。"""


def reserve(plan, buildings, text):
    if (
        plan.get("fixedSite")
        or venue.explicit_size(text)
        or re.search(
            r"矩形|方盒|方形|长条|不得增加|不要侧翼|不要附楼|不加附楼|单一体量|严格|保留原|不开窗|无窗|无门|不设窗|不开门|不要雨[篷棚]|不设雨[篷棚]|古代|仿古|中世纪|rectangular|box[- ]shaped|windowless|without wings|no canopy",
            text,
            re.I,
        )
    ):
        return {}
    result = {}
    for index, item in enumerate(buildings):
        size = item.get("size")
        if (
            not isinstance(size, list)
            or len(size) != 3
            or not all(type(n) in (int, float) for n in size)
        ):
            continue
        w, d, h = size
        detail = str(item.get("detail", ""))
        name = str(item.get("name", ""))
        ref = venue.for_item(dict(name=name, publicSite=True), text)
        if (
            w < 22
            or d < 11
            or h < 6.8
            or item.get("count") != 1
            or ref
            and ref["kind"] in ("gym", "theatre", "fitness")
            or re.search(
                r"仓库|设备房|厂房|大跨度|连续无柱|货场|体育馆|游泳|停车|球馆|运动馆|站台|warehouse|hangar",
                name + detail,
                re.I,
            )
        ):
            continue
        if len(result) >= 3:
            break
        target = (text + " " if not index else "") + detail
        both = re.search(r"双翼|围合|两翼|[Uu][形型]|东西翼", target)
        single = re.search(
            r"西翼|西侧伸出|左翼|东翼|东侧伸出|右翼|单侧伸出|单翼|[Ll][形型]", target
        )
        if re.search(r"紧凑主厅|紧凑单体|不设侧翼|无需附楼", target):
            continue
        if w >= 31 and (both or not index and not single):
            form = "court"
        else:
            form = "east" if index % 2 else "west"
            if re.search(r"西翼|西侧伸出|左翼", target):
                form = "west"
            if re.search(r"东翼|东侧伸出|右翼", target):
                form = "east"
        extension = min(18, max(8, round(w * (0.34 if form == "court" else 0.36))))
        result[item["id"]] = dict(form=form, projectionM=extension)
        item["size"] = [w, d + extension, h]
    return result


def validate_brief(wings, specs):
    require(
        isinstance(wings, dict) and wings.keys() <= specs.keys(),
        "楼翼须属于已确认的建筑",
    )
    for key, v in wings.items():
        fields(v, "form projectionM")
        require(
            v["form"] in FORMS
            and number(v["projectionM"], 6, 25)
            and "building" in specs[key]["features"]
            and specs[key]["size"][0] >= 20
            and specs[key]["size"][1] - v["projectionM"] >= 10,
            "楼翼超出可用范围，请保留至少20米宽、10米深的主体",
        )


def design(brief, uses, p, size, profile):
    w, d, _ = size
    n = p["bays"]
    require(n >= 3 and p["windows"] and p["door"], "带翼楼的正面至少三个开间并保留门窗")
    step = (w - 0.52) / n
    # Each projecting arm has one room per storey. Avoid single support
    # rooms the size of an entire hall on sites with long main facades.
    count = max(1, min((n - 1) // 2, round(min(10.5, w * 0.285) / step)))
    if step * count < 6.35 and count < (n - 1) // 2:
        count += 1
    if n >= 5 and w - 2 * step * count < 6.5 and step * (count - 1) >= 6.35:
        count -= 1
    sides = ["west", "east"] if brief["form"] == "court" else [brief["form"]]
    defaults = {
        "commons": ["dining", "common"],
        "research": ["exhibit", "meeting"],
        "work": ["reading", "studio"],
        "hall": ["exhibit", "reading"],
        "housing": ["common", "reading"],
    }.get((profile or {}).get("role"), ["common", "studio"])
    projection = brief["projectionM"]
    arms = []
    for i, side in enumerate(sides):
        spec = uses[i] if isinstance(uses, list) and i < len(uses) else {}
        spec = spec if isinstance(spec, dict) else {"use": spec}
        use = spec.get("use")
        if not isinstance(use, str) or use not in USES:
            use = defaults[i]
        length = projection
        if i:
            requested = spec.get("lengthM")
            length = (
                round(requested, 2)
                if number(requested, 6.5, projection)
                else min(projection, max(6.5, round(projection * 0.76, 2)))
            )
        levels = max(1, p["levels"] - 1 - i)
        requested = spec.get("levels")
        if type(requested) is int and 1 <= requested < p["levels"]:
            levels = requested
        arms.append(dict(side=side, bays=count, lengthM=length, levels=levels, use=use))
    return dict(version=VERSION, projectionM=projection, arms=arms)


def validate(wings, p, size):
    fields(wings, "version projectionM arms")
    w, d, _ = size
    depth = wings["projectionM"]
    require(
        wings["version"] == VERSION
        and number(depth, 6, 25)
        and d - depth >= 10
        and w >= 20
        and p["door"]
        and p["windows"]
        and len(p["rooms"]) == p["levels"]
        and isinstance(wings["arms"], list)
        and 1 <= len(wings["arms"]) <= 2,
        "楼翼需保留入口、楼层和主体净区",
    )
    seen = set()
    for arm in wings["arms"]:
        fields(arm, "side bays lengthM levels use")
        side = arm["side"]
        require(
            side in ("east", "west")
            and side not in seen
            and type(arm["bays"]) is int
            and 1 <= arm["bays"] <= p["bays"] // 2
            and number(arm["lengthM"], 6, depth)
            and type(arm["levels"]) is int
            and 1 <= arm["levels"] <= p["levels"]
            and isinstance(arm["use"], str)
            and arm["use"] in USES,
            "楼翼开间或楼层与主楼不符",
        )
        seen.add(side)
    require(max(v["lengthM"] for v in wings["arms"]) == depth, "楼翼与外廓不符")


def footprint(size, p, wings, arm):
    w, d, _ = size
    x = (w - 0.52) / 2
    length = 2 * x * arm["bays"] / p["bays"]
    left = -x if arm["side"] == "west" else x - length
    back = -d / 2 + 0.58 + wings["projectionM"]
    return tuple(
        round(v, 6) for v in (left, back - 0.32 - arm["lengthM"], left + length, back)
    )


def bounds(size, p, wings, arm):
    a, b, d, e = footprint(size, p, wings, arm)
    return [round(v, 6) for v in (a + 0.36, b + 0.36, d - 0.36, e - 0.72)]


def allocate(floors, wings, size, p, study, text):
    """Extend the shared corridor with independent rooms owned by the floor."""
    from . import interior_design, seating_layout

    validate(wings, p, size)
    for j in range(p["levels"]):
        key = f"level{j + 1}"
        group = floors.get(key)
        if not group:
            continue
        for arm in wings["arms"]:
            side = arm["side"]
            if arm["levels"] <= j or any(r.get("wingSide") == side for r in group):
                continue
            box = bounds(size, p, wings, arm)
            area = (box[2] - box[0]) * (box[3] - box[1])
            label, first, second = USES[arm["use"]]
            k = max(
                1, min(7, int(area / (14 if first in ("reading", "dining") else 24)))
            )
            if first == "dining":
                second = "waitingBench"
            r = dict(
                id=key + "/wing_" + side,
                name=("西翼" if side == "west" else "东翼") + label,
                purpose=group[0].get("purpose", ""),
                boundsM=box,
                wingSide=side,
                color="oak" if p["floor"] != "oak" else "walnut",
                northDoor=True,
                firstInRow=True,
                placement="Interior-2",
                opening="wide",
                arrangement="paired",
                technology=study.get("technology", "modern"),
                fixture=first,
                suite=[second],
                quantities=[k, 1],
            )
            if r["technology"] == "traditional" and second == "screen":
                r["suite"] = ["archive"]
            while len(interior_design.placements(r, 16)) < sum(r["quantities"]):
                if r["quantities"][0] > 1:
                    r["quantities"][0] -= 1
                elif r["suite"]:
                    r.update(suite=[], quantities=[1])
                else:
                    break
            seating_layout.refine({key: [r]}, study, text)
            group.append(r)


def replaced(wings, floor, bay, n):
    return any(
        floor < arm["levels"]
        and (bay if arm["side"] == "west" else n - 1 - bay) < arm["bays"]
        for arm in wings["arms"]
    )


def start_bar(c):
    c.outer_size = c.size
    w, d, h = c.size
    c.size = [w, d - c.projection, h]
    c.d -= c.projection / 2
    c.y -= c.projection / 2


def _facade(c, j, arm, side, start, end, plane, owner):
    # Window geometry is owned by the wing, with a clear sight ray through
    # each opening. The last bay stops at the gallery wall.
    z = j * c.pitch
    pitch = c.pitch
    wall = c.p["wall"]
    tone = c.p["accent"]
    depth = 0.30
    n = max(1, ceil((end - start) / 3.65))
    step = (end - start) / n
    sign = -1 if side in ("south", "west") else 1

    def point(x, v, h):
        return (
            (x, plane + sign * v, z + h)
            if side == "south"
            else (plane + sign * v, x, z + h)
        )

    def panel(k, col, u, v, h, w, b, t):
        c.box(k, col, *point(u, v, h), *((w, b) if side == "south" else (b, w)), t)

    for i in range(n):
        u = start + (i + 0.5) * step
        window = c.index.numbered(owner, "window")
        c.index.front = window
        c.wing_windows[f"level{j + 1}", arm["side"]].append(window)
        lo = 0.84
        hi = min(pitch - 0.49, 3.3)
        width = step * 0.73
        for s in (-1, 1):
            panel(
                "jamb",
                wall,
                u + s * (step + width) / 4,
                -depth / 2,
                pitch / 2,
                (step - width) / 2,
                depth,
                pitch,
            )
        panel("wall", wall, u, -depth / 2, lo / 2, width, depth, lo)
        panel("wall", wall, u, -depth / 2, (hi + pitch) / 2, width, depth, pitch - hi)
        panel("mullion", "steel", u, -0.11, (lo + hi) / 2, 0.068, 0.14, hi - lo)
        for s in (-1, 1):
            panel(
                "mullion",
                "steel",
                u + s * (width + 0.068) / 4,
                -0.11,
                hi - 0.34,
                (width - 0.068) / 2,
                0.12,
                0.055,
            )
        panel("sill", tone, u, 0.09, lo - 0.08, width + 0.20, 0.18, 0.16)
        panel("lintel", tone, u, 0.115, hi + 0.093, width + 0.28, 0.23, 0.18)
        if side == "south":
            panel(
                "fin", tone, u - step * 0.45, 0.09, pitch / 2, 0.09, 0.18, pitch - 0.32
            )
        c.counts["window"] += 1
        c.rays.append(
            [
                "window",
                point(u + width * 0.23, 0.28, 1.37),
                point(u + width * 0.23, -0.34, 1.37),
            ]
        )


def _wing(c, arm):
    a, b, d, e = footprint(c.size, c.p, c.wings, arm)
    w = d - a
    x = (a + d) / 2
    depth = e - b
    owner = "structure/facade/wing_" + arm["side"]
    c.index.group(
        owner, "西翼" if arm["side"] == "west" else "东翼", "structure/facade", "wing"
    )
    for j in range(arm["levels"]):
        key = f"level{j + 1}"
        room = next(
            (r for r in c.subdivision.get(key, ()) if r.get("wingSide") == arm["side"]),
            None,
        )
        require(
            room and room["boundsM"] == bounds(c.size, c.p, c.wings, arm),
            "楼翼净区与既有开间不一致，请保留原开间",
        )
        c.layer = key
        c.index.group(key, f"{j + 1}F", kind="level")
        c.box(
            "slab",
            c.p["floor"],
            x,
            (b + e + 0.30) / 2,
            j * c.pitch + 0.08,
            w - 0.6,
            depth - 0.30,
            0.16,
        )
        c.layer = "shell"
        front = c.index.group(owner + "/" + key, f"{j + 1}F", owner, "facadeLevel")
        c.wing_windows[key, arm["side"]] = []
        _facade(c, j, arm, "south", a, d, b, front)
        for side, x0 in (("west", a), ("east", d)):
            _facade(c, j, arm, side, b + 0.30, e - 0.74, x0, front)
            c.index.front = front
            c.box(
                "wall",
                c.p["wall"],
                x0 + (0.15 if side == "west" else -0.15),
                e - 0.37,
                (j + 0.5) * c.pitch,
                0.30,
                0.74,
                c.pitch,
            )
    c.layer = "roof"
    z = c.pitch * arm["levels"]
    cap = c.p["roofColor"]
    # The last 58 cm on the bar side remain below the main sill. A raised
    # border and planted strip articulate the lower roof at every setback.
    rear = e - 0.58
    front = b - 0.26
    cover = rear - front
    c.box(
        "cornice", c.p["accent"], x, (front + rear) / 2, z + 0.06, w + 0.38, cover, 0.12
    )
    c.box("cornice", cap, x, (front + rear) / 2, z + 0.18, w + 0.48, cover, 0.12)
    if arm["levels"] < c.p["levels"]:
        c.box("ceiling", cap, x, rear + 0.29, z - 0.05, w - 0.6, 0.58, 0.10)
        for side in (-1, 1):
            c.box(
                "parapet",
                c.p["wall"],
                x + side * (w / 2 - 0.15),
                (front + rear) / 2,
                z + 0.47,
                0.23,
                cover - 0.65,
                0.46,
            )
        c.box("parapet", c.p["wall"], x, front + 0.22, z + 0.47, w, 0.18, 0.46)
        if w > 5 and cover > 6:
            for s in (-1, 1):
                c.box(
                    "coping",
                    "stone",
                    x + s * (w / 2 - 0.94),
                    front + cover * 0.47,
                    z + 0.42,
                    0.96,
                    cover * 0.60,
                    0.36,
                )
                c.box(
                    "hedge",
                    "leaf",
                    x + s * (w / 2 - 0.94),
                    front + cover * 0.47,
                    z + 0.77,
                    0.83,
                    cover * 0.58,
                    0.34,
                    0.065,
                    0.83,
                )


def _porch(c, width, rear):
    step = (c.size[0] - 0.52) / c.p["bays"]
    opening = step * (c.p["bays"] - 2 * max(a["bays"] for a in c.wings["arms"]))
    span = min(9.6, opening - 0.95, width + 4.5)
    if span < width + 1 or c.pitch < 2.85 or c.p["trim"] == "none":
        return
    top = min(c.pitch - 0.07, 3.98)
    depth = min(4.5, span * 0.61, c.projection - 0.24)
    edge = rear - 0.05 - depth
    mid = edge + depth / 2
    col = c.p["accent"]
    for side in (-1, 1):
        x = side * (span / 2 - 0.28)
        c.box("columnBase", "stone", x, edge + 0.44, 0.21, 0.41, 0.41, 0.42)
        c.box("column", col, x, edge + 0.44, (top + 0.12) / 2, 0.24, 0.24, top - 0.72)
    c.box("soffit", col, 0, mid, top - 0.235, span, depth, 0.13)
    c.box("canopy", c.p["roofColor"], 0, mid, top - 0.085, span, depth, 0.17)
    c.box("fascia", col, 0, edge - 0.06, top - 0.15, span, 0.12, 0.30)
    # Transverse louvres beneath the canopy stay clear of both posts.
    for i in range(7):
        c.box(
            "fin",
            "oak",
            0,
            edge + depth * (i + 1) / 8,
            top - 0.353,
            span - 1.05,
            0.12,
            0.106,
        )


def build(c):
    shift = c.projection / 2
    c.size = c.outer_size
    c.y += shift
    c.d += shift
    for cell in c.cells:
        cell[4] = round(cell[4] + shift, 6)
    c.rays = [
        [kind, *[(x, y + shift, z) for x, y, z in points]] for kind, *points in c.rays
    ]
    for key, (path, level, side, u) in list(c.index.links.items()):
        if side in (1, 3):
            c.index.links[key] = (
                path,
                level,
                side,
                u + shift * (1 if side == 1 else -1),
            )
    c.wing_windows = {}
    for arm in c.wings["arms"]:
        _wing(c, arm)
    c.layer = "shell"
    c.index.front = c.index.group(
        "structure/facade/forecourt", "内院入口", "structure/facade", "forecourt"
    )
    # Continue the ground path into the inset porch. Its end meets the
    # actual entrance between the two side galleries.
    w, d, _ = c.size
    depth = c.projection
    width = min(5.2, (w - 0.52) / c.p["bays"] - 0.36)
    c.box("paving", "paving", 0, (-d + depth) / 2, 0.035, width, depth, 0.07)
    for s in (-1, 1):
        c.box(
            "inlay",
            c.p["accent"],
            s * (width / 2 - 0.16),
            (-d + depth) / 2,
            0.073,
            0.08,
            depth,
            0.006,
        )
    _porch(c, width, depth - d / 2)
    c.index.front = None


def measure(c):
    w, d, _ = c.size
    return dict(
        **c.wings,
        mainDepthM=d - c.projection,
        entryM=[0, round(-d / 2 + c.projection + 0.26, 5), 0],
        footprintsM=[footprint(c.size, c.p, c.wings, a) for a in c.wings["arms"]],
        floorAreaM2=[
            round(
                w * (d - c.projection)
                + sum(
                    (w - 0.52) * a["bays"] / c.p["bays"] * a["lengthM"]
                    for a in c.wings["arms"]
                    if j < a["levels"]
                ),
                2,
            )
            for j in range(c.p["levels"])
        ],
    )
