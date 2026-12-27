"""PickupReview-1. Read-only endpoints of a retained LayoutTransfer-1 walk, ENU m."""

from copy import deepcopy

from . import access, content_evidence, handoff_transfer, portable, sample_review
from .common import Invalid, canonical, digest, fields, number, require, vector

VERSION = "PickupReview-1"
SELECT = """按原文判断本次步行是否需要取送具体实物。start 是取用面，end 是交接面。步行通过不能证明持物。touch 只说明接触，parts 只说明归属。只可在 groups 中选一整件，不得用家具、附属部件、同名物或邻台代替。交 {"mode":"select","root":"完整实例路径","quotes":["原文物件及明示特征逐项摘录"],"reason":"选件和两端依据"}。缺件或取用不明交 {"mode":"requestChange","reason":"须改的实物与依据"}，无法满足或无需取送交 {"mode":"reject","reason":"依据"}。不改稿。"""
RETURN = """你是原负责人。核对所选整件、来源、两面、独立辨认和取放缺口。只交 {"mode":"reject","reason":"依据"} 或用 requestChange 请求改物件。仅当 gaps 为空、实物与原文逐项相符，才可用 submit 送独立复核。端点静态净空不证明途中持物、人体操作或活动完成。"""


def endpoints(text, built, walk, boxes):
    """Bind the ordered leaves without computing a second walk."""
    c, asset = built[:2]
    request = walk.get("request") or {}
    ends = walk.get("ends") or []
    require(
        walk.get("version") == "LayoutTransfer-1"
        and walk.get("localENU") == "m"
        and walk.get("assetHash") == asset.id
        and walk.get("cellsHash") == digest(canonical(c.cells))
        and walk.get("walkingVerified") is True
        and number(walk.get("lengthM"), 0)
        and isinstance(request, dict)
        and isinstance(request.get("quote"), str)
        and request["quote"].strip()
        and request["quote"] in text
        and request.get("widthM") in (0.60, 0.75, 0.90)
        and isinstance(ends, list)
        and len(ends) == 2
        and all(isinstance(leg, dict) for leg in ends)
        and request.get("sourceRef")
        == digest(
            canonical(
                [
                    walk["version"],
                    text,
                    asset.id,
                    c.index.paths,
                    c.cells,
                    c.subdivision["level1"],
                ]
            )
        )[:16],
        "步行未证或与当前稿不符",
    )
    frames = access.fronts(c)
    for side, leg in zip(("start", "end"), ends):
        surface = request.get(side)
        require(isinstance(surface, str) and surface in boxes, "缺少实测承载叶")
        group = surface.rpartition("/")[0]
        require(
            leg.get("status") == "reached"
            and leg.get("surface") == surface
            and c.index.nodes[surface].get("parentId") == group
            and leg.get("room") == group.rpartition("/")[0]
            and leg.get("surfaceBoxM") == boxes[surface]
            and vector(leg.get("standingM"), 2)
            and group in frames
            and frames[group] == leg.get("front"),
            "步行端点与当稿实物面不符",
        )
    require(ends[0]["room"] != ends[1]["room"], "取送必须跨室")
    path = walk.get("pathM")
    require(
        isinstance(path, list)
        and len(path) >= 2
        and path[0] == ends[0]["standingM"]
        and path[-1] == ends[1]["standingM"],
        "步行记录未衔接取用和交接站位",
    )
    return ends


def instances(c, start):
    for room in c.subdivision["level1"]:
        kit = room.get("portableKit")
        if kit:
            for root, place, paths in portable.addresses(kit):
                if place["support"] == start:
                    yield root, (kit, place, paths)


def whole(built, root, group, boxes):
    """Reject partial assemblies and copies whose original cannot be verified."""
    c = built[0]
    kit, place, paths = group
    support = place["support"]
    parent = support.rpartition("/")[0]
    nodes = c.index.nodes
    require(
        nodes.get(root, {}).get("parentId") == parent
        and nodes[root].get("kind") == "portable"
        and all(nodes.get(p, {}).get("parentId") == root for p in paths)
        and {c.index.paths[i] for i in c.index.members(root)} == set(paths),
        "父组或整件子件不完整",
    )
    portable.verify(c)
    source = kit["sourcePaths"]
    if paths != source:
        models = [
            room["portableKit"]
            for room in c.subdivision["level1"]
            if "portableKit" in room
            and not room.get("shelfStock")
            and room["portableKit"]["sourcePaths"] == source
        ]
        require(len(models) == 1, "副本缺少唯一原件")
        portable.verify_pair(built, models[0], kit, support)
    portable.measure(kit, place, paths, boxes)
    roots = [p for p, row in zip(paths, kit["parts"]) if row[1] == 0]
    require(
        roots and set(roots) <= set(content_evidence.contacts(boxes, support)),
        "根件未接触所选取用面",
    )
    return dict(
        root=root,
        paths=paths,
        sourcePaths=source,
        roots=roots,
        parents=[row[1] for row in kit["parts"]],
        supportBridge=kit.get("supportBridge"),
    )


def approach(center, leg, size):
    """Translate just beyond the front edge, keeping the measured orientation."""
    front = leg["front"]
    axis = 0 if front in ("east", "west") else 1
    positive = front in ("east", "north")
    edge = leg["surfaceBoxM"][axis + (3 if positive else 0)]
    point = list(center)
    point[axis] = edge + (1 if positive else -1) * (
        size[axis] / 2 + handoff_transfer.MARGIN
    )
    return point


def clearance(boxes, paths, start, end):
    """Test extraction and placement separately. No pose, grip or transit claim."""
    hull = [min(boxes[p][k] for p in paths) for k in range(3)]
    hull.extend(max(boxes[p][k] for p in paths) for k in range(3, 6))
    size = handoff_transfer.extent(hull)
    center = handoff_transfer.center(hull)
    obstacles = {k: v for k, v in boxes.items() if k not in paths}
    lifted = [*center[:2], center[2] + handoff_transfer.LIFT]
    pull = [center, lifted, approach(lifted, start, size)]
    hit = handoff_transfer.sweep(obstacles, pull, None, size)
    landing = handoff_transfer.landing(
        obstacles, end["surface"], size, end["standingM"]
    )
    put = []
    block = None
    if landing:
        high = [*landing[:2], landing[2] + handoff_transfer.LIFT]
        put = [approach(high, end, size), high, landing]
        block = handoff_transfer.sweep(obstacles, put, None, size)
    return dict(
        boxM=hull,
        pickupPathM=pull,
        pickupBlocked=hit,
        pickupClear=not hit,
        landingM=landing,
        placementPathM=put,
        placementBlocked=block,
        placementClear=bool(landing and not block),
    )


def reason(reply, modes):
    require(
        reply["mode"] in modes
        and isinstance(reply["reason"], str)
        and 0 < len(reply["reason"].strip()) <= 400,
        "须明确取送处置和实物依据",
    )


def inspect(run, task, text, built, walk, *, previous=None):
    """Call with the original building task and retained (construction, asset, slots)."""
    if not walk or not walk.get("walkingVerified") or run.approved_changes:
        return None
    require(
        run.tasks.get(task.id) is task and task.state == "active",
        "取送复核须由当前原任务负责",
    )
    c, asset = built[:2]
    gaps = []
    record = dict(
        version=VERSION,
        task=task.id,
        assetHash=asset.id,
        localENU="m",
        activityVerified=False,
        carryVerified=False,
        walkingVerified=False,
        scope="仅独立核对整件身份、正面取出与另一面放入，未证途中携带或实际交还。",
        gaps=gaps,
    )

    def finish():
        record.setdefault("status", "reject")
        run.log("handoff_pickup", **record)
        return record

    boxes = access.geometry(c, asset)
    try:
        start, end = endpoints(text, built, walk, boxes)
    except Invalid as exc:
        gaps.append(str(exc))
        return finish()
    surface = start["surface"]
    parent = surface.rpartition("/")[0]
    catalog = dict(instances(c, surface))
    record.update(
        walkingVerified=True,
        request=walk["request"],
        lengthM=walk["lengthM"],
        start=surface,
        end=end["surface"],
        touch=content_evidence.contacts(boxes, surface),
        endTouch=content_evidence.contacts(boxes, end["surface"]),
    )
    if not catalog:
        gaps.append("取用面没有登记的独立便携实例")
    if (
        isinstance(previous, dict)
        and previous.get("assetHash") == asset.id
        and previous.get("choice", {}).get("path") == parent
    ):
        verdict = previous.get("verdict") or {}
        record["priorCheck"] = dict(
            path=parent, quote=previous["choice"].get("quote"), verdict=verdict
        )
        if verdict.get("status") != "match":
            gaps.append("同稿该组独立取证尚未确认")
    data = dict(
        intent=text,
        walk=deepcopy(record),
        groups={r: v[2] for r, v in catalog.items()},
        parts=[
            dict(path=p, parent=c.index.nodes[p]["parentId"])
            for p in c.index.paths
            if p.startswith(parent + "/")
        ],
    )
    if len(canonical(data)) > 26000:
        gaps.append("取用面完整清单超出复核预算")
        return finish()
    selection = run.ask("E", "propose", SELECT, data, task)
    record["selection"] = selection
    if isinstance(selection, dict) and selection.get("mode") in (
        "reject",
        "requestChange",
    ):
        try:
            fields(selection, "mode reason")
            reason(selection, ("reject", "requestChange"))
        except Invalid as exc:
            gaps.append(str(exc))
            return finish()
        gaps.append(selection["reason"])
        record["status"] = selection["mode"]
        return finish()
    try:
        fields(selection, "mode root quotes reason")
        reason(selection, ("select",))
        target = selection["root"]
        quotes = selection["quotes"]
        if isinstance(target, str) and target in c.index.nodes:
            record["selectedParent"] = c.index.nodes[target].get("parentId")
        require(
            isinstance(target, str) and target in catalog,
            "所选目标不是取用面上的完整便携实例",
        )
        require(
            isinstance(quotes, list)
            and 1 <= len(quotes) <= 8
            and all(isinstance(q, str) and q.strip() and q in text for q in quotes)
            and len(set(quotes)) == len(quotes),
            "须逐项引用原物要求",
        )
        kit, place, paths = catalog[target]
        record["item"] = whole(built, target, catalog[target], boxes)
        report = clearance(boxes, paths, start, end)
        record["clearance"] = report
        if not report["pickupClear"]:
            gaps.append("整件提起或向外取出受阻")
        if not report["placementClear"]:
            gaps.append("交接面无可证落位或放入受阻")
        if not gaps:
            proof = sample_review.observe(run, task, built, kit, place, paths, "pickup")
            record["blind"] = proof["blind"]
            record["visible"] = proof["visible"]
            record["observationSignature"] = proof["signature"]
            if len(proof["visible"]) < 2:
                gaps.append("可辨构件不足")
            else:
                checks = sample_review.features(run, task, quotes, proof, paths)
                record["features"] = checks
                gaps.extend(row["quote"] for row in checks if not row["paths"])
                cited = {p for row in checks for p in row["paths"]}
                if len(cited) == 1 and cited.isdisjoint(record["item"]["roots"]):
                    gaps.append("仅有一个附属部件可辨，未证实整件")
    except Invalid as exc:
        gaps.append(str(exc))
    decision = run.ask(
        "E", "propose", RETURN, dict(intent=text, evidence=deepcopy(record)), task
    )
    try:
        fields(decision, "mode reason")
        reason(decision, ("submit", "requestChange", "reject"))
    except Invalid as exc:
        gaps.append(str(exc))
        return finish()
    record["decision"] = decision
    if gaps and decision["mode"] == "submit":
        gaps.append("缺证不可提交")
    else:
        record["status"] = decision["mode"]
    return finish()
