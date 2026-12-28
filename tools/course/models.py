"""WB-Course 1.0. Traceability is keyed by use case, never by printed page."""

import ast
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

VERSION = "C2.120"  # Archived course edition. Current sources live in spec/edition.

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "spec/studio"
OUT = ROOT / f"dist/WorldBuilder-{VERSION}-course"


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def split(text):
    heads = re.split(r"(?m)^## (.+)\n", text)
    return list(zip(heads[1::2], heads[2::2]))


@dataclass
class Case:
    code: str
    name: str
    actor: str
    view: str
    control: str
    entity: str
    peer: str
    group: str
    path: str
    fields: str
    goal: str
    actions: str
    ownership: str
    messages: list
    states: list
    guard: str
    negative: str
    acceptance: str
    body: str

    @property
    def number(self):
        return self.code[-2:]

    @property
    def subsections(self):
        return re.split(r"(?m)^### .*\n", self.body)


def cases():
    parts = split(read(SRC / "requirements.md"))
    lines = [
        x
        for x in read(SRC / "scenarios.txt").splitlines()
        if x and not x.startswith("#")
    ]
    assert len(lines) == 120
    result = []
    for i in range(0, len(lines), 6):
        heading, *rows = lines[i : i + 6]
        code, title = heading.split(" ", 1)
        label, body = parts[5 + i // 6]
        assert code in label and title in label, (code, title, label)
        a, b, msg, states, c = [r.split("|") for r in rows]
        assert len(msg) == len(states) == 5
        case = Case(code, title, *a, *b, msg, states, *c, body)
        assert (ROOT / case.path).is_file() and len(case.subsections) == 5, code
        result.append(case)
    return result


ST = "tests/system/test_studio_http.py::test_"
UNIT = "tests/unit/test_studio.py::test_"
AT = "tests/acceptance/test_studio_handoff.py::test_two_accounts_from_model_plan_to_delivery"
ADD = {
    "R13": ST + "anonymous_origin_rotation_and_revocation",
    "R14": ST + "one_writer_isolated_candidate_and_formal_refresh",
    "R15": AT,
    "R16": ST + "formal_package_and_scoped_downloads",
    "R17": UNIT + "account_maintenance_and_canonical_name",
    "R18": AT,
    "R19": "tests/test_seating_layout.py::test_front_clearance_view_and_individual_access",
    "R20": "tests/test_studio_resources.py::test_named_asset_reuse_is_an_independent_wir_copy",
}
EXTRA = {
    "N12": (
        "UC13",
        "wb/application/identity.py",
        ST + "shared_resources_and_user_credentials",
    ),
    "N13": (
        "UC15",
        "wb/application/studio.py",
        ST + "one_writer_isolated_candidate_and_formal_refresh",
    ),
    "N14": (
        "UC16",
        "wb/application/studio_projects.py",
        UNIT + "failed_import_is_invisible",
    ),
    "N15": ("UC18", "wb/application/jobs.py", AT),
    "N16": (
        "UC19",
        "wb/seating.py",
        "tests/test_seating.py::test_measurement_counts_only_actual_components_in_the_matching_room",
    ),
}


def trace():
    refs = {}
    for row in read(ROOT / "spec/process/trace.md").splitlines():
        if re.match(r"\| [RN]\d\d ", row):
            a = [v.strip().strip(chr(96)) for v in row.split("|")]
            refs[a[1]] = (a[4], a[7].split("]")[0][1:], a[8])
    for c in cases():
        key = "R" + c.number
        refs[key] = (c.code, c.path, ADD[key] if key in ADD else refs[key][2])
    return {**refs, **EXTRA}


def quality():
    return {
        key: (name, cond)
        for key, name, cond in re.findall(
            r"(?m)^\| (N\d\d) \| (.*?) \| (.*?) \|", read(SRC / "requirements.md")
        )
    }


def api():
    endpoints = {}
    for path in (SRC / "legacy/studio.json", SRC / "legacy/desktop.json"):
        d = json.loads(read(path))
        assert d["info"]["version"] == VERSION, path
        for url, methods in d["paths"].items():
            for method, op in methods.items():
                key = op["operationId"]
                if key in endpoints:
                    assert endpoints[key][:2] == (url, method)
                    endpoints[key][-1].append("桌面")
                else:
                    mode = "工作室" if path.name == "studio.json" else "桌面"
                    endpoints[key] = (
                        url,
                        method,
                        op,
                        d["components"]["schemas"],
                        [mode],
                    )
    return endpoints


def interfaces():
    result = {}
    for row in read(SRC / "interfaces.txt").splitlines():
        if not row or row.startswith("#"):
            continue
        name, *fields = row.split("|")
        assert len(fields) == 8 and name not in result, row
        result[name] = fields
    assert result.keys() == api().keys(), result.keys() ^ api().keys()
    return result


def matrix():
    uc = {c.code: c for c in cases()}
    qs = quality()
    refs = trace()
    assert len(qs) == 16 and len(refs) == 36
    rows = [
        "# 需求、模型、实现与验收对照",
        "",
        f"{VERSION} · WB-Course 1.0 · WIR-C2 · 右手 ENU · 米、弧度。下表引用代表性检查，单个检查只覆盖该项的部分条件。现场验收见各 AT 项。",
        "",
        "| 要求 | 名称 | 用例 | 主责 | 实现入口 | 自动检查 | 验收 |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, (case, src, test) in sorted(
        refs.items(), key=lambda t: (t[0][0] == "N", t[0])
    ):
        c = uc[case]
        label = c.name if key.startswith("R") else qs[key][0]
        assert (ROOT / src).is_file(), src
        file, _, name = test.split(" ")[0].partition("::")
        content = read(ROOT / file)
        if name:
            assert name in {
                f.name
                for f in ast.walk(ast.parse(content))
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            }, test
        rows.append(
            f"| {key} | {label} | {case} | {c.group} | [{src}](../../{src}) | `{test}` | [AT{c.number}](#at{c.number}) |"
        )
    rows += [
        "",
        "## 现场走查记录",
        "",
        "执行时将日期、设备、参与者、项目修订、预期、实际、证据路径和通过或退回结论另存到本次验收单。以下为验收设计，不表示签收。",
    ]
    for c in uc.values():
        rows += [
            "",
            f"### AT{c.number}",
            "",
            f"**{c.name}**　{c.acceptance}",
            "",
            f"**反例**　{c.negative}",
            "",
            f"**判定**　{c.guard}",
        ]
    return "\n".join(rows) + "\n"


def check_contracts():
    codes = {c.code for c in cases()}
    endpoints = api()
    # All 36 bindings were checked against class methods parsed from the
    # C2.120 engineering ZIP (sha256 4ef82159af05828bdecba81fb0bf1e930e35
    # 20ef9cb303c787b57ad3f06731aa). Keep the archived binding list stable.
    # Its classes need not survive in the current implementation.
    records = interfaces()
    bindings = [(name, f[3], f[4]) for name, f in sorted(records.items())]
    digest = hashlib.sha256(json.dumps(bindings).encode()).hexdigest()
    assert digest == (
        "3e353005750e6ec9c2bcf0f7acb1288896c67d27246297318526fd5dcd340e32"
    ), "C2.120 接口与归档实现的映射已变更"
    for name, fields in records.items():
        assert fields[0] in codes, (name, fields[0])
        url, _, op, _, modes = endpoints[name]
        if "工作室" in modes and url not in {
            "/studio/info",
            "/studio/login",
            "/studio/logout",
        }:
            context = [
                p for p in op.get("parameters", []) if p["name"] == "X-WB-Context"
            ]
            assert len(context) == 1 and context[0]["required"] == (
                name != "session"
            ), name
    for file in SRC.glob("*.md"):
        for ref in re.findall(r"\]\(([^)]+)\)", read(file)):
            if "://" not in ref:
                assert (SRC / ref.split("#")[0]).exists(), (file.name, ref)
    for row in read(SRC / "design-map.txt").splitlines():
        if row and not row.startswith("#"):
            _, code, modules, _, _ = row.split("|")
            assert "UC" + code in codes
            for mod in modules.split():
                assert (ROOT / "wb" / (mod + ".py")).is_file(), mod


if __name__ == "__main__":
    import sys

    target = SRC / "trace.md"
    content = matrix()
    if "--check" in sys.argv:
        assert content == read(target), (
            "请运行 python -m tools.course.models 更新追踪表"
        )
        check_contracts()
    else:
        target.write_text(content, encoding="utf-8")
    print(
        "20 UC / 36 requirements / 20 acceptance scenarios /", len(api()), "operations"
    )
