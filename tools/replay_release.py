"""Read-only WIR-C2 (m, rad, ENU) replay and static GLB 2.0 (m, RH Y-up) comparison."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from wb import VERSION
from wb.common import digest
from wb.export import encode, verify
from wb.project import ProjectFile
from wb.scene import SceneCheck, project


def replay(source: Path, path: Path):
    doc, scene = ProjectFile(source).read()
    if not scene:
        raise ValueError("请选择已保存的非空场景")
    SceneCheck().run(scene)
    snap = project(scene, doc)
    snap.pop("snapshotId")
    preview = json.dumps(
        snap, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()
    data = encode(doc, scene)
    with path.open("xb") as out:
        out.write(data)
    verify(path, doc, scene)
    return dict(
        contentHash=doc["contentHash"],
        preview=digest(preview),
        glb=digest(data),
        objects=len(scene.data["objects"]),
        assets=len(scene.assets),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", nargs="*", metavar="NAME=DIRECTORY")
    parser.add_argument(
        "--examples",
        type=Path,
        help="Replay all projects registered by this release under an examples directory.",
    )
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.examples:
        from wb.application.projects import EXAMPLES

        args.projects.extend(
            f"{label}={args.examples / path}" for label, (_, path) in EXAMPLES.items()
        )
    if not args.projects:
        parser.error("please supply NAME=DIRECTORY or --examples")
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        dest = args.output or Path(tmp)
        dest.mkdir(exist_ok=True, parents=True)
        for item in args.projects:
            label, raw = item.split("=", 1)
            if not re.fullmatch("[a-zA-Z0-9_-]+", label) or label in results:
                raise ValueError(label)
            results[label] = replay(Path(raw), dest / (label + ".glb"))
            print(label, results[label]["objects"], flush=True)
        report = dict(
            version="Replay-1",
            app=VERSION,
            cases=results,
            units="WIR-C2 / Preview-1 RH ENU m rad, GLB 2.0 RH Y-up m",
            scope="Saved scenes only. Excludes snapshotId, provider calls and visual grading.",
        )
        if args.compare:
            previous = json.loads(args.compare.read_text(encoding="utf8"))
            if previous["cases"] != results:
                raise ValueError("场景、投影或 GLB 摘要变化")
            report["matches"] = previous["app"]
        with (dest / "replay.json").open("x", encoding="utf8") as out:
            json.dump(report, out, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
