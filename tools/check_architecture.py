"""Independently compare the three C2.3 sample revisions, offline."""

import json
from pathlib import Path

from wb.common import canonical, digest, require
from wb.project import content_hash
from wb.scene import table


def check(root):
    prev = others = transform = last = None
    record = []
    stages = []
    for i, folder in enumerate(["Exterior", "WIR", "Adjusted"], 1):
        d = root / folder
        doc = json.loads((d / "scene.wir.json").read_bytes())
        require(
            doc["revision"] == i and content_hash(doc) == doc["contentHash"],
            "修订摘要不符",
        )
        report = json.loads((root / f"report-{i}.json").read_bytes())
        require(
            report["source"]["contentHash"] == doc["contentHash"]
            and report["sha256"] == digest((root / f"castle-{i}.glb").read_bytes()),
            "派生产物不符",
        )
        require(report["verified"] and not report["differences"], "导出差异")
        objs = table(doc["scene"]["objects"])
        target = report["target"]
        for a in doc["assets"]:
            require(digest((d / a["path"]).read_bytes()) == a["id"], "资源校验失败")
        main = objs[target]
        mesh = json.loads((d / "assets" / (main["assetRef"] + ".json")).read_bytes())
        layers = {}
        for part in mesh["parts"]:
            off = part["first"]
            ix = mesh["indices"][off : off + part["count"]]
            base, limit = min(ix), max(ix) + 1
            payload = [
                main["materialSlots"][part["slot"]],
                mesh["positions"][3 * base : 3 * limit],
                mesh["normals"][3 * base : 3 * limit],
                [j - base for j in ix],
            ]
            layers.setdefault(part["name"].split("/")[0], []).append(
                digest(canonical(payload))
            )
        layers = {k: digest(canonical(parts)) for k, parts in layers.items()}
        rest = {k: o for k, o in objs.items() if k != target}
        if i > 1:
            require(
                doc["projectId"] == prev["projectId"]
                and rest == others
                and main["transform"] == transform,
                "非目标对象或坐标被改动",
            )
            require(
                all(
                    table(doc["scene"]["materials"])[m["id"]] == m
                    for m in prev["scene"]["materials"]
                ),
                "公共材质变化",
            )
            require(all(layers[k] == last[k] for k in ("shell", "roof")), "外部变化")
            if i == 3:
                require(
                    layers.keys() == last.keys()
                    and [k for k in last if last[k] != layers[k]] == ["level3"],
                    "楼层修改越权",
                )
        prev, others, transform, last = doc, rest, main["transform"], layers
        stages.append(
            dict(
                revision=i,
                otherObjects=digest(canonical(rest)),
                geometry=layers,
                mainAsset=main["assetRef"],
            )
        )
        record.append(report["tokens"])
    return dict(
        version="Architecture-1",
        source="WIR-C2",
        units="m rad",
        axes="RH XYZ east north up",
        scope="positions, normals, indices, material slots and peer objects",
        stages=stages,
        verified=True,
        tokens=sum(record),
    )


if __name__ == "__main__":
    root = Path("examples/architecture")
    report = check(root)
    (root / "comparison.json").write_bytes(canonical(report))
    print("Scope and layers verified", report["tokens"])
