"""DraftConflict-1. Single local contact decisions, metres in assembly XYZ."""

from . import assembly_faces, assembly_layout
from .common import Invalid, fields, require

VERSION = "DraftConflict-1"
DECIDE = """处理当前稿的一处实测冲突。对照原话、目标特征和受影响部件，只交 {"pick":"一个引用","reason":"选择的形态和功能依据"}。从 options 中自行选一个 ref，目录无优先级，不能合并。centerShiftM 是局部 XYZ 位移，向右、向墙、向上为正。change 为实际生效指令，slide 移动一支，layer 在原方向错层，attach 更换贴装面，after 为执行后实际相对位置及间距，resize 改一轴尺寸，left 是全稿剩余冲突和越界数。不能因冲突消失就假定功能满足。交叉构件应考虑保留交叉外形同时在厚度上分层。若无法保持要求，可选 back 退回列出的有效稿，或选 stop。也可另提局改，改交 {"change":[{"id":件号,"on":新父件号,"face":"贴装面"}],"reason":"根据"}，只列实改参数，不删件。mounts 每行依次是名称、在先父件号、贴装面、u、v、w、d、h、材料。面内 u v 为 -1 至 1，尺寸为米。"""


def conflicts(state):
    return {tuple(row[:2]) for row in state["overlapsM"]} | {
        (row[0],) for row in state["outside"]
    }


def relation(state, focus, changed):
    """Report actual separation along each non-overlapping axis, including touches."""
    if len(focus) == 1:
        return []
    peer = next(i for i in focus if i != changed)
    a, b = (state["bodies"][i - 1]["boundsM"] for i in (changed, peer))
    result = []
    for k, (negative, positive) in enumerate(
        (("左侧", "右侧"), ("前方", "后方"), ("下方", "上方"))
    ):
        for gap, side in ((b[k] - a[k + 3], negative), (a[k] - b[k + 3], positive)):
            if gap >= -1e-6:
                result.append(
                    dict(
                        position=f"件{changed}在件{peer}{side}",
                        gapM=round(max(0, gap), 6),
                    )
                )
    return result


def proposals(state, focus):
    """Enumerate local degrees of freedom, never recurse or rank the resulting poses."""
    mounts = state["mounts"]
    if len(focus) == 2:
        lower, upper = focus
        _, parent, original, u, v, *_ = mounts[upper - 1]
        if parent != lower:
            for face in assembly_faces.AXES:
                yield (
                    "layer" if face == original else "attach",
                    dict(id=upper, on=lower, face=face, u=0, v=0),
                )
        # Crossed branches may touch more than one bar. Keep their authored
        # alignments as explicit alternatives on the parallel support faces.
        candidates = [
            i for i, j, *_ in state["overlapsM"] if j == upper and i != parent
        ]
        for i in candidates[:3]:
            yield "layer", dict(id=upper, on=i, face=original, u=u, v=v)
    for row in state["freeUV"]:
        if row["id"] not in focus:
            continue
        for axis in ("u", "v"):
            for a, b in row[axis][:3]:
                yield "slide", {"id": row["id"], axis: round((a + b) / 2, 9)}
    for row in state["tangentLimits"]:
        if {row["id"], row["against"]} == set(focus):
            yield "resize", {"id": row["id"], row["field"]: row["maxAtCenterM"]}
    if len(focus) == 1:
        i = focus[0]
        box = state["bodies"][i - 1]
        normal = assembly_faces.AXES[mounts[i - 1][2]][0]
        for k in range(3):
            over = -min(box["remainingM"][2 * k : 2 * k + 2])
            if over > 0:
                size = mounts[i - 1][k + 5] - over * (1 if k == normal else 2)
                if size >= 0.012:
                    yield "resize", {"id": i, "wdh"[k]: round(size, 6)}


def measure(book, ref):
    state = book.states[ref]
    issue = state["overlapsM"] or state["outside"]
    require(issue, "当前草稿没有几何冲突")
    focus = tuple(issue[0][: 2 if state["overlapsM"] else 1])
    remaining = conflicts(state) - {focus}
    seen = set()
    options = []
    # A return to this snapshot can remove previously tried alternatives.
    # Never recycle a filtered option's label within the same draft.
    for ordinal, (kind, change) in enumerate(proposals(state, focus)):
        try:
            rows = assembly_layout.amend(
                state["mounts"], dict(change=[change], remove=[], reason="预检")
            )
            check = book.record(rows, ref, commit=False)
        except Invalid:
            continue
        if check.get("error") or check["geometry"] in seen:
            continue
        if not conflicts(check) <= remaining:
            continue
        i = change["id"]
        moved = check["diff"]["boundsChangedM"]
        if not any(m["old"] == i for m in moved):
            continue
        origin = state["bodies"][i - 1]["boundsM"]
        target = check["bodies"][i - 1]["boundsM"]
        shift = [
            round((target[j] + target[j + 3] - origin[j] - origin[j + 3]) / 2, 6)
            for j in range(3)
        ]
        seen.add(check["geometry"])
        options.append(
            dict(
                ref=f"{ref}{chr(65 + ordinal)}",
                kind=kind,
                change=change,
                centerShiftM=shift,
                after=relation(check, focus, i),
                moved=[m["new"] for m in moved],
                left=len(conflicts(check)),
            )
        )
    return dict(
        draft=ref,
        focus=list(focus),
        overlapM=issue[0][len(focus) :] if len(focus) == 2 else None,
        outsideM=issue[0][1:] if len(focus) == 1 else None,
        remaining=len(remaining) + 1,
        mounts={str(i): row for i, row in enumerate(state["mounts"], 1)},
        options=options,
        back=book.latest_valid,
    )


def resolve(menu, reply):
    require(isinstance(reply, dict), "需要一个当稿操作")
    reason = reply.get("reason")
    require(
        isinstance(reason, str) and 0 < len(reason.strip()) <= 400, "需说明选择依据"
    )
    if "change" in reply:
        fields(reply, "change reason")
        return dict(
            tool="edit",
            draft=menu["draft"],
            change=reply["change"],
            remove=[],
            reason=reason,
        )
    fields(reply, "pick reason")
    pick = reply["pick"]
    if pick == "stop":
        return dict(tool="stop", reason=reason)
    if pick == "back":
        require(menu["back"] is not None, "没有可回退的有效稿")
        return dict(tool="inspect", draft=menu["back"], reason=reason)
    option = next((o for o in menu["options"] if o["ref"] == pick), None)
    require(option, "引用必须属于当前草稿且只选一个")
    return dict(
        tool="edit",
        draft=menu["draft"],
        change=[option["change"]],
        remove=[],
        reason=reason,
    )


def ask(run, task, step, turn, context, book):
    menu = measure(book, context["recent"])
    data = dict(
        intent=context["intent"],
        criteria=context["criteria"],
        activity=context["gap"].get("activity"),
        attemptsLeft=context["attemptsLeft"],
        limitM=context["site"]["limitM"],
        conflict=menu,
        previous=context["previous"].get("error"),
    )
    if context.get("observation"):
        data["authorDiagnosis"] = context["observation"].get("diagnosis")
    reply = run.ask("E", "propose", DECIDE, data, task)
    run.log(
        "draft_conflict",
        version=VERSION,
        task=task.id,
        step=step,
        turn=turn,
        context=data,
        choice=reply,
    )
    return menu, reply
