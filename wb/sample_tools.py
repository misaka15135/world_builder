"""SampleTools-1. Local XYZ in metres. All changes require an E-selected operation."""

from copy import deepcopy
from math import isfinite

from . import assembly_faces, draft_conflict, geometry_bridge, portable
from .common import Invalid, fields, number, require

VERSION = "SampleTools-1"
DESIGN = """你负责设计可交接的紧凑物件。用原话和承托面选择能独立辨识的结构，最小方案3至5个实心件，不堆无关附件。实际接触台面的最下件作为首行，父件号0，贴面top，其余件按接触顺序引用先前父件。根件下方无空间。只交 {"mounts":[构件行],"reason":"结构和接触依据"}。
长方体每行9项 ["名称",父件整数号,"贴面",u,v,宽X,深Y,高Z,"材料"]。换面不交换尺寸。top/bottom 沿 Z 外伸，front/back 沿 Y，left/right 沿 X。
正圆柱体每行8项 ["名称",父件整数号,"贴面",u,v,直径,沿法向厚度,"材料"]。diameterM 同时控制面内两轴，lengthM 控制贴面法向一轴。两项分别受下述各边尺寸限制，含端点。圆柱体只允许同向同轴在外端盖续接。选形由你决定。
X朝右、Y远离使用者、Z向上。top/bottom面内靠位u、v对应X、Y。front/back对应X、Z，left/right对应Y、Z。u和v是-1到1的靠位比例，0居中，±1对齐可移动范围两端。每轴中心偏移米=靠位×max(父面该边长−子件该边长,0)/2，根件按limitM靠位。父件编号从1开始。各边0.012至1.95米，整体不得超出limitM。材料从materials选。
选区原点在空区底面中心，样件原点在整件包围盒底面中心。勿把建筑东、北偏移直接当靠位。若有 SupportFrame-1，localM 前三项加 sampleInSiteM 才是选区内中心，face 为实测贴面，operation 为操作。普通单端悬挑不自动补梁。
需要留通孔时可自选桥接。先在同一方体的同一面放两根等尺寸方杆，面内不越边，只让u或v之一不同，如v取-1和1。再用一行6项 ["名称",第一杆号,"bridge",第二杆号,外端横梁厚度米,"材料"]。该行只建一根方梁，贴两杆的相对内侧，与外端齐平，共占3行。梁长=两杆中心距−杆在分隔轴的宽度，孔深=杆外伸量−梁厚，梁长与孔深均须至少0.012米。孔沿另一面内轴贯通，勿填塞。"""
SUPPORT = """support 引用表示将下方零件改为直接承托整组的根件。保留每个零件、相对位置和材质，全组一起上提。按 ref 字符串选择，不得以件号代替。"""
EXTERNAL = """也可选外部桥接。仅此时允许两根等尺寸长方体杆都直接贴所选空区，父件均为0、面均为top。两杆沿同一轴分开，靠位以空区 limitM 的宽深为准，另一轴靠位相同。用一行 bridge 显式引用这两件，横梁顶与杆顶齐平。净跨=中心距减杆宽，孔高=杆高减梁厚，均至少0.012米。两根支杆和横梁共占三行，不会生成底座或转成圆柱。"""


def expand(rows, *, limit=None):
    """Resolve each submitted row to one editable box or axial cylinder."""
    require(isinstance(rows, list) and 3 <= len(rows) <= 5, "初稿需3至5件")
    # Content sends the selected site. The legacy handoff path parses first,
    # then calls limits() itself for its existing dimension-only correction.
    if limit is not None:
        violations = limits(rows)
        if violations:
            raise DimensionError(violations)
    result = []
    radial = []
    links = []
    for i, row in enumerate(rows, 1):
        require(
            isinstance(row, list) and len(row) in (6, 8, 9), "方体9项，圆柱8项，桥接6项"
        )
        if len(row) == 6:
            result.append(geometry_bridge.connect(row, result, radial, limit=limit))
            links.append((i, row[1], row[3]))
            continue
        if len(row) == 9:
            result.append(list(row))
            continue
        name, on, face, u, v, diameter, length, material = row
        require(
            isinstance(face, str) and face in assembly_faces.AXES,
            "柱体轴向须由实际贴面确定",
        )
        dims = [diameter] * 3
        dims[assembly_faces.AXES[face][0]] = length
        result.append([name, on, face, u, v, *dims, material])
        radial.append(i)
    if links:
        geometry_bridge.preflight(result, links, limit=limit)
    return result, radial


def align(center, base, span, size):
    slack = max(0, (span - size) / 2)
    delta = center - base
    require(abs(delta) <= slack + 1e-6, "换根后无法保持原平面位置")
    return 0 if not slack else round(max(-1, min(1, delta / slack)), 9)


def support_rows(book, ref, i, radial):
    state = book.states[ref]
    old = state["mounts"]
    require(
        type(i) is int
        and 1 < i <= len(old)
        and old[i - 1][1:3] == [1, "bottom"]
        and sum(v[1] == 0 for v in old) == 1,
        "只能交换唯一根件及其直接底面支承",
    )
    order = [i] + [k for k in range(1, len(old) + 1) if k != i]
    ids = {k: n for n, k in enumerate(order, 1)}
    rows = [deepcopy(old[k - 1]) for k in order]
    base, body = rows[:2]
    base[1:3] = [0, "top"]
    body[1:3] = [1, "top"]
    for axis in (0, 1):
        center = state["parts"][i - 1][axis + 2]
        base[axis + 3] = align(center, 0, book.site["limitM"][axis], base[axis + 5])
        body[axis + 3] = align(
            state["parts"][0][axis + 2], center, base[axis + 5], body[axis + 5]
        )
    for row in rows[2:]:
        row[1] = ids[row[1]]
        require(row[1] != 1 or row[2] not in ("top", "bottom"), "新根件端盖已占用")
    new_round = [ids[k] for k in radial]
    return rows, new_round, ids


def choices(book, ref, radial):
    menu = draft_conflict.measure(book, ref)
    if len(menu["focus"]) != 1:
        return menu
    i = menu["focus"][0]
    state = book.states[ref]
    if state["mounts"][i - 1][1:3] != [1, "bottom"]:
        return menu
    try:
        rows, new_round, ids = support_rows(book, ref, i, radial)
        check = book.record(rows, ref, commit=False)
        if check.get("error") or not check["valid"]:
            return menu
        from .assembly_draft import inspect

        _, parts, _ = inspect(rows, book.site, book.materials)
        portable.validate_profiles(parts, new_round)
        rise = rows[0][7]
        for old, new in ids.items():
            before = state["bodies"][old - 1]["boundsM"]
            after = check["bodies"][new - 1]["boundsM"]
            require(
                all(
                    abs(a - b - (rise if k % 3 == 2 else 0)) <= 2e-6
                    for k, (a, b) in enumerate(zip(after, before))
                ),
                "换根后相对位置不符",
            )
    except Invalid:
        return menu
    menu["options"].append(
        dict(
            ref=f"{ref}S{i}",
            kind="support",
            change=dict(root=i),
            centerShiftM=[0, 0, rise],
            oldIdsInNewOrder=list(ids),
            left=0,
        )
    )
    return menu


def apply_support(book, menu, reply, radial):
    """Execute only a measured support reference from this draft."""
    if not isinstance(reply, dict) or "pick" not in reply:
        return None
    option = next(
        (
            o
            for o in menu["options"]
            if o["kind"] == "support" and o["ref"] == reply["pick"]
        ),
        None,
    )
    if not option:
        return None
    fields(reply, "pick reason")
    require(
        isinstance(reply["reason"], str) and 0 < len(reply["reason"].strip()) <= 400,
        "需给出支承调整依据",
    )
    ref = menu["draft"]
    rows, new_round, ids = support_rows(book, ref, option["change"]["root"], radial)
    result = book.record(rows, ref)
    if "draft" in result:
        # The ordinary editing diff compares row numbers. Keep the physical mapping instead.
        result["diff"] = dict(
            oldIdsInNewOrder=list(ids),
            shiftM=option["centerShiftM"],
            mounts=rows,
            roundParts=new_round,
        )
        book.deltas[result["draft"]] = result["diff"]
    return result, new_round


_RANGE_M = (0.012, 1.95)
_SHAPES = {"block": "方体", "cylinder": "圆柱", "bridge": "桥接"}
_CAUSES = {
    "belowMinimum": "低于下限",
    "aboveMaximum": "高于上限",
    "invalid": "须为有限数值",
}


class DimensionError(Invalid):
    """All authored size violations, before physical expansion or placement."""

    def __init__(self, violations):
        self.violations = violations
        low, high = _RANGE_M
        notes = []
        for v in violations:
            name = f"第{v['part']}件{_SHAPES[v['profile']]}{v['parameter']}"
            axes = v["axes"] or "轴向未定"
            value = "" if v["cause"] == "invalid" else f"={v['value']}"
            notes.append(f"{name}({axes}){value}{_CAUSES[v['cause']]}")
        header = f"共{len(notes)}项尺寸须在[{low},{high}]米内。"
        message = header + "。".join(notes)
        if len(message) > 240:
            # ContentTrial's error channel is capped at 240 characters. Retain
            # every offending operand even when values are already in inputs.
            groups = {}
            for v in violations:
                key = _CAUSES[v["cause"]]
                groups.setdefault(key, []).append(
                    f"{v['part']}.{v['parameter']}({v['axes'] or '?'})"
                )
            message = (
                header
                + "按件号列出。"
                + "。".join(key + "、".join(items) for key, items in groups.items())
            )
        super().__init__(message)


def _dimensions(previous, row):
    """Map authored fields to local XYZ. A bridge thickness follows the arms."""
    if len(row) == 9:
        for j, field in enumerate(("widthM", "depthM", "heightM"), 6):
            yield "block", j, field, "XYZ"[j - 6]
        return
    face = row[2]
    if len(row) == 6:
        first, second = row[1], row[3]
        face = None
        if (
            row[2] == "bridge"
            and first != second
            and all(type(i) is int and 1 <= i <= len(previous) for i in (first, second))
        ):
            a, b = previous[first - 1], previous[second - 1]
            if len(a) == len(b) == 9 and a[1:3] == b[1:3]:
                face = a[2]
    frame = assembly_faces.AXES.get(face) if isinstance(face, str) else None
    normal = "XYZ"[frame[0]] if frame else ""
    if len(row) == 6:
        yield "bridge", 5, "thicknessM", normal
    else:
        yield "cylinder", 6, "diameterM", "XYZ".replace(normal, "") if frame else ""
        yield "cylinder", 7, "lengthM", normal


def limits(rows):
    """One entry per invalid raw field. part and field remain one-based for resize."""
    result = []
    for i, row in enumerate(rows, 1):
        require(
            isinstance(row, list) and len(row) in (6, 8, 9), "方体9项，圆柱8项，桥接6项"
        )
        for profile, j, parameter, axes in _dimensions(rows[: i - 1], row):
            value = row[j - 1]
            if number(value, *_RANGE_M):
                continue
            if type(value) not in (int, float) or not isfinite(value):
                cause, value = "invalid", None
            else:
                cause = "belowMinimum" if value < _RANGE_M[0] else "aboveMaximum"
            result.append(
                dict(
                    version=VERSION,
                    part=i,
                    field=j,
                    value=value,
                    rangeM=list(_RANGE_M),
                    profile=profile,
                    parameter=parameter,
                    axes=axes,
                    units="m",
                    cause=cause,
                )
            )
    return result


def resize(rows, violations, answer):
    fields(answer, "setM reason")
    current = {(v["part"], v["field"]): v for v in limits(rows)}
    require(
        current
        and len(current) == len(violations)
        and all(
            (item := current.get((v["part"], v["field"])))
            and all(v[k] == item[k] for k in ("value", "parameter", "axes") if k in v)
            for v in violations
        ),
        "没有当前稿可修订的超限尺寸",
    )
    changes = answer["setM"]
    require(
        isinstance(changes, list)
        and len(changes) == len(violations)
        and isinstance(answer["reason"], str)
        and answer["reason"].strip(),
        "需逐项决定所有超限尺寸",
    )
    allowed = {(v["part"], v["field"]) for v in violations}
    result = deepcopy(rows)
    for item in changes:
        require(
            isinstance(item, list)
            and len(item) == 3
            and all(type(i) is int for i in item[:2])
            and tuple(item[:2]) in allowed,
            "只能修改所列尺寸一次",
        )
        i, j, value = item
        allowed.remove((i, j))
        result[i - 1][j - 1] = value
    require(not limits(result), "修订后尺寸仍越界")
    return result
