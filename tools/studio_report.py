"""StudioReport-1. Read-only comparison of WIR-C2 workshop recipes and bound meshes.

Building-local ENU metres, radians. No inference of model authorship or style.
"""

import argparse
import json
from pathlib import Path

from wb import VERSION, components, interiors
from wb.common import require
from wb.component_edit import preflight
from wb.project import ProjectFile


def rooms(c):
    for floor, group in interiors.audit(c).items():
        specs = [
            r
            for r in c.subdivision[floor]
            if "suite" in r and r.get("placement") == interiors.VERSION
        ]
        for room, actual in zip(specs, group["spaces"], strict=True):
            if not (
                "workbench" in actual["placed"] or "workbench" in actual["missing"]
            ):
                continue
            design = room.get("workroom", {})
            piece = design.get("piece", {})
            x, y, *_ = room["boundsM"]
            observed = {}
            for bench in actual.get("benchLocations", []):
                u, v = bench["centerM"]
                bench["roomCenterM"] = [round(u - x, 3), round(v - y, 3)]
                if sample := bench.get("sample"):
                    observed[str(bench["index"])] = sample["parts"]
            yield dict(
                id=room["id"],
                layout=room.get("stations", {}).get("pattern", "floor"),
                workflow=design.get("version"),
                piece=piece.get("name"),
                stages=piece.get("stages", {}),
                observedStages=observed,
                actual=actual,
            )


def report(source):
    doc, scene = ProjectFile(source).read()
    buildings = {}
    for obj in scene.data["objects"]:
        recipe = obj["geometry"].get("architecture")
        if not recipe or not recipe.get("subdivision"):
            continue
        c = components.restore(recipe)
        preflight(c)
        mesh = scene.assets[obj["assetRef"]].mesh
        spans = components.binding(c, mesh)["spans"]
        require(
            spans == mesh.get("components", {}).get("spans"),
            "构件范围不匹配 " + obj["id"],
        )
        buildings[obj["id"]] = dict(boundCells=len(spans), rooms=list(rooms(c)))
    return dict(
        tool="StudioReport-1",
        version=VERSION,
        sourceHash=doc["contentHash"],
        units=doc["units"],
        axes=doc["axes"],
        buildings=buildings,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    print(json.dumps(report(parser.parse_args().project), ensure_ascii=False, indent=2))
