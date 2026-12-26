"""LayoutPair-1. Directed first-floor comparisons on actual component envelopes, ENU m."""

from math import dist

import numpy as np

from . import access, sight
from .common import Invalid, fields, number, require
from .parametric.kit import Mesh

VERSION = "LayoutPair-1"
METRICS = {
    "gapM": ("同向局部外框净距", "米", 1),
    "walkM": ("室内站位间步行距离", "米", -1),
    "visiblePct": ("对方使用面包络可见率", "百分点", 1),
    "linked": ("室内站位连通", "", 1),
}
BRIEF = """仅 mode=layout 时增加 goal 字段，格式 {"peer":2,"metric":"gapM"}。先按用户体验自选一对同种实物，index 是起点，peer 是另一序号，均从1起。在 question 说明这对实物怎样影响 activity 和选此指标的理由。metric 四选一：gapM 增加原方向局部外框净距（只选投影对齐且中间无其他组的对象），walkM 缩短两使用面正面站位间室内步行距离，visiblePct 从起点站位看向对方使用面时提高包络可见率，linked 使两站位在室内连通。按 screen 的实际组路径和 boxM 判断，勿从序号猜方向。其余 mode 不交 goal。"""
DESIGN = """围绕 focus.goal 自选两种组织，用 basePair 核对方位、站位与遮挡。两案应改变组间关系，如不同朝向、错列、改换邻接或分组，不能只调同一排距。优先检验能改善目标的组织。净距按起点看对方的原方位比较，失去对齐或换边不可比。"""
DECIDE = """你是设计负责人。按原话、预选活动、同对实测、独立观察与邻组代价决定能否采用。只交 {"choice":"实测键或base","before":0,"after":0,"delta":0,"cost":"代价键"}。选择改稿时照抄该稿 comparison.primary 的三个数，delta 为改稿减原稿。cost 从该稿 comparison.costs 中选你愿意承担的最重要代价键。无收益、不可比、站位未确认或代价不值得时保留原稿，只交 {"choice":"base"}。不要复述测量。实测 gapM 只表示同方位局部外框净距，walkM 是两站位间静态网格距离，linked 为室内连通0或1，visiblePct 为从起点站位转看对方叶件的可见像素占其单独投影百分比。入口与站位图、可达性和遮挡分别判断。核心物件、实际活动和全室通行仍需另验。"""


def validate(focus, count):
    goal = focus.get("goal")
    fields(goal, "peer metric")
    peer = goal["peer"]
    require(
        type(peer) is int and 1 <= peer <= count and peer != focus["index"],
        "peer 必须是同类另一件实有序号",
    )
    require(goal["metric"] in tuple(METRICS), "请选择可测指标")


def relation(a, b):
    """Relative order on both axes. A zero means overlapping projections."""
    return tuple(int(a[k + 2] <= b[k]) - int(b[k + 2] <= a[k]) for k in (0, 1))


def organization(report):
    boxes = report["boxesM"]
    return (
        tuple(p[-1] for p in report["poses"]),
        tuple(relation(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1 :]),
    )


def gap(groups, start, end):
    a, b = groups[start], groups[end]
    dx, dy = relation(a, b)
    if bool(dx) == bool(dy):
        return None, None
    axis = 0 if dx else 1
    cross = 1 - axis
    if dx + dy < 0:
        a, b = b, a
    side = ("east" if dx > 0 else "west") if dx else ("north" if dy > 0 else "south")
    low, high = a[axis + 2], b[axis]
    left, right = max(a[cross], b[cross]), min(a[cross + 2], b[cross + 2])
    for path, other in groups.items():
        if path not in (start, end) and (
            min(high, other[axis + 2]) > max(low, other[axis])
            and min(right, other[cross + 2]) > max(left, other[cross])
        ):
            return side, None
    return side, round(high - low, 5)


def visibility(boxes, origin, target):
    """Aim at the other leaf. Normalize against that leaf alone with the same camera."""
    if origin["status"] != "reached":
        return None
    leaf = target["surface"]
    bounds = np.array(list(boxes.values()))
    lo, hi = bounds[:, :3], bounds[:, 3:]
    unit = Mesh()
    unit.box("unit", [0, 0, 0], [1, 1, 1])
    v, f, _ = unit.blocks["unit"][0]
    centers = (lo + hi) / 2
    triangles = (centers[:, None, :] + (hi - lo)[:, None, :] * v)[:, f]
    selected = np.array([p == leaf for p in boxes])
    pieces = []
    for name, mask in (("other", ~selected), (leaf, selected)):
        tri = triangles[mask].reshape(-1, 3, 3)
        pieces.append((dict(id=name), tri, np.zeros((len(tri), 3), dtype=np.uint8)))
    camera = [[*origin["standingM"], 1.76], centers[selected][0].tolist(), 90]
    hits, _ = sight.measure(pieces, leaf, camera)
    return dict(cameraMdeg=camera, widthPx=sight.WIDTH, **hits)


def sample(groups, routes, pair, view=None):
    start, end = pair
    first, second = (routes["routes"][p] for p in pair)
    side, distance = gap(groups, start, end)
    link = next(
        (r for r in routes["links"] if {r["start"], r["end"]} == set(pair)), None
    )
    length = None
    if link:
        path = link["pathM"]
        length = round(sum(dist(x, y) for x, y in zip(path, path[1:])), 5)
    visible = None
    if view and view["projectedPx"]:
        visible = round(100 * view["visiblePx"] / view["projectedPx"], 2)
    approach = [first["status"], second["status"]]
    linked = int(any(start in c and end in c for c in routes["components"]))
    if "unverified" in approach:
        linked = None
    return dict(
        version=VERSION,
        localENU="m",
        groups=list(pair),
        surfaces=[first["surface"], second["surface"]],
        boxesM=[groups[p] for p in pair],
        side=side,
        approach=approach,
        linked=linked,
        walkM=length,
        gapM=distance,
        visiblePct=visible,
        sight=view,
    )


def measure(boxes, groups, routes, pair):
    start, end = pair
    require(
        all(p in groups and p in routes["routes"] for p in pair),
        "实测构件组缺失",
    )
    view = visibility(boxes, routes["routes"][start], routes["routes"][end])
    return sample(groups, routes, pair, view)


def compare(base, trial, metric, gaps=()):
    require(
        base["surfaces"] == trial["surfaces"] and base["groups"] == trial["groups"],
        "试案更换了测量对象",
    )
    rows, costs = {}, {}
    for key, (name, unit, sign) in METRICS.items():
        old, new = base[key], trial[key]
        delta = None
        if (
            old is not None
            and new is not None
            and (key != "gapM" or base["side"] == trial["side"])
        ):
            delta = round(new - old, 5)
        rows[key] = dict(before=old, after=new, delta=delta)
        if delta is None and old is not None:
            costs[key] = name + "失去可比依据"
        elif delta is not None and sign * delta < 0:
            costs[key] = f"{name}变化 {delta:+}{unit}"
    losses = [r for r in gaps if None not in r and r[-1] < r[-2]]
    if losses and "gapM" not in costs:
        i, j, axis, old, new = min(losses, key=lambda r: r[-1] - r[-2])
        costs["otherGap"] = f"{i}与{j}的{axis}外框净距从{old}米减至{new}米"
    if not costs:
        costs["unverified"] = "核心实物和实际活动待验"
    primary = rows[metric]
    delta = primary["delta"]
    return dict(
        metric=metric,
        desired="increase" if METRICS[metric][2] > 0 else "decrease",
        primary=primary,
        deltas={k: r["delta"] for k, r in rows.items()},
        improved=delta is not None and delta * METRICS[metric][2] > 0,
        costs=costs,
    )


def recheck(c, boxes, routes, previous):
    """Rebind the same pair to mesh extents after a build or a later floor revision."""
    base = previous["basePair"]
    groups = access.groups_in(boxes, access.fronts(c))
    current = measure(boxes, groups, routes, base["groups"])
    result = compare(base, current, previous["comparison"]["metric"])
    require(result["improved"], "正式网格复测未保留同对构件的预选收益")
    return dict(basePair=base, pair=current, comparison=result)


def accept(answer, reviews):
    if isinstance(answer, dict) and answer.get("choice") == "base":
        return dict(choice="base", advantage="保留原稿", cost="未采纳试案")
    fields(answer, "choice before after delta cost")
    key = answer["choice"]
    require(isinstance(key, str) and key in reviews, "仅限已观察的稿件")
    row = reviews[key]
    result = row["comparison"]
    values = result["primary"]
    require(row["stationConfirmed"], "样本站位未获确认")
    require(result["improved"], "预选指标无可比收益，请改选或保留原稿")
    require(
        all(number(answer[k]) and answer[k] == v for k, v in values.items()),
        "与同对实测的前值、后值或变化方向矛盾",
    )
    cost = answer["cost"]
    require(isinstance(cost, str) and cost in result["costs"], "需指明实测代价键")
    name, unit, _ = METRICS[result["metric"]]
    start, end = row["pair"]["groups"]
    subject = " → ".join(p.rsplit("/", 1)[-1] for p in (start, end))
    return dict(
        choice=key,
        advantage=f"{subject}，{name} {values['before']} → {values['after']}（{values['delta']:+}{unit}）",
        cost=result["costs"][cost],
    )


def decide(run, log, context):
    """D may correct an unsupported choice once. Never infer a replacement winner."""
    request = context
    for attempt in (1, 2):
        answer = run.ask("D", "propose", DECIDE, request)
        try:
            return accept(answer, context["trials"])
        except Invalid as exc:
            log("contradiction", attempt=attempt, reply=answer, reason=str(exc))
            request = dict(context, correction=str(exc))
    return dict(choice="base", advantage="保留原稿", cost="复核仍与实测矛盾")
