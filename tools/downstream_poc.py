"""Offline Dual-Downstream PoC Verification: Unity Semantic Bundle & Minecraft .schem.

Run with:
    python -X utf8 -m tools.downstream_poc
Writes reproducible evidence to spec/reviews/C2.122-downstream-poc.json.
"""

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from wb.export import GlbExporter
from wb.geometry import Asset, basic
from wb.minecraft import MinecraftExporter, voxelize
from wb.obj import ObjExporter
from wb.project import Project
from wb.scene import Scene
from wb.unity_bundle import UnityBundleExporter


def _find_examples(repo_root: Path) -> list[tuple[str, Path]]:
    candidates = [
        ("lab", repo_root / "examples" / "lab"),
        ("landscape", repo_root / "examples" / "landscape" / "WIR"),
        ("architecture", repo_root / "examples" / "architecture" / "WIR"),
        ("parametric_aster", repo_root / "examples" / "parametric" / "Aster" / "WIR"),
    ]
    return [(name, p) for name, p in candidates if (p / "scene.wir.json").is_file()]


def run_downstream_poc(repo_root: Path | None = None) -> dict:
    root = repo_root or Path(__file__).resolve().parent.parent
    examples = _find_examples(root)
    results = []

    with TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for name, path in examples:
            proj = Project(path)
            glb_rep = GlbExporter().write(proj, tmp_dir / f"{name}.glb")
            obj_rep = ObjExporter().write(proj, tmp_dir / f"{name}.obj")
            unity_rep = UnityBundleExporter().write(proj, tmp_dir / f"{name}-unity.zip")
            mc_rep = MinecraftExporter().write(proj, tmp_dir / f"{name}.schem")

            results.append(
                {
                    "example": name,
                    "sourceRevision": glb_rep["source"]["revision"],
                    "sourceHash": glb_rep["source"]["contentHash"],
                    "objectCount": glb_rep["objects"],
                    "glb": {
                        "bytes": glb_rep["bytes"],
                        "verified": glb_rep["verified"],
                        "deliveryMs": glb_rep["deliveryMs"],
                    },
                    "obj": {
                        "bytes": obj_rep["bytes"],
                        "triangles": obj_rep["triangles"],
                        "verified": obj_rep["verified"],
                        "deliveryMs": obj_rep["deliveryMs"],
                    },
                    "unityBundle": {
                        "bytes": unity_rep["bytes"],
                        "glbBytes": unity_rep["glbBytes"],
                        "nodes": unity_rep["nodes"],
                        "semanticsSummary": unity_rep["semanticsSummary"],
                        "spawnPoints": unity_rep["spawnPoints"],
                        "corridors": unity_rep["corridors"],
                        "incrementalSyncKey": unity_rep["incrementalSyncKey"],
                        "verified": unity_rep["verified"],
                        "deliveryMs": unity_rep["deliveryMs"],
                    },
                    "minecraft": {
                        "bytes": mc_rep["bytes"],
                        "dimensionsBlocks": mc_rep["dimensionsBlocks"],
                        "effectiveScaleBlocksPerM": mc_rep["effectiveScaleBlocksPerM"],
                        "paletteSize": mc_rep["paletteSize"],
                        "nonAirVoxels": mc_rep["nonAirVoxels"],
                        "mappedObjects": mc_rep["mappedObjects"],
                        "lossEntries": len(mc_rep["differences"]),
                        "clearancesChecked": mc_rep["clearancesChecked"],
                        "clearanceViolations": len(mc_rep["clearanceViolations"]),
                        "verified": mc_rep["verified"],
                        "deliveryMs": mc_rep["deliveryMs"],
                    },
                }
            )

    # Counterexample check: low-hanging lamp intruding into south_door_aisle in lab
    lab_proj = Project(root / "examples" / "lab")
    _, val = lab_proj.formal()
    data = deepcopy(val.data)
    assets = dict(val.assets)
    mesh = basic("box", {"size": [0.8, 0.8, 0.8]})
    asset = Asset(mesh, "box", "1.0", {"size": [0.8, 0.8, 0.8]})
    assets[asset.id] = asset
    data["objects"].append(
        {
            "id": "lamp_low_counterexample",
            "name": "过低吊灯反例",
            "kind": "item_lamp",
            "parentId": data["rootId"],
            "transform": {
                "translationM": [4.0, 2.0, 1.5],
                "rotationXyzw": [0.0, 0.0, 0.0, 1.0],
                "scale": [1.0, 1.0, 1.0],
            },
            "geometry": {"type": "primitive", "shape": "box", "sizeM": [0.8, 0.8, 0.8], "pivot": "base"},
            "assetRef": asset.id,
            "materialSlots": [data["materials"][0]["id"]],
            "styleRef": data["styles"][0]["id"],
            "requirementIds": ["lamp"],
        }
    )
    vox_bad = voxelize(Scene(data, assets))

    return {
        "benchmark": "C2.122-Dual-Downstream-Export-PoC",
        "examplesTested": len(results),
        "allFormatsVerified": all(
            r["glb"]["verified"]
            and r["obj"]["verified"]
            and r["unityBundle"]["verified"]
            and r["minecraft"]["verified"]
            for r in results
        ),
        "results": results,
        "clearanceCounterexample": {
            "injectedObjectId": "lamp_low_counterexample",
            "detectedViolations": vox_bad["clearanceViolations"],
            "pinpointedCorrectly": any(
                v["objectId"] == "lamp_low_counterexample"
                for v in vox_bad["clearanceViolations"]
            ),
        },
    }


def main():
    root = Path(__file__).resolve().parent.parent
    report = run_downstream_poc(root)
    out = root / "spec" / "reviews" / "C2.122-downstream-poc.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "examplesTested": report["examplesTested"],
                "allFormatsVerified": report["allFormatsVerified"],
                "counterexamplePinpointed": report["clearanceCounterexample"]["pinpointedCorrectly"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
