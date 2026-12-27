"""SupportReview-1. Return one unanswered question to its original E. Local ENU m."""

from copy import deepcopy

from . import (
    access,
    assembly,
    components,
    content_delivery,
    content_evidence,
    content_trials,
    design_review,
    handoff_pending,
    handoff_support,
    portable,
)
from .common import canonical, digest, require

VERSION = "SupportReview-1"


def keep_origin(run, task, question, before, after):
    """Allow a composition study but keep a pending content source intact."""
    if before is after or not (question or {}).get("delivery"):
        return after
    run.log(
        "support_isolation",
        version=VERSION,
        task=task.id,
        support=question.get("support"),
        source=before[1].id,
        trial=after[1].id,
        reason="原叶交付仍绑定原稿，隔离构图试案",
        applied=False,
    )
    return before


def provisional(run, task, text, study, original, trial):
    """Measure the light trial independently. No old views or permission to build."""
    q = study.get("supportQuestion")
    if not q or not q.get("delivery"):
        return study
    held = handoff_support.binding(original, text, q)
    packet = q["delivery"]
    require(held.get("status") == "pending", "已核实内容须在原稿保留")
    point = held["support"]
    boxes = access.geometry(*trial[:2])
    require(point in boxes and boxes[point] == held["boxM"], "试稿改变原承载叶")
    packet = deepcopy(packet)
    packet["cellsHash"] = digest(canonical(trial[0].cells))
    content_delivery.bind(packet, trial[1], boxes)
    require(packet["touch"] == held["touch"], "试稿改变原叶接触")
    face = held["measurement"]["observedFrom"]
    front = access.fronts(trial[0]).get(held["group"])
    require(front, "试稿缺少原使用面")
    measured = content_evidence.measure(
        trial, point, edge=face if face != front else None
    )
    content_delivery.measure(packet, measured, "pending")
    require(
        all(packet["measurement"][k] == v for k, v in held["measurement"].items()),
        "试稿改变原使用站位或通行",
    )
    current = dict(q, delivery=packet, provisional=True)
    # A question may have already been bound by an earlier caller. Never re-sign it.
    handoff_support.binding(trial, text, current)
    run.log(
        "support_remeasured",
        task=task.id,
        version=VERSION,
        source=original[1].id,
        delivery=deepcopy(packet),
    )
    return dict(study, supportQuestion=current)


def referred(run, parent, question):
    """Only the last valid decision on this exact question can claim the return."""
    rows = [
        row
        for row in run.events
        if row.get("event") == "content_trial"
        and row.get("task") == parent.id
        and row.get("stage") == "existing_choice"
    ]
    if not rows:
        return False
    row = rows[-1]
    reply = row.get("reply")
    source = row.get("source")
    packet = question.get("delivery")
    if not (
        isinstance(reply, dict)
        and set(reply) == {"site", "reason"}
        and reply["site"] == "refer"
        and isinstance(reply["reason"], str)
        and 0 < len(reply["reason"].strip()) <= 300
        and isinstance(packet, dict)
        and isinstance(source, dict)
    ):
        return False
    views = packet.get("measurement", {}).get("views", {})
    return (
        packet.get("status") == "pending"
        and packet.get("quote") == question.get("quote")
        and packet.get("support") == question.get("support")
        and all(
            source.get(k) and source[k] == packet.get(k)
            for k in ("support", "assetHash", "cellsHash")
        )
        and isinstance(views, dict)
        and len(views) == 2
        and all(isinstance(v, dict) and v.get("hash") for v in views.values())
        and source.get("imageHashes") == {k: v["hash"] for k, v in views.items()}
        and any(
            r.get("event") == "content_trial"
            and r.get("task") == parent.id
            and r.get("stage") == "referred"
            and r.get("handoff") == question
            for r in run.events
        )
    )


def referral(run, parent, built, question):
    """Accept only a deliberate E referral after a measured existing-object check."""
    events = [e for e in run.events if e.get("task") == parent.id]
    require(
        not any(e["event"] == "support_return" for e in events),
        "同一负责人已经回收此任务",
    )
    rows = [e for e in events if e["event"] == "content_trial"]

    def one(stage):
        matches = [r for r in rows if r["stage"] == stage]
        require(len(matches) == 1, "缺少唯一的原件证据 · " + stage)
        return matches[0]

    choices = [r for r in rows if r["stage"] == "existing_choice"]
    require(
        choices
        and referred(run, parent, question)
        and not any(
            r["stage"] in ("proposal", "checked", "diagnosis", "checkpoint")
            for r in rows
        )
        and canonical(one("referred")["handoff"]) == canonical(question),
        "仅可回收原 E 主动上交且未经裁决的原叶任务",
    )
    point = question["support"]
    focus = one("focus")["choice"]
    observed = one("observed")
    proof = deepcopy(one("measured")["proof"])
    require(
        focus["support"] == point
        and focus["quote"] == question["quote"]
        and observed["key"] == one("measured")["key"] == "base"
        and all(proof[k] == observed[k] for k in ("assetHash", "cellsHash", "support"))
        and proof["assetHash"] == built[1].id
        and proof["support"] == point
        and proof["contactPaths"] == observed["paths"],
        "原盲辨或承载任务已改变",
    )
    shots = one("cameras")["shots"]
    expected = {k: v["hash"] for k, v in proof["views"].items()}
    require(
        choices[-1]["source"]["imageHashes"] == expected
        and {
            k: v["hash"]
            for k, v in question["delivery"]["measurement"]["views"].items()
        }
        == expected,
        "原观察与交付图不符",
    )
    proof.update(
        blind=observed["blind"],
        vision=observed["vision"],
        visionSelection=observed["selection"],
    )
    return focus, proof, shots, one("site")["sites"], choices[-1]["reply"]["reason"]


def resume(flow, parent, owner, text, question, plan, rooms, initial, summary, gap):
    """Only local additions can be retained. Both rooms still need independent review."""
    run = flow.run
    held = handoff_support.binding(initial, text, question)
    side = plan["placement"]
    require(
        held.get("status") == "pending"
        and not question.get("provisional")
        and side["original"] == held
        and side["role"] == "aux"
        and plan["aux"] == side["room"] == held["group"].rpartition("/")[0] == gap["id"]
        and not set(side["reserved"]).intersection((plan["main"], plan["aux"]))
        and handoff_support.overlaps(text, held["quote"], plan["auxQuote"]),
        "仅能在原稿授权辅室继续原承载任务",
    )
    require(
        design_review.allowed(run, parent, owner, "content_trials", images=True),
        "原内容负责人无写域或观察额度",
    )
    packet = deepcopy(question["delivery"])
    point = content_delivery.check_source(packet, initial)
    focus, proof, shots, original_sites, reason = referral(
        run, parent, initial, question
    )
    points = content_evidence.inventory(initial[0])
    require(point in points, "原叶已不在当稿清单")
    sites = portable.rects(access.geometry(*initial[:2]), point, points[point]["front"])
    require(sites and canonical(sites) == canonical(original_sites), "原空区已失效")
    scope = dict(
        intent=text,
        confirmedDetail=packet["confirmedDetail"],
        focus=focus,
        returnReview=dict(
            previous=reason,
            mainQuote=plan["mainQuote"],
            auxQuote=plan["auxQuote"],
            gap=plan["gap"],
            link=plan["link"],
            scope="D 退回原叶核查。仅处理 focus.quote。交接设想不作硬要求。保留原物，可回选空区试建、沿用或拒绝。",
        ),
    )
    run.log(
        "support_return",
        task=parent.id,
        owner=owner,
        version=VERSION,
        assetHash=initial[1].id,
        support=point,
        sites=sites,
        review=scope["returnReview"],
    )
    chosen = content_trials.attempt(
        flow,
        parent,
        initial,
        point,
        dict(available=False, limitM=None),
        shots,
        proof,
        scope,
        points,
        delivery=packet,
        sites=sites,
    )
    require(
        design_review.allowed(run, parent, owner, "content_trials", images=True),
        "回收后权限已变",
    )
    result = initial
    if chosen:
        result = chosen["built"]
        kit = chosen["kit"]
        paths = kit["sourcePaths"]
        require(
            set(components.difference(initial[0], result[0])) == set(paths),
            "试案须仅增加原承载面的新件",
        )
        roots = [
            path for path, part in zip(paths, kit["parts"], strict=True) if part[1] == 0
        ]
        handoff_pending.verify_attachment(initial, result, text, packet, roots)
        content_delivery.measure(packet, chosen["proof"], "retained")
    else:
        content_delivery.measure(packet, proof, "existing")
    require(
        handoff_pending.delivery_state(result, text, packet)["state"] == "current",
        "收件复核与候选不符",
    )
    reason = "原叶局部已复核，两室实物流转和其他要求仍待核实"
    updated = assembly.update_review(
        summary, list(rooms.values()), gap, "uncertain", reason
    )
    if chosen:
        from collections import Counter

        c = result[0]
        updated["floorParts"] = [
            dict(
                id=k,
                name=r["name"],
                parts=dict(Counter(c.cells[i][1] for i in c.room_parts[k])),
            )
            for k, r in rooms.items()
        ]
        for k in ("supplement", "existing"):
            updated.pop(k, None)
    run.log(
        "support_result",
        task=parent.id,
        version=VERSION,
        owner=owner,
        delivery=packet,
        source=initial[1].id,
        reason=reason,
    )
    return result, dict(
        updated,
        handoff=dict(
            adopted=bool(chosen),
            responsibility="content",
            scope="localOnly",
            activityVerified=False,
            support=point,
            status=packet["status"],
            reason=reason,
        ),
    )
