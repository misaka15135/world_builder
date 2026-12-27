"""FacadeReview-1. Advisory-only post-build review by the active building E."""

from copy import deepcopy

from . import facade_entry, facade_surface
from . import facade_visibility as visibility
from .common import Invalid, canonical, digest, fields, number, require

VERSION = "FacadeReview-1"
MAX_SENTENCE = 240
FRAMING = """ 对照原三视。framing 来自遮挡前的目标叶件，partial 有顶点在取景范围内、也有顶点在外，outside 整件越过同一裁剪面，uncertain 不能确定是否入画。旧记录缺此项时出画待核。projectedPx 只计画内投影，alignedPx 只计其中与所选洞口重合的部分，blockers 仅解释重合区内实际遮挡。出画、偏离洞口和遮挡可并存。单稿位置不能证明发生过位移，邻窗可见不能证明必须挪动目标。"""
SELECT = """你是本栋建筑责任 E。核对原话、初案选择与已绑定的首层实物组和开口范围。尚未看到透视测量。基础立面已成立也可选一项要透过指定门窗看见或遮挡的实物，验证使用区与视线是否对应，无需试建窗翼。主动保留且不验证交 {"keep":"结合现有开间与使用区说明不试的依据和局限"}，找不到合理实物目标交 {"omit":"缺少什么"}。
若要补看进入建筑时的实物使用面，在所选目标回执中加 supplement={"leaf":"从该组 leaves 复制一个相对路径","turn":"none、west 或 east"}，在 reason 说明所选部位和视向。保留原三视，在完工稿补看门外 threshold、进门正视 passage，可再选一次向西或向东侧看。不得借同名物件替代缺失目标。
交 {"target":"从 groups 复制完整路径","opening":"从 openings 选一个键","intent":"show 或 shield","quote":"用户明确要求展示或保护隐私的连续原话，未明确则空串","reason":"说明用途、依据与额外假设","angleDeg":斜看角,"widthM":抽查宽度}。show 关注展示，shield 关注遮挡。目的由你选择，不能据用途标签强加隐私要求。局部 ENU 米，−Y 临街，斜看从南偏东为正、偏西为负，绝对值20至60度。另测正街和门前。门前方形通行抽样宽度选0.6、0.75、0.9米之一。"""
READ = """只据实际目标比较，不曾直接看图。base 是同一完整网格隐藏新增窗翼，proposal 是保留窗翼。没有 proposal 只能汇报现状。三视图都锁定同一目标。projectedPx 是目标单独投影，alignedPx 是其中落入指定洞口投影的像素。throughPx 是穿过指定门窗可见的目标像素，elsewherePx 是同镜头其他位置仍可见的目标。blockers 只列选定洞口方向的主要遮挡。零可能在画外或偏离开口。像素不能证明辨认用途或隐私安全。entry 只核查门前至首层楼板起点的方形净空，不代表已到达物件。没有场地或群众遮挡测量。
若 evidence.supplement 存在，必须加 supplementPx 数组，按 supplement.order 逐视角抄 [leafPx,upperPx]。leafPx 为所选叶件可见量，upperPx 仅是最高水平面可见量，找不到水平面则 null。只算完工稿。侧看不替代进门正视，上表面不证明其上物件可辨。finding 说明保留、待核或回交理由。
throughParts、elsewhereParts 分别列以上两区可见最多的五个叶件路径及像素，结合实物区分使用面和支撑，只看见桌腿不能证明台面活动可见。otherOpenings 列同一目标在其他门窗中可唯一归属的像素及叶件，unassignedPx 不可归因。门前仍在室外。不要把室内要求改成临街展示要求。
若判断依据涉及具体实物或阻挡件，可附 citations 数组，每条为 {"view":"视角","case":"base 或 proposal","source":"throughParts、blockers 或 otherOpenings 中具体洞口名","path":"实测完整路径","px":该路径像素}。可跨视角举证。blockers 像素按遮挡件统计，不能推定挡住的是哪一片目标叶。仅斜看时从邻窗看到目标不证明使用区错位，须对照正街和门前。
若发现使用区可能对错了洞口且有必要让布局 D 复核，可在 revisit 时另加 refer={"opening":"其他洞口名","visiblePx":所引视角最终稿该洞口的目标像素,"question":"对布局的具体疑问和依据"}。最终稿是 order 末项。勿据此直接要求移动。没有其他洞口实证、仅涉及单件内容缺失或不必交接时不要加 refer。
交 {"view":"street、oblique 或 entrance","throughPx":[按 order 抄该视角各稿 throughPx],"elsewherePx":[同顺序 elsewherePx],"finding":"1 至 240 字，结合自选展示或隐私意图、可见叶件、其他视角和通行的观察及局限","advice":"retain、revisit 或 uncertain"}。retain 建议保留，revisit 建议重审，uncertain 证据不足。没有可对照目标不要声称窗翼有效。建议不等于验收或写入。"""


SHORTEN = """原复核意见仅 finding 超长。只压缩原说明至 1 至 240 字，保留原结论、测量依据和局限。不得改视角、读数、提议或交接，不得把可见等同于可辨。仅有一次机会。
只交 {"finding":"精简后的原说明"}，不重交其他字段。无法保持原意可交 {"decline":"原因"}。"""


def sentence(value):
    require(
        isinstance(value, str) and 1 <= len(value.strip()) <= MAX_SENTENCE,
        "说明应为1至240字",
    )


def select(row, text, groups, holes):
    if set(row) in ({"keep"}, {"omit"}):
        sentence(next(iter(row.values())))
        return row
    fields(
        row,
        "target opening intent quote reason angleDeg widthM"
        + (" supplement" if "supplement" in row else ""),
    )
    require(
        isinstance(row["target"], str)
        and row["target"] in groups
        and isinstance(row["opening"], str)
        and row["opening"] in holes,
        "仅选已绑定首层实物组与沿街洞口",
    )
    sentence(row["reason"])
    if "supplement" in row:
        extra = row["supplement"]
        fields(extra, "leaf turn")
        require(
            isinstance(extra["leaf"], str)
            and extra["leaf"] in groups[row["target"]].get("leaves", ())
            and extra["turn"] in ("none", "west", "east"),
            "补看须使用该组现有叶件，转头方向限 none、west 或 east",
        )
    quote = row["quote"]
    require(
        isinstance(quote, str)
        and (quote == "" or (quote.strip() and len(quote) <= 180 and quote in text)),
        "quote 仅填用户连续原话，推断请留空",
    )
    require(
        row["intent"] in ("show", "shield")
        and number(row["angleDeg"], -60, 60)
        and abs(row["angleDeg"]) >= 20
        and row["widthM"] in (0.6, 0.75, 0.9),
        "核对展示或隐私意图、斜看角和抽查宽度",
    )
    return row


def check_citations(rows, facts, order):
    """Bind optional E citations to measured parts in the cited pose and case."""
    require(isinstance(rows, list) and rows, "请引用具体实物或省略 citations")
    for item in rows:
        fields(item, "view case source path px")
        view, case, source = item["view"], item["case"], item["source"]
        require(
            isinstance(view, str)
            and view in facts["views"]
            and case in order
            and isinstance(source, str),
            "实物引证须选已测视角和稿件",
        )
        frame = facts["views"][view][case]
        if source in ("throughParts", "blockers"):
            pairs = frame[source]
        else:
            pairs = frame["otherOpenings"].get(source, {}).get("parts", [])
        require(
            type(item["px"]) is int
            and item["px"] > 0
            and any(
                path == item["path"] and value == item["px"] for path, value in pairs
            ),
            "路径与像素须来自同一视角、稿件和洞口下的实测目标叶件或阻挡件",
        )


def _check_evidence(row, facts, order, groups, text):
    require(isinstance(row, dict), "复核须为对象")
    fields(
        row,
        "view throughPx elsewherePx finding advice"
        + (" refer" if "refer" in row else "")
        + (" citations" if "citations" in row else "")
        + (" supplementPx" if "supplement" in facts else "")
        + (" supportPx" if "support" in facts else ""),
    )
    require(
        isinstance(row["view"], str)
        and row["view"] in facts["views"]
        and row["advice"] in ("retain", "revisit", "uncertain"),
        "视角或复核建议无效",
    )
    view = facts["views"][row["view"]]
    for key in ("throughPx", "elsewherePx"):
        require(
            isinstance(row[key], list)
            and all(type(v) is int for v in row[key])
            and row[key] == [view[name][key] for name in order],
            "须按 order 引用同一目标、洞口与机位的观测值",
        )
    if "citations" in row:
        check_citations(row["citations"], facts, order)
    for kind in ("supplement", "support"):
        if kind not in facts:
            continue
        extra = facts[kind]
        keys = (
            ("leafPx", "upperPx")
            if kind == "supplement"
            else ("leafPx", "upperPx", "throughLeafPx")
        )
        expected = [[extra["views"][key][k] for k in keys] for key in extra["order"]]
        require(
            canonical(row[kind + "Px"]) == canonical(expected),
            kind + " 须按原顺序引用对应叶件的实测值",
        )
    if "refer" in row:
        ref = row["refer"]
        if isinstance(ref, dict) and "owner" in ref:
            require(row["advice"] == "revisit", "只在需要复核时回交入口问题")
            if ref["owner"] == "content":
                fields(ref, "owner quote question preserve test")
                quote = ref["quote"]
                require(
                    isinstance(quote, str)
                    and quote.strip()
                    and len(quote) <= 180
                    and quote in text
                    and (
                        "support" not in facts
                        or quote == facts["support"]["request"]["quote"]
                    ),
                    "内容转交须引用对应承载要求的连续原话",
                )
            else:
                facade_entry.check(ref, facts, order, groups)
            for key in ("question", "preserve", "test"):
                sentence(ref[key])
            return
        fields(ref, "opening visiblePx question")
        sentence(ref["question"])
        others = view[order[-1]]["otherOpenings"]
        require(
            row["advice"] == "revisit"
            and isinstance(ref["opening"], str)
            and ref["opening"] in others
            and type(ref["visiblePx"]) is int
            and ref["visiblePx"] == others[ref["opening"]]["visiblePx"] > 0,
            "仅可引用同视角最终稿另一洞口的实测目标像素回交布局",
        )


def assess(row, facts, order, groups=(), *, text=""):
    _check_evidence(row, facts, order, groups, text)
    sentence(row["finding"])
    return row


def _read(run, task, guide, context, groups, record, identity, current):
    """A verdict is not a fresh design. Only a length error can reopen its prose."""
    from .composition.recovery import recoverable

    facts, order = context["evidence"], context["order"]
    frozen = identity()
    checkpoint = run.checkpoint
    key = (
        checkpoint.identity("E", "propose", guide, context, task)
        if checkpoint
        else None
    )
    saved = checkpoint.take(key) if checkpoint else None
    reply = None
    audit = {}
    try:
        run.check()
        reply = (
            deepcopy(saved)
            if saved is not None
            else deepcopy(
                run.ask("E", "propose", guide, deepcopy(context), task, retry=False)
            )
        )
        if isinstance(reply, dict) and set(reply) == {"inspect"}:
            require("candidates" in context and "support" not in facts, "仅可补查一次")
            option = reply["inspect"]
            facade_surface.check(
                option, context["candidates"], context["intent"], facts
            )
            sentence(option["reason"])
            require(current() and identity() == frozen, "补查前原稿、实测或责任域变化")
            return reply
        _check_evidence(reply, facts, order, groups, context["intent"])
        if "support" in facts or reply.get("refer", {}).get("owner") == "content":
            require(
                current() and identity() == frozen,
                "核对承载面期间原稿、实测或责任域变化",
            )
        finding = reply["finding"]
        if isinstance(finding, str) and len(finding.strip()) > MAX_SENTENCE:
            original = reply
            audit = dict(reviewHash=frozen, originalHash=digest(canonical(original)))
            record(
                "rejected",
                reason="finding 超过240字",
                length=len(finding.strip()),
                reply=original,
                **audit,
            )
            reply = None
            require(
                current() and identity() == frozen, "说明修订前原稿、实测或责任域变化"
            )
            with run.lock:
                require(
                    not any(
                        event.get("event") == "facade_review"
                        and event.get("stage") == "finding_requested"
                        and event.get("reviewHash") == frozen
                        for event in run.events
                    ),
                    "该复核已请求过一次说明修订",
                )
                require(run.repairs < run.retry_limit, "说明修订额度已用完")
                run.repairs += 1
                record("finding_requested", **audit)
            correction = dict(context, original=original, **audit)
            reply = run.ask(
                "E", "propose", SHORTEN, deepcopy(correction), task, retry=False
            )
            require(
                current() and identity() == frozen, "说明修订期间原稿、实测或责任域变化"
            )
            if isinstance(reply, dict) and set(reply) == {"decline"}:
                sentence(reply["decline"])
                record("finding_declined", reply=reply, **audit)
                return None
            require(reply != original, "原样重交，结束复核")
            fields(reply, "finding")
            revised = reply["finding"]
            require(
                isinstance(revised, str) and revised.strip() != finding.strip(),
                "说明未改，结束复核",
            )
            answer = assess(
                dict(original, finding=revised),
                facts,
                order,
                groups,
                text=context["intent"],
            )
            record("finding_revised", reply=answer, **audit)
            return answer
        sentence(finding)
        if saved is not None:
            run.log("resume_proposal", role="E", action="propose", task=task.id)
        elif checkpoint:
            checkpoint.save(key, reply)
        return reply
    except Invalid as exc:
        run.check()
        if not recoverable(exc):
            raise
        record("rejected", reason=str(exc)[:180], reply=reply, **audit)
        return None


LAYOUT = """你是布局责任 D。根据用户原话和建筑 E 的疑问复核同一实物与门窗的视线关系。几何观测不证明用途可辨，门前在建筑外。区分视角偏差、使用区错位和证据不足。只交 {"action":"recheck、retain 或 uncertain","reason":"结合目标、视角及用户要求说明理由"}。仅给复核意见，不执行移门、移物、改用途或其他写入。"""


def layout_reply(row):
    fields(row, "action reason")
    sentence(row["reason"])
    require(row["action"] in ("recheck", "retain", "uncertain"), "只可反馈布局复核意见")
    return row


def review(
    run,
    propose,
    task,
    text,
    built,
    *,
    complete=False,
    owner=None,
    authorized=True,
    decision=None,
    allow_layout=False,
    related=None,
):
    """Call after components.attach, before the building E delivers. Never write geometry."""
    run.check()
    if owner is None and len(task.scope) == 1:
        owner = next(iter(task.scope))
    source = dict(
        version=VERSION, task=task.id, owner=owner, frame="building ENU m, HFOV deg"
    )

    def permitted():
        return (
            authorized is True
            and run.tasks.get(task.id) is task
            and task.state == "active"
            and owner in task.scope - task.delegated
        )

    def record(stage, **data):
        row = deepcopy(dict(source, stage=stage, **data))
        run.log("facade_review", **row)
        return row

    if not permitted():
        return record("outOfScope", reason="未授权或建筑已不在当前 E 责任域")
    if decision is not None:
        if (
            decision.get("version") != "FacadeDecision-1"
            or decision.get("owner") != owner
            or decision.get("parent") != task.id
        ):
            return record("outOfScope", reason="初案回执与建筑责任域不符")
        source.update(decision=decision)
        if decision["status"] != "pending" and decision["status"] != "requested":
            return record(decision["status"], reason=decision.get("reason", ""))
    if complete is not True or not built or len(built) < 3 or built[1] is None:
        return record("pending", reason="等待室内完成及实物网格")
    c, asset = built[:2]
    source.update(assetHash=asset.id, cellsHash=digest(canonical(c.cells)))
    if decision and decision["frontageHash"] != digest(canonical(c.frontage)):
        return record("pending", reason="初案与完工立面不同，请重新核对")
    if c.sheltered or not (
        c.frontage or (getattr(c, "arrival", None) or {}).get("version") == "Arrival-1"
    ):
        return record(
            "unavailable", reason="缺少可绑定的独立 Frontage-1 或 Arrival-1 入口"
        )
    if not c.subdivision.get("level1") or not asset.mesh.get("components"):
        return record("pending", reason="缺少首层分室或网格绑定")

    def ask(guide, context, check):
        def fallback(exc):
            record("rejected", reason=str(exc)[:180])
            return None

        return propose(
            run,
            "E",
            "propose",
            guide,
            dict(context, assetHash=asset.id),
            check,
            task,
            alternative=fallback,
        )

    try:
        inventory = visibility.survey(built)
        groups, holes, boxes = inventory
        if not groups:
            return record("pending", reason="没有可绑定的室内实物组")
        choices = {
            key: dict(
                group,
                leaves=[
                    path[len(key) + 1 :] for path in boxes if path.startswith(key + "/")
                ],
            )
            for key, group in groups.items()
        }
        ctx = dict(
            intent=text,
            groups=choices,
            openings=holes,
            screen=c.frontage.get("screen"),
            decision=decision,
        )
        request = ask(SELECT, ctx, lambda r: select(r, text, choices, holes))
        if not request:
            return record("pending", reason="未取得有效目标")
        if "omit" in request:
            return record("omitted", reason=request["omit"])
        if "keep" in request:
            return record("kept", reason=request["keep"], basis="boundInventory")
        art_source = facade_entry.identity(built) if "supplement" in request else None
        record("selected", selection=request)
        run.check()
        facts, images = visibility.measure(built, request, inventory)
    except Invalid as exc:
        from .composition.recovery import recoverable

        run.check()
        if not recoverable(exc):
            raise
        return record("pending", reason=str(exc)[:180])

    for case, frames in images.items():
        if hasattr(run, "capture"):
            run.capture(f"facade-review-{task.id}-{asset.id[:8]}-{case}", frames)
    order = list(images)
    result = dict(
        selection=request,
        order=order,
        comparison="paired" if len(order) > 1 else "baselineOnly",
        evidence=facts,
    )
    observed = record("observed", **result)
    if not permitted():
        return dict(record("outOfScope", reason="建筑责任域已变"), **result)

    def current():
        return (
            source["assetHash"] == asset.id == digest(canonical(asset.mesh))
            and source["cellsHash"] == digest(canonical(c.cells))
            and (art_source is None or art_source == facade_entry.identity(built))
        )

    context = dict(
        intent=text,
        assetHash=asset.id,
        cellsHash=source["cellsHash"],
        layoutAuthorized=allow_layout is True,
        candidates=choices,
        **result,
    )

    def identity():
        keys = ("p", "size", "frontage", "subdivision", "arrival", "overrides")
        design = {name: getattr(c, name, None) for name in keys}
        paths = getattr(getattr(c, "index", None), "paths", None)
        authority = [run.id, run.base, run.approved_changes, task.brief()]
        return digest(canonical([authority, source, context, design, paths, built[2]]))

    def read(option):
        guide = READ + FRAMING + (facade_entry.GUIDE if art_source else "")
        return _read(
            run,
            task,
            guide + facade_surface.CONTENT + option,
            context,
            groups,
            record,
            identity,
            lambda: permitted() and current(),
        )

    answer = read(facade_surface.INSPECT)
    if answer and "inspect" in answer:
        option = answer["inspect"]
        before = identity()
        record("support_requested", request=option)
        try:
            run.check()
            support, frames = facade_surface.inspect(built, option, facts, order[-1])
            run.check()
            require(
                permitted() and current() and identity() == before,
                "补查期间原稿、实测或责任域变化",
            )
        except Invalid as exc:
            from .composition.recovery import recoverable

            run.check()
            if not recoverable(exc):
                raise
            return dict(record("pending", reason=str(exc)[:180]), **result)
        if hasattr(run, "capture"):
            run.capture(f"facade-review-{task.id}-{asset.id[:8]}-support", frames)
        record("support_observed", support=support)
        context.pop("candidates")
        result["evidence"] = context["evidence"] = dict(facts, support=support)
        observed = dict(observed, evidence=deepcopy(result["evidence"]))
        answer = read(facade_surface.REPORT)
    if not answer:
        return dict(record("unreviewed"), **{k: observed[k] for k in result})
    if "refer" in answer:
        entry = answer["refer"].get("owner")
        data = {}
        if entry:
            if not permitted():
                return dict(record("outOfScope", reason="建筑责任域已变"), **result)
            if not current():
                return dict(
                    record("pending", reason="源稿变化，入口问题须重测"), **result
                )
            issue = facade_entry.offer(
                run,
                task,
                source,
                art_source,
                text,
                result,
                answer,
                related,
                c.subdivision["level1"],
            )
            if entry != "layout" or issue["status"] == "linked":
                return dict(record("advisory", reply=answer, handoff=issue), **result)
            data["handoff"] = issue
        if allow_layout is not True or not permitted():
            handoff = dict(stage="outOfScope", reason="未授权回交布局")
        elif not entry and not current():
            handoff = dict(stage="pending", reason="实物已变化，请重测")
        else:
            context = dict(intent=text, source=source, review=answer, **result)
            if entry:
                context["responsibility"] = {
                    key: issue[key]
                    for key in ("returnTo", "entryReserved", "reviewOnly", "issueId")
                }
            reply = propose(
                run,
                "D",
                "propose",
                LAYOUT + FRAMING,
                context,
                layout_reply,
                alternative=lambda exc: None,
            )
            if entry and (not permitted() or not current()):
                return dict(
                    record("pending", reason="交接期间源稿或责任域变化，须重核"),
                    **result,
                )
            handoff = (
                dict(stage="answered", reply=reply)
                if reply
                else dict(stage="unreviewed")
            )
        return dict(record("advisory", reply=answer, layout=handoff, **data), **result)
    return dict(record("advisory", reply=answer), **result)
