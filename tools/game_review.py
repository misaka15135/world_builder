"""Inspect a WIR-C2 map and its static glTF derivative. Offline, metres.

    python -m tools.game_review <WIR folder> <World.glb> <new report folder>

Writes MapAudit-1.json (ENU) and GameRuntime-1.json (Y-up). No model,
configuration, credentials, project history or prompt transcripts are exported.
"""

import argparse
import json
import struct
from pathlib import Path

from wb import VERSION
from wb.common import require
from wb.export import verify
from wb.project import Project, identity
from wb.scene import SceneCheck


def runtime(path):
    with Path(path).open("rb") as stream:
        magic, version, _, length, kind = struct.unpack("<4s4I", stream.read(20))
        require(
            magic == b"glTF" and version == 2 and kind == 0x4E4F534A,
            "缺少 glTF 2.0 JSON",
        )
        g = json.loads(stream.read(length))
    return g["scenes"][g["scene"]]["extras"]["gameMap"]


def collect(root, path):
    project = Project(root)
    doc, value = project.formal()
    settings = value.data["settings"]
    require(settings.get("generator") == "GameMap-1", "需要含室外路线的 WIR 地图")
    report = SceneCheck().run(value)
    verify(path, doc, value)
    info = runtime(path)
    zones = settings["parametric"]["zones"]
    objects = value.data["objects"]
    stats = {
        k: dict(
            name=z["name"],
            subject=z.get("purpose", z["anchor"]),
            model=z.get("model", {}).get("source", "catalogue"),
            versions=z.get("model", {}).get("version", "MapBuildings-1 / MapProps-1"),
            unplaced=z.get("unresolved", []),
        )
        for k, z in zones.items()
    }
    runtime_data = dict(info, wir=identity(doc))
    return dict(
        version="MapAudit-1",
        software=VERSION,
        source="WIR-C2",
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        generation=settings["parametric"]["plan"],
        districts=stats,
        assessment=settings.get("mapReview"),
        objects=len(objects),
        meshNodes=len(info["colliders"]),
        cells=len(info["grid"]["cells"]),
        prototypes=len({o["assetRef"] for o in objects if o["assetRef"]}),
        triangles=sum(
            len(value.assets[o["assetRef"]].mesh["indices"]) // 3
            for o in objects
            if o["assetRef"]
        ),
        geometryCollision=report["collision"],
        gameAccess=report["gameAccess"],
        limits="实际网格静态核验。地物落点为最低顶点抽查，通行检查不模拟车辆转向、完整角色行为和关卡逻辑。",
    ), runtime_data


def write(target, audit, game):
    target.mkdir(exist_ok=True, parents=True)
    for item in (audit, game):
        with (target / (item["version"] + ".json")).open("x", encoding="utf-8") as f:
            json.dump(item, f, indent=2, ensure_ascii=False, allow_nan=False)
            f.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("wir", "glb", "dest"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    write(args.dest, *collect(args.wir, args.glb))


if __name__ == "__main__":
    main()
