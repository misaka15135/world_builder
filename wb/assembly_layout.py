"""AssemblyLayout-3. Tool-local X right, Y away from visitor, Z up. Lengths in m."""

from . import assembly_faces
from .common import Invalid, fields, number, require

VERSION = "AssemblyLayout-3"

DESIGN = """你负责补足场所的实际用途。仅在用户意图允许且有实际改善时，自行设计一种可辨认的独立静态设施，禁止用名称或标牌冒充功能。若已有实物足够或增设无益，只交 {"skip":"原因"}。保留原物和用户指定位置。
选择一处 sites 的 wall。limitM 是场地最大宽深高，单位米。提交 {"name":"物件名","wall":"墙面","mounts":[["部件名",0,"top",0,0,0.5,0.3,0.08,"材料名"],...],"purpose":"如何接近和使用"}。
mounts 为3至24个实心长方体。各边0.012至1.95米，核心使用功能优先，先保证它的实际造型与接触，避免无用附加物。每行9项，依次为名字、父件编号、贴装面、u、v、宽X米、深Y米、高Z米、材料。材料只从 materials 选。编号从1起，父件0为地面只选top，否则引用之前某件的外表面。
局部X向右、Y远离人向墙、Z向上。top顶和bottom底的uv沿X和Y，front朝人和back朝墙的uv沿X和Z，left左和right右的uv沿Y和Z。无论选面，宽深高始终按XYZ填。沿法线向外紧贴，厚度要预留在场地内。落地件的bottom在地面，不能再挂下方零件。有基座则基座先落地，其余件安装在它上方。正面外凸需主体向墙靠或减深。uv各为-1到1的对齐比例，-1对齐低端，0居中，1对齐高端。比父面大的轴居中悬挑。子件随父件移动，同面多件不会自动分开。按实际动作尺度设计，不能假设曲面或机械运动。"""
CHECK = """检查实际几何。mounts 每行为名称、父件编号、贴装面、u、v、宽X深Y高Z米、材料。X向右Y向墙Z向上，top/bottom面内XY，front/back面内XZ，left/right面内YZ。uv为面内靠位，从-1低端至1高端。旧八项省略面时为top。
boxesM 列出中心、尺寸、顶高和局部边界。centerRangesM 是两轴中心的父面范围，maxThicknessM 是法向到场地边界的最大厚度，均未扣其他件。buildingBoundsM 为楼内东、北、上最小及最大XYZ，normalBuilding 为面朝向。overlapsM 列出冲突编号及三轴穿入量，outside 为越界编号及超出量。必须消除冲突，检查实际动作尺度、间隔、使用面和遮挡。改父件会联动所有子件。只交 {"replace":[[编号,替换后的完整行]],"reason":"依据尺寸解释保留或修改"}。无需改则 replace 为空。若另有 fit 可选 {"useFit":true,"reason":"采用理由"}。"""


def locked_pairs(boxes, overlaps):
    """Lower bounds on sibling penetration across *all* u/v alignments."""
    locked = []
    for i, j, *_ in overlaps:
        a, b = boxes[i - 1], boxes[j - 1]
        if (a["parent"], a["face"]) != (b["parent"], b["face"]):
            continue
        axes = assembly_faces.AXES[a["face"]][2:]
        minimum = []
        for k, left, right in zip(axes, a["centerRangesM"], b["centerRangesM"]):
            distance = max(left[1] - right[0], right[1] - left[0])
            minimum.append((a["size"][k] + b["size"][k]) / 2 - distance)
        # Each centre may round by half a micrometre in resolve().
        if min(minimum) > 3e-6:
            locked.append(
                dict(
                    ids=[i, j],
                    axes=a["axes"],
                    minOverlapM=[round(t, 6) for t in minimum],
                )
            )
    return locked


def preview(rows, limit, materials, site=None):
    """Convert continuous alignment into a reusable recipe and diagnostics."""
    require(isinstance(rows, list) and 3 <= len(rows) <= 24, "需要3至24件")
    faces = any(isinstance(r, list) and len(r) == 9 for r in rows)
    parts = []
    boxes = []
    overlaps = []
    outside = []
    for i, row in enumerate(rows, 1):
        require(isinstance(row, list) and len(row) in (8, 9), f"第{i}件需8或9项")
        name, on = row[:2]
        face = row[2] if len(row) == 9 else "top"
        u, v, w, d, h, col = row[-6:]
        require(
            isinstance(name, str) and 0 < len(name.strip()) <= 24 and col in materials,
            f"第{i}件名称或材料无效",
        )
        require(type(on) is int and 0 <= on < i, f"第{i}件必须落地或引用之前的零件")
        require(number(u, -1, 1) and number(v, -1, 1), f"第{i}件的靠位须在-1与1之间")
        require(
            all(number(n, 0.012, 1.95) for n in (w, d, h)), f"第{i}件需用米制宽深高"
        )
        size = [w, d, h]
        center, info = assembly_faces.resolve(
            boxes[on - 1] if on else None, face, (u, v), size, limit, site
        )
        x, y, z = center
        parts.append([name, on, x, y, w, d, h, *([face, z] if faces else []), col])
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
            max(z + h / 2 - limit[2], h / 2 - z),
        ]
        if max(excess) > 1e-6:
            outside.append([i, *[round(max(k, 0), 6) for k in excess]])
        boxes.append(
            dict(id=i, center=center, size=size, top=z + h / 2, parent=on, **info)
        )
    result = dict(boxesM=boxes, overlapsM=overlaps, outside=outside)
    if faces:
        result["lockedPairs"] = locked_pairs(boxes, overlaps)
        result["freeUV"] = assembly_faces.clearance(boxes, overlaps, outside, limit)
        result["blockedFaces"] = [
            dict(
                id=box["id"],
                on=box["parent"],
                face=box["face"],
                thicknessField="wdh"[assembly_faces.AXES[box["face"]][0]],
                availableM=box["maxThicknessM"],
                minimumM=0.012,
            )
            for box in boxes
            if box["maxThicknessM"] < 0.012
        ]
    return parts, result


FACE_CHECK = """核对装配。boxesM 中 localBoundsM、buildingBoundsM 是局部和楼内 XYZ 最小及最大值，米。局部X向右Y向墙Z向上，normalBuilding 给出楼内贴装面外法线，axes 为 u、v 各自控制的轴。uv从-1到1，只能在所选面内移动，不能改变法向厚度。maxThicknessM 是到场地边界的最大厚度，未扣其他件。front/back贴装厚度为 d，left/right 为 w，top/bottom 为 h。地面下空间为零。
lockedPairs 中两件在当前父面上无论如何同时改 u、v 或 spread 都会相交。minOverlapM 是两轴最小穿入量。必须改变结构，例如将叠层外件的 on 改为内件编号并指定外表面（父件编号必须更小），或改尺寸、改面、remove 非必要件。实心件没有镂空。
blockedFaces 所列编号完全没有贴装空间，改薄或偏移一律无效。必须换父件、换面、移动父件或用 remove 删除自拟附件。
freeUV 给出各件可改的新 u 或 v 区间。仅改单轴时，整支相对其他固定件无穿插、在场地内。空数组表示无可调区间。每对冲突先移其中一件，另一件保持不动。不要把两件移到同一个位置。支内冲突仍需另解。禁止原样重交冲突位置。
outside 中为编号和XYZ越界量，overlapsM 是冲突双方和穿入量。检查尺度与遮挡，必须消除越界和碰撞。你可以给主体留空间、改薄突出件、另选面或移除不必要的附属件。父件变化会联动子件，不许以名称假设空腔或机械动作。
只交 {"change":[{"id":编号,"u":新靠位}],"remove":[撤掉的编号],"reason":"尺寸与使用依据"}。change 每项按原编号仅填要改的字段，允许 on 父件编号、face 面、u、v、w、d、h。remove 是要去掉的编号数组，不能留下无父件的子件。每边最小0.012米，禁用0尺寸，删件必须用remove。无需修改时 change 和 remove 均为空数组。
同一父面多件若需等距靠位，可另交 "spread":[{"ids":[按顺序列出所有编号],"axis":"v","start":-1,"end":1}]。你自行选择编号顺序、u或v轴、首尾靠位。沿该轴只使用 spread，不重复 change。中间各件的靠位线性等分，尺寸不同实际间距可能不同，须复测。"""


def amend(rows, edits, *, allow_material=False):
    """Apply only agent-authored field changes, referencing original one-based IDs."""
    has_spread = isinstance(edits, dict) and "spread" in edits
    fields(
        edits, "change remove reason spread" if has_spread else "change remove reason"
    )
    require(
        isinstance(edits["reason"], str) and 0 < len(edits["reason"].strip()) <= 400,
        "需说明尺寸复核结果",
    )
    changes, removed = edits["change"], edits["remove"]
    require(
        isinstance(changes, list)
        and isinstance(removed, list)
        and all(type(i) is int and 1 <= i <= len(rows) for i in removed)
        and len(set(removed)) == len(removed),
        "修订或移除编号无效",
    )
    ids = set(removed)
    keys = ("on", "face", "u", "v", "w", "d", "h")
    if allow_material:
        keys += ("material",)
    result = [r.copy() if len(r) == 9 else [*r[:2], "top", *r[2:]] for r in rows]
    for edit in changes:
        require(
            isinstance(edit, dict) and len(edit) > 1 and set(edit) <= {"id", *keys},
            "修改须用指定字段",
        )
        i = edit.get("id")
        require(
            type(i) is int and 1 <= i <= len(rows) and i not in ids,
            "修改编号无效或重复",
        )
        ids.add(i)
        for k in edit.keys() - {"id"}:
            result[i - 1][keys.index(k) + 1] = edit[k]
    assigned = {(e["id"], key) for e in changes for key in ("u", "v") if key in e}
    groups = edits.get("spread", [])
    require(isinstance(groups, list) and len(groups) <= 24, "等距排列数量无效")
    for group in groups:
        fields(group, "ids axis start end")
        numbers, axis, a, b = (group[k] for k in ("ids", "axis", "start", "end"))
        require(
            isinstance(numbers, list)
            and 2 <= len(numbers) <= len(rows)
            and axis in ("u", "v")
            and number(a, -1, 1)
            and number(b, -1, 1)
            and a != b,
            "排列须指定顺序、面内轴和两端靠位",
        )
        parent = None
        for n, i in enumerate(numbers):
            require(
                type(i) is int
                and 1 <= i <= len(rows)
                and i not in removed
                and (i, axis) not in assigned,
                "重复或无效的排列编号",
            )
            assigned.add((i, axis))
            row = result[i - 1]
            require(parent is None or parent == row[1:3], "仅可排列同一父面的零件")
            parent = row[1:3]
            row[keys.index(axis) + 1] = round(a + (b - a) * n / (len(numbers) - 1), 9)
    kept = []
    remap = {0: 0}
    for i, row in enumerate(result, 1):
        if i in removed:
            continue
        require(type(row[1]) is int and row[1] in remap, f"第{i}件没有在先的父件")
        row[1] = remap[row[1]]
        kept.append(row)
        remap[i] = len(kept)
    require(len(kept) >= 3, "保留至少3件")
    return kept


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
        if isinstance(pair, list) and len(pair) in (9, 10):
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
    if any(len(r) != 8 for r in rows):
        return None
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


class Unresolved(Invalid):
    """Agent-authored trial failed geometry. Keep its exact base for the next edit."""

    def __init__(self, proposal, measurements):
        self.proposal = proposal
        super().__init__(
            f"复测仍越界{measurements['outside'][:3]} 冲突{measurements['overlapsM'][:3]}"
        )


def prepare(run, task, step, brief, proposal, site):
    rows = proposal["mounts"]
    parts, measurements = preview(rows, site["limitM"], brief["materials"], site)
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
    if brief.get("resumeMounts"):
        context["revision"] = (
            "延续上次实测稿，按当前新编号修正剩余冲突。单轴无解时可改父件关系或精简附属物，不能用无关物替代核心物件。"
        )
    suggestion = None
    if measurements["overlapsM"] or measurements["outside"]:
        suggestion = fit(rows, site["limitM"], measurements)
        if suggestion:
            candidate, check = preview(
                suggestion, site["limitM"], brief["materials"], site
            )
            if not check["outside"] and not check["overlapsM"]:
                context["fit"] = [
                    [i, *p[2:4]]
                    for i, (p, q) in enumerate(zip(candidate, parts), 1)
                    if p[2:4] != q[2:4]
                ]
                run.log(
                    "assembly_fit", task=task.id, step=step, centersM=context["fit"]
                )
    modern = any(len(r) == 9 for r in rows)
    edits = run.ask("E", "propose", FACE_CHECK if modern else CHECK, context, task)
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
    elif modern and isinstance(edits, dict) and "change" in edits:
        updated = amend(rows, edits)
    else:
        updated = patch(rows, edits)
    if updated != rows:
        parts, measurements = preview(updated, site["limitM"], brief["materials"], site)
        run.log("assembly_remeasured", task=task.id, step=step, **measurements)
    if modern and (measurements["outside"] or measurements["overlapsM"]):
        raise Unresolved(dict(proposal, mounts=updated), measurements)
    require(
        not measurements["outside"], f"越界编号和超出米数 {measurements['outside'][:3]}"
    )
    require(
        not measurements["overlapsM"],
        f"冲突编号和穿入米数 {measurements['overlapsM'][:3]}",
    )
    return parts
