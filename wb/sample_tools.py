"""SampleTools-1. Local XYZ in metres. All changes require an E-selected operation."""

from copy import deepcopy

from . import assembly_faces, draft_conflict, geometry_bridge, portable
from .common import Invalid, fields, require

VERSION = "SampleTools-1"
DESIGN = """你负责设计可交接的紧凑物件。用原话和承托面选择能独立辨识的结构，最小方案3至5个实心件，不堆无关附件。实际接触台面的最下件作为首行，父件号0，贴面top，其余件按接触顺序引用先前父件。根件下方无空间。只交 {"mounts":[构件行],"reason":"结构和接触依据"}。
长方体每行9项 ["名称",父件整数号,"贴面",u,v,宽X,深Y,高Z,"材料"]。换面不交换尺寸。top/bottom 沿 Z 外伸，front/back 沿 Y，left/right 沿 X。
正圆柱体每行8项 ["名称",父件整数号,"贴面",u,v,直径,沿法向厚度,"材料"]。轴线垂直于贴面，端面为正圆。圆柱体只允许同向同轴在外端盖续接。选形由你决定。
X朝右、Y远离使用者、Z向上。top/bottom面内靠位u、v对应X、Y。front/back对应X、Z，left/right对应Y、Z。u和v是-1到1的靠位比例，0居中，±1对齐可移动范围两端。每轴中心偏移米=靠位×max(父面该边长−子件该边长,0)/2，根件按limitM靠位。父件编号从1开始。各边0.012至1.95米，整体不得超出limitM。材料从materials选。
需要留通孔时可自选桥接。先在同一方体的同一面放两根等尺寸方杆，面内不越边，只让u或v之一不同，如v取-1和1。再用一行6项 ["名称",第一杆号,"bridge",第二杆号,外端横梁厚度米,"材料"]。该行只建一根方梁，贴两杆的相对内侧，与外端齐平，共占3行。梁长=两杆中心距−杆在分隔轴的宽度，孔深=杆外伸量−梁厚，梁长与孔深均须至少0.012米。孔沿另一面内轴贯通，勿填塞。"""
SUPPORT = """support 引用表示将下方零件改为直接承托整组的根件。保留每个零件、相对位置和材质，全组一起上提。按 ref 字符串选择，不得以件号代替。"""


def expand(rows):
    """Resolve each submitted row to one editable box or axial cylinder."""
    require(isinstance(rows, list) and 3 <= len(rows) <= 5, "初稿需3至5件")
    result = []
    radial = []
    links = []
    for i, row in enumerate(rows, 1):
        require(
            isinstance(row, list) and len(row) in (6, 8, 9), "方体9项，圆柱8项，桥接6项"
        )
        if len(row) == 6:
            result.append(geometry_bridge.connect(row, result, radial))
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
        geometry_bridge.preflight(result, links)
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


def limits(rows):
    """Report all invalid dimensions before recording a draft. Indices are one-based."""
    from .common import number

    return [
        dict(part=i, field=j, value=row[j - 1], rangeM=[0.012, 1.95])
        for i, row in enumerate(rows, 1)
        for j in ((5,) if len(row) == 6 else range(6, len(row)))
        if not number(row[j - 1], 0.012, 1.95)
    ]


def resize(rows, violations, answer):
    fields(answer, "setM reason")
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
