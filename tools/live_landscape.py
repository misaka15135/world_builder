"""DeepSeek + Blender. Create and validate a Landscape-1 WIR, then edit one room."""

import argparse
from pathlib import Path

from wb.common import canonical, require
from wb.composition.landscape import EXAMPLE
from wb.creation import CreationFlow
from wb.export import GlbExporter
from wb.geometry import BlenderBuilder, detect
from wb.library import Library
from wb.model import ModelClient
from wb.project import Project
from wb.scene import table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--edit", action="store_true")
    args = parser.parse_args()
    root = args.out
    root.mkdir(parents=True, exist_ok=True)
    p = Project(root / "WIR", not args.edit)
    m = ModelClient()
    m.probe()
    flow = CreationFlow(p, Library(p), m, BlenderBuilder(detect()))
    target = None
    text = EXAMPLE
    if args.edit:
        target = next(
            o["id"]
            for o in p.value.data["objects"]
            if o["geometry"].get("architecture", {}).get("subdivision")
        )
        old = table(p.value.data["objects"])[target]["geometry"]["architecture"]
        room = old["subdivision"]["level1"][0]
        text = f"只把选中建筑一楼的{room['name']}（{room['id']}）改为展室，中心设黄铜展台，其他各室、外立面和所有其他对象保持原样。"
    try:
        cid = flow.execute(text, target)
        c = p.candidate
        cfg = c.value.data["settings"]
        buildings = [
            o["geometry"]["architecture"]
            for o in c.value.data["objects"]
            if o["geometry"].get("architecture")
        ]
        require(
            cfg["counts"].get("river") == 1
            and cfg["counts"].get("bridge") == 1
            and cfg["counts"].get("road") == 1,
            "跨区几何缺失",
        )
        require(
            len(buildings) == 5
            and any(
                len(b.get("subdivision", {})) == 2 and b["strategy"]["facade"] == "book"
                for b in buildings
            ),
            "建筑验收失败",
        )
        require(all(a["http"] == 200 for a in flow.run.calls), "模型请求缺失")
        if args.edit:
            new = table(c.value.data["objects"])[target]["geometry"]["architecture"]
            require(
                c.changes == [target]
                and new["subdivision"]["level1"][0]["fixture"] == "altar"
                and new["subdivision"]["level2"] == old["subdivision"]["level2"],
                "单室修改错误",
            )
        p.accept(cid, p.base)
        print(
            cfg["counts"],
            len(flow.run.calls),
            max(t.depth for t in flow.run.tasks.values()),
        )
        print(
            GlbExporter().write(p, root / ("Edited.glb" if args.edit else "Export.glb"))
        )
    finally:
        (root / ("run-" + flow.run.id + ".json")).write_bytes(
            canonical(dict(flow.run.report(), intent=text))
        )


if __name__ == "__main__":
    main()
