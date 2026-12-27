"""ContentProposal-1. Read-only attachment constraints, sample-local XYZ metres."""

from itertools import combinations

from . import assembly_faces, content_mounts
from .common import Invalid, number

GUIDE = """contacts 来自原行，editable 是唯一可替换的件号。prefix 只预检首个超限件之前至少三件的原行，boundsM 为局部 XYZ 最小与最大边界。relations 列出父件、同父件和子件。子件会跟随父件移动，即使该行锁定。caps 中的圆柱父件只允许沿原贴面同轴续接一件，同一端盖不能并列挂两件。
sizeOnlyConflicts 表示保持原连接和靠位只改超限尺寸仍有冲突。coaxialCap 为端盖冲突，sameFace 的 lowerOverlapM 是沿 axes 两轴的包围盒穿入量保守下界，单位米，非实测。若有冲突请在 replace 里自行选择改挂、变换贴面、靠位或改用另一有效截面，也可停止。不得重交整表。没有报告冲突不代表通过。"""


def _links(row):
    if row["profile"] == "bridge":
        return [row["first"], row["second"]]
    return [row["parent"]]


def _span(row, axis, minimum):
    if row["profile"] == "block":
        name = ("widthM", "depthM", "heightM")[axis]
    else:
        name = "diameterM"  # Only tangent axes are queried.
    return minimum.get(name, row[name])


def _overlap(a, b, span, minimum):
    """For fixed u/v, each centre deviates by at most |ratio| * parent span / 2."""
    face = a["face"]
    if not isinstance(face, str) or face not in assembly_faces.AXES:
        return None
    axes = assembly_faces.AXES[face][2:]
    lower = []
    for k, key in zip(axes, ("u", "v")):
        if not all(number(row[key], -1, 1) for row in (a, b)):
            return None
        sizes = _span(a, k, minimum[0]) + _span(b, k, minimum[1])
        travel = (abs(a[key]) + abs(b[key])) * span[k]
        # Allow 1 µm each for parent span and centre separation, plus rounding.
        lower.append(round((sizes - travel) / 2 - 3e-6, 6))
    if min(lower) > 1e-6:
        return dict(axes="".join("XYZ"[k] for k in axes), lowerOverlapM=lower)


def preview(mounts, receipt, limit):
    """Never fabricate a repaired row or put the preview into the trial set."""
    rows = receipt["inputs"]
    minimum = [{} for _ in rows]
    for v in receipt["violations"]:
        minimum[v["part"] - 1][v["parameter"]] = v["rangeM"][0]
    editable = [i for i, sizes in enumerate(minimum, 1) if sizes]
    result = dict(editable=editable, prefix=[], relations=[], sizeOnlyConflicts=[])
    count = editable[0] - 1
    spans = {0: limit}
    if count >= 3:
        try:
            state = content_mounts.inspect(mounts[:count], limit)
        except Invalid as exc:
            result["prefixError"] = str(exc)[:160]
        else:
            for i, body in enumerate(state["bodies"], 1):
                bounds = body["boundsM"]
                result["prefix"].append(
                    dict(part=i, boundsM=bounds, chain=body["chain"])
                )
                spans[i] = [bounds[k + 3] - bounds[k] for k in range(3)]
            result.update(
                prefixOutside=state["outside"], prefixOverlapsM=state["overlapsM"]
            )
    children = {}
    for i, row in enumerate(rows, 1):
        for parent in _links(row):
            if type(parent) is int and 0 <= parent < i:
                children.setdefault(parent, []).append(i)
    for i in editable:
        row = rows[i - 1]
        parents = _links(row)
        siblings = sorted(
            {
                s
                for p in parents
                if type(p) is int
                for s in children.get(p, [])
                if s != i
            }
        )
        result["relations"].append(
            dict(
                part=i, parents=parents, siblings=siblings, children=children.get(i, [])
            )
        )
    for parent, ids in children.items():
        if parent not in editable and not set(ids).intersection(editable):
            continue
        direct = [i for i in ids if rows[i - 1]["profile"] != "bridge"]
        if parent and rows[parent - 1]["profile"] == "cylinder":
            face = rows[parent - 1]["face"]
            cap = dict(parent=parent, face=face, children=direct)
            result.setdefault("caps", []).append(cap)
            if len(direct) > 1 or any(rows[i - 1]["face"] != face for i in direct):
                result["sizeOnlyConflicts"].append(dict(cap, cause="coaxialCap"))
        if parent not in spans:
            continue
        for i, j in combinations(direct, 2):
            a, b = rows[i - 1], rows[j - 1]
            if a["face"] != b["face"] or not {i, j}.intersection(editable):
                continue
            bound = _overlap(a, b, spans[parent], [minimum[i - 1], minimum[j - 1]])
            if bound:
                result["sizeOnlyConflicts"].append(
                    dict(
                        parent=parent,
                        face=a["face"],
                        children=[i, j],
                        cause="sameFace",
                        **bound,
                    )
                )
    return result
