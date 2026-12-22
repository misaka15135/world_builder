"""District-1. Offline audit of WIR-C2, ENU metres, and matching PNG receipts."""

import argparse
import json
from pathlib import Path

from wb.common import digest, require
from wb.urban.quality import choose


def audit(root):
    data = json.loads((root / "WIR/scene.wir.json").read_bytes())
    report = json.loads((root / "report.json").read_bytes())
    cfg = data["scene"]["settings"]["parametric"]
    visual = cfg["visual"]
    rows = visual["rounds"]
    require(
        visual["version"] == "Render-4" and not report["cancelled"],
        "缺少高密山城实测结果",
    )
    receipts = [
        c.get("imageHashes")
        for c in report["calls"]
        if c["role"] == "Q" and c.get("http") == 200
    ]
    count = 0
    for row in rows:
        step = row["step"]
        q = row["quality"]
        require(
            q["mode"] == "vision"
            and sum(q["design"]) == q["spatial"]
            and sum(q["appeal"]) == q["beauty"],
            "直接视觉分项不符",
        )
        for kind, source in [
            ("round", row["measurements"]),
            ("compare", row.get("comparison")),
        ]:
            if not source:
                continue
            hashes = []
            for view in ("plan", "perspective", "reverse"):
                name = f"{kind}-{step}-{view}.png"
                actual = digest((root / name).read_bytes())
                require(actual == source["hashes"][view], name + " 摘要不符")
                hashes.append(actual)
                count += 1
            require(hashes in receipts, "缺少同序三张图的 Q 请求回执")
            receipts.remove(hashes)
        if row.get("comparison"):
            pair = row["comparison"]
            require(
                sorted(pair["order"]) == [choose(rows[: step - 1]) + 1, step],
                "比较基准轮次异常",
            )
            require(
                pair["preferred"]
                == (
                    0
                    if pair["winner"] == "tie"
                    else pair["order"][pair["winner"] == "B"]
                ),
                "比较偏好映射异常",
            )
    selected = choose(rows)
    require(
        selected + 1 == visual["selected"]
        and rows[selected]["layoutRef"] == data["scene"]["settings"]["layoutRef"],
        "优选结果与场景不一致",
    )
    require(
        report["calls"][-1]["role"] == "F" and report["calls"][-1]["response"]["pass"],
        "未通过 F 审核",
    )
    return dict(
        views=count,
        selected=selected + 1,
        requests=len(report["calls"]),
        model=report["model"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    for folder in parser.parse_args().paths:
        print(folder, audit(folder))
