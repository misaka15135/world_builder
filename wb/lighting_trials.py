"""LightingTrial-1. Optional E review before delivery of a single building."""

import re
from collections import Counter, defaultdict

import numpy as np

from . import lighting_material as material
from . import lighting_relations as relations
from . import lighting_surface as probe
from .common import canonical, digest, fields, number, require, vector

VERSION = "LightingTrial-1"
SURVEY = """你负责首层的局部光材设计。根据原话选择值得检查的一处使用区。把用户硬要求逐字摘到 quotes，自拟目标写在 reason。不要替换指定材质、动禁改项或把补光当作补齐缺件。不需试验、约束不清或无授权请交 {"keep":"理由"}。
否则交 {"quotes":["至少一条与使用目标有关的连续原文"],"reason":"使用者要辨认什么、疑点和机位理由","groups":["同室1至3个组路径，含观察目标、参照或可能影响它的灯具"],"camera":{"eyeM":[x,y,z],"aimM":[x,y,z],"hfovDeg":70}}。建筑局部 ENU 米，原点在底面中心，boundsM 为西南东北，视角40至100度，眼高0.6至2.1米。选择能同时辨认两个不同表面的机位。"""
PLAN = """这是你选的机位的实物测量，未直接给你图片。先按用户要求判断过暗、过亮、颜色或表面分离等问题，证据不足或已合适交 {"keep":"理由"}。否则交 {"focus":"可见使用面叶路径","reference":"另一可见参照叶路径","diagnosis":"引用实测和目标，说明假设","plans":[{"path":"叶路径","color":"该叶 choices 中的一项","reason":"策略、预期和代价"}]}。建议提出两种不同策略，每案独立从原稿改一个可见叶件，最多两案。只试同材深浅，或灯罩 opal 与 work_light 的整项材质切换，后者连反射和粗糙度也会改变。不得改变用户指定的材料、明暗、灯光或禁改项。"""
DECIDE = """你有原稿与试稿的同机位读数。根据原话、使用面与参照、局部副作用决定，不能仅凭更亮或数值差更大作取舍。无证据、与用户限制冲突或不值得改时保留原稿。交 {"select":"base 或已测案号","reason":"引用实测、权衡与拒绝理由"}。若 canRevise 且实测暴露新问题，可改交 {"revise":{"path":"已观察叶路径","color":"允许选项","reason":"根据结果提出不同的修改"}}，从原稿重试一次。"""
LIMITS = (
    "局部 ENU 米，水平视角度。孤立建筑 Cycles 诊断，非预览、照度或评分。"
    "预览对 opal 另加发光，灯罩增亮不代表使用面改善。focus 和 reference 均选非灯罩使用区构件。"
    "y10_50_90 为显示亮度百分位，RGB 与亮度 0–255，darkPx≤24，brightPx≥231。"
    "px 为样本数，叶面去边，少于12不判断。surround 为轮廓外2至4像素的混合背景。"
    "surroundGap、medianGap 分别为表面减背景、使用面减参照的中位亮度差。"
    "delta 为对原稿逐像素亮度变化，frame 全图，meanDelta 平均变化，meanAbs 平均绝对变化，"
    "over5Px 绝对变化超过5的像素数。小差异可能是采样噪声。"
)
SURVEY += """ 可另填 watch 数组自选最多两个同室只读参照，填 windows 中的窗路径或 groups 未选择的邻组路径。给出具体关系目标，如窗边与室内能否同时辨认、使用面与背景能否分开、邻组细节是否损失。不看窗或邻组可省略。"""
SURVEY += """ 对照 intent、各房间名称及实际构件分布，说明选区与重点使用面的关系。不同房间可能有同类构件，不能按面积、顺序或已有镜头推断主区。只检查一处，不推及未测区域。"""
RETRY = """ 上次选区未进入测量。按 correction.issues 核对原话与房间，可重新选区、收窄组和调整机位。仅能重交一次完整调查，无法确认时交 {"keep":"理由"}。"""
RETRY += """ correction.byRoom 按实物房间列出全部 groupLeaves（组路径及展开叶数）、可用窗和上次请求在该室的路径。任选一室重交，同室限制也适用于 watch。quota 给出全次上限，requested 为上次用量。locked 只可观察。不要把另一室的目标当作本室已测。"""
PLAN += """ coverage.visibleLeaves 为所选各组达到样本下限的叶件数。核对具体使用面，若仅能看到别的构件或选错区域，请说明缺口并保留原稿。"""
PLAN += """ 亮度只能描述已测表面，不能证明目标物存在、与台面接触或可辨。未确认的物件须写作待核问题。restrictions 中 lockedPaths 是调用方保护范围，noToneFamily 是无可用同材改色，均不能推成用户指定材质。finishMention 和 lightMention 是原话词项匹配。只能使用 choices 明列的操作。若能实测使用面与参照但无合适改案，可交相同 focus、reference、diagnosis 和 plans=[]，说明读数、约束和放弃理由。其他组有可改项也不必改。需转交时仅在空方案附 referral={"to":"content 或 layout 或 owner","question":"须另核的实物或用途问题"}。转交只记录请求。"""
PLAN += """ reference 也可填 @surround 表示 focus 紧邻背景，或只读观察 watch 中可见的组、窗边实体路径或对应 #opening 窗洞键。结合暗部和高光判断，窗洞、窗边及 watch 一律不可改。"""
PLAN += """ 若有多种合法操作，考虑不同作用方式。结合中心坐标、材质和使用位置说明每个变量为何能影响目标。可比较使用面本身的反射变化与已有近旁发光构件的影响。无关饰面不能替代目标。"""
DECIDE += """ 看 relations 判断变化是否只落在无关位置或极少像素，并复查只读邻组。若收益与目标不符或出现新的暗部、高光损失，说明原因并反提不同的单叶方案或保留原稿。"""
DECIDE += """ 对照各稿 neighbors 中使用面同组的可见叶件，结合原稿和试稿的暗部、亮部及 focusGap 判断原有轮廓是否丢失。y50 为该叶中位显示亮度。同组不代表物理接触。"""
DECIDE += """ @focus 包含该叶侧面与边沿。若目标是水平承载面，另查 relations 内 @upper 的实测。它只覆盖此叶最高处水平面去边后的可见区域，zM 为局部高程。缺失或样本不足时不能从整叶推断其读数。"""
RELATION_LIMITS = (
    "relations 内 @frame 全图，@focus 使用面，@siblings 同组其余叶内部，@surround 使用面紧邻背景。"
    "窗路径指窗边实体，#opening 仅含窗洞内无遮挡天空。focusGap 为使用面减该区的中位亮度差。"
    "blackPx/whitePx 是亮度≤1/≥254的近端点像素数，newDarkPx/leftDarkPx、newBrightPx/leftBrightPx"
    "是新进入/退出暗部或亮部的像素数。step90 是区内水平及垂直相邻亮度绝对差的90分位。"
    "暗亮比例、细节和噪声需合看，不能推定实际照度、过曝或物件身份。"
)


def inventory(c):
    rooms = {
        r["id"]: dict(
            name=r["name"],
            boundsM=r["boundsM"],
            groups={},
            windows=c.index.nodes[r["id"]].get("windows", []),
        )
        for r in c.subdivision["level1"]
    }
    groups = defaultdict(list)
    windows = defaultdict(list)
    linked = {key for room in rooms.values() for key in room["windows"]}
    for path, cell in zip(c.index.paths, c.cells):
        group = path.rpartition("/")[0]
        if group.rpartition("/")[0] in rooms:
            groups[group].append(cell[3:6])
        if group in linked:
            windows[group].append(cell[3:6])
    for group, points in groups.items():
        room = rooms[group.rpartition("/")[0]]
        room["groups"][group] = np.mean(points, axis=0).round(3).tolist()
    for room in rooms.values():
        room["windowCentersM"] = {
            k: np.mean(windows[k], axis=0).round(3).tolist()
            for k in room["windows"]
            if windows[k]
        }
    return rooms


def survey_issues(reply, text, rooms=None):
    """Report independent scope problems without filling or trimming E's proposal."""
    require(isinstance(reply, dict), "光材调查回执无效")
    issues = {}
    if "keep" in reply or not ("quotes" in reply or "groups" in reply):
        return issues
    quotes, groups = reply.get("quotes"), reply.get("groups")
    if not isinstance(quotes, list) or not quotes:
        issues["quotes"] = (
            "引文缺失或格式错误，请在 quotes 数组中从 intent 逐字摘录至少一条连续原文，说明使用目标"
        )
    elif not all(isinstance(q, str) and q.strip() and q in text for q in quotes):
        issues["quotes"] = (
            "引文空白或与 intent 不符，每条都须是与使用目标有关的连续原文"
        )
    if isinstance(groups, list) and not 1 <= len(groups) <= 3:
        issues["groups"] = (
            f"已选 {len(groups)} 个观察组，限同室 1 至 3 个。保留重点使用面所在组，"
            "仅供参照的同室邻组可移入 watch，含窗共限 2 个"
        )
    watch = reply.get("watch", [])
    if isinstance(watch, list) and len(watch) > 2:
        issues["watch"] = f"已选 {len(watch)} 个只读参照，邻组和窗合计最多 2 个"
    if (
        rooms is not None
        and isinstance(groups, list)
        and groups
        and isinstance(watch, list)
        and all(isinstance(k, str) for k in groups + watch)
    ):
        if not any(
            set(groups) <= room["groups"].keys()
            and set(watch) <= room["groups"].keys() | set(room["windows"])
            for room in rooms.values()
        ):
            issues["room"] = (
                "组与参照不能归入同室。请按 byRoom 核对路径，只选一个房间内的组、邻组和关联窗，或停止"
            )
        if set(groups).intersection(watch):
            issues["overlap"] = "watch 不能重复选择 groups 中的组"
    return issues


def survey_correction(reply, issues, rooms, c):
    """Partition the original request by real room membership, without ranking rooms."""
    counts = Counter(p.rpartition("/")[0] for p in c.index.paths)
    groups = reply.get("groups", [])
    watch = reply.get("watch", [])
    groups = groups if isinstance(groups, list) else []
    watch = watch if isinstance(watch, list) else []
    by_room = {}
    for room, info in rooms.items():
        options = info["groups"].keys()
        refs = options | set(info["windows"])
        by_room[room] = dict(
            groupLeaves={k: counts[k] for k in options},
            windows=info["windows"],
            requestedGroups=[k for k in groups if isinstance(k, str) and k in options],
            requestedWatch=[k for k in watch if isinstance(k, str) and k in refs],
        )
    return dict(
        previous=reply,
        issues=issues,
        byRoom=by_room,
        quota=dict(
            rooms=1, minGroups=1, maxGroups=3, maxWatch=2, maxLeaves=material.MAX_LEAVES
        ),
        requested=dict(groups=len(groups), watch=len(watch)),
    )


def validate_survey(reply, rooms, c, text):
    issues = survey_issues(reply, text, rooms)
    require(not issues, "。".join(issues.values()))
    fields(
        reply, "quotes reason groups camera" + (" watch" if "watch" in reply else "")
    )
    watch = reply.get("watch", [])
    groups, camera = reply["groups"], reply["camera"]
    require(
        isinstance(groups, list)
        and all(isinstance(k, str) for k in groups)
        and len(set(groups)) == len(groups)
        and isinstance(watch, list)
        and len(watch) <= 2
        and all(isinstance(k, str) for k in watch)
        and len(set(watch)) == len(watch)
        and set(watch).isdisjoint(groups),
        "需同室 1 至 3 个观察组和最多 2 个独立只读参照",
    )
    fields(camera, "eyeM aimM hfovDeg")
    eye, aim = camera["eyeM"], camera["aimM"]
    require(
        vector(eye)
        and vector(aim)
        and number(camera["hfovDeg"], 40, 100)
        and 0.6 <= eye[2] <= 2.1
        and 0 <= aim[2] <= c.pitch
        and all(abs(p[i]) < c.size[i] / 2 for i in (0, 1) for p in (eye, aim))
        and np.linalg.norm(np.subtract(eye[:2], aim[:2])) > 0.17,
        "首层观察机位无效",
    )


def compare(rows, focus, reference):
    for key in (focus, reference):
        require(
            isinstance(key, str) and "y10_50_90" in rows.get(key, {}),
            "使用面或参照可见样本不足",
        )
    require(focus != reference, "需要两个不同的观测面")
    a, b = rows[focus], rows[reference]
    return dict(
        focus=a, reference=b, medianGap=round(a["y10_50_90"][1] - b["y10_50_90"][1], 2)
    )


def measured(rows, rgb, masks, watch, focus, reference, original=None, *, upper=None):
    require(
        isinstance(focus, str) and rows.get(focus, {}).get("px", 0) >= 12,
        "使用面不可见",
    )
    readings = relations.report(rgb, masks, watch, focus, original, upper=upper)
    if isinstance(reference, str) and (
        reference == relations.SURROUND
        or reference in watch
        or any(reference == w + "#opening" for w in watch)
    ):
        # Only compare like-for-like fields. Transitions are defined for trials alone.
        row = readings.get(reference, {})
        rows = {
            **rows,
            reference: {
                k: row[k]
                for k in ("px", "y10_50_90", "darkPx", "brightPx", "step90")
                if k in row
            },
        }
    # Keep individual readings: one nearby surface can wash out even when the
    # larger group aggregate barely changes. Reuse the measured masks and frame.
    group = focus.rpartition("/")[0]
    y = rows[focus]["y10_50_90"][1]
    neighbors = {
        k: dict(
            px=row["px"],
            y50=row["y10_50_90"][1],
            darkPx=row["darkPx"],
            brightPx=row["brightPx"],
            focusGap=round(y - row["y10_50_90"][1], 2),
        )
        for k, row in rows.items()
        if k != focus and k.rpartition("/")[0] == group and "y10_50_90" in row
    }
    return dict(
        **compare(rows, focus, reference), relations=readings, neighbors=neighbors
    )


def reason(value):
    require(isinstance(value, str) and value.strip(), "需要说明光材选择理由")
    return value


def no_trial(plan, visible, survey, readings):
    """Separate a proposed explanation from verified surface facts and permissions."""
    focus = plan["focus"]
    group = focus.rpartition("/")[0]
    same = {k: v for k, v in visible.items() if k.rpartition("/")[0] == group}
    evidence = dict(
        quotes=survey["quotes"],
        focus=focus,
        reference=plan["reference"],
        focusReading=readings["focus"],
        referenceReading=readings["reference"],
        group=group,
        restrictions={
            k: v["restrictions"] for k, v in same.items() if not v["choices"]
        },
        writableInGroup=[k for k, v in same.items() if v["choices"]],
        writableElsewhere=sum(
            bool(v["choices"]) for k, v in visible.items() if k not in same
        ),
        objectPresence="unverified",
    )
    result = dict(
        outcome="no_trial", evidence=evidence, agentHypothesis=plan["diagnosis"]
    )
    if "referral" in plan:
        request = plan["referral"]
        fields(request, "to question")
        require(request["to"] in ("content", "layout", "owner"), "未知光材转交对象")
        result["referral"] = dict(
            status="requested", to=request["to"], question=reason(request["question"])
        )
    return result


def review(run, task, owner, text, result, builder, *, locked=()):
    """Return the original (recipe, (asset, slots)) on abstention or failed review."""
    source = material.binding(result)
    meta = dict(
        version=VERSION,
        task=task.id,
        owner=owner,
        source=source,
        sourceAsset=result[1][0].id,
        limits=LIMITS + RELATION_LIMITS,
        relationVersion=relations.VERSION,
    )

    def current():
        run.check()
        require(
            task.state == "active"
            and owner in task.scope - task.delegated
            and material.binding(result) == source,
            "光材写入范围或原稿已变化",
        )

    def ask(stage, guide, **data):
        current()
        reply = run.ask("E", "propose", guide, dict(**meta, intent=text, **data), task)
        run.log("lighting_call", **meta, stage=stage, reply=reply)
        require(isinstance(reply, dict), "光材回执无效")
        return reply

    def keep(message, **details):
        run.log(
            "lighting_result",
            **meta,
            selected="base",
            reason=reason(message),
            **details,
        )
        return result

    def observe(name, candidate):
        current()
        settings, image, rgb = probe.render(builder, candidate[1], camera, run)
        rows = probe.measure(rgb, masks)
        run.log(
            "lighting_observed",
            **meta,
            name=name,
            asset=candidate[1][0].id,
            imageHash=digest(image),
            rgbHash=digest(rgb.tobytes()),
            settings=settings,
            surfaces=rows,
        )
        if hasattr(run, "capture"):
            run.capture(f"lighting-{task.id}-{owner}", {name: image})
        return settings, rows, rgb

    try:
        current()
        if not result[0].get("subdivision", {}).get("level1"):
            return keep("没有首层分室")
        if run.approved_changes or re.search(
            r"禁改|禁止|不改|不换|不变|保持|保留|不动|(?:别|勿|不要|不可|不许|不得).{0,8}(?:改|换|动|变|调)|\b(?:keep|unchanged|avoid|never|do not)\b",
            text,
            re.I,
        ):
            return keep("含确认修改或保留约束，跳过可选试验")
        c = material.inspect(result)
        locked = tuple(locked)
        require(
            all(isinstance(p, str) and p in c.index.nodes for p in locked),
            "未知禁改路径",
        )
        rooms = inventory(c)
        scope = dict(
            rooms=rooms,
            sizeM=c.size,
            floorHeightM=c.pitch,
            locked=list(locked),
        )
        survey = ask("survey", SURVEY, **scope)
        if issues := survey_issues(survey, text, rooms):
            correction = survey_correction(survey, issues, rooms, c)
            run.log(
                "lighting_survey_rejected",
                **meta,
                issues=issues,
                quota=correction["quota"],
            )
            survey = ask("survey_retry", SURVEY + RETRY, **scope, correction=correction)
        if "keep" in survey:
            return keep(survey["keep"])
        validate_survey(survey, rooms, c, text)
        reason(survey["reason"])
        camera = survey["camera"]
        leaves = material.catalog(c, survey["groups"], text, locked)
        watch = survey.get("watch", [])
        masks = probe.masks(
            result[1][0].mesh, leaves, camera, **({"watch": watch} if watch else {})
        )
        conditions, base, original = observe("base", result)
        observed = relations.report(original, masks, watch)
        visible = {
            p: dict(row, measured=base[p])
            for p, row in leaves.items()
            if base[p]["px"] >= 12
        }
        room = survey["groups"][0].rpartition("/")[0]
        coverage = dict(
            room=room,
            name=rooms[room]["name"],
            visibleLeaves={
                group: sum(p.rpartition("/")[0] == group for p in visible)
                for group in survey["groups"]
            },
            outsideSelection={k: r["name"] for k, r in rooms.items() if k != room},
        )
        run.log(
            "lighting_context",
            **meta,
            watch=watch,
            relations=observed,
            coverage=coverage,
        )
        if not visible:
            return keep("没有可核对的可见构件")
        context = dict(
            survey=survey,
            coverage=coverage,
            surfaces=visible,
            materials=material.palette(visible),
            relations=observed,
        )
        plan = ask("plan", PLAN, **context)
        if "keep" in plan:
            return keep(plan["keep"])
        fields(
            plan,
            "diagnosis focus reference plans"
            + (" referral" if "referral" in plan else ""),
        )
        reason(plan["diagnosis"])
        focus, reference = plan["focus"], plan["reference"]
        require(isinstance(focus, str) and focus in visible, "使用面必须来自观察组")
        upper = probe.upper_face(result[1][0].mesh, focus, camera, masks[focus][0])
        trials = {
            "base": measured(
                base, original, masks, watch, focus, reference, upper=upper
            )
        }
        require(
            all(
                visible[p]["material"] not in ("opal", "work_light")
                for p in (focus, reference)
                if p in visible
            )
            and not any(
                k.rpartition("/")[0] == reference and cell[2] in ("opal", "work_light")
                for k, cell in zip(c.index.paths, c.cells)
            ),
            "灯罩自身不能替代使用面或参照",
        )
        candidates = {"base": result}
        plans = plan["plans"]
        if plans == []:
            current()
            require(
                digest(canonical(result[1][0].mesh)) == result[1][0].id, "原稿网格已变"
            )
            return keep(
                "E 未提出可行光材试改，保留原稿",
                rgbHash=digest(original.tobytes()),
                settings=conditions,
                **no_trial(plan, visible, survey, trials["base"]),
            )
        require("referral" not in plan, "只有空方案可附转交请求")
        require(isinstance(plans, list) and 1 <= len(plans) <= 2, "需一至两种策略")
        tried = set()
        for turn in range(2):
            for change in plans:
                fields(change, "path color reason")
                reason(change["reason"])
                path, color = change["path"], change["color"]
                require(
                    isinstance(path, str)
                    and color in visible.get(path, {}).get("choices", [])
                    and (path, color) not in tried,
                    "不可用、重复或禁改的饰面",
                )
                tried.add((path, color))
                current()
                alt = material.rebuild(result, path, color, builder, run.active)
                name = f"trial{len(tried)}"
                actual, rows, rgb = observe(name, alt)
                require(actual == conditions, "诊断机位或渲染设置不一致")
                trials[name] = dict(
                    **measured(
                        rows, rgb, masks, watch, focus, reference, original, upper=upper
                    ),
                    change=change,
                    changed=rows[path],
                    delta=probe.delta(original, rgb, masks[focus]),
                )
                run.log(
                    "lighting_comparison",
                    **meta,
                    name=name,
                    focus=focus,
                    reference=reference,
                    before=trials["base"],
                    after=trials[name],
                )
                candidates[name] = alt
            decision = ask(
                "compare",
                DECIDE,
                **context,
                focus=focus,
                reference=reference,
                diagnosis=plan["diagnosis"],
                trials=trials,
                canRevise=turn == 0,
            )
            if "revise" in decision and turn == 0:
                fields(decision, "revise")
                plans = [decision["revise"]]
                continue
            fields(decision, "select reason")
            key = decision["select"]
            require(isinstance(key, str) and key in candidates, "只能采用已测稿")
            if key != "base":
                require(
                    any(
                        trials[key][k] != trials["base"][k]
                        for k in ("focus", "reference")
                    ),
                    "使用面、参照及邻域读数均未变化，保留原稿",
                )
            current()
            asset = result[1][0]
            require(digest(canonical(asset.mesh)) == asset.id, "原稿网格已变")
            chosen = candidates[key]
            run.log(
                "lighting_result",
                **meta,
                selected=key,
                asset=chosen[1][0].id,
                reason=reason(decision["reason"]),
                trials=trials,
            )
            return chosen
    except (OSError, ValueError) as exc:
        run.check()
        message = "光材试验退回原稿 · " + str(exc)[:180]
        if isinstance(exc, material.GeometryMismatch):
            return keep(message, geometryMismatch=exc.details)
        return keep(message)
