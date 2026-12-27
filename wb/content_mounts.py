"""Measured attachment choices for ContentTrial-1. Local XYZ metres, faces in Assembly-2."""

from copy import deepcopy

from . import (
    assembly,
    assembly_draft,
    assembly_faces,
    draft_conflict,
    portable,
    sample_tools,
)
from .common import Invalid, fields, require

REPAIR = """上稿有实测冲突。previous 是你的旧稿，禁止原样重交。moves 是保留原父件与尺寸、把子件移至另一面中心的实测选项。part 从1起，name 为该行原名，centerM 是局部中心，left 是单独执行后剩余冲突数。按编号核对功能，保留应留在原面的部件，为其他件选择互不相撞且从 observerFace 能看清关键轮廓的方向。每件最多一项，组合后重新实测。只交 {"select":["引用"],"reason":"逐个注明件号、用途、目标面及保留的特征"}。也可提出一份不同的完整稿或停止。"""


def signature(state, rows, radial):
    """Actual boxes and cylinder axes, independent of order, paint and labels."""
    return tuple(
        sorted(
            (tuple(b["boundsM"]), assembly_faces.AXES[row[2]][0] if i in radial else -1)
            for i, (b, row) in enumerate(zip(state["bodies"], rows), 1)
        )
    )


def inspect(mounts, limit, *, exclude=()):
    rows, radial = sample_tools.expand(mounts, limit=limit)
    state, parts, _ = assembly_draft.inspect(
        rows, dict(limitM=limit), assembly.MATERIALS
    )
    portable.validate_profiles(parts, radial)
    if exclude:
        require(signature(state, rows, radial) not in exclude, "与已测稿重复")
    return state


def options(previous, limit):
    """Measure each local change in isolation without selecting a combination."""
    mounts = previous.get("mounts")
    try:
        state = inspect(mounts, limit)
    except Invalid:
        return {}
    conflicts = draft_conflict.conflicts(state)
    moves = {}
    for i in sorted({i for pair in conflicts for i in pair}):
        row = mounts[i - 1]
        if not row[1]:
            continue
        for face in assembly_faces.AXES:
            if row[2] == face:
                continue
            trial = deepcopy(mounts)
            trial[i - 1][2:5] = [face, 0, 0]
            try:
                changed = inspect(trial, limit)
            except Invalid:
                continue
            remaining = draft_conflict.conflicts(changed)
            if not remaining < conflicts or any(i in pair for pair in remaining):
                continue
            box = changed["bodies"][i - 1]["boundsM"]
            moves[f"{i}-{face}"] = dict(
                part=i,
                name=row[0],
                face=face,
                left=len(remaining),
                centerM=[round((box[k] + box[k + 3]) / 2, 6) for k in range(3)],
            )
    return moves


def face_changes(mounts, limit, *, exclude=()):
    """Single-face edits on a valid draft. Keep both alignment ratios unchanged."""
    changes = {}
    for i, row in enumerate(mounts, 1):
        if not row[1]:
            continue
        for face in assembly_faces.AXES:
            if face == row[2]:
                continue
            trial = deepcopy(mounts)
            trial[i - 1][2] = face
            try:
                state = inspect(trial, limit, exclude=exclude)
            except Invalid:
                continue
            if state["valid"]:
                changes[f"{i}-{face}"] = dict(
                    part=i, face=face, boundsM=state["bodies"][i - 1]["boundsM"]
                )
    return changes


def apply(previous, moves, reply):
    fields(reply, "select reason")
    choices = reply["select"]
    require(
        isinstance(choices, list) and 0 < len(choices) <= len(previous["mounts"]),
        "贴装选择无效",
    )
    proposed = deepcopy(previous["mounts"])
    used = set()
    for ref in choices:
        require(isinstance(ref, str) and ref in moves, "贴装选项不存在")
        item = moves[ref]
        key = item["part"]
        require(key not in used, "同一件只能选择一处贴面")
        used.add(key)
        proposed[key - 1][2:5] = [item["face"], 0, 0]
    return dict(mounts=proposed, reason=reply["reason"])
