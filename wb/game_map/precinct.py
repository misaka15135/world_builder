"""Precinct-1. Reserve a complete court sequence before laying out a map.

Local coordinates are metres east/north of the lot SW corner. The public axis
runs north. Footprints include eaves, stairs and trim. Only exterior access is
authored here. Individual hall and wing shells can be fitted out later.
"""

import math

import shapely as sh

from wb.common import require

from .network import xyz
from .precinct_parts import build, section

BRIEF = """
本区为复合建筑群。sizeM 只报最深处主楼自身外廓（通常宽24至46、深16至32、高16至46米），按楼层、屋顶及轮廓决定。门楼、两翼、院落和周界由地块另计，主入口沿负Y朝向庭院。objects 只放建筑群外的配景。"""

NAMES = dict(
    fortified=("城堡主堡", "守备侧楼", "角塔", "城墙"),
    palace=("宫殿正殿", "侧殿", "角楼", "宫墙"),
    cloister=("院区主楼", "回廊侧楼", "钟楼", "院墙"),
    campus=("园区主楼", "教学与工作侧楼", "入口塔", "园界"),
)


def design(plan, district, row):
    from .program import STYLES

    comp = plan["compound"]
    style, courts = comp["style"], comp["courts"]
    fort = style == "fortified"
    urban = style == "campus"
    width, depth, height = row["sizeM"]
    large = fort or style == "palace"
    # Capacity first, then the target silhouette. The street allocator reserves
    # this exact footprint. No post-placement uniform scaling is permitted.
    W, D = plan["size"]
    lot_w = round(
        min(
            126,
            W * 0.30,
            max(58, min(102, W * (0.16 if large else 0.14)), width * 2.05),
        ),
        2,
    )
    lot_d = round(
        min(
            144,
            D * 0.24,
            max(
                65,
                min(115, D * (0.18 if courts == 2 else 0.15)),
                depth * (3.45 if courts == 2 else 2.7),
            ),
        ),
        2,
    )
    cx = lot_w / 2
    tower = min(11, lot_w * 0.116, lot_d * 0.13)
    wall = min(2.65, tower * 0.25)
    gate = min(19, lot_w * 0.224)
    thick = min(tower, gate * 0.45)
    wall_h = round(min(11, lot_d * 0.093), 2) if fort else 1.6 if urban else 3.7
    main_w = min(lot_w * 0.56, max(width, lot_w * (0.34 if large else 0.29)))
    main_d = min(lot_d * (0.293 if courts == 2 else 0.38), max(depth, lot_d * 0.205))
    main_h = min(138, max(height, min(40, lot_w * 0.402) if fort else 15))
    main_y = lot_d - wall - 2.4 - main_d / 2
    end = main_y - main_d / 2
    split = end * 0.52
    hall, wing, keep, enclosure = NAMES[style]
    parts = []

    def part(kind, name, x, y, w, d, h, yaw=0):
        parts.append(
            dict(
                kind=kind,
                name=name,
                centerM=[round(x, 4), round(y, 4)],
                sizeM=xyz(w, d, h),
                yaw=yaw,
            )
        )

    part("hall", hall, cx, main_y, main_w, main_d, main_h)
    face = tower * 0.5
    levels = section(parts[0]["sizeM"], style)[1]
    gate_h = max(10.5, min(23, main_h * 0.5)) if fort else 9.8

    def entrance(y, inner):
        part(
            "gate",
            "内门楼" if inner else "正门楼",
            cx,
            y,
            gate,
            thick,
            gate_h * (0.84 if inner else 1),
        )
        stop = face + wall * 0.5 if inner else tower
        length = cx - gate / 2 - stop
        for sign in [-1, 1]:
            if not urban:
                part(
                    "wall",
                    enclosure,
                    cx + sign * (gate + length) * 0.5,
                    y,
                    length,
                    wall,
                    wall_h * (0.78 if inner else 1),
                )

    entrance(face, False)
    if courts == 2:
        entrance(split, True)
    for sign, side in [(-1, "西"), (1, "东")]:
        x = cx + sign * (cx - face)
        if not urban:
            part(
                "wall",
                side + enclosure,
                x,
                lot_d / 2,
                lot_d - 2 * tower,
                wall,
                wall_h,
                math.pi / 2,
            )
            for north in [0, 1]:
                part(
                    "tower",
                    side + ("北" if north else "南") + keep,
                    x,
                    lot_d - face if north else face,
                    tower,
                    tower,
                    min(37, max(gate_h + 2, main_h * (0.71 if north else 0.6)))
                    if large
                    else 12 + 4 * north,
                )
        # Wings face each other. Their projections stop short of both gatehouses.
        spans = (
            [
                (tower + 1.8, split - thick / 2 - 1.7),
                (split + thick / 2 + 1.7, end - 1.7),
            ]
            if courts == 2
            else [(tower + 2.4, end - 1.7)]
        )
        for i, (start, stop) in enumerate(spans):
            if stop - start < 7:
                continue
            wing_d = min(13, lot_w * 0.132)
            part(
                "wing",
                side + ("内" if i else "") + wing,
                cx + sign * (cx - face - wall * 0.5 - wing_d * 0.5 - 1.3),
                (start + stop) / 2,
                min(38, stop - start),
                wing_d,
                max(8, min(21, main_h * (0.47 if i else 0.39))),
                -sign * math.pi / 2,
            )
    if not urban:
        part(
            "wall",
            "北" + enclosure,
            cx,
            lot_d - wall / 2,
            lot_w - 2 * tower,
            wall,
            wall_h,
        )
    access = [face]
    if courts == 2:
        access.extend([(face + split) / 2, split])
    access.append(end - min(6, (end - access[-1]) * 0.37))
    spec = dict(
        version="Precinct-1",
        units="m",
        axes="RH ENU, SW origin",
        style=style,
        courts=courts,
        sizeM=xyz(lot_w, lot_d, max(item["sizeM"][2] for item in parts)),
        parts=parts,
        axisM=[round(y, 4) for y in access],
    )
    return dict(
        row,
        anchor=district["role"],
        variant=0,
        precinct=spec,
        sizeM=parts[0]["sizeM"],
        levels=levels,
        feature=STYLES[style]
        + f" · {courts}进院落 · "
        + hall
        + f"{levels}层，入口朝向主庭院",
    )


def place(f, role):
    from .fabric import footprint

    n = f.net
    zone = f.zones[role]
    spec = zone["precinct"]
    lot = n.precincts[role]
    left, bottom, right, top = lot
    x, y = f.centres[role]
    z = n.height(y)
    require(
        abs((left + right) / 2 - x) < 0.012
        and bottom >= y
        and abs(n.height(top) - z) < 0.01
        and abs(n.height(bottom) - z) < 0.01
        and not f.taken(lot),
        "建筑群须在平整用地与道路正对",
    )
    start = xyz(x, y, z)
    approach = []
    if n.ramp:
        _, foot, head, _ = n.ramp
        approach = [xyz(x, foot, z), xyz(x, head, z + n.podium)]
    z += n.podium
    f.occupy(lot)
    ids = []
    variants = {}
    for part in spec["parts"]:
        what = part["kind"]
        kind = "precinct" + what.title()
        w, d, h = size = part["sizeM"]
        u, v = part["centerM"]
        center = xyz(left + u, bottom + v, z)
        angle = part["yaw"]
        key = (kind, tuple(size))
        if key not in variants:
            tag = kind + "_" + str(sum(k == kind for k, _ in variants))
            variants[key] = tag
            f.data.define(tag, build(what, size, spec["style"]))
        ident = f.data.put(
            variants[key],
            center,
            f.parent[role],
            yaw=angle,
            name=zone["name"] + " · " + part["name"],
            kind="item_" + kind,
        )
        box = footprint(*center[:2], w, d, angle)
        require(
            left - 0.002 <= box[0]
            and bottom - 0.002 <= box[1]
            and right + 0.002 >= box[2]
            and top + 0.002 >= box[3],
            "建筑群超出分配边界",
        )
        f.units[ident] = dict(
            type=kind, region=role, bounds=box, size=size, center=center
        )
        ids.append(ident)
    f.sites[role] = ids[0]
    hall = f.units[ids[0]]
    axis = [xyz(x, bottom + pos, z) for pos in spec["axisM"]]
    f.paths.append(sh.LineString([start[:2], axis[-1][:2]]).buffer(3))
    # Extend the actual visit, retaining a return leg to the same street if
    # this is a through stop. Do not declare arrival on a road outside the lot.
    route = next(r for r in n.routes if r["id"] == "walk")
    path = route["pointsM"]
    hits = [i for i, p in enumerate(path) if math.dist(p, start) < 0.01]
    require(hits, "步行串联路线未接到建筑群入口")
    index = (
        hits[0]
        if role == n.spec["order"][0]
        else hits[-1]
        if role == n.spec["order"][-1]
        else hits[0]
    )
    visit = approach + axis
    extension = visit if index == len(path) - 1 else visit + visit[-2::-1] + [start]
    path[index + 1 : index + 1] = extension
    route["lengthM"] = round(sum(math.dist(a, b) for a, b in zip(path, path[1:])), 4)
    # Keep the complete itinerary, including any return branch. For an
    # intervening destination also offer a through walk that stops in the court.
    if n.spec.get("mode", "walk") == "walk" and not route["loop"]:
        stop = index + len(visit) + 1
        first = route
        if stop < len(path):
            prefix = path[:stop]
            first = dict(
                route,
                id="court",
                pointsM=prefix,
                lengthM=round(
                    sum(math.dist(a, b) for a, b in zip(prefix, prefix[1:])), 4
                ),
            )
        else:
            n.routes.remove(route)
        first["name"] = "步行至" + zone["name"][:38] + "主庭院"
        n.routes.insert(0, first)
    f.court = dict(
        role=role, parts=ids, boundsM=list(lot), axisM=axis, approachM=approach
    )
    return dict(
        id=role,
        name=zone["name"],
        object=ids[0],
        pointM=start,
        lookAtM=xyz(*hall["center"][:2], z + hall["size"][2] * 0.56),
    )
