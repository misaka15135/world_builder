"""AssemblyLayout-2. Tool-local X right, Y away from visitor, Z up. Lengths in m."""

from .common import fields, number, require

VERSION = "AssemblyLayout-2"

DESIGN = """你负责补足场所的实际用途。仅在用户意图允许且有实际改善时，自行设计一种可辨认的独立静态设施，禁止用名称或标牌冒充功能。若已有实物足够或增设无益，只交 {"skip":"原因"}。保留原物和用户指定位置。
选择一处 sites 的 wall。limitM 是场地最大宽深高，单位米。提交 {"name":"物件名","wall":"墙面","mounts":[["部件名",0,0,0,0.5,0.3,0.08,"材料名"],...],"purpose":"如何接近和使用"}。
mounts 是3至24个实心长方体。每行8项，依次为名字、支承编号、左右靠位、前后靠位、宽米、深米、高米、材料。材料只从 materials 选。第1件起编号，支承0为场地地面，否则填前面某件的编号，直接放在它顶部。左右靠位和前后靠位各为-1至1的小数，在支承面内连续定位，绝非米数。-1左对齐或靠人前沿，0居中，1右对齐或靠墙后沿。两轴分别使用。大于支承面的轴自动居中悬挑，不能超出场地。注意共享支承的各件不会自动分开。按真实动作尺度设计，避免堆叠在错误高度，不要假设曲面或机械运动。"""
CHECK = """检查自己的实测排布。mounts 每行名称、支承编号、左右靠位、前后靠位、宽深高米、材料。靠位为相对支承面内余量的比例，从-1左或前到1右或后。底高由支承决定。boxesM 给出解析后的中心、尺寸与顶面，overlapsM 为冲突编号及穿入量，outside 为越界编号及超出量。结合实际活动检查尺度、可用高度、接近面、间隔和遮挡。仅交 {"replace":[[编号,替换后的完整八项行]],"reason":"依据尺寸解释为何保留或修改"}，无须修改则 replace 为空。若提供 fit，表示工具已找到保持尺寸、材料和支承关系不变的无碰撞位置，fit 中列出变更件的编号和新横纵中心米数。可直接选 {"useFit":true,"reason":"采用理由"} 接受位置建议。也可自行逐件修订；若有冲突必须消除。"""


def preview(rows, limit, materials):
    """Convert continuous alignment into a reusable Assembly-1 recipe and diagnostics."""
    require(isinstance(rows, list) and 3 <= len(rows) <= 24, "需要3至24件")
    parts = []
    boxes = []
    overlaps = []
    outside = []
    for i, row in enumerate(rows, 1):
        require(isinstance(row, list) and len(row) == 8, f"第{i}件需8项")
        name, on, u, v, w, d, h, col = row
        require(
            isinstance(name, str) and 0 < len(name.strip()) <= 24 and col in materials,
            f"第{i}件名称或材料无效",
        )
        require(type(on) is int and 0 <= on < i, f"第{i}件必须落地或引用之前的零件")
        require(number(u, -1, 1) and number(v, -1, 1), f"第{i}件的靠位须在-1与1之间")
        require(
            all(number(n, 0.012, 1.95) for n in (w, d, h)), f"第{i}件需用米制宽深高"
        )
        if on:
            parent = boxes[on - 1]
            x, y, _ = parent["center"]
            width, depth, _ = parent["size"]
            z = parent["top"]
        else:
            x = y = z = 0
            width, depth = limit[:2]
        x = round(x + u * max(0, width - w) / 2, 6)
        y = round(y + v * max(0, depth - d) / 2, 6)
        parts.append([name, on, x, y, w, d, h, col])
        size = [w, d, h]
        center = [x, y, z + h / 2]
        for other in boxes:
            penetration = [
                (a + b) / 2 - abs(c - e)
                for a, b, c, e in zip(size, other["size"], center, other["center"])
            ]
            if min(penetration) > 1e-6:
                overlaps.append([other["id"], i, *[round(k, 6) for k in penetration]])
        excess = [
            abs(x) + (w - limit[0]) / 2,
            abs(y) + (d - limit[1]) / 2,
            z + h - limit[2],
        ]
        if max(excess) > 1e-6:
            outside.append([i, *[round(max(k, 0), 6) for k in excess]])
        boxes.append(dict(id=i, center=center, size=size, top=z + h))
    return parts, dict(boxesM=boxes, overlapsM=overlaps, outside=outside)


def patch(rows, edits):
    fields(edits, "replace reason")
    require(
        isinstance(edits["reason"], str)
        and 0 < len(edits["reason"].strip()) <= 400
        and isinstance(edits["replace"], list),
        "需说明尺寸复核结果",
    )
    result = rows.copy()
    seen = set()
    for pair in edits["replace"]:
        if isinstance(pair, list) and len(pair) == 9:
            pair = [pair[0], pair[1:]]
        require(isinstance(pair, list) and len(pair) == 2, "修订须给编号和完整行")
        i, row = pair
        require(
            type(i) is int and 1 <= i <= len(rows) and i not in seen,
            "修订编号无效或重复",
        )
        seen.add(i)
        result[i - 1] = row
    return result


def fit(rows, limit, measurements, budget=3000):
    """Bounded contact search. Move only within support slack, in the requested half."""
    boxes = measurements["boxesM"]
    order = sorted(
        range(len(rows)),
        key=lambda i: (round(boxes[i]["center"][2] - rows[i][6] / 2, 6), rows[i][1], i),
    )
    fixed = {}
    choices = {}

    def search(n):
        nonlocal budget
        if n == len(order):
            return True
        i = order[n]
        _, on, u, v, w, d, h, _ = rows[i]
        if on:
            a, b = fixed[on - 1]
            sw, sd = rows[on - 1][4:6]
        else:
            a = b = 0
            sw, sd = limit[:2]
        z = boxes[i]["center"][2]
        if z + h / 2 > limit[2] + 1e-6:
            return False
        blocks = [
            (x, y, (w + rows[j][4]) / 2, (d + rows[j][5]) / 2)
            for j, (x, y) in fixed.items()
            if abs(z - boxes[j]["center"][2]) < (h + rows[j][6]) / 2 - 1e-6
        ]

        def axis(k, base, slack, desired):
            if slack <= 1e-6:
                return (
                    [(0, base)]
                    if abs(base) + rows[i][4 + k] / 2 <= limit[k] / 2 + 1e-6
                    else []
                )
            bound = (limit[k] - rows[i][4 + k]) / 2
            values = {desired, -1, 1, 0}
            for other in blocks:
                for edge in (-1, 1):
                    values.add((other[k] + edge * other[2 + k] - base) / slack)
            return [
                (r, round(base + r * slack, 6))
                for r in sorted(values)
                if abs(r) <= 1 + 1e-9
                and r * desired >= 0
                and abs(base + r * slack) <= bound + 1e-6
            ]

        xs = axis(0, a, (sw - w) / 2, u)
        ys = axis(1, b, (sd - d) / 2, v)
        options = sorted(
            ((r - u) ** 2 + (t - v) ** 2, r, t, x, y) for r, x in xs for t, y in ys
        )
        for _, r, t, x, y in options:
            budget -= 1
            if budget < 0:
                return False
            if any(
                abs(x - c) < dx - 1e-6 and abs(y - e) < dy - 1e-6
                for c, e, dx, dy in blocks
            ):
                continue
            fixed[i] = (x, y)
            choices[i] = (max(-1, min(1, r)), max(-1, min(1, t)))
            if search(n + 1):
                return True
            del fixed[i]
        return False

    if not search(0):
        return None
    return [[*row[:2], *choices[i], *row[4:]] for i, row in enumerate(rows)]


def prepare(run, task, step, brief, proposal, site):
    rows = proposal["mounts"]
    parts, measurements = preview(rows, site["limitM"], brief["materials"])
    run.log(
        "assembly_preview",
        version=VERSION,
        task=task.id,
        step=step,
        site=site,
        **measurements,
    )
    context = dict(
        intent=brief["intent"],
        gap=brief["gap"],
        site=site,
        materials=brief["materials"],
        proposal=proposal,
        **measurements,
    )
    suggestion = None
    if measurements["overlapsM"] or measurements["outside"]:
        suggestion = fit(rows, site["limitM"], measurements)
        if suggestion:
            candidate, check = preview(suggestion, site["limitM"], brief["materials"])
            if not check["outside"] and not check["overlapsM"]:
                context["fit"] = [
                    [i, *p[2:4]]
                    for i, (p, q) in enumerate(zip(candidate, parts), 1)
                    if p[2:4] != q[2:4]
                ]
                run.log(
                    "assembly_fit", task=task.id, step=step, centersM=context["fit"]
                )
    edits = run.ask("E", "propose", CHECK, context, task)
    run.log("assembly_adjustment", task=task.id, step=step, edits=edits)
    if isinstance(edits, dict) and edits.get("useFit") is True:
        require(
            "fit" in context
            and not edits.get("replace")
            and isinstance(edits.get("reason"), str)
            and edits["reason"].strip(),
            "未提供可采纳的位置建议",
        )
        updated = suggestion
    else:
        updated = patch(rows, edits)
    if updated != rows:
        parts, measurements = preview(updated, site["limitM"], brief["materials"])
        run.log("assembly_remeasured", task=task.id, step=step, **measurements)
    require(
        not measurements["outside"], f"越界编号和超出米数 {measurements['outside'][:3]}"
    )
    require(
        not measurements["overlapsM"],
        f"冲突编号和穿入米数 {measurements['overlapsM'][:3]}",
    )
    return parts
