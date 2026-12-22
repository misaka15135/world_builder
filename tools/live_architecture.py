"""DeepSeek + Blender real generation, scoped edit and round-trip acceptance."""

import argparse
from pathlib import Path
from time import monotonic

from wb.architecture import ADJUST, EXAMPLE, INTERIOR
from wb.common import canonical, digest, require
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import SERVICE, ModelClient
from wb.project import Project
from wb.scene import table


def run(root, model, builder):
    path = root / "WIR"
    pr = Project(path, not (path / "scene.wir.json").exists())
    for i, text in enumerate([EXAMPLE, INTERIOR, ADJUST], 1):
        if pr.doc["revision"] >= i:
            continue
        start = monotonic()
        old = table(pr.doc["scene"]["objects"]) if pr.value else {}
        target = next(
            (k for k, o in old.items() if "主堡" in o["name"] and o["assetRef"]), None
        )
        require(i == 1 or target, "未找到主堡")
        flow = CreationFlow(
            pr,
            Library(pr),
            model,
            builder,
            lambda p: print(p.get("description", p), flush=True) or True,
        )
        log = root / f"run-{i}.json"
        if log.exists():
            log = root / f"run-{i}-{flow.run.id}.json"
        try:
            cid = flow.execute(text, target)
            c = pr.candidate
            calls = flow.run.calls
            require(
                all(a["http"] == 200 for a in calls)
                and set(a["role"] for a in calls) == set("AEF" if target else "ABCDEF"),
                "角色回执不全",
            )
            objs = table(c.value.data["objects"])
            buildings = {
                k: o["geometry"]["architecture"]
                for k, o in objs.items()
                if "architecture" in o["geometry"]
            }
            require(len(buildings) == 7, "应有七栋建筑")
            main = next(k for k in buildings if "主堡" in objs[k]["name"])
            b = buildings[main]
            require(
                b["sizeM"] == [20, 16, 16]
                and b["plan"]["levels"] == 4
                and b["plan"]["roof"] == "battlement",
                "主堡规格不符",
            )
            require(
                all(
                    r["plan"]["windows"]
                    and r["plan"]["door"]
                    and r["plan"]["trim"] != "none"
                    for r in buildings.values()
                ),
                "缺少门窗或饰面",
            )
            if i == 1:
                require(
                    all(not v["plan"]["rooms"] for v in buildings.values()),
                    "外观阶段不允许房间",
                )
            else:
                require(
                    c.changes == [target]
                    and all(objs[k] == o for k, o in old.items() if k != target),
                    "越权修改",
                )
                require(
                    b["plan"]["rooms"]
                    == [
                        "banquet",
                        "library",
                        "council" if i == 2 else "library",
                        "bedroom",
                    ]
                    and b["plan"]["stairs"] == "east",
                    "楼层用途错误",
                )
                require(b["evidence"]["counts"]["flights"] == 3, "楼梯未连接")
            print("candidate", i, c.changes, b["plan"], flush=True)
            pr.accept(cid, pr.base)
            pr = Project(path)
            (root / f"scene-{i}.wir.json").write_bytes(
                (path / "scene.wir.json").read_bytes()
            )
            result = GlbExporter().write(pr, root / f"castle-{i}.glb")
            result.update(
                path=f"castle-{i}.glb",
                nodes=len(result["nodes"]),
                version="Architecture-1",
                target=main,
                model=model.model,
                changes=c.changes,
                collision=c.evidence["collision"],
                seconds=round(monotonic() - start, 2),
                requests=len(calls),
                tokens=sum(a["usage"]["total_tokens"] for a in calls),
                otherBuildings={
                    k: digest(canonical(objs[k])) for k in buildings if k != main
                },
                main=b,
                triangles=sum(
                    len(pr.value.assets[o["assetRef"]].mesh["indices"]) // 3
                    for o in objs.values()
                    if o["assetRef"]
                ),
            )
            (root / f"report-{i}.json").write_bytes(canonical(result))
            print("saved", i, result["triangles"], result["seconds"], flush=True)
        finally:
            log.write_bytes(canonical(dict(flow.run.report(), input=text)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ref", default=SERVICE)
    parser.add_argument("--blender", default=detect())
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    model = ModelClient(ref=args.ref)
    (
        args.out / ("probe-" + str(len(list(args.out.glob("probe*"))) + 1) + ".json")
    ).write_bytes(canonical(model.probe()))
    run(args.out, model, BlenderBuilder(args.blender))


if __name__ == "__main__":
    main()
