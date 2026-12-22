"""Blender 4.5 Cycles inspection of exported GLB. Presentation lighting is separate."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
folder = Path(args[0]).resolve()
town = folder.name in ("Porto", "outside")
castle = (folder / "report-1.json").exists()
revision = 2 if castle and (folder / "castle-2.glb").exists() else 1
source = folder / (f"castle-{revision}.glb" if castle else folder.name + ".glb")
report = json.loads(
    (folder / (f"report-{revision}.json" if castle else "report.json")).read_bytes()
)
quality = args[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
assert "FINISHED" in bpy.ops.import_scene.gltf(
    filepath=str(source), merge_vertices=False
)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for mode in ["OPTIX", "CUDA"]:
    try:
        prefs.compute_device_type = mode
        prefs.refresh_devices()
        if any(d.type == mode for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == mode
            scene.cycles.device = "GPU"
            print("Using", mode)
            break
    except TypeError:
        pass
scene.cycles.samples = 8 if quality == "test" else 64
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 4
scene.cycles.sample_clamp_indirect = 4
scene.cycles.adaptive_threshold = 0.03
scene.render.resolution_percentage = 100
scene.render.resolution_x = 1000 if quality == "test" else 2048
scene.render.resolution_y = 625 if quality == "test" else 1280
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.2 if town else -0.38
scene.world = bpy.data.worlds.new("Daylight")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.58, 0.78, 1, 1)
bg.inputs[1].default_value = 0.6 if town else 0.9


def orient(o, v):
    o.rotation_euler = Vector(v).to_track_quat("-Z", "Y").to_euler()


def light(loc, power, color, kind="AREA", size=1, direction=(0, 0, -1)):
    d = bpy.data.lights.new("Light", kind)
    o = bpy.data.objects.new("Light", d)
    scene.collection.objects.link(o)
    o.location = loc
    d.energy = power
    d.color = color
    if kind == "AREA":
        d.shape = "DISK"
        d.size = size
    if kind == "POINT":
        d.shadow_soft_size = size
    if kind == "SUN":
        d.angle = size
    orient(o, direction)
    return o


if castle:
    scene.view_settings.exposure = -0.05
    light((0, 0, 100), 4.2, (1, 0.80, 0.55), "SUN", 0.09, (0.46, 0.79, -0.8))
    views = {
        "court": ((78, -71, 59), (38, 35, 4), 39),
        "gate": ((56, 24, 9.5), (38, 55, 7.5), 36),
        "cutaway": ((42, 14, 14), (38, 55, 7.2), 44),
        "library": ((40, 49, 5.65), (32, 56.2, 5.15), 22),
        "hall": ((38, 49.2, 1.74), (37, 60, 1.51), 17),
        "stairs": ((40, 49.2, 1.77), (46, 56, 2.42), 23),
    }
elif report["version"] == "Compose-1":
    w, d, h = report["sizeM"]
    if town:
        light((0, 0, 100), 4.8, (1, 0.84, 0.64), "SUN", 0.09, (0.69, 0.58, -0.88))
        scene.view_settings.exposure = -0.1
        views = {
            "overview": ((103, -73, 70), (50, 38, 2), 36),
            "field": ((87, 7, 12), (56, 52, 4), 34),
            "station": ((60, 52, 6.5), (49, 68, 3.2), 42),
            "array": ((74, 21, 5), (62, 12, 1.2), 42),
        }
    else:
        light((12, -5, 9), 3, (1, 0.82, 0.59), "SUN", 0.14, (-0.27, 1, -0.48))
        light((w / 2, -2, 6), 1100, (0.89, 0.94, 1), size=12, direction=(0, 1, -0.28))
        for a in [0.24, 0.76]:
            for b in [0.2, 0.5, 0.8]:
                light((w * a, d * b, h * 0.72), 450, (1, 0.67, 0.37), "POINT", 0.62)
        light(
            (w / 2, d * 0.63, h * 0.75),
            760,
            (1, 0.85, 0.6),
            size=4,
            direction=(0, 1, -0.42),
        )
        views = {
            "overview": ((w * 0.5, 1.0, 2.4), (w * 0.5, d * 0.7, 3.6), 18),
            "engine": ((7.2, 10.5, 1.65), (3.8, 12, 1.24), 32),
            "detail": ((w * 0.33, d * 0.49, 2.1), (w * 0.52, d * 0.87, 2.65), 32),
        }
elif town:
    light((0, 0, 100), 4.1, (1, 0.81, 0.57), "SUN", 0.115, (0.48, 0.64, -0.85))
    mid = report["sizeM"][0] / 2
    zoom = max(1, mid / 160)
    views = {
        "harbor": ((mid + 210 * zoom, 106 - 344 * zoom, 242 * zoom), (mid, 106, 1), 38),
        "canal": ((110, 103, 11), (180, 135, 8), 33),
        "square": ((184, 87, 47), (130, 151, 19), 31),
    }
else:
    light((18, 3, 12), 10, (1, 0.82, 0.60), "SUN", 0.058, (-1, 0.42, -0.55))
    light((7, -1, 5), 720, (1, 0.87, 0.70), size=9, direction=(0, 1, 0))
    for obj in list(scene.objects):
        x, y, z = obj.matrix_world.translation
        if obj.name.startswith("chandelier_"):
            light((x, y, z - 4.11), 112, (1, 0.59, 0.28), "POINT", 0.55)
        if obj.name.startswith("banker_"):
            light((x, y, z + 0.318), 7, (1, 0.78, 0.39), "POINT", 0.09)
    for y in [3.2, 9.2, 15.2]:
        light((10.8, y, 7.8), 280, (1, 0.94, 0.86), size=4, direction=(-1, 0, -0.55))
    views = {
        "hall": ((7, 1.82, 1.47), (7, 14, 3.54), 18),
        "desk": ((5.8, 6.88, 1.37), (3.61, 9.26, 1.27), 37),
    }

for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    if not bs:
        continue
    base = bs.inputs["Base Color"].default_value[:]
    if m.name in ("opal", "green_glass", "sun"):
        bs.inputs["Emission Color"].default_value = (
            (1, 0.66, 0.27, 1) if m.name != "green_glass" else (0.005, 0.14, 0.028, 1)
        )
        bs.inputs["Emission Strength"].default_value = {
            "opal": 4.2,
            "green_glass": 1,
            "sun": 1.3,
        }[m.name]
    if m.name in (
        "walnut",
        "burr",
        "cherry",
        "oak",
        "mahogany",
        "sand",
        "water",
        "stone",
        "road",
        "paving",
        "limestone",
        "rug",
        "teal",
        "wine",
    ):
        water = m.name == "water"
        wood = m.name in ("walnut", "burr", "cherry", "oak", "mahogany")
        coords = tree.nodes.new("ShaderNodeTexCoord")
        mapping = tree.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (
            (1, 6, 1) if water else (1, 5, 2) if wood else (1, 1, 1)
        )
        tree.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.9 if water else 7 if wood else 4
        noise.inputs["Detail"].default_value = 4
        tree.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        for e, fac, pos in zip(ramp.color_ramp.elements, (0.48, 1.4), (0.25, 0.78)):
            e.position = pos
            e.color = (*[x * fac for x in base[:3]], 1)
        tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], bs.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        bump.inputs["Distance"].default_value = 0.11 if water else 0.0025
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs[0], bs.inputs["Normal"])

bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.clip_start = 0.03
cam.data.clip_end = 2000
for name, (eye, target, lens) in views.items():
    if args[2:] and name not in args[2:]:
        continue
    if castle and name == "cutaway":
        import bmesh

        for obj in list(scene.objects):
            if obj.type != "MESH":
                continue
            if not obj.name.startswith(report["target"]):
                obj.hide_render = True
                continue
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            faces = []
            for f in bm.faces:
                center = obj.matrix_world @ f.calc_center_median()
                if center.y < 48.681 or center.z > 14.88:
                    faces.append(f)
            bmesh.ops.delete(bm, geom=faces, context="FACES")
            bm.to_mesh(obj.data)
            bm.free()
        for z in [2.8, 6.52, 10.24, 13.96]:
            light((36, 55, z), 220, (1, 0.7, 0.39), "POINT", 0.7)
            light((44, 55, z), 170, (1, 0.76, 0.52), "POINT", 0.7)
    cam.location = eye
    orient(cam, Vector(target) - Vector(eye))
    cam.data.lens = lens
    cam.data.dof.use_dof = name == "desk"
    cam.data.dof.focus_distance = (Vector((3.97, 8.85, 1.17)) - Vector(eye)).length
    cam.data.dof.aperture_fstop = 2.0
    scene.render.filepath = str(
        folder / (name + ("-test" if quality == "test" else "") + ".png")
    )
    bpy.ops.render.render(write_still=True)
