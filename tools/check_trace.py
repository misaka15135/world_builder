"""Verify the human-maintained requirement → implementation → test matrix."""

import ast
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def text(file):
    return (ROOT / file).read_text(encoding="utf-8")


def require(ok, context):
    if not ok:
        raise ValueError(context)


def check():
    spec = text("spec/requirement_spec.md")
    trace = text("spec/process/trace.md")
    acceptance = text("spec/process/acceptance.md")
    analysis = text("spec/requirement_analysis_spec.md")
    outline = text("spec/design/outline_design_spec.md")
    detailed = text("spec/design/detailed_design_spec.md")
    sources = text("spec/process/elicitation.md")
    requirements = re.findall(r"^\*\*(R\d+)\*\*", spec, re.M)
    requirements.extend(re.findall(r"^\| (N\d+) \|", spec, re.M))
    require(
        requirements and len(set(requirements)) == len(requirements),
        "需求编号重复或缺失",
    )
    cases = re.findall(r"^#### (UC\d+) ", spec, re.M)
    seen = set()
    covered = set()
    for row in trace.splitlines():
        if not re.match(r"^\| [RN]\d+", row):
            continue
        key, criterion, source, uc, system, section, impl, test, at = [
            item.strip().strip(chr(96)) for item in row[1:-1].split("|")
        ]
        require(criterion and key not in seen, row)
        seen.add(key)
        require(source in sources and system in outline, row)
        require(
            uc in cases and at == "AT" + uc[2:] and "### " + at + " " in acceptance, row
        )
        require(uc in analysis, row)
        require("### " + section + " " in detailed, row)
        if key.startswith("R"):
            require(key[1:] == uc[2:], row)
            covered.add(uc)
        m = re.fullmatch(r"\[(.+?)\]\(\.\./\.\./(.+?)\)", impl)
        require(m and m[1] == m[2] and (ROOT / m[1]).is_file(), row)
        if test.startswith("tools/"):
            file = test.split()[0]
            require((ROOT / file).is_file(), test)
        else:
            file, func = test.split("::")
            parsed = ast.parse(text(file))
            require(
                any(
                    isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name == func
                    for n in parsed.body
                ),
                test,
            )
    require(seen == set(requirements), sorted(seen.symmetric_difference(requirements)))
    require(len(cases) == len(covered) and set(cases) == covered, cases)
    print(
        f"{len(seen)} requirements, {len(covered)} use cases and acceptance scenarios OK"
    )


def check_links():
    current = [
        ROOT / "spec" / sub
        for sub in (
            "requirement_spec.md",
            "requirement_analysis_spec.md",
            "design/outline_design_spec.md",
            "design/detailed_design_spec.md",
        )
    ]
    current.extend((ROOT / "spec/process").glob("*.md"))
    for path in current:
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text("utf-8")):
            if "://" not in target:
                file = path.parent / unquote(target.split("#")[0])
                require(file.exists(), f"{path.name}: {target}")
    print(f"{len(current)} current documents, local links OK")


if __name__ == "__main__":
    check()
    check_links()
