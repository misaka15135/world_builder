"""TrailAccess-1. Read-only centreline and overhead observations, WIR-C2 ENU m."""

import math
from collections import defaultdict

import numpy as np

from .common import fields, require
from .terraced_land import sampler

VERSION = "TrailAccess-1"
HEIGHT = 2.3
READ = """ trailAccess 是各稿共用的实测路心，segments 行为 [段号,分区,起点东,北,终点东,北] 米。gaps 行为 [记录号,段号,另一段号或null,主岸段号或null,最短水平间距米]，不含路宽。gapIds.betweenRoutes 列不同路心连通组之间的记录号，gapIds.toBank 仅列该组到主水岸的记录号，不能当作断路或跨区间距。岸段号与路段号各自从零起。零距离也不证明可通行。无主岸或缺测时不得补推。
各稿 overhead 沿段按 intervalM 以内的水平间隔，从路心及两侧实际铺装向上测至 testedM。hitCount 是去重命中点数，centerHits 仅路心。hits 列每段每条测线最低的首个遮挡 [段号,纵向点序,净高米,横偏米,东,北,路面高,分区/材质,树号或null,该线命中数]，横偏正为沿段左侧，verge 是不可移的路缘树。missing 列未核对铺装的 [段号,横偏米,点数]。缺测未知，未命中不证明通行。不能以树或水面像素代替通行、到岸或净空依据。树木移植不改变步道或岸距。"""
OFFER = """ overhead.sameAs 表示整份净空记录与所指稿完全一致，沿用该稿的 hits 行号。逐段复测见 protection.clearance，同探测高度下可按 segmentReceipts 的段号和摘要核对。firstHitM 及其差值只覆盖原九点。若想向场地负责人提改，可在最终决定中加 routeRequest，对照实测交 {"gap":记录号,"reason":"说明提改意图"} 或 {"hit":所选稿hits行号从0起,"reason":"净空问题及诉求"}。仅登记请求，未改路，勿宣称已解决。"""
INSPECT = """ 可将 inspect 的 station 替换为 segment（段号），在段中点观察并按 headM 对各稿复测该段的路心和两侧，不要求另有站号。"""


def observations(reports):
    """Share identical probe tables only in E's context. Keep full event records."""
    output = {}
    previous = {}
    for variant, report in reports.items():
        probe = report.get("overhead")
        if probe and "receipt" in probe:
            source = previous.setdefault(probe["receipt"], variant)
            if variant != source and probe == reports[source]["overhead"]:
                report = dict(report, overhead=dict(sameAs=source))
        output[variant] = report
    return output


def segments(layer, *, paving=None):
    """Accept a spoke only if both links are actual top edges of the paving."""
    stations = getattr(layer, "trail_stations", {})
    if not stations:
        return []
    edges = defaultdict(set)
    for color in ("sand", "ochre"):
        for v, f, _ in layer.blocks.get(color, ()):
            for face in v[f]:
                if face[:, 2].min() > 0:
                    pts = list(map(tuple, face.tolist()))
                    for i in range(3):
                        edges[color].add(tuple(sorted((pts[i - 1], pts[i]))))
    result = []
    for _, pts in sorted(stations.items()):
        at = sampler(pts)
        centre = tuple(np.round(pts[4], 6).tolist())
        for index, u, v in ((1, 0, -1), (3, -1, 0), (5, 1, 0), (7, 0, 1)):
            extent = math.dist(pts[index][:2], pts[8 - index][:2])
            if extent <= 0:
                continue
            pad = min(0.22, 0.92 / extent)
            seam = tuple(np.round(at(0.5 + u * pad, 0.5 + v * pad), 6).tolist())
            end = tuple(np.round(pts[index], 6).tolist())
            # Sand terrain uses ochre paving. Do not join its centre slab to
            # the ordinary sand on a non-walk arm, even at a shared seam.
            if centre == seam or seam == end:
                continue
            for color, surface in edges.items():
                if all(tuple(sorted((p, seam))) in surface for p in (centre, end)):
                    line = (centre, seam, end)
                    result.append(line)
                    if paving is not None:
                        paving[line] = color
                    break
    return result


def groups(lines):
    """Partition by shared XYZ knots. XY crossings alone do not join paths."""
    adjacency = defaultdict(set)
    for i, (_, (a, _, b)) in enumerate(lines):
        adjacency[a].add(i)
        adjacency[b].add(i)
    remaining = set(range(len(lines)))
    while remaining:
        pending = {min(remaining)}
        component = []
        while pending:
            i = pending.pop()
            remaining.remove(i)
            component.append(i)
            a, _, b = lines[i][1]
            pending.update((adjacency[a] | adjacency[b]) & remaining)
        yield sorted(component)


def survey(layers, measurements, size):
    import shapely as sh

    from .nature_trail import banks

    lines, missing = [], []
    for i, row in enumerate(measurements["regions"], 1):
        name = f"land{i}"
        actual = segments(layers[name])
        length = sum(math.dist(a, b) for a, _, b in actual)
        if len(actual) != row.get("trailSegments", 0) or abs(
            length - row.get("trailLengthM", 0)
        ) > 0.00051 + 2e-6 * len(actual):
            missing.append(name)
        else:
            lines.extend((name, item) for item in actual)
    if not lines and not missing:
        return {}, []
    if missing:
        return dict(
            version=VERSION, status="unverified", passage="unverified", missing=missing
        ), []
    bank = banks(layers, size)
    routes = list(groups(lines))
    paths = sh.linestrings([[a[:2], b[:2]] for _, (a, _, b) in lines])
    shore = sh.linestrings(np.asarray(bank)[:, :, :2]) if bank else None
    gaps = []
    for k, group in enumerate(routes):
        for other in [*routes[:k], None]:
            if other is None and shore is None:
                continue
            target = shore if other is None else paths[other]
            distances = sh.distance(paths[group, None], target)
            i, j = np.unravel_index(np.argmin(distances), distances.shape)
            gaps.append(
                [
                    len(gaps),
                    group[i],
                    other[j] if other else None,
                    None if other else int(j),
                    round(float(distances[i, j]), 4),
                ]
            )
    return dict(
        version=VERSION,
        status="measured",
        passage="unverified",
        units="ENU m",
        bankSegments=len(bank),
        components=len(routes),
        gaps=gaps,
        gapIds=dict(
            betweenRoutes=[row[0] for row in gaps if row[2] is not None],
            toBank=[row[0] for row in gaps if row[3] is not None],
        ),
        segments=[
            [i, name, *[round(x, 3) for x in (*a[:2], *b[:2])]]
            for i, (name, (a, _, b)) in enumerate(lines)
        ],
    ), lines


def samples(line, n):
    """Probe exactly along the two mesh edges, including both endpoints."""
    a, seam, b = map(np.asarray, line)
    d = np.linalg.norm(a - seam)
    length = d + np.linalg.norm(seam - b)
    return [
        a.tolist(),
        *[
            (
                a + (seam - a) * (s / d)
                if s <= d
                else seam + (b - seam) * ((s - d) / (length - d))
            ).tolist()
            for s in np.linspace(0, length, n)[1:-1]
        ],
        b.tolist(),
    ]


def overhead(items, lines, *, layers=None):
    """Only legacy callers without surface provenance receive sparse diagnostics."""
    if layers is not None:
        from .nature_clearance import scan

        return scan(layers, lines, HEIGHT)
    from .nature_trail import hits

    starts = np.asarray([pt for _, edge in lines for pt in samples(edge, 3)])
    tri = np.concatenate([item[1] for item in items])
    unique, index = np.unique(starts, axis=0, return_inverse=True)
    measured = hits(tri, unique, unique + [0, 0, HEIGHT + 0.0002])
    detected = [measured[i] for i in index.ravel()]
    return dict(
        status="legacy_sparse",
        passage="unverified",
        testedM=HEIGHT,
        probes=len(starts),
        uniquePoints=len(unique),
        hits=[
            [i // 3, i % 3, round(hit[0], 4)] for i, hit in enumerate(detected) if hit
        ],
    )


def request(row, access, report):
    """Bind a proposal to a measured gap or hit. No navigation or geometry writes."""
    gap = isinstance(row, dict) and "gap" in row
    key = "gap" if gap else "hit"
    fields(row, key + " reason")
    table = (
        access.get("gaps", []) if gap else report.get("overhead", {}).get("hits", [])
    )
    i = row[key]
    require(
        type(i) is int and 0 <= i < len(table), "提改须引用实测间距或所选稿净空命中"
    )
    require(not gap or table[i][-1] > 0, "所引记录没有实测路心间距")
    require(
        isinstance(row["reason"], str) and 0 < len(row["reason"].strip()) <= 200,
        "说明提改依据和意图",
    )
    result = dict(row, evidence=table[i], status="requested", applied=False)
    if gap:
        result["gapKind"] = "toBank" if table[i][3] is not None else "betweenRoutes"
    if not gap and "receipt" in report["overhead"]:
        result["receipt"] = report["overhead"]["receipt"]
        result["segmentReceipt"] = dict(report["overhead"]["segmentReceipts"])[
            table[i][0]
        ]
    return result
