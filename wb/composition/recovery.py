"""Bounded, data-only repairs before compiling Shape-1 in an assigned envelope."""

from copy import deepcopy
from math import ceil, sqrt

from wb.common import Invalid, number, require

from .geometry import PARTS, TOOLS


def operations(lines, parse, nested=False):
    require(
        isinstance(lines, list) and 1 <= len(lines) <= 22, "指令条数应在 1 至 22 之间"
    )
    out = []
    for raw in lines:
        if isinstance(raw, str) and len(raw.split()) == 14:
            # Unroll an extra array dimension only if within the instruction budget.
            t = raw.split()
            first = parse(" ".join(t[:11]))
            second = parse(" ".join(t[:8] + t[11:]))
            axis, n, gap = second[8]
            require(
                axis in ("x", "y", "z")
                and axis != first[8][0]
                and 2 <= n <= 22
                and number(gap, 0.001),
                "双轴阵列参数无效",
            )
            seq = []
            for i in range(n):
                op = deepcopy(first)
                op[2 + "xyz".index(axis)] += gap * i
                seq.append(op)
        else:
            seq = [deepcopy(parse(raw))]
        for op in seq:
            require(
                isinstance(op, list)
                and len(op) in (8, 9)
                and all(number(v) for v in op[2:8])
                and min(op[5:8]) > 0,
                "需要正数尺寸和有限坐标",
            )
            if len(op) == 9:
                a = op[8]
                require(
                    isinstance(a, list)
                    and len(a) == 3
                    and a[0] in ("x", "y", "z", "orbit")
                    and type(a[1]) is int
                    and 2 <= a[1] <= 32
                    and number(a[2]),
                    "阵列参数不合法",
                )
                axis, n, gap = a
                if axis == "orbit":
                    require(not nested, "子件不可使用环形阵列")
                    a[2] = 0
                    if op[2] == op[3] == 50:
                        op[2] = 78.0
                else:
                    j = 2 + "xyz".index(axis)
                    if gap < 0:
                        op[j] += gap * (n - 1)
                    gap = abs(gap) or 90 / n
                    if nested or op[j] + gap * (n - 1) > 100 or op[j] < 0:
                        # Preserve the count, recenter the run, reduce pitch only as needed.
                        width = min(op[j + 3], 94 / n)
                        op[j + 3] = width
                        gap = min(gap, (100 - width) / (n - 1))
                        op[j] = max(
                            width / 2, min(op[j], 100 - width / 2 - gap * (n - 1))
                        )
                    a[2] = gap
            for l in range(3):
                j = 2 + l
                if nested or op[j] < -25 or op[j] > 125 or op[j + 3] > 125:
                    op[j + 3] = min(100, op[j + 3])
                    op[j] = max(op[j + 3] / 2, min(op[j], 100 - op[j + 3] / 2))
            if op not in out:
                out.append(op)
            require(len(out) <= 22, "展开双轴阵列后超过 22 条，请拆分任务")
    # Two runs can share just the first or last element. Retain the compact
    # runs when possible, and never drop a requested feature count silently.
    seen = set()
    result = []
    for op in out:
        axis, n, gap = op[8] if len(op) == 9 else ("x", 1, 0)
        if axis == "orbit":
            result.append(op)
            continue
        pieces = []
        for i in range(n):
            part = op[:8]
            part[2 + "xyz".index(axis)] += i * gap
            key = (part[0], *(round(v, 6) for v in part[2:]))
            if key not in seen:
                seen.add(key)
                pieces.append(part)
        if len(pieces) == n:
            result.append(op)
        elif len(pieces) > 1:
            j = 2 + "xyz".index(axis)
            if all(
                abs(pieces[i][j] - pieces[i - 1][j] - gap) < 1e-7
                for i in range(1, len(pieces))
            ):
                result.append([*pieces[0], [axis, len(pieces), gap]])
            else:
                result.extend(pieces)
        else:
            result.extend(pieces)
    return result


def fallback_shape(item):
    """Keep named features and counts; detail the mounting and trim in local axes."""
    required = item["features"]
    require(all(t in TOOLS for t in required), "未登记的工具不参与替代")
    if (
        len(required) == 1
        and next(iter(required)) in PARTS
        and next(iter(required.values())) == 1
    ):
        return [[next(iter(required)), "oak", 50, 50, 50, 100, 100, 100]]
    rows = []
    for i, (tool, n) in enumerate(required.items()):
        total = len(required)
        y = 50
        if total > 1:
            z = 8 + (i + 0.5) * 90 / total
            height = 90 / total
        else:
            z, height = 51, 86
        op = [tool, "teal" if i % 2 else "stone", 50 / n, y, z, 94 / n, 96, height]
        if n > 1:
            op.append(["x", n, 100 / n])
        rows.append(op)
    return rows + [
        ["box", "iron", 50, 50, 3, 100, 100, 6],
        ["frame", "brass", 50, 50, 7, 98, 98, 2],
        ["box", "brass", 50, 50, 99, 90, 90, 2],
    ]


def zones(specs):
    result = {}
    for k, item in specs.items():
        n = item["count"]
        cols = 2 if item["region"] == "flanks" else ceil(sqrt(n))
        result[k] = [50, 50, 0, 0, min(n, cols), "south"]
    return dict(zones=result)


def reason_hint(exc):
    message = str(exc)
    for key, tip in (
        (
            "重复 JSON 键",
            "每个对象内同名键只写一次。多项记录分别放进数组，单值字段只保留一条证据。",
        ),
        ("遮挡", "关键面移到正面 y=0 附近，外框后移，减少重复饰板。"),
        ("穿插", "错开接触面，保留外廓，先简化冲突的附饰。"),
        ("阵列", "保留数量，按可用长度除以份数计算节距。"),
        ("薄", "核对门楣、板厚与净高，减少层数或改用平顶。"),
        ("预算", "保留轮廓、用途和关键工具，减少非必要重复部件。"),
        ("超限", "重新核对预算，保留标志性部件并减少非必要装饰。"),
        ("工具", "逐项复核 required；工具名必须是每条的第一个词。"),
        ("分室", "按净宽和最小开间减少房间数，保留原用途。"),
    ):
        if key in message:
            return tip
    return "保留已确认的尺寸和用途，换一种可执行的构造，严格遵守字段约定。"


def recoverable(exc):
    return isinstance(exc, Invalid) and not str(exc).startswith(
        (
            "鉴权",
            "余额",
            "访问被拒",
            "模型未检测",
            "动作未获授权",
            "拒绝",
            "任务已取消",
            "用户取消",
            "修改已取消",
            "请在本机凭据",
            "本机凭据",
            "模型或请求参数错误",
            "服务限流",
            "请在配置",
            "责任 E 未通过",
            "拒绝凭据",
        )
    )
