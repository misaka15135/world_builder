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

REPAIR = """上稿有实测冲突。previous 是你设计的实物。moves 给出保留原父件和尺寸、把一个子件移至另一面中心的实测选项，编号从1起。centerM 是改变后的局部中心，left 是单独执行时剩余冲突数。根据实物功能自行组合可共存的改动，每件最多一项，保留其余件。不能仅因某项单独可行就假定组合成立。只交 {"select":["引用"],"reason":"改哪些件及其相对位置，如何保留外形特征"}。也可提出一份不同的完整稿或停止。"""


def inspect(mounts, limit):
    rows, radial = sample_tools.expand(mounts)
    state, parts, _ = assembly_draft.inspect(
        rows, dict(limitM=limit), assembly.MATERIALS
    )
    portable.validate_profiles(parts, radial)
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
                face=face,
                left=len(remaining),
                centerM=[round((box[k] + box[k + 3]) / 2, 6) for k in range(3)],
            )
    return moves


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
