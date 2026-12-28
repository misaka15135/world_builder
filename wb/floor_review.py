"""FloorReview-1. Bounded Q → E → F inspection of a new first floor before handoff."""

from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

from . import (
    access,
    activity,
    arrival_route,
    furniture_brief,
    movement,
    sight,
    vision_room_scope,
    vision_rooms,
)
from .common import Invalid, canonical, digest, fields, require, uid
from .model import NETWORK_ERRORS

VERSION = "FloorReview-1"
ROUTES = {
    "scan": ("passage", "west", "east"),
    "forward": ("passage",),
    "threshold": ("threshold",),
}
SELECT = """你是独立质量员。仅依据 intent 中适用于首层的原话和首层实物清单，找首层最可能不满足的要求，选择一次本地工具调用。其他层由各自工序检查，禁止把其他楼层的要求绑定到首层或因清单只有首层就认定楼上缺少物件。只交 tool、quote、target、reason 四字段。
明确要求某物或区域可见时，优先选视线工具。scan 为进门正看及左右转头，forward 为进门仅正看，threshold 为门外看。target 必须从 groups 复制一个代表该活动的核心实物 path，不能以附属标记代替。缺目标、缺视点或无明确视线要求时，用 parts 查看最存疑房间的实际零件以核对用途，target 复制房间 id。quote 是用户原话的连续片段，不能改写或把设计推断当成原话。reason 用一两句解释检验对象及其与要求的关系。"""
RECOGNIZE = """现场未提供房名、建筑用途或需求。只交 {"uses":[{"id":"编号","observed":"活动或物件与实物依据"}]}。根据每一组 physical 的构件及数量独立判断最容易辨认的活动或物件，不能据零件数猜测整件数。只写能由具体构造直接支持的内容，无法区分的写不确定。每个编号一条，每条限80字。"""
ACTIVITIES = """独立核实首层每间房的实际用途。只交 {"checks":[{"id":"房间id","activity":"使用者在这里做什么","status":"supported","reason":"实物依据或缺口"}]}。按 floorParts 的每个房间各写一项，包括用户最关心的主要场所，不能只检查 query.target。blind 是不知道房名和原话的另一轮辨认。盲辨得到不同用途或无法辨认时，只有存在明确的新实物依据才能填 supported，不能将可能挪用当作活动已经落实。根据 intent 还原主要活动，用实物组和零件验证这些活动需要的站位、朝向、操作面、工具或留空。忽略房名后若只剩与活动无关的通用家具，不能判为已支持。status 为 supported（有实物依据）、uncertain（缺少证据）、conflict（实物妨碍活动）。区分原话与可替换的自拟方案，不要强制某一种未指名的设备。reason 须指出实物与活动的关系，限100字。"""
ACTIVITIES += """ 另加顶层 probe 字段，按盲辨与需求差距最大或最缺实证的活动，选一次补证。probe 为 {"id":"房间id","tool":"doorway"}。doorway 从室门外观察各组像素并测量，dimensions 只测全部组网格包围盒，入口预留只能用 dimensions。只在所有房间证据充分时可填 null。"""
FOLLOW = """独立复核这个房间。给出 {"status":"supported","path":"实物组路径","reason":"证据或缺口"}。只凭本次可核实的用途做判断。supported 必须在 observation.groups 中指定一个核心实物的 path 并说明能辨认此项活动的直接依据。物件可用于多种活动时，不能从房名或原话补全未见的用途、内容物或动作空间。若盲辨主要指向其他活动，本次也无直接证据消除疑点，必须选 uncertain。实物有妨碍选 conflict。后两种 path 可空。"""
ASSESS = """根据本地实测决定下一步，只交 decision、reason。decision 为 repair（将有证据的视线缺陷交首层 E）、uncertain（视线缺少依据，说明缺口）或 keep（抽查无缺陷）。reason 说明依据。只核对所选目标的视线，区分明确要求与可替换的自拟功能。visiblePx 是本机深度测试后的像素，projectedPx 是忽略其他构件时的像素，blockers 为最近遮挡者及像素数。不能把遮挡或极少像素当作清晰可见。"""
REVISE = """你是首层返工 E。依据实物中心、遮挡者和原话自行设计一份局部调整。只交 {"order":["房间id", "..."],"arrangement":"keep","reason":"选择依据"}。order 按从西到东重排 row 内全部房间 id，每个恰好一次。可移动任一房间，保留各室宽深、用途、开口和已有设备。入口在 x=0 朝北。moves 试算只移动目标房间时每种顺序的目标中心横坐标与穿过该室前沿的位置，crossesOpening 为中心视线能否通过开口的平面估计，未考虑室内家具。可另提顺序。若目标被邻室墙面挡住，单改家具往往无效。arrangement 必须是一个字符串，只调整目标房间，可选 keep、axial、paired、offset、perimeter。换布局不能削减已有设备。不能违反用户指定的相对位置。避免复制失败方案。没有安全改法交空数组和 keep。"""
VERIFY = """独立复核首层局部变更。仅交 pass 布尔、issues 字符串数组。核对 intent 对应的实物和可见性、指定方位、分室与用途是否被破坏，before 是本次新建中 E 自拟的未交付试案，用户没有确认该草稿坐标。授权变更整排顺序及目标室家具排布，保留各室编号、宽深、开口、设备。凭稳定 path 追踪物件，同一编号随房间移动不算错绑。用户原话和 approvedChanges 指定的方位必须保留，不得从旧坐标推定用户指定了方位。views 为同机位实物像素，verify 是额外眼点。按所选工具的视点判断，scan 为 passage、west、east 中至少一个方向可见，不要求全部方向、门外或整件无遮挡。不能推断完整动线、审美、其他活动或照度。这次只裁定能否采纳局部变更，原稿已有无关问题留给全局验收。"""


def select(reply, text, rooms):
    fields(reply, "tool quote target reason")
    tool, quote, target = reply["tool"], reply["quote"], reply["target"]
    require(
        isinstance(quote, str) and quote.strip() and quote in text,
        "抽查缺少用户原文依据",
    )
    require(
        isinstance(reply["reason"], str) and 0 < len(reply["reason"]) <= 500,
        "抽查说明无效",
    )
    require(isinstance(tool, str) and tool in (*ROUTES, "parts"), "未授权的观察工具")
    for room in rooms:
        if target in (
            [room["id"]] if tool == "parts" else [u["path"] for u in room["groups"]]
        ):
            return room["id"]
    raise Invalid("目标未绑定到本层实物")


def row_for(c, room_id):
    """A movable run cannot cross the centre aisle, a reserved station or another row."""
    rooms = c.subdivision["level1"]
    target = next(r for r in rooms if r["id"] == room_id)
    _, y, _, end = target["boundsM"]
    row = []
    for r in rooms:
        a, b, d, e = r["boundsM"]
        if (
            (b, e) != (y, end)
            or r.get("northDoor")
            or any(
                key in r
                for key in (
                    "entrySlots",
                    "lineSlots",
                    "serviceSlots",
                    "stations",
                    "workroom",
                    "extras",
                )
            )
        ):
            continue
        row.append(r)
    row.sort(key=lambda r: r["boundsM"][0])
    require(
        target in row
        and all(a["boundsM"][2] == b["boundsM"][0] for a, b in zip(row, row[1:])),
        "目标涉及保留位置、跨排或通道，暂不能重排",
    )
    return row


def layout(c, room_id, edit):
    fields(edit, "order arrangement reason")
    order, mode = edit["order"], edit["arrangement"]
    if isinstance(mode, dict) and set(mode) == {room_id}:
        mode = mode[room_id]
    row = row_for(c, room_id)
    ids = [r["id"] for r in row]
    require(
        isinstance(order, list)
        and all(isinstance(v, str) for v in order)
        and sorted(order) == sorted(ids),
        "必须严格保留本排房间编号",
    )
    require(mode in ("keep", "axial", "paired", "offset", "perimeter"), "未知家具排列")
    floors = deepcopy(c.subdivision)
    rooms = floors["level1"]
    by_id = {r["id"]: r for r in rooms}
    if mode != "keep":
        by_id[room_id]["arrangement"] = mode
    x = row[0]["boundsM"][0]
    positions = [i for i, r in enumerate(rooms) if r["id"] in ids]
    for j, (i, key) in enumerate(zip(positions, order)):
        r = by_id[key]
        a, b, d, e = r["boundsM"]
        right = round(x + (d - a), 6)
        r.update(boundsM=[x, b, right, e], firstInRow=j == 0)
        rooms[i] = r
        x = right
    require(
        x == row[-1]["boundsM"][2] and floors != c.subdivision, "改案越界或未改变布局"
    )
    entry = deepcopy(c.arrival)
    if route := entry.get("route"):
        names = [r["id"] for r in rooms if "entrySlots" not in r]
        destination = route["rooms"][route["destination"] - 1]
        route.update(rooms=names, destination=names.index(destination) + 1)
        if route["wallM"]:
            walls = arrival_route.wall_sites(rooms, -(c.size[1] - 1.16) / 2 + 0.9)
            require(walls, "原导向墙无支承")
            nearest = min(walls, key=lambda w: abs(w[1] - route["wallM"][1]))
            route.update(wallM=nearest, wall=nearest[0])
    return floors, entry


def options(c, row, room_id, target, tool):
    """Centre-line estimates for the designer. Never substitute for a mesh test."""
    rooms = {r["id"]: r for r in row}
    other = [k for k in rooms if k != room_id]
    room = rooms[room_id]
    a, b, d, _ = room["boundsM"]
    x, y = next(u["centerM"] for u in furniture_brief.units(c) if u["path"] == target)
    eye = sight.entry_cameras(c.size[1])[ROUTES[tool][0]][0][1]
    opening = room.get("opening", "door")
    half = {"door": 0.52, "wide": 1.2, "open": (d - a - 0.1) / 2}[opening]
    left = row[0]["boundsM"][0]
    result = []
    for i in range(len(row)):
        center = left + x - a
        crossing = center * (b - eye) / (y - eye)
        result.append(
            dict(
                order=other[:i] + [room_id] + other[i:],
                centerXM=round(center, 3),
                crossingXM=round(crossing, 3),
                crossesOpening=abs(crossing - left - (d - a) / 2) < half,
            )
        )
        if i < len(other):
            x0, _, x1, _ = rooms[other[i]]["boundsM"]
            left += x1 - x0
    return result


def check_trial(old, new, study, *, added=()):
    before, after = old[3], new[3]
    require(
        all(
            after["layers"].get(k) == v
            for k, v in before["layers"].items()
            if k != "level1"
        ),
        "返工影响了首层外的构件",
    )

    def groups(build):
        return sorted(
            (u["path"], u.get("mount", ""))
            for u in furniture_brief.units(build)
            if u["kit"] != "fittings"
        )

    require(
        sorted(groups(old[0]) + [(key, "") for key in added]) == groups(new[0]),
        "返工改变已有实物组或工序",
    )
    require(
        all(r["unique"] and r["groups"] for r in after["interiorLevels"].values()),
        "复建后楼层重复或家具缺失",
    )

    def failures(build):
        report = SimpleNamespace(warnings=[])
        furniture_brief.report(build, dict(interiorStudy=study, evidence={}), report)
        return set(report.warnings)

    require(failures(new[0]) <= failures(old[0]), "返工引入空间、位置、关系或容量问题")


def direct(view):
    return "primaryPx" not in view or (
        view["primaryPx"] >= 106
        and view["surfacePx"] >= 24
        and all(view["corePx"].values())
    )


def score(views, tool):
    return max(
        (views[k]["visiblePx"] for k in ROUTES[tool] if direct(views[k])), default=0
    )


def sufficient(views, tool):
    # Sampling guard, never a semantic pass. Cross-check a second eye position.
    return (
        score(views, tool) >= 530
        and views["verify"]["visiblePx"] >= 106
        and direct(views["verify"])
    )


def report(run, task, decision, **data):
    run.log("floor_review", task=task.id, version=VERSION, decision=decision, **data)


def activities(reply, rooms):
    fields(reply, "checks")
    rows = reply["checks"]
    remaining = {r["id"] for r in rooms}
    require(isinstance(rows, list) and len(rows) == len(rooms), "需要逐室核验活动")
    gaps = []
    for row in rows:
        fields(row, "id activity status reason")
        require(
            all(isinstance(v, str) and 0 < len(v.strip()) <= 300 for v in row.values())
            and row["id"] in remaining
            and row["status"] in ("supported", "uncertain", "conflict"),
            "房间编号或活动复核无效",
        )
        remaining.remove(row["id"])
        if row["status"] != "supported":
            gaps.append(row["id"] + " " + row["activity"] + " · " + row["reason"])
    return dict(
        checks=rows, decision="uncertain" if gaps else "keep", reason="。".join(gaps)
    )


def recognize(run, task, physical):
    if run.approved_changes:
        # The scheduler supplies those instructions to every role.
        return []
    reply = run.ask("Q", "assess", RECOGNIZE, dict(physical=physical))
    try:
        uses = checked_uses(reply, physical)
    except Invalid as exc:
        if not getattr(run.model, "residual_handoff", False):
            raise
        report(run, task, "recognition_format", reason=str(exc), reply=reply)
        reply = run.ask(
            "Q",
            "assess",
            RECOGNIZE
            + " 上次回执的编号或格式无效。每室恰好一条，合并同室所见，保留疑义。",
            dict(physical=physical),
        )
        uses = checked_uses(reply, physical)
    report(run, task, "recognition", uses=uses)
    return uses


def checked_uses(reply, physical):
    fields(reply, "uses")
    uses = reply["uses"]
    remaining = {r["id"] for r in physical}
    require(isinstance(uses, list) and len(uses) == len(remaining), "盲辨范围不完整")
    for row in uses:
        fields(row, "id observed")
        require(
            isinstance(row["id"], str)
            and row["id"] in remaining
            and isinstance(row["observed"], str)
            and 0 < len(row["observed"].strip()) <= 300,
            "盲辨回执无效",
        )
        remaining.remove(row["id"])
    return uses


def probe_activity(run, task, initial, rooms, text, reply, blind, *, reading=None):
    result = activities(dict(checks=reply["checks"]), rooms)
    request = reply.get("probe")
    if request is None:
        return result, None
    fields(request, "id tool")
    key = request["id"]
    room = next((r for r in rooms if r["id"] == key), None)
    require(room is not None, "补证对象须为实际首层房间")
    observation, images = sight.room_probe(
        run, task, *initial[:3], room, request["tool"]
    )
    previous = next(r for r in result["checks"] if r["id"] == key)
    context = dict(
        intent=text,
        activity=previous["activity"],
        observation=observation,
        blind=[r for r in blind if r["id"] == key],
    )
    after = run.ask("Q", "assess", FOLLOW, context, images=images)
    fields(after, "status path reason")
    if reading is not None:
        scope = vision_room_scope.probe(
            reading,
            request,
            previous,
            context,
            after,
            asset_hash=initial[1].id,
            image_hashes=[digest(frame) for frame in images or ()],
        )
        report(run, task, "room_probe", scope=scope)
        if not scope["applicable"]:
            return dict(
                result,
                decision="uncertain",
                reason="逐室补看未绑定有效实物 · "
                + scope["state"]
                + " · "
                + result["reason"],
            ), None
    paths = [r["path"] for r in observation["groups"]]
    require(
        after["path"] in paths
        or (after["status"] != "supported" and after["path"] == ""),
        "用途依据未绑定本室实物",
    )
    checked = dict(previous, status=after["status"], reason=after["reason"])
    final = activities(
        dict(checks=[checked if row["id"] == key else row for row in result["checks"]]),
        rooms,
    )
    report(
        run,
        task,
        "supplement",
        request=request,
        before=previous,
        after=after,
        imageCount=len(images or []),
    )
    return final, observation


def target_parts(c, target):
    return dict(Counter(c.cells[i][1] for i in c.index.members(target)))


def dispatch(flow, task, owner, ctx, study, initial, summary, blind):
    """A claimed handoff cannot be retried as a second, floor-mounted project."""
    from . import fixture_review, handoff

    model = flow.run.model
    shared = getattr(model, "room_handoff", False)
    early = (
        shared
        and getattr(model, "responsibility_review", False)
        and getattr(model, "portable_design", False)
    )
    if early:
        selected, checked = handoff.review(
            flow, task, owner, ctx["intent"], study, initial, summary, blind, early=True
        )
        if "handoff" in checked:
            return selected, checked
    chosen, checked, _ = fixture_review.review(flow, task, owner, ctx, initial, summary)
    if shared and not early:
        return handoff.review(
            flow, task, owner, ctx["intent"], study, chosen, checked, blind
        )
    return chosen, checked


def room_checks(run, task, initial, ctx, request):
    c = initial[0]
    rooms, text = ctx["rooms"], ctx["intent"]
    target = request["target"]
    evidence = dict(
        floorParts=[
            dict(
                id=r["id"],
                name=r["name"],
                parts=dict(Counter(c.cells[i][1] for i in c.room_parts[r["id"]])),
            )
            for r in rooms
        ]
    )
    report(run, task, "parts", target=target, **evidence)
    physical = [dict(id=r["id"], parts=r["parts"]) for r in evidence["floorParts"]]
    reading = vision_rooms.recognize(
        run, task, physical, asset_hash=getattr(initial[1], "id", None), built=initial
    )
    blind = reading["uses"]
    report(
        run,
        task,
        "recognition",
        uses=blind,
        ready=reading["ready"],
        unresolved=reading["unresolved"],
        objections=reading["objections"],
    )
    if not reading["ready"]:
        summary = vision_rooms.pending(request, evidence, reading)
        report(run, task, "assessment", result=summary["assessment"], imageCount=0)
        return summary, blind
    reply = run.ask(
        "Q", "assess", ACTIVITIES, dict(ctx, query=request, blind=blind, **evidence)
    )
    fields(
        reply,
        "checks probe" if isinstance(reply, dict) and "probe" in reply else "checks",
    )
    result, extra = probe_activity(
        run, task, initial, rooms, text, reply, blind, reading=reading
    )
    if extra:
        evidence["supplement"] = extra
    report(run, task, "assessment", result=result, imageCount=0)
    summary = dict(query=request, assessment=result, **evidence)
    return summary, blind


def bind_support(run, task, question, built):
    """Carry the original obligation. Measure only on the current asset."""
    from . import content_evidence, portable

    c, asset = built[:2]
    point = question["support"]
    group = question["group"]
    require(point.rpartition("/")[0] == group, "承载面与任务组不一致")
    boxes = access.geometry(c, asset)
    fronts = access.fronts(c)
    bound = dict(
        group=group, support=point, quote=question["quote"], assetHash=asset.id
    )
    for key in ("intent", "delivery"):
        if key in question:
            bound[key] = deepcopy(question[key])
    if point in boxes and group in fronts:
        bound.update(
            boxM=boxes[point],
            touch=content_evidence.contacts(boxes, point),
            available=len(portable.rects(boxes, point, fronts[group])),
        )
    else:
        bound["unavailable"] = True
    report(run, task, "support", binding=bound)
    return bound


def after_targeted(flow, task, owner, ctx, study, selected, local):
    """Only D can claim a separate exchange. Never dispatch a second floor addition."""
    from . import design_review, handoff

    run = flow.run
    if (
        len(ctx["rooms"]) < 2
        or len(run.tasks) > 94
        or task.depth >= 6
        or not all(
            getattr(run.model, k, False)
            for k in (
                "room_handoff",
                "portable_design",
                "responsibility_review",
                "residual_handoff",
            )
        )
        or not design_review.allowed(run, task, owner, "residual_handoff")
    ):
        return selected, local
    source = selected[1].id
    try:
        current = dict(ctx, rooms=sight.inventory(selected[0]))
        if "supportQuestion" in current:
            current["supportQuestion"] = bind_support(
                run, task, current["supportQuestion"], selected
            )
        query = dict(local["query"], tool="parts")
        summary, blind = room_checks(run, task, selected, current, query)
        if "blindGaps" in summary:
            local_reason = local["assessment"].get("reason", "")
            reason = " · ".join(
                filter(None, (local_reason, summary["assessment"]["reason"]))
            )
            return selected, dict(
                local,
                blindGaps=summary["blindGaps"],
                assessment=dict(
                    local["assessment"], decision="uncertain", reason=reason
                ),
            )
        result, shared = handoff.review(
            flow,
            task,
            owner,
            ctx["intent"],
            study,
            selected,
            summary,
            blind,
            early=True,
        )
        require(
            design_review.owns(run, task, owner) and selected[1].id == source,
            "交接时原稿或写域已变",
        )
        report(
            run,
            task,
            "residual",
            source=source,
            result=result[1].id,
            claimed="handoff" in shared,
            local=local["assessment"],
        )
        if "handoff" not in shared:
            return selected, local
        if result[1].id != source:
            require(
                shared["handoff"].get("adopted") is True, "未采纳的交接不可改写原稿"
            )
            from . import components

            require(
                not set(components.difference(selected[0], result[0])).intersection(
                    selected[0].index.paths
                ),
                "跨室试案改变已保留的原件",
            )
        # Preserve the original obligation, not views or a positive judgement of the old mesh.
        prior = local["assessment"]
        if prior["decision"] != "keep" or result[1].id != source:
            binding = vision_room_scope.pending(
                local, result, support=current.get("supportQuestion")
            )
            report(run, task, "pending_origin", binding=binding)
            reason = (
                binding["reason"]
                if result[1].id != source or local.get("existing")
                else (prior["reason"] or "交接后须复核原活动")
            )
            shared = dict(
                shared,
                localPending=dict(quote=local["query"]["quote"], reason=reason),
                assessment=dict(
                    shared["assessment"],
                    decision="uncertain",
                    reason=reason + " · " + shared["assessment"].get("reason", ""),
                ),
            )
        return result, shared
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        report(run, task, "residual_incomplete", source=source, reason=str(exc)[:200])
        run.warnings.append("跨室复核未完成 · " + str(exc)[:160])
        return selected, local


def inspect(flow, task, owner, text, item, study, initial):
    """No mutation of the baseline. Only a validated trial can replace it."""
    run = flow.run
    c, asset, slots, _ = initial
    rooms = sight.inventory(c)
    ctx = dict(intent=text, building=item["name"], sizeM=c.size, rooms=rooms)
    if initial[3] and initial[3].get("streetFront"):
        ctx["streetFront"] = initial[3]["streetFront"]
    if study.get("supportQuestion", {}).get("support"):
        ctx["supportQuestion"] = bind_support(
            run, task, study["supportQuestion"], initial
        )
    if study.get("layoutQuestion"):
        ctx["layoutQuestion"] = study["layoutQuestion"]
        report(run, task, "layout_question", question=study["layoutQuestion"])
    enabled = getattr(run.model, "activity_review", False)
    if len(canonical(ctx)) > 20000:
        require(not enabled, "首层实物清单超出抽查预算，活动未经核验")
        report(run, task, "skip", reason="首层实物清单超出抽查预算")
        return initial, None
    spec = (
        activity.plan(
            run,
            task,
            text,
            interior=bool(item.get("landmark") and item.get("districtLevels")),
        )
        if enabled
        else None
    )
    fixtures = getattr(run.model, "fixture_review", False)
    if fixtures:
        from . import fixture_review

        if spec and study.get("journey"):
            spec = dict(spec, journey=study["journey"])
        spec = fixture_review.scope(run, task, text, spec)
    focus = None
    if spec:
        if study.get("journey"):
            spec = dict(spec, journey=study["journey"])
        request, focus = activity.choose(run, task, initial, ctx, spec)
        if fixtures:
            chosen, checked, verified = fixture_review.targeted(
                flow, task, owner, ctx, initial, spec, request, focus
            )
            if verified is None:
                return after_targeted(flow, task, owner, ctx, study, chosen, checked)
            focus = verified
            request = dict(
                tool=focus["selection"]["tool"],
                quote=spec["hard"],
                target=focus["physical"]["path"],
                reason=focus["qualification"],
            )
        if not request:
            reason = "未找到足以证明活动的核心实物或使用面 · " + focus["reason"]
            return initial, dict(
                query=dict(
                    tool="unbound",
                    quote=spec["hard"],
                    target=focus["room"],
                    reason=reason,
                ),
                activityEvidence=focus,
                assessment=dict(decision="uncertain", reason=reason),
            )
    else:
        guide = SELECT + (
            " 本次原话未指定入口视线，只选择 parts 与房间 id。" if enabled else ""
        )
        if ctx.get("streetFront"):
            guide += " streetFront 是首层街面实测。室外橱窗、玻璃、商品陈列、遮篷均由独立立面工序核验，不能要求室内家具清单重复出现。仅选择室内物件或活动的原文。"
        request = run.ask("Q", "assess", guide, ctx)
    room_id = select(request, text, rooms)
    if enabled and not spec and request["tool"] != "parts":
        report(run, task, "redirect", request=request, reason="没有明确的用户视线要求")
        request = dict(request, tool="parts", target=room_id)
    tool, target = request["tool"], request["target"]
    report(run, task, "query", request=request, rooms=rooms)
    if tool == "parts":
        summary, blind = room_checks(run, task, initial, ctx, request)
        if "blindGaps" in summary:
            return initial, summary
        if fixtures:
            return dispatch(flow, task, owner, ctx, study, initial, summary, blind)
        if getattr(run.model, "assembly_design", False):
            from . import assembly

            try:
                return assembly.improve(flow, task, owner, ctx, initial, summary)
            except Invalid as exc:
                run.check()
                if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                    raise
                run.log(
                    "assembly_rollback",
                    task=task.id,
                    reason=str(exc)[:200],
                    retainedHash=asset.id,
                )
        return initial, summary
    else:
        core = activity.masks(focus)
        views, frames = sight.observe(run, task, c, asset, slots, target, 0, core=core)
        evidence = dict(
            views={k: views[k] for k in ROUTES[tool]},
            widthPx=sight.WIDTH,
            targetParts=target_parts(c, target),
        )
        if focus:
            evidence["activityEvidence"] = focus
    route = None
    if focus and getattr(run.model, "access_review", False):
        req = access.ask(run, task, initial, focus)
        route = access.observe(run, task, initial, focus, req, 0)
        evidence["access"] = route
    images = (
        [frames[k] for k in ROUTES[tool]]
        if frames and getattr(run.model, "vision", False)
        else None
    )
    assessment = dict(ctx, query=request, **evidence)
    guide = ASSESS + (activity.SCOPE if focus else "")
    if focus and focus.get("accessOnly"):
        guide = (
            "原话只要求到达。只交 decision 与 reason。按实测通行选择 keep（已到达）、repair（有据受阻）、uncertain（缺证），不评价入口可见性。"
            + access.GUIDE
        )
        images = None
        assessment.pop("views", None)
    elif route:
        guide = (
            guide.replace(
                "只核对所选目标的视线",
                "同时核对通行工具与入口观察，受阻时交 E 改案，accessOnly 时仅按通行裁定，视线只作参考",
            )
            + access.GUIDE
        )
    try:
        result = run.ask("Q", "assess", guide, assessment, images=images)
    except Invalid as exc:
        run.check()
        if not images or not str(exc).startswith(
            ("模型或请求参数错误", "模型服务异常", *NETWORK_ERRORS)
        ):
            raise
        run.log("vision_unavailable", task=task.id, reason=str(exc)[:160])
        result = run.ask("Q", "assess", guide, assessment)
        images = None
    fields(result, "decision reason")
    require(
        result["decision"] in ("repair", "uncertain", "keep")
        and isinstance(result["reason"], str),
        "Q 复查结论无效",
    )
    report(run, task, "assessment", result=result, imageCount=len(images or []))
    summary = dict(query=request, **evidence)
    feedback = dict(summary, assessment=result)
    sight_required = not (focus and focus.get("accessOnly"))
    if (
        (not sight_required or sufficient(views, tool))
        and (
            not route
            or (
                route["routeVerified"]
                and route.get("journey", {}).get("passed", True)
                and route.get("stationView", {}).get("sampled", True)
            )
        )
        and result["decision"] != "repair"
    ):
        return initial, dict(feedback, verification=views["verify"])
    if task.depth >= 6 or len(run.tasks) >= 96:
        report(
            run, task, "rollback", reason="局部返工已达任务预算", retainedHash=asset.id
        )
        return initial, dict(feedback, revision=0)
    child = run.part(task, owner, "sightRevision", item["name"] + " · 首层视线返工")
    chosen = initial
    try:
        chosen, summary = revise(
            flow, child, ctx, room_id, study, initial, views, feedback
        )
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        report(run, child, "rollback", reason=str(exc)[:200], retainedHash=asset.id)
        summary = dict(feedback, revision=0)
    finally:
        if run.active():
            run.deliver(
                child, child.brief(), {next(iter(child.scope)): chosen[1].id}, uid()
            )
    return chosen, summary


def revise(flow, task, ctx, room_id, study, initial, views, summary):
    from .architecture import Construction, realize

    run = flow.run
    c = initial[0]
    query = summary["query"]
    tool, target = query["tool"], query["target"]
    route = summary.get("access")
    groups = (
        access.movable(c, room_id, summary.get("activityEvidence")) if route else {}
    )
    continuation = None
    try:
        movable = row_for(c, room_id)
    except Invalid:
        if not route:
            raise
        movable = []
    if route and c.overrides:
        movable = []
    row = [r["id"] for r in movable]
    moves = options(c, movable, room_id, target, tool) if movable else []
    report(run, task, "options", moves=moves)
    trials = []
    best = initial
    best_views = views
    focus = summary.get("activityEvidence")
    bases = {0: (initial, focus, route, groups)}
    best_focus = focus
    best_route = route
    only_access = bool(focus and focus.get("accessOnly"))

    def rank(views, route):
        return (
            not route
            or (
                route["routeVerified"]
                and route.get("stationView", {}).get("sampled", True)
            ),
            only_access or sufficient(views, tool),
            score(views, tool),
        )

    selected = 0
    for step in (1, 2):
        run.check()
        if route and getattr(run.model, "movement_review", False):
            edit = movement.propose(
                run, task, step, ctx, room_id, summary, row, moves, trials, bases
            )
        else:
            edit = run.ask(
                "E",
                "propose",
                REVISE + (access.REVISE + access.GUIDE if route else ""),
                dict(
                    ctx,
                    review=summary,
                    row=row,
                    moves=moves,
                    previous=trials,
                    **(dict(movable=groups) if route else {}),
                ),
                task,
            )
        report(run, task, "proposal", step=step, edit=edit)
        try:
            require(isinstance(edit, dict), "返工提案无效")
            overrides = {}
            if route and "group" in edit:
                origin = c
                allowed = groups
                action = dict(edit)
                if "baseStep" in action:
                    require(
                        continuation and action.pop("baseStep") == step - 1,
                        "未绑定上一试案",
                    )
                    origin, allowed = continuation
                overrides = access.shift(origin, room_id, action, allowed)
                floors, entry = deepcopy(origin.subdivision), deepcopy(origin.arrival)
            else:
                fields(edit, "order arrangement reason")
                if edit["order"] == [] and edit["arrangement"] == "keep":
                    break
                require(row, "该排受保护，不能重排")
                floors, entry = layout(c, room_id, edit)
            require(
                not any(
                    isinstance(t["edit"], dict)
                    and all(
                        t["edit"].get(k) == v for k, v in edit.items() if k != "reason"
                    )
                    for t in trials
                ),
                "重复试案",
            )
            trial = Construction(
                c.p,
                c.size,
                c.clearance,
                c.fittings,
                floors,
                c.motif,
                overrides,
                c.elevation,
                dict(c.repeat_limits),
                entry_design=entry,
                public_profile=c.public_profile,
                street_front=c.frontage,
            ).make()
            if overrides:
                from . import components
                from .component_edit import preflight

                preflight(trial)
                changed = components.difference(origin, trial)
                require(
                    changed
                    and all(
                        any(components.within(k, p) for p in overrides) for k in changed
                    ),
                    "平移越过实物组选区",
                )
            built = (trial, *realize(trial, flow.builder, run.active))
            check_trial(initial, built, study)
            current = activity.refresh(built, focus) if focus else None
            if current:
                activity.log(
                    run,
                    task,
                    "remeasured",
                    step=step,
                    assetHash=built[1].id,
                    physical=current["physical"],
                )
            core = activity.masks(current)
            measured, _ = sight.observe(run, task, *built[:3], target, step, core=core)
            measured_route = None
            row_result = dict(edit=edit, views={k: measured[k] for k in ROUTES[tool]})
            if route:
                measured_route = access.observe(
                    run, task, built, current, route["request"], step
                )
                row_result["access"] = measured_route
                if step == 1 and not overrides:
                    allowed = access.movable(trial, room_id, current)
                    continuation = trial, allowed
                    bases[step] = (built, current, measured_route, allowed)
                    row_result["continuation"] = dict(
                        baseStep=step,
                        movable=allowed,
                        roomBoundsM=current["physical"]["roomBoundsM"],
                    )
                try:
                    access.check_access(route, measured_route)
                    require(
                        only_access or sufficient(measured, tool),
                        "未同时证明入口观察与使用面通行",
                    )
                except Invalid as exc:
                    row_result["error"] = str(exc)
                    trials.append(row_result)
                    report(run, task, "rejected", step=step, reason=str(exc))
                    continue
            trials.append(row_result)
            if rank(measured, measured_route) > rank(best_views, best_route):
                best, best_views, selected = built, measured, step
                best_focus, best_route = current, measured_route
            if (only_access or sufficient(best_views, tool)) and selected:
                break
        except Invalid as exc:
            run.check()
            trials.append(dict(edit=edit, error=str(exc)[:200]))
            report(run, task, "rejected", step=step, reason=str(exc)[:200])
    if selected and (only_access or sufficient(best_views, tool)):
        compare = dict(
            intent=ctx["intent"],
            query=query,
            before=ctx["rooms"],
            after=sight.inventory(best[0]),
            beforeViews=views,
            views=best_views,
        )
        if best_focus:
            compare.update(
                activityEvidence=best_focus, beforePhysical=focus["physical"]
            )
        guide = VERIFY + (activity.SCOPE if best_focus else "")
        if route:
            compare.update(beforeAccess=route, access=best_route)
            guide += (
                access.GUIDE
                + " 核对前后入口、所选使用面、邻区通行与全部用户硬要求。accessOnly 为 true 时视线仅供参考。"
            )
        if only_access:
            guide = (
                "独立复核局部调整。仅交 pass 布尔、issues 字符串数组。根据原话、前后通行测量、邻区、房间边界、已有设备与指定方位进行裁定。不要追加未要求的视线约束。"
                + access.GUIDE
            )
        verdict = run.ask("F", "check", guide, access.decision_input(compare))
        report(run, task, "verification", step=selected, verdict=verdict)
        if verdict.get("pass") is True and verdict.get("issues") == []:
            report(
                run,
                task,
                "adopt",
                step=selected,
                fromHash=initial[1].id,
                toHash=best[1].id,
            )
            return best, dict(
                query=query,
                views=best_views,
                widthPx=sight.WIDTH,
                revision=selected,
                targetParts=target_parts(best[0], target),
                **(dict(activityEvidence=best_focus) if best_focus else {}),
                **(dict(access=best_route) if best_route else {}),
            )
    report(run, task, "rollback", trials=trials, retainedHash=initial[1].id)
    return initial, dict(summary, verification=views["verify"], revision=0)
