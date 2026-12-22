"""Exercise Components-1 selection and joint E review on a disposable project."""

import argparse
import shutil
from pathlib import Path

from wb.common import canonical, require
from wb.creation import CreationFlow
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.project import Project
from wb.scene import table

from .live_components import ROOM, TARGET

PROMPT = "将选中的书架 1 整体改为青绿色（teal），同时请联动同房间的书架 2，整体改为黄铜（brass）。其他书架和房间不变。"


def run(root):
    p = Project(
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "examples/components/WIR",
            root / "WIR",
        )
    )
    model = ModelClient()
    model.probe()
    flow = CreationFlow(p, Library(p), model, BlenderBuilder(detect()))
    first, second = [ROOM + f"/rack{i}" for i in (1, 2)]
    try:
        flow.execute(PROMPT, TARGET, component=first)
        obj = table(p.candidate.value.data["objects"])[TARGET]
        overrides = obj["geometry"]["architecture"]["overrides"]
        require(
            overrides == {first: dict(color="teal"), second: dict(color="brass")},
            "联动材质不符",
        )
        checks = flow.component_evidence["reviewed"]
        require([r["external"] for r in checks] == [False, True], "缺少责任回执")
        require(p.candidate.changes == [TARGET], "越过所属实例")
        print([c["http"] for c in flow.run.calls], checks)
    finally:
        (root / "related.json").write_bytes(
            canonical(dict(flow.run.report(), intent=PROMPT))
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    run(parser.parse_args().out)
