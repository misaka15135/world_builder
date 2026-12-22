"""Live DeepSeek + Blender trial of Interior-1 on a private WIR-C2 copy, ENU metres."""

import argparse
import shutil
from pathlib import Path

from wb.common import canonical, require
from wb.components import binding, restore
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.project import Project, ProjectFile
from wb.scene import table

PROMPT = "保留外立面、屋顶和其他建筑。根据这栋地标塔楼的用途及实际空间，自主重新设计整栋内部。请自行确定建筑定位，逐层规划功能分区、房间布局和精细内饰，不要出现大量重复楼层或空楼层。"


def trial(source, destination, target, prompt):
    destination.mkdir(parents=True, exist_ok=False)
    root = destination / "WIR"
    original, _ = ProjectFile(source).read()
    (root / "assets").mkdir(parents=True)
    (root / "scene.wir.json").write_bytes(canonical(original))
    for rec in original["assets"]:
        shutil.copyfile(source / rec["path"], root / rec["path"])
    p = Project(root)
    before = table(original["scene"]["objects"])
    old = before[target]["geometry"]["architecture"]
    model = ModelClient()
    model.probe()

    def confirm(plan):
        print("approval", plan, flush=True)
        return (
            plan["target"] == target
            and set(plan["after"]) == {"purpose", "rooms"}
            and len(plan["after"]["rooms"]) == old["plan"]["levels"]
        )

    flow = CreationFlow(p, Library(p), model, BlenderBuilder(detect()), confirm)
    run = flow.run
    try:
        cid = flow.execute(prompt, target)
        require(
            not run.warnings and p.candidate.changes == [target], "候选范围或审核异常"
        )
        after = table(p.candidate.value.data["objects"])
        require(
            before.keys() == after.keys()
            and all(o == after[k] for k, o in before.items() if k != target),
            "非目标实例发生改变",
        )
        obj = after[target]
        a = obj["geometry"]["architecture"]
        e = a["evidence"]
        levels = e["interiorLevels"]
        require(
            obj["transform"] == before[target]["transform"]
            and all(
                e["layers"][key] == old["evidence"]["layers"][key]
                for key in ("shell", "roof")
            ),
            "外壳或变换改变",
        )
        require(
            len(levels) == old["plan"]["levels"]
            and all(v["groups"] and v["unique"] for v in levels.values()),
            "楼层为空或重复",
        )
        require(
            not e["overlaps"]
            and not e["blocked"]
            and e["counts"].get("flights", 0) == len(levels) - 1,
            "几何检查未通过",
        )
        print(
            "candidate",
            e["counts"],
            e["cells"],
            e["triangles"],
            e["probes"],
            flush=True,
        )
        p.accept(cid, p.base)
        reopened = Project(root)
        mesh = reopened.value.assets[obj["assetRef"]].mesh
        require(binding(restore(a), mesh) == mesh["components"], "组件恢复失败")
        print("reopened and rebound", flush=True)
    finally:
        (destination / "report.json").write_bytes(
            canonical(dict(run.report(), intent=prompt))
        )
        print(
            "calls",
            len(run.calls),
            [e.get("reason") for e in run.events if e["event"] == "design_rejected"],
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("target")
    parser.add_argument("--prompt", default=PROMPT)
    args = parser.parse_args()
    trial(args.source, args.destination, args.target, args.prompt)
