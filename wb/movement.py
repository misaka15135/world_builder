"""Movement-1. E queries WIR-C2 first-floor bases, local ENU metres."""

import shapely

from . import access, activity, activity_space, components, sight
from .common import Invalid, fields, require

VERSION = "Movement-1"
LIMIT = 6
GUIDE = """你是首层设计师 E。按用户原话和 Q 发现的问题自行决定改案。每次只交一个工具请求，reason 限120字。每稿至多6次请求。按 nextTools 选择下一步。range 只查一次即返回双轴，仔细核对正负和上下界。invariantBlocks 是与站位带相对静止且完全覆盖它的障碍，移动对应组不可能修通，已从可选键排除。各基底 bases 按 baseStep 标识，0 是原稿，1 仅在实际重排后出现，追加位移必须指明 1，不可再交该 order。每次位移都相对所选基底，不能在预测上累加。
优先查实阻挡物能否独立移动。若阻挡和目标同属一个组，整组平移不会改变相对净距。movable 中有 leaves 的键代表整簇，用该键作 group，禁止拆零件。locked 禁动。使用面和已有邻区通行受保护。accessOnly 为 true 只查通行，否则还要满足 query 视线。入口 x=0 朝北，boxM 是西南东北界，坐标米。
{"tool":"range","baseStep":0,"group":"movable完整键","reason":"查什么"} 查单轴区间。allowedM 是另一轴为零时目标位置不冲突的位移区间，clearCenterM 另排除站位带中心包络占用。避开区间端点。碰撞和站位净空不能证明可达。
{"tool":"preview","baseStep":0,"group":"同一键","deltaM":[向东米数,向北米数],"reason":"依据范围提出位移"} 必须先查该键 range，再提交自选非零位移，各轴不超过3米。可两轴一起移。回看预测中仍被阻挡的实物、位置或丢失的邻区，再改方向、大小或对象。勿重复。prediction 仅为通行预测，要求入口观察时还须看 sightPrediction。movesSurface 指是否移动使用面，movedRoots 是实际移动对象。无 buildRef 不得试建。
{"tool":"build","ref":数字,"reason":"为何试建"} 用本稿预检可行的 ref 试建，不能改参数。
{"tool":"layout","baseStep":0,"order":["完整房间id"],"arrangement":"keep","reason":"为何需要重排"} 可直接试建同排新布局，按西到东交 row 全部 ID 各一次。row 为空时禁用。arrangement 仅调整目标室，选 keep、axial、paired、offset、perimeter。moves 仅为中心视线估计。尊重原话方位和全部已有设施。
{"tool":"keep","reason":"无法修正的具体依据"} 无安全改法时保留原稿。"""


def subtract(intervals, low, high):
    """Remove an open forbidden displacement interval."""
    out = []
    for a, b in intervals:
        if high <= a or low >= b:
            out.append([a, b])
            continue
        if a <= low:
            out.append([a, low])
        if high <= b:
            out.append([high, b])
    return out


def overlaps(a, b, i):
    return a[i] < b[i + 2] and b[i] < a[i + 2]


def limits(c, room_id, key, groups, boxes):
    area, walls = access.shift_boundaries(c, room_id, key, groups)
    item = groups[key]
    # A disconnected island can collide with static members of its parent.
    if "parent" in item:
        leaves = item["leaves"]
        for p, box in boxes.items():
            if (
                p not in leaves
                and components.within(p, item["parent"])
                and any(box[2] < boxes[q][5] and boxes[q][2] < box[5] for q in leaves)
            ):
                walls[p] = list(access.rect(box))
    return area, walls


def ranges(c, room_id, key, groups, boxes, route):
    area, walls = limits(c, room_id, key, groups, boxes)
    box = groups[key]["boxM"]
    result = dict(
        boxM=box, innerRoomM=area, axes={}, movesSurface=key == route["target"]
    )
    band = route.get("standBandM")
    for i, axis in enumerate(("east", "north")):
        lo = max(-3, area[i] - box[i])
        hi = min(3, area[i + 2] - box[i + 2])
        intervals = [[lo, hi]] if lo <= hi else []
        conflicts = {}
        for name, b in walls.items():
            if overlaps(box, b, 1 - i):
                low, high = b[i] - box[i + 2], b[i + 2] - box[i]
                if low < hi and high > lo:
                    conflicts[name] = [round(low, 5), round(high, 5)]
                    intervals = subtract(intervals, low, high)

        def rounded(rows):
            return [[round(a, 5), round(b, 5)] for a, b in rows if b - a > 1e-5]

        detail = dict(allowedM=rounded(intervals), excludedM=conflicts)
        if band and not result["movesSurface"]:
            x, y = (band[0] + band[2]) / 2, (band[1] + band[3]) / 2
            r = route["request"]["widthM"] / 2
            center = [x - r, y - r, x + r, y + r]
            if overlaps(box, center, 1 - i):
                intervals = subtract(
                    intervals, center[i] - box[i + 2], center[i + 2] - box[i]
                )
            detail["clearCenterM"] = rounded(intervals)
        result["axes"][axis] = detail
    return result


def forecast(built, focus, route, boxes, overrides):
    c, asset = built[:2]
    shifted = {}
    for p, b in boxes.items():
        owner = next((q for q in overrides if components.within(p, q)), None)
        if owner:
            delta = overrides[owner]["moveM"]
            b = [round(x + dx, 5) for x, dx in zip(b, delta * 2)]
        shifted[p] = b
    target = route["target"]
    require(route.get("front"), "无朝向，无法预检")
    base = dict(
        target=target, request=route["request"], routeVerified=False, neighbors={}
    )
    from . import journey

    result = access.trace(
        c,
        focus["physical"],
        route["request"],
        route["front"],
        access.fronts(c),
        activity_space.snapshot(c, asset, focus),
        shifted,
        base,
    )
    return journey.attach(c, focus, result)


def predict_sight(built, focus, overrides, views):
    """Rigid translations of the measured triangles, before a new asset is made."""
    c, asset, slots = built[:3]
    target = focus["physical"]["path"]
    pieces = sight.partition(
        c, asset, slots, target, core=activity.masks(focus), translations=overrides
    )
    poses = sight.cameras(c.size[1])
    return {k: sight.measure(pieces, target, poses[k])[0] for k in views}


def brief(route):
    return {
        k: v
        for k, v in route.items()
        if k
        in (
            "target",
            "front",
            "request",
            "surfaceBoxM",
            "standBandM",
            "firstHit",
            "blockers",
            "obstacleBoxesM",
            "status",
            "reason",
            "standingM",
            "nearestM",
            "lengthM",
            "neighbors",
            "bottleneck",
            "bottleneckStage",
            "journey",
        )
    }


def invariant_blocks(route, groups):
    """A stand covered entirely by relatively stationary boxes cannot be cleared."""
    if route.get("bottleneckStage") != "stand" or not route.get("standBandM"):
        return {}
    band = shapely.box(*route["standBandM"])
    radius = route["request"]["widthM"] / 2 - 1e-5
    blocked = {}
    for key, item in groups.items():
        surface_moves = key == route["target"]
        fixed = {}
        for p, box in route.get("obstacleBoxesM", {}).items():
            moved = (
                p in item["leaves"] if "leaves" in item else components.within(p, key)
            )
            if moved == surface_moves:
                x, y, u, v = access.rect(box)
                expanded = shapely.box(x - radius, y - radius, u + radius, v + radius)
                if expanded.intersects(band):
                    fixed[p] = expanded
        if fixed and shapely.union_all(list(fixed.values())).covers(band):
            blocked[key] = list(fixed)
    return blocked


def next_tools(available, queried, previews, row, remaining):
    actions = dict(keep=True)
    if row:
        actions["layout"] = True
    if previews:
        actions["build"] = list(previews)
    if remaining >= 2 and queried:
        actions["preview"] = [dict(baseStep=n, group=k) for n, k in sorted(queried)]
    if remaining >= 3:
        choices = [
            dict(baseStep=b["baseStep"], group=k)
            for b in available
            for k, g in b["movable"].items()
            if not g["locked"]
            and k not in b["invariantBlocks"]
            and (b["baseStep"], k) not in queried
        ]
        if choices:
            actions["range"] = choices
    return actions


def preview(basis, room_id, boxes, action, overrides, original, tool, result):
    """Record partial evidence on rejection without granting a build reference."""
    from .floor_review import ROUTES, sufficient

    built, f, route, groups = basis
    c = built[0]
    key = action["group"]
    _, walls = limits(c, room_id, key, groups, boxes)
    bound = [a + d for a, d in zip(groups[key]["boxM"], action["deltaM"] * 2)]
    hits = [
        p for p, b in walls.items() if overlaps(bound, b, 0) and overlaps(bound, b, 1)
    ]
    result.update(
        proposedBoxM=bound,
        conflicts=hits,
        movedRoots=list(overrides),
        movesSurface=key == route["target"],
    )
    require(not hits, "位移与固定部件冲突")
    predicted = forecast(built, f, route, boxes, overrides)
    result.update(prediction=brief(predicted))
    try:
        access.check_access(original, predicted)
    except Invalid as exc:
        raise Invalid("预检未通过，" + str(exc).replace("试建", "预测")) from exc
    if tool:
        views = predict_sight(built, f, overrides, (*ROUTES[tool], "verify"))
        result.update(sightPrediction=views, widthPx=sight.WIDTH)
        require(
            sufficient(views, tool),
            "通行预测通过，入口或复核视点仍缺少核心构件证据",
        )


def propose(run, task, step, ctx, room_id, summary, row, moves, trials, bases):
    from .floor_review import layout

    original = bases[0][2]
    focus = summary["activityEvidence"]
    available = [
        dict(
            baseStep=i,
            assetHash=built[1].id,
            movable=groups if route.get("target") and route.get("front") else {},
            invariantBlocks=invariant_blocks(route, groups),
            roomBoundsM=f["physical"]["roomBoundsM"],
            access=brief(route),
        )
        for i, (built, f, route, groups) in bases.items()
    ]
    run.log(
        "movement_bases",
        task=task.id,
        step=step,
        version=VERSION,
        localENU="m",
        bases=available,
    )
    previous = [
        dict(
            edit=t["edit"],
            error=t.get("error"),
            **({} if focus.get("accessOnly") else dict(views=t.get("views"))),
        )
        for t in trials
    ]
    context = dict(
        intent=ctx["intent"],
        query=summary["query"],
        accessOnly=focus.get("accessOnly", False),
        rooms=ctx["rooms"],
        row=row,
        moves=moves,
        bases=available,
        previous=previous,
        protectedNeighbors=[k for k, ok in original["neighbors"].items() if ok],
    )
    if not context["accessOnly"]:
        context["views"] = summary.get("views")
    seen = []
    history = []
    queried = set()
    previews = {}
    measured = {}
    for ref in range(1, LIMIT + 1):
        run.check()
        remaining = LIMIT + 1 - ref
        actions = next_tools(available, queried, previews, row, remaining)
        req = run.ask(
            "E",
            "propose",
            GUIDE,
            dict(
                context,
                history=list(history),
                remainingIncludingNow=remaining,
                nextTools=actions,
            ),
            task,
        )
        stamp = dict(task=task.id, version=VERSION, step=step, ref=ref)
        run.log("movement_request", **stamp, nextTools=actions, request=req)
        result = {}
        edit = None
        try:
            require(
                isinstance(req, dict)
                and isinstance(req.get("reason"), str)
                and req["reason"].strip(),
                "需要工具和依据",
            )
            name = req.get("tool")
            require(
                isinstance(name, str) and name in actions,
                "只能用 nextTools 中的工具。已查范围请直接 preview，通过后 build",
            )
            if name == "keep":
                fields(req, "tool reason")
                edit = dict(order=[], arrangement="keep", reason=req["reason"])
            elif name == "build":
                fields(req, "tool ref reason")
                require(
                    type(req["ref"]) is int and req["ref"] in previews,
                    "只能引用本稿已通过预检的 ref",
                )
                edit = dict(previews[req["ref"]], reason=req["reason"])
            else:
                n = req.get("baseStep")
                require(type(n) is int and n in bases, "必须指明已有基底 baseStep")
                built, _, route, groups = bases[n]
                c = built[0]
                result.update(baseStep=n, assetHash=built[1].id)
                if name == "layout":
                    fields(req, "tool baseStep order arrangement reason")
                    require(n == 0 and row, "仅可从原稿重排未保护的同排房间")
                    plan = {k: req[k] for k in ("order", "arrangement", "reason")}
                    floors, _ = layout(c, room_id, plan)
                    require(
                        not any(
                            "order" in t["edit"]
                            and layout(c, room_id, t["edit"])[0] == floors
                            for t in trials
                        ),
                        "重复布局，请用上一基底追加预检或改案",
                    )
                    edit = plan
                else:
                    require(name in ("range", "preview"), "未知工具")
                    fields(
                        req,
                        "tool baseStep group reason"
                        + (" deltaM" if name == "preview" else ""),
                    )
                    key = req["group"]
                    require(
                        route.get("target")
                        and route.get("front")
                        and isinstance(key, str)
                        and key in groups
                        and not groups[key]["locked"],
                        "基底中没有该可动键",
                    )
                    if n not in measured:
                        measured[n] = access.geometry(c, built[1])
                    boxes = measured[n]
                    if name == "range":
                        require((n, key) not in queried, "已返回该键两轴范围，不可重查")
                        require(
                            dict(baseStep=n, group=key) in actions["range"],
                            "移动该键不能改变阻挡与站位带的相对位置",
                        )
                        result.update(ranges(c, room_id, key, groups, boxes, route))
                        queried.add((n, key))
                    else:
                        require((n, key) in queried, "请先对该基底和组件调用 range")
                        action = dict(
                            group=key, deltaM=req["deltaM"], reason=req["reason"]
                        )
                        overrides = access.shift(c, room_id, action, groups)
                        if n:
                            action["baseStep"] = n
                        require(
                            not any(
                                all(
                                    old.get(k) == action.get(k)
                                    for k in ("baseStep", "group", "deltaM")
                                )
                                for old in seen + [t["edit"] for t in trials]
                            ),
                            "重复位移，请根据反馈调整",
                        )
                        seen.append(action)
                        tool = (
                            None if context["accessOnly"] else summary["query"]["tool"]
                        )
                        preview(
                            bases[n],
                            room_id,
                            boxes,
                            action,
                            overrides,
                            original,
                            tool,
                            result,
                        )
                        previews[ref] = action
                        result.update(buildRef=ref)
        except Invalid as exc:
            result["error"] = str(exc)[:400]
        run.log("movement_result", **stamp, result=result, edit=edit)
        if edit is not None:
            return edit
        history.append(dict(ref=ref, request=req, result=result))
    return dict(order=[], arrangement="keep", reason="查询预算耗尽，未提交有效试案")
