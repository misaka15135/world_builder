"""FacadeReview-1. Validate a single entry question for the current building E."""

from copy import deepcopy

from .common import canonical, digest, fields, require
from .facade_screen import ROOT

GUIDE = """若补看发现入口冲突，可保留原稿并选一项交当前建筑 E 复核。在 revisit 时用以下 refer 代替邻窗提问，两者只选一种。
{"owner":"facade、interior 或 layout","entry":"threshold 或 passage","blocker":"该视角所列实际挡件完整路径","blockedPx":该挡件像素,"question":"需核实什么","preserve":"不得损失的条件","test":"原机位和使用条件如何复测"}
facade 核查临街外壳，interior 核查实际室内陈设或入口导向，两者须有直接遮挡。layout 核查站位或视向，仅在所选整叶完全出画且无投影时使用，blocker 填空串、blockedPx 填 0。出画不证明布局错误。缺失内容不能报成遮挡。明确区分原话和假设，禁止把侧看或门外观察升级成用户要求。仅提问，不指令移动。"""


def check(ref, facts, order, groups):
    fields(ref, "owner entry blocker blockedPx question preserve test")
    extra = facts.get("supplement")
    entry = ref["entry"]
    require(
        extra
        and extra["case"] == order[-1]
        and entry in ("threshold", "passage")
        and entry in extra["views"],
        "入口提问须有同稿原门外或进门正视补看",
    )
    frame = extra["views"][entry]
    path, n = ref["blocker"], ref["blockedPx"]
    require(isinstance(path, str) and type(n) is int, "核对挡件路径和整数像素")
    if ref["owner"] == "layout":
        require(
            path == ""
            and n == 0
            and frame["projectedPx"] == 0
            and extra["path"] in frame["framing"]["outside"],
            "站位问题须确认整件出画，不能将被挡、局部裁剪或仅零像素当作出画",
        )
        return
    require(
        n > 0 and any(p == path and count == n for p, count in frame["blockers"]),
        "须引用原入口视角下该叶件的实测遮挡者和像素",
    )
    if ref["owner"] == "facade":
        require(path.startswith(ROOT), "外壳问题只能引用临街原挡件")
    else:
        require(
            ref["owner"] == "interior"
            and (
                path.startswith("level1/foyer/")
                or any(path == g or path.startswith(g + "/") for g in groups)
            ),
            "内陈问题须引用首层实际陈设或入口公共区挡件",
        )


def identity(built):
    """Same source convention as ArtReview, independent of the facade cellsHash."""
    c, _, slots = built[:3]
    return dict(
        cellsHash=digest(canonical([c.index.paths, c.cells])),
        designHash=digest(
            canonical([c.p, c.subdivision, c.arrival, c.overrides, slots])
        ),
    )


def same_issue(issue, art):
    """Compare only the current, explicitly associated ArtReview referral."""
    if not isinstance(art, dict) or art.get("kind") != "entryConflict":
        return False
    common = (
        "run_id",
        "instance",
        "building",
        "base",
        "task",
        "assetHash",
        "path",
        "owner",
        "entry",
        "entryCameraMdeg",
        "quote",
        "question",
        "preserve",
        "test",
    )
    return (
        all(k in art and canonical(art[k]) == canonical(issue[k]) for k in common)
        and all(art.get(k) == v for k, v in issue["artSource"].items())
        and (art.get("activity") or {}).get("surfacePaths") == [issue["surface"]]
        and (art.get("entrySubject") or {}).get("imageHash") == issue["entryImageHash"]
    )


def offer(run, task, source, art_source, text, result, answer, related, rooms):
    """Return to the active task. A pending question grants no write permission."""
    facts, selection = result["evidence"], result["selection"]
    ref = answer["refer"]
    if ref["owner"] == "content":
        extra = facts.get("support")
        target = extra["request"]["group"] if extra else None
        detail = dict(
            kind="supportQuestion",
            observedGroup=selection["target"],
            observedOpening=selection["opening"],
            observation=dict(
                view=answer["view"],
                order=result["order"],
                throughPx=answer["throughPx"],
                elsewherePx=answer["elsewherePx"],
            ),
            binding="hypothesis" if extra else "unbound",
            assumption=extra["request"]["reason"] if extra else selection["reason"],
            basis="quote",
            **ref,
        )
    else:
        extra = facts["supplement"]
        target = selection["target"]
        entry = extra["views"][ref["entry"]]
        detail = dict(
            kind="entryConflict",
            quote=selection["quote"],
            basis="quote" if selection["quote"] else "assumption",
            assumption=selection["reason"],
            entryCameraMdeg=entry["cameraMdeg"],
            entryImageHash=entry["imageHash"],
            **ref,
        )
    room = target.rpartition("/")[0] if target else None
    reserved = (
        any(r.get("id") == room and "entrySlots" in r for r in rooms) if room else None
    )
    issue = dict(
        version=source["version"],
        status="pending",
        base=deepcopy(run.base),
        run_id=run.id,
        task=task.id,
        instance=task.instance,
        building=source["owner"],
        returnTo=task.id,
        entryReserved=reserved,
        reviewOnly=True,
        assetHash=source["assetHash"],
        cellsHash=source["cellsHash"],
        artSource=art_source,
        intent=text,
        reason=answer["finding"],
        path=target,
        room=room,
        surface=extra["path"] if extra else None,
        evidence=deepcopy(extra),
        **detail,
    )
    key = digest(
        canonical({k: v for k, v in issue.items() if k not in ("reason", "assumption")})
    )
    issue["issueId"] = key
    if issue["kind"] == "entryConflict" and same_issue(issue, related):
        issue.update(status="linked", linkedTo="art_review")
    elif any(
        e.get("event") == "facade_review" and e.get("handoff", {}).get("issueId") == key
        for e in run.events
    ):
        issue.update(status="linked", linkedTo="facade_review")
    return issue
