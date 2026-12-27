"""LayoutSpace-1. Read-only WIR-C2 first-floor plan and D-selected probes, ENU m."""

from itertools import combinations
from math import ceil

import numpy as np
import shapely

from . import access, activity_space, layout_metrics, layout_targets, use_routes
from .common import canonical, digest, fields, require, vector
from .urban.observer import png

VERSION = "LayoutSpace-1"
GUIDE = """ 有 plan 时请先读北朝上的实建首层图。西北首点为 firstM，列向东、行向南各隔 pitchM 米。房间字符与点为从入口可达的中心采样，点在所有房间边界之外，# 为未达或受阻，箭头 ^v<> 为家具组外框及操作方向。房间外空地不能靠室内挪家具征用。通行与活动需求、明确留白、功能分配分开判断。不得仅按空白大小、均布程度或可达数判断优劣。
立题前可自选一次图上量测，交 {"mode":"inspect","room":"目标室id","kit":"该室实有种类","quote":"连续原话","tools":["area","fronts","bypass"],"boundsM":[西,南,东,北],"surface":"使用面名","reason":"按原话要辨明什么"}。tools 可任选一项或多项。area 量所选矩形落在哪些房间及最大连续可达矩形。bypass 假设所选范围临时封闭，复查各组正面和房间入口，失去站位也可能是直接盖住了终点。两项均需 boundsM，选区只能在 plan.slabM 内。fronts 从 surfaces 选同类公共使用面，复查真实操作侧、净距和室内站位连通。未用的 boundsM 或 surface 分别填 [] 或空串。
收到 inspection 后可直接提 layout 或 repair。若 keep 或 refer，沿用被查 room 和 kit，另加 ref 抄 inspection.ref、reading 选 reserve（有留白依据）、shared（共享通行）、allocation（分区失衡）或 uncertain。reason 给出原话、量测依据和局限。需重分区可用 refer 与 boundary 交原责任方。读图判断只作设计意见。"""


def plan(c, walk, groups):
    """A metric sampling diagram. Fine measurements always use the original grid."""
    rows = c.subdivision["level1"]
    stride = max(1, ceil(max(walk.dist.shape) / 48))
    x, y = walk.x[::stride][None, :], walk.y[::-stride][:, None]
    chart = np.full((len(y), x.size), ".")

    def inside(rect):
        a, b, d, e = rect
        return (x >= a) & (x <= d) & (y >= b) & (y <= e)

    legend = {}
    for i, room in enumerate(rows):
        code = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i] if i < 35 else "?"
        legend[room["id"]] = code
        chart[inside(room["boundsM"])] = code
    chart[walk.dist[::-stride, ::stride] < 0] = "#"
    markers = dict(north="^", south="v", west="<", east=">")
    for item in groups.values():
        chart[inside(item["boxM"])] = markers[item["front"]]
    a, b, d, e = walk.domain
    r = walk.r
    return dict(
        version=VERSION,
        slabM=np.round([a - r, b - r, d + r, e + r], 6).tolist(),
        firstM=[float(x[0, 0]), float(y[0, 0])],
        entryM=[float(walk.x[walk.entry[1]]), float(walk.y[walk.entry[0]])],
        pitchM=round(stride * access.STEP, 4),
        widthM=2 * r,
        heightM=access.HEIGHT,
        rooms=legend,
        rows=["".join(row) for row in chart],
        plannedPassage=activity_space.cross_passage(rows),
    )


def diagram(c, walk, screen, report):
    """North-up diagnostic at the actual Access lattice, separate from Q views."""
    x, y = walk.x[None, :], walk.y[::-1, None]
    scale = 4
    rgb = np.full((*walk.dist.shape, 3), [210, 233, 238], dtype=np.uint8)

    def inside(rect):
        a, b, d, e = rect
        return (x >= a) & (x <= d) & (y >= b) & (y <= e)

    def edge(rect, color):
        region = inside(rect)
        padded = np.pad(region, 1)
        interior = (
            padded[2:, 1:-1] & padded[:-2, 1:-1] & padded[1:-1, 2:] & padded[1:-1, :-2]
        )
        rgb[region & ~interior] = color

    probe = report["probe"]
    for room in c.subdivision["level1"]:
        rgb[inside(room["boundsM"])] = (
            [255, 242, 203] if room["id"] == probe["room"] else [242, 244, 246]
        )
    rgb[walk.dist[::-1] < 0] = [157, 171, 182]
    grid = (np.abs(x - np.rint(x)) < access.STEP / 2) | (
        np.abs(y - np.rint(y)) < access.STEP / 2
    )
    rgb[grid] = (rgb[grid] * 0.92).astype(np.uint8)
    for group in screen["groups"].values():
        rgb[inside(group["boxM"])] = [40, 60, 78]
    extent = report.get("area", {}).get("reachedRectangle")
    if extent:
        rgb[inside(extent["centerBoundsM"])] = [72, 181, 160]
    for room in c.subdivision["level1"]:
        edge(room["boundsM"], [113, 87, 143])
    if probe["boundsM"]:
        edge(probe["boundsM"], [208, 76, 34])
    for row in report.get("fronts", {}).get("stands", {}).values():
        if row["standingM"]:
            a, b = row["standingM"]
            rgb[(x - a) ** 2 + (y - b) ** 2 <= 0.021] = [218, 64, 31]
    j, i = walk.entry
    rgb[(x - walk.x[i]) ** 2 + (y - walk.y[j]) ** 2 <= 0.041] = [25, 87, 210]
    image = png(np.repeat(np.repeat(rgb, scale, 0), scale, 1))
    return image, dict(
        imageHash=digest(image),
        firstM=[float(x[0, 0]), float(y[0, 0])],
        pixelsPerNode=scale,
        stepM=access.STEP,
        scope="北上东右。蓝点为入口网格起点，浅蓝为楼板上房间界外可达点，浅黄为目标室，灰为未达，深蓝为家具外框，紫线为房间边界，橙框为选区，绿为连续可达中心矩形，橙点为操作站位。",
    )


def rectangle(walk, bounds):
    """Maximum all-reached grid rectangle by row histograms, not a furniture fit."""
    a, b, d, e = bounds
    xs = np.flatnonzero((a <= walk.x) & (walk.x <= d))
    ys = np.flatnonzero((b <= walk.y) & (walk.y <= e))
    heights = np.zeros(len(xs) + 1, int)
    best, extent = 0, None
    for j in ys:
        heights[:-1] = (heights[:-1] + 1) * (walk.dist[j, xs] >= 0)
        stack = []
        for k, h in enumerate(heights):
            left = k
            while stack and stack[-1][1] > h:
                left, high = stack.pop()
                count = (k - left) * high
                if count > best:
                    best = int(count)
                    extent = [
                        walk.x[xs[left]],
                        walk.y[j - high + 1],
                        walk.x[xs[k - 1]],
                        walk.y[j],
                    ]
            if h and (not stack or stack[-1][1] < h):
                stack.append((left, h))
    if extent is None:
        return None
    return dict(centerBoundsM=np.round(extent, 6).tolist(), nodes=best)


def area(c, walk, bounds):
    region = shapely.box(*bounds)
    overlaps = {
        room["id"]: region.intersection(shapely.box(*room["boundsM"]))
        for room in c.subdivision["level1"]
    }
    outside = region.difference(shapely.union_all(list(overlaps.values())))
    return dict(
        roomOverlapM2={rid: round(g.area, 5) for rid, g in overlaps.items()},
        outsideRoomsM2=round(outside.area, 5),
        reachedRectangle=rectangle(walk, bounds),
        scope="面积是分区相交面积。矩形为入口可达中心网格中点数最多的实心矩形，未扣通道或作业需求，不能证明闲置或可摆放。",
    )


def bypass(c, boxes, screen, bounds):
    """Recheck the exact group screen with one virtual exclusion. Never edit WIR."""
    space = use_routes.space_for(c, boxes)
    walk = access.entrance_walk(c, space, boxes, 0.6, excluded={"probe": bounds})
    frames = access.fronts(c)
    groups = {k: v["boxM"] for k, v in screen["groups"].items()}
    after, _ = access.neighbors(walk, space, frames, groups, None)
    lost = [k for k, v in screen["neighbors"].items() if v and not after[k]]
    exclusion = shapely.box(*np.add(bounds, [-walk.r, -walk.r, walk.r, walk.r]))
    return dict(
        lost=lost,
        previouslyUnreached=[k for k, v in screen["neighbors"].items() if not v],
        coversEntry="probe" in walk.entrance,
        touchesLostStand=[
            k
            for k in lost
            if k in groups
            and exclusion.intersects(
                shapely.box(*access.standing(groups[k], frames[k], walk.r))
            )
        ],
        scope="临时禁入选区后的房间前缘及组正面抽样。损失可能来自覆盖端点。仍可绕行不证明无人在此通过。",
    )


def fronts(c, boxes, paths, room, surface):
    routes = use_routes.examine(c, boxes, room, paths, surface)
    groups = access.groups_in(boxes, access.fronts(c))
    require(all(k in groups for k in paths), "部分实物组缺少外框，不能比较操作侧")
    opposite = dict(east="west", west="east", north="south", south="north")
    gaps = []
    for p, q in combinations(paths, 2):
        side, gap = layout_metrics.gap(groups, p, q)
        if gap is None:
            continue
        sides = []
        for k, direction in ((p, side), (q, opposite[side])):
            front = routes["routes"][k]["front"]
            sides.append(
                "front"
                if direction == front
                else "back"
                if opposite[direction] == front
                else "side"
            )
        gaps.append(dict(pair=[p, q], direction=side, gapM=gap, edges=sides))
    return dict(
        stands={
            k: {
                key: row.get(key) for key in ("surface", "front", "status", "standingM")
            }
            for k, row in routes["routes"].items()
        },
        components=routes["components"],
        gaps=gaps,
        scope="edges 对应两组相邻边。外框净距不能代替操作侧可用性。components 是同室连通站位，不核多人并用。",
    )


def inspect(answer, context, c, boxes, screen, walk):
    fields(answer, "mode room kit quote tools boundsM surface reason")
    rid, kit = answer["room"], answer["kit"]
    tools, bounds, surface = answer["tools"], answer["boundsM"], answer["surface"]
    coverage = context["coverage"]
    layout_targets.check_quote(answer, context["intent"])
    require(
        all(
            isinstance(answer[k], str) and 0 < len(answer[k].strip()) <= 300
            for k in ("room", "kit", "reason")
        )
        and kit in coverage["inventory"].get(rid, {}),
        "量测须选原稿实际房间和种类并说明问题",
    )
    require(
        isinstance(tools, list)
        and 1 <= len(tools) <= 3
        and all(k in ("area", "fronts", "bypass") for k in tools)
        and len(set(tools)) == len(tools),
        "选择空间量测工具，不重复",
    )
    if "area" in tools or "bypass" in tools:
        a, b, d, e = context["plan"]["slabM"]
        require(
            vector(bounds, 4)
            and a <= bounds[0] < bounds[2] <= d
            and b <= bounds[1] < bounds[3] <= e,
            "在楼板内按西、南、东、北顺序指定矩形",
        )
    else:
        require(bounds == [], "未查区域时 boundsM 为空数组")
    result = dict(
        version=VERSION,
        cellsHash=coverage["cellsHash"],
        probe=answer,
        stepM=access.STEP,
        widthM=2 * walk.r,
        heightM=access.HEIGHT,
    )
    if "fronts" in tools:
        require(
            surface in context["surfaces"][rid].get(kit, []),
            "从对应同类实物选公共使用面",
        )
        room = next(r for r in c.subdivision["level1"] if r["id"] == rid)
        result["fronts"] = fronts(
            c, boxes, coverage["inventory"][rid][kit], room, surface
        )
    else:
        require(surface == "", "未查操作面时 surface 留空")
    if "area" in tools:
        result["area"] = area(c, walk, bounds)
    if "bypass" in tools:
        result["bypass"] = bypass(c, boxes, screen, bounds)
    result["ref"] = digest(canonical(result))[:16]
    return result
