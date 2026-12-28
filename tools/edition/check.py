"""Cross-check the editable C2.121 sources without Word or rendered artifacts."""

import argparse
import ast
import json
import re
from collections import Counter
from pathlib import Path

from wb import VERSION

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "spec/edition"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    text = path.read_text(encoding="utf-8-sig")
    require(text.strip(), f"文件为空 {path}")
    return text


def manuscripts():
    docs = {
        key: read(SRC / f"{key}.md")
        for key in ("req", "analysis", "arch", "detail", "plan")
    }
    for key in ("interfaces", "data"):
        mark = f"[[{key}]]"
        require(docs["arch"].splitlines().count(mark) == 1, f"arch.md 需要一处 {mark}")
        docs["arch"] = docs["arch"].replace(mark, read(SRC / f"{key}.md"))
    return docs


def rows(text):
    for line in text.splitlines():
        if line.startswith("|") and line.endswith("|"):
            yield [field.strip() for field in line[1:-1].split("|")]


def check_cases(docs):
    groups, cases = {}, {}
    for line in docs["req"].splitlines():
        if m := re.fullmatch(r"## [\d.]+ (.+子系统)", line):
            group = m[1]
            require(group not in groups, f"重复子系统 {group}")
            groups[group] = []
        if m := re.fullmatch(r"### [\d.]+ (UC\d+) (.+)", line):
            code, label = m.groups()
            require(groups and code not in cases, f"用例缺少主责或编号重复 {code}")
            groups[group].append(code)
            cases[code] = label
    require(len(groups) == 4 and all(groups.values()), "需要四个有用例的子系统")
    require(
        set(cases) == {f"UC{i:02d}" for i in range(1, 9)}, "需求须覆盖 UC01 至 UC08"
    )
    for key, text in docs.items():
        require(
            set(re.findall(r"UC\d+", text)) == cases.keys(), f"{key}.md 用例范围不符"
        )
        for ref in re.findall(
            r"(?:wb|tests|ui|tools)/[a-zA-Z0-9_./-]+\.(?:m?js|py|json)\b", text
        ):
            require((ROOT / ref).is_file(), f"{key}.md 引用了缺失的文件 {ref}")
    for key in ("analysis", "arch"):
        for group, codes in groups.items():
            expected = "、".join(f"{c} {cases[c]}" for c in codes)
            match = any(
                row[0].removesuffix("子系统") == group.removesuffix("子系统")
                and expected in row
                for row in rows(docs[key])
            )
            require(match, f"{key}.md 未按需求分配 {group} 的用例")
    for code, name in cases.items():
        require(f"{code} {name}" in docs["detail"], f"详细设计未引用 {code} {name}")
        require(
            any(row[0] == f"{code} {name}" for row in rows(docs["plan"])),
            f"待办缺少 {code} {name}",
        )
    return groups, cases


def check_figures(docs, groups, cases):
    models = {p.stem: read(p).strip() for p in (SRC / "models").glob("*.puml")}
    screens = {p.stem: p for p in (SRC / "screens").glob("*.png")}
    require(not models.keys() & screens.keys(), "图源与截图不能同名")
    for name, body in models.items():
        require(
            any(
                body.startswith("@start" + t) and body.endswith("@end" + t)
                for t in ("uml", "dot")
            ),
            f"{name}.puml 起止指令不完整",
        )
        for rel in re.findall(r"^!include\s+(\S+)", body, re.M):
            require((SRC / "models" / rel).is_file(), f"{name}.puml 缺少依赖 {rel}")
    for path in screens.values():
        with path.open("rb") as stream:
            require(stream.read(8) == b"\x89PNG\r\n\x1a\n", f"截图不是 PNG {path}")
    refs = {}
    for key, text in docs.items():
        refs[key] = {}
        for number, line in enumerate(text.splitlines(), 1):
            if "[[" not in line and "]]" not in line:
                continue
            match = re.fullmatch(r"\[\[([\w-]+) (\S.*)\]\]", line.strip())
            where = f"{key}.md:{number}"
            require(match, f"{where} 图示引用格式错误")
            name, caption = match.groups()
            require(
                name in models or name in screens,
                f"{where} 缺少 {name}.puml 或 {name}.png",
            )
            refs[key][name] = caption
    used = set().union(*refs.values())
    require(not models.keys() - used, f"未引用图源 {sorted(models.keys() - used)}")
    require(screens.keys() & refs["arch"].keys(), "概要设计缺少真实工作台截图")
    require(not screens.keys() - used, f"未引用截图 {sorted(screens.keys() - used)}")
    for code, label in cases.items():
        for prefix in ("act", "swim", "seq"):
            name = prefix + code[2:]
            require(label in refs["analysis"].get(name, ""), f"{name} 与 {code} 不对应")
    for index, (group, codes) in enumerate(groups.items(), 1):
        scoped = [k for k, title in refs["req"].items() if group in title]
        require(scoped, f"缺少 {group} 的用例图")
        for name in ("req_uc", *scoped):
            packages = dict(
                re.findall(r'package "([^"]+)"[^\n{]*\{([^}]+)\}', models[name])
            )
            labels = re.findall(r'usecase "([^"]+)"', packages.get(group, ""))
            require(
                sorted(labels) == sorted(cases[c] for c in codes),
                f"{name} 中的 {group} 用例不符",
            )
        require(group in models["software"], f"架构图缺少 {group}")
        key = f"design{index:02d}"
        require(group in refs["detail"].get(key, ""), f"{key} 设计类图缺少 {group}")
    print(f"{len(models)} 个模型，{len(used & screens.keys())} 张已引用截图")
    return models


def check_api(text, groups):
    routes = json.loads(read(ROOT / "ui/routes.json"))
    by_name = {}
    actions = {}
    for schema_path, count in (("studio/openapi.json", 16), ("openapi.json", 12)):
        studio = schema_path.startswith("studio/")
        schema = json.loads(read(ROOT / "spec" / schema_path))
        require(schema["info"]["version"] == VERSION, f"{schema_path} 版本不符")
        operations = {}
        for path, verbs in schema["paths"].items():
            require(path.startswith("/api/v2/"), f"公开契约含旧路径 {path}")
            for method, op in verbs.items():
                name = op["operationId"]
                require(name not in operations, f"重复操作 {name}")
                pair = [method.upper(), path]
                require(routes.get(name) == pair, f"浏览器路由不匹配 {name}")
                operations[name] = op["tags"][0]
                if studio:
                    by_name[name] = pair
                    body = (
                        op.get("requestBody", {})
                        .get("content", {})
                        .get("application/json", {})
                    )
                    actions[name] = (
                        body.get("schema", {})
                        .get("discriminator", {})
                        .get("mapping", {})
                    )
        require(len(operations) == count, f"{schema_path} 操作数应为 {count}")
        if studio:
            require(
                Counter(operations.values()) == {g: 4 for g in groups},
                "子系统接口分组不符",
            )
            require(routes.keys() == operations.keys(), "浏览器包含未公开的操作")
    seen = set()
    for verb, *columns in rows(text):
        if not re.match(r"[A-Z]+ /", verb):
            continue
        name = columns[0]
        require(
            name not in seen and by_name.get(name) == verb.split(),
            f"接口表不符 {name} {verb}",
        )
        seen.add(name)
        for action in actions[name]:
            require(f"`{action}`" in columns[1], f"接口表 {name} 缺少动作 {action}")
    require(seen == by_name.keys(), f"概要设计缺少接口 {sorted(by_name.keys() - seen)}")
    return {path.rsplit("/", 1)[1] for _, path in by_name.values()}


def check_trace(text, resources, groups, cases, models):
    app = ROOT / "wb/application"
    modules, tests, used = {}, {}, set()
    for key, *fields in rows(text):
        if key not in cases:
            continue
        paths = fields[0].split("、")
        if paths[0].endswith(".py") and "/" not in paths[0]:
            require(key not in modules, f"实施表重复 {key}")
            modules[key] = set(paths)
            used.update(fields[1].split("、"))
        elif paths[0].startswith("tests/"):
            require(key not in tests, f"测试表重复 {key}")
            tests[key] = set(paths)
    require(modules.keys() == tests.keys() == cases.keys(), "各用例都需实现和测试入口")
    require(used == resources, f"开发计划的接口资源与契约不符 {used ^ resources}")
    services = {}
    for name in set.union(*modules.values()):
        tree = ast.parse(read(app / name), filename=name)
        for cls in tree.body:
            if isinstance(cls, ast.ClassDef) and any(
                isinstance(m, ast.FunctionDef) and m.name == "operations"
                for m in cls.body
            ):
                services[cls.name] = name
    require(len(services) == len(groups), "应用层未覆盖四个业务服务")
    owners = set()
    for i, codes in enumerate(groups.values(), 1):
        design = models[f"design{i:02d}"]
        classes = set(re.findall(r"^class\s+(\w+)", design, re.M))
        # A service may also appear as a dependency in another group's diagram.
        implementations = set.union(*(modules[code] for code in codes))
        owners.update(
            c for c in classes & services.keys() if services[c] in implementations
        )
    require(
        owners == services.keys(),
        f"设计图与开发计划遗漏应用服务 {services.keys() - owners}",
    )
    checks = set.union(*tests.values())
    for name in checks:
        require(name.startswith("tests/"), f"测试引用不在测试目录 {name}")
        source = read(ROOT / name)
        if name.endswith(".py"):
            valid = any(
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_")
                for node in ast.walk(ast.parse(source, filename=name))
            )
        else:
            valid = name.endswith(".mjs") and re.search(r"\btest\(", source)
        require(valid, f"缺少可执行的测试定义 {name}")
    print(f"{len(services)} 个应用服务，{len(checks)} 份测试源文件")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="只读检查本版规约、契约与实现"
    )
    parser.parse_args()
    docs = manuscripts()
    groups, cases = check_cases(docs)
    models = check_figures(docs, groups, cases)
    resources = check_api(docs["arch"], groups)
    check_trace(docs["plan"], resources, groups, cases, models)
    print(f"{VERSION} 四个子系统，八个用例，工作室 16 项操作，桌面 12 项操作")


if __name__ == "__main__":
    main()
