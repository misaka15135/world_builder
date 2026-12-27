"""Import both delivery formats into Blender. Compare all lab mesh bounds in metres."""

import json
import subprocess
import tempfile
from pathlib import Path

from wb import VERSION
from wb.common import require
from wb.export import GlbExporter
from wb.geometry import detect
from wb.obj import ObjExporter, geometry
from wb.project import Project

ROOT = Path(__file__).resolve().parents[1]


def main():
    blender = detect()
    require(blender, "未检测到 Blender")
    lab = Project(ROOT / "examples/lab")
    bounds = {
        obj["id"]: [*v.min(axis=0).tolist(), *v.max(axis=0).tolist()]
        for obj, (v, _) in zip(
            (x for x in lab.value.data["objects"] if x["assetRef"]),
            geometry(lab.value),
            strict=True,
        )
    }
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for adapter in (GlbExporter(), ObjExporter()):
            adapter.write(lab, folder / ("lab" + adapter.suffix))
        (folder / "bounds.json").write_text(json.dumps(bounds), "utf-8")
        subprocess.run(
            [
                blender,
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                str(ROOT / "tools/blender_import.py"),
                "--",
                temp,
            ],
            check=True,
            timeout=180,
        )
        report = json.loads((folder / "results.json").read_text("utf-8"))
        report.update(
            version="PlatformCheck-1",
            app=VERSION,
            contentHash=lab.base["contentHash"],
            scope="lab, RH ENU m. World bounds per mesh and GLB material assignment. No visual rating.",
        )
        (ROOT / ".lab").mkdir(exist_ok=True)
        (ROOT / ".lab/platform.json").write_text(
            json.dumps(report, indent=2) + "\n", "utf-8"
        )
        print(report)


if __name__ == "__main__":
    main()
