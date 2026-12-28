"""BenchPiece-2. Model-designed studies in bench-local millimetres, +Z up."""

from .common import canonical, digest, fields, require, uid
from .work_surfaces import PROCESSES

VERSION = "BenchPiece-2"
COLORS = "maple oak walnut pine paper linen ivory limestone teal jade ochre wine cobalt ink iron brass zinc cherry".split()
GUIDE = """你是工位上的实物设计师。请结合房间任务和项目背景，设计能说明当地具体用途的一个小作品或在制品。做什么、组成、轮廓、布局、颜色、工艺阶段都由你决定。现有工作台左边已有工具和原料，不需重复。若只做准备、明确留空、不合用途或无法在给定空间用板材和直条表现，返回 {"skip":true}。
否则交 {"name":"具体作品名称","parts":[["部件名","色号",左,前,右,后,厚度]],"stages":[[工位编号,装到第几件]]}。按原话和实际组别自行决定要交付到哪些工作台。可在多台用不同进度展示同一件作品。用户要求逐组可见时应覆盖明确指定的组别，保留不同工序与动作，不能只给同一组添样件。没有逐组要求则按需要选择。总装配件数为各台进度之和，不能超过108。多台还可由你指定等距进度，改交 "stages":{"order":[按你选择的装配先后排列的台号],"start":起点件数}，由起点到完整成果线性插值向下取整。spreadLimits 为各覆盖台数从3件起等距排列时允许的总设计部件数区间。工位号只取available中的no，结合工序选择，至少有一台展示完整成果。进度为已放件数，从3到parts总数，须各不相同。
每件是轴对齐长方体，单位为实际整数毫米。台面可用区域左前角(0,0)，右后角(900,820)，x向右、y向后。平面厚度和边长至少4毫米。每个部件从上方落下，自动放在投影相交的最高构件上，投影不重叠就落在台面上。不能输入z。优先做一件精致的小型实体，建议用8至16件，避免重复零件。按从底到顶的实际装配顺序列5至36件，总高最多720毫米。注意承托，底座上放立柱再横向跨梁时，两端柱顶要等高。相邻的竖板边缘只贴齐，避免拐角重叠造成意外叠高。用厚度表达竖向高度。注意正面和侧面留出开口、空隙、进退和局部颜色，避免整块堆叠或只有底板。不能只做抽象占位或工具。"""


def sequence(spec, count):
    """Expand an explicitly ordered, linearly spaced sequence of construction stages."""
    fields(spec, "order start")
    order, start = spec["order"], spec["start"]
    require(
        isinstance(order, list)
        and 2 <= len(order) <= 12
        and type(start) is int
        and 3 <= start <= count,
        "等距进度需2至12个有序工位，起点至少3件",
    )
    span = len(order) - 1
    require(
        count - start >= span,
        f"从{start}件开始覆盖{len(order)}台至少需{start + span}个部件",
    )
    return [
        [bench, start + (count - start) * j // span] for j, bench in enumerate(order)
    ]


def contact(built, l, f, r, t):
    """Highest overlapping top face and the shortest bearing dimension, in mm."""
    return max(
        (
            (z + q, min(min(r, c) - max(l, a), min(t, d) - max(f, b)), name)
            for name, _, a, b, c, d, q, z in built
            if l < c and r > a and f < d and t > b
        ),
        default=(0, 3, "台面"),
    )


def assemble(data, available, *, fit=False):
    if data == {"skip": True}:
        return None
    fields(data, "name parts stages")
    name, parts, stages = data["name"], data["parts"], data["stages"]
    require(
        isinstance(name, str)
        and 0 < len(name.strip()) <= 48
        and isinstance(parts, list)
        and 5 <= len(parts) <= 36,
        f"作品须具名且含5至36件，当前{len(parts) if isinstance(parts, list) else 0}件。可缩减为约12件，不必在每张台上放置。",
    )
    if isinstance(stages, dict):
        stages = sequence(stages, len(parts))
    require(
        isinstance(stages, list) and 1 <= len(stages) <= min(12, len(available)),
        "stages 只能选择本室有支承面的工位，每台最多一个阶段",
    )
    require(
        all(
            isinstance(row, list)
            and len(row) == 2
            and all(type(x) is int for x in row)
            and row[0] in available
            and 3 <= row[1] <= len(parts)
            for row in stages
        ),
        "stages 每行使用可用台号和3至" + str(len(parts)) + "间的实际进度",
    )
    counts = {str(i): n for i, n in stages}
    require(
        len(counts) == len(stages) == len(set(counts.values()))
        and max(counts.values()) == len(parts),
        "工位与进度分别不能重复，最大进度为" + str(len(parts)),
    )
    require(
        sum(counts.values()) <= 108,
        f"各台进度合计{sum(counts.values())}件，超过108。可用等距进度，按spreadLimits选部件数，保留用户点名的各组。",
    )
    built = []
    for i, row in enumerate(parts, 1):
        require(isinstance(row, list) and len(row) == 7, f"第{i}件须用七项数组")
        label, col, l, f, r, t, h = row
        require(
            isinstance(label, str)
            and 0 < len(label.strip()) <= 36
            and col in COLORS
            and all(type(v) is int for v in row[2:])
            and 4 <= h <= 720,
            f"第{i}件需有效名称及 colors 色号。坐标与厚度用整数毫米，厚度4至720。",
        )
        for left, right, lo, hi, limit in (
            ("左", "右", l, r, 900),
            ("前", "后", f, t, 820),
        ):
            require(
                0 <= lo <= hi - 4 <= limit - 4,
                f"第{i}件「{label}」{left}={lo}、{right}={hi}，跨度{hi - lo}毫米。"
                f"两端是绝对坐标，须 0 ≤ {left} ≤ {limit - 4}，{left}+4 ≤ {right} ≤ {limit}。"
                f"若保留{left}端，{right}端至少为{lo + 4}，超出范围则整体移入。检查所有同类构件。",
            )
        base, bearing, support = contact(built, l, f, r, t)
        if fit and bearing < 3:
            # A delegated prop may slide by at most 2 mm per axis. Preserve
            # its dimensions, vertical datum and supporting part.
            shifts = (0, -1, 1, -2, 2)
            for _, dx, dy in sorted(
                (x * x + y * y, x, y) for x in shifts for y in shifts
            ):
                rect = [l + dx, f + dy, r + dx, t + dy]
                if rect[0] < 0 or rect[1] < 0 or rect[2] > 900 or rect[3] > 820:
                    continue
                z, overlap, below = contact(built, *rect)
                if z == base and overlap >= 3 and below == support:
                    row = [label, col, *rect, h]
                    bearing = overlap
                    break
        require(
            base + h <= 720,
            f"{label} 底高{base}再加{h}超过720毫米。检查相交投影，直角处只贴边不要交叉",
        )
        require(
            bearing >= 3,
            f"第{i}件「{label}」落在「{support}」顶面 {base} 毫米处，最短支承只有{bearing}毫米，需至少3×3毫米重叠。移动该件底面，或避开误搭的高件。",
        )
        built.append(row + [base])
    return dict(version=VERSION, name=name, parts=built, stages=counts)


def design(run, propose, parent, text, room):
    values = room.get("equipment")
    if (
        not isinstance(values, list)
        or not 2 <= len(values) <= 12
        or len(run.tasks) >= 90
        or parent.depth >= 6
    ):
        return
    available = {i: k for i, k in enumerate(values, 1) if k in PROCESSES}
    if not available:
        return
    t = run.part(
        parent, next(iter(parent.scope)), "piece", room["name"] + " · 在制件装配"
    )
    groups = room.get("workroom", {}).get("groups", [])
    scope = getattr(run, "intent", None) or {}
    fit = bool(
        scope.get("grounds")
        and not scope.get("interior")
        and not getattr(run, "approved_changes", None)
    )
    piece = propose(
        run,
        "E",
        "build",
        GUIDE,
        dict(
            intent=text,
            room=room["name"],
            technology=room["technology"],
            available=[
                dict(
                    no=i,
                    activity=PROCESSES[k],
                    group=groups[i - 1] if i <= len(groups) else None,
                )
                for i, k in available.items()
            ],
            colors=COLORS,
            spreadLimits=[
                dict(benches=n, minParts=n + 2, maxParts=min(36, 216 // n - 3))
                for n in range(2, len(available) + 1)
            ],
        ),
        lambda data: assemble(data, available, fit=fit),
        t,
        alternative=lambda exc: False,
    )
    if piece is False:
        run.warnings.append(room["name"] + " · 在制件未通过装配检查，保留原台面工序")
    if piece:
        room["workroom"]["piece"] = piece
    run.log("bench_piece", version=VERSION, task=t.id, room=room["id"], piece=piece)
    run.deliver(t, t.brief(), {next(iter(t.scope)): digest(canonical(piece))}, uid())


def build(block, process, serial, piece, n):
    from .work_surfaces import build as furnish

    # A left bay for the tool set. The right-hand study keeps the submitted scale.
    def compact(tool, color, x, y, z, w, d, h):
        block(tool, color, -0.515 + x * 0.50, y, z, w * 0.50, d, h)

    furnish(compact, process, serial)
    for _, col, l, f, r, t, h, z in piece["parts"][:n]:
        block(
            "piecePart",
            col,
            0.08 + (l + r) / 2000,
            -0.41 + (f + t) / 2000,
            0.95 + z / 1000,
            (r - l) / 1000,
            (t - f) / 1000,
            h / 1000,
        )


def evidence(parts):
    cells = [x for x in parts if x[1] == "piecePart"]
    if not cells:
        return
    top = next((x for x in parts if x[1] == "top"), None)
    if top is None:
        return
    below = [top]
    for v in sorted(cells, key=lambda p: p[5] - p[8] / 2):
        if not any(
            abs(v[5] - p[5] - (v[8] + p[8]) / 2) <= 2e-6
            and all(abs(v[j] - p[j]) < (v[j + 3] + p[j + 3]) / 2 - 2e-6 for j in (3, 4))
            for p in below
        ):
            return
        below.append(v)
    return dict(
        parts=len(cells),
        extentM=[
            round(
                max(v[j] + v[j + 3] / 2 for v in cells)
                - min(v[j] - v[j + 3] / 2 for v in cells),
                4,
            )
            for j in (3, 4, 5)
        ],
    )
