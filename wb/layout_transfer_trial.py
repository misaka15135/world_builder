"""LayoutTransferTrial-1. One authorized local trial, retained WIR-C2 meshes, ENU m."""

from copy import deepcopy

from . import (
    components,
    floor_review,
    interior_design,
    layout_followup,
    layout_transfer,
)
from . import layout_trials as trials
from .common import Invalid, canonical, fields, require

VERSION = "LayoutTransferTrial-1"
SELECT = """你负责跨室通行。对照原话和当稿两端。只交 {"choice":"base 或 refer 或 writable 中一个完整组路径","owner":"仅 refer 时填 owners 中的责任任务 id，否则空串","reason":"实测阻挡、动作目的、风险或保留与转交依据"}。只选一组交 E 试改。无已证实阻挡时不得挪组。端点名、方向顺序和宽度固定。已通行仍可能缺少实物、携带或交还证据，可保留或向相关负责人请求复核。"""
DECIDE = """对照同一对面、同宽实测、作业站位和邻组代价，交 {"choice":"base 或 B 或 refer","owner":"仅 refer 填 owners 中的责任任务 id，否则空串","reason":"相对原稿的收益、代价、未验项和选择依据"}。B 仅为一处局改。常规作业站位与交接宽度分列。不得更换验收目标、用通行代替物件和交接验收。"""


def _allowed(group, writable, protected):
    return group in writable and not any(
        components.within(group, path) or components.within(path, group)
        for path in protected
    )


def _tools(c, before, writable, protected):
    """Restrict existing repair tools to the failed leg or its physical blockers."""
    if before["walkingVerified"]:
        return {}
    options = {}
    for leg in before.get("ends", []):
        if leg["status"] != "blocked":
            continue
        room = next(r for r in c.subdivision["level1"] if r["id"] == leg["room"])
        group, _, leaf = leg["surface"].rpartition("/")
        kit = c.index.nodes[group]["kind"]
        suffix = group.rpartition("/")[2].removeprefix(kit)
        if not suffix.isdigit() or kit not in interior_design.SIZES:
            continue
        initial = dict(
            target=group, route=leg, symmetricHalfTurns=trials.symmetric_turns(c, room)
        )
        for key, tool in trials.local_tools(room, initial).items():
            path = tool["group"]
            if _allowed(path, writable, protected) and path not in trials.fixed_content(
                room
            ):
                focus = dict(kit=kit, index=int(suffix), surface=leaf)
                options.setdefault(
                    path, dict(room=room, focus=focus, leg=leg, tools={})
                )["tools"][key] = tool
    return options


def _decide(run, guide, ctx, accepted):
    answer = run.ask("D", "propose", guide, deepcopy(ctx))
    fields(answer, "choice owner reason")
    trials.words(answer, "choice reason")
    if answer["choice"] == "refer":
        require(
            answer["owner"] and answer["owner"] in ctx["owners"].values(),
            "请选择有效责任任务",
        )
    else:
        require(
            answer["choice"] in accepted and answer["owner"] == "", "未选择当稿可用项"
        )
    return answer


def _trial(
    run,
    task,
    text,
    built,
    before,
    option,
    decision,
    study,
    realize,
    guard,
    log,
    protected,
):
    c = built[0]
    room, focus = option["room"], option["focus"]
    original, frames = trials.measure(c, room, focus)
    baseline = trials.verify(run, task, original, *built[:2])
    reply = run.ask(
        "E",
        "delegate",
        trials.REPAIR,
        dict(
            intent=text,
            transfer=deepcopy(before),
            stationWidthM=original["widthM"],
            checks=trials.anonymous(original),
            obstruction=deepcopy(option["leg"]),
            tools=deepcopy(option["tools"]),
            selection=deepcopy(decision),
        ),
        task,
    )
    fields(reply, "pick idea")
    trials.words(reply, "pick idea")
    log("proposal", reply=reply, tools=option["tools"])
    require(reply["pick"] in option["tools"], "未取得选定组的可执行动作")
    tool = option["tools"][reply["pick"]]
    branch = deepcopy(c.subdivision)
    changed = next(r for r in branch["level1"] if r["id"] == room["id"])
    moves, delta = trials.single_move(room, changed, tool)
    log("apply", group=tool["group"], moves=moves)
    expected = canonical(branch)
    candidate = realize(branch)
    other, asset = candidate[:2]
    require(canonical(other.subdivision) == expected, "实建稿偏离所选试排")
    floor_review.check_trial(built, candidate, study)
    report, images = trials.measure(other, changed, focus)
    trials.preserve_local(c, other, original, report, tool)
    trials.verify(run, task, report, other, asset)
    retained = layout_followup.protect(
        dict(
            groups=protected,
            measurement=baseline,
            room=room["id"],
            paths=original["paths"],
        ),
        built,
        candidate,
    )
    require(guard(built, candidate) is True, "原有交付或约束复核未通过")
    # Only the source changes. The agent cannot submit substitute endpoints or a new width.
    request = dict(before["request"], sourceRef=layout_transfer.source(text, candidate))
    after = layout_transfer.measure(text, candidate, request)
    log(
        "comparison",
        before=before,
        after=after,
        change=delta,
        stationWidthM=baseline["widthM"],
        neighbors={"base": baseline["neighbors"], "B": retained["neighbors"]},
        leafPx={"base": original["views"]["leafPx"], "B": report["views"]["leafPx"]},
    )
    require(after["walkingVerified"], "原交接宽度下未修通指定两面")
    require(report["views"]["leafPx"]["use"] > 0, "作业站位看不见指定面")
    reviews = {}
    for key, data, shots in (("base", original, frames), ("B", report, images)):
        opinion = trials.view_report(run, data, shots, tool["group"])
        changes = [] if key == "base" else [dict(group=tool["group"], **delta[0])]
        reviews[key] = trials.reviewed(log, key, data, opinion, changes)
        reviews[key]["leafPx"] = data["views"]["leafPx"]
    require(reviews["B"]["stationConfirmed"], "Q 未确认改稿作业站位")
    return candidate, after, reviews


def rehearse(
    run, task, text, built, *, study, writable, protected, owners, realize, guard
):
    """Replace one inspect call when the caller owns the floor and can rebuild it."""
    before = layout_transfer.inspect(run, task, text, built)
    if not before or "request" not in before:
        return built, before

    def log(stage, **data):
        run.log(
            "layout_transfer_trial",
            version=VERSION,
            task=task.id,
            stage=stage,
            baseAsset=built[1].id,
            **data,
        )

    def retain(answer):
        if answer["choice"] == "refer":
            return built, dict(
                before,
                handoff=dict(
                    status="requested", owner=answer["owner"], question=answer["reason"]
                ),
            )
        return built, before

    try:
        options = _tools(built[0], before, writable, protected)
        ctx = dict(intent=text, owners=owners, base=before, writable=sorted(options))
        decision = _decide(run, SELECT, ctx, {"base", *options})
        log("selection", writable=ctx["writable"], decision=decision)
        group = decision["choice"]
        if group not in options:
            return retain(decision)

        def check_source():
            require(_allowed(group, writable, protected), "所选组已不可写")
            require(
                layout_transfer.source(text, built) == before["request"]["sourceRef"],
                "原稿已变",
            )

        def checked_build(branch):
            check_source()
            return realize(branch)

        check_source()
        candidate, after, reviews = _trial(
            run,
            task,
            text,
            built,
            before,
            options[group],
            decision,
            study,
            checked_build,
            guard,
            log,
            protected,
        )
        answer = _decide(
            run, DECIDE, dict(**ctx, B=after, stations=reviews), {"base", "B"}
        )
        if answer["choice"] != "B":
            log("decision", decision=answer, group=group, retained=built[1].id)
            return retain(answer)
        check_source()
        require(
            layout_transfer.source(text, candidate) == after["request"]["sourceRef"],
            "决策依据已过期",
        )
        log("decision", decision=answer, group=group, retained=candidate[1].id)
        return candidate, after
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        log("declined", reason=str(exc)[:200])
        return built, before
