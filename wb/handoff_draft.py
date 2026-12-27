"""HandoffDraft-1. Correct an unrecorded E input once. Local XYZ m, alignment ratios unitless."""

from copy import deepcopy

from . import sample_tools
from .common import Invalid, canonical, fields, require

VERSION = "HandoffDraft-1"
CORRECT = """上次初稿未能建档。对照 prior、工具错误及原话，自主决定怎样更正。原物件、明示特征、两室约定、承载叶、空区、材料清单和工具上限不变。先区分用户要求和自拟细节，不可通过删除硬要求换取通过。只可提交一次符合原格式的完整初稿，在 reason 中说明改动依据。无法满足或不愿修改时只交 {"stop":"原因"}。通过输入检查后仍需实建、观察和独立验收。"""


def _proposal(reply):
    """Only a tentative construction can have a correctable tool failure."""
    if isinstance(reply, dict):
        for key in ("reject", "stop"):
            if key in reply:
                raise Invalid("主区停止样件设计 · " + str(reply[key])[:180])
    require(
        isinstance(reply, dict)
        and "mounts" in reply
        and set(reply) <= {"mounts", "roundParts", "reason"},
        "缺少可校正的主区样件初稿",
    )


def _record(book, reply, expand):
    """Only pure row parsing and the initial Drafts transaction are eligible."""
    fields(
        reply, "mounts reason roundParts" if "roundParts" in reply else "mounts reason"
    )
    rows, ids = expand(reply["mounts"])
    radial = reply.get("roundParts", ids)
    require(not ids or radial == ids, "柱体与行号不符")
    require(
        isinstance(radial, list)
        and all(type(i) is int and 1 <= i <= len(rows) for i in radial)
        and len(set(radial)) == len(radial),
        "轮廓编号须为有效且不重复的整数",
    )
    require(
        isinstance(reply["reason"], str) and reply["reason"].strip(), "缺少初稿结构依据"
    )
    violations = sample_tools.limits(reply["mounts"])
    # The existing dimension-only correction owns this case, never both mechanisms.
    state = None if violations else book.record(rows)
    return state, radial, violations


def seed(run, task, book, data, reply, guide, *, asset_hash, binding=None, expand=None):
    """Return (state, round IDs, dimension violations) for sample_review.design."""
    require(
        not book.states
        and data["limitM"] == book.site["limitM"]
        and data["materials"] == book.materials,
        "首稿已存在或工具约束不符",
    )
    _proposal(reply)
    expand = sample_tools.expand if expand is None else expand
    try:
        return _record(book, reply, expand)
    except Invalid as exc:
        if book.states:
            raise
        failure = str(exc)
    run.check()
    prior = deepcopy(reply)
    info = dict(
        version=VERSION,
        units="m",
        axes="building ENU, mounts local XYZ (right, away, up), u/v ratios",
        task=task.id,
        assetHash=asset_hash,
        binding=binding,
        support=data["support"],
        site=deepcopy(book.site),
        count=len(prior["mounts"]) if isinstance(prior["mounts"], list) else None,
        error=failure,
    )
    run.log("handoff_seed_invalid", **info, prior=prior)
    request = dict(deepcopy(data), prior=prior, preflight=info)
    require(len(canonical(request)) <= 26000, "初稿校正证据超出预算 · " + failure)
    revised = run.ask("E", "propose", guide + "\n" + CORRECT, request, task)
    run.log("handoff_seed_revision", **info, request=request, reply=revised)
    run.check()
    try:
        _proposal(revised)
        state, radial, violations = _record(book, revised, expand)
        require(not violations, "校正稿仍含超限尺寸，已用完本次初稿校正")
    except Invalid as exc:
        run.log("handoff_seed_result", **info, recorded=False, reason=str(exc))
        raise Invalid(f"{failure} · {exc}") from exc
    # Expanded rows contain only one parent. Keep E's explicit second attachment
    # on the returned first draft without changing Drafts' internal operations.
    state = dict(state, submittedMounts=deepcopy(revised["mounts"]))
    run.log(
        "handoff_seed_result",
        **info,
        recorded=True,
        draft=state["draft"],
        geometry=state["geometry"],
        valid=state["valid"],
        roundParts=radial,
    )
    return state, radial, []
