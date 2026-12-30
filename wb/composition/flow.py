"""Compose-1. Agents design a scene graph and bounded, data-only shape programs."""

import json
from collections import Counter
from copy import deepcopy

import numpy as np

from wb import architecture, interior_design, landmark, venue
from wb.common import Invalid, canonical, digest, fields, require, uid
from wb.finish_brief import named_finish
from wb.geometry import validate_mesh
from wb.parametric.kit import COLORS, EDIT_COLORS, World
from wb.scene import solids
from wb.tasks import parallel

from . import (
    alignment,
    bank_walk,
    block,
    campus_site,
    courts,
    entry_court,
    fixtures,
    forecourt,
    grounds,
    landscape,
    lounge,
    measured,
    passage,
    public_space,
    recovery,
    seating,
    skywalk,
    sports,
    upland,
)
from .geometry import PARTS, PRIMITIVES, TOOLS, assemble, check_ops, scenery_sizes
from .plan import LAYOUT, VERSION, fit_layout, size_site, summary, validate
from .site import SURFACES, WALLS, WINDOWS, add_site

PALETTE = ", ".join(COLORS)
COMPONENT_NAMES = " ".join(PARTS)
BUILD = f"""你是专业三维建模师。为 specs 每个原型分别发明细致、可辨认的多部件构造，不照抄范例，形体贴合用户设计。本次仅设计一个原型。只返回 {{"parts":["box walnut 50 50 5 100 100 10","cylinder brass 50 50 55 60 60 90","pipe gold 10 20 50 5 5 80 x 4 25"]}} 格式。parts 是一组字符串，不要输出对象名、额外字段或解释，不要再嵌套。
每条字符串为 "工具 材质 中心x 中心y 中心z 宽 深 高"，必须是8个空格分隔的词。局部设计框0–100（百分比，不用米），x向右、y向后、z向上，前脸y=0，底z=0，顶z=100。部件尺寸0.2到100。全部部件一起缩放到单件外廓。刻画支撑、边缘、层次、机械细节，注意不要遮住正面。必须按 features 中的每一种工具和最少份数实现关键部件，阵列每份计一次。优先用对应工具，一件组件的重复部分用阵列，严禁重复粘贴。保证各构件相连并有合理支承。每个原创原型10–14条，最多22条。精细组件已含多个实体，可独立调用，优先调用与功能相符的组件，如 reading_lamp 绿罩灯、armchair 软包座椅、colonnade 柱廊、lantern 铜灯、clock_tower 四面钟楼。
先按原型宽深高换算实际比例。正面圆件需让宽×原型宽≈高×原型高，深度较小，放到外壳前脸。相邻齿轮错开中心。斜板高度包含整个升高量，通常取25–55，顶面不能被遮住。天线盘含支架，三个尺度都要足够大。避免共面重叠。
重复部件请在行末另加三个词，例如 "x 4 20" 表示沿x正向共4份步距20，也支持y、z，末中心不得超过100。或 "orbit 8 0" 把偏心部件绕(50,50)竖轴环排8份。必须从第1份的位置起算。份数2–32，单原型总展开≤160部件，≤9万三角面。
工具表 {json.dumps(PRIMITIVES, ensure_ascii=False)}。多材质成品组件 {COMPONENT_NAMES}。成品保留原色，仍填写材质。成品已满足要求时只写一条，定制细节按需补充。车船前端朝−Y，*_shell 仅作外景。材质仅用 {PALETTE}。只使用列表内的名称，不能提交代码。"""


class KeepExisting(Exception):
    """An explicit choice to finish an edit without replacing its input."""


def propose(
    run,
    role,
    action,
    guide,
    ctx,
    check,
    task=None,
    *,
    alternative=None,
    recovery_title=None,
    default=None,
    default_check=None,
    replan=None,
):
    """Offer a locally checked plan only after automatic correction is exhausted."""
    while True:
        try:
            return _propose(
                run,
                role,
                action,
                guide,
                ctx,
                check,
                task,
                alternative=alternative,
                replan=replan,
            )
        except Invalid as exc:
            run.check()
            if not (run.choose and recovery_title and recovery.recoverable(exc)):
                raise
            options = {}
            if default:
                description, reply = default() if callable(default) else default
                try:
                    result = (default_check or check)(deepcopy(reply))
                except Invalid:
                    run.check()
                else:
                    options["use_plan"] = description
            options["retry"] = "保留其他进度，重新委派本项"
            if getattr(run, "edit_target", None):
                options["keep"] = "沿用修改前的场景，保留输入内容，暂不改动"
            choice = run.alternative(recovery_title, str(exc)[:360], options)
            if choice == "keep" and "keep" in options:
                raise KeepExisting(str(exc)[:360]) from exc
            if choice == "use_plan":
                run.warnings.append(recovery_title + " · " + description)
                return result
            ctx = dict(
                ctx, correction="上轮失败，请重新设计并核对字段。" + str(exc)[:280]
            )


def _propose(
    run, role, action, guide, ctx, check, task=None, *, alternative=None, replan=None
):
    """Ask for a new plan, retaining unrelated completed branches and write scopes."""
    base = ctx
    attempts = 5 if action == "build" else 4
    failures = []
    cp = run.checkpoint
    key = cp.identity(role, action, guide, ctx, task) if cp else None
    saved = cp.take(key) if cp else None
    for attempt in range(attempts):
        run.check()
        with run.lock:
            before = set(run.tasks)
        reply = None
        try:
            reused = attempt == 0 and saved is not None
            reply = saved if reused else run.ask(role, action, guide, ctx, task)
            require(isinstance(reply, dict), "返回值须为对象")
            try:
                result = check(deepcopy(reply))
            except (KeyError, TypeError, IndexError) as exc:
                raise Invalid("请核对提案的字段与类型 " + str(exc)[:90]) from exc
            if cp:
                if reused:
                    run.log(
                        "resume_proposal",
                        role=role,
                        action=action,
                        task=task.id if task else role,
                    )
                else:
                    cp.save(key, reply)
            if failures:
                run.log(
                    "repair_pass",
                    role=role,
                    task=task.id if task else role,
                    round=attempt + 1,
                )
            return result
        except Invalid as exc:
            run.check()
            run.release(task, before)
            if not recovery.recoverable(exc):
                raise
            reason = str(exc)[:280]
            failures.append(reason)
            run.log(
                "design_rejected",
                role=role,
                task=task.id if task else role,
                reason=reason,
                round=attempt + 1,
            )
            with run.lock:
                run.repairs += 1
                exhausted = run.repairs > run.retry_limit
            if (
                exhausted
                or attempt + 1 == attempts
                or ("通信失败" in reason and attempt >= 1)
            ):
                if alternative is not None:
                    result = alternative(exc)
                    run.log(
                        "plan_fallback",
                        role=role,
                        task=task.id if task else role,
                        reason=reason,
                    )
                    return result
                raise
            hint = recovery.reason_hint(exc)
            if (
                attempt == 1
                and replan
                and getattr(run.model, "plan_relations", False)
                and "通信失败" not in reason
                and "CONTEXT_LIMIT" not in reason
            ):
                try:
                    replacement = replan(failures.copy(), reply)
                except Invalid as err:
                    run.check()
                    if not recovery.recoverable(err):
                        raise
                    run.log("replan_rejected", task=task.id, reason=str(err)[:280])
                else:
                    base = dict(base, localPlan=replacement)
                    hint = "A 已重新规划本栋，依据 localPlan 重做，保留原尺寸、数量、用途和用户明确要求。"
                    run.log(
                        "building_replan",
                        task=task.id,
                        goal=task.goal,
                        failures=failures.copy(),
                        plan=replacement,
                    )
            elif attempt == 1 and task and task.parent and "通信失败" not in reason:
                parent = run.tasks[task.parent]
                try:
                    advice = run.ask(
                        "E",
                        "propose",
                        '你是上级 E，协调失败分支。仅回复 {"advice":"可执行修正建议"}，不改变其他分支和硬要求。',
                        dict(
                            goal=task.goal,
                            reasons=failures,
                            specs=base.get("specs"),
                            assignment=base.get("building") or base.get("assigned"),
                            suggestion=hint,
                        ),
                        parent,
                    )
                    if isinstance(advice, dict) and isinstance(
                        advice.get("advice"), str
                    ):
                        hint = advice["advice"][:420]
                        run.log(
                            "coordinate", parent=parent.id, task=task.id, advice=hint
                        )
                except Invalid as err:
                    if not recovery.recoverable(err):
                        raise
            ctx = dict(
                base,
                previous=reply if len(str(reply)) < 6000 else None,
                correction="按原协议提交完整修正。" + reason + "。" + hint,
                failedAttempts=failures[-2:],
            )
            if "CONTEXT_LIMIT" in reason:
                ctx.pop("previous", None)
            if (
                reply is None
                and "模型回复格式错误" in reason
                and "floorSite" in base
                and "levels" in base
                and "precedents" in base
            ):
                # Retain the measured constraints while reducing optional
                # nesting after a malformed programme. Never execute fragments.
                ctx["correction"] = (
                    "上一版 JSON 无法解析。请省略可选的 zones 和 anchors。"
                    "只交付 purpose、floors、study。floors 内逐层只写 name 与 theme，"
                    "study 含 sources、decision、technology。严格闭合数组和对象，不写注释。"
                )


def group_check(reply, specs):
    fields(reply, "groups")
    groups = reply["groups"]
    require(isinstance(groups, list) and 1 <= len(groups) <= 6, "任务分区数必须为1至6")
    keys = []
    for group in groups:
        fields(group, "name ids")
        require(
            isinstance(group["name"], str)
            and 0 < len(group["name"]) <= 50
            and isinstance(group["ids"], list)
            and 1 <= len(group["ids"]) <= 3
            and all(isinstance(k, str) for k in group["ids"]),
            "每组只能有1至3类原型",
        )
        keys.extend(group["ids"])
    require(sorted(keys) == sorted(specs), "分区必须无重叠且覆盖全部原型")
    return groups


def instruction(line):
    if isinstance(line, list):
        return line
    require(isinstance(line, str) and len(line) <= 140, "每条构件指令必须是短字符串")
    tokens = line.split()
    require(len(tokens) in (8, 11), "字段数应为8或11 " + line)
    try:
        op = tokens[:2] + [float(x) for x in tokens[2:8]]
        if len(tokens) == 11:
            op.append([tokens[8], int(tokens[9]), float(tokens[10])])
        return op
    except ValueError:
        raise Invalid("构件数字无效 " + line) from None


def compile_group(reply, specs, check):
    if isinstance(reply.get("meta"), dict):
        reply = {k: v for k, v in reply.items() if k != "meta"}
    if set(reply) == {"parts"} and len(specs) == 1:
        reply = {"programs": {next(iter(specs)): reply["parts"]}}
    fields(reply, "programs")
    programs = reply["programs"]
    require(
        isinstance(programs, dict) and programs.keys() == specs.keys(),
        "程序必须逐一覆盖且只覆盖分配的原型编号",
    )
    result = {}
    for k, item in specs.items():
        check()
        require(isinstance(programs[k], list), "每份配方需为数组")
        ops = [instruction(line) for line in programs[k]]
        try:
            count = check_ops(ops)
            usage = Counter()
            for op in ops:
                usage[op[0]] += op[8][1] if len(op) == 9 else 1
            missing = Counter(item["features"]) - usage
            require(not missing, "缺少指定关键工具及数量 " + str(dict(missing)))

            require(count * item["count"] <= 2400000, "实例展开超出240万三角面")

            a, slots = assemble(ops, item["size"], item["features"]).pack(
                "shape_" + k, "compose"
            )
            xyz = validate_mesh(a.mesh, len(slots))
            require(
                np.allclose(np.ptp(xyz, axis=0), item["size"], atol=0.000002, rtol=0),
                "外廓尺寸不符",
            )
            solids(a.mesh, xyz)
            result[k] = (a, slots)
        except Invalid as exc:
            raise Invalid(k + " " + str(exc)) from exc
    return {
        k: [instruction(line) for line in lines] for k, lines in programs.items()
    }, result


SPLIT = """
根据体量和重要度决定是否委派。一般原型直接交付 parts。大型或用户要求单独细化的复杂构件也可改为只返回
{"axis":"z","cut":40,"children":["底座与支撑","上方机械结构"]}。
沿指定局部轴从负向正切成两段，cut 取25至75，描述中明确分配所需工具。子 E 在各自的局部框中建模或继续委派。
全部子项合并后仍须满足原型的特征数量与22条上限。"""


def repair_lines(run, task, item, lines):
    """Keep the author's valid lines and ask it to correct only malformed operations."""
    if (
        not isinstance(lines, list)
        or not 1 <= len(lines) <= 22
        or not all(isinstance(s, str) and len(s) <= 140 for s in lines)
    ):
        return None
    failures = {}
    for n, line in enumerate(lines, 1):
        try:
            check_ops([instruction(line)])
        except Invalid as exc:
            failures[str(n)] = dict(line=line, issue=str(exc)[:140])
    if not failures:
        return None
    reply = run.ask(
        "E",
        "propose",
        "保留已通过其余部件，仅修复 failures 中每条。返回 corrections 对象，键为出错行号字符串，值为完整修正指令字符串。每条必须有8项，工具、材质、中心X Y Z、宽深高。阵列才在末尾追加轴、数目、间距。坐标尺寸按局部框百分数。工具与材质为两个独立单词，不得省略材质。满足原型最少工具数并保持实际支承。工具可用 "
        + " ".join(sorted(TOOLS))
        + "。材质可用 "
        + " ".join(sorted(COLORS)),
        dict(primary=item, parts=lines, failures=failures),
        task,
    )
    fields(reply, "corrections")
    fixes = reply["corrections"]
    require(
        isinstance(fixes, dict)
        and fixes.keys() == failures.keys()
        and all(isinstance(v, str) for v in fixes.values()),
        "逐项修复必须覆盖且只覆盖出错行",
    )
    revised = [fixes.get(str(i), v) for i, v in enumerate(lines, 1)]
    run.log("shape_correction", task=task.id, failures=failures, corrections=fixes)
    return revised


def shape_tree(run, task, owner, guide, context, specs):
    """Recursive Shape-1 partitions. Only the parent commits the composed asset."""
    stock = scenery_sizes(next(iter(specs.values()))["features"])

    def node(parent, anchor, brief, ctx, limit, root=False):
        can_split = parent.depth < 6 and limit >= 6
        attempt = 0

        def check(reply):
            nonlocal attempt
            attempt += 1
            if "children" in reply:
                fields(reply, "axis cut children")
                axis, cut, goals = reply["axis"], reply["cut"], reply["children"]
                require(
                    can_split
                    and axis in ("x", "y", "z")
                    and type(cut) is int
                    and 25 <= cut <= 75
                    and isinstance(goals, list)
                    and len(goals) == 2
                    and all(isinstance(g, str) and 0 < len(g) <= 120 for g in goals)
                    and goals[0] != goals[1],
                    "构件切分或预算无效",
                )
                dim = "xyz".index(axis)
                lines = []
                for i, (lo, hi) in enumerate(((0, cut), (cut, 100))):
                    t = run.part(parent, anchor, f"split{attempt}_{i}", goals[i])
                    scope = next(iter(t.scope))
                    local = dict(
                        assignment=goals[i],
                        parentGoal=parent.goal,
                        axis=axis,
                        interval=[lo, hi],
                        style=context.get("style"),
                        sizeM=list(ctx["sizeM"]),
                    )
                    local["sizeM"][dim] *= (hi - lo) / 100
                    sub = node(
                        t,
                        scope,
                        BUILD + " 只构造 assignment 的局部设计框。不得使用 orbit。",
                        local,
                        limit // 2,
                    )
                    run.deliver(t, t.brief(), {scope: digest(canonical(sub))}, uid())
                    for op in sub:
                        mapped = op[:8]
                        mapped[2 + dim] = lo + op[2 + dim] * (hi - lo) / 100
                        mapped[5 + dim] *= (hi - lo) / 100
                        if len(op) == 9:
                            a, n, gap = op[8]
                            mapped.append(
                                [a, n, gap * (hi - lo) / 100 if a == axis else gap]
                            )
                        lines.append(mapped)
                reply = dict(parts=lines)
            if root:
                try:
                    with run.timing.measure("geometryMs"):
                        return compile_group(reply, specs, run.check)
                except Invalid as exc:
                    raw = reply.get(
                        "parts",
                        reply.get("programs", {}).get(next(iter(specs)))
                        if isinstance(reply.get("programs", {}), dict)
                        else None,
                    )
                    if not raw or set(reply) - {"parts", "programs", "meta"}:
                        raise
                    if "programs" in reply and set(reply["programs"]) != set(specs):
                        raise
                    features = next(iter(specs.values()))["features"]
                    if attempt == 1 and getattr(run.model, "vision", False):
                        repaired = repair_lines(
                            run, parent, next(iter(specs.values())), raw
                        )
                        if repaired:
                            result = compile_group(
                                dict(parts=repaired), specs, run.check
                            )
                            run.log("shape_repaired", task=parent.id)
                            return result
                    if (
                        len(features) == 1
                        and next(iter(features)) in PARTS
                        and "缺少指定关键工具" in str(exc)
                    ):
                        name, n = next(iter(features.items()))
                        op = [name, "oak", 50 / n, 50, 50, 99 / n, 100, 100]
                        if n > 1:
                            op.append(["x", n, 100 / n])
                        result = compile_group(dict(parts=[op]), specs, run.check)
                        run.log(
                            "local_repair",
                            task=parent.id,
                            reason=str(exc)[:160],
                            change="按已确认的份数实例化精细组件 " + name,
                        )
                        return result
                    revised = recovery.operations(raw, instruction)
                    result = compile_group(dict(parts=revised), specs, run.check)
                    run.log(
                        "local_repair",
                        task=parent.id,
                        reason=str(exc)[:160],
                        change="保持外廓，重排阵列并复测",
                    )
                    return result
            fields(reply, "parts")
            require(
                isinstance(reply["parts"], list) and 1 <= len(reply["parts"]) <= limit,
                "子件指令超限",
            )
            ops = recovery.operations(reply["parts"], instruction, nested=True)
            check_ops(ops)
            for op in ops:
                axis, n, step = op[8] if len(op) == 9 else ("x", 1, 0)
                require(
                    axis != "orbit"
                    and all(
                        p - s / 2 >= -1e-7
                        and p + s / 2 + (step * (n - 1) if axis == k else 0)
                        <= 100.0000001
                        for k, p, s in zip("xyz", op[2:5], op[5:8])
                    ),
                    "子件不得越过局部框或使用环形阵列",
                )
            return ops

        if stock:
            ctx = dict(ctx, scenerySizeM=stock)
            brief += " scenerySizeM 是成品原始宽深高（米），车船长为深。"
        return propose(
            run,
            "E",
            "build",
            brief
            + (SPLIT if can_split else " 本项只可直接构造。")
            + f" 本任务最多{limit}条，子件的阵列和外沿也必须完全位于0–100内。",
            ctx,
            check,
            parent,
        )

    return node(
        task,
        owner,
        guide,
        dict(context, sizeM=next(iter(specs.values()))["size"]),
        22,
        True,
    )


def rearrange(run, value, error, text):
    """Return a failed spatial connection to D; retain the E-produced assets."""
    from wb.scene import Scene, SceneCheck, table, trs

    cfg = value.data["settings"]["parametric"]
    design = cfg.get("design", {})
    if design.get("version") == block.VERSION and design.get("edges"):
        from . import street_edge

        return street_edge.recover(run, value, error)
    if (
        "campus" in design
        or "entryCourt" in cfg.get("design", {})
        or cfg.get("design", {}).get("version") in (block.VERSION, skywalk.VERSION)
    ):
        # A matrix relocation would detach the gates from their graded plots.
        raise error
    plan = cfg["plan"]
    specs = validate(plan)
    reason = error.detail
    if not any(k.startswith("item_") for k in reason["objects"]):
        raise error
    run.log("return_layout", diagnostic=reason)

    def check(reply):
        _, positions = fit_layout(dict(plan, fixedSite=True), specs, reply, run.check)
        data = deepcopy(value.data)
        objects = table(data["objects"])
        assets = value.assets
        if "upland" in cfg["site"]:
            grid = upland.grade(plan, cfg["site"]["upland"], specs, positions)
            color = cfg["site"]["surface"]
            floor = next(obj for obj in objects.values() if obj["kind"] == "floor")
            asset, _ = upland.mesh(
                grid, color if color in ("grass", "sand") else cfg["palette"]["floor"]
            ).pack("ground", "compose")
            assets = dict(assets)
            assets.pop(floor["assetRef"])
            assets[asset.id] = asset
            floor["assetRef"] = asset.id
        for k, rows in positions.items():
            for index, pos in enumerate(rows, 1):
                objects[f"item_{k}_{index:04}"]["transform"] = trs(pos[:3], pos[3])
        settings = data["settings"]
        settings["parametric"]["design"] = reply
        settings["layoutRef"] = digest(
            canonical([plan, cfg["site"], cfg["palette"], reply, positions])
        )
        updated = Scene(data, assets)
        evidence = SceneCheck().run(updated)
        run.log(
            "layout_repaired",
            ref=settings["layoutRef"],
            retainedMeshes=len(value.assets),
        )
        return updated, evidence

    return propose(
        run,
        "D",
        "propose",
        LAYOUT + " 根据实际碰撞调整相应分区位置。保留场地与所有原型。",
        dict(intent=text, plan=plan, prior=cfg["design"], collision=reason),
        check,
        recovery_title="D · 重新布置冲突区域",
    )


def environment(run, p, text):
    indoor = p["environment"] == "indoor"
    uses = venue.site_context(p)

    def prepare(role):
        if role == "B":
            if (
                getattr(run.model, "terrain_protocol", None) == "Site-1"
                and "riverService" not in p
                and "publicSpace" not in p
                and "grounds" not in p
                and upland.applies(p, text)
            ):
                seed = run.site_seed
                return propose(
                    run,
                    role,
                    "propose",
                    upland.site.GUIDE + " 本场为陆地，river=false，不选择海岸。",
                    dict(intent=text, size=p["size"], **uses),
                    lambda reply: upland.select(reply, p, text, seed),
                    recovery_title="B · 生成陆地",
                )
            if p.get("landscape") and (
                "riverService" in p or not upland.flat_site(p, text)
            ):
                return propose(
                    run,
                    role,
                    "propose",
                    landscape.SITE
                    + (
                        " 严格沿用 riverService.axis，渡线要求水面宽至少 6 米。terrain 内另加 bankCover，硬质或无覆盖岸线选 clear，碎石岸选 gravel，乡野自然岸边可选 rush 生成石滩和成丛水草。"
                        if "riverService" in p
                        else ""
                    ),
                    dict(
                        intent=text,
                        size=p["size"],
                        **uses,
                        **(
                            {"riverService": p["riverService"]}
                            if "riverService" in p
                            else {}
                        ),
                    ),
                    lambda r: landscape.directional_site(
                        run, p, landscape.validate_site(r, p), text
                    ),
                    recovery_title="B · 地形规划",
                    default=landscape.basic_site(p, text),
                )

            def site(r):
                fields(
                    r,
                    "surface wall"
                    + (" window" if indoor and "window" in r else "")
                    + (" lighting" if not indoor and "lighting" in r else ""),
                )
                require(
                    r["surface"] in SURFACES
                    and r.get("lighting", "day") in ("day", "dawn", "dusk", "night")
                    and r.get("window", "none") in WINDOWS
                    and r["wall"] in (WALLS[:-1] if indoor else ("none",)),
                    "场地构造不适用",
                )
                return r

            return propose(
                run,
                role,
                "propose",
                f'只设计建筑外部场地或独立开敞室内的边界。返回 {{"surface":"tiles","wall":"{"panels" if indoor else "none"}"}}。surface 可取 {SURFACES}，wall 本次只可取 {WALLS[:-1] if indoor else ("none",)}。地面高程0。'
                + (
                    "木板地面选 parquet。若要求采光、窗户或物品靠窗，另填 window 取 west、east 或 north，必须与靠窗物品所在侧一致。"
                    if indoor
                    else "若有时段要求另给 lighting，清晨 dawn，傍晚 dusk，夜晚 night，白天 day。"
                ),
                dict(
                    intent=text,
                    environment=p["environment"],
                    size=p["size"],
                    **uses,
                    **(
                        dict(regions={o["name"]: o["region"] for o in p["items"]})
                        if indoor
                        else {}
                    ),
                ),
                site,
                alternative=lambda exc: site(
                    dict(
                        surface="tiles" if indoor else "concrete",
                        wall="plain" if indoor else "none",
                    )
                ),
            )

        def palette(r):
            fields(r, "base floor wall trim")
            require(
                all(isinstance(v, str) and v in COLORS for v in r.values()),
                "色板未登记",
            )
            return r

        return propose(
            run,
            role,
            "propose",
            '设计协调的主色、铺地、墙体和装饰色。返回 {"base":"walnut","floor":"oak","wall":"cream","trim":"brass"} 格式。室外floor为地表。仅使用 '
            + PALETTE
            + (
                "。浅色木地板优先 ash 或 birch，墙面宜用明亮低饱和色，窗框与地板略有对比。"
                if indoor
                else "。铺地优先防滑石材 paving 或 limestone，建筑配色只作参考，避免把室内木地板用到室外街道。"
            ),
            dict(style=p["style"], intent=text, **uses),
            palette,
            alternative=lambda exc: palette(
                dict(
                    base="stone",
                    floor="oak" if indoor else "paving",
                    wall="cream",
                    trim="bronze",
                )
            ),
        )

    return parallel(prepare, "BC")


def site_choices(run, plan, specs, default, exc):
    """Offer only computed fits. Preserve the confirmed site until the choice."""
    options, fits = {}, {}
    item = next(iter(specs.values()))
    if (
        len(specs) == 1
        and item["count"] == 1
        and "building" in item["features"]
        and not plan.get("terrain")
        and any(plan["aisle"])
    ):
        try:
            fits["use_plan"] = fit_layout(
                dict(plan, aisle=[0, 0, 0]), specs, default, run.check
            )
        except Invalid:
            pass
        else:
            options["use_plan"] = (
                "保持场地和建筑尺寸，取消外部预留通道。室内动线另行设计"
            )
    try:
        fits["expand"] = fit_layout(
            dict(plan, fixedSite=False), specs, default, run.check
        )
    except Invalid:
        if not fits:
            raise
    else:
        options["expand"] = (
            "保持原型尺寸和通道，扩大场地至 "
            + " × ".join(map(str, fits["expand"][0]["size"]))
            + " m"
        )
    answer = run.alternative("场地无法容纳全部原型", str(exc), options)
    run.warnings.append(options[answer])
    return default, *fits[answer]


def generate(flow, text, p):
    from wb import assetlib_support, floor_load

    p = {"problem": "", "fixedSite": False, **p}
    if p.get("riverService"):
        validate(p)
        p = passage.assign(flow.run, p, text, propose)
    specs = validate(p)

    def prerequisites(candidate, items):
        if any(
            "building" in it["features"] and "use" not in it for it in items.values()
        ):
            require(
                flow.builder is not None,
                "请先在配置中检测 Blender，再创建高细节建筑",
            )
        floor_load.check_plan(candidate, text, getattr(flow.run, "floor_load", None))

    prerequisites(p, specs)
    p = assetlib_support.prepare(flow, text, p)
    specs = validate(p)
    initial_size = p["size"]
    landmarks = landmark.owners(p, text, getattr(flow.run, "landmark_program", None))
    p = size_site(p, specs)
    from wb.review import review

    choice = (
        None if p.get("grounds") else skywalk.decide(flow.run, p, text, specs, propose)
    )

    def describe(candidate):
        info = skywalk.describe(candidate, choice, summary)
        info["description"].update(
            floor_load.check_plan(
                candidate, text, getattr(flow.run, "floor_load", None)
            )
        )
        if candidate.get("grounds"):
            info["description"]["入口与步道"] = (
                "确认规模后先计算各地块和入口位置，核对布局后才开始建造。"
            )
        for j, link in enumerate(assetlib_support.active(flow, candidate), 1):
            it = link["subject"]
            info["description"][f"承托单件 {j} · {it['name']}"] = (
                f"1 件 · {it['size']} m · 由{link['hostName']}承托 · 待实物复核"
            )
        return info

    def check(draft):
        nonlocal choice
        interior_design.check_ownership(flow.run.intent, draft)
        confirmed = validate(draft)
        prerequisites(draft, confirmed)
        if passage.applies(text, flow.run.intent):
            passage.brief(draft, text)
        candidate = size_site(draft, confirmed)
        if choice:
            choice = skywalk.decide(flow.run, candidate, text, confirmed, propose)
        return candidate

    p, text = review(flow, text, p, describe, check)
    flow.support_transfers = assetlib_support.active(flow, p)
    specs = validate(p)
    run = flow.run
    campus = grounds.brief(p, specs) if p.get("grounds") else None
    overview = bool(campus and not (run.intent or {}).get("interior"))
    from . import guidance

    book = guidance.prepare(flow, p, text, specs)
    site, palette = environment(run, p, text)
    guide_ctx = dict(sceneGuide=book.scene, zoningGuide=book.zoning) if book else {}
    guide_ctx.update(venue.site_context(p))

    if choice and ("terrain" in site or "upland" in site):
        run.warnings.append("地形场地暂不支持跨楼接口，步廊退回常规布局")
        choice = None
    linked = skywalk.layout(p, specs, choice) if choice else None
    if linked:
        if getattr(run.model, "link_scope", False):
            skywalk.assign(run, linked[0], specs, text, propose)
        court = forecourt.design(run, text, linked, specs, propose)
        if court:
            linked[0]["forecourt"] = court
        run.log("skywalk_layout", network=linked[0])
    street = (
        None if linked or campus else block.plan(run, p, site, specs, text, propose)
    )
    if not street and "terrain" in site:
        if getattr(run.model, "terrain_protocol", None) == "Site-1":
            site = landscape.seed_banks(site, run.site_seed)
        p = dict(
            p,
            groundCover=site["surface"],
            terrain=site["terrain"],
            routes=landscape.connect(run, p, site, text, propose),
        )

    if "riverService" in p:
        p["ferryAt"] = passage.stations(run, p, text, propose)
    regional = {} if street else guidance.districts(book, p, site, specs, propose)
    if regional:
        guide_ctx["regionalProposals"] = regional
        book.data["regionalProposals"] = regional

    entries = not (street or linked or campus) and entry_court.eligible(
        run, p, site, specs
    )
    seated = (
        p["environment"] == "indoor"
        and any(seating.TABLES.intersection(s["features"]) for s in specs.values())
        and any(seating.SEATS.intersection(s["features"]) for s in specs.values())
    )

    def layout(reply):
        if p.get("publicSpace") and "zones" in reply and "publicSpace" in reply:
            # The accepted boundary is read-only and not part of D's output.
            reply.pop("publicSpace")
        pairs = seating.pairs(specs, reply.get("seating", [])) if seated else []
        if seated and "seating" in reply:
            reply = {k: v for k, v in reply.items() if k != "seating"}
        requested = reply.get("entryCourt") if entries else None
        zones = (
            {k: v for k, v in reply.items() if k != "entryCourt"} if entries else reply
        )
        fitted, positions = fit_layout(p, specs, zones, run.check)
        if pairs:
            report = seating.arrange(
                fitted, specs, positions, pairs, site.get("window")
            )
            run.log("seating", assignments=report)
            for row in report:
                if not row["fitted"]:
                    run.warnings.append(
                        specs[row["seat"]]["name"]
                        + " · 未能按桌分配全部座椅，保留分区布局"
                    )
            reply = dict(reply, seating=report)
        if requested is not None:
            candidate = entry_court.fit(requested, text, fitted, specs, positions)
            if candidate is None:
                run.warnings.append("固定场地没有足够的入口前场净空，保留主楼")
                return zones, fitted, positions
            court, fitted, positions = candidate
            return dict(zones, entryCourt=court), fitted, positions
        if p.get("publicSpace"):
            reply = dict(
                zones,
                version=public_space.VERSION,
                zones=public_space.Section(fitted).guide(specs, zones["zones"]),
            )
        return reply, fitted, positions

    def layout_recovery(exc):
        default = recovery.zones(specs)
        try:
            result = layout(default)
        except Invalid:
            if not p.get("fixedSite") or not run.choose:
                raise
            return site_choices(run, p, specs, default, exc)
        run.log("local_repair", reason=str(exc), change="按实际占用调整矩阵布局")
        return result

    design, fitted, positions = (
        linked
        or street
        or propose(
            run,
            "D",
            "propose",
            LAYOUT
            + (
                " buildingUses 给出每栋已确认的米制外廓与用途动线，主入口朝向可达的人行空间，为公共建筑保留集散空间，不占相邻地块。"
                if "buildingUses" in guide_ctx
                else ""
            )
            + (seating.GUIDE if seated else "")
            + (
                lounge.GUIDE
                if p["environment"] == "indoor" and lounge.suite(specs)
                else ""
            )
            + (public_space.LAYOUT if p.get("publicSpace") else "")
            + (grounds.LAYOUT if campus else "")
            + (entry_court.GUIDE if entries else "")
            + (
                " regionalProposals 是各区偏好，须核对场地、通道和跨区冲突。"
                if regional
                else ""
            ),
            dict(
                intent=text,
                plan=p,
                site=site,
                palette=palette,
                **({"courtPalette": block.PALETTE} if entries else {}),
                **guide_ctx,
                **(
                    dict(interiorExamples=interior_design.notes())
                    if p["environment"] == "indoor"
                    else {}
                ),
            ),
            layout,
            alternative=layout_recovery,
        )
    )
    if fitted["size"] != initial_size:
        run.log("site_expanded", initialM=initial_size, finalM=fitted["size"])
    p = fitted
    if campus:
        design = dict(design, campus=campus)
    for result in alignment.align(p, specs, positions, site.get("window")):
        run.log("wall_placement", **result)
        if not result["fitted"]:
            names = "、".join(specs[k]["name"] for k in result["items"])
            run.warnings.append(
                f"{names}靠墙布置会超出区域或挤占其他物件，已保留原有可用布局。"
            )
    grid = (
        upland.grade(p, site["upland"], specs, positions)
        if not street and "upland" in site
        else None
    )
    ref = digest(canonical([p, site, palette, design, positions]))
    run.log("layout", ref=ref, design=design, positions=positions)
    if campus:
        access = campus_site.access_plan(p, specs, positions, campus)
        details = summary(p)
        details["description"]["场地尺寸"] = "按本次布局建造"
        details["description"].update(access.describe(specs, campus))
        require(
            flow.confirm(dict(details, campusLayout=True)) is True,
            "园区布局未确认，未开始建造",
        )
        run.check()
    if street:
        # Object identities and construction results belong to the WIR only.
        design = deepcopy(design)
    w = World(
        p["name"],
        p["size"],
        "室外 · 沿街台地"
        if street
        else "室外 · 公共园地"
        if campus
        else "室外 · 公共步行空间"
        if p.get("publicSpace")
        else "室内 · 南面开放"
        if p["environment"] == "indoor"
        else "室外 · 随机地形"
        if grid is not None
        else "室外 · 河岸与坡地"
        if p.get("terrain")
        else "室外 · 平地",
    )
    w.namespace = "compose"
    w.presentation = "room" if p["environment"] == "indoor" else "site"
    w.lighting = p.get("publicSpace", {}).get(
        "lighting",
        "reading" if w.presentation == "room" else site.get("lighting", "day"),
    )
    if campus:
        with run.timing.measure("geometryMs"):
            grounds_record = campus_site.add(
                w, p, site, palette, specs, positions, campus, approved=access
            )
        run.log("campus_site", **grounds_record)
        run.warnings.append("园区步道仅核对至规划立面轴线，穿过门洞及室内通行未核实。")
        if grounds_record["missing"]:
            run.warnings.append(
                "以下入口未能接入园区步道 " + "、".join(grounds_record["missing"])
            )
    elif street:
        network = courts.add(w, design, site)
    else:
        add_site(w, p, site, palette, grid)
        if "entryCourt" in design:
            entry_court.add(w, design["entryCourt"])
            run.log("entry_court", design=design["entryCourt"])
        if linked:
            forecourt.add(w, design, positions, specs)
    route_ids = landscape.reserve(w, p) if p.get("terrain") else {}
    piers = passage.reserve(w, p)
    walks = bank_walk.build(
        w,
        p,
        specs,
        positions,
        not landscape.road_limits(text)["ban"]
        and (run.intent or {}).get("network") != "forbidden",
    )
    if walks:
        run.log("bank_walk", **walks)
    by_key = {}
    for k, item in specs.items():
        parent = w.group("group_" + k, item["name"])
        # Reserve identities before delegation. Geometry only exists after E returns.
        w.define("shape_" + k, None)
        by_key[k] = [
            w.put(
                "shape_" + k,
                pos[:3],
                parent,
                scale=item["size"] if "use" in item else 1,
                yaw=pos[3],
                kind="item_" + k,
                name=item["name"],
            )
            for pos in positions[k]
        ]
    objs = {o["id"]: o for o in w.objects}
    flow.fitted_set = measured.complete(specs, p)
    ids = []
    if getattr(flow, "local_catalog", None):
        from wb.local_placement import slots

        ids = slots(flow)
    primary_ids = (
        [
            "ext_" + uid()
            for _ in range(
                12 if any("building" in s["features"] for s in specs.values()) else 3
            )
        ]
        if ids
        and not flow.fitted_set
        and not overview
        and not (street or linked)
        and (
            not regional or (len(specs) == 1 and len(next(iter(by_key.values()))) == 1)
        )
        and (
            p["environment"] == "indoor"
            or any("building" in item["features"] for item in specs.values())
        )
        else []
    )
    root = run.delegate(None, p["name"], set(objs) | set(ids) | set(primary_ids), ref)
    if not street:
        network = landscape.build(run, root, w, p, text, propose, route_ids)
    service = passage.build(run, root, w, p, text, propose, piers)
    if service and walks:
        service["approaches"] = walks
    if run.frame:
        # Only the preview receives placeholders. The reserved instances still
        # need construction, validation, and an independent delivery receipt.
        w.pending_layout = [
            dict(
                objectId=i,
                name=item["name"],
                originM=pos[:3],
                yawRad=pos[3],
                sizeM=item["size"],
            )
            for k, item in specs.items()
            for i, pos in zip(by_key[k], positions[k], strict=True)
            if item["mount"] == "floor"
        ]
        site_ids = {
            i for i, (_, key, _) in w.specs.items() if not key.startswith("shape_")
        }
        w.assets.update(w.construct(site_ids, run.check))
        run.frame.publish(
            w, site_ids, w.assets, "场地与道路", p["environment"] == "indoor"
        )

    def stage(k, pair):
        if run.frame:
            w.ready["shape_" + k] = pair
            assets = w.construct(by_key[k], run.check)
            run.frame.publish(
                w, by_key[k], assets, specs[k]["name"], p["environment"] == "indoor"
            )

    def local_groups(exc):
        ids = list(specs)
        result = [
            dict(name=f"分组 {1 + i // 2}", ids=ids[i : i + 2])
            for i in range(0, len(ids), 2)
        ]
        run.log("local_repair", reason=str(exc), change="上级按原型成对分工")
        return group_check(dict(groups=result), specs)

    groups = (
        guidance.jobs(specs, network)
        if regional or street or campus
        else propose(
            run,
            "E",
            "delegate",
            '将 specs 原型按功能组织为1到6个独立建模任务，每组1至3种原型，一般每组2种。仅返回 {"groups":[{"name":"任务名","ids":["原型id"]}]}。每个原型id恰好出现一次。不要使用实例编号。',
            dict(specs=specs, style=p["style"], **guide_ctx),
            lambda r: group_check(r, specs),
            root,
            alternative=local_groups,
        )
    )
    # A deferred street proposal still owns one completed planning scope.
    if ids:
        from wb.local_placement import LocalWork

        # Keep the original eight-task cap and use the normal group merger below.
        free = (
            8
            - max(1, min(4, len(groups)))
            - sum(not t.virtual for t in run.tasks.values())
        )
        flow.local_work = LocalWork(
            flow,
            root,
            ids,
            text,
            specs,
            by_key,
            free,
            indoor_subjects=bool(primary_ids and p["environment"] == "indoor"),
        )
        flow.local_work.primary_ids = primary_ids
    available = 8 - sum(not t.virtual for t in run.tasks.values())
    for extra in groups[available:]:
        min(groups[:available], key=lambda g: len(g["ids"]))["ids"].extend(extra["ids"])
    groups = groups[:available]
    jobs = []
    for g in groups:
        task = run.delegate(
            root, g["name"], [i for k in g["ids"] for i in by_key[k]], ref
        )
        jobs.append((task, {k: specs[k] for k in g["ids"]}))

    from wb.urban import hubs

    site_briefs = (
        {} if street or linked else hubs.site_briefs(run, text, specs, propose)
    )

    def construct_one(task, k, item, options):
        part = {k: item}
        if linked and k in design["bridges"]:
            return skywalk.construct(k, design["bridges"][k])
        if "use" in item:
            return passage.hall(run, task, k, item, text, propose)
        if "building" in item["features"]:
            require(flow.builder is not None, "Blender 未检测，精细建筑暂不可用")
            local_text, rooms = site_briefs.get(k, (text, []))
            if campus:
                item = dict(
                    item,
                    publicSite=p["style"],
                    siteOverview=overview,
                    wingBrief=campus.get("wings", {}).get(k),
                    siteExterior=not campus["fitout"],
                    requireInterior=bool(
                        campus["fitout"] and min(item["size"][:2]) >= 9
                    ),
                )
            if linked:
                local_text, params = skywalk.brief(text, k, design)
                item = dict(item, **params)
            elif rooms:
                item = dict(item, requireInterior=True, districtRooms=rooms)
            if k in landmarks and not linked:
                ref = landmarks[k]
                item = dict(
                    item,
                    landmark=ref,
                    requireInterior=bool(
                        ref["interior"] or item.get("requireInterior")
                    ),
                )
            if interior_design.standalone(run.intent) and len(specs) == 1:
                item = dict(item, requireInterior=True)
            if street:
                if getattr(run.model, "trade_floor", False):
                    item = dict(
                        item,
                        streetScope=dict(
                            owner=item["name"],
                            scope=item.get("detail", ""),
                            others=[
                                o["name"]
                                for key, o in specs.items()
                                if key != k and "building" in o["features"]
                            ],
                        ),
                    )
                fronts = [lot for lot in design["lots"] if lot["key"] == k]
                if (
                    fronts
                    and all("brief" in lot for lot in fronts)
                    and "streetScope" in item
                ):
                    item["streetScope"]["inside"] = list(
                        dict.fromkeys(
                            q for lot in fronts for q in lot["brief"]["inside"]
                        )
                    )
                if len(fronts) == 1:
                    item = dict(
                        item,
                        streetBrief={
                            field: fronts[0][field]
                            for field in (
                                "roof",
                                "bays",
                                "mode",
                                "shade",
                                "color",
                                "wing",
                                "side",
                                "setbackM",
                                "rearDepthM",
                            )
                        },
                    )
                if fronts and all(lot.get("fitout") for lot in fronts):
                    item = dict(item, streetEquipment=[lot["fitout"] for lot in fronts])
            owner = by_key[k][0]
            scope = task
            before = set(run.tasks)
            if regional:
                scope = run.part(task, owner, "prototype", item["name"] + " · 独立建造")
                owner = next(iter(scope.scope))
            try:
                result = architecture.design(
                    flow,
                    local_text,
                    item,
                    scope,
                    propose,
                    owner=owner,
                    review_allowed=not (street or linked or regional)
                    and len(specs) == len(by_key[k]) == 1
                    and not w.specs[owner][2],
                    floor_options=options
                    if item.get("streetBrief", {}).get("mode") == "home"
                    else None,
                    guidance=dict(
                        scene=book.scene,
                        sharedMaterials=book.data["sharedMaterials"],
                        zoning=book.zoning,
                        building=book.types[k],
                        region=item["region"],
                        baseM=positions[k][0][:3],
                        surface=site["surface"],
                    )
                    if book
                    else None,
                )
            except Exception:
                if scope is not task:
                    run.release(task, before)
                raise
            if scope is not task:
                run.deliver(scope, scope.brief(), {owner: result[1][0].id}, uid())
            return result
        tool = next(iter(item["features"]))
        if tool in sports.TOOLS:
            programs, shapes = compile_group(
                {"parts": sports.program(tool)}, part, run.check
            )
            return programs[k], shapes[k]
        if item["features"] == {tool: 1} and (
            tool in fixtures.TOOLS
            or (p.get("publicSpace") and tool in ("tree", "streetlight", "fountain"))
            or (
                p["environment"] == "indoor"
                and tool == "plant"
                and getattr(run.model, "studio_design", False)
            )
        ):

            def finish(r):
                fields(r, "material")
                require(
                    isinstance(r["material"], str) and r["material"] in EDIT_COLORS,
                    "请从色板选择主体饰面",
                )
                return r["material"]

            named = named_finish(item["name"]) if tool in fixtures.TOOLS else None
            material = propose(
                run,
                "E",
                "propose",
                '为已确认的成套家具选择主材，区别主体与金属、灯光、玻璃等附件。优先采用 confirmedMaterial。米白用 ivory、浅灰用 mist、浅木用 ash 或 birch。仅返回 {"material":"oak"}，严格取自 colors。',
                dict(
                    intent=text,
                    item=item,
                    palette=palette,
                    colors=sorted(EDIT_COLORS),
                    confirmedMaterial=named,
                ),
                finish,
                task,
                alternative=lambda exc: "brass" if tool == "floor_lamp" else "oak",
            )
            if named and material != named:
                run.log("confirmed_material", item=k, proposed=material, applied=named)
                material = named
            program = [[tool, material, 50, 50, 50, 100, 100, 100]]
            programs, shapes = compile_group({"parts": program}, part, run.check)
            return programs[k], shapes[k]
        target = ", ".join(f"{t} 至少{n}份" for t, n in item["features"].items())
        patch, shapes = shape_tree(
            run,
            task,
            by_key[k][0],
            BUILD
            + "\n本轮唯一任务："
            + item["name"]
            + "。先安排必备工具，再设计装饰："
            + target
            + "。确保工具名在指令首词。只返回 parts 字符串数组作为 arguments 的唯一字段。",
            dict(
                theme=p["name"],
                **(dict(sceneGuide=book.scene) if book else {}),
                style=p["style"],
                palette=palette,
                specs=part,
                required=item["features"],
                **(
                    dict(
                        terrain=site["upland"],
                        baseHeightsM=[pos[2] for pos in positions[k]],
                    )
                    if grid is not None
                    else {}
                ),
            ),
            part,
        )
        return patch[k], shapes[k]

    individual = {}

    def build(job):
        from .salvage import substitute

        task, local = job
        with run.slots[task.depth]:
            token = task.brief()
            program, compiled = {}, {}
            for k, item in local.items():
                while True:
                    run.check()
                    options = {}
                    try:
                        answer = construct_one(task, k, item, options)
                    except Invalid as exc:
                        answer = substitute(
                            flow,
                            item,
                            compile_group,
                            exc,
                            open_floor=options.get("open"),
                        )
                    if answer is not None:
                        break
                program[k], compiled[k] = answer
                if street and "building" in item["features"]:
                    block.install(
                        flow,
                        w,
                        [v for v in design["lots"] if v["key"] == k],
                        by_key[k],
                        item,
                        *answer,
                        individual,
                    )
                stage(k, compiled[k])
            result = {
                i: (w.ready[w.specs[i][1]] if i in individual else compiled[k])[0].id
                for k in local
                for i in by_key[k]
            }
            if primary_ids:
                with run.lock:
                    flow.local_work.pending.append((task, token, result))
            else:
                run.deliver(task, token, result, uid())
            return program, compiled

    programs = {}
    for prog, compiled in parallel(build, jobs):
        programs.update(prog)
        for k, pair in compiled.items():
            w.ready["shape_" + k] = pair
    total = sum(
        len(w.ready[w.specs[i][1]][0].mesh["indices"]) // 3
        for ids in by_key.values()
        for i in ids
    )
    require(total <= 3000000, "模型展开超过300万三角面，请减少重复数量")
    w.assets.update(w.construct(w.specs, run.check))
    for k, recipe in programs.items():
        if isinstance(recipe, dict) and recipe.get("version") == "Farmstead-1":
            for i in by_key[k]:
                objs[i]["geometry"]["envelope"] = deepcopy(recipe["envelope"])
        elif isinstance(recipe, dict) and recipe.get("version") != skywalk.VERSION:
            for i in by_key[k]:
                objs[i]["geometry"]["architecture"] = individual.get(i, recipe)
    if ids:
        flow.local_work.save_parent(objs)
    else:
        token = root.brief()
        run.deliver(
            root, token, {i: objs[i]["assetRef"] for i in token["write_scope"]}, uid()
        )
    with run.timing.measure("geometryMs"):
        v = w.scene()
    if p["environment"] == "indoor" and lounge.suite(specs):
        lounge.bind(v, specs, by_key)
    if site.get("surface") == "parquet":
        from . import grain

        grain.bind(v)
    cfg = v.data["settings"]
    recipe = dict(
        version=VERSION,
        plan=p,
        site=site,
        palette=palette,
        design=design,
        groups=groups,
        **(dict(handbook=book.data) if book else {}),
        programs=programs,
        network=network,
        **(dict(passage=service) if service else {}),
        substitutions=[e for e in run.events if e["event"] == "substitution"],
    )
    cfg.update(generator=VERSION, parametric=recipe, layoutRef=ref, aisleM=p["aisle"])
    if campus:
        recipe["campusSite"] = grounds_record
        cfg["limits"] = grounds_record["limits"]
    if site.get("lighting"):
        cfg["lighting"] = w.lighting
    if space := p.get("publicSpace"):
        cfg.update(
            lighting=space["lighting"],
            limits="静态平地与直岸，时段仅影响预览，步道核验仅覆盖保留矩形的净空，不模拟通行或水流",
        )
    if linked:
        cfg["limits"] = (
            "同排建筑的静态楼间步廊。仅检查端口和步廊中心净区，不模拟全楼通行。"
        )
        report = skywalk.inspect(v)
        recipe["initialLinks"] = report
        for r in report:
            run.log("skywalk_assembled", **r)
            if not r["clear"]:
                run.warnings.append(
                    r["instance"] + " · 步廊端楼或净区未通过，暂保留可检查外形"
                )
    for k, it in specs.items():
        require(cfg["counts"]["item_" + k] == it["count"], "确认数量不符")
    run.log(
        "assembly",
        tools={
            k: ops["evidence"]["tools"]
            if isinstance(ops, dict)
            else [o[0] for o in ops]
            for k, ops in programs.items()
        },
        triangles=total,
        version=VERSION,
    )
    return v, True
