"""ContentExisting-1. Same WIR-C2 leaf, building ENU metres, image counts in px."""

from copy import deepcopy

from . import content_evidence, content_revision, portable
from .common import canonical, digest, fields, require
from .layout_trials import words

VERSION = "ContentExisting-1"
DECIDE = """刚才 existing 只确定了观察范围。对照完整原话、确认要求和本稿 baseline，先查是否已由别的构件组实现。direct 按匿名件号从1排列，aboveOther 为同室其他组在该面上方有水平投影重叠的叶件。路径和重叠不能证明用途，图上看不清也不能断言缺件。不得删除或替换任何现有物件。
只交 {"site":"existing","reason":"已有直接接触和辨认依据，送复核"} 或 {"site":"refer","reason":"证据不足、已由他组承担或需要上级核实的事项"}。
若原话确需另补且不与原物重复，交 {"site":"sites 中的一个编号字符串","evidence":"baseline.blind 的连续原句","reason":"为何仍需新增、如何保留原物及避开遮挡"}。只可用原叶原空区。centerM 为建筑 ENU 米，limitM 为局部宽深高米。"""
INSPECT = """也可先补测一次，交 {"site":"inspect","leaf":"direct 或 aboveOther 的完整叶路径","reason":"本次要核对的关系"}。补测给出几何与原视图像素，不要求 Q 改判。引用已核实的补看时另加 relookRef，复制 relookRefs 中同一件的键。"""


def check(base, point, proof, shots, scope, boxes):
    """The existing observation cannot move to another instance or camera."""
    c, asset = base[:2]
    require(
        point == scope["focus"]["support"] == proof["support"]
        and proof["assetHash"] == asset.id
        and proof["cellsHash"] == digest(canonical(c.cells)),
        "既有观察与当前承载叶或源稿不符",
    )
    group = point.rpartition("/")[0]
    direct = content_evidence.contacts(boxes, point) if point in boxes else []
    require(
        boxes.get(point) == proof["boxM"]
        and direct == proof["touch"]
        and [p for p in direct if p.rpartition("/")[0] == group]
        == proof["contactPaths"],
        "既有观察接触或件号已变",
    )
    views = proof["views"]
    require(
        len(views) == 2
        and "station" in views
        and views.keys() == shots.keys()
        and all(
            v.get("hash")
            and v["cameraMdeg"] == shots[k]
            and len(v["partPx"]) == len(proof["contactPaths"])
            for k, v in views.items()
        ),
        "既有观察机位或件号不符",
    )
    extra = proof.get("vision", {}).get("relook", {})
    if extra.get("status") == "observed":
        selection = proof.get("visionSelection", {})
        target = extra.get("focus", {}).get("target")
        view = extra.get("view")
        require(
            type(target) is int
            and selection.get("target") == target
            and selection.get("status") == "selected"
            and isinstance(view, str)
            and selection.get("choice", {}).get("view") == view
            and extra.get("hash")
            and selection.get("candidates", {}).get(view, {}).get("hash")
            == extra["hash"],
            "补看与既有件号或图像不符",
        )


def overlap(a, b):
    return [round(min(a[i + 3], b[i + 3]) - max(a[i], b[i]), 6) for i in (0, 1)]


def supplement(reply, proof, boxes, allowed):
    leaf = reply["leaf"]
    direct = proof["contactPaths"]
    require(leaf in direct or leaf in allowed, "只能补测所列同室叶件")
    part = direct.index(leaf) + 1 if leaf in direct else None
    box = boxes[leaf]
    result = dict(
        leaf=leaf,
        part=part,
        boxM=box,
        overlapXYM=overlap(box, proof["boxM"]),
        gapZM=round(box[2] - proof["boxM"][5], 6),
        touching=leaf in proof["touch"],
        partPx={k: v["partPx"][part - 1] for k, v in proof["views"].items()}
        if part
        else {},
    )
    if "relookRef" in reply:
        refs = content_revision.relook_refs("base", dict(proof, paths=direct))
        ref = refs.get(reply["relookRef"])
        require(ref and ref["part"] == part, "补看引用已过期或不属于该件")
        result["relook"] = ref
    return result


def reconsider(
    run, task, base, point, proof, shots, scope, sites, front, baseline, boxes, log
):
    """E can request one measurement and decide once. No implicit placement."""
    check(base, point, proof, shots, scope, boxes)
    group = point.rpartition("/")[0]
    room = group.rpartition("/")[0]
    above = [
        p
        for p, box in boxes.items()
        if p.startswith(room + "/")
        and not p.startswith(group + "/")
        and box[2] >= boxes[point][5] - 1e-5
        and min(overlap(box, boxes[point])) > 0
    ]
    direct = proof["contactPaths"]
    source = dict(
        version=VERSION,
        support=point,
        assetHash=proof["assetHash"],
        cellsHash=proof["cellsHash"],
        imageHashes={k: v["hash"] for k, v in proof["views"].items()},
    )
    context = dict(
        **scope,
        source=source,
        baseline=baseline,
        direct=direct,
        aboveOther=above,
        sites=sites,
        relookRefs=content_revision.relook_refs("base", dict(proof, paths=direct)),
    )
    stamp = digest(canonical([proof, scope, sites, shots]))
    for step in (1, 2):
        reply = run.ask(
            "E",
            "propose",
            DECIDE + ("\n" + INSPECT if step == 1 else ""),
            deepcopy(context),
            task,
            retry=False,
        )
        log(run, task, "existing_choice", source=source, step=step, reply=reply)
        require(
            digest(canonical([proof, scope, sites, shots])) == stamp,
            "原稿观察、目标或空区已变",
        )
        check(base, point, proof, shots, scope, boxes)
        require(isinstance(reply, dict), "须明确选择沿用、补测、回选或上交")
        site = reply.get("site")
        if site == "inspect":
            require(step == 1, "仅可补测一次")
            names = "site leaf reason" + (" relookRef" if "relookRef" in reply else "")
            fields(reply, names)
            words(reply, names)
            context["measurement"] = supplement(reply, proof, boxes, above)
            log(
                run,
                task,
                "existing_measure",
                source=source,
                result=context["measurement"],
            )
            continue
        if site in ("existing", "refer"):
            fields(reply, "site reason")
            words(reply, "site reason")
            require(site != "refer", "既有实物交上级复核 · " + reply["reason"])
            return reply, None, context.get("measurement")
        fields(reply, "site evidence reason")
        words(reply, "site evidence reason")
        require(
            site in sites
            and portable.rects(boxes, point, front).get(site) == sites[site],
            "仅可回选原承载叶仍有效的原空区",
        )
        require(
            any(
                reply["evidence"] in proof["blind"][k] for k in ("observed", "unknown")
            ),
            "回选须引用本稿首次匿名观察",
        )
        return reply, sites[site], context.get("measurement")
