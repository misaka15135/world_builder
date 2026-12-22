"""Opt-in controlled fault injection with real E/F responses and Blender samples."""

import argparse
from pathlib import Path

from wb.common import canonical
from wb.creation import CreationFlow
from wb.geometry import DEFAULT_RING, BlenderBuilder, detect
from wb.library import Library
from wb.model import SERVICE, ModelClient
from wb.project import Project


class FaultHarness(ModelClient):
    def request(self, role, action, guide, context, receipt):
        if (
            role == "E"
            and context["brief"]["layout_ref"] == "trial"
            and context["previous"] is None
            and context["required"] == DEFAULT_RING
        ):
            guide = '受控首轮试验。返回 {"tool":"hanging_ring","parameters":{...}}，将中心线半径设为 0.31，其余参数保持。'
            receipt["injected"] = "first trial radius 0.31 m against 0.30 m target"
        if role == "A":
            guide += " 本次初始设计下垂量取 2.7 m，允许调整。"
            receipt["injected"] = "initial drop 2.7 m"
        return super().request(role, action, guide, context, receipt)


parser = argparse.ArgumentParser()
parser.add_argument("out", type=Path)
parser.add_argument("--ref", default=SERVICE)
a = parser.parse_args()
project = Project(a.out, create=True)
library = Library(project)
library.source("研究室", "黄铜环形吊灯由环、肋和吊索构成。", True)
model = FaultHarness(ref=a.ref)
model.probe()
for name, kw in [
    ("trial", dict(text="", study=DEFAULT_RING)),
    (
        "scene",
        dict(
            text="8 x 6 x 5 米室内中央仅一盏黄铜环灯，中心线半径0.30米，管半径0.04米，六肋，下垂可以调整。南门通道覆盖全室，宽8米深6米净高至少2.5米，不要家具。"
        ),
    ),
]:
    flow = CreationFlow(project, library, model, BlenderBuilder(detect()))
    try:
        flow.execute(**kw)
    finally:
        report = flow.run.report()
        (a.out / (name + ".json")).write_bytes(canonical(report))
        print(
            [
                (e["event"], e.get("diagnostic"), e.get("error"))
                for e in report["events"]
            ]
        )
