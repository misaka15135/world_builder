"""AssetProfile-1. Physical geometry families and bound texture facts, metres ENU."""

from hashlib import sha256

import numpy as np

VERSION = "AssetProfile-1"
MAPS = (
    "baseColorTexture",
    "metallicRoughnessTexture",
    "normalTexture",
    "occlusionTexture",
    "emissiveTexture",
)
GRADES = {
    "A": "每个使用槽的基础色、金属粗糙度和法线图短边均至少 1024 px",
    "B": "每个使用槽的基础色图短边均至少 512 px，未达到 A",
    "C": "通过源网格校验，未达到 A/B 的贴图覆盖",
}
MAP_ALIASES = {
    **{key.casefold(): key for key in MAPS},
    "basecolor": "baseColorTexture",
    "albedo": "baseColorTexture",
    "diffuse": "baseColorTexture",
    "normal": "normalTexture",
    "metallic": "metallicRoughnessTexture",
    "roughness": "metallicRoughnessTexture",
    "metallicroughness": "metallicRoughnessTexture",
    "occlusion": "occlusionTexture",
    "ao": "occlusionTexture",
    "emissive": "emissiveTexture",
}


def geometry_hash(model):
    """Unordered triangle soup relative to the minimum corner on a 1 µm grid.

    Ignore primitive splits, UV seams, winding, materials, pivot and vertex order.
    Keep duplicate triangle counts, scale, orientation and triangulation.
    """
    records = np.empty(model.count, dtype="V72")
    origin = np.asarray(model.facts["minM"])
    cursor = 0
    for xyz, indices, *_ in model.parts:
        for start in range(0, len(indices), 32768):
            faces = indices[start : start + 32768]
            points = np.rint((xyz[faces] - origin) * 1e6).astype("<i8")
            order = np.lexsort((points[:, :, 2], points[:, :, 1], points[:, :, 0]))
            data = np.take_along_axis(points, order[:, :, None], axis=1)
            records[cursor : cursor + len(faces)] = (
                np.ascontiguousarray(data).reshape(-1, 9).view("V72").ravel()
            )
            cursor += len(faces)
    records.sort()
    return sha256(records).hexdigest()


def profile(model):
    return dict(
        profileVersion=VERSION,
        geometrySHA256=geometry_hash(model),
        quality=texture_quality(model),
    )


def texture_quality(model):
    """Coverage of the drawn primitives only, including a scoped node branch."""
    slots = sorted({part[-1] for part in model.parts})
    sizes = model.facts["imageSizesPx"]
    used = {}
    for slot in slots:
        binding = model.facts["materials"][slot]["maps"]
        used[slot] = {
            name: min(sizes[model.textures[index]["source"]])
            for name, index in binding.items()
        }
    coverage = {k: min(m.get(k, 0) for m in used.values()) for k in MAPS}
    grade = "C"
    if min(coverage[k] for k in MAPS[:3]) >= 1024:
        grade = "A"
    elif coverage["baseColorTexture"] >= 512:
        grade = "B"
    return dict(
        grade=grade,
        usedSlots=slots,
        maps=sorted(set().union(*used.values())),
        allSlotsMinPx={k: v for k, v in coverage.items() if v},
    )
