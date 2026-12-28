"""Readable print projections of the full trace and field acceptance record."""

from .graphics import bodypage, e, table
from .models import cases, quality, trace


def fieldwork():
    uc = {c.code: c for c in cases()}
    qs = quality()
    rows = []
    for key, (link, file, test) in sorted(
        trace().items(), key=lambda pair: (pair[0][0] == "N", pair[0])
    ):
        c = uc[link]
        label = c.name if key.startswith("R") else qs[key][0]
        rows.append((key + "　" + label, link + " / AT" + c.number, file, test))
    for i in range(0, 36, 9):
        h = table(
            ("需求", "模型 / 验收", "实现入口", "代表检查"), rows[i : i + 9], "matrix"
        )
        h += "<p>检查引用提供定位入口。每个场景可由多项检查共同覆盖，存在单一自动检查不能证明整个验收目标成立。详查 trace.md 的相对路径及 tests.json 的执行记录。</p>"
        yield bodypage(
            f"附录 A{i // 9 + 1}　从需求到验收",
            h,
            tag="TRACEABILITY　/　追踪矩阵",
            fixed=True,
        )
    items = list(uc.values())
    for i in range(0, len(items), 2):
        a, b = items[i : i + 2]
        h = "<p>执行前记录环境、权限、正式基准和依赖能力。实测与预期不符时保留请求号与脱敏证据，注明是否影响正式项目。表内空栏供现场人员填写。</p>"
        for c in (a, b):
            h += f"<h3>AT{c.number}　{e(c.name)}</h3><p>{e(c.acceptance)}</p>"
            h += table(
                ("观察项目", "现场记录"),
                [
                    ("反向操作", c.negative),
                    ("判定条件", c.guard),
                    ("实际与证据", "　"),
                    ("结论与责任人", "　"),
                ],
                "short field",
            )
        h += "<p>日期　____________　　设备与项目修订　________________　　执行人　____________</p>"
        yield bodypage(
            f"附录 B　AT{a.number} 与 AT{b.number}",
            h,
            tag="ACCEPTANCE　/　待现场走查",
            fixed=True,
        )
