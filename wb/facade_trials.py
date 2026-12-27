"""FacadeTrials-1. E requests, compares and revises window screens on a frozen shell."""

from copy import deepcopy

from . import components, facade_screen, facade_views
from .common import Invalid, canonical, digest, fields, require
from .component_edit import preflight

VERSION = "FacadeTrials-1"
PLAN = """你是本栋临街面责任 E。对照用途、体量、街面活动、开间、门窗、屋顶和用户限制，自选一个窗外结构问题。
不宜改就只交 {"keep":"原因"}。试建则交 {"quote":"intent 中连续原话","assumption":"额外假设","problem":"结合上述约束的目标","focus":焦点窗号,"angleDeg":斜看角,"A":{"reason":"策略","groups":[]},"B":{"reason":"另一策略","groups":[]}}。每段文字1到180字。
首层南面，局部 ENU 米。window1 起从西到东跳过门编号，focus 填整数。斜看从南偏东为正、偏西为负，绝对值20至60度，同时观察正街与门前。
"""
TOOL = """每案 groups 非空。每组 {"windows":[窗号],"axis":"方向","at":[中心比例],"thickM":厚度,"outM":出挑}。每窗至多一组。vertical 落在窗台上接窗头，比例按从西至东的窗宽计算。horizontal 接两边柱，比例按从下至上的净窗高计算。at 为1至6个递增数，范围0.04至0.96，与框和相邻板净距至少0.025米。厚0.035至0.14米，向外挑0.06至0.25米（窗上有篷时最多0.19米，home 仅门有篷），向内固定0.16米。避让既有开洞射线（竖翼避开横向0.27、0.73，横板避开原窗高约0.39处）。两案在选窗、方向或分格数上必须有差异。原有门窗、外廓、材质和用途锁定。"""
REVIEW = """对照原话、假设和同壳体实测复决。没有直接看图。views 中 street 为正街、oblique 为自选斜看、entrance 为门前。clearPx 是墙内缘各洞口投影未遮挡像素，screenPx 是新增构件可见像素。仅对同机位比较，零可能在画外。门口投影不证明人能辨认，包围盒不模拟照度、室内动线或街道环境。
交 {"view":"选一个能看到焦点窗的观测位","clearPx":[按 order 顺序逐稿抄该机位焦点窗的未遮挡像素],"reason":"根据三机位说明入口、窗遮挡的取舍与不确定性","choice":"决定"}。choice 仅用 order 中的稿名，base 保留原稿。不因有改动就采纳。"""
REVISE = """也可 choice 填 revise 同时加 from（A或B）及 groups（针对观察问题修订后的完整窗翼参数），说明改哪处和原因。只有一次返工机会，返工后会同机位复测再选。"""


def wording(value):
    require(
        isinstance(value, str) and 1 <= len(value.strip()) <= 180, "说明须为1至180字"
    )


def study(run, propose, task, text, item, plan, front):
    """Keep the original result until E selects an observed, checked replacement."""
    from .composition.recovery import recoverable

    source = deepcopy(dict(plan=plan, sizeM=item["size"], streetFront=front))
    source_hash = digest(canonical(source))

    def log(stage, **data):
        run.log(
            "facade_trial",
            version=VERSION,
            task=task.id,
            stage=stage,
            sourceHash=source_hash,
            **data,
        )

    def ask(guide, ctx, check):
        def fallback(exc):
            log("rejected", reason=str(exc)[:240])
            return None

        return propose(
            run, "E", "propose", guide, ctx, check, task, alternative=fallback
        )

    def build(groups):
        screen = dict(version=facade_screen.VERSION, groups=groups)
        trial = dict(front, screen=screen)
        c = components.restore(dict(source, streetFront=trial))
        preflight(c)
        added = facade_screen.report(c)
        require(
            added["paths"]
            and set(components.difference(base, c)) == set(added["paths"]),
            "试建须只新增指定窗翼",
        )
        return c

    def proposals(row):
        if set(row) == {"keep"}:
            wording(row["keep"])
            return row, {}
        fields(row, "quote assumption problem focus angleDeg A B")
        for key in ("quote", "assumption", "problem"):
            wording(row[key])
        require(row["quote"] in text, "quote 必须取自 intent 的连续原话")
        facade_views.cameras(base, row["focus"], row["angleDeg"])
        drafts = {}
        for key in ("A", "B"):
            fields(row[key], "reason groups")
            wording(row[key]["reason"])
            drafts[key] = build(row[key]["groups"])
        require(
            facade_screen.report(drafts["A"])["paths"]
            != facade_screen.report(drafts["B"])["paths"],
            "两案须改变选窗、方向或分格数，微调尺寸不算第二案",
        )
        return row, drafts

    try:
        base = components.restore(source)
        preflight(base)
    except Invalid as exc:
        run.check()
        if not recoverable(exc):
            raise
        log("unavailable", reason=str(exc)[:240])
        return front
    context = dict(
        intent=text,
        building=item,
        shell=source,
        pitchM=base.pitch,
        openings=facade_views.openings(base),
        frame="building ENU m",
        previewLimits=facade_views.LIMITS,
    )
    log("request", input=context)
    reply = ask(PLAN + TOOL, context, proposals)
    if not reply:
        return front
    plan_reply, drafts = reply
    if not drafts:
        log("keep", reason=plan_reply["keep"])
        return front
    log("proposal", reply=plan_reply)
    poses = facade_views.cameras(base, plan_reply["focus"], plan_reply["angleDeg"])
    focus = "window" + str(plan_reply["focus"])
    results = {}
    models = {"base": base, **drafts}

    def observe(key):
        run.check()
        c = models[key]
        facts, frames = facade_views.observe(c, poses)
        if hasattr(run, "capture"):
            run.capture(f"facade-{task.id}-{key}", frames)
        log("observed", case=key, evidence=facts, parts=facade_screen.report(c))
        results[key] = facts["views"]

    for key in models:
        observe(key)

    def review(row):
        choice = row.get("choice")
        revise = choice == "revise" and "R" not in models
        fields(row, "view clearPx reason choice" + (" from groups" if revise else ""))
        wording(row["reason"])
        view = row["view"]
        require(
            isinstance(view, str)
            and view in poses
            and isinstance(row["clearPx"], list)
            and all(type(n) is int for n in row["clearPx"])
            and row["clearPx"]
            == [facts[view]["clearPx"][focus] for facts in results.values()],
            "按 order 抄录所选视角焦点窗 clearPx，须与实测一致",
        )
        require(
            choice == "base" or any(row["clearPx"]), "焦点窗不可见，请换机位或保留原稿"
        )
        if revise:
            require(row["from"] in ("A", "B"), "返工必须指定来源")
            revised = build(row["groups"])
            require(
                all(components.difference(revised, other) for other in models.values()),
                "返工须产生不同构件",
            )
            return row, revised
        require(isinstance(choice, str) and choice in models, "只能选择已观察的稿件")
        require(
            choice == "base" or any(v["screenPx"] for v in results[choice].values()),
            "没有观察到新增实物",
        )
        return row, None

    decision = None
    for attempt in range(2):
        ctx = dict(
            context,
            proposal=plan_reply,
            focusWindow=focus,
            order=list(results),
            camerasMdeg=poses,
            evidence=results.copy(),
        )
        if attempt:
            ctx["revision"] = decision
        outcome = ask(REVIEW + (REVISE + TOOL if not attempt else ""), ctx, review)
        if not outcome:
            return front
        decision, revised = outcome
        if revised is None:
            chosen = models[decision["choice"]]
            log("decision", reply=decision, retained=facade_screen.report(chosen))
            return chosen.frontage
        log("revision", reply=decision)
        models["R"] = revised
        observe("R")
    return front
