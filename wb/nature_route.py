"""TrailStudy-1. Detached WIR-C2 terrain studies, ENU m. No road write authority."""

import hashlib
import math

import numpy as np
import shapely as sh

from . import nature_clearance, nature_path
from .common import canonical, digest, fields, number, require, vector
from .terraced_land import FARMS

VERSION = "TrailStudy-1"
OFFER = """也可独立试测局部步道，最多两次，每次提交 {"routeTrial":{"start":[段号,端号],"end":[另一段号,端号],"viaM":[[东,北]],"widthM":宽,"headM":净空上限,"maxGrade":坡比上限,"reason":"意图与阈值依据"}}。端号 0 为段起点、1 为终点。自选同一 studyRegions 分区内相邻铺面的端点和 0 至 4 个折点。宽 0.8 至 3 米、净空 1 至 5 米、纵坡上限为 0 至 1 比值。工具不选线路。跨区、跨水或无支承拒绝试建。"""
READ = """routeStudies 为原稿上的独立试测。sameGroup 表示原路心已同组。pavingGapM 是两端所在铺面之间的最小平距，nearestWaterM 是该最短连线穿水长度。waterM 是所提路线穿水长度。addedM2 为超出两端铺装的试验面积。clearance.hits 中段号按试线折段从零起。纵坡比和净空按提案阈值测量，不能推断通行。试案均未实施。可保留原稿。若仅请求上游复核已测且未拒绝的试案，交 {"reason":"原稿取舍","routeRequest":{"trial":试案序号从0起,"reason":"复核依据"}}。"""


def referral(proposal, studies):
    fields(proposal, "trial reason")
    i = proposal["trial"]
    require(
        type(i) is int
        and 0 <= i < len(studies)
        and studies[i]["report"]["status"] == "measured",
        "只能引用本轮未拒绝的试案，不能把跨区或涉水提案当成已测铺装",
    )
    require(
        isinstance(proposal["reason"], str)
        and 0 < len(proposal["reason"].strip()) <= 200,
        "请在200字内说明提改依据",
    )
    return dict(
        proposal,
        evidence=studies[i]["request"],
        receipt=studies[i]["report"]["receipt"],
        status="requested",
        applied=False,
    )


def permitted(areas, shape):
    return [
        f"land{i}"
        for i, a in enumerate(areas, 1)
        if a["use"] not in FARMS
        and a["detail"].get("path")
        and ("trailAreas" not in shape or a["name"] in shape["trailAreas"])
    ]


def validate(row, lines):
    fields(row, "start end viaM widthM headM maxGrade reason")
    for end in (row["start"], row["end"]):
        require(
            isinstance(end, list)
            and len(end) == 2
            and all(type(i) is int for i in end)
            and 0 <= end[0] < len(lines)
            and end[1] in (0, 1),
            "请按有效路段号和端号指定铺装端点",
        )
    require(
        row["start"][0] != row["end"][0]
        and isinstance(row["viaM"], list)
        and len(row["viaM"]) <= 4
        and all(vector(p, 2) for p in row["viaM"]),
        "须选两段和零至四个 ENU 米制折点",
    )
    require(
        number(row["widthM"], 0.8, 3)
        and number(row["headM"], 1, 5)
        and number(row["maxGrade"], 0, 1),
        "请核对试测宽度、净空和纵坡比",
    )
    require(
        isinstance(row["reason"], str) and 0 < len(row["reason"].strip()) <= 300,
        "请在300字内说明步道试测目的与阈值依据",
    )


def fingerprints(layers):
    """Trial-only guard over every original block, including normals and ownership."""
    result = {}
    for name, layer in layers.items():
        h = hashlib.sha256()
        for color, blocks in layer.blocks.items():
            h.update(canonical([color, len(blocks)]))
            for block in blocks:
                for a in block:
                    h.update(canonical([str(a.dtype), a.shape]))
                    h.update(a.tobytes())
        result[name] = h.hexdigest()
    return result


def tops(layer, water=False):
    """Original upward slab triangles. Ignore props and vertical or bottom faces."""
    for color, blocks in layer.blocks.items():
        if (color == "water") != water:
            continue
        for v, f, _ in blocks:
            if not water and v[:, 2].min() != 0:
                continue
            tri = v[f]
            tri = tri[tri[:, :, 2].min(axis=1) > 0]
            a, b, c = tri.transpose(1, 0, 2)
            top = tri[np.cross(b - a, c - a)[:, 2] > 1e-10]
            if len(top):
                yield color, top


def paving(layer, line):
    """Find the actual supported pavement component touching the chosen spoke."""
    materials = {}
    nature_path.segments(layer, paving=materials)
    color = materials.get(line)
    if color is None:
        return None
    patches = [
        sh.polygons(t[:, :, :2])
        for paint, t in tops(layer)
        if paint in (color, "trail_edge")
    ]
    if not patches:
        return None
    # A strip and its inset edge may touch at a single knot after WIR vertex
    # rounding. Follow verified XYZ links, not the number of XY polygons.
    spokes = list(materials)
    index = spokes.index(line)
    group = next(
        g for g in nature_path.groups([(color, s) for s in spokes]) if index in g
    )
    trace = sh.MultiLineString([[p[:2] for p in spokes[i]] for i in group])
    patch = sh.union_all(
        [
            part
            for part in sh.get_parts(sh.union_all(np.concatenate(patches)))
            if part.distance(trace) <= 1e-6
        ]
    )
    return patch if patch.buffer(1e-6).covers(trace) else None


def drape(ground, band, route):
    """Intersect the footprint with each real support face and lift onto its plane."""
    sections = []
    faces = []
    grade = 0
    for vertices in ground:
        base = sh.Polygon(vertices[:, :2])
        clipped = base.intersection(band)
        if clipped.area <= 1e-12:
            continue
        plane = np.linalg.solve(
            np.column_stack((vertices[:, :2], np.ones(3))), vertices[:, 2]
        )
        for patch in sh.get_parts(sh.constrained_delaunay_triangles(clipped)):
            xy = sh.get_coordinates(patch)[:3]
            faces.append(np.column_stack((xy, xy @ plane[:2] + plane[2])))
        for section in sh.get_parts(base.intersection(route)):
            if section.length <= 1e-8:
                continue
            for a, b in zip(section.coords, list(section.coords)[1:]):
                s, t = route.project(sh.Point(a)), route.project(sh.Point(b))
                if abs(t - s) <= 1e-8:
                    continue
                z, w = np.asarray([a, b]) @ plane[:2] + plane[2]
                if t < s:
                    s, t, z, w = t, s, w, z
                sections.append((s, t, float(z), float(w)))
                grade = max(grade, abs(float(z - w)) / (t - s))
    return np.asarray(faces), sorted(sections), grade


def measure(layers, lines, allowed, request, *, capture=None):
    """Read-only study. Only E supplies endpoints, controls, width and test limits."""
    validate(request, lines)
    before = fingerprints(layers)
    report = dict(
        version=VERSION,
        units="WIR-C2 ENU m, m2, rise/run",
        status="refused",
        passage="unverified",
        applied=False,
        blockers=[],
        sourceMesh=digest(canonical(before)),
    )

    try:
        _study(report, layers, lines, allowed, request, capture)
    except (sh.errors.GEOSException, np.linalg.LinAlgError):
        report["blockers"].append("unverified_geometry")
    require(fingerprints(layers) == before, "原场景实物变化，试测失效")
    report["originalUnchanged"] = True
    if not report["blockers"]:
        report["status"] = "measured"
    report["receipt"] = digest(canonical([request, report]))
    return report


def _study(report, layers, lines, allowed, request, capture):
    blocked = report["blockers"]
    ends = [request["start"], request["end"]]
    paths = [lines[i][0] for i, _ in ends]
    xyz = [lines[i][1][side * 2] for i, side in ends]
    xy = [xyz[0][:2], *request["viaM"], xyz[1][:2]]
    report.update(
        regions=paths,
        endsM=xyz,
        endpointDistanceM=math.dist(xy[0], xy[-1]),
        sameGroup=any(all(i in g for i, _ in ends) for g in nature_path.groups(lines)),
    )
    route = sh.LineString(xy)
    if (
        not route.is_simple
        or route.is_closed
        or any(math.dist(a, b) < 1e-4 for a, b in zip(xy, xy[1:]))
    ):
        blocked.append("degenerate_or_self_crossing")
        return
    band = route.buffer(request["widthM"] / 2, quad_segs=16)
    water = sh.union_all(
        [
            p
            for layer in layers.values()
            for _, t in tops(layer, True)
            for p in sh.polygons(t[:, :, :2])
        ]
    )
    report.update(
        lengthXYM=route.length,
        waterM=route.intersection(water).length,
        wetM2=band.intersection(water).area,
    )
    if paths[0] != paths[1]:
        blocked.append("cross_region")
    if not set(paths) <= set(allowed):
        blocked.append("no_path_authority")
    if band.intersects(water):
        blocked.append("water")
    patches = [paving(layers[lines[i][0]], lines[i][1]) for i, _ in ends]
    if any(p is None for p in patches):
        blocked.append("unverified_pavement")
        return
    near = sh.shortest_line(*patches)
    report.update(
        pavingGapM=near.length,
        nearestXYM=sh.get_coordinates(near).tolist() if near.length else [],
        nearestWaterM=near.intersection(water).length if near.length else 0,
    )
    if blocked:
        return
    path = paths[0]
    for other, layer in layers.items():
        if other == path or other == "water":
            continue
        footprint = [t for _, t in tops(layer)]
        if not footprint:
            continue
        polys = sh.polygons(np.concatenate(footprint)[:, :, :2])
        overlap = sh.area(
            sh.intersection(polys[sh.intersects(polys, band)], band)
        ).sum()
        if overlap > 1e-6:
            report.setdefault("foreignM2", {})[other] = float(overlap)
    if "foreignM2" in report:
        blocked.append("foreign_ground")
        return
    ground = np.concatenate([t for _, t in tops(layers[path])])
    polygons = sh.polygons(ground[:, :, :2])
    nearby = sh.intersects(polygons, band)
    clipped = sh.intersection(polygons[nearby], band)
    supported = sh.union_all(clipped)
    report.update(
        unsupportedM2=band.difference(supported).area,
        overlapM2=max(0.0, float(sh.area(clipped).sum()) - supported.area),
        addedM2=band.difference(sh.union_all(patches)).area,
    )
    if report["unsupportedM2"] > 1e-6 or report["overlapM2"] > 1e-6:
        blocked.append("unverified_ground")
        return
    top, sections, grade = drape(ground[nearby], band, route)
    if not len(top) or not sections:
        blocked.append("no_profile")
        return
    # Check every centreline face boundary, not just the submitted controls.
    last, z = 0.0, xyz[0][2]
    jump = gap = 0.0
    for a, b, za, zb in sections:
        if b <= last + 1e-8:
            continue
        gap = max(gap, a - last)
        jump = max(jump, abs(za - z))
        last, z = b, zb
    jump = max(jump, abs(z - xyz[-1][2]))
    gap = max(gap, route.length - last)
    report.update(
        maxGrade=grade,
        maxJumpM=jump,
        profileGapM=gap,
        faceCount=len(top),
        surfaceHash=digest(top.astype("<f8").tobytes()),
    )
    if jump > 1e-4 or gap > 1e-5:
        blocked.append("discontinuous_support")
    if grade > request["maxGrade"] + 1e-8:
        blocked.append("grade")
    projected = sh.union_all(sh.polygons(top[:, :, :2]))
    report["surfaceErrorM2"] = band.symmetric_difference(projected).area
    if report["surfaceErrorM2"] > 1e-6:
        blocked.append("incomplete_trial")
        return
    if capture:
        capture(top.copy())
    clearance = nature_clearance.preview(layers, path, xy, top, request["headM"])
    report["clearance"] = clearance
    if clearance["unsupported"]:
        blocked.append("unsupported_probe")
    if clearance["hitCount"]:
        blocked.append("overhead")
