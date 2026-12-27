"""ExternalMesh-1: fixed glTF triangles for WIR-C2. ENU, metres, radians."""

from copy import deepcopy

import numpy as np

from .common import AXES, UNITS, Invalid, digest, require
from .geometry import Asset, validate_mesh
from .project import Texture
from .scene import solids

VERSION = "ExternalMesh-1"
TOOL = "external.gltf"
CONVERSION = "glTF 2.0 RH Y-up m to ENU m (x,-z,y); node transforms baked"


class ExternalAsset(Asset):
    """Restore this subtype on ProjectFile.read to retain the source licence."""

    def record(self):
        return dict(super().record(), license="CC0-1.0", conversion=CONVERSION)


def restore_asset(mesh, record):
    source = record["source"]
    require(
        source["tool"] == TOOL
        and source["version"] == VERSION
        and source["parameters"]["license"] == "CC0-1.0"
        and source["parameters"]["assetRef"] == mesh["externalRef"],
        "外部资产来源不符",
    )
    asset = ExternalAsset(mesh, **source)
    require(asset.record() == record, "外部网格清单不符")
    return asset


def texture_ids(material):
    return {v["id"] for v in material.get("externalPbr", {}).get("maps", {}).values()}


def _texture(model, info, channel, source):
    tex = model.textures[info["index"]]
    image = model.doc["images"][tex["source"]]
    path = (model.base / image["uri"]).as_posix()
    payload = model.files[path]
    key = digest(payload)
    png = path.lower().endswith(".png")
    texture = Texture(
        payload,
        dict(
            id=key,
            path="assets/" + key + (".png" if png else ".jpg"),
            bytes=len(payload),
            mediaType="image/png" if png else "image/jpeg",
            version="ExternalImage-1",
            source=source,
            license="CC0-1.0",
            conversion="identity",
            units="px",
            axes="UV0",
        ),
    )
    sampler = model.doc["samplers"][tex["sampler"]] if "sampler" in tex else {}
    require(
        all(sampler.get(k, 10497) in (10497, 33071, 33648) for k in ("wrapS", "wrapT"))
        and sampler.get("magFilter", 9729) in (9728, 9729)
        and sampler.get("minFilter", 9987) in (9728, 9729, 9984, 9985, 9986, 9987),
        "无效采样器",
    )
    binding = dict(
        id=key,
        texCoord=0,
        colorSpace="sRGB"
        if channel in ("baseColorTexture", "emissiveTexture")
        else "linear",
        sampler={
            k: sampler[k]
            for k in ("wrapS", "wrapT", "magFilter", "minFilter")
            if k in sampler
        },
    )
    for key in ("scale", "strength"):
        if key in info:
            require(
                type(info[key]) in (int, float) and abs(info[key]) <= 1e4,
                "贴图倍率无效",
            )
            binding[key] = info[key]
    return binding, texture


def _materials(model, source, prefix):
    materials = []
    images = {}
    for slot, facts in enumerate(model.facts["materials"]):
        raw = model.doc["materials"][slot]
        maps = {}
        for channel in facts["maps"]:
            owner = (
                raw["pbrMetallicRoughness"]
                if channel in ("baseColorTexture", "metallicRoughnessTexture")
                else raw
            )
            entry, texture = _texture(model, owner[channel], channel, source)
            maps[channel] = entry
            images[entry["id"]] = texture
        cutoff = raw.get("alphaCutoff", 0.5)
        require(
            type(cutoff) in (int, float)
            and 0 <= cutoff <= 1
            and type(raw.get("doubleSided", False)) is bool,
            "透明度或双面声明无效",
        )
        pbr = dict(
            version="ExternalPbr-1",
            maps=maps,
            extensions=deepcopy(facts["extensions"]),
            alphaMode=facts["alphaMode"],
            alphaCutoff=cutoff,
            doubleSided=raw.get("doubleSided", False),
        )
        mat = dict(
            id=f"{prefix}_{slot}",
            baseColor=facts["baseColorFactor"],
            metallic=facts["metallicFactor"],
            roughness=facts["roughnessFactor"],
            emissive=raw.get("emissiveFactor", [0] * 3),
            externalPbr=pbr,
        )
        if "baseColorTexture" in maps:
            mat["baseColorTextureId"] = maps["baseColorTexture"]["id"]
        materials.append(mat)
    return materials, images


def convert(catalog, instance, version):
    """Return a fixed mesh, textures, independent slot bindings and provenance."""
    row, meta, model = catalog.resolve(instance, version)
    require(row["version"] == version, "必须显式指定实例版本")
    source = dict(
        origin="external",
        license=meta["license"],
        source=meta["source"],
        author=meta["author"],
        assetId=meta["id"],
        assetRef=row["ref"],
        modelSHA256=next(
            f["sha256"] for f in meta["files"] if f["path"] == meta["model"]
        ),
        units="m",
        up="Y",
        handedness="right",
    )
    materials, images = _materials(model, source, "ext_" + version)
    mesh = dict(
        positions=[], normals=[], indices=[], uv0=[], parts=[], externalRef=row["ref"]
    )
    for n, (pos, faces, normals, uv, slot) in enumerate(model.parts):
        # glTF can carry unused vertices. Only indexed vertices contribute to occupied bounds.
        used, indices = np.unique(faces.ravel(), return_inverse=True)
        points = pos[used]
        normal = normals[used]
        normal = normal / np.linalg.norm(normal, axis=1)[:, None]
        offset = len(mesh["positions"]) // 3
        mesh["parts"].append(
            dict(
                name="primitive" + str(n),
                slot=slot,
                first=len(mesh["indices"]),
                count=faces.size,
            )
        )
        mesh["positions"].extend(points.ravel().tolist())
        mesh["normals"].extend(normal.ravel().tolist())
        mesh["uv0"].extend(
            uv[used].ravel().tolist() if uv is not None else [0.0] * (len(used) * 2)
        )
        mesh["indices"].extend((indices + offset).tolist())
    xyz = validate_mesh(mesh, len(materials))
    try:
        solids(mesh, xyz)
    except Invalid:
        mesh["thin"] = True
    asset = ExternalAsset(mesh, TOOL, source, VERSION)
    binding = dict(
        version=VERSION,
        origin="external",
        license=meta["license"],
        revision=row,
        sourceRef=row["ref"],
        sourceId=meta["id"],
        units=UNITS,
        axes=AXES,
        meshId=asset.id,
        textureIds=sorted(images),
        scaleCheck=model.scale_check,
    )
    return asset, images, materials, binding
