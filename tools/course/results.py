"""Publish test identities and timing without host names, paths, tokens or log text."""

import argparse
import json
from collections import Counter
from xml.etree import ElementTree as ET

from .models import SRC, VERSION


def report(source):
    suite = ET.parse(source).getroot().find("testsuite")
    results = []
    for case in suite.iter("testcase"):
        module = case.get("classname")
        part = module.split(".")[1]
        if part not in {"unit", "system", "acceptance"}:
            part = "domain"
        status = next(
            (s for s in ("error", "failure", "skipped") if case.find(s) is not None),
            "passed",
        )
        name = case.get("name").split("[")[0]
        results.append(
            (part, module + "::" + name, status, round(float(case.get("time")) * 1000))
        )
    assert len(results) == int(suite.get("tests"))
    counts = Counter(r[0] for r in results)
    statuses = Counter(r[2] for r in results)
    data = dict(
        version=VERSION,
        format="WB-Course-Tests-1",
        date=suite.get("timestamp"),
        durationSeconds=float(suite.get("time")),
        limitations="pytest 用例，参数标签已去除。单项毫秒数包括并行调度影响。无几何坐标，不含人工签收或在线模型效果评分。",
        totals=counts,
        status=statuses,
        columns=["group", "test", "status", "durationMs"],
        records=sorted(results),
    )
    (SRC / "tests.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(counts, statuses)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("junit")
    report(parser.parse_args().junit)
