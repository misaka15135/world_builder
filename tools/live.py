"""Opt-in C2 acceptance run using synthetic text and a tested Windows credential."""

import argparse
from pathlib import Path

from wb.common import canonical
from wb.creation import EXAMPLE, CreationFlow
from wb.export import GlbExporter
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import SERVICE, ModelClient
from wb.project import Project

parser = argparse.ArgumentParser()
parser.add_argument("out", type=Path)
parser.add_argument("--ref", default=SERVICE)
parser.add_argument("--web", action="store_true")
parser.add_argument("--blender", default=detect())
parser.add_argument("--prompt", default=EXAMPLE)
args = parser.parse_args()
out = args.out
pr = Project(out / "Lab", create=True)
lib = Library(pr)
model = ModelClient(ref=args.ref)
builder = BlenderBuilder(args.blender)
lib.data["web"] = args.web
lib.save()
if not args.web:
    lib.source("实验资料", "研究室使用黄铜环形吊灯。", True)
(out / "probe.json").write_bytes(canonical(model.probe()))
print(builder.build("cube", {})[1])
for i, (prompt, target) in enumerate(
    [
        (args.prompt, None),
        ("只把这盏灯的中心线半径改成 0.40 米，其他都不动", "lamp_01"),
    ],
    1,
):
    flow = CreationFlow(pr, lib, model, builder, web=args.web)
    try:
        cid = flow.execute(prompt, target)
        if target:
            print(GlbExporter().write(pr, out / "pending.glb"))
        print(pr.accept(cid, pr.base))
    finally:
        (out / f"run{i}.json").write_bytes(
            canonical(dict(flow.run.report(), input=prompt))
        )
        print([(r["task"], r.get("response")) for r in flow.run.calls])
    pr = Project(pr.file.root)
    report = GlbExporter().write(pr, out / f"lab{i}.glb")
    (out / f"report{i}.json").write_bytes(canonical(report))
    print(report)
