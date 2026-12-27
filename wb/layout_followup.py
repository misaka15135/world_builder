"""LayoutTrials-6. Recheck a selected first-floor layout, local ENU metres."""

from copy import deepcopy

from . import access, components, layout_metrics, layout_scope, use_routes
from . import layout_trials as trials
from .common import Invalid, canonical, digest, fields, require

NEXT = """你负责跟进已实建并核验的草稿。不要重议已接受的改动。按原话比较各组实测使用面、室内连通和实物清单，挑一个最影响使用的剩余问题。只交 {"next":"repair或review","group":"复制组路径","question":"具体未解决的动作和证据缺口"}。可对一处仍受阻的同类接触面选 repair，交给设计师基于此稿再试一次。也可选 review 将某组的核心物件、用途或通行疑点交回首层质量复核。可达不是用途验收，未达时不能宣称全室达标。"""


def log(run, task, stage, **data):
    run.log("layout_trial", version=trials.VERSION, task=task.id, stage=stage, **data)


def checkpoint(run, task, built, report, measured, protected=()):
    """Pin real leaf signatures and measured access, not an agent's claim."""
    c, asset = built[:2]
    groups = set(protected) | {report["target"]}
    if "changedGroup" in report:
        groups.add(report["changedGroup"])
    else:
        groups.update(report["paths"])
    state = dict(
        groups=sorted(groups),
        measurement=measured,
        assetHash=asset.id,
        room=report["target"].rpartition("/")[0],
        paths=report["paths"],
        cellsHash=report["cellsHash"],
    )
    log(run, task, "checkpoint", **state)
    return state


def protect(previous, old, new):
    """Prevent downstream work from undoing a verified station or connection."""
    c, asset = new[:2]
    require(c.size == old[0].size, "后续改案改变建筑尺寸")
    altered = components.difference(old[0], c)
    require(
        not any(p.rpartition("/")[0] in previous["groups"] for p in altered),
        "后续改案覆盖已保留实物",
    )
    before = previous["measurement"]
    measured = access.shared_state((c, asset), before["widthM"])
    lost = [
        p
        for p, v in before["neighbors"].items()
        if v and not measured["neighbors"].get(p)
    ]
    require(not lost, "后续改案失去已确认站位 " + str(lost[:3]))
    if "useRoutes" in before:
        room = next(
            (r for r in c.subdivision["level1"] if r["id"] == previous["room"]), None
        )
        require(room, "后续改案丢失核验房间")
        prior = before["useRoutes"]
        boxes = access.geometry(c, asset)
        pair = before.get("basePair")
        check = use_routes.examine(
            c,
            boxes,
            room,
            previous["paths"],
            prior["surface"],
            origin=pair["groups"][0] if pair else None,
        )
        use_routes.preserve(prior, check)
        measured["useRoutes"] = check
        if pair:
            measured.update(layout_metrics.recheck(c, boxes, check, before))
        if "scope" in before:
            measured.update(layout_scope.verify(c, asset, before, measured, boxes))
    return measured


def retain_review(run, task, state, built, proposed, review):
    if proposed[1].id == built[1].id:
        return proposed, review
    try:
        measured = protect(state, built, proposed)
    except Invalid as exc:
        run.check()
        log(
            run,
            task,
            "review_rollback",
            reason=str(exc)[:220],
            retained=state["assetHash"],
            rejected=proposed[1].id,
        )
        run.warnings.append("后续首层改案未保留 · " + str(exc)[:150])
        return built, None
    log(run, task, "review_verified", retained=proposed[1].id, measurement=measured)
    return proposed, review


def request(run, task, text, audit, c, state):
    routes = state["measurement"]["useRoutes"]
    records = {}
    for p, r in routes["routes"].items():
        records[p] = dict(
            status=r["status"],
            surface=r["surface"],
            standM=r.get("standingM"),
            firstHit=r.get("firstHit"),
            parts=sorted({c.cells[i][1] for i in c.index.members(p)})[:40],
        )
    context = dict(
        intent=text,
        activity=audit["focus"]["activity"],
        protected=state["groups"],
        groups=records,
        connected=routes["components"],
        coreAndActivity="未验收",
    )
    answer = run.ask("D", "propose", NEXT, context)
    log(
        run,
        task,
        "followup",
        baseHash=state["cellsHash"],
        request=answer,
        groups=records,
    )
    fields(answer, "next group question")
    trials.words(answer, "next group question")
    require(
        answer["next"] in ("repair", "review") and answer["group"] in records,
        "选择一项同组复核",
    )
    return answer


def review_question(state, path, question):
    route = state["measurement"]["useRoutes"]["routes"][path]
    return dict(
        group=path,
        question=question,
        scope="设计复核建议，不是用户新增要求。站位不能证明核心实物或用途。",
        measured=dict(
            assetHash=state["assetHash"],
            surface=route["surface"],
            status=route["status"],
            standM=route.get("standingM"),
            coreAndActivity="未验收",
        ),
    )


def follow(
    run, task, text, detail, built, report, state, audit, compile_rooms, realize
):
    """One further request at most. Failure never rewinds the previous accepted build."""
    retained = (built, report, state)
    if "focus" not in audit or "useRoutes" not in state["measurement"]:
        return retained
    c = built[0]

    def record(stage, **data):
        log(run, task, stage, step=2, **data)

    try:
        choice = request(run, task, text, audit, c, state)
        path = choice["group"]
        audit["handoff"] = review_question(state, path, choice["question"])
        audit["handoff"]["owner"] = task.id
        if choice["next"] == "review":
            return retained
        require(
            state["measurement"]["useRoutes"]["routes"][path]["status"] == "blocked",
            "下一项尚无确证阻断",
        )
        require(path not in state["groups"], "不得重试已保留目标")
        index = next(
            i for i, r in enumerate(c.subdivision["level1"]) if r["id"] == audit["room"]
        )
        room = c.subdivision["level1"][index]
        focus = dict(
            audit["focus"],
            mode="repair",
            index=audit["paths"].index(path) + 1,
            question=choice["question"],
        )
        initial, frames = trials.measure(c, room, focus)
        require(initial["cellsHash"] == state["cellsHash"], "续试与已核实稿不一致")
        record("base", baseHash=initial["cellsHash"], report=initial, focus=focus)
        if hasattr(run, "capture"):
            run.capture(
                f"layout-{task.id}-{initial['cellsHash'][:8]}-follow-base", frames
            )
        screen = use_routes.survey(c, access.geometry(c, built[1]))
        design = dict(
            intent=text,
            confirmedDetail=detail,
            focus=focus,
            screen=screen["groups"],
            protected=state["groups"],
            baseline=trials.evidence(initial),
            **trials.brief(room, focus["kit"]),
        )
        selected = trials.repair(
            run,
            task,
            deepcopy(c.subdivision),
            index,
            c,
            compile_rooms,
            initial,
            frames,
            design,
            record,
            protected=state["groups"],
        )
        if not selected:
            record("kept", cellsHash=state["cellsHash"], reason="未采纳第二处改动")
            return retained
        branch, chosen = selected
        candidate = compile_rooms(branch)
        require(
            digest(canonical(candidate.cells)) == chosen["cellsHash"],
            "续试与正式构件不一致",
        )
        actual = (candidate, *realize(candidate))
        require(actual[3]["triangles"] <= 2400000, "续试超出单实例预算")
        measured = trials.verify(run, task, chosen, candidate, actual[1])
        protect(state, built, actual)
        updated = checkpoint(run, task, actual, chosen, measured, state["groups"])
        audit["handoff"] = review_question(
            updated, path, "已复测站位。仍需核查核心实物和活动。"
        )
        audit["handoff"]["owner"] = task.id
        return actual, chosen, updated
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        record("kept", cellsHash=state["cellsHash"], reason=str(exc)[:200])
        run.warnings.append("下一项复核未完成，保留已核实稿 · " + str(exc)[:140])
        return retained
