"""Responsibility-1. One owner for an activity gap. WIR-C2 ENU m, angles rad, HFOV deg."""

from . import access, components, handoff_entry, handoff_reference, portable
from .common import Invalid, canonical, digest, fields, require

VERSION = "Responsibility-1"
ROUTE = """先决定本次缺口的唯一负责人。supports 是由当前实物量取的可用表面候选，boxM 沿建筑东、北、上（米），freeM 为可用装配空区的局部宽深高。对照原句、分室和现有证据，明确主体与摆放位置。若两室需同一实物或上下游材料，主区 E 独占可携带样件设计权，辅区 E 仅负责接收与存取。即便同款物件在两处都缺失，也只分派一次。若本次缺口是独立落地设施、无实物流转或需要先保留或核实单室旧物，交 skip，回到原单室检查。不要把台面上的物件派去地面。不可仅凭房名、柜名假定实物充分。"""
SCOPE = """你负责从用户原话中界定两室的共享物件，不看任何拟建零件名。只交 {"objectQuote":"可单独携带的物件自身的连续原文","quotes":["物件类别","原话点名的部位或外形逐项拆开"],"supportQuote":"主区支承面连续原文","kind":"assembly"}。quotes 每一项必须从 objectQuote 内逐字截取。对象本身与所在房间、支承家具、放置数量或取用方式分开。这些环境要求始终由两室整体核验。需要多个独立部件才能表现时选 assembly。明确仅需简单材料或单件实物选 simple。用户未指定要在两室传递的具体物件、由负责人自拟共享材料时选 proposed，objectQuote 空字符串且 quotes 空数组。未点名主区支承面则 supportQuote 留空。禁止补写用户没说的要求。"""


def log(run, task, key, **data):
    run.log("responsibility_" + key, version=VERSION, task=task.id, **data)


def horizontal(b, path, frames):
    x, y, _, u, v, t = b
    if path.rpartition("/")[0] not in frames:
        return False
    return (
        0.58 <= t <= 1.5
        and max(u - x, v - y) >= 0.60 - 1e-6
        and min(u - x, v - y) >= 0.33 - 1e-6
        and t - b[2] <= 0.13 + 1e-6
    )


def surfaces(initial):
    """Show real supports to D without suggesting which object should occupy them."""
    c = initial[0]
    frames = access.fronts(c)
    boxes = access.geometry(*initial[:2])
    result = []
    for p in c.index.paths:
        if not horizontal(boxes[p], p, frames):
            continue
        front = frames[p.rpartition("/")[0]]
        free = portable.rects(boxes, p, front)
        limits = sorted({tuple(r["limitM"]) for r in free.values()})
        result.append(
            dict(path=p, front=front, boxM=boxes[p], freeM=[list(v) for v in limits])
        )
    return result


def representative_surfaces(data):
    """Bound a large transfer inquiry by a physical sample of each family."""
    from collections import defaultdict

    # D chooses a room pair. The actual handoff then measures its own contact
    # surface and validates placement. Never invent an averaged support.
    compact = dict(data, inventory=[], supports=[])
    for room in data["inventory"]:
        families = defaultdict(list)
        for g in room["groups"]:
            kind = g["path"].rsplit("/", 1)[-1].rstrip("0123456789")
            families[(kind, g.get("process"))].append(g)
        compact["inventory"].append(
            dict(
                room,
                groups=[
                    dict(items[0], totalOfKind=len(items))
                    for items in families.values()
                ],
            )
        )
    by_room = defaultdict(dict)
    for row in data["supports"]:
        path = row["path"].split("/")
        family = tuple(k.rstrip("0123456789") for k in path[2:])
        by_room["/".join(path[:2])].setdefault(family, row)
    compact["sampleRule"] = (
        "每室同种陈设仅列一个实物样本与总数。支承面按房间和种类抽样，未列出不代表不存在。仅供分派，最终交接面需复测。"
    )
    room_rows = [list(v.values()) for v in by_room.values()]
    budget = 25200 - len(canonical(compact))
    for i in range(max(map(len, room_rows), default=0)):
        for choices in room_rows:
            if i < len(choices):
                cost = len(canonical(choices[i])) + 1
                if cost <= budget:
                    compact["supports"].append(choices[i])
                    budget -= cost
    return compact


def decide(run, task, initial, context):
    from . import handoff

    supports = surfaces(initial)
    data = dict(context, supports=supports)
    if "entrySurvey" in data and len(canonical(data)) > 26000:
        data.pop("entrySurvey")
    if getattr(initial[0], "landmark_massing", None) and len(canonical(data)) > 26000:
        data = representative_surfaces(data)
    require(len(canonical(data)) <= 26000, "首层支承面清单超出本次分派预算")
    rooms = [r["id"] for r in context["inventory"]]
    guide = handoff.PLAN + ROUTE
    placement = context.get("placement")
    if placement:
        guide += handoff_reference.ROUTE
    if "entrySurvey" in data:
        guide += handoff_entry.GUIDE
    for attempt in (1, 2):
        reply = run.ask("D", "propose", guide, data)
        try:
            if isinstance(reply, dict) and set(reply) == {"skip"}:
                require(handoff.valid_text(reply["skip"]), "单室分派缺少依据")
            else:
                if "entrySurvey" in data:
                    handoff.pair(handoff_entry.core(reply), context["intent"], rooms)
                else:
                    handoff.pair(reply, context["intent"], rooms)
                handoff_reference.role(context["intent"], reply, placement)
        except Invalid as exc:
            log(run, task, "invalid", attempt=attempt, reason=str(exc), reply=reply)
            if attempt == 2:
                raise
            guide += "上次分派无效 · " + str(exc) + "。只用所给房间编号和连续原文。"
            if placement or "entrySurvey" in data:
                data = dict(data, previous=reply, error=str(exc))
                require(len(canonical(data)) <= 26000, "分派校正证据超出预算")
            continue
        log(
            run,
            task,
            "decision",
            request=data,
            reply=reply,
            assetHash=initial[1].id,
            route="fixture"
            if "skip" in reply
            else "entryInquiry"
            if "entryRequest" in reply
            else "handoff",
        )
        return reply


def bind_scope(answer, text):
    from . import sample_review

    fields(answer, "objectQuote quotes supportQuote kind")
    obj = answer["objectQuote"]
    support = answer["supportQuote"]
    kind = answer["kind"]
    require(
        isinstance(obj, str)
        and obj in text
        and isinstance(support, str)
        and support in text
        and (not support or support.strip() and support not in obj),
        "主体与支承必须分开引用原文",
    )
    require(
        kind in ("assembly", "simple", "proposed")
        and (kind == "proposed") == (not obj),
        "必须区分明示物件与代理自拟的共享材料",
    )
    # Preserve every part of the original text, including punctuation, quantities and locations.
    before, _, after = text.partition(obj) if obj else (text, "", "")
    parts = [s for s in (before, after) if s.strip()]
    sample_review.check_scope(
        dict(objectQuote=obj, quotes=answer["quotes"], surroundings=[]), text
    )
    return dict(answer, surroundings=parts)


def quoted_span(answer, text, plan):
    """Preserve features the reviewer already quoted after a subject in one main clause."""
    if not isinstance(answer, dict) or not isinstance(answer.get("quotes"), list):
        return answer
    obj = answer.get("objectQuote")
    main = plan["mainQuote"]
    names = answer["quotes"]
    if (
        not isinstance(obj, str)
        or not obj.strip()
        or not names
        or len(names) > 8
        or not all(isinstance(s, str) and s.strip() and s in main for s in names)
        or main.count(obj) != 1
        or text.count(main) != 1
    ):
        return answer
    extra = [s for s in names if s not in obj]
    if not extra or any(main.count(s) != 1 for s in extra):
        return answer
    start = main.index(obj)
    if any(main.index(s) < start for s in extra):
        return answer
    end = max(main.index(s) + len(s) for s in extra)
    span = main[start:end]
    if any(sep in span for sep in "。；！？;!?\n") or text.count(span) != 1:
        return answer
    aux = plan["auxQuote"]
    if aux and any(s in aux for s in extra):
        return answer
    return dict(answer, objectQuote=span)


def scope(run, task, text, plan):
    guide = SCOPE
    context = dict(intent=text, mainQuote=plan["mainQuote"], auxQuote=plan["auxQuote"])
    if "placement" in plan:
        context["placement"] = plan["placement"]
        guide += "本次有两处关联原话。objectQuote 必须逐字出自主区 mainQuote，含原物和点名的可见结构。另一处引用和原叶仍保留，不得把省略指代当成实物或自拟材料。"
    if "pendingQuote" in plan:
        context["pendingQuote"] = plan["pendingQuote"]
        guide += "本次仅处理 pendingQuote 中明确的共享物件，不能接管单室已有任务或另拟物件。仍须保留原文中其他要求。"
    for attempt in (1, 2):
        answer = run.ask("Q", "assess", guide, context)
        try:
            expanded = quoted_span(answer, text, plan)
            result = bind_scope(expanded, text)
            if "placement" in plan:
                require(
                    result["objectQuote"]
                    and result["objectQuote"] in plan["mainQuote"]
                    and result["supportQuote"] in plan["mainQuote"],
                    "实物定义与主区支承须来自主区原物引文，不能仅凭另一处放置要求",
                )
                result["placement"] = plan["placement"]
            if "pendingQuote" in plan:
                require(
                    result["objectQuote"]
                    and result["objectQuote"] in plan["pendingQuote"],
                    "共享物件须逐字出自未决范围",
                )
            if expanded != answer:
                log(run, task, "span", reply=answer, bound=expanded["objectQuote"])
        except Invalid as exc:
            log(
                run,
                task,
                "scope_invalid",
                reply=answer,
                attempt=attempt,
                reason=str(exc),
            )
            if attempt == 2:
                raise
            guide += "上次格式无效 · " + str(exc) + "。逐字摘录，不得组合多个片段。"
            continue
        log(run, task, "scope", **result)
        return result


def claim(run, main, aux, initial, plan, scope, point, points):
    choices = [v for v in points.values() if v["path"] == point]
    require(
        len(choices) == 1
        and components.within(point, plan["main"])
        and main.id != aux.id,
        "交接面或责任范围无效",
    )
    fact = dict(
        assetHash=initial[1].id,
        owner=main.id,
        receiver=aux.id,
        main=plan["main"],
        aux=plan["aux"],
        support=choices[0],
        scope=scope,
    )
    fact["binding"] = digest(canonical(fact))
    log(run, main, "claim", **fact)
    return fact
