"""Journey-1. Explicit first-floor relations, WIR-C2 local ENU metres."""

from . import activity_space
from .common import Invalid, fields, require

VERSION = "Journey-1"
PLAN = """作为规划负责人，只提取原话明确要求的首层分区方位，以及从南入口走到某活动前必须经过的中间区域。不要推断未要求的关系。只交 {"zones":[{"name":"原文中的具体区域名","quote":"含该区域方位的连续原句","sides":["north"]}],"routeQuote":"覆盖原始行走顺序和终点的原文","via":[{"quote":"原文途经区域名","kind":"cross"}],"destination":"与一个 zones.name 相同的最终活动所在室"}。
zones 逐室列明确方位或行程目的房间。name 要是引文的连续子串，包含开敞区域、休息区等有明确方位的区域，不限于封闭房间。sides 用 north 后排、south 前排、west 从南向内的左方、east 右方，复合方位可两项，同句并列的共用方位要覆盖每间房。只指定行程终点而无方位时 sides 为空。不把独立、靠墙、门向或陈设方位当成房间方位。
via 按原话行走顺序，只列指定必经的中间区域，不重复起点和目的室。cross 为两排房间之间的共享走廊，entry 为南门内正对的共享入口段，其他特定房间或无法表达的区域用 unsupported。不能用一个共享段冒充另一种区域。没有明确必经区域时 via=[]、routeQuote 和 destination 都为空串，不能给普通到达或方位描述附加途经要求。两种要求均无时 zones 也为空。"""
RESERVE = """你是分区协调员 D。结合规划、净宽深、入口和各实际活动，向首层负责人提出共享区域与邻区的布局要求。独立对照原文逐一核查 zones，特别检查未单独分室的开敞区域，明确方位但漏列的首层区域填 add，项目为 {"name":"连续区域原名","quote":"含方位和该名的连续原文","sides":["east"]}，无遗漏用空数组。不能追加推测或重复区域。via 里的共享通道不是目的室，不要再放入 add。仅交 {"add":[],"shared":[],"proposal":"说明如何保留临接面、入口路径和分区方位，列明冲突","decision":"accept"}。shared 只列 spaces 中确实与 via 共享通道相同且不需独立分室的 name，沿用原名，绝不释放独立房、目标房或有专用设备的空间。横向公共通道由 north 和 south 两排之间自动预留1.8米，不另建同名房间。若方向冲突或无表达能力，decision=decline 并给出原因，不删用户要求。"""
BIND = """作为首层布局负责人，根据用户原文、规划和实际分室，把每个 zones.name 绑定至当前 rooms 中唯一的 id。只交 {"bindings":{"区域原名":"实际id"},"reason":"对照方位、开口和实物说明是否能满足布局要求"}。名称只协助识别，缺少对应室请将该值置为空串，不能拿邻室替代。共享通道由几何核查，不能用房名充数。"""
REVISE = """你负责修订首层分区。按 conflict 中实际边界、用户原话和协调提议重新决定一次房间分排、顺序和尺寸份额。保持原有每室活动、独立性、设备、颜色、层数、总尺寸及方位要求，不得把走廊做成普通房。只交 {"floors":[{"level":1,"north":[["原房名",4,"oak","paired",["desk"],[1],"door"]],"south":[]}]} 或 {"keep":"不能修订的依据"}。north 为北排、south 为南排，排内西至东。南排两室在入口左右，双排之间自动保留1.8米横廊。保留原稿全部房间，existing 给出实际边界和各室不可丢失的数据。自行分配1至10的面积权重，含 equipment 时在开口后补交第八项原值。"""


def validate(plan, text):
    fields(plan, "zones routeQuote via destination")
    zones, via = plan["zones"], plan["via"]
    require(
        isinstance(zones, list)
        and len(zones) <= 8
        and isinstance(via, list)
        and len(via) <= 6,
        "空间条目无效",
    )
    names = set()
    for index, z in enumerate(zones):
        fields(z, "name quote sides")
        name = z["name"]
        sides = z["sides"]
        require(
            isinstance(name, str)
            and name.strip()
            and name not in names
            and isinstance(z["quote"], str)
            and name in z["quote"]
            and z["quote"] in text
            and isinstance(sides, list)
            and all(v in ("north", "south", "east", "west") for v in sides)
            and (sides or name == plan["destination"]),
            f"zones[{index}] 名称、方位或原文依据无效。只列首层，非行程终点须有明确方位。核对所有行并保留有效内容。",
        )
        names.add(name)
    quote = plan["routeQuote"]
    require(
        isinstance(quote, str)
        and quote in text
        and isinstance(plan["destination"], str),
        "缺少原文",
    )
    if via:
        require(
            quote and plan["destination"] in names and plan["destination"] in quote,
            "必经路线须指定原文中的终点室",
        )
    else:
        require(not quote and not plan["destination"], "无途经要求时清空路线字段")
    for stage in via:
        fields(stage, "quote kind")
        require(
            isinstance(stage["quote"], str)
            and stage["quote"].strip()
            and stage["quote"] in quote
            and stage["kind"] in ("cross", "entry", "unsupported"),
            "必经区域缺少引文或类型无效",
        )


def log(run, task, event, **kw):
    run.log("journey_" + event, task=task.id, version=VERSION, localENU="m", **kw)


def reserve(run, task, text, study, bounds):
    spaces = study.get("spaces", [])
    ctx = dict(intent=text, boundsM=bounds)
    for attempt in range(2):
        answer = run.ask("A", "propose", PLAN, ctx)
        log(run, task, "proposal", reply=answer)
        try:
            validate(answer, text)
            break
        except Invalid as exc:
            if attempt:
                raise
            ctx = dict(ctx, error=str(exc), invalid=answer)
    if not answer["zones"] and not answer["via"]:
        return
    plan = dict(answer, version=VERSION, bindings={}, accepted=False)
    study["journey"] = plan
    reply = run.ask(
        "D",
        "propose",
        RESERVE,
        dict(ctx, spaces=spaces, plan=plan, requirements=study.get("requirements", [])),
    )
    log(run, task, "reservation", reply=reply)
    fields(
        reply,
        "shared proposal decision add"
        if isinstance(reply, dict) and "add" in reply
        else "shared proposal decision",
    )
    shared = reply["shared"]
    require(
        isinstance(shared, list) and all(isinstance(k, str) and k for k in shared),
        "共享区清单无效",
    )
    added = reply.get("add", [])
    require(isinstance(added, list), "补充区域必须为数组")
    if added:
        reviewed = dict(answer, zones=answer["zones"] + added)
        validate(reviewed, text)
        # A shared strip cannot simultaneously be an added enclosed destination.
        duplicated = [
            z
            for z in added
            if z["name"] in shared
            and any(
                v["kind"] in ("entry", "cross") and z["name"] == v["quote"]
                for v in plan["via"]
            )
        ]
        if duplicated:
            log(
                run,
                task,
                "conflict",
                ignored=duplicated,
                reason="同一共享边界不能再作为新增分室",
            )
        plan["zones"] = [z for z in reviewed["zones"] if z not in duplicated]
    # Room identity can be shortened by the independent room brief. Bind only
    # an unambiguous common literal from both original citations. Never infer a position.
    aliases = {}
    for z in plan["zones"]:
        name = z["name"]
        labels = [
            s["name"]
            for s in spaces
            if s["level"] == 1
            and s["name"] in name
            and s["name"] in s.get("quote", "")
            and s.get("quote", "") in text
        ]
        if len(labels) == 1 and labels[0] != name:
            aliases[name] = labels[0]
    if aliases:
        plan["roomLabels"] = aliases
        log(run, task, "identity", labels=aliases)
    require(
        reply["decision"] in ("accept", "decline")
        and isinstance(reply["proposal"], str),
        "分区协调回复无效",
    )
    plan["proposal"] = reply["proposal"][:500]
    if reply["decision"] == "decline":
        return
    for name in shared:
        matches = [s for s in spaces if s["name"] == name]
        if not matches and any(
            name == v["quote"] and v["kind"] != "unsupported" for v in plan["via"]
        ):
            continue
        require(
            len(matches) == 1
            and matches[0]["level"] == 1
            and not matches[0]["separate"]
            and matches[0].get("count", 1) == 1
            and name not in [z["name"] for z in plan["zones"]]
            and any(
                v["kind"] != "unsupported" and name in v["quote"] for v in plan["via"]
            )
            and not any(
                r.get("room") == name
                for r in study.get("requirements", []) + study.get("capacity", [])
            ),
            "禁止将已指定活动、独立室或非途经区域让作共享通道",
        )
    for stage in plan["via"]:
        if stage["kind"] == "unsupported":
            continue
        protected = [
            s["name"]
            for s in spaces
            if s["level"] == 1 and s["separate"] and s["name"] in stage["quote"]
        ]
        if protected:
            log(
                run,
                task,
                "conflict",
                ignored=stage,
                reason="途经独立室不能用公共通道代替",
                protected=protected,
            )
            plan["conflict"] = "途经独立室不能用公共通道代替"
            return
    if shared:
        study["spaces"] = [s for s in spaces if s["name"] not in shared]
    plan.update(accepted=True, shared=shared)


def region(rows):
    rooms = [r for r in rows if "entrySlots" not in r]
    gap = activity_space.cross_passage(rooms)
    regions = {}
    if gap and gap["gapM"] > 0:
        low, high = gap["yM"]
        north = [r["boundsM"] for r in rooms if not r.get("northDoor")]
        south = [r["boundsM"] for r in rooms if r.get("northDoor")]
        regions["cross"] = [
            min(b[0] for b in north),
            low,
            max(b[2] for b in north),
            high,
        ]
        west = max([b[2] for b in south if b[2] <= 0], default=-0.9)
        east = min([b[0] for b in south if b[0] >= 0], default=0.9)
        if all(b[2] <= west or b[0] >= east for b in south):
            regions["entry"] = [west, min(b[1] for b in south), east, low]
    return rooms, regions


def boundaries(plan, rows):
    rooms, regions = region(rows)
    by_id = {r["id"]: r for r in rooms}
    missing = []
    checked = []
    if not plan["accepted"]:
        missing.append(plan.get("conflict", "分区提议未获确认"))
    for stage in plan["via"]:
        if stage["kind"] not in regions:
            missing.append("没有可核查的共享边界 " + stage["quote"])
    for z in plan["zones"]:
        key = plan["bindings"].get(z["name"])
        room = by_id.get(key)
        if not room:
            missing.append("缺少区域绑定 " + z["name"])
            continue
        x, y, u, v = room["boundsM"]
        gap = regions.get("cross")
        conditions = dict(
            north=y >= gap[3] if gap else y >= 0,
            south=v <= gap[1] if gap else v <= 0,
            east=x >= 0,
            west=u <= 0,
        )
        failed = [k for k in z["sides"] if not conditions[k]]
        checked.append(
            dict(
                zone=z["name"],
                id=key,
                boundsM=room["boundsM"],
                required=z["sides"],
                failed=failed,
            )
        )
        if failed:
            missing.append(key + " 方位不符 " + ",".join(failed))
    return dict(regionsM=regions, zones=checked, issues=missing)


def bind(run, task, plan, rows):
    rooms = [
        {k: r.get(k) for k in ("name", "id", "boundsM", "opening", "fixture", "suite")}
        for r in rows
        if "entrySlots" not in r
    ]
    reply = run.ask("E", "propose", BIND, dict(plan=plan, rooms=rooms), task)
    log(run, task, "bindings", reply=reply, rooms=rooms)
    fields(reply, "bindings reason")
    ids = reply["bindings"]
    if isinstance(ids, dict):
        ids = {
            k: v
            for k, v in ids.items()
            if not (k in plan.get("shared", []) and v == "")
        }
    require(
        isinstance(ids, dict) and set(ids) == {z["name"] for z in plan["zones"]},
        "分区绑定不完整",
    )
    bound = {}
    for name, key in ids.items():
        require(
            isinstance(key, str) and (not key or key not in bound.values()),
            "不能合并不同的指定分区",
        )
        if key:
            require(
                any(r["id"] == key for r in rooms),
                "区域编号与原室不符",
            )
            labels = (name, plan.get("roomLabels", {}).get(name))
            if any(r["id"] == key and r["name"] in labels for r in rooms):
                bound[name] = key
            else:
                log(
                    run,
                    task,
                    "conflict",
                    ignored=key,
                    reason="编号与原区域标签不符 " + name,
                )
    plan["bindings"] = bound
    result = boundaries(plan, rows)
    log(run, task, "layout", measurement=result)
    return result


def recheck_layout(run, task, plan, batch, check):
    from collections import Counter
    from copy import deepcopy

    def inventory(rows):
        return Counter(
            (
                r["name"],
                r.get("opening"),
                r.get("color"),
                r["fixture"],
                tuple(r.get("suite", [])),
                tuple(r.get("quantities", [])),
                str(r.get("equipment")),
            )
            for r in rows
            if "entrySlots" not in r
        )

    before = batch["level1"]
    try:
        conflict = bind(run, task, plan, before)
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        conflict = boundaries(plan, before)
        conflict["issues"].append(str(exc)[:180])
        log(run, task, "layout", measurement=conflict)
    if not conflict["issues"] or not plan["accepted"]:
        log(
            run,
            task,
            "resolution",
            decision="accept" if not conflict["issues"] else "decline",
            issues=conflict["issues"],
        )
        return batch
    existing = [
        {
            k: r[k]
            for k in (
                "id",
                "name",
                "boundsM",
                "color",
                "arrangement",
                "fixture",
                "suite",
                "quantities",
                "opening",
                "equipment",
            )
            if k in r
        }
        for r in before
        if "entrySlots" not in r
    ]
    reply = run.ask(
        "E",
        "propose",
        REVISE,
        dict(plan=plan, conflict=conflict, existing=existing),
        task,
    )
    log(run, task, "revision", reply=reply)
    if isinstance(reply, dict) and "keep" in reply:
        log(
            run,
            task,
            "resolution",
            decision="decline",
            issues=conflict["issues"],
            reason=reply["keep"],
        )
        return batch
    try:
        candidate = check(deepcopy(reply), feasible=[])
        require(
            inventory(candidate["level1"]) == inventory(before),
            "修订改变已分配的空间或陈设",
        )
        revised = dict(plan, bindings={})
        after = bind(run, task, revised, candidate["level1"])
        require(not after["issues"], "修订仍有冲突 " + "、".join(after["issues"]))
        plan["bindings"] = revised["bindings"]
        log(run, task, "resolution", decision="revise", before=conflict, after=after)
        return candidate
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        log(run, task, "resolution", decision="decline", reason=str(exc)[:300])
        return batch


def visits(path, rectangles, width):
    """Positive travel in the interior of a region, measured along each segment."""
    margin = width / 2 + 1e-5
    spans = []
    for name, (x, y, u, v) in rectangles.items():
        distance = 0.0
        last = None
        for p, q in zip(path, path[1:]):
            length = abs(p[0] - q[0]) + abs(p[1] - q[1])
            require(p[0] == q[0] or p[1] == q[1], "只支持正交通行路径")
            if not length:
                continue
            i = 0 if p[0] != q[0] else 1
            a, b = (x, y)[i] + margin, (u, v)[i] - margin
            f, h = (x, y)[1 - i] + margin, (u, v)[1 - i] - margin
            lo = max(min(p[i], q[i]), a)
            hi = min(max(p[i], q[i]), b)
            if f < p[1 - i] < h and hi > lo:
                start = distance + min(abs(lo - p[i]), abs(hi - p[i]))
                end = start + hi - lo
                if last and abs(last["exitM"] - start) < 1e-7:
                    last["exitM"] = end
                else:
                    last = dict(region=name, enterM=start, exitM=end)
                    spans.append(last)
            distance += length
    for span in spans:
        span.update(
            travelM=round(span["exitM"] - span["enterM"], 5),
            enterM=round(span["enterM"], 5),
            exitM=round(span["exitM"], 5),
        )
    return sorted(spans, key=lambda v: v["enterM"])


def inspect(plan, rows, route=None):
    result = boundaries(plan, rows)
    issues = result["issues"]
    result.update(
        version=VERSION,
        localENU="m",
        routeQuote=plan["routeQuote"],
        required=[v["kind"] for v in plan["via"]],
        routeStatus="notRequired",
    )
    if plan["via"]:
        target = plan["bindings"].get(plan["destination"])
        result.update(
            routeStatus="unverified",
            destination=target,
            ordinaryReached=bool(route and route.get("routeVerified")),
        )
        room = next((r for r in rows if r["id"] == target), None)
        if (
            not room
            or not route
            or not route.get("routeVerified")
            or not route.get("pathM")
        ):
            issues.append("缺少通往指定终点的连续实测路径")
        elif not route.get("target", "").startswith(target + "/") or not route[
            "request"
        ]["surface"].startswith(route["target"] + "/"):
            issues.append("所测使用面不属于指定目的室")
        else:
            width = route["request"]["widthM"]
            path = route["pathM"]
            stages = visits(
                path, {**result["regionsM"], target: room["boundsM"]}, width
            )
            result.update(
                visits=stages, widthM=width, surface=route["request"]["surface"]
            )
            others = {
                r["id"]: r["boundsM"]
                for r in rows
                if r["id"] != target and "entrySlots" not in r
            }
            # The primary Access trace already excludes other rooms with the full body.
            if visits(path, others, 0):
                issues.append("路径借道非目标房间")
            order = [*result["required"], target]
            passed = [
                s["region"]
                for s in stages
                if s["travelM"] >= 0.1 and s["region"] in order
            ]
            if passed != order:
                issues.append("未按序进入并经过指定区域")
            if (
                not stages
                or stages[-1]["region"] != target
                or abs(stages[-1]["exitM"] - route["lengthM"]) > 1e-4
            ):
                issues.append("终点站位未完整落入指定室")
            if not issues:
                result["routeStatus"] = "verified"
    result["passed"] = not issues
    return result


def attach(c, focus, route):
    if focus.get("journey"):
        route["journey"] = inspect(focus["journey"], c.subdivision["level1"], route)
    return route


def finish(run, task, study, c, asset, review):
    plan = study.get("journey")
    if not plan:
        return review
    review = dict(review or {})
    result = inspect(plan, c.subdivision["level1"], review.get("access"))
    review["journey"] = result
    log(run, task, "final", assetHash=asset.id, result=result)
    return review


def failure(records):
    return [
        r["building"] + " · 首层硬约束未证实 · " + "、".join(r["journey"]["issues"])
        for r in records
        if "journey" in r and not r["journey"]["passed"]
    ]
