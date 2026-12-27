"""ArtReview-8. Content questions grounded in Sight-1 observations and ENU metre bounds."""

from copy import deepcopy

import numpy as np

from . import content_evidence
from .common import require


def prior_question(events, origin, focus):
    """A returned or pending content question on this host cannot be retried as art."""
    for e in events:
        if e.get("task") != origin["task"]:
            continue
        if e.get("event") == "art_review" and e.get("stage") == "referral":
            if (
                e.get("owner") == "content"
                and e.get("path") == focus
                and all(e.get(k) == v for k, v in origin.items())
            ):
                return True
        if e.get("event") == "content_trial" and e.get("stage") == "referred":
            delivery = e.get("handoff", {}).get("delivery", {})
            if (
                delivery.get("assetHash") == origin["assetHash"]
                and delivery.get("group") == focus
            ):
                return True
    return False


def below(path, contacts, stop=None):
    """All measured vertical support candidates, without choosing a parent."""
    seen = set()
    todo = [path]
    while todo:
        for parent in contacts.get(todo.pop(), []):
            if parent not in seen:
                if parent != stop:
                    todo.append(parent)
                seen.add(parent)
    return seen


def support(survey, before):
    """Use the original ungrouped triangles. Top contact does not establish identity."""
    if not survey.parts:
        return {}
    hits = {
        s.report["opinion"].get("hitPath")
        for s in before.values()
        if s.report["opinion"]["mode"] == "image"
    }
    hits.intersection_update(survey.leaves.values())
    if not hits:
        return {}
    boxes = {}
    for i, path in survey.leaves.items():
        points = survey.pieces[i - 1][1].reshape(-1, 3)
        boxes[path] = np.round([*points.min(0), *points.max(0)], 5).tolist()
    contacts = {}
    for parent in boxes:
        for child in content_evidence.contacts(boxes, parent):
            if boxes[parent][2] < boxes[child][2]:
                contacts.setdefault(child, []).append(parent)
    relevant = hits.union(survey.parts)
    relevant.update(set().union(*(below(p, contacts) for p in relevant)))
    return dict(
        on={p: sorted(contacts[p]) for p in sorted(relevant) if p in contacts},
        boxesM={p: boxes[p] for p in sorted(relevant)},
    )


def evidence(reply, shots, parts, support, internal, activity, locked):
    """Check one C-selected claim. This is not consent to edit an existing object."""
    view, target = reply["view"], reply["target"]
    require(view in shots and target in parts, "未引用本稿观察与必要叶件")
    shot = shots[view]
    report = shot.report
    opinion = report["opinion"]
    hit = opinion.get("hitPath") if opinion["mode"] == "image" else None
    rows = internal.get(view, {}).get(target, {})
    data = dict(
        view=view,
        target=target,
        cameraMdeg=report["cameraMdeg"],
        imageHash=report["imageHash"],
        visiblePx=shot.leaves[target],
        limitation=report["limitation"],
        firstRead=deepcopy(opinion) if hit else None,
        originalViews={
            key: dict(
                cameraMdeg=other.report["cameraMdeg"],
                imageHash=other.report["imageHash"],
                visiblePx=other.leaves[target],
                limitation=other.report["limitation"],
            )
            for key, other in shots.items()
        },
    )
    diagnosis = reply.get("diagnosis", "occlusion")
    if diagnosis == "occlusion":
        blocker = reply.get("blocker")
        require(
            isinstance(blocker, str) and blocker in rows and "adjust" not in reply,
            "未证实指定叶件间的几何遮挡",
        )
        return dict(
            data,
            kind="internalOcclusion",
            blocker=blocker,
            blockedPx=rows[blocker],
            recheck=dict(metric="blockedPx", relation="decrease", keepVisible=True),
        )
    surface = reply.get("surface")
    boxes = support.get("boxesM", {})
    require(
        hit
        and hit == reply.get("hit")
        and hit != target
        and hit in boxes
        and isinstance(surface, str)
        and surface in parts
        and target != surface
        and "blocker" not in reply,
        "须核实原匿名定位、同组目标及所选支承面",
    )
    if activity:
        require(
            surface in activity["surfacePaths"] and target in activity["corePaths"],
            "不得换用另一活动或使用面",
        )
    on = support["on"]
    paths = {target, hit, surface}
    data.update(
        hit=hit,
        surface=surface,
        hitBlockedPx=rows.get(hit, 0),
        surfaceBlockedPx=rows.get(surface, 0),
    )
    if diagnosis == "identity":
        require(
            activity
            and target in activity["primaryPaths"]
            and boxes[target][5] < boxes[surface][2]
            and "adjust" not in reply,
            "未证实活动主体位于使用面下方，或混入改件操作",
        )
        data.update(
            kind="bindingQuestion",
            recheck=dict(
                metric="binding",
                requireSameActivity=True,
                verifyContact=True,
                repeatBlindRead=True,
            ),
        )
    else:
        adjust = reply.get("adjust")
        require(
            diagnosis == "priority"
            and not locked
            and not report["limitation"]
            and isinstance(adjust, str)
            and not data["hitBlockedPx"]
            and data["visiblePx"] > 0,
            "视觉主次请求缺少有效首读、可见目标或复核权限",
        )
        hit_supports = below(hit, on, surface)
        target_supports = below(target, on, surface)
        require(
            surface in on.get(adjust, [])
            and adjust in hit_supports | {hit}
            and surface in target_supports
            and adjust not in target_supports | {target},
            "首读对象与目标没有可分别核实的同面支承关系",
        )
        paths.update(hit_supports | target_supports)
        data.update(
            kind="firstReadQuestion",
            adjust=adjust,
            recheck=dict(
                metric="firstRead",
                desiredHit=target,
                keepSupport=True,
                keepVisible=True,
                preserveOtherViews=True,
            ),
        )
    data["boundsM"] = {p: boxes[p] for p in sorted(paths)}
    data["on"] = {p: on[p] for p in sorted(paths) if p in on and p != surface}
    return data
