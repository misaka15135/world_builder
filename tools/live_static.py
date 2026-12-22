"""Live DeepSeek + Blender trial of static building conversion on a private WIR-C2 copy, ENU metres."""

import argparse
import shutil
from pathlib import Path

from wb.common import canonical, decode, inside, require
from wb.components import binding, restore
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.project import Project
from wb.scene import table
from wb.static_building import envelope, verify

PROMPT = "重建该建筑，在不改变在地图上的占用体积的同时，为其设计内部细节"


def trial(source, destination, target, prompt):
    destination.mkdir(parents=True, exist_ok=False)
    root = destination / "WIR"
    original = decode(inside(source, "scene.wir.json").read_bytes())
    (root / "assets").mkdir(parents=True)
    (root / "scene.wir.json").write_bytes(canonical(original))
    for rec in original["assets"]:
        ref = rec["path"]
        require(ref.startswith("assets/") and len(Path(ref).parts) == 2, "非法资源路径")
        shutil.copyfile(inside(source, ref), inside(root, ref))
    p = Project(root)
    before = table(original["scene"]["objects"])
    old = before[target]
    size, _, corners = envelope(original["scene"], old, p.value.assets[old["assetRef"]])
    print("source", old["name"], size, len(before), flush=True)
    model = ModelClient()
    model.probe()

    def confirm(plan):
        print("approval", plan, flush=True)
        return (
            plan["target"] == target
            and plan["sizeM"] == size
            and plan["before"] == "静态外观网格"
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
        _, _, rebuilt = envelope(
            p.candidate.value.data, obj, p.candidate.value.assets[obj["assetRef"]]
        )
        print("max error (m)", verify(corners, rebuilt), flush=True)
        require(
            len(levels) == a["plan"]["levels"]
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
        require(table(reopened.doc["scene"]["objects"]) == after, "重开结果不一致")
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
