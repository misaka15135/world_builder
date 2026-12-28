"""Implementation-level review sheets. Parse declarations without executing product code."""

import ast
import re
from collections import defaultdict
from importlib.util import resolve_name

from .graphics import bodypage, chapters, e, figure, line, note, rect, svg, table, text
from .models import ROOT, SRC, read, trace

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def groups():
    seen = set()
    for row in read(SRC / "design-map.txt").splitlines():
        if not row or row.startswith("#"):
            continue
        label, no, modules, rule, check = row.split("|")
        files = modules.split()
        for m in files:
            assert m not in seen and (ROOT / "wb" / (m + ".py")).is_file(), m
            seen.add(m)
        yield label, no, files, rule, check


def cut(value, limit):
    s = " ".join(str(value).split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def unique(values, n):
    return list(dict.fromkeys(x for x in values if x))[:n]


def identify(p):
    return ".".join(p.relative_to(ROOT).with_suffix("").parts)


def imports():
    paths = list((ROOT / "wb").rglob("*.py"))
    names = {identify(p) for p in paths}
    links = defaultdict(set)
    inbound = defaultdict(set)
    tests = defaultdict(set)
    for p in paths + list((ROOT / "tests").rglob("*.py")):
        key = identify(p)
        if key.endswith(".__init__"):
            continue
        root = key.rsplit(".", 1)[0]
        tree = ast.parse(read(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                target = resolve_name("." * node.level + (node.module or ""), root)
                refs = [target, *[target + "." + a.name for a in node.names]]
            elif isinstance(node, ast.Import):
                refs = [a.name for a in node.names]
            else:
                continue
            for m in refs:
                if m not in names or m == key:
                    continue
                if key.startswith("tests."):
                    tests[m].add(p.relative_to(ROOT).as_posix())
                else:
                    links[key].add(m)
                    inbound[m].add(key)
    return links, inbound, tests


def short_name(x):
    return x.removeprefix("wb.")


def deps(key, left, right, test):
    inputs = [short_name(i) for i in sorted(left)[:3]]
    if not inputs:
        inputs = [t.split("/")[-1][:-3] for t in sorted(test)[:2]]
    outputs = [
        short_name(i) for i in sorted(right, key=lambda n: (n == "wb.common", n))[:3]
    ]
    sh = (
        rect(224, 31, 212, 73, "#133d51", 4, "#133d51")
        + text(330, 59, short_name(key), 14, "white", True, 199)
        + text(330, 86, "当前构件", 12, "#a9e2d8")
    )
    for items, x in [(inputs, 96), (outputs, 564)]:
        if not items:
            sh += text(x, 72, "无静态模块边", 12, "#4b7076")
        for i, label in enumerate(items):
            y = 66 + (i - (len(items) - 1) / 2) * 43
            sh += rect(x - 91, y - 17, 182, 34) + text(x, y + 5, label, 13, limit=174)
            if x < 330:
                sh += line(x + 91, y, 223, 67)
            else:
                sh += line(437, 67, x - 91, y)
    return svg(133, sh)


def declarations(tree):
    result = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for fn in node.body:
                if isinstance(fn, FUNCTIONS):
                    result.append((node.name + ".", fn))
        if isinstance(node, FUNCTIONS):
            result.append(("", node))
    return result


def brief_return(node):
    v = node.value
    if v is None:
        return "无返回值"
    if isinstance(v, ast.Dict):
        return "映射 " + ", ".join(
            str(k.value) for k in v.keys if isinstance(k, ast.Constant)
        )
    if isinstance(v, ast.Call):
        if isinstance(v.func, ast.Name) and v.func.id == "dict":
            return "记录 " + ", ".join(k.arg or "…" for k in v.keywords)
        return "由 " + ast.unparse(v.func) + " 返回"
    if isinstance(v, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        return "按 " + ast.unparse(v.generators[0].iter) + " 推导"
    return ast.unparse(v)


def effects(f):
    calls = []
    changes = []
    checks = []
    outcomes = []
    for x in sorted(ast.walk(f), key=lambda n: getattr(n, "lineno", 0)):
        if isinstance(x, ast.Call):
            name = ast.unparse(x.func)
            if name == "require" and len(x.args) > 1:
                checks.append(
                    (x.lineno, ast.unparse(x.args[0]), ast.unparse(x.args[1]))
                )
            elif name.endswith(
                (
                    ".append",
                    ".update",
                    ".add",
                    ".pop",
                    ".save",
                    ".write_bytes",
                    ".extend",
                    ".clear",
                    ".remove",
                    ".discard",
                    ".close",
                )
            ):
                changes.append(name)
            elif name not in (
                "len",
                "list",
                "dict",
                "set",
                "str",
                "isinstance",
                "range",
                "int",
                "tuple",
                "enumerate",
                "float",
                "next",
                "zip",
                "sorted",
                "sum",
                "min",
                "max",
                "any",
                "all",
                "abs",
                "bool",
                "round",
            ) and not name.endswith((".get", ".items", ".values")):
                calls.append(name)
        if isinstance(x, ast.Assign):
            for t in x.targets:
                if isinstance(t, (ast.Subscript, ast.Attribute)):
                    changes.append(ast.unparse(t))
        if isinstance(x, ast.Return):
            outcomes.append(brief_return(x))
        if isinstance(x, ast.Raise) and x.exc is not None:
            checks.append((x.lineno, "异常出口", ast.unparse(x.exc)))
    return unique(calls, 4), unique(changes, 4), checks, unique(outcomes, 3)


def operation(prefix, fn, info):
    calls, changes, checks, outcomes = info
    signature = (
        prefix + fn.name + "(" + re.sub("^self,? ?", "", ast.unparse(fn.args)) + ")"
    )
    brief = []
    if changes:
        brief.append("写入或操作 " + cut("、".join(changes), 56))
    if calls:
        brief.append("协作 " + cut("、".join(calls), 50))
    if outcomes:
        brief.append("返回路径 " + cut(" / ".join(outcomes), 59))
    if not brief:
        brief.append(cut(ast.get_docstring(fn) or ast.unparse(fn.body[-1]), 76))
    return (f"L{fn.lineno}　" + cut(signature, 95), "。".join(brief[:2]))


def decisions(selected, effects_by_id):
    guards = []
    choices = []
    for _, f in selected:
        for pos, test, error in effects_by_id[f][2]:
            guards.append((f"L{pos}", cut(test, 66), cut(error.strip("'"), 65)))
        branches = [b for b in ast.walk(f) if isinstance(b, ast.If)]
        for node in branches:
            body = node.body[0]
            summary = ast.unparse(body).splitlines()[0]
            choices.append(
                (f"L{node.lineno}", cut(ast.unparse(node.test), 66), cut(summary, 66))
            )
    return (guards + choices)[:3]


def classinfo(tree):
    fields = []
    for n in tree.body:
        if not isinstance(n, ast.ClassDef):
            continue
        attrs = [ast.unparse(f.target) for f in n.body if isinstance(f, ast.AnnAssign)]
        attrs += unique(
            (
                x.attr
                for x in ast.walk(n)
                if isinstance(x, ast.Attribute)
                and isinstance(x.value, ast.Name)
                and x.value.id == "self"
                and isinstance(x.ctx, ast.Store)
            ),
            12,
        )
        bases = [ast.unparse(b) for b in n.bases]
        note = "继承 " + "、".join(bases) if bases else ""
        if attrs:
            note += ("，" if note else "") + "成员 " + ", ".join(attrs)
        if not note:
            note = ast.get_docstring(n) or "协作入口 " + "、".join(
                f.name for f in n.body if isinstance(f, FUNCTIONS)
            )
        fields.append((n.name, cut(note, 113)))
    return fields


def sheet(code, group, no, mod, edges):
    key = "wb." + mod.replace("/", ".")
    path = ROOT / "wb" / (mod + ".py")
    tree = ast.parse(read(path))
    links, inbound, tests = edges
    label = short_name(key)
    purpose = ast.get_docstring(tree)
    names = declarations(tree)
    types = classinfo(tree)
    descriptions = [
        (n.name, ast.get_docstring(n))
        for n in tree.body
        if isinstance(n, (*FUNCTIONS, ast.ClassDef)) and ast.get_docstring(n)
    ]
    if not purpose:
        purpose = (
            descriptions[0][1]
            if descriptions
            else " · ".join(n.name for n in tree.body if isinstance(n, ast.ClassDef))
        )
    h = f"<p><code>wb/{e(mod)}.py</code>　·　{len(types)} 个类　·　{len(names)} 个顶层函数或直接方法</p>"
    h += f"<p>{e(cut(purpose, 230))}</p>"
    h += figure(
        f"图 {code}　导入方向。业务入边 {len(inbound[key])} 条，出边 {len(links[key])} 条，图中每侧最多列三项。",
        deps(key, inbound[key], links[key], tests[key]),
    )
    if types:
        h += table(("类型", "继承、状态或协议"), types[:3], "short")
    ranked = sorted(
        names,
        key=lambda z: (
            z[1].name.startswith("_") and z[1].name != "__init__",
            -min(80, z[1].end_lineno - z[1].lineno),
            z[1].lineno,
        ),
    )
    selected = sorted(ranked[: (4 if types else 6)], key=lambda z: z[1].lineno)
    effects_by_id = {f: effects(f) for _, f in selected}
    if selected:
        h += table(
            ("方法及输入参数", "写入、调用或返回摘要"),
            [operation(prefix, f, effects_by_id[f]) for prefix, f in selected],
        )
    checks = decisions(selected, effects_by_id)
    if checks:
        h += table(("行号", "所需条件或分支", "失败信息或分支首动作"), checks, "guards")
    elif descriptions:
        h += table(
            ("符号", "声明的适用条件"),
            [(k, cut(v, 140)) for k, v in descriptions[:3]],
            "short",
        )
    else:
        aliases = [
            (ast.unparse(a.targets[0]), cut(ast.unparse(a.value), 74))
            for a in tree.body
            if isinstance(a, ast.Assign)
        ]
        if aliases:
            h += table(("声明", "配置或协议常量"), aliases[:3], "short")
    evidence = sorted(tests[key])
    if evidence:
        h += note("直接引用该模块的测试", "　·　".join(evidence[:3]))
    else:
        h += note(
            "场景级回归入口",
            "UC"
            + no
            + "　"
            + trace_lookup["R" + no][2]
            + "。未找到直接导入该模块的测试文件，不能据此断言其分支已覆盖。",
        )
    return bodypage(
        code + "　" + label, h, "", f"UC{no}　 /　 {group}　 /　 实现对照", True
    )


trace_lookup = trace()


def design():
    from .uml import implementation_models

    yield from chapters(
        "collaboration.md", "S　/　工作室运行设计", extra=implementation_models
    )
    yield from chapters("components.md", "K　/　场景与资源算法", prefix="K")
    edges = imports()
    h = """<h3>使用说明</h3><p>下列分组按变更问题组织。每组入口给出设计边界、复核策略和模块索引。组件页列实际源文件及行号，适合在代码评审中回到具体实现。条目按源代码读取，对照版本为本册封面版本。对外契约以概要设计的接口目录和发布的两份 OpenAPI 为准。</p>
    <h3>从需求找到调用关系</h3><p>例如从 UC15 的交接冲突出发，先看 S03、S04，再查会话与编辑权组。MemberRequest 承担请求再验证，Member 协调选择。StudioProjects 只负责目录及持有关系，Project 负责源文件身份。若改动跨标签页行为，应同时复核客户端请求关联和并发测试。</p>
    <h3>静态摘要的解释</h3>"""
    h += table(
        ("栏目", "取样规则与局限"),
        [
            (
                "导入图",
                "箭头指向被导入模块，按明确的模块导入计算。无产品入边时可显示测试来源。不能推导运行频次、循环次数或动态注入对象。",
            ),
            (
                "类型",
                "列出至多三个类，字段来自类型声明与实例写入，包含条件路径上的赋值，不能推定每条路径都有该字段。",
            ),
            (
                "方法",
                "优先公开入口和构造方法，按方法体规模取样后还原源顺序。省略 self。写入包括局部容器操作，调用含嵌套函数，均不代表必经路径。",
            ),
            (
                "控制条件",
                "require 行列通过所需的条件及拒绝原因，异常出口列抛出对象。普通 if 行列条件为真时的首动作。省略号指表达式有节选。",
            ),
            (
                "检查",
                "按测试直接导入的模块索引，未直接引用时列相关用例的测试。执行结果和未测项见测试与验收报告。",
            ),
        ],
        "short",
    )
    h += note(
        "维护原则",
        "对高风险变更先核对设计约束，再修改对应实现与用例，最后重建本册。静态索引无法代替实际调用、视角检查或用户验收。",
    )
    yield bodypage("D　构件索引与阅读方法", h, tag="D　/　源代码审查", fixed=True)
    for i, (label, no, mods, policy, check) in enumerate(groups(), 1):
        section = f"D{i:02}"
        rows = []
        for j, m in enumerate(mods, 1):
            k = "wb." + m.replace("/", ".")
            rows.append(
                (
                    f"{section}.{j:02}",
                    m,
                    str(len(edges[1][k])),
                    str(len(edges[0][k])),
                    str(len(edges[2][k])),
                )
            )
        h = note("变更边界", policy)
        h += table(
            ("条目", "模块路径（wb/ 下）", "入边", "出边", "直接测试文件"),
            rows,
            "moduleindex",
        )
        h += note("联动复核", check)
        h += (
            "<p>UC"
            + no
            + "　/　代表检查　<code>"
            + e(trace_lookup["R" + no][2])
            + "</code></p>"
        )
        yield bodypage(
            section + "　" + label, h, tag="D　/　变更范围与静态依赖", fixed=True
        )
        for j, m in enumerate(mods, 1):
            yield sheet(f"{section}.{j:02}", label, no, m, edges)
