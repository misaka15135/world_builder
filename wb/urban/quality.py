"""Quality-2. Explicitly authorised PNG review, independent from final F approval."""

from wb.common import Invalid, fields, number, require
from wb.composition.recovery import recoverable

GUIDE = """你是 MAS 的独立 Quality Agent Q。直接观察附带的三幅真实渲染图（上北下南俯视、东南斜视、西南透视）。依据图中可见证据和原需求独立评价空间合理性和构图美感。检查地形、水岸、桥路是否自然接续、重复感、天际线、明暗、色彩、地标遮挡，指出具体方位和图像依据。不得把看不到的细节说成事实，不需猜测精确尺寸。只给 {"spatial":整数,"beauty":整数,"observations":["俯视图具体描述","斜视图具体描述","透视图具体描述"],"priority":"最影响观感的具体问题","revision":"交给分区或跨区 E 的实质改进要求","planting":1.0,"railLight":0.4,"focusScale":1,"bankScale":1,"replan":false}。两项评分均0–100，分别表示空间合理性和视觉美感。合理性按河岸桥路连续性、街坊可用性、需求匹配、地标可见性各25分相加，美感按构图、轮廓变化、色彩、细节各25分相加。planting 是滨水或坡地乔木密度倍率 0.4–1.8，railLight 是桥梁强调光比例0至1，不适用时取1和0。focusScale 为地标近邻背景楼高倍率 0.45–1，若遮挡明显调低。bankScale 为滨水背景建筑宽深倍率 0.65–1，需要留出亲水空间时调低。无须调整的倍率取1。如果河道、街区形态或道路组织明显不合理，需要 B 和 D 改线，令 replan 为 true，revision 指明调整方式，否则为 false。杜绝套用固定评分。以实际可见细节为准。"""


def validate(v):
    fields(
        v,
        "spatial beauty observations priority revision planting railLight focusScale bankScale replan",
    )
    require(
        all(number(v[k], 0, 100) for k in ("spatial", "beauty"))
        and number(v["planting"], 0.4, 1.8)
        and number(v["railLight"], 0, 1)
        and number(v["focusScale"], 0.45, 1)
        and number(v["bankScale"], 0.65, 1)
        and type(v["replan"]) is bool,
        "画面评分或调节范围错误",
    )
    obs = v["observations"]
    require(
        isinstance(obs, list)
        and len(obs) == 3
        and all(
            isinstance(s, str) and 3 <= len(s) <= 500
            for s in [*obs, v["priority"], v["revision"]]
        ),
        "需要给出三视图证据与改进意见",
    )
    return v


URBAN = """ 这是高密山地城镇。结合画面和所附实测数据检查街墙、楼群疏密、地标前后景、双岸绿带、立交可读性。coverage 是建筑实际投影占比，densityTarget 是规划目标，bankGreen 是滨水绿轴的绿地长度占比，minVisibility 是两个视角中地标最小可见比例。sparseCells 是偏空区域百分比坐标。不要因屋顶稠密就一律要求减小占地。针对最明显的问题提出结构性调整，可分别指定两个区域 E 改造不同街区。另加 urban 对象，含 pitch 为新地块面宽系数0.78–1.24，减小可加密细分、增大可合并大楼，park 为岸线到建筑最小退距10至20米，clearance 为地标视廊强度0至1。不得为了显示迭代进步提高分数。"""


def assess(
    run, intent, step, frames, *, terrain=False, measurements=None, envelope=None
):
    if not getattr(run.model, "vision", False):
        return dict(mode="metrics", reason="未启用渲染图外发")
    ctx = dict(intent=intent, round=step, views=["俯视", "东南斜视", "西南透视"])
    if envelope and not measurements:
        ctx["envelopeM"] = envelope
    if measurements:
        ctx["measurements"] = {k: v for k, v in measurements.items() if k != "hashes"}
    for attempt in range(2):
        try:
            images = [frames[k] for k in ("plan", "perspective", "reverse")]
            result = run.ask(
                "Q",
                "assess",
                GUIDE
                + (DIRECT if terrain else "")
                + (URBAN if measurements else "")
                + (
                    " envelopeM 是实测外廓。belowCompact 是偏小地标，limitedOrdinary 是外廓偏小的普通楼数量。"
                    "核对人的尺度、用途、前场和可进入性，不要通过缩窄建筑来改善遮挡。外观不证明已建造内部。"
                    if envelope
                    else ""
                ),
                ctx,
                images=images,
            )
            if terrain:
                validate_orders(result)
                urban = result.pop("urban", None)
                if urban is not None:
                    fields(urban, "pitch park clearance")
                    require(
                        number(urban["pitch"], 0.78, 1.24)
                        and number(urban["park"], 10, 20)
                        and number(urban["clearance"], 0, 1),
                        "地块或视廊参数越界",
                    )
                data = {
                    k: v
                    for k, v in result.items()
                    if k not in ("orders", "spatial", "beauty", "design", "appeal")
                }
                return dict(
                    mode="vision",
                    **validate(
                        dict(
                            data,
                            spatial=sum(result["design"]),
                            beauty=sum(result["appeal"]),
                        )
                    ),
                    **(dict(urban=urban) if urban else {}),
                    orders=result["orders"],
                    design=result["design"],
                    appeal=result["appeal"],
                )
            return dict(mode="vision", **validate(result))
        except Invalid as e:
            run.check()
            if not recoverable(e) and not str(e).startswith("模型或请求参数错误"):
                raise
            ctx["correction"] = str(e)[:160]
            if attempt or "HTTP 400" in str(e):
                run.log("vision_unavailable", reason=ctx["correction"])
                return dict(mode="metrics", reason=ctx["correction"])
    raise AssertionError


def visibility_adjustment(stats, adjust, settlement, packed):
    """One local correction only when a landmark is obscured from both sides."""
    blocked = [
        s
        for s in stats.get("sightlines", [])
        if len(s["views"]) >= 2
        and all(v["projected"] >= 8 and v["visible"] < 0.28 for v in s["views"])
    ]
    if not blocked:
        return None
    from .vernacular import sight_correction

    ids = sight_correction({"sightlines": blocked})
    if not ids:
        return None
    if settlement:
        return dict(adjust, lower=ids)
    if packed:
        return dict(adjust, sight=0.85)
    return dict(adjust, front=0.7)


def rank(records):
    # A missing review cannot win by omitting its visual penalty.
    visual = all(r["quality"]["mode"] == "vision" for r in records)
    for r in records:
        q = r["quality"]
        penalty = (
            0.002 * (100 - q["spatial"]) + 0.002 * (100 - q["beauty"]) if visual else 0
        )
        r["loss"] = round(r["pixelLoss"] + penalty, 5)
    return min(records, key=lambda r: r["loss"])["step"] - 1


DIRECT = """ 本次是连续地形城镇。将 spatial 和 beauty 两个总分字段分别替换为 design 和 appeal 两个数组，每组按上面四个标准逐项给出0至25的整数，系统求和。必须另加 orders 字段，给1至3条不同的具体修订指令。每条是 {"agent":"E","zone":"center","issue":"可见的问题","change":"具体修改办法"}。agent 只选 B 地形，D 线路和立交，E 建筑和街景。zone 选 north,south,east,west,center,all。要改路或谷线需 replan 为 true。要求基于实际画面中肉眼可辨的细节，斜坡建筑和城市山脊应有层次。"""
COMPARE = """你是独立的城镇设计审查人。三张图中每张上半幅均为甲，下半幅均为乙，同一相机同尺度，顺序随机。根据用户需求对比两案，核对前次具体问题是否解决，哪一幅在地形道路衔接、空间层次、色彩和天际线方面更好。两幅难分高下时选 tie。只给 {"winner":"A","evidence":"位置及可见的具体差异","remaining":"仍需修正的问题"}，winner 只能是 A 代表上图、B 代表下图或 tie。不得偏好某一位置。"""


def validate_orders(result):
    for k in ("design", "appeal"):
        scores = result.get(k)
        require(
            isinstance(scores, list)
            and len(scores) == 4
            and all(type(n) is int and 0 <= n <= 25 for n in scores),
            "design 和 appeal 须各为四个0至25的整数",
        )
    orders = result.get("orders")
    require(isinstance(orders, list) and 1 <= len(orders) <= 3, "缺少修订指令")
    for row in orders:
        fields(row, "agent zone issue change")
        require(
            row["agent"] in ("B", "D", "E")
            and row["zone"] in ("north", "south", "east", "west", "center", "all")
            and all(
                isinstance(row[k], str) and 2 <= len(row[k]) <= 360
                for k in ("change", "issue")
            ),
            "代理、区域或指令错误",
        )


def compare(run, text, previous, current, first, second):
    import numpy as np

    from wb.common import digest

    from .observer import png

    # The counterbalanced order is intentionally absent from the model context.
    flip = (
        int(digest((previous["layoutRef"] + current["layoutRef"]).encode())[:8], 16) % 2
    )
    pair = [previous["step"], current["step"]][:: (-1 if flip else 1)]
    frames = {}
    for name in first:
        a, b = (second[name], first[name]) if flip else (first[name], second[name])
        gap = np.full((10, a.shape[1], 3), 128, dtype=np.uint8)
        frames[name] = png(np.vstack([a, gap, b]))
    try:
        reply = run.ask(
            "Q",
            "assess",
            COMPARE,
            dict(intent=text, issues=previous["quality"]["priority"]),
            images=list(frames.values()),
        )
        fields(reply, "winner evidence remaining")
        require(
            reply["winner"] in ("A", "B", "tie")
            and all(
                isinstance(reply[k], str) and 2 <= len(reply[k]) <= 500
                for k in ("evidence", "remaining")
            ),
            "比较意见格式无效",
        )
    except Invalid as exc:
        run.check()
        if not recoverable(exc) and not str(exc).startswith("模型或请求参数错误"):
            raise
        run.log("comparison_unavailable", reason=str(exc)[:150])
        return None
    if hasattr(run, "comparison"):
        run.comparison(current["step"], frames)
    preferred = 0 if reply["winner"] == "tie" else pair[reply["winner"] == "B"]
    return dict(
        reply,
        order=pair,
        preferred=preferred,
        hashes={k: digest(v) for k, v in frames.items()},
    )


def dominated(current, alternative):
    """A preference alone cannot justify losing the landmark and both review scores."""
    a, b = current["measurements"], alternative["measurements"]
    if not all("densityTarget" in m and "minVisibility" in m for m in (a, b)):
        return False
    return (
        a["minVisibility"] + 0.06 < b["minVisibility"]
        and current["loss"] > alternative["loss"]
        and all(
            current["quality"][key] <= alternative["quality"][key]
            for key in ("beauty", "spatial")
        )
        and abs(b["coverage"] - b["densityTarget"])
        <= abs(a["coverage"] - a["densityTarget"]) + 0.03
    )


def choose(records):
    if not all(r["quality"]["mode"] == "vision" for r in records):
        return rank(records)
    for r in records:
        q = r["quality"]
        # Occupancy remains a soft target. Occluded landmarks retain a separate cost.
        r["loss"] = round(
            0.36 * r["pixelLoss"]
            + 0.18 * len(r["measurements"]["hiddenLandmarks"])
            + 0.004 * (100 - q["spatial"])
            + 0.006 * (100 - q["beauty"]),
            5,
        )
    incumbent = 0
    for j, r in enumerate(records[1:], 1):
        match = r.get("comparison") or {}
        verdict = match.get("preferred")
        bias = 0.04 if verdict == incumbent + 1 else -0.04 if verdict == j + 1 else 0
        previous = records[incumbent]
        if dominated(r, previous):
            continue
        if dominated(previous, r) or r["loss"] + bias < previous["loss"]:
            incumbent = j
    return incumbent


def coordinate(run, root, source, text, review, adjust, step, comparison):
    """Dispatch an actual scoped facade task and preserve all unassigned districts."""
    from wb.common import uid
    from wb.composition.flow import propose

    from . import plan

    orders = review.get("orders", [])
    ds = source["districts"]
    zone = next((r["zone"] for r in orders if r["agent"] == "E"), orders[0]["zone"])
    x, y = dict(
        center=(50, 50),
        north=(50, 85),
        south=(50, 15),
        east=(85, 50),
        west=(15, 50),
        all=(50, 50),
    )[zone]
    idx = min(
        range(len(ds)),
        key=lambda k: (ds[k]["center"][0] - x) ** 2 + (ds[k]["center"][1] - y) ** 2,
    )
    ctx = dict(
        intent=text,
        orders=orders,
        issue=review["priority"],
        revision=review["revision"],
        comparison=comparison,
    )
    if "relief" in source and any(r["agent"] == "B" for r in orders):

        def shape(v):
            fields(v, "shoulder")
            require(number(v["shoulder"], 0.74, 1.55), "山肩宽度越界")
            return v["shoulder"]

        adjust["shoulder"] = propose(
            run,
            "B",
            "propose",
            "针对图像中的山势与街区问题调整山肩展宽比例。只给 shoulder 一个字段，0.74至1.55，越大坡面越宽。",
            dict(ctx, terrain=source["relief"]["terrain"]),
            shape,
            alternative=lambda _: 1,
        )
    task = run.part(
        root, "world", "revision" + str(step), "按画面反馈修订 " + ds[idx]["name"]
    )
    styles = list(source["styles"])
    designs = list(source.get("envelopes", []))

    def handoff(t, i):
        scope = next(iter(t.scope))
        result = styles[i]
        if designs and designs[i]:
            from . import envelope

            guides = source.get("handbook", {}).get("guides", {}).values()
            skill = [
                v["guide"]
                for v in guides
                if v["level"] == "场景" or v["subject"] == ds[i]["name"] + "常规建筑"
            ]

            def check(reply):
                updated = envelope.validate(reply, False)
                require(updated, "不得丢弃已建翼楼")
                if source.get("settlement"):
                    envelope.traditional(updated)
                return updated

            designs[i] = propose(
                run,
                "E",
                "build",
                envelope.GUIDE
                + " 依据复查意见修订该区实际体量与屋顶，保留本区技能和其他区外观。",
                dict(
                    ctx,
                    current=designs[i],
                    district=ds[i],
                    style=styles[i],
                    skills=skill,
                    colors=sorted(plan.COLORS),
                ),
                check,
                t,
                alternative=lambda _: designs[i],
            )
            result = dict(style=result, envelopes=designs[i])
        run.deliver(t, t.brief(), {scope: result}, uid())

    if source.get("settlement"):
        handoff(task, idx)
        return dict(source, envelopes=designs)

    def facade(v):
        height = v.pop("heightScale", 1.0)
        spacing = v.pop("spacingScale", 1.0)
        require(
            number(height, 0.5, 1.25) and number(spacing, 0.72, 1), "片区调整量超限"
        )
        style = plan.facade(v)
        adjust.update(sector=[x, y], heightScale=height, spacingScale=spacing)
        return style

    styles[idx] = propose(
        run,
        "E",
        "build",
        plan.FACADE
        + " 根据 Q 实际画面建议重新设计本区。注意屋面、色调和轮廓协调，避免与地标争夺视线。另加 heightScale 与 spacingScale 分别表示目标附近背景建筑高度和宽深倍率，范围0.5至1.25和0.72至1。可降低遮挡或留出林带。",
        dict(ctx, district=ds[idx], current=styles[idx]),
        facade,
        task,
        alternative=lambda _: styles[idx],
    )
    handoff(task, idx)
    adjust["target"] = idx
    run.log(
        "district_revision", step=step, orders=orders, district=idx, style=styles[idx]
    )
    if source.get("relief", {}).get("districtVersion"):
        targets = [idx]
        for order in orders:
            if order["agent"] != "E":
                continue
            zone = order["zone"]
            dest = dict(
                north=(50, 85),
                south=(50, 15),
                east=(85, 50),
                west=(15, 50),
                center=(50, 50),
                all=(50, 50),
            )[zone]
            other = min(
                range(len(ds)),
                key=lambda k: sum((a - b) ** 2 for a, b in zip(dest, ds[k]["center"])),
            )
            if other in targets or len(targets) >= 2:
                continue
            extra = run.part(
                root, "world", "secondary" + str(step), "协同修订 " + ds[other]["name"]
            )
            styles[other] = propose(
                run,
                "E",
                "build",
                plan.FACADE
                + " 按指定分区指令重塑屋顶轮廓、体量和光色，对照邻区，避免抢占主地标。",
                dict(
                    ctx,
                    order=order,
                    district=ds[other],
                    current=styles[other],
                    neighbor=styles[idx],
                ),
                plan.facade,
                extra,
                alternative=lambda _, k=other: styles[k],
            )
            handoff(extra, other)
            targets.append(other)
        adjust["facadeTargets"] = targets
    return dict(source, styles=styles, **(dict(envelopes=designs) if designs else {}))
