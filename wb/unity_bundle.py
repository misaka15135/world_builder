"""Unity semantic assembly bundle (.zip): GLB 2.0 + semantics.json + incremental Editor C#."""

import io
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .common import digest, require
from .export import convert as glb_convert
from .export import encode as glb_encode
from .export import verify as glb_verify
from .export import write_verified
from .project import identity
from .scene import points, table, world

SCOPE = (
    "Unity 语义装配包 (.zip)：包含 GLB 2.0 静态网格、scene.semantics.json "
    "（房间/楼层/碰撞/导航/地标/冲突占位语义与稳定 objectId）及 "
    "Editor/WorldBuilderAutoSetup.cs（一键挂碰撞、NavMesh 标记与按 objectId 增量同步）。"
)


def _classify_semantics(obj: dict) -> tuple[str, str, bool]:
    kind = str(obj.get("kind", "")).lower()
    name = str(obj.get("name", "")).lower()
    is_placeholder = bool(obj.get("geometry", {}).get("placeholder")) or kind == "item_placeholder"
    if is_placeholder:
        return "BoxCollider", "ConflictPlaceholder", True
    if not obj.get("assetRef"):
        return "None", "Group", False
    if kind in ("floor", "road", "path", "ground", "terrain") or "地" in name or "路" in name:
        return "MeshCollider", "Walkable", False
    if kind in ("wall", "ceiling", "roof", "building", "architecture") or "墙" in name or "楼" in name:
        return "MeshCollider", "NotWalkable", False
    if "water" in kind or "river" in kind or "水" in name or "河" in name:
        return "BoxCollider", "NotWalkable", False
    if "lamp" in obj.get("id", "").lower() or "灯" in name:
        return "BoxCollider", "Interactable", False
    return "BoxCollider", "Obstacle", False


def build_semantics(header: dict, value) -> dict:
    scene = value.data
    objs = table(scene["objects"])
    transforms = world(scene)
    src = identity(header)

    entries: list[dict] = []
    rooms: list[dict] = []
    landmarks: list[dict] = []
    placeholders: list[dict] = []

    for oid in sorted(objs):
        obj = objs[oid]
        collider, nav_role, is_placeholder = _classify_semantics(obj)
        ref = obj.get("assetRef")
        wir_bounds = None
        unity_bounds = None
        if ref:
            mesh = value.assets[ref].mesh
            xyz = points(transforms[oid], np.reshape(mesh["positions"], (-1, 3)))
            lo = xyz.min(axis=0)
            hi = xyz.max(axis=0)
            wir_bounds = [[round(float(v), 4) for v in lo], [round(float(v), 4) for v in hi]]
            u0 = glb_convert(lo.tolist())
            u1 = glb_convert(hi.tolist())
            unity_bounds = [
                [round(min(u0[i], u1[i]), 4) for i in range(3)],
                [round(max(u0[i], u1[i]), 4) for i in range(3)],
            ]

        world_pos = transforms[oid][:3, 3].tolist()
        entry = {
            "objectId": oid,
            "displayName": obj["name"],
            "kind": obj["kind"],
            "parentId": obj["parentId"],
            "hasMesh": bool(ref),
            "wirPositionM": [round(float(v), 4) for v in world_pos],
            "unityPositionM": [round(float(v), 4) for v in glb_convert(world_pos)],
            "wirBoundsM": wir_bounds,
            "unityBoundsM": unity_bounds,
            "colliderType": collider,
            "navigationRole": nav_role,
            "isPlaceholder": is_placeholder,
            "requirementIds": list(obj.get("requirementIds", [])),
        }
        if is_placeholder:
            entry["conflictDetail"] = obj.get("geometry", {}).get("placeholder")
            placeholders.append(entry)
        entries.append(entry)

        if obj["kind"] in ("room", "zone", "floor", "building") or "室" in obj["name"] or "楼" in obj["name"]:
            rooms.append({"objectId": oid, "name": obj["name"], "kind": obj["kind"], "unityBoundsM": unity_bounds})
        if obj["kind"] in ("building", "landmark", "gate") or "门" in obj["name"] or "中心" in obj["name"]:
            landmarks.append(
                {
                    "objectId": oid,
                    "name": obj["name"],
                    "unityPositionM": entry["unityPositionM"],
                }
            )

    # Extract declared corridors/aisles and synthesize a safe spawn point.
    size = scene.get("settings", {}).get("sizeM") or [10.0, 10.0, 4.0]
    aisle = scene.get("settings", {}).get("aisle") or scene.get("settings", {}).get("aisleM")
    corridors = []
    spawn_points = []
    if isinstance(aisle, (list, tuple)) and len(aisle) == 3 and len(size) == 3:
        w = float(size[0])
        aw, ad, ah = map(float, aisle)
        if aw > 0 and ad > 0 and ah > 0:
            corridors.append(
                {
                    "id": "south_door_aisle",
                    "wirMinM": [round(w / 2.0 - aw / 2.0, 3), 0.0, 0.0],
                    "wirMaxM": [round(w / 2.0 + aw / 2.0, 3), round(ad, 3), round(ah, 3)],
                }
            )
            spawn_wir = [w / 2.0, min(ad * 0.35, 1.0), 0.0]
            spawn_points.append(
                {
                    "id": "spawn_main_entry",
                    "wirPositionM": [round(v, 3) for v in spawn_wir],
                    "unityPositionM": [round(v, 3) for v in glb_convert(spawn_wir)],
                }
            )
    if not spawn_points:
        spawn_wir = [float(size[0]) * 0.5, float(size[1]) * 0.15, 0.0]
        spawn_points.append(
            {
                "id": "spawn_default",
                "wirPositionM": [round(v, 3) for v in spawn_wir],
                "unityPositionM": [round(v, 3) for v in glb_convert(spawn_wir)],
            }
        )

    return {
        "version": "UnitySemantics-1",
        "generator": "World Builder C2.122",
        "source": src,
        "coordinates": {
            "source": "WIR-C2 RH ENU (X=East, Y=North, Z=Up, meters)",
            "target": "glTF/Unity Y-Up (X=East, Y=Up, -Z=North, meters)",
        },
        "summary": {
            "objectCount": len(entries),
            "meshObjectCount": sum(1 for e in entries if e["hasMesh"]),
            "roomCount": len(rooms),
            "landmarkCount": len(landmarks),
            "placeholderCount": len(placeholders),
        },
        "spawnPoints": spawn_points,
        "corridors": corridors,
        "rooms": rooms,
        "landmarks": landmarks,
        "placeholders": placeholders,
        "objects": entries,
    }


def generate_unity_editor_script(semantics: dict) -> str:
    src = semantics["source"]
    return f"""// Auto-generated by World Builder C2.122
// Source Project: {src['projectId']} | Revision: r{src['revision']} | Hash: {src['contentHash']}
// Place under Assets/Editor/ in a Unity project with glTFast installed.
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace WorldBuilder.EditorTools
{{
    public class WorldBuilderAnchor : MonoBehaviour
    {{
        public string objectId;
        public string kind;
        public string navigationRole;
        public bool isPlaceholder;
        public string sourceHash;
    }}

    [Serializable]
    internal class SemanticObject
    {{
        public string objectId;
        public string displayName;
        public string kind;
        public bool hasMesh;
        public string colliderType;
        public string navigationRole;
        public bool isPlaceholder;
    }}

    [Serializable]
    internal class SpawnPoint
    {{
        public string id;
        public float[] unityPositionM;
    }}

    [Serializable]
    internal class SemanticSource
    {{
        public string projectId;
        public int revision;
        public string contentHash;
    }}

    [Serializable]
    internal class SemanticManifest
    {{
        public string version;
        public SemanticSource source;
        public SemanticObject[] objects;
        public SpawnPoint[] spawnPoints;
    }}

    public static class WorldBuilderAutoSetup
    {{
        [MenuItem("Tools/World Builder/Apply or Sync Semantics to Selected Root")]
        public static void ApplyToSelectedRoot()
        {{
            var root = Selection.activeGameObject;
            if (root == null)
            {{
                EditorUtility.DisplayDialog("World Builder", "请先在 Hierarchy 中选中已导入的 scene.glb 根节点。", "确定");
                return;
            }}
            string jsonPath = EditorUtility.OpenFilePanel("选择 scene.semantics.json", Application.dataPath, "json");
            if (string.IsNullOrEmpty(jsonPath)) return;

            var manifest = JsonUtility.FromJson<SemanticManifest>(File.ReadAllText(jsonPath));
            if (manifest == null || manifest.objects == null)
            {{
                Debug.LogError("[WorldBuilder] 无法解析 scene.semantics.json");
                return;
            }}

            var byId = new Dictionary<string, SemanticObject>();
            foreach (var item in manifest.objects) byId[item.objectId] = item;

            int updated = 0;
            int preservedScripts = 0;
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {{
                if (!byId.TryGetValue(t.gameObject.name, out var sem)) continue;

                // Non-destructive incremental sync: keep user-attached gameplay MonoBehaviours intact.
                var existingScripts = t.gameObject.GetComponents<MonoBehaviour>();
                foreach (var mb in existingScripts)
                {{
                    if (mb != null && !(mb is WorldBuilderAnchor)) preservedScripts++;
                }}

                var anchor = t.gameObject.GetComponent<WorldBuilderAnchor>();
                if (anchor == null) anchor = t.gameObject.AddComponent<WorldBuilderAnchor>();
                anchor.objectId = sem.objectId;
                anchor.kind = sem.kind;
                anchor.navigationRole = sem.navigationRole;
                anchor.isPlaceholder = sem.isPlaceholder;
                anchor.sourceHash = manifest.source != null ? manifest.source.contentHash : "";

                if (sem.hasMesh)
                {{
                    if (sem.colliderType == "MeshCollider" && t.gameObject.GetComponent<MeshCollider>() == null)
                        t.gameObject.AddComponent<MeshCollider>();
                    else if (sem.colliderType == "BoxCollider" && t.gameObject.GetComponent<BoxCollider>() == null)
                        t.gameObject.AddComponent<BoxCollider>();
                }}

                if (sem.navigationRole == "Walkable" || sem.navigationRole == "NotWalkable" || sem.navigationRole == "Obstacle")
                {{
                    var flags = GameObjectUtility.GetStaticEditorFlags(t.gameObject);
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, flags | StaticEditorFlags.NavigationStatic);
                }}
                updated++;
            }}

            // Create or update Spawn Points without duplicating on re-sync.
            var spawnGroup = root.transform.Find("WB_SpawnPoints") ?? new GameObject("WB_SpawnPoints").transform;
            spawnGroup.SetParent(root.transform, false);
            if (manifest.spawnPoints != null)
            {{
                foreach (var sp in manifest.spawnPoints)
                {{
                    if (sp.unityPositionM == null || sp.unityPositionM.Length < 3) continue;
                    var marker = spawnGroup.Find(sp.id) ?? new GameObject(sp.id).transform;
                    marker.SetParent(spawnGroup, false);
                    marker.localPosition = new Vector3(sp.unityPositionM[0], sp.unityPositionM[1], sp.unityPositionM[2]);
                }}
            }}

            Debug.Log($"[WorldBuilder] 同步完成：已装配 {{updated}} 个语义节点，保留用户自定义脚本 {{preservedScripts}} 个 (r{{manifest.source?.revision}})。");
        }}
    }}
}}
#endif
"""


def _readme_md(semantics: dict) -> str:
    src = semantics["source"]
    s = semantics["summary"]
    return (
        f"# World Builder Unity Semantic Bundle (r{src['revision']})\n\n"
        f"- **Source Project**: `{src['projectId']}`\n"
        f"- **Content Hash**: `{src['contentHash']}`\n"
        f"- **Objects**: {s['objectCount']} total / {s['meshObjectCount']} meshes / "
        f"{s['roomCount']} rooms / {s['placeholderCount']} conflict placeholders\n\n"
        "## Quick Import & Non-Destructive Sync\n"
        "1. Install `com.unity.cloud.gltfast` (glTFast) in Unity.\n"
        "2. Copy `scene.glb` and `scene.semantics.json` into `Assets/WorldBuilder/`, "
        "and copy `Editor/WorldBuilderAutoSetup.cs` into `Assets/Editor/`.\n"
        "3. Drag `scene.glb` into your Scene, select its root object, and run "
        "`Tools -> World Builder -> Apply or Sync Semantics to Selected Root`.\n"
        "4. On future revisions, replace `scene.glb` + `scene.semantics.json` and re-run "
        "the menu command: components match by `objectId`, preserving your gameplay scripts.\n"
    )


def encode(header, value) -> bytes:
    glb_bytes = glb_encode(header, value)
    semantics = build_semantics(header, value)
    sem_bytes = (json.dumps(semantics, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    cs_bytes = generate_unity_editor_script(semantics).encode("utf-8")
    readme_bytes = _readme_md(semantics).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in (
            ("scene.glb", glb_bytes),
            ("scene.semantics.json", sem_bytes),
            ("Editor/WorldBuilderAutoSetup.cs", cs_bytes),
            ("README_UNITY_IMPORT.md", readme_bytes),
        ):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 31, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return buf.getvalue()


def verify(path, header, value):
    raw = Path(path).read_bytes()
    src = identity(header)
    required_files = {
        "scene.glb",
        "scene.semantics.json",
        "Editor/WorldBuilderAutoSetup.cs",
        "README_UNITY_IMPORT.md",
    }
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        names = set(zf.namelist())
        require(required_files <= names, "Unity 语义包缺少必需文件")
        glb_bytes = zf.read("scene.glb")
        sem = json.loads(zf.read("scene.semantics.json").decode("utf-8"))
        cs_text = zf.read("Editor/WorldBuilderAutoSetup.cs").decode("utf-8")

    require(
        sem.get("version") == "UnitySemantics-1"
        and sem.get("source") == src,
        "semantics.json 源修订或摘要不符",
    )
    require(src["contentHash"] in cs_text, "Editor C# 脚本缺少源内容摘要")

    objs = table(value.data["objects"])
    sem_ids = {o["objectId"] for o in sem.get("objects", [])}
    require(sem_ids == set(objs.keys()), "semantics.json 未覆盖全部 WIR 对象")

    with TemporaryDirectory() as tmp:
        glb_path = Path(tmp) / "scene.glb"
        glb_path.write_bytes(glb_bytes)
        glb_nodes = glb_verify(glb_path, header, value)

    return {
        "format": "UnitySemanticBundle-1",
        "entries": sorted(required_files),
        "glbBytes": len(glb_bytes),
        "glbSha256": digest(glb_bytes),
        "nodes": len(glb_nodes),
        "semanticsSummary": sem["summary"],
        "spawnPoints": len(sem["spawnPoints"]),
        "corridors": len(sem["corridors"]),
        "incrementalSyncKey": "objectId",
        "sha256": digest(raw),
        "verified": True,
    }


class UnityBundleExporter:
    suffix = ".zip"

    def write(self, project, path, expected=None):
        return write_verified(
            project, path, expected, self.suffix, SCOPE, encode, verify
        )
