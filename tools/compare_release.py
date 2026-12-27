"""Compare two pytest JUnit inventories without publishing host paths or traces."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

from wb import VERSION


def results(path):
    cases = {}
    for row in ElementTree.parse(path).iter("testcase"):
        key = row.attrib["classname"] + "::" + row.attrib["name"]
        if key in cases:
            raise ValueError("重复测试 " + key)
        cases[key] = next(
            (s for s in ("failure", "error", "skipped") if row.find(s) is not None),
            "passed",
        )
    if not cases:
        raise ValueError("缺少用例")
    return cases


def compare(old, new):
    previous, current = results(old), results(new)
    return dict(
        format="TestComparison-1",
        baseline="C2.107",
        app=VERSION,
        baselineCount=len(previous),
        currentCount=len(current),
        missing=sorted(previous.keys() - current.keys()),
        added=sorted(current.keys() - previous.keys()),
        previousExceptions={k: v for k, v in previous.items() if v != "passed"},
        currentExceptions={k: v for k, v in current.items() if v != "passed"},
        retained=sorted(previous.keys() & current.keys()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = compare(args.baseline, args.current)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )
    print({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()})
    if report["missing"] or report["currentExceptions"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
