"""PendingHandoff-1. Independent cross-room work after a local check, WIR-C2 ENU m."""

from collections import Counter

from . import (
    access,
    activity,
    content_evidence,
    handoff,
    handoff_support,
    responsibility,
    sight,
)
from .common import Invalid, canonical, digest, fields, require, uid

VERSION = "PendingHandoff-1"
GUIDE = """你负责单室检查后仍待处理的跨室活动。按 intent 原文逐项核对当前 inventory、实测 supports、已有 owners 和单室结果。delivery 中 assumptions 和 unverified 均非用户要求。不能把桌旁当台上，不能用地面代替指定支承。不能重复派发已负责的事项，也不能用一处达标覆盖其他位置或活动。
只有原文另有尚未处理、需要两室共享同一物件或流转材料的独立任务才交 {"action":"assign","quote":"包含该物件和关联要求的连续原文","plan":{"main":"主室id","aux":"另一室id","mainQuote":"主区原文","auxQuote":"辅区原文","link":"上下游实物与双方分工，标明自拟部分","gap":"实物缺口与选择依据"}}。quote 不能与已认领原文重叠。主区设计共享物件，辅区负责接收，双方可反提或拒绝。当前工具仅支持有真实主区使用面和辅区层架的交接。
若需由已有负责人改提，交 {"action":"counter","owner":"已有负责人编号","quote":"其已领原文","reason":"冲突和反提建议"}。当前条件不能落实交 {"action":"reject","reason":"证据或能力限制"}。无独立跨室要求时交 {"action":"skip","reason":"依据"}。不得按房名推断已有用途或新增硬要求。"""


def check_measurement(c, boxes, point, measured):
    """Front access and an agent's side observation are independent facts."""
    require(isinstance(measured, dict) and measured, "缺少承载面测量")
    front = content_evidence.route(c, boxes, point)
    face = measured.get("observedFrom")
    require(isinstance(face, str), "观察侧无效")
    route = (
        front
        if face == front["front"]
        else content_evidence.edge_routes(c, boxes, point).get(face)
    )
    require(route, "观察侧无效")
    expected = dict(
        frontStatus=front["status"],
        status=route["status"],
        standingM=route.get("standingM"),
        lengthM=route.get("lengthM"),
    )
    require(
        all(k in measured and measured[k] == v for k, v in expected.items()),
        "观察方向、站位或路径状态不符",
    )


def delivery_state(built, text, delivery=None):
    """Inspect an optional ContentDelivery-1 without inheriting any acceptance."""
    if delivery is None:
        return dict(state="absent")
    c, asset = built[:2]
    if not isinstance(delivery, dict):
        return dict(state="stale", reason="交付包格式无效")
    group = delivery.get("group")
    point = delivery.get("support")
    quote = delivery.get("quote")
    try:
        require(
            delivery.get("version") == "ContentDelivery-1"
            and delivery.get("axes") == "ENU"
            and delivery.get("units") == "m",
            "交付版本、坐标或单位不符",
        )
        require(
            delivery.get("intent") == text
            and handoff.valid_text(quote)
            and quote in text
            and delivery.get("status") in ("pending", "existing", "retained"),
            "交付范围或引文待核对",
        )
        require(
            delivery.get("assetHash") == asset.id
            and delivery.get("cellsHash") == digest(canonical(c.cells)),
            "交付稿已改变",
        )
        boxes = access.geometry(c, asset)
        require(
            isinstance(point, str)
            and point in boxes
            and point.rpartition("/")[0] == group
            and responsibility.horizontal(boxes[point], point, access.fronts(c)),
            "原承载叶无效",
        )
        require(
            delivery.get("boxM") == boxes[point]
            and delivery.get("touch") == content_evidence.contacts(boxes, point),
            "承载叶或直接接触件不符",
        )
        check_measurement(c, boxes, point, delivery.get("measurement"))
    except Invalid as exc:
        return dict(
            state="stale",
            reason=str(exc),
            support=point,
            quote=quote,
            unresolved=delivery.get("unresolved"),
        )
    return dict(state="current", packet=delivery)


def preserved_contacts(after, delivery):
    point = delivery["support"]
    boxes = access.geometry(*after[:2])
    require(point in boxes and boxes[point] == delivery["boxM"], "原承载叶已改变")
    touch = content_evidence.contacts(boxes, point)
    require(set(delivery["touch"]) <= set(touch), "原接触件丢失")
    return boxes, touch


def verify_attachment(before, after, text, delivery, roots):
    """A local addition must touch this exact support on the new mesh."""
    require(
        delivery_state(before, text, delivery)["state"] == "current", "承载交付须重测"
    )
    require(
        delivery["status"] == "pending"
        and isinstance(roots, list)
        and roots
        and all(isinstance(p, str) for p in roots)
        and len(set(roots)) == len(roots),
        "新增根件或原承载叶无效",
    )
    boxes, touch = preserved_contacts(after, delivery)
    base = delivery["boxM"]
    require(
        set(roots).isdisjoint(before[0].index.paths)
        and set(roots) <= set(touch)
        and all(
            base[i] - 2e-5 <= boxes[root][i]
            and boxes[root][i + 3] <= base[i + 3] + 2e-5
            for root in roots
            for i in (0, 1)
        ),
        "新增根件未直接贴合原承载叶",
    )
    return dict(
        version=VERSION, assetHash=after[1].id, support=delivery["support"], touch=touch
    )


def owners_for(text, summary, owners, state, local_owner):
    """Reserve the local selection only, never the entire compound activity."""
    result = list(owners)
    claimed = [r.get("quote") for r in result if isinstance(r, dict)]
    choice = summary.get("existing", {}).get("choice", {})
    if choice.get("quote") and choice["quote"] not in claimed:
        result.append(
            dict(owner=local_owner, quote=choice["quote"], path=choice.get("path"))
        )
        claimed.append(choice["quote"])
    if state["state"] == "current":
        packet = state["packet"]
        if packet["quote"] not in claimed:
            result.append(
                dict(owner="content", quote=packet["quote"], path=packet["support"])
            )
    require(
        all(
            isinstance(r, dict)
            and handoff.valid_text(r.get("owner"))
            and handoff.valid_text(r.get("quote"))
            and r["quote"] in text
            for r in result
        ),
        "已有负责人或原文范围无效",
    )
    return result


def decision(reply, text, rooms, owners):
    """Validate D's decision. A counterproposal cannot generate a write grant."""
    require(isinstance(reply, dict), "缺少跨室决定")
    action = reply.get("action")
    if action in ("skip", "reject", "counter"):
        fields(
            reply,
            "action owner quote reason" if action == "counter" else "action reason",
        )
        require(handoff.valid_text(reply["reason"]), "缺少跨室处置依据")
        if action == "counter":
            require(
                any(
                    (reply["owner"], reply["quote"]) == (r["owner"], r["quote"])
                    for r in owners
                ),
                "反提须交给原负责人",
            )
        return
    fields(reply, "action quote plan")
    quote = reply["quote"]
    require(
        action == "assign"
        and handoff.valid_text(quote)
        and text.find(quote) == text.rfind(quote) >= 0,
        "跨室任务须绑定唯一原文",
    )
    for r in owners:
        require(
            not handoff_support.overlaps(text, quote, r["quote"]),
            "已有负责人，不重复派工",
        )
    handoff.pair(reply["plan"], text, rooms)


def after_local(
    flow, parent, owner, text, study, current, summary, *, delivery=None, owners=()
):
    """Dispatch at most one independent pair. Do not re-enter the single-room branch."""
    run = flow.run
    keys = ("handoff_main", "handoff_aux")
    if (
        not all(
            getattr(run.model, k, False)
            for k in ("room_handoff", "responsibility_review", "portable_design")
        )
        or run.approved_changes
        or parent.depth >= 6
        or len(run.tasks) > 94
        or "handoff" in summary
        or (
            "pendingHandoff" in summary
            and summary["pendingHandoff"].get("status") != "remeasure"
        )
        or any(owner + "/" + k in getattr(parent, "delegated", ()) for k in keys)
    ):
        return current, summary
    rooms = {r["id"]: r for r in sight.inventory(current[0])}
    if len(rooms) < 2:
        return current, summary
    question = study.get("supportQuestion") or {}
    if delivery is None:
        delivery = (question or study.get("layoutQuestion") or {}).get("delivery")
    if delivery is None and "pendingHandoff" in summary:
        return current, summary
    state = delivery_state(current, text, delivery)
    base = dict(
        version=VERSION,
        task=parent.id,
        assetHash=current[1].id,
        cellsHash=digest(canonical(current[0].cells)),
        localENU="m",
    )
    if state["state"] == "current":
        # The final floor observation omits assessment. Keep the original leaf's scope separate.
        base["localScope"] = {
            key: delivery.get(key)
            for key in ("quote", "support", "status", "unresolved")
        }
    children = []
    selected = current
    reply = None

    def finish(status, **details):
        record = dict(
            base,
            status=status,
            deliveryState=state["state"],
            retainedHash=selected[1].id,
            recheckLocal=selected[1].id != current[1].id
            or selected[0].cells != current[0].cells,
            **details,
        )
        run.log("handoff_pending_result", **record)
        updated = dict(summary, pendingHandoff=record)
        if selected is not current:
            updated["floorParts"] = [
                dict(
                    id=k,
                    name=v["name"],
                    parts=dict(
                        Counter(
                            selected[0].cells[i][1] for i in selected[0].room_parts[k]
                        )
                    ),
                )
                for k, v in rooms.items()
            ]
        return selected, updated

    if state["state"] == "stale":
        return finish("remeasure", pending=state)
    if question:
        try:
            base["supportTask"] = handoff_support.binding(
                current, text, dict(question, delivery=delivery)
            )
        except Invalid as exc:
            return finish("remeasure", reason=str(exc))
    try:
        local_owner = (
            next(
                (
                    t.id
                    for t in list(run.tasks.values())
                    if t.parent == parent.id and owner + "/assemblyRevision" in t.scope
                ),
                "assemblyRevision",
            )
            if isinstance(run.tasks, dict)
            else "assemblyRevision"
        )
        # A probe of a different group is not a transfer of the original owner's task.
        choice = summary.get("existing", {}).get("choice", {})
        origin = question or state.get("packet")
        if (
            origin
            and choice.get("path") != origin["group"]
            and not any(
                isinstance(r, dict) and r.get("quote") == origin["quote"]
                for r in owners
            )
        ):
            owners = [
                *owners,
                dict(owner="content", quote=origin["quote"], path=origin["support"]),
            ]
        held = owners_for(text, summary, owners, state, local_owner)
        if question and not any(r["quote"] == question["quote"] for r in held):
            held.append(
                dict(owner="content", quote=question["quote"], path=question["support"])
            )
        inventory = list(rooms.values())
        catalog = activity.physical(*current[:2], inventory)
        request = dict(
            **base,
            intent=text,
            owners=held,
            delivery=state,
            local=summary.get("assessment"),
            query=summary.get("query"),
            inventory=activity.inventory(catalog, inventory),
            supports=responsibility.surfaces(current),
        )
        require(len(canonical(request)) <= 26000, "跨室分派证据超出预算")
        reply = run.ask("D", "propose", GUIDE, request)
        run.log("handoff_pending_decision", **base, request=request, reply=reply)
        decision(reply, text, rooms, held)
        if reply["action"] != "assign":
            return finish(reply["action"], decision=reply)
        require(
            isinstance(summary.get("assessment", {}).get("checks"), list),
            "缺少单室检查记录",
        )
        plan = dict(reply["plan"], pendingQuote=reply["quote"])
        require(
            not any(
                "entrySlots" in r and r["id"] in (plan["main"], plan["aux"])
                for r in current[0].subdivision["level1"]
            ),
            "预留入口不可占用",
        )
        for role, key in zip(("main", "aux"), keys):
            children.append(
                run.part(parent, owner, key, plan[role] + " · " + reply["quote"])
            )
        run.log(
            "handoff_pending_claim",
            **base,
            quote=reply["quote"],
            main=children[0].id,
            aux=children[1].id,
        )
        candidate, result = handoff.exchange(
            flow, *children, text, plan, rooms, current, summary, study, early=True
        )
        if result["adopted"]:
            if state["state"] == "current":
                preserved_contacts(candidate, delivery)
            selected = candidate
        return finish(
            "adopted" if result["adopted"] else "declined",
            decision=reply,
            exchange=result,
        )
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        selected = current
        return finish("blocked", decision=reply, reason=str(exc)[:240])
    finally:
        for child in children:
            if run.active():
                run.deliver(
                    child,
                    child.brief(),
                    {next(iter(child.scope)): selected[1].id},
                    uid(),
                )
