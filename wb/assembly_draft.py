"""AssemblyDraft-1. Local X right, Y toward wall and Z up, metres. No WIR writes."""

from . import assembly_layout
from .common import Invalid, canonical, digest, fields, number, require

VERSION = "AssemblyDraft-1"
CRITERIA = """从用户原话提取本次缺失物件及其明确点名的可见特征。按物件本身、各个部位或造型要求分列，多个并列特征各自一项，严格复制原话连续片段。不要漏掉数量、相对方向、材质等明示细节。不要包含其他房间、行走路线或设计师自选的构造。只交 {"quotes":["原话连续片段"]}，1到8项。"""
CHECK = """逐项检查实物。仅据匿名观察、照片及 localM 的真实几何归因，不可从需求反推存在。localM 依次为横向及纵向中心、底高、宽、深、顶高，纵向朝墙为正，米。每个零件都是实心长方体。materials 是同序材料。按 quotes 原顺序逐条交 {"checks":[{"ids":[构件编号],"reason":"实物依据及限制"}]}。按从1起的实物编号指出直接证明该项的部位。只看到外壳、标牌、方块却辨认不出使用特征，或部件数量、结构、方位、材质不符时 ids 必须为空。"""
PARAMETERS = ("name", "on", "face", "u", "v", "w", "d", "h", "material")
CORE = (
    assembly_layout.DESIGN.replace("3至24", "3至5")
    + """
现在只构造最小主体和直接功能件，共3至5件。先确保贴合与尺度成立。之后有独立的添加、调整、撤回和试建工具。不要一次提交全部附件。超出场地禁止试建。"""
)
ACTIONS = {
    "inspect": '读取较早稿的实测结果 {"tool":"inspect","draft":草稿编号,"reason":"需要核实什么"}。不改变任何稿件。',
    "attach": '单件改挂 {"tool":"attach","draft":草稿编号,"part":"子件名","parent":"新父件名","face":"front","u":0,"v":0,"reason":"实际接触关系"}。从 names 复制同稿唯一名称，父件需排在子件之前。贴面和靠位作用在新父件上，子件尺寸不变。',
    "resize": '单件改尺寸 {"tool":"resize","draft":草稿编号,"part":"件名","axis":"h","valueM":新尺寸米,"reason":"依据"}。axis 只填 w、d 或 h。',
    "append": '新增1至4件 {"tool":"append","draft":草稿编号,"mounts":[["名称",父件编号,"front",u,v,w,d,h,"材料"]],"reason":"补足何种特征"}。',
    "array": '同面重复构件 {"tool":"array","draft":草稿编号,"row":["名称",父件编号,"front",u,v,w,d,h,"材料"],"axis":"u","count":数量,"start":首靠位,"end":尾靠位,"reason":"形态依据"}。沿指定 u 或 v 轴等距追加2至12件，覆盖原行该轴靠位。自行选择轴和两端，不能穿插。',
    "edit": '局改 {"tool":"edit","draft":草稿编号,"change":[{"id":编号,"on":新父件编号,"face":"front"}],"remove":[],"reason":"实际修订"}。change 每项只交变化的 on、face、u、v、w、d、h 字段及 id。撤销自拟件用 remove 编号数组，子件须一起移除或重新挂接。',
    "build": '送审已满足原话的有效稿 {"tool":"build","draft":可送审编号,"reason":"为何可辨且能使用"}。',
    "stop": '无法满足时 {"tool":"stop","reason":"仍缺什么"}。',
}
STEP = """你是装配设计者。只选一个 nextTools 中开放的操作和它所列的草稿编号。若有 rejectedTrial，按其真实缺口继续构造，不可仅依靠部件名称。编号从1起，父件须在先。每稿最多24件。
实心件，不可假设空腔。局部 X 向右、Y 向墙、Z 向上。米制宽深高 w d h。top/bottom 沿 XY，front/back 沿 XZ，left/right 沿 YZ。面内 u v 为 -1 到 1 靠位，0 居中。贴面外伸，厚度不能侵入别件。父件变动带动子件。余量按所在场地，未扣相邻物。lockedPairs 只改 u/v 不可能分开，须实改尺寸、父件、面或删除附件。diff 是已生效的真实差异。改动说明不改变几何。"""


def criteria(run, task, intent, gap):
    reply = run.ask("Q", "assess", CRITERIA, dict(intent=intent, gap=gap))
    fields(reply, "quotes")
    quotes = reply["quotes"]
    require(
        isinstance(quotes, list)
        and 1 <= len(quotes) <= 8
        and all(isinstance(q, str) and q.strip() and q in intent for q in quotes)
        and len(set(quotes)) == len(quotes),
        "实物特征未逐项绑定用户原文",
    )
    run.log("draft_criteria", task=task.id, version=VERSION, quotes=quotes)
    return quotes


def check_features(run, task, step, quotes, data, paths, frame):
    detail = data["detail"]
    require(
        len(paths) == len(detail["localM"]) == len(detail["boxesM"]),
        "实物构件数量不一致",
    )
    context = dict(
        quotes=quotes,
        localM=detail["localM"],
        materials=[b[-1] for b in detail["boxesM"]],
        blind=data["blind"],
    )
    reply = run.ask(
        "Q",
        "assess",
        CHECK,
        context,
        images=[frame] if getattr(run.model, "vision", False) else None,
    )
    checks = (
        reply.get("checks")
        if isinstance(reply, dict) and set(reply) == {"checks"}
        else None
    )
    if not isinstance(checks, list) or len(checks) != len(quotes):
        # A missing row makes every positional mapping ambiguous.
        checks = [None] * len(quotes)
    result = []
    for q, row in zip(quotes, checks):
        try:
            fields(row, "ids reason")
            ids = row["ids"]
            require(
                isinstance(ids, list)
                and all(type(i) is int and 1 <= i <= len(paths) for i in ids)
                and len(set(ids)) == len(ids),
                "特征构件编号无效",
            )
            require(
                isinstance(row["reason"], str)
                and 0 < len(row["reason"].strip()) <= 400,
                "特征缺少有效依据",
            )
            result.append(
                dict(quote=q, paths=[paths[i - 1] for i in ids], reason=row["reason"])
            )
        except Invalid as exc:
            result.append(
                dict(quote=q, paths=[], reason="未证实 · " + str(exc), invalid=True)
            )
    run.log("draft_features", task=task.id, step=step, version=VERSION, checks=result)
    return result


def proposal_delta(before, after, removed=()):
    """Compare original IDs even when deletion compacts subsequent references."""
    kept = [i for i in range(1, len(before) + 1) if i not in removed]
    changes = []
    for new, old in enumerate(kept, 1):
        diff = {
            name: [a, b]
            for name, a, b in zip(PARAMETERS, before[old - 1], after[new - 1])
            if a != b
        }
        if diff or new != old:
            changes.append(dict(old=old, new=new, fields=diff))
    return dict(
        removed=list(removed),
        modified=changes,
        appended=list(range(len(kept) + 1, len(after) + 1)),
    )


def names(rows):
    """Unique author labels in this snapshot only. They never confer semantic credit."""
    labels = [row[0] for row in rows]
    return {name: i for i, name in enumerate(labels, 1) if labels.count(name) == 1}


def named_edit(rows, order):
    labels = names(rows)
    child = order.get("part")
    require(isinstance(child, str) and child in labels, "仅可用当前草稿中唯一的子件名")
    i = labels[child]
    if order["tool"] == "attach":
        fields(order, "tool draft part parent face u v reason")
        parent = order["parent"]
        require(
            isinstance(parent, str) and parent in labels and labels[parent] < i,
            "父件必须是同一草稿中排在子件之前的唯一名称",
        )
        change = dict(
            id=i, on=labels[parent], face=order["face"], u=order["u"], v=order["v"]
        )
    else:
        fields(order, "tool draft part axis valueM reason")
        require(order["axis"] in ("w", "d", "h"), "尺寸字段须为 w、d 或 h")
        change = {"id": i, order["axis"]: order["valueM"]}
    return assembly_layout.amend(
        rows, dict(change=[change], remove=[], reason=order["reason"])
    )


def inspect(rows, site, materials):
    """Evaluate exactly the submitted rows. Validity never implies semantic approval."""
    from .assembly import positions

    require(
        isinstance(rows, list)
        and all(isinstance(r, list) and len(r) == 9 for r in rows),
        "逐步装配每件须有9项",
    )
    limit = site["limitM"]
    parts, measured = assembly_layout.preview(rows, limit, materials, site)
    valid = not measured["outside"] and not measured["overlapsM"]
    if valid:
        positions(parts, limit)
    chains = {0: []}
    bodies = []
    for box in measured["boxesM"]:
        key = box["id"]
        chain = chains[key] = [*chains[box["parent"]], key]
        x, y, z, u, v, t = box["localBoundsM"]
        bodies.append(
            dict(
                chain=chain,
                boundsM=[x, y, z, u, v, t],
                remainingM=[
                    round(m, 6)
                    for m in (
                        x + limit[0] / 2,
                        limit[0] / 2 - u,
                        y + limit[1] / 2,
                        limit[1] / 2 - v,
                        z,
                        limit[2] - t,
                    )
                ],
            )
        )
    state = dict(
        valid=valid,
        bodies=bodies,
        **{k: v for k, v in measured.items() if k != "boxesM"},
    )
    # Equal geometry cannot become a different trial solely by relabelling it
    # or changing a ratio on an axis with zero slack.
    identity = digest(
        canonical([site, sorted([b["boundsM"], r[-1]] for b, r in zip(bodies, rows))])
    )
    return state, parts, identity


def revise(rows, order):
    tool = order.get("tool")
    if tool in ("attach", "resize"):
        return named_edit(rows, order)
    if tool == "array":
        fields(order, "tool draft row axis count start end reason")
        row, axis, n, a, b = (
            order[k] for k in ("row", "axis", "count", "start", "end")
        )
        require(
            isinstance(row, list)
            and len(row) == 9
            and type(row[1]) is int
            and 0 <= row[1] <= len(rows)
            and axis in ("u", "v")
            and type(n) is int
            and 2 <= n <= 12
            and n + len(rows) <= 24
            and number(a, -1, 1)
            and number(b, -1, 1)
            and a != b,
            "阵列需同一父面、2至12件及不同的首尾靠位，总数不超过24",
        )
        copies = []
        for i in range(n):
            piece = row.copy()
            piece[3 if axis == "u" else 4] = round(a + (b - a) * i / (n - 1), 9)
            copies.append(piece)
        return rows + copies
    if tool == "append":
        fields(order, "tool draft mounts reason")
        new = order["mounts"]
        require(isinstance(new, list) and 1 <= len(new) <= 4, "每步只追加1至4件")
        return rows + new
    fields(order, "tool draft change remove reason")
    require(tool == "edit", "未授权的草稿操作")
    return assembly_layout.amend(
        rows, {k: order[k] for k in ("change", "remove", "reason")}
    )


class Drafts:
    """Task-local snapshots. The agent explicitly selects the source of each edit."""

    def __init__(self, site, materials):
        self.site = site
        self.materials = materials
        self.states = {}
        self.identities = {}
        self.tried = set()
        self.latest_valid = None
        self.last_trial = None

    def record(self, rows, parent=0, removed=()):
        before = self.states[parent]["mounts"] if parent else []
        require(
            parent or isinstance(rows, list) and 3 <= len(rows) <= 5, "首稿只提交3至5件"
        )
        state, parts, identity = inspect(rows, self.site, self.materials)
        delta = proposal_delta(before, rows, removed)
        if parent:
            kept = [i for i in range(1, len(before) + 1) if i not in removed]
            delta["boundsChangedM"] = []
            for j, i in enumerate(kept, 1):
                old = self.states[parent]["bodies"][i - 1]["boundsM"]
                new = state["bodies"][j - 1]["boundsM"]
                if old != new:
                    delta["boundsChangedM"].append(
                        dict(old=i, new=j, fromM=old, toM=new)
                    )
        number = self.identities.get(identity)
        if number is not None:
            return dict(
                duplicateOf=number,
                diff=delta,
                valid=False,
                error="实际边界和材料与已有稿相同，未建立新稿。请改有效参数或选有效稿试建。",
            )
        if parent and not removed and len(rows) == len(before):
            changes = {k for d in delta["modified"] for k in d["fields"]}
            locked = self.states[parent]["lockedPairs"]
            if locked and changes <= {"u", "v"}:
                return dict(
                    valid=False,
                    diff=delta,
                    lockedPairs=locked,
                    error="同面冲突无法仅靠偏移解除，未建立新稿。请实改父件、贴面、尺寸或移除自拟件。",
                )
        ref = len(self.states) + 1
        self.identities[identity] = ref
        self.states[ref] = dict(
            parentDraft=parent, mounts=rows, parts=parts, geometry=identity, **state
        )
        if state["valid"]:
            self.latest_valid = ref
        return dict(
            draft=ref, parentDraft=parent, diff=delta, geometry=identity, **state
        )

    def control(self, order, final=False):
        require(
            isinstance(order, dict)
            and isinstance(order.get("reason"), str)
            and 0 < len(order["reason"].strip()) <= 400,
            "操作须说明原因",
        )
        tool = order.get("tool")
        if tool == "stop":
            fields(order, "tool reason")
            return dict(stop=True)
        ref = order.get("draft")
        require(type(ref) is int and ref in self.states, "草稿编号无效")
        source = self.states[ref]
        if tool == "build":
            fields(order, "tool draft reason")
            require(
                source["valid"] and ref not in self.tried, "只能选择未试建的有效草稿"
            )
            self.tried.add(ref)
            self.last_trial = ref
            return dict(build=ref, geometry=source["geometry"])
        require(not final, "最后一步只允许选择有效稿试建或停止")
        if tool == "inspect":
            fields(order, "tool draft reason")
            return dict(draft=ref, inspected=True, geometry=source["geometry"])
        require(
            tool not in ("append", "array") or source["valid"], "只能在有效稿上增补"
        )
        rows = revise(source["mounts"], order)
        return self.record(rows, ref, order.get("remove", []))

    def tools(self, final, recent=None):
        allowed = {}
        if not final:
            for tool, minimum in (("attach", 2), ("resize", 1)):
                choices = [
                    n
                    for n, s in self.states.items()
                    if len(names(s["mounts"])) >= minimum
                ]
                if choices:
                    allowed[tool] = choices
            for tool, minimum in (("append", 1), ("array", 2)):
                bases = [
                    n
                    for n, s in self.states.items()
                    if s["valid"] and len(s["mounts"]) + minimum <= 24
                ]
                if bases:
                    allowed[tool] = bases
            allowed["edit"] = list(self.states)
            older = [n for n in self.states if n not in (recent, self.latest_valid)]
            if older:
                allowed["inspect"] = older
        build = [
            n for n, s in self.states.items() if s["valid"] and n not in self.tried
        ]
        if build:
            allowed["build"] = build
        allowed["stop"] = True
        return allowed

    def context(self, recent):
        result = {}
        for ref in dict.fromkeys([recent, self.latest_valid]):
            if ref is None:
                continue
            state = self.states[ref]
            snapshot = result[str(ref)] = {
                k: v for k, v in state.items() if k not in ("parts", "geometry")
            }
            snapshot["names"] = names(state["mounts"])
            # Keep full measurements in the event log. Large collision lists
            # must not crowd out the parent chain or the last valid snapshot.
            for key in ("overlapsM", "lockedPairs", "freeUV", "blockedFaces"):
                if len(snapshot[key]) > 12:
                    snapshot[key + "Count"] = len(snapshot[key])
                    snapshot[key] = snapshot[key][:12]
        return dict(
            recent=recent,
            lastValid=self.latest_valid,
            lastTrial=self.last_trial,
            history=[
                dict(
                    draft=n,
                    parent=s["parentDraft"],
                    count=len(s["mounts"]),
                    valid=s["valid"],
                )
                for n, s in self.states.items()
            ],
            snapshots=result,
            available=[
                n for n, s in self.states.items() if s["valid"] and n not in self.tried
            ],
            tried=sorted(self.tried),
        )


def draft(run, task, step, brief, proposal, site, book):
    """Bounded E tool dialogue. No implicit adoption, trimming, or re-placement."""

    def log(event, **data):
        run.log("draft_" + event, task=task.id, step=step, version=VERSION, **data)

    rejected = None
    if not book.states:
        require(
            isinstance(proposal["name"], str)
            and 0 < len(proposal["name"].strip()) <= 32,
            "新组名称无效",
        )
        feedback = book.record(proposal["mounts"])
        log("core", site=site, mounts=proposal["mounts"], result=feedback)
        recent = feedback["draft"]
    else:
        recent = book.last_trial or max(book.states)
        error = brief.get("error", "上一试建未获采纳")
        if isinstance(error, dict):
            check = error.get("fieldCheck") or {}
            error = dict(
                decision=error.get("decision"),
                verdict=error.get("verdict"),
                lost=check.get("lost"),
                features=check.get("features"),
                route=check.get("access", {}).get("status"),
                blockedBy=error.get("detail", {}).get("blockedBy"),
                blind=error.get("blind"),
                rebind=check.get("reason"),
            )
        rejected = error
        feedback = {}
    budget = 7 if step == 1 else 6
    failures = set()
    for turn in range(1, budget + 1):
        run.check()
        allowed = book.tools(turn == budget, recent)
        if list(allowed) == ["stop"]:
            break
        context = dict(
            intent=brief["intent"],
            gap=brief["gap"],
            materials=brief["materials"],
            criteria=brief.get("criteria"),
            site=site,
            nextTools=allowed,
            rejectedTrial=rejected,
            attemptsLeft=budget - turn + 1,
            remainingOrder="left right front back bottom top (m)",
            previous={
                k: v
                for k, v in feedback.items()
                if k in ("error", "duplicateOf", "diff", "draft")
            },
            **book.context(recent),
        )
        guide = STEP + "\n" + "\n".join(ACTIONS[k] for k in allowed)
        reply = run.ask("E", "propose", guide, context, task)
        key = (
            canonical({k: v for k, v in reply.items() if k != "reason"})
            if isinstance(reply, dict)
            else b""
        )
        if key in failures:
            log("stalled", turn=turn, order=reply, reason="无效请求重复，保留原稿")
            return None
        try:
            if isinstance(reply, dict) and reply.get("tool") == "inspect":
                require(
                    reply.get("draft") in allowed.get("inspect", []),
                    "此稿已在当前测量中或不可查看",
                )
            feedback = book.control(reply, final=turn == budget)
        except Invalid as exc:
            feedback = dict(error=str(exc)[:240])
        if feedback.get("error"):
            failures.add(key)
        log(
            "operation",
            turn=turn,
            order=reply,
            nextTools=allowed,
            result=feedback,
            lastValid=book.latest_valid,
        )
        if feedback.get("stop"):
            return None
        if "build" in feedback:
            chosen = book.states[feedback["build"]]
            return dict(proposal, mounts=chosen["mounts"]), chosen["parts"]
        recent = feedback.get("draft", recent)
    log("expired", lastValid=book.latest_valid)
    return None
