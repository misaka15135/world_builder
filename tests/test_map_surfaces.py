"""SurfaceMap-1. Static RGB albedo, UV0 per local metre."""

from io import BytesIO

import numpy as np
from PIL import Image

from wb.composition import surfaces
from wb.parametric.kit import Mesh, World


def swatches(materials, *, game=True, snow=False):
    world = World("Finish checks", [32, 12, 5], "Static samples")
    world.namespace = "game" if game else "compose"
    m = Mesh()
    for i, k in enumerate(materials):
        m.box(k, (i, 0, 0.5), (0.875, 1, 1))
    world.define("shape_palette", m)
    world.put("shape_palette", [2, 2, 0], "world")
    value = world.scene()
    value.data["settings"].update(
        generator="GameMap-1" if game else "Compose-1",
        parametric=dict(
            art=dict(ground="snow" if snow else "sward"), plan=dict(publicSpace=True)
        ),
    )
    return value


def textures(value):
    return {
        m["id"]: value.assets[m["baseColorTextureId"]]
        for m in value.data["materials"]
        if "baseColorTextureId" in m
    }


def test_street_surfaces_are_metric_and_lightweight():
    palette = dict(
        paving="pavers",
        mist="concrete",
        asphalt="aggregate",
        limestone="ashlar",
        snow="frost",
        sand="gravel",
        turf="meadow",
        oak="boarding",
        steel="coating",
        stone="render",
    )
    value = swatches(palette)
    surfaces.bind(value)
    maps = textures(value)
    assert set(maps) == set(palette)
    assert len({t.record()["id"] for t in maps.values()}) == len(maps)
    assert sum(len(t.data) for t in maps.values()) < 625_000
    for key, image in maps.items():
        assert image.record()["source"]["repeatM"] == [1, 1]
        assert image.record()["source"]["tool"] == "game." + palette[key] + "_albedo"
        with Image.open(BytesIO(image.data)) as decoded:
            assert decoded.mode == "RGB"
            pixels = np.asarray(decoded, dtype=float)[:, :, 0]
        assert 200 < pixels.mean() < 249
        assert pixels.std() > 7
        # Tile boundaries must be comparable to internal texture variation.
        for axis in (pixels, pixels.T):
            boundary = np.abs(axis[0] - axis[-1]).mean()
            assert boundary < np.abs(np.diff(axis, axis=0)).mean() * 2 + 4


def test_weathered_materials_share_maps_and_preserve_edits():
    value = swatches(
        ["steel", "teal", "mist", "snow", "oak", "walnut", "glass"], snow=True
    )
    surfaces.bind(value, previous={"materials": [{"id": "oak"}]})
    maps = textures(value)
    assert "oak" not in maps and "glass" not in maps
    assert maps["steel"] is maps["teal"]
    assert maps["mist"] is maps["snow"]
    previous = value.data["materials"][:]
    value.data["settings"]["parametric"]["art"]["ground"] = "grass"
    surfaces.bind(value, previous={"materials": previous})
    assert textures(value) == maps


def test_regular_composition_keeps_existing_maps():
    value = swatches(["steel", "oak", "stone", "paving"], game=False)
    surfaces.bind(value)
    maps = textures(value)
    assert set(maps) == {"oak", "stone", "paving"}
    assert maps["oak"].data == surfaces.pattern("wood")
    assert maps["paving"].data == maps["stone"].data == surfaces.pattern("granite")


def test_new_materials_keep_existing_texture_objects_and_skip_external_users():
    value = swatches(["steel", "silver", "oak"])
    rows = {m["id"]: m for m in value.data["materials"]}
    rows["oak"]["externalPbr"] = {}
    surfaces.bind(value, previous={"materials": [rows["silver"]]})
    first = textures(value)["steel"]
    assert set(textures(value)) == {"steel"}
    surfaces.bind(value)
    assert textures(value)["silver"] is first
    for field in ("externalRef", "uv0"):
        other = swatches(["steel", "oak"])
        ref = next(o["assetRef"] for o in other.data["objects"] if o.get("assetRef"))
        mesh = other.assets[ref].mesh
        if field == "uv0":
            del mesh["uv0"]
        else:
            mesh["externalRef"] = "unmodified"
        surfaces.bind(other)
        assert not textures(other)
