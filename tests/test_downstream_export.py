"""Tests for C2.122 dual downstream exporters: Minecraft (.schem) & Unity semantic bundle (.zip)."""

import json
import zipfile
from copy import deepcopy
from pathlib import Path

from wb.geometry import Asset, basic
from wb.minecraft import MinecraftExporter, decode_nbt
from wb.project import Project
from wb.resilience import attach_placeholder_to_scene
from wb.unity_bundle import UnityBundleExporter

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_minecraft_exporter_roundtrip_on_lab_example(tmp_path):
    proj = Project(REPO_ROOT / "examples" / "lab")
    out = tmp_path / "lab.schem"
    report = MinecraftExporter().write(proj, out)

    assert out.is_file()
    assert report["verified"] is True
    assert report["format"] == "SpongeSchematic-v3"
    assert report["nonAirVoxels"] > 100
    assert report["mappedObjects"] >= 6
    assert report["clearancesChecked"] >= 1
    assert any(m["objectId"].startswith("lamp_") for m in report["objectMap"])

    # Independent NBT verification
    nbt = decode_nbt(out.read_bytes())
    assert nbt["Schematic"]["Version"] == 3
    assert nbt["Schematic"]["Metadata"]["SourceHash"] == report["source"]["contentHash"]


def test_minecraft_exporter_detects_post_voxelization_clearance_intrusion(tmp_path):
    """Pinpoint the exact objectId when a low hanging object intrudes into south_door_aisle."""
    proj = Project(REPO_ROOT / "examples" / "lab")
    doc, val = proj.formal()
    data = deepcopy(val.data)
    assets = dict(val.assets)

    # Inject an intrusive fixture directly inside the south aisle (x=3..5, y=0..4, z=0..2.5)
    mesh = basic("box", {"size": [0.8, 0.8, 0.8]})
    asset = Asset(mesh, "box", "1.0", {"size": [0.8, 0.8, 0.8]})
    assets[asset.id] = asset
    data["objects"].append(
        {
            "id": "low_lamp_intruder",
            "name": "低垂吊灯反例",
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

    from wb.minecraft import voxelize
    from wb.scene import Scene

    vox = voxelize(Scene(data, assets))
    offenders = {v["objectId"] for v in vox["clearanceViolations"]}
    assert "low_lamp_intruder" in offenders


def test_unity_semantic_bundle_roundtrip_and_placeholder_propagation(tmp_path):
    proj = Project(REPO_ROOT / "examples" / "lab")
    out = tmp_path / "lab-unity.zip"
    report = UnityBundleExporter().write(proj, out)

    assert out.is_file()
    assert report["verified"] is True
    assert report["format"] == "UnitySemanticBundle-1"
    assert report["incrementalSyncKey"] == "objectId"
    assert report["nodes"] == report["semanticsSummary"]["objectCount"]
    assert report["spawnPoints"] >= 1

    with zipfile.ZipFile(out, "r") as zf:
        names = set(zf.namelist())
        assert {
            "scene.glb",
            "scene.semantics.json",
            "Editor/WorldBuilderAutoSetup.cs",
            "README_UNITY_IMPORT.md",
        } <= names
        sem = json.loads(zf.read("scene.semantics.json").decode("utf-8"))
        cs = zf.read("Editor/WorldBuilderAutoSetup.cs").decode("utf-8")
        assert sem["version"] == "UnitySemantics-1"
        assert "WorldBuilderAnchor" in cs
        assert "preservedScripts" in cs

    # Also verify placeholder conflict metadata propagates cleanly into Unity semantics
    doc, val = proj.formal()
    data = deepcopy(val.data)
    assets = dict(val.assets)
    attach_placeholder_to_scene(
        data,
        assets,
        {
            "version": "Placeholder-1",
            "objectId": "unbuilt_stair",
            "code": "OUTSIDE_ENVELOPE",
            "stage": "E_BUILD",
            "ownerStage": "D_LAYOUT",
            "summary": "楼梯超出净空",
            "bounds": {"x": 0.4, "y": 4.2, "z": 0.0, "w": 1.0, "d": 1.0, "h": 2.0},
            "suggestedActions": ["人工调整"],
        },
    )
    from wb.scene import Scene
    from wb.unity_bundle import build_semantics

    sem2 = build_semantics(doc, Scene(data, assets))
    assert sem2["summary"]["placeholderCount"] == 1
    assert sem2["placeholders"][0]["navigationRole"] == "ConflictPlaceholder"


def test_delivery_service_exposes_all_four_formats(tmp_path):
    from types import SimpleNamespace

    from wb.application.delivery import StudioDelivery

    proj = Project(REPO_ROOT / "examples" / "lab")
    session = SimpleNamespace(project=lambda: proj, home=tmp_path)
    delivery = StudioDelivery(session)
    try:
        for fmt, ext in (("glb", ".glb"), ("obj", ".obj"), ("unity_bundle", ".zip"), ("minecraft", ".schem")):
            rep = delivery.export(format=fmt)
            assert rep["verified"] is True
            assert rep["filename"].endswith(ext)
            blob = delivery.download(rep["downloadKey"])
            assert len(blob) == rep["bytes"]
    finally:
        delivery.close()
