"""LandmarkViews-1. Offline Blender diagnostic for trusted local WIR-C2 projects.

blender -b --factory-startup --disable-autoexec --python tools/landmark_views.py -- WIR output
Right-handed ENU m. Cutaways isolate the built slabs, fittings and circulation.
Do not use renders as evidence of daylight performance or clearance compliance.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path


def render(root, dest):
    import bpy
    import numpy as np
    from mathutils import Matrix, Quaternion, Vector

    doc = json.loads((root / "scene.wir.json").read_bytes())
    source = doc["scene"]
    target = next(
        o
        for o in source["objects"]
        if o["geometry"].get("architecture", {}).get("landmark")
    )
    recipe = target["geometry"]["architecture"]
    width, depth, height = recipe["sizeM"]
    pitch = recipe["evidence"]["pitchM"]
    dest.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 5
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1080, 720
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.67, 0.80, 1, 1)
    bg.inputs["Strength"].default_value = 0.88
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.35

    def add(name, data):
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        return obj

    sun = add("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.0
    sun.data.angle = math.radians(5)
    sun.rotation_euler = Vector((0.46, 0.70, -1)).to_track_quat("-Z", "Y").to_euler()
    cam = add("Camera", bpy.data.cameras.new("Camera"))
    scene.camera = cam
    cam.data.clip_end = 2000
    materials = {}
    for m in source["materials"]:
        mat = materials[m["id"]] = bpy.data.materials.new(m["id"])
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF").inputs
        bs["Base Color"].default_value = m["baseColor"]
        bs["Metallic"].default_value = m["metallic"]
        bs["Roughness"].default_value = m["roughness"]
        bs["Alpha"].default_value = m["baseColor"][3]
        if "emissive" in m:
            bs["Emission Color"].default_value = (*m["emissive"], 1)
            bs["Emission Strength"].default_value = 1
    table = {o["id"]: o for o in source["objects"]}

    def world(o):
        t = o["transform"]
        x, y, z, w = t["rotationXyzw"]
        local = Matrix.LocRotScale(
            Vector(t["translationM"]), Quaternion((w, x, y, z)), Vector(t["scale"])
        )
        return world(table[o["parentId"]]) @ local if o["parentId"] else local

    origin = world(target).inverted()
    meshes = {}
    views = []

    def read(ref):
        if not re.fullmatch(r"[a-f0-9]{64}", ref):
            raise ValueError("invalid asset reference")
        return json.loads((root / "assets" / (ref + ".json")).read_bytes())

    def make(name, model, slots, show=None):
        vertices = np.asarray(model["positions"], np.float32).reshape(-1, 3)
        tris = np.asarray(model["indices"], np.int32).reshape(-1, 3)
        painted = np.repeat(
            [p["slot"] for p in model["parts"]],
            [p["count"] // 3 for p in model["parts"]],
        ).astype(np.int32)
        if show is not None:
            tris, painted = tris[show], painted[show]
            keep, remap = np.unique(tris.ravel(), return_inverse=True)
            vertices = vertices[keep]
            tris = remap.astype(np.int32).reshape(-1, 3)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(len(vertices))
        mesh.vertices.foreach_set("co", vertices.ravel())
        mesh.loops.add(tris.size)
        mesh.loops.foreach_set("vertex_index", tris.ravel())
        mesh.polygons.add(len(tris))
        mesh.polygons.foreach_set(
            "loop_start", np.arange(0, tris.size, 3, dtype=np.int32)
        )
        for s in slots:
            mesh.materials.append(materials[s])
        mesh.polygons.foreach_set("material_index", painted)
        mesh.update()
        return mesh

    def shot(name, eye, aim, span=None):
        cam.location = eye
        cam.rotation_euler = (
            (Vector(aim) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        )
        cam.data.type = "ORTHO" if span else "PERSP"
        if span:
            cam.data.ortho_scale = span
        else:
            cam.data.lens = 25
        scene.render.filepath = str(dest / (name + ".png"))
        bpy.ops.render.render(write_still=True)
        views.append(
            dict(
                name=name,
                eyeM=eye,
                aimM=aim,
                orthoSpanM=span,
                exposureEV=round(scene.view_settings.exposure, 2),
                samples=scene.cycles.samples,
                maxBounces=scene.cycles.max_bounces,
            )
        )

    model = read(target["assetRef"])
    slots = target["materialSlots"]
    outside = []
    outside.append(add("Exterior", make("Building", model, slots)))
    for o in source["objects"]:
        ref = o["assetRef"]
        if not ref or o == target:
            continue
        key = ref, tuple(o["materialSlots"])
        if key not in meshes:
            meshes[key] = make(o["id"], read(ref), key[1])
        obj = add(o["id"], meshes[key])
        obj.matrix_world = origin @ world(o)
        outside.append(obj)
    span = max(width, depth)
    shot("street", (0.72 * span, -1.12 * span, 0.61 * span), (0, 0, height * 0.28))
    section = recipe.get("landmarkMassing") or {}
    if section:
        shot(
            "arrival",
            (-0.30 * width, -depth / 2 - 0.24 * span, height * 0.34),
            (0, -depth / 2 + 4, height * 0.31),
        )
    for o in outside:
        o.hide_render = True
    if section.get("courtM"):
        # Remove only the roof for an unobstructed diagonal section through
        # every gallery. Keep the occupied floor plates and all guardrails.
        mask = np.ones(len(model["indices"]) // 3, dtype=bool)
        for path, (start, count) in model["components"]["spans"].items():
            if path.startswith("structure/roof/"):
                mask[start // 3 : (start + count) // 3] = False
        atrium = add("Gallery", make("Gallery", model, slots, mask))
        length, across = section["courtM"]
        eye = (length / 2 + section["loopM"] * 0.82, -across * 0.46, pitch * 1.36)
        scene.cycles.samples = 13
        scene.cycles.max_bounces = 5
        scene.view_settings.exposure = 1.35
        shot("gallery", eye, (-length * 0.08, 0, pitch * 1.25))
        shot(
            "atrium",
            (length * 0.46, -across * 0.43, height + length * 0.40),
            (0, 0, height * 0.35),
        )
        atrium.hide_render = True
        # Eye-level view with the roof, external envelope and lighting intact.
        outside[0].hide_render = False
        scene.view_settings.exposure = 2.24
        shot(
            "inside",
            (-length / 2 - section["loopM"] * 0.76, -across * 0.45, 1.86),
            (length * 0.12, 0, pitch * 1.16),
        )
        outside[0].hide_render = True
        scene.view_settings.exposure = 0.35
        scene.cycles.samples = 5
        scene.cycles.max_bounces = 2
    for floor, rooms in recipe["subdivision"].items():
        base = (int(floor[5:]) - 1) * pitch
        mask = np.zeros(len(model["indices"]) // 3, dtype=bool)
        for path, (start, count) in model["components"]["spans"].items():
            if (path.startswith(floor + "/") and "pendant" not in path) or (
                path.startswith("structure/stairs/") and "/" + floor + "/" in path
            ):
                mask[start // 3 : (start + count) // 3] = True
        obj = add(floor, make(floor, model, slots, mask))
        shot(
            floor,
            (span * 0.08, -span * 0.44, base + span * 1.55),
            (0, 0, base),
            max(1.35 * width, 1.77 * depth),
        )
        focus = next(
            (
                r
                for r in rooms
                if r["fixture"]
                in (
                    "cinemaScreen",
                    "proscenium",
                    "retailAisle",
                    "reading",
                    "boothDining",
                    "garmentRail",
                )
            ),
            rooms[0],
        )

        def detail(room, suffix, floor=floor, base=base):
            a, b, d, e = room["boundsM"]
            direction = -1 if room["northDoor"] else 1
            x = (a + d) / 2
            front = e if direction < 0 else b
            y = front + direction * (e - b) * 0.54
            shot(
                floor + "-" + suffix,
                (
                    x + 0.28 * (d - a),
                    front + direction * 1.2,
                    base + min(7.5, 0.28 * (e - b)),
                ),
                (x, y, base + 0.84),
            )

        detail(focus, "detail")
        for key in ("boutiqueDisplay", "billiardTable", "archive"):
            other = next((r for r in rooms if r["fixture"] == key), None)
            if other and other != focus:
                detail(other, key)
        obj.hide_render = True
    meta = dict(
        version="LandmarkViews-1",
        source="WIR-C2",
        sourceHash=doc["contentHash"],
        target=target["id"],
        units=doc["units"],
        axes=doc["axes"],
        origin="landmark local ENU",
        views=views,
        limits="Diagnostic only. Gallery and atrium omit the roof. Inside keeps the shell. Floor cutaways omit external walls, roof, other levels and pendant lighting. Base colours without texture maps.",
    )
    (dest / "views.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    render(Path(args[0]).resolve(), Path(args[1]).resolve())
