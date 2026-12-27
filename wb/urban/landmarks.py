"""Urban landmark placement. WIR ENU metres, static entrances, no traffic simulation."""

import math
import re

import shapely as sh

from wb.common import require, vector

GUIDE = (
    " landmark 是重点建筑的逐层用途和真实外廓米数。每栋仅列一次 building，"
    "各楼层、店铺、设备是内部功能，不是单独地标。sizeM 是整栋宽、深、总高，"
    "地块须额外留南向入口、前场和街道。住宅地块的 lotM 不限制地标大小。"
    "街区应在四周容纳邻楼与道路，不可用压缩建筑来适应路网。"
    "按 landmark.section 安排退台、公共入口与通街关系。atrium 是通高中庭，escalators 是通高中庭与双向静态扶梯，gallery 仅留公共通廊。不能承诺电梯和动态设备。"
)


def select(text, rows, hint):
    from wb import landmark

    from . import scale

    if not hint:
        return {}
    candidates = [
        a
        for a in rows
        if isinstance(a, dict)
        and a.get("type") == "building"
        and isinstance(a.get("name"), str)
        and a.get("count", 1) == 1
        and not a.get("use")
    ]
    names = [a["name"] for a in candidates]
    selected = landmark.select(text, names, hint) if names else {}
    picked = {}
    for i, info in selected.items():
        if (
            sum(isinstance(row, dict) and row.get("name") == names[i] for row in rows)
            != 1
        ):
            continue
        if info["use"] == "公共建筑" and (ref := scale.reference(candidates[i])):
            info = dict(info, use=ref["use"])
        picked[names[i]] = info
    return picked


def reserve(p, text, hint):
    """Propose the real footprint before site validation. Never resize confirmed plans."""
    if (
        not isinstance(p, dict)
        or not isinstance(p.get("landmarks"), list)
        or not vector(p.get("size"), 3, 1)
    ):
        return p
    selected = select(text, p["landmarks"], hint)
    if not selected:
        return p
    from wb.landmark import scope_text

    if "style" in p:
        p = dict(
            p,
            style=scope_text(
                p["style"], text, next(iter(selected.values())).get("section")
            ),
        )
    site = list(p["size"])
    river = (
        (p.get("civic") or {}).get("river")
        if isinstance(p.get("civic"), dict)
        else False
    )
    # The city and the building are separate envelopes. A fixed city requires a
    # road solution within the approved limits, never a scaled-down landmark.
    fixed = re.search(
        r"固定|红线|边界|地块|用地|(?:城市|城镇|街区|场地|城区|小镇|全场|地形)(?:尺寸|长|宽|范围|占地|大小)?\s*(?:为|约|是|[:：])?\s*\d"
        r"|\d\s*(?:米|m|㎡|平方米)?\s*的?\s*(?:城市|城镇|街区|场地|城区|小镇|地形|city|town|district)|fixed site",
        text,
        re.I,
    )
    rows = []
    for row in p["landmarks"]:
        if (
            isinstance(row, dict)
            and row.get("type") == "building"
            and isinstance(row.get("name"), str)
            and (info := selected.get(row["name"]))
            and vector(row.get("size"), 3, 0.1)
        ):
            measured = info["sizeM"]
            explicit = info.get("explicitM") or [None] * 3
            size = [
                value if value is not None else max(old, target)
                for old, target, value in zip(
                    row["size"], measured, explicit, strict=True
                )
            ]
            row = dict(row, size=size)
            if not fixed:
                # Two side streets plus adjacent buildings. The upper bound is
                # the Urban-1 terrain budget, never a cap on a building.
                for axis in (0, 1):
                    site[axis] = max(
                        site[axis],
                        min(
                            1200,
                            math.ceil(
                                max(
                                    size[axis] + 100,
                                    (4.6 if river else 2.65) * size[axis],
                                )
                            ),
                        ),
                    )
                site[2] = max(site[2], min(400, math.ceil(size[2] + 7)))
            require(
                all(v <= limit for v, limit in zip(size, site)),
                f"{row['name']} 需 {size} 米完整外廓，超出场地 {site} 米，请调整场地范围",
            )
        rows.append(row)
    return dict(p, size=site, landmarks=rows)


def confirmed(p, text, hint, program):
    """Attach a use to its exact approved owner, regardless of the later placement order."""
    selected = select(text, p["landmarks"], hint)
    if not selected:
        return {}, program
    owners = {a["name"]: a for a in p["landmarks"] if a["type"] == "building"}
    rooms = {b["name"]: b for b in (program or {}).get("buildings", [])}
    for name, info in selected.items():
        size = owners[name]["size"]
        selected[name] = dict(
            info, sizeM=size, grossM2=round(size[0] * size[1] * info["levels"], 2)
        )
        if info.get("interior") or name in rooms:
            rooms[name] = dict(
                rooms.get(name) or dict(name=name, rooms=[], quote=text),
                levels=info["levels"],
            )
    if rooms:
        program = dict(
            program or dict(version="DistrictProgram-1", gallery="", links=0),
            buildings=list(rooms.values()),
        )
    return selected, program


def summary(info):
    return dict(
        use=info["use"],
        sizeM=info["sizeM"],
        levels=info["levels"],
        facade=info["facade"],
        section=info.get("section"),
        floors=[[row["level"], row["name"], row["areaM2"]] for row in info["floors"]],
        entrance="南向临街，保持前场步行净空",
    )


def flat_access(p, fixed, blocks):
    """Approach the south block edge without claiming additional frontage on a road."""
    out = []
    for row, x, y, _ in fixed:
        if row["name"] not in p.get("anchorNames", ()):
            continue
        w, d, _ = row["size"]
        for a, b, c, e in blocks:
            if a < x < c and b < y < e and b > 0:
                out.append(entry(row["name"], x, y - d / 2, w, b, "south"))
                break
    return out


def mask(approaches):
    return sh.union_all(
        [sh.box(*r[k]) for r in approaches for k in ("courtM", "walkM")]
    )


def entrance_evidence(value, obj):
    """Measure native south door jambs and actual terrain triangles, in WIR ENU."""
    import numpy as np

    from wb.scene import points, world

    scene = value.data
    net = scene["settings"].get("parametric", {}).get("relief", {})
    access = [a for a in net.get("approaches", ()) if a["name"] == obj["name"]]
    if len(access) != 1 or not obj["geometry"].get("architecture"):
        return None
    a = access[0]
    if type(a.get("road")) is not int or not 0 <= a["road"] < len(net.get("roads", [])):
        return None
    matrix = world(scene)
    mesh = value.assets[obj["assetRef"]].mesh
    jambs = []
    for key, (first, count) in mesh.get("components", {}).get("spans", {}).items():
        if key.startswith("structure/facade/south/level1/door1/jamb"):
            xyz = np.asarray(
                [
                    mesh["positions"][3 * i : 3 * i + 3]
                    for i in mesh["indices"][first : first + count]
                ]
            )
            if len(xyz):
                pts = points(matrix[obj["id"]], xyz)
                jambs.append((pts.min(0), pts.max(0)))
    if len(jambs) != 2:
        return None
    left, right = sorted(jambs, key=lambda pair: pair[0][0])
    x, y = a["thresholdM"]
    edge = a["walkM"][1]
    z = float(left[0][2])
    if not (
        left[1][0] < x < right[0][0]
        and all(
            abs(float(low[1]) - y) < 0.6
            and abs(float(low[2]) - a.get("landingHeightM", float("inf"))) < 0.01
            for low, _ in jambs
        )
    ):
        return None
    region = sh.box(*a["courtM"]).union(sh.box(*a["walkM"]))
    bounds = region.buffer(1).bounds
    patches = {"limestone": [], "paving": [], "asphalt": []}
    for obj2 in scene["objects"]:
        if obj2["kind"] != "floor" or not obj2["assetRef"]:
            continue
        ground = value.assets[obj2["assetRef"]].mesh
        xyz = points(matrix[obj2["id"]], np.asarray(ground["positions"]).reshape(-1, 3))
        for part in ground["parts"]:
            name = part.get("name")
            if name not in patches:
                continue
            start = part["first"]
            tri = xyz[ground["indices"][start : start + part["count"]]].reshape(
                -1, 3, 3
            )
            lo, hi = tri[:, :, :2].min(1), tri[:, :, :2].max(1)
            close = (lo <= bounds[2:]).all(1) & (hi >= bounds[:2]).all(1)
            polys = sh.polygons(tri[close, :, :2])
            patches[name].extend(polys[sh.area(polys) > 1e-9])
    paths, landing, street = [
        sh.union_all(parts, grid_size=0.001) for parts in patches.values()
    ]
    axis = sh.LineString([(x, edge), (x, y)])
    curb = sh.Point(x, edge)
    road = net["roads"][a["road"]]
    paved = paths.intersection(region).area
    if (
        road["liftM"]
        or street.is_empty
        or paths.is_empty
        or paved < 0.7 * region.area
        or landing.is_empty
        or curb.distance(street.boundary) > 0.02
        or abs(curb.distance(sh.LineString(road["pointsM"])) - road["widthM"] / 2)
        > 0.02
        or not landing.covers(sh.Point(x, y))
        or not paths.union(landing).buffer(0.005).covers(axis)
        or paths.distance(curb) > 0.01
    ):
        return None
    return dict(
        version="UrbanEntrance-1",
        units="m",
        axes="ENU",
        door="structure/facade/south/level1/door1",
        jambGapM=round(float(right[0][0] - left[1][0]), 3),
        landingM=[round(float(v), 3) for v in (x, y, z)],
        curbM=[round(float(v), 3) for v in (x, edge)],
        centerlineM=round(axis.length, 3),
        roadIndex=a["road"],
        roadWidthM=road["widthM"],
        pavedM2=round(paved, 2),
        limits="实测南门侧墙间距、前场与步道石材铺装合计面积。铺装和平台平面投影沿中线接至道路边缘，未校验坡度、高差、门扇开启及无障碍通行。",
    )


def entry(name, x, front, width, edge, road):
    length = front - edge
    half = min(width * 0.32, 16)
    half_walk = min(half, max(1.5, min(4, width * 0.05)))
    return dict(
        name=name,
        road=road,
        thresholdM=[x, front],
        distanceM=round(length, 3),
        courtM=[x - half, front - min(length, 7), x + half, front],
        walkM=[x - half_walk, edge, x + half_walk, front],
    )


def approach(streets, name, x, y, width, depth, blocked):
    """Find an unobstructed south-facing walking route to a surface road."""
    front = y - depth / 2
    if front < 4:
        return None
    axis = sh.LineString([(x, front), (x, 0)])
    hits = []
    for i, road in streets:
        hit = axis.intersection(road)
        if not hit.is_empty:
            hits.append((hit.bounds[3], i))
    if not hits:
        return None
    edge, road = max(hits)
    if front - edge < 3:
        return None
    row = entry(name, x, front, width, edge, road)
    if not blocked.intersects(mask([row])):
        return row


def transition(fixed, names, x, y, width, depth, height, rank):
    """Keep the entrance vista lower than the flanking street walls, ENU m."""
    from .scale import compact

    for anchor, cx, cy, _ in fixed:
        if anchor["name"] not in names:
            continue
        w, d, h = anchor["size"]
        dx = max(0, abs(x - cx) - w / 2)
        dy = max(0, abs(y - cy) - d / 2)
        distance = max(0, math.hypot(dx, dy) - math.hypot(width, depth) / 2)
        if distance > 32:
            continue
        vista = y < cy - d / 2 and abs(x - cx) <= w * 0.55
        # Only reclaim space within existing lots, never move the curb.
        spread = min(1, distance / 7)
        scale = 0.77 + 0.23 * spread
        factor = (0.38 if vista else 0.54) + 0.065 * (rank % 4) + distance * 0.017
        return (
            compact(width, scale),
            compact(depth, scale),
            min(height, max(5.6, h * factor)),
        )
    return width, depth, height


def reroute(p, terrain, request):
    """Shift cuts to either side of a large central block before dropping any street."""
    anchors = [a for a in p["landmarks"] if a["name"] in p.get("anchorNames", ())]
    if not anchors:
        return
    largest = max(anchors, key=lambda a: math.prod(a["size"][:2]))
    flip = int(terrain["axis"] == "x")

    def positions(rows, axis, extra):
        width = p["size"][axis]
        opening = min(84, (largest["size"][axis] + extra) * 100 / width)
        split = len(rows) // 2
        low = (100 - opening) / 2
        for i in range(len(rows)):
            side = i < split
            index = i if side else len(rows) - i - 1
            count = split if side else len(rows) - split
            q = low if count == 1 else 8 + index * (low - 8) / (count - 1)
            yield round(q if side else 100 - q, 4)

    for margin in (32, 58):
        along = [
            [pct, width]
            for pct, (_, width) in zip(
                positions(request["along"], flip, margin), request["along"]
            )
        ]
        across = [
            [pct, pct, width, round(bow * 0.15, 3)]
            for pct, (_, _, width, bow) in zip(
                positions(request["across"], 1 - flip, margin), request["across"]
            )
        ]
        yield dict(request, along=along, across=across)
        if terrain.get("waterM"):
            # On a river site the available central block is on one bank.
            # Free it without dropping a crossing or narrowing the river.
            high = [53 + i * 38 / max(1, len(along) - 2) for i in range(len(along) - 1)]
            for cuts in ([9, *high], [100 - v for v in reversed(high)] + [91]):
                bank = [[q, w] for q, (_, w) in zip(cuts, along)]
                yield dict(request, along=bank, across=across)
