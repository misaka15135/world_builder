"""WoodGrain-1. Deterministic wood albedo for static WIR-C2 floors, local ENU m."""

from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image

from wb.common import digest
from wb.geometry import Asset
from wb.parametric.kit import surface
from wb.project import Texture
from wb.scene import table

from .fixtures import Assembly

WOODS = {"ash", "birch", "maple", "oak", "walnut", "burr", "ebony", "mahogany", "cedar"}
VERSION = "WoodGrain-1"
LENGTH = 2.75
WIDTH = 1.8


def boards(color):
    wood = color.removeprefix("light_").removeprefix("dark_")
    return "boards_" + color if wood in WOODS else color


class Parquet(Assembly):
    def pack(self, tag, namespace="compose"):
        raw, slots = super().pack(tag, namespace)
        uv = np.asarray(raw.mesh["positions"]).reshape(-1, 3)[:, :2] / [LENGTH, WIDTH]
        mesh = dict(raw.mesh, uv0=uv.round(6).ravel().tolist())
        return Asset(mesh, raw.tool, raw.parameters, raw.version), slots


@lru_cache(maxsize=1)
def grain_image():
    """Periodic fibres in sRGB, modulated by the WIR material's linear color."""
    n = 512
    y, x = np.mgrid[:n, :n] * (2 * np.pi / n)
    rng = np.random.default_rng(418)
    wiggle = np.sin(x + 4 * y) + 0.58 * np.sin(3 * x - 7 * y) + 0.22 * np.sin(8 * x + y)
    stream = 79 * y + 1.3 * wiggle + 0.37 * np.sin(x - 17 * y)
    density = (0.5 + 0.5 * np.sin(stream)) ** 4
    flecks = rng.normal(0, 2.1, (n, n))
    fibres = rng.normal(0, 4.8, (n, 1))
    v = np.clip(
        246 + fibres + flecks + 2.5 * np.sin(y * 17 + x) - 11 * density, 212, 255
    )
    buf = BytesIO()
    Image.fromarray(v.astype(np.uint8)).convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def bind(value):
    """Attach one shared image to all board finishes. Plain colors remain independent."""
    for material in value.data["materials"]:
        if not material["id"].startswith("boards_") or "baseColorTextureId" in material:
            continue
        payload = grain_image()
        key = digest(payload)
        value.assets[key] = Texture(
            payload,
            dict(
                id=key,
                path="assets/" + key + ".png",
                bytes=len(payload),
                mediaType="image/png",
                version=VERSION,
                units="px",
                axes="UV0",
                conversion="identity",
                source=dict(
                    tool="compose.wood_grain",
                    version=VERSION,
                    repeatM=[LENGTH, WIDTH],
                    limits="静态底色，未模拟浮雕与各向异性反射",
                ),
            ),
        )
        material["baseColorTextureId"] = key
    return value


def set_board(data, obj, mesh, keys, color):
    """Finish only the independent flooring slot, keeping its UVs and subfloor."""
    if obj["kind"] != "floor" or "uv0" not in mesh:
        return False
    slot_ids = {p["slot"] for p in mesh["parts"] if str(p["first"]) in keys}
    if not slot_ids or any(
        p["name"] != "木地板" or str(p["first"]) not in keys
        for p in mesh["parts"]
        if p["slot"] in slot_ids
    ):
        return False
    key = boards(color)
    for slot in slot_ids:
        obj["materialSlots"][slot] = key
    if key not in table(data["materials"]):
        data["materials"].append(surface(key))
    return True
