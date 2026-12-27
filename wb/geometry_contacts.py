"""AssemblyContact-1. Read only one AssemblyDraft inspection, site XYZ, metres."""

from math import hypot

from . import assembly_faces, portable
from .common import Invalid, require


def _center(row):
    return [*row[2:4], row[8]]


def _mount(parts, radial, i):
    row = parts[i - 1]
    parent, face = row[1], row[7]
    k, sign, a, b = assembly_faces.AXES[face]
    point = _center(row)
    point[k] -= sign * row[4 + k] / 2
    result = dict(
        id=i,
        parent=parent,
        face=face,
        normal=("+" if sign > 0 else "-") + "XYZ"[k],
        axesUV="XYZ"[a] + "XYZ"[b],
        mountCenterM=[round(v, 9) for v in point],
    )
    if parent in radial:
        base = parts[parent - 1]
        _, _, u, v = assembly_faces.AXES[base[7]]
        result.update(
            capFace=base[7],
            capAxes="XYZ"[u] + "XYZ"[v],
            capToleranceM=portable.CAP_TOLERANCE_M,
            capOffsetM=[round(_center(row)[j] - _center(base)[j], 9) for j in (u, v)],
        )
        try:
            portable.check_cap(parts, i)
        except Invalid as exc:
            result["capError"] = str(exc)
    return result


def _pair(parts, radial, i, j, conflict):
    left, right = parts[i - 1], parts[j - 1]
    delta = [y - x for x, y in zip(_center(left), _center(right))]
    gap = [abs(d) - (left[k + 4] + right[k + 4]) / 2 for k, d in enumerate(delta)]
    item = dict(
        ids=[i, j],
        deltaM=[round(d, 9) for d in delta],
        boxGapM=[round(d, 9) for d in gap],
        boxConflict=conflict,
    )
    k, _, a, b = assembly_faces.AXES[left[7]]
    if i in radial and j in radial and k == assembly_faces.AXES[right[7]][0]:
        # Ideal round sections only. The built mesh has faceted rims.
        item["idealCylinders"] = dict(
            axis="XYZ"[k],
            axialGapM=item["boxGapM"][k],
            circleGapM=round(
                hypot(delta[a], delta[b]) - (left[a + 4] + right[a + 4]) / 2, 9
            ),
        )
    return item


def diagnose(state, parts, radial, *, compare=()):
    """Explain preview conflicts and optional ordered pairs of IDs. Never admit a draft."""
    require(len(state["bodies"]) == len(parts), "草稿件数不符")
    for body, row in zip(state["bodies"], parts):
        chain = body["chain"]
        require(
            body["boundsM"] == assembly_faces.bounds(_center(row), row[4:7])
            and (chain[-2] if len(chain) > 1 else 0) == row[1],
            "草稿坐标或父件已变化",
        )
    conflicts = {(i, j): True for i, j, *_ in state["overlapsM"]}
    for pair in compare:
        require(
            isinstance(pair, (tuple, list))
            and len(pair) == 2
            and all(type(i) is int and 1 <= i <= len(parts) for i in pair)
            and pair[0] < pair[1],
            "比较件号须为递增的两个实有编号",
        )
        conflicts.setdefault(tuple(pair), False)
    return dict(
        version="AssemblyContact-1",
        units="m",
        axes="site XYZ right back up",
        rule="deltaM=后件中心减前件中心，负间距表示投影重叠。按包围盒判冲突，理想圆柱和预览挂点均非网格实测。",
        pairs=[_pair(parts, radial, i, j, hit) for (i, j), hit in conflicts.items()],
        parts=[_mount(parts, radial, i) for i in range(1, len(parts) + 1)],
    )
