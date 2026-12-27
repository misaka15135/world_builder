"""GameViews-1. Offline Blender diagnostic for trusted local WIR-C2 projects.

blender -b --factory-startup --disable-autoexec --python tools/game_views.py -- WIR output
Right-handed ENU m. Whole WIR models, Y north. Sky, sun and emissive strength are presentation choices.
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
    settings = source["settings"]
    game = settings.get("gameMap", {})
    width, depth, height = settings["sizeM"]
    time = game.get("time", settings.get("lighting", "day"))
    night = time == "night"
    warm = time in ("sunset", "dusk")
    dest.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 7 if not night else 10
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1194, 736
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
    cam.data.clip_end = 4 * max(width,depth)
    if night:
        sun.data.color = (0.5, 0.65, 1)
        sun.data.energy = 0.85
        bg.inputs["Color"].default_value = (0.048, 0.077, 0.18, 1)
        scene.view_settings.exposure = 0.45
    elif warm:
        sun.data.color = (1, 0.62, 0.34)
        sun.data.energy = 4.0
        sun.rotation_euler = (
            Vector((0.83, 0.48, -0.47)).to_track_quat("-Z", "Y").to_euler()
        )
        bg.inputs["Color"].default_value = (0.83, 0.59, 0.42, 1)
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
            bs["Emission Strength"].default_value = 3.1 if night else 1
        tex = m.get("baseColorTextureId")
        if tex and re.fullmatch(r"[a-f0-9]{64}", tex):
            path = root / "assets" / (tex + ".png")
            if path.is_file():
                nodes = mat.node_tree.nodes
                image = nodes.new("ShaderNodeTexImage")
                image.image = bpy.data.images.load(str(path), check_existing=True)
                mix = nodes.new("ShaderNodeMixRGB")
                mix.blend_type = "MULTIPLY"
                mix.inputs[0].default_value = 1
                mix.inputs[1].default_value = m["baseColor"]
                mat.node_tree.links.new(image.outputs[0], mix.inputs[2])
                mat.node_tree.links.new(mix.outputs[0], bs["Base Color"])
    table = {o["id"]: o for o in source["objects"]}

    def world(o):
        t = o["transform"]
        x, y, z, w = t["rotationXyzw"]
        local = Matrix.LocRotScale(
            Vector(t["translationM"]), Quaternion((w, x, y, z)), Vector(t["scale"])
        )
        return world(table[o["parentId"]]) @ local if o["parentId"] else local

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
        if "uv0" in model:
            uv = mesh.uv_layers.new(name="UV0")
            coords = np.reshape(model["uv0"], (-1, 2))[tris.ravel()].astype(np.float32)
            coords[:, 1] = 1 - coords[:, 1]
            uv.data.foreach_set("uv", coords.ravel())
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
            cam.data.lens = 26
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

    for o in source["objects"]:
        ref = o["assetRef"]
        if not ref:
            continue
        key = (ref, tuple(o["materialSlots"]))
        if key not in meshes:
            meshes[key] = make(o["id"], read(ref), key[1])
        obj = add(o["id"], meshes[key])
        obj.matrix_world = world(o)
    span = max(width, depth)
    x, y = width / 2, depth / 2
    shot(
        "overview",
        (x + 0.54 * span, y - 0.93 * span, 0.77 * span),
        (x, y, 0.044 * span),
    )
    shot("plan", (x, y, 1.6 * span), (x, y, 0), max(width * 1.02, depth * 1.66))
    if game:
        for j, place in enumerate(game["places"]):
            eye = Vector(place["pointM"])
            aim = Vector(place["lookAtM"])
            eye.z += 1.75
            aim.z += 2.5
            shot(f"street{j + 1}", tuple(eye), tuple(aim))
            if j == 0 or j == 1:
                point = Vector(place["pointM"])
                shot(
                    f"district{j + 1}",
                    tuple(point + Vector((45, -72, 42))),
                    tuple(point + Vector((0, 0, 6))),
                )
    else:
        shot("district1", (x + 95, y - 154, 88), (x, y, 10))
    (dest / "views.json").write_text(
        json.dumps(
            dict(
                version="GameViews-1",
                source="WIR-C2",
                sourceHash=doc["contentHash"],
                units=doc["units"],
                axes=doc["axes"],
                time=time,
                views=views,
                limits="Blender concept views. Lighting is illustrative. No geometry edits, no dynamic simulation.",
            ),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    render(Path(args[0]).resolve(), Path(args[1]).resolve())
