"""LocalPlacement-10. Library-first, separately budgeted design and measured scene trials."""

import json
import re
from copy import deepcopy

from . import assetlib_scene as bridge
from .assetlib_local import GUIDE, LocalAssets
from .assetlib_tools import DEFAULT_ASSET_BUDGET, _reason, _review
from .common import Invalid, canonical, digest, number, require, uid, vector
from .scene import SceneCheck, table

VERSION = "LocalPlacement-11"
INITIAL_LIMIT = 10
PLAN = """你负责从用户原话找出最值得精细建模的可见实物。建造前优先派底层 E 直接查本机实物库，按用途和真实质量复用。
coverage 是现有库类别、贴图级别和可搜索词，词之间不必共同出现。尽量选择有供给、对功能和近景辨识重要的单件。
每项只能新增一个实例，无法替换 specs 主体。优先为原话中依托主体的精细物件查库。原型已有数量由主建造负责，不能再派同一主体。其他组只读，不能为了填满容量而重复建造。
transfers 是规划者移交的单件和承托原型。优先让子 E 查这些单件。即使原话说一组，每项也只给一件写具体用途，不得要求单件负责整组。通道或留空是约束，不需要另配物件。
返回 jobs 数组及 reason。每项只含 quote 原文连续片段或 snippets 整数编号、purpose 一件物体及其位置和使用关系、sizeM 三轴正数参考尺寸米或 null。
若有承托原型，另填 on 为 specs 的键，包含在整栋中的支承也填该栋键。此约定仅供分工，具体构件待场景建成后核实。独立物件省略 on。
最多 capacity 项。若没有合适的独立需求，说明理由返回空数组。不得根据库存编造用户要求或指定资产编号。"""
SUPPLEMENT = """你只检查是否漏掉用户明确要求、尚无对应工序的单件附属物。specs 原型、builtIn 建筑构造与成套陈设、场地道路、绿化与街具各有负责人员，禁止重复派发。无需为已有分工找替代品。不得自行添加装饰或配套。
通常只返回 {"jobs":[],"reason":"说明各项已有分工"}。仅在 transfers 移交、用户点名本地库实物或明确点名的独立物件没有现成工具时，才新增一项 {"quote":"该物件的原文","purpose":"用途与位置","sizeM":null}，可选 on 为 specs 中的承托原型键。quote 必须逐字摘录用户原话中实际缺少的物件名，不得用整个场景描述代替。实际件数不能超过 capacity。"""
ACTION = """你持有一个具体物件的设计和新增权。按 request 中的原话核对 assigned，收据仅供观察。
一次只返回 tools 中一种操作，参数平铺。除 decide、decide_reuse 外都要单行 reason。
优先直接 search 单件核心词，命中后 inspect，结合尺寸、贴图覆盖与 Q 观察辨识造型。适用时优先 decide_reuse。没有适用件可明确拒绝或请求自建。
原话未限制原件尺寸时，优先检查带贴图且用途合适的实物，包括 scaledOptions 中等比可适配的原件。inspect 和 look 可直接用它们的 id。
先确认外形和用途，再由你用 revise.uniform 指定最终尺寸。自拟的颜色、尺寸、材质和风格可以调整，不能当成用户硬要求。决定后不要重搜同一需求。
初建前无实景，已选择可直接 await_scene。初建阶段届满自动保留查询和当前版本交给同一个你继续，不会自动挑选、修改、放置或送审。
实景中按 assigned.on、supportIds 和 hosts 选支承对象，surfaces 查看真实平面，按需用 fit 测旋转后空闲范围。有范围可用 place_in 在自选区域内指定位置，或直接用 place 指定世界坐标和朝向。没有可用范围时检查其他面、缩放或保留，不能把面片外框当作空位。
看未放置的当前件用 look_current。scene_view 只能查看已存在的对象。若初稿已满足数量或没有空位，可保留，不要把同用途的实物叠放。
surfaces 页中 openRegions 已扣掉遮挡。每个编号对应可用包络中心范围，按用途和朝向自行选区用 place_in 试放。没有测得范围的平面可能埋在实物内部，不可仅按面积挑选。可自行变换姿态再 fit。
uniformCapM 是按原件比例等比缩放时，刚好占满该面外框某一维或面积的原轴 [X,Y,Z] 米上限，不含障碍，不能当可放尺寸。若用途允许，自选一轴和严格小于对应上限的实用尺寸 revise.uniform 留出间隙。修订后会按上次测量复查整页或所选面，仍由你决定是否以及在哪里试放。
原件的建模朝向未必适合使用。不同摆姿可以用 fit 的 up_axis 自选，例如长轴为 Z 时 +X 或 +Y 可改为平躺。按使用关系选择，检查 baseBand 底部范围与相邻活动。试放后要看真实摆姿可用 look_trial，请勿再用原件视角判断放置效果。
有指定观察位置或使用关系时，自选真实参照物用 view_from 检查实际视线。seenPairs 是已核查的试放近景，不能证明使用者看清或方便操作。复核前可改朝向或位置再试。重复同稿同机位只回读，不会获得新证据。
试放成功仍须你决定是否 submit，交独立 Q/F 审查。避免重复已有物体或侵占活动。适用性不明可改选、撤回或停止。"""
CHECK = """只根据本次同稿独立观察，按原文核对指定实物及使用关系。区分清单存在、实际可见和实际可用。
不能仅凭编号、标签、猜测或总像素认定。仅返回 status 取 missing、uncertain、observed 之一和 reason 具体依据。"""


def slots(flow):
    if not getattr(flow, "local_catalog", None) or flow.run.approved_changes:
        return []
    return ["ext_" + uid() for _ in range(3)]


def fatal(run, error):
    run.check()
    if str(error).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒", "余额不足")):
        raise error


REPAIR = """逐项处理 issues 中未通过的子任务，序号从 1 开始。有效任务已锁定，不能重排、增删或改写。
只返回 repairs 对象，键为 issues 中的序号字符串，值为仅含出错字段的补丁，或 null 明确撤回该项。
quote 可填写原话连续片段，或填写 snippets 中对应原句的整数编号。只能由你依据用户原文选择。不能引用规划、补充说明或自拟布局。
purpose 是设计用途，sizeM 是三轴正数米或 null，均属建议。若标为 job，整项重交 quote、purpose、sizeM。"""


def envelope(answer, limit):
    require(isinstance(answer, dict), "需要任务对象")
    _reason(answer.get("reason"), "reason")
    jobs = answer.get("jobs")
    require(isinstance(jobs, list) and len(jobs) <= limit, "子任务数超限")
    return jobs


def errors(job, text, specs=()):
    if not isinstance(job, dict) or set(job) - {"quote", "purpose", "sizeM", "on"}:
        return {"job": "需要 quote、purpose、sizeM，可选 on"}
    invalid = {}
    if "on" in job and (not isinstance(job["on"], str) or job["on"] not in specs):
        invalid["on"] = "需要已规划的承托原型键"
    quote = job.get("quote")
    if not (isinstance(quote, str) and quote.strip() and quote in text):
        invalid["quote"] = "须引用用户原话连续片段"
    try:
        _reason(job.get("purpose"), "purpose")
    except Invalid as error:
        invalid["purpose"] = str(error)
    size = job.get("sizeM")
    if "sizeM" not in job or not (size is None or vector(size, 3, 1e-6, 1e5)):
        invalid["sizeM"] = "需要三轴正数米或 null"
    return invalid


def assignments(run, parent, ctx, limit):
    """Validate a bounded plan, retaining the source slot even if earlier jobs fail."""
    text = ctx["request"]
    snippets = {
        str(n): s
        for n, s in enumerate(re.findall(r"[^。！？；\n]+", text), 1)
        if s.strip()
    }
    ctx = dict(ctx, snippets=snippets)
    for attempt in range(2):
        answer = run.ask(
            "E", "delegate", SUPPLEMENT if ctx.get("builtIn") else PLAN, ctx, parent
        )
        try:
            jobs = envelope(answer, limit)
        except Invalid as error:
            ctx = dict(ctx, error=str(error))
            run.log("local_plan_invalid", task=parent.id, reason=str(error))
        else:
            break
    else:
        run.warnings.append("局部需求分派无有效回执，交给原建造任务。")
        return {}

    valid, issues = {}, {}
    for i, job in enumerate(jobs, 1):
        if isinstance(job, dict) and type(job.get("quote")) is int:
            job = dict(job, quote=snippets.get(str(job["quote"])))
        invalid = errors(job, text, ctx["specs"])
        if invalid:
            issues[str(i)] = dict(job=job, fields=invalid)
        else:
            valid[i] = job
    if issues:
        run.log("local_plan_invalid", task=parent.id, issues=issues)
        changes = {}
        if not attempt:
            response = run.ask(
                "E",
                "delegate",
                REPAIR,
                dict(
                    request=text,
                    snippets=snippets,
                    issues=issues,
                    supports=list(ctx["specs"]),
                ),
                parent,
            )
            if isinstance(response, dict) and isinstance(response.get("repairs"), dict):
                changes = response["repairs"]
        for key, item in issues.items():
            patch = changes.get(key)
            status = "unresolved"
            if key in changes and patch is None:
                status = "withdrawn"
            elif isinstance(patch, dict):
                if "job" in item["fields"]:
                    job = dict(patch)
                elif item["fields"].keys() <= patch.keys() <= item["job"].keys() | item[
                    "fields"
                ].keys() and all(
                    canonical(patch[k]) == canonical(item["job"][k])
                    for k in patch.keys() - item["fields"].keys()
                ):
                    job = dict(item["job"], **patch)
                else:
                    job = {}
                if type(job.get("quote")) is int:
                    job["quote"] = snippets.get(str(job["quote"]))
                if not errors(job, text, ctx["specs"]):
                    valid[int(key)] = job
                    status = "corrected"
            if status == "unresolved":
                run.warnings.append(f"局部需求第 {key} 项待核实，未委派。")
            run.log(
                "local_plan_resolution", task=parent.id, index=int(key), status=status
            )
    result = dict(sorted(valid.items()))
    run.log(
        "local_assignment",
        task=parent.id,
        indices=list(result),
        reply=dict(reason=answer["reason"], jobs=list(result.values())),
    )
    return result


def agenda(local, ctx, initial):
    """Tell E what remains to reach scene review. Never turn a decision into acceptance."""
    reader = local.session.reader
    left = ctx["remaining"]
    budget = reader.review_budget(left)
    if initial:
        # The pre-build reader has no sites. place also reloads the current version.
        steps = (
            []
            if reader.current
            else (["reuse"] if "reuse" in ctx["tools"] else budget["steps"][:-1])
        )
        end = ["await_scene", "surfaces", "place", "submit"]
        separate = [] if reader.current else budget["stepwise"][:-1]
        if separate and separate[-1] == "observe":
            separate = separate[:-1]
        minimum = len(steps + end)
        budget.update(
            steps=steps + end,
            stepwise=separate + end,
            minimum=minimum,
            spare=left - minimum,
            initialRemaining=INITIAL_LIMIT - (DEFAULT_ASSET_BUDGET - left),
            reservedForScene=DEFAULT_ASSET_BUDGET - INITIAL_LIMIT,
        )
    ctx["reviewBudget"] = budget
    if reader.current and reader.observation:
        ctx["instanceFacts"] = {
            k: reader.observation[k]
            for k in ("sizeM", "scaleCheck", "triangles", "gltfSHA256")
        }
        ctx["tools"].pop("observe", None)
    if reader.current and len(reader.viewed) == 1:
        ctx["tools"].pop("decide_reuse", None)


def focus_menu(work, ctx):
    """Expose achievable actions near the deadline and break consecutive empty reads."""
    menu = ctx["tools"]
    remain = ctx["remaining"]
    reader = work["local"].session.reader
    if work["options"]:
        ctx["scaledOptions"] = [h for h in work["options"] if h["id"] in reader.results]
    need = ctx["reviewBudget"]["minimum"]
    recent = work["searches"][-2:]
    if (
        len(recent) == 2
        and all(not row["newIds"] for row in recent)
        and work["history"][-1]["tool"] == "search"
        and not work["history"][-1].get("error")
    ):
        menu.pop("search", None)
        ctx["searchPaused"] = (
            "连续检索没有新实物。本步可看已有编号、比较、决定、检查场景或退出。"
        )
    if (
        ctx["phase"] == "scene"
        and need is not None
        and remain <= need + 1
        and (reader.current or reader.viewed)
    ):
        actions = {
            "stop",
            "keep",
            "request_build",
            "decide",
            "decide_reuse",
            "reuse",
            "revise",
            "undo",
            "submit",
            "place",
            "surfaces",
            "fit",
        }
        if remain < need:
            actions = {"keep", "stop", "request_build"}
        elif remain == need:
            actions = {"stop", "keep", "request_build"}
            if reader.report:
                actions.add("submit")
            elif reader.current:
                actions.add("place" if reader.sites else "surfaces")
            elif reader.viewed:
                actions.update(["decide_reuse", "reuse"])
        ctx["tools"] = {k: v for k, v in menu.items() if k in actions}
        ctx["timeLimit"] = "仅余能完成的操作或退出。支承、数量、用途无证据时保留原稿。"


def pose_key(reader, order):
    """Ignore prose and numeric formatting. Never reuse a denial across revisions."""
    if (
        order.get("tool") != "place"
        or not reader.current
        or not isinstance(order.get("site"), str)
        or order["site"] not in reader.sites
        or not vector(order.get("xy_m"), 2)
        or not number(order.get("yaw_rad"))
        or not isinstance(order.get("up_axis", "+Z"), str)
    ):
        return None
    return (
        reader.base,
        reader.current["version"],
        order["site"],
        *order["xy_m"],
        order["yaw_rad"],
        order.get("up_axis", "+Z"),
    )


def in_range(order, measured):
    require(
        set(order) == {"tool", "reason", "region", "uv"}, "place_in 须指定 region 和 uv"
    )
    token = order["region"]
    require(
        isinstance(token, str) and token in measured and vector(order["uv"], 2, 0, 1),
        "需用当稿有效的 region，uv 为两个 0 到 1 的比例",
    )
    row = measured[token]
    a, b, c, d = row["boundsXY_M"]
    u, v = order["uv"]
    return dict(
        tool="place",
        reason=order["reason"],
        site=row["site"],
        yaw_rad=row["yawRad"],
        up_axis=row["upAxis"],
        xy_m=[a + u * (c - a), b + v * (d - b)],
    )


def register_fit(work, reader, result):
    m = result["centers"]
    work["fits"] = {}
    for i, rect in enumerate(m["rangesXY_M"], 1):
        token = f"f{work['spent']}.{i}"
        work["fits"][token] = dict(
            site=result["site"],
            yawRad=m["yawRad"],
            upAxis=result["upAxis"],
            boundsXY_M=rect,
        )
    site = reader.sites[result["site"]]
    return dict(
        result,
        support=dict(host=site["host"], path=site["path"], zM=site["zM"]),
        regions=list(work["fits"]),
        note="regions 与 rangesXY_M 按序对应，空表时不能用 place_in。碎片外框含孔洞和障碍。",
    )


def screen_page(work, reader, page):
    audit = reader.screen_page(page)
    fits = {}
    group = {}
    for entry, row in zip(page["items"], audit["rows"], strict=True):
        ranges = row.get("ranges", [])
        group[row["site"]] = dict(status=row["status"], count=len(ranges))
        if row.get("uniformCapM"):
            group[row["site"]]["uniformCapM"] = row["uniformCapM"]
        for rect in ranges[:4]:
            if len(fits) >= 20:
                break
            token = f"p{work['spent']}.{len(fits) + 1}"
            fits[token] = dict(
                site=entry["site"],
                path=entry["path"],
                zM=entry["zM"],
                yawRad=0,
                upAxis="+Z",
                boundsXY_M=rect,
            )
    work["fits"] = fits
    work["fitVersion"] = audit["revision"]
    result = dict(
        page,
        items=[dict(row, clear=group[row["site"]]) for row in page["items"]],
        openRegions=fits,
        screening="当前版本 +Z 朝上、水平转角 0。每面至多列四个中心区间，合计至多二十个，未排序。clear.count 为该面找到的数量。无区间不证明无空间。可另用 fit。",
    )
    return audit, result


def stage_context(ctx, work):
    """Only the model view is compacted. Full tool receipts remain in run.events."""
    if ctx["phase"] == "scene":
        reader = work["local"].session.reader
        ctx["supportIds"] = work["support"][:12]
        if reader.current:
            if reader.observation:
                from .assetlib_pose import pose_evidence

                if work.get("posesVersion") != reader.current["version"]:
                    row, _, model = reader.catalog.resolve(reader.current["instance"])
                    require(
                        reader.current == row
                        and digest(canonical(model.doc))
                        == reader.observation["gltfSHA256"],
                        "交接姿态版本已变化",
                    )
                    work["poses"] = pose_evidence(model)
                    work["posesVersion"] = row["version"]
                ctx["poses"] = work["poses"]
            matches = [
                v
                for k, v in work["blocked"].items()
                if k[:2] == (reader.base, reader.current["version"])
            ]
            if matches:
                ctx["failedPoses"] = matches[-4:]
                ctx["avoid"] = (
                    "同一失败位置不可重交。改变支承面、坐标、朝向或尺寸须有实测依据，也可 keep。"
                )
        if (
            work["fits"]
            and "place" in ctx["tools"]
            and reader.current
            and work.get("fitVersion") == reader.current["version"]
        ):
            ctx["tools"]["place_in"] = (
                "region 填最近一次 surfaces 的 openRegions 键或 fit 的区域编号字符串，uv 为你在该中心范围内自选的 [从西到东比例,从南到北比例]，均为0到1。沿用该面和朝向，须另交 submit。"
            )
            if not ctx["last"].get("regions") and not ctx["last"].get("openRegions"):
                ctx["measuredRegions"] = work["fits"]
        ctx["binding"] = dict(
            state="trial"
            if ctx["trial"]
            else ("unplaced" if ctx.get("current") else "unselected"),
            sceneObjects=[h["id"] for h in ctx["hosts"]["items"]],
            trialTarget=ctx["trial"]["objectId"] if ctx["trial"] else None,
            limit="target 是预留写域。当前库件未试放前没有场景编号，只能用 look_current 看单件。观察当前试放用 trialTarget 和 draft=trial.scene。",
        )
        if ctx["trial"] and "look_trial" in ctx["tools"]:
            ctx["tools"].pop("look_current", None)
            ctx["unusedViews"] = [
                v
                for v in ("iso", "side", "top", "front")
                if v not in {p["view"] for p in ctx["seenPairs"]}
            ]
            if not ctx["unusedViews"] or ctx["last"].get("repeated"):
                ctx["tools"].pop("look_trial", None)
        if ctx["last"].get("repeated"):
            ctx["feedback"] = (
                "该机位已经观察过。请据已有证据调整位置或方向、核对其他实景参照，或结束。"
            )
        if "scene_view" in ctx["tools"]:
            ctx["tools"]["scene_view"] = (
                "只看 hosts 中已有对象，禁止传库内 instance 或未放置的 target。"
                + ctx["tools"]["scene_view"]
            )
        ctx.pop("catalogHandles", None)
        page = {
            r["site"]
            for r in ctx["last"].get("items", [])
            if isinstance(r, dict) and "site" in r
        }
        ctx["availableSites"] = dict(
            [(k, v) for k, v in ctx["availableSites"].items() if k not in page][-8:]
        )
        errors = ctx["history"][-2:]
        if len(errors) == 2 and all(
            x.get("error") and x.get("tool") == "scene_view" for x in errors
        ):
            ctx["tools"].pop("scene_view", None)
            ctx["viewPaused"] = (
                "两次未定位，先核对 hosts 或看库中实物，也可以测承面、保留原稿。"
            )
    if ctx.get("current"):
        ctx.pop("scaledOptions", None)
        ctx.pop("inventory", None)
        ctx["current"] = {
            k: v
            for k, v in ctx["current"].items()
            if k in ("version", "track", "scale", "uniform", "nodeSelection")
        }
    if len(json.dumps(ctx, ensure_ascii=False)) < 24500:
        return
    for key in ("inventory", "catalogHandles", "navigation", "searchProgress"):
        ctx.pop(key, None)
    if ctx.get("availableSites"):
        ctx["availableSites"] = dict(list(ctx["availableSites"].items())[-3:])
    ctx["measurements"] = {
        k: {
            f: v
            for f, v in row.items()
            if f in ("sizeM", "triangles", "quality", "labels")
        }
        for k, row in ctx["measurements"].items()
    }
    if "hits" in ctx["last"]:
        ctx["last"] = dict(
            ctx["last"],
            hits=ctx["last"]["hits"][:6],
            limit="本页仅展示前六项。可按 offset 查其余实物。",
        )
    if len(json.dumps(ctx, ensure_ascii=False)) >= 27000:
        ctx["visual"] = ctx["visual"][-2:]
        ctx["discovery"] = {
            "viewed": ctx["viewed"],
            "limit": "历史详细结果见工具回执。",
        }
        ctx.pop("scaledOptions", None)
    if len(json.dumps(ctx, ensure_ascii=False)) >= 27500:
        if "hosts" in ctx:
            ctx["hosts"] = dict(
                ctx["hosts"],
                items=ctx["hosts"]["items"][:6],
                limit="其余对象可用 hosts 翻页",
            )
        ctx.pop("nodeEvidence", None)
        ctx.pop("measuredRegions", None)
        ctx["tools"].pop("place_in", None)
        ctx["history"] = ctx["history"][-2:]
    if len(json.dumps(ctx, ensure_ascii=False)) >= 28000:
        ctx["last"] = dict(
            {
                k: v
                for k, v in ctx["last"].items()
                if k
                in (
                    "error",
                    "scene",
                    "site",
                    "support",
                    "assessment",
                    "status",
                    "regions",
                    "centers",
                    "uniformCapM",
                    "actualSizeM",
                    "total",
                    "offset",
                    "nextOffset",
                )
            },
            limit="回执超长，仅保留本页摘要。请收窄查询或分批查看。",
        )
        ctx["measurements"] = {
            k: v
            for k, v in ctx["measurements"].items()
            if k == ctx["selected"] or k in ctx["viewed"][-3:]
        }
        ctx["visual"] = []


def trial_identity(reader):
    return digest(
        canonical(
            [
                reader.base,
                reader.report["worldMatrix"],
                reader.report["site"],
                reader.observation["gltfSHA256"],
                reader.report["meshId"],
                reader.report["textureIds"],
            ]
        )
    )


def separate_subjects(run, parent, request, specs, hosts, jobs):
    """Ask the owner to distinguish an existing prototype from an addition on it."""
    if not jobs:
        return {}, []
    extras, subjects = {}, []
    try:
        plan = run.ask(
            "E",
            "delegate",
            """核对分工，逐项判断所查实物本身是否已在 specs 内。不要把实物自身填成它的承托面。若原型就是要查的主体，用 replace 和该原型键，交主体负责人原地试换，不得新增第二件。若是不同于原型的附属实物，用 add，on 只能是其他承托原型。整栋建筑内的单件不等于整栋建筑。不能确定则用 defer。仅返回 routes 数组，每项含 slot 整数、mode 取 replace/add/defer、spec 原型键或 null 和 reason 理由。""",
            dict(
                request=request,
                specs=specs,
                proposals=[dict(slot=k, **v) for k, v in jobs.items()],
            ),
            parent,
        )
        routes = plan.get("routes")
        require(isinstance(routes, list), "缺少主体与附属物分工")
        seen = set()
        for r in routes:
            if not isinstance(r, dict):
                continue
            k, mode, key = r.get("slot"), r.get("mode"), r.get("spec")
            if type(k) is not int or k in seen or k not in jobs:
                continue
            seen.add(k)
            job = jobs[k]
            if mode == "replace" and isinstance(key, str) and key in hosts:
                subjects.append(
                    dict(
                        instances=list(hosts[key]),
                        request=job["quote"],
                        purpose=job["purpose"],
                    )
                )
            elif mode == "add" and (
                key is None or (isinstance(key, str) and key in hosts)
            ):
                extras[k] = dict(job, on=key) if key else job
            run.log("primary_dispatch", proposal=job, route=r)
    except Invalid as error:
        fatal(run, error)
        run.log("primary_dispatch_unavailable", reason=str(error)[:180])
    return extras, subjects


class LocalWork:
    """The Compose root delegates before construction. Children finish on the actual scene."""

    def __init__(
        self, flow, parent, ids, text, specs, hosts, free, *, indoor_subjects=False
    ):
        self.run, self.parent, self.text = flow.run, parent, text
        self.project, self.jobs, self.ids = flow.project, [], ids
        self.primary_ids, self.pending = [], []
        self.priority = []
        self.catalog = flow.local_catalog
        self.inventory = {
            k: v
            for k, v in self.catalog.browse().items()
            if k in ("categories", "grades", "gradeBasis", "mapKeys", "total")
        }
        limit = min(len(ids), max(0, free))
        self.run.log(
            "local_capacity",
            version=VERSION,
            capacity=limit,
            budget=DEFAULT_ASSET_BUDGET,
            initialLimit=INITIAL_LIMIT,
        )
        if not limit:
            return
        ctx = dict(
            request=text,
            specs=specs,
            transfers=getattr(flow, "support_transfers", []),
            hostIds=hosts,
            capacity=limit,
            inventory=self.inventory,
            coverage=self.catalog.coverage(),
        )
        if getattr(flow, "fitted_set", False):
            from .composition import fixtures

            ctx["builtIn"] = {
                key: dict(
                    count=item["count"],
                    name=item["name"],
                    parts=list(
                        dict.fromkeys(
                            part.partition("@")[2]
                            for part in fixtures.TOOLS[tool]().blocks
                        )
                    )
                    if tool in fixtures.TOOLS
                    else [item["name"]],
                )
                for key, item in specs.items()
                for tool in item["features"]
            }
        elif any("building" in item.get("features", ()) for item in specs.values()):
            from .interiors import KITS

            ctx["builtIn"] = dict(
                architecture="墙体、屋顶、门窗、分层、楼梯、照明、沿街橱窗与遮阳篷",
                furniture=KITS,
            )
        jobs = assignments(self.run, parent, ctx, limit)
        if indoor_subjects and getattr(self.run.model, "vision", False):
            jobs, self.priority = separate_subjects(
                self.run, parent, text, specs, hosts, jobs
            )
        for index, job in jobs.items():
            target = ids[index - 1]
            task = self.run.delegate(parent, job["purpose"], {target}, parent.layout)
            local = LocalAssets(
                self.run,
                task,
                target=target,
                catalog=self.catalog,
                purpose=job["purpose"],
                size_m=job["sizeM"],
            )
            work = dict(
                local=local,
                assigned=job,
                spent=0,
                status="pending",
                last={},
                history=[],
                searches=[],
                options=[],
                vetoes={},
                support=list(hosts.get(job.get("on"), ())) if job.get("on") else [],
                blocked={},
                fits={},
            )
            self.jobs.append(work)
            self.advance(work)
        if jobs:
            self.run.asset_scope = dict(
                quotes=[j["quote"] for j in jobs.values()],
                local=[
                    dict(
                        assigned=w["assigned"],
                        supportIds=w["support"][:12],
                        status=w["status"],
                        pending=w.get("brief"),
                        measured=w.get("measurements"),
                        selected=w.get("reserved", False),
                        responsibility="可选试放，仅预留合适的空位。主建造仍负责支承、原话与其余物件，不得声称已交付。",
                    )
                    for w in self.jobs
                ],
            )

    def save_parent(self, objects):
        self.token = self.parent.brief()
        self.original = {
            k: objects[k]["assetRef"]
            for k in self.token["write_scope"]
            if k not in self.ids and k not in self.primary_ids
        }

    def verify(self, work, value):
        local = work["local"]
        packet = local.handoff()
        trial = local.trial(packet["token"])
        reader = local.session.reader
        placement = deepcopy(reader.report)
        key = local.target
        require(
            self.run.base == self.project.base
            and packet["baseline"] == bridge.stamp(value)
            and key not in table(value.data["objects"])
            and trial.diff(value.data, None) == [key]
            and packet["trialScene"] == placement["scene"] == bridge.stamp(trial)
            and placement["sourceScene"] == packet["baseline"]
            and placement["objectId"] == key
            and packet["revision"] == placement["revision"]
            and packet["instance"] == placement["instance"],
            "局部试放来源或写域不符",
        )
        obj = table(trial.data["objects"])[key]
        ext = obj["geometry"]["external"]
        require(
            obj["kind"] == "item_external"
            and obj["assetRef"] == placement["meshId"]
            and ext["sourceRef"] == packet["sourceRef"]
            and ext["revision"]["version"] == packet["revision"]
            and all(
                trial.data[k] == v
                for k, v in value.data.items()
                if k not in ("objects", "materials")
            )
            and all(m in trial.data["materials"] for m in value.data["materials"])
            and all(
                k in trial.assets and trial.assets[k].data == a.data
                for k, a in value.subset().items()
            ),
            "试放改变原场景或实例证据",
        )
        from .storey_assets import check_entry

        check_entry(trial, placement)
        evidence = SceneCheck().run(trial)
        fingerprint = trial_identity(reader)
        require(fingerprint not in work["vetoes"], "试案无实际变化，原否决仍有效")
        # Re-bind the actual support to the trial, so the new mesh is part of
        # the obstruction measurement. A fragment's bounds are not a clear box.
        site = dict(placement["site"], scene=placement["scene"])
        if number(placement["worldSizeM"][2], 1e-5, 1e4):
            cover = bridge.headroom(
                trial, site, placement["worldSizeM"][2], clearances=reader.protected
            )
            placement["remainingSurface"] = dict(
                heightM=cover["heightM"],
                areaM2=cover["areaM2"],
                uncoveredM2=cover["uncoveredM2"],
                fragmentCount=cover["fragmentCount"],
                fragments=cover["fragments"][:4],
                limit="同一支承面，从面到试放件顶高，扣除试放件、邻物和保留区的保守投影。外框含空洞，剩余面积不等于活动成立。",
            )
        reviews = _review(
            self.run,
            self.project,
            self.text,
            reader,
            placement=dict(
                placement,
                assigned=dict(quote=work["assigned"]["quote"]),
                designProposal={
                    k: v for k, v in work["assigned"].items() if k in ("purpose", "on")
                },
                zones=bridge._page(reader.protected, 0),
            ),
        )
        if reader.pairs():
            p = reader.pairs()[-1]
            placement["pairedObservation"] = dict(
                scene=p["scene"],
                view=p["view"],
                before=p["before"],
                trial=p["trial"],
                imageHashes=p["imageHashes"],
            )
        station = next(
            (
                v
                for v in reversed(reader.draft_views)
                if v["scene"] == placement["scene"] and v["target"] == key
            ),
            None,
        )
        if station:
            placement["stationObservation"] = deepcopy(station)
        local.trial(packet["token"])
        require(
            self.project.base == self.run.base
            and bridge.stamp(value) == packet["baseline"],
            "复核后试放已过期",
        )
        self.run.log(
            "local_review",
            task=local.session.task.id,
            packet=packet,
            placement=placement,
            reviews=reviews,
        )
        if all(r["passed"] and not r["issues"] for r in reviews.values()):
            work.update(
                status="reviewed",
                proof=dict(packet=packet, placement=placement, reviews=reviews),
            )
            return trial, evidence
        local.feedback(packet["token"], "局部送审未通过，查看具体问题并决定是否改案。")
        work["vetoes"][fingerprint] = reviews
        work["last"] = dict(rejected=reviews)

    def defer(self, work, ctx, cause):
        reader = work["local"].session.reader
        actual = None
        if reader.current:
            facts = reader.call(
                dict(tool="observe", reason="交接时核对 E 明确选择的实际版本")
            )
            actual = {
                k: facts[k] for k in ("sizeM", "scaleCheck", "triangles", "gltfSHA256")
            }
        work["reserved"] = bool(actual)
        work["measurements"] = (
            dict(sizeM=actual["sizeM"], version=reader.current["version"])
            if actual
            else None
        )
        work["status"] = "waiting"
        self.run.log(
            "local_handoff",
            task=work["local"].session.task.id,
            cause=cause,
            selected=ctx.get("selected"),
            revision=reader.current,
            actual=actual,
            remaining=DEFAULT_ASSET_BUDGET - work["spent"],
        )

    def advance(self, work, value=None):
        local = work["local"]
        task = local.session.task
        if value is not None:
            local.bind(value)
        while work["spent"] < DEFAULT_ASSET_BUDGET:
            left = DEFAULT_ASSET_BUDGET - work["spent"]
            ctx = local.context(remaining=left)
            agenda(local, ctx, value is None)
            if value is None and work["spent"] >= INITIAL_LIMIT:
                self.defer(work, ctx, "phase_limit")
                return
            if value is None:
                ctx["tools"]["await_scene"] = (
                    "重测并移交已选版本，等待真实场景。未选时只保留查询。"
                )
            elif ctx.get("trial"):
                previous = work["vetoes"].get(trial_identity(local.session.reader))
                if previous:
                    ctx["priorVeto"] = previous
                    ctx["reviewBudget"].update(
                        minimum=None,
                        spare=None,
                        steps=[],
                        stepwise=[],
                        limit="此稿已被否决。实质修改后再试放复核，或保留原场景。",
                    )
                else:
                    ctx["tools"]["submit"] = "将当前试放交独立 Q 和 F 复验"
            ctx["tools"]["request_build"] = (
                "brief 写自建需求，初建前交回原建造方，初建后只登记未决"
            )
            ctx.update(
                request=self.text,
                assigned=work["assigned"],
                inventory=self.inventory,
                last=work["last"],
                phase="initial" if value is None else "scene",
                history=work["history"][-6:],
                searchProgress=work["searches"][-6:],
            )
            focus_menu(work, ctx)
            stage_context(ctx, work)
            order = self.run.ask(
                "E", "propose", GUIDE + ACTION + bridge.EVIDENCE_GUIDE, ctx, task
            )
            self.run.check()
            work["spent"] += 1
            name = order.get("tool") if isinstance(order, dict) else None
            pose = None
            resolved = None
            work["last"] = {}
            try:
                require(
                    isinstance(name, str) and name in ctx["tools"], "操作不在本阶段菜单"
                )
                if name in ("await_scene", "request_build", "submit"):
                    _reason(order.get("reason"), "reason")
                    if name == "await_scene":
                        self.defer(work, ctx, "agent")
                        return
                    if name == "request_build":
                        _reason(order.get("brief"), "brief")
                        work.update(status="build_requested", brief=order["brief"])
                        return
                    accepted = self.verify(work, value)
                    if accepted:
                        return accepted
                else:
                    reader = local.session.reader
                    if name in ("leaves", "scene_view", "surfaces") and reader.current:
                        ref = order.get("host" if name == "surfaces" else "target")
                        require(
                            ref != reader.current["instance"],
                            "这是库内实例，不能定位场景。用 look_current 看本件，或从 hosts 选对象再查 surfaces。",
                        )
                        if ref == local.target:
                            require(
                                ctx.get("trial")
                                and order.get("draft") == ctx["trial"]["scene"],
                                "预留的新件尚未在原场景内。请先查支承并试放，再传对应 draft。",
                            )
                    before = set(reader.results)
                    if name in ("decide", "decide_reuse") and reader.current:
                        require(
                            order.get("selected") != ctx.get("selected"),
                            "已复用此来源。可直接沿用当前版本、修改、撤销修改、换选或明确拒绝。",
                        )
                    params = order
                    if name in ("place", "place_in"):
                        if name == "place_in":
                            params = in_range(order, work["fits"])
                            resolved = params
                        pose = pose_key(reader, params)
                        if pose and pose in work["blocked"]:
                            pose = None
                            raise Invalid(
                                "同版本同一失败位置，未重复执行。请查看 failedPoses，按实测结果改变方案或保留原稿。"
                            )
                    if (
                        name == "decide"
                        and order.get("selected", False) is None
                        and "reason" in order
                    ):
                        _reason(order["reason"], "reason")
                        params = {k: v for k, v in order.items() if k != "reason"}
                    result = local.call(params, remaining_after=left - 1)
                    if (
                        name in ("place", "place_in")
                        and value is not None
                        and reader.report
                    ):
                        from .storey_assets import check_entry

                        check_entry(value, reader.report)
                    if name in (
                        "decide",
                        "decide_reuse",
                        "reuse",
                        "revise",
                        "undo",
                        "branch_nodes",
                    ):
                        work["fits"] = {}
                    if name in ("revise", "branch_nodes", "undo") and reader.current:
                        revised = reader.call(
                            dict(tool="observe", reason="核对本次变更后的实际三轴跨度")
                        )
                        result = dict(
                            version=reader.current["version"],
                            actualSizeM=revised["sizeM"],
                            scaleCheck=revised["scaleCheck"],
                        )
                    if name in ("fit", "surfaces") and value is not None:
                        work["lastMeasure"] = deepcopy(params)
                        if name == "surfaces":
                            work["lastPage"] = deepcopy(result)
                    if name == "fit":
                        work["fitVersion"] = reader.current["version"]
                        result = register_fit(work, reader, result)
                    if name == "surfaces" and reader.current and reader.observation:
                        audit, result = screen_page(work, reader, result)
                        self.run.log(
                            "local_surface_scan",
                            task=task.id,
                            audit=audit,
                            regions=deepcopy(work["fits"]),
                        )
                    if (
                        name in ("revise", "undo", "branch_nodes")
                        and reader.current
                        and value is not None
                        and work.get("lastMeasure")
                    ):
                        last_measure = work["lastMeasure"]
                        if last_measure["tool"] == "fit":
                            audit = reader.call(last_measure)
                            work["fitVersion"] = reader.current["version"]
                            fresh = register_fit(work, reader, audit)
                        else:
                            audit, review = screen_page(work, reader, work["lastPage"])
                            fresh = dict(
                                openRegions=review["openRegions"],
                                rechecked=[
                                    dict(site=m["site"], zM=m["zM"], **m["clear"])
                                    for m in review["items"]
                                ],
                            )
                        result.update(fresh)
                        self.run.log(
                            "local_remeasure",
                            task=task.id,
                            measure=last_measure,
                            audit=audit,
                            regions=deepcopy(work["fits"]),
                        )
                    work["last"] = result
                    if name == "search":
                        if result.get("scaledOptions"):
                            work["options"] = result["scaledOptions"]
                        last = reader.searches[-1]
                        row = dict(
                            searchId=last["searchId"],
                            filters=last["filters"],
                            newIds=len(set(reader.results) - before),
                            strict=last["total"],
                            repeatOf=last.get("repeatOf"),
                        )
                        work["searches"].append(row)
                        if not row["newIds"]:
                            work["last"] = dict(
                                result,
                                progress="未新增候选。可沿用已查编号、改筛选、等待场景，或交回自建。不要反复查询。",
                            )
                    if name == "scene_view" and result.get("blind"):
                        check = self.run.ask(
                            "Q",
                            "assess",
                            CHECK,
                            dict(
                                request=self.text,
                                assigned=work["assigned"],
                                observation=result,
                            ),
                        )
                        require(
                            isinstance(check, dict)
                            and check.get("status")
                            in ("observed", "missing", "uncertain"),
                            "观察未证实",
                        )
                        _reason(check.get("reason"), "reason")
                        work["last"] = dict(result, assessment=check)
                        self.run.log(
                            "local_observation",
                            task=task.id,
                            source=result["scene"],
                            assigned=work["assigned"],
                            facts=result,
                            assessment=check,
                        )
                    if local.closed:
                        work.update(status="unconfirmed", reason=order["reason"])
                        return
            except Invalid as error:
                fatal(self.run, error)
                work["last"] = dict(error=str(error)[:500], previous=order)
                if pose:
                    work["blocked"][pose] = dict(
                        site=pose[2],
                        xyM=list(pose[3:5]),
                        yawRad=pose[5],
                        upAxis=pose[6],
                        error=str(error)[:220],
                    )
            finally:
                work["history"].append(dict(tool=name, error=work["last"].get("error")))
                self.run.log(
                    "local_operation",
                    task=task.id,
                    target=local.target,
                    phase=ctx["phase"],
                    turn=work["spent"],
                    order=order,
                    resolved=resolved,
                    status=work["status"],
                    error=work["last"].get("error"),
                    remaining=left - 1,
                    reviewBudget=ctx["reviewBudget"],
                )
        work["status"] = "budget"

    def complete(self, value, evidence):
        source = bridge.stamp(value)
        primary = []
        if self.pending:
            from .assetlib_primary import improve

            if not self.run.approved_changes:
                value, primary = improve(self, value)
                evidence = SceneCheck().run(value)
            objects = table(value.data["objects"])
            for owner, token, old in self.pending:
                self.run.deliver(
                    owner, token, {k: objects[k]["assetRef"] for k in old}, uid()
                )
        records = []
        for work in self.jobs:
            local = work["local"]
            base = bridge.stamp(value)
            if work["status"] == "waiting" and not self.run.approved_changes:
                try:
                    changed = self.advance(work, value)
                    if changed:
                        value, evidence = changed
                except Invalid as error:
                    fatal(self.run, error)
                    require(
                        base == bridge.stamp(value)
                        and self.project.base == self.run.base,
                        "现场已变",
                    )
                    work.update(status="rejected", reason=str(error)[:240])
            row = {
                k: w
                for k, w in work.items()
                if k in ("assigned", "status", "spent", "proof", "reason", "brief")
            }
            row.update(
                target=local.target,
                task=local.session.task.id,
                base=base,
                retained=bridge.stamp(value),
            )
            if "proof" not in work:
                require(row["retained"] == base, "未采纳的试放越权")
                self.run.warnings.append(
                    "局部实物未验收 · "
                    + work["assigned"]["purpose"]
                    + " · "
                    + work["status"]
                )
            else:
                self.run.warnings.append(
                    "新增外部实物仅通过局部复验，须复核整场通行和遮挡。"
                )
            self.run.deliver(
                local.session.task, local.session.owner, {local.target: row}, uid()
            )
            records.append(row)
        changes = dict(self.original)
        for k in self.primary_ids:
            changes[k] = table(value.data["objects"]).get(k, dict(assetRef=None))[
                "assetRef"
            ] or dict(status="unused")
        for k in self.token["write_scope"]:
            if k in self.ids:
                changes[k] = dict(status="unused")
        self.run.deliver(self.parent, self.token, changes, uid())
        final = bridge.stamp(value)
        if getattr(self, "layout", {}):
            self.layout["sameScene"] = self.layout.get("scene") == final
        if getattr(self, "pair", {}):
            self.pair["sameScene"] = self.pair.get("scene") == final
        room = None
        if getattr(self, "studio", None):
            from .room_studio import final_check

            try:
                room = final_check(self, value)
            except (Invalid, OSError) as exc:
                fatal(self.run, exc)
                room = dict(
                    scene=final, problems=["未能复测最终整室 " + str(exc)[:180]]
                )
            self.run.log("room_retained", room=room)
        for item in records + primary:
            proof = item.get("proof")
            if proof:
                anchor = proof.get("placement", proof)
                item["sameScene"] = anchor["scene"] == final
                item["meshPresent"] = table(value.data["objects"])[anchor["objectId"]][
                    "assetRef"
                ] == anchor.get("meshId", anchor.get("mesh"))
                require(item["meshPresent"], "实际主体或新增件已变化")
        report = dict(
            version=VERSION,
            sourceScene=source,
            scene=final,
            placements=records,
            primary=primary,
            layout=getattr(self, "layout", {}),
            pair=getattr(self, "pair", {}),
            accepted=any("proof" in r for r in records)
            or getattr(self, "layout", {}).get("accepted", False)
            or getattr(self, "pair", {}).get("accepted", False)
            or any(r.get("accepted") for r in primary),
            limits="assigned 中的用途、位置和尺寸属于代理提案。以原文和实际留稿为准。proof 仅证明当时单件通过局部核验。实景观察的 scene 与本次整场 scene 不同则标为旧稿，不可据此确认当前遮挡与使用。未采纳的物件不能作为实物证据。",
        )
        if room:
            report["room"] = room
        if getattr(self, "storey_checks", None):
            from .storey_assets import retained

            report["roomDetails"] = retained(self, value)
        self.run.log("local_retained", report=report)
        return value, evidence, report
