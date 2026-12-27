"""LightViews-1. Trusted, offline Blender entry point. ENU metres."""

import json
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector


def render():
    job = json.loads(Path("job.json").read_text(encoding="utf8"))
    p = job["settings"]
    p["blender"] = bpy.app.version_string
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = p["samples"]
    scene.cycles.max_bounces = p["bounces"]
    scene.cycles.use_denoising = True
    scene.render.resolution_x = p["widthPx"]
    scene.render.resolution_y = round(p["widthPx"] * 0.6)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = p["viewTransform"]
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*p["skyLinear"], 1)
    background.inputs["Strength"].default_value = p["skyStrength"]

    def add(name, data):
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        return obj

    sun = add("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.rotation_euler = (-Vector(p["sunVector"])).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = p["sunStrength"]
    sun.data.angle = radians(3)
    mats = {}
    for m in job["materials"]:
        material = mats[m["id"]] = bpy.data.materials.new(m["id"])
        material.use_nodes = True
        inputs = material.node_tree.nodes.get("Principled BSDF").inputs
        inputs["Base Color"].default_value = m["baseColor"]
        # Cycles reads opacity from its own socket, independently of colour.
        if m.get("alphaMode") != "OPAQUE":
            inputs["Alpha"].default_value = m["baseColor"][3]
        inputs["Metallic"].default_value = m["metallic"]
        inputs["Roughness"].default_value = m["roughness"]
        if m.get("emissive"):
            inputs["Emission Color"].default_value = (*m["emissive"], 1)
            inputs["Emission Strength"].default_value = 1
    objects = {}
    for item in job["objects"]:
        mesh = bpy.data.meshes.new(item["id"])
        mesh.from_pydata(item["xyz"], [], item["faces"])
        slots = {}
        for first, count, mat in item["parts"]:
            if mat not in slots:
                slots[mat] = len(slots)
                mesh.materials.append(mats[mat])
            for i in range(first, first + count):
                mesh.polygons[i].material_index = slots[mat]
        mesh.update()
        objects[item["id"]] = add(item["id"], mesh)
    scene.camera = cam = add("Camera", bpy.data.cameras.new("Camera"))
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 0.17
    cam.data.clip_end = 2000
    for v in p["views"]:
        for name, o in objects.items():
            o.hide_render = bool(v["only"] and name != v["only"])
        cam.location = Vector(v["eyeM"])
        cam.rotation_euler = (
            (Vector(v["aimM"]) - cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        cam.data.angle = radians(v["hfovDeg"])
        scene.view_settings.exposure = v["exposureEV"]
        scene.render.filepath = str(Path(v["name"] + ".png").resolve())
        bpy.ops.render.render(write_still=True)
    Path("views.json").write_text(
        json.dumps(p, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    render()
