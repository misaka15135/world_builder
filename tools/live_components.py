"""C2.5 live regression on an isolated C2.4 WIR copy. Requires DeepSeek and Blender."""

import argparse
import shutil
from pathlib import Path

from wb import components
from wb.architecture import split_layers
from wb.common import canonical, require
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.project import Project
from wb.scene import table

PROMPT = "只把2F · 藏书室（level2/room2/room1）改为图书架更整齐的排列，加一些各自的细节"
TARGET = "item_library_0001"
ROOM = "level2/room2/room1"


def run(root):
    if not (root / "WIR").exists():
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "examples/landscape/WIR", root / "WIR"
        )
    p = Project(root / "WIR")
    model = ModelClient()
    model.probe()
    flow = CreationFlow(p, Library(p), model, BlenderBuilder(detect()))
    try:
        old = table(p.value.data["objects"])[TARGET]
        before = split_layers(p.value.assets[old["assetRef"]].mesh)
        cid = flow.execute(PROMPT, TARGET)
        value = p.candidate.value
        obj = table(value.data["objects"])[TARGET]
        mesh = value.assets[obj["assetRef"]].mesh
        tree = mesh["components"]
        components.validate(tree, len(mesh["indices"]))
        after = split_layers(mesh)
        require(
            [k for k in before if before[k] != after[k]] == ["level2"], "锁定层被改写"
        )
        changes = components.difference(
            *[components.restore(o["geometry"]["architecture"]) for o in [old, obj]]
        )
        require(
            changes and all(components.within(path, ROOM) for path in changes),
            "改动越界",
        )
        require(p.candidate.changes == [TARGET], "修改其他建筑")
        e = flow.component_evidence
        require(
            e["room"]["layout"] == "rows"
            and e["room"]["detail"]
            and "spine" in e["tools"],
            "未按要求细化",
        )
        require(all(c.get("http") == 200 for c in flow.run.calls), "模型回执缺失")
        p.accept(cid, p.base)
        result = GlbExporter().write(Project(p.file.root), root / "Library.glb")
        print(
            len(tree["nodes"]),
            len(changes),
            len(e["furnitureCentersM"]),
            result["verified"],
        )
    finally:
        (root / ("run-" + flow.run.id + ".json")).write_bytes(
            canonical(dict(flow.run.report(), intent=PROMPT))
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    run(parser.parse_args().out)
