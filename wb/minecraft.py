"""Minecraft Java Sponge v3 (.schem) exporter with clearance check & loss reverse-map."""

import gzip
import io
import math
import struct
from pathlib import Path

import numpy as np

from .common import digest, require
from .export import write_verified
from .project import identity
from .scene import points, table, world

SCOPE = (
    "Minecraft Java Sponge v3 (.schem)，默认 1 m = 1 方块，"
    "含材质调色板映射、方块化净空检测与 WIR objectId 反查损失报告。"
)

DATA_VERSION_1_21 = 3953
MAX_GRID_VOXELS = 4_000_000

# NBT tag constants
TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11


def _nbt_string(buf: io.BytesIO, text: str) -> None:
    raw = text.encode("utf-8")
    buf.write(struct.pack(">H", len(raw)))
    buf.write(raw)


def _nbt_write_tag(buf: io.BytesIO, tag_type: int, name: str, value) -> None:
    buf.write(struct.pack(">B", tag_type))
    _nbt_string(buf, name)
    _nbt_write_payload(buf, tag_type, value)


def _nbt_write_payload(buf: io.BytesIO, tag_type: int, value) -> None:
    if tag_type == TAG_BYTE:
        buf.write(struct.pack(">b", int(value)))
    elif tag_type == TAG_SHORT:
        buf.write(struct.pack(">h", int(value)))
    elif tag_type == TAG_INT:
        buf.write(struct.pack(">i", int(value)))
    elif tag_type == TAG_STRING:
        _nbt_string(buf, str(value))
    elif tag_type == TAG_BYTE_ARRAY:
        data = bytes(value)
        buf.write(struct.pack(">i", len(data)))
        buf.write(data)
    elif tag_type == TAG_INT_ARRAY:
        buf.write(struct.pack(">i", len(value)))
        for item in value:
            buf.write(struct.pack(">i", int(item)))
    elif tag_type == TAG_LIST:
        elem_type, items = value
        buf.write(struct.pack(">Bi", elem_type, len(items)))
        for item in items:
            _nbt_write_payload(buf, elem_type, item)
    elif tag_type == TAG_COMPOUND:
        for k, (sub_type, sub_val) in value.items():
            _nbt_write_tag(buf, sub_type, k, sub_val)
        buf.write(struct.pack(">B", TAG_END))
    else:
        raise ValueError(f"Unsupported NBT tag type: {tag_type}")


def _nbt_read_string(buf: io.BytesIO) -> str:
    n = struct.unpack(">H", buf.read(2))[0]
    return buf.read(n).decode("utf-8")


def _nbt_read_payload(buf: io.BytesIO, tag_type: int):
    if tag_type == TAG_BYTE:
        return struct.unpack(">b", buf.read(1))[0]
    if tag_type == TAG_SHORT:
        return struct.unpack(">h", buf.read(2))[0]
    if tag_type == TAG_INT:
        return struct.unpack(">i", buf.read(4))[0]
    if tag_type == TAG_LONG:
        return struct.unpack(">q", buf.read(8))[0]
    if tag_type == TAG_FLOAT:
        return struct.unpack(">f", buf.read(4))[0]
    if tag_type == TAG_DOUBLE:
        return struct.unpack(">d", buf.read(8))[0]
    if tag_type == TAG_BYTE_ARRAY:
        n = struct.unpack(">i", buf.read(4))[0]
        return buf.read(n)
    if tag_type == TAG_STRING:
        return _nbt_read_string(buf)
    if tag_type == TAG_LIST:
        elem_type, n = struct.unpack(">Bi", buf.read(5))
        return [_nbt_read_payload(buf, elem_type) for _ in range(n)]
    if tag_type == TAG_COMPOUND:
        out = {}
        while True:
            t = struct.unpack(">B", buf.read(1))[0]
            if t == TAG_END:
                return out
            name = _nbt_read_string(buf)
            out[name] = _nbt_read_payload(buf, t)
    if tag_type == TAG_INT_ARRAY:
        n = struct.unpack(">i", buf.read(4))[0]
        return list(struct.unpack(f">{n}i", buf.read(4 * n)))
    raise ValueError(f"Unsupported NBT tag type: {tag_type}")


def decode_nbt(raw_gzip: bytes) -> dict:
    data = gzip.decompress(raw_gzip)
    buf = io.BytesIO(data)
    root_type = struct.unpack(">B", buf.read(1))[0]
    require(root_type == TAG_COMPOUND, "NBT 根节点必须是 Compound")
    _nbt_read_string(buf)
    return _nbt_read_payload(buf, TAG_COMPOUND)


def _encode_varints(indices: np.ndarray) -> bytes:
    max_val = int(indices.max()) if indices.size else 0
    if max_val < 128:
        return np.ascontiguousarray(indices, dtype=np.uint8).tobytes()
    out = bytearray()
    for val in indices.flat:
        v = int(val)
        while True:
            byte = v & 0x7F
            v >>= 7
            if v:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                break
    return bytes(out)


def _decode_varints(data: bytes, expected_count: int) -> np.ndarray:
    raw = np.frombuffer(data, dtype=np.uint8)
    if len(raw) == expected_count and (raw < 128).all():
        return raw.astype(np.int32)
    result: list[int] = []
    i = 0
    n = len(data)
    while i < n and len(result) < expected_count:
        value = 0
        shift = 0
        while True:
            require(i < n, "VarInt 截断")
            b = data[i]
            i += 1
            value |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
            require(shift < 35, "VarInt 溢出")
        result.append(value)
    require(len(result) == expected_count and i == n, "方块数据长度与尺寸不匹配")
    return np.asarray(result, dtype=np.int32)


def _choose_block_state(obj: dict, mats: dict) -> str:
    kind = str(obj.get("kind", "")).lower()
    name = str(obj.get("name", "")).lower()
    slots = obj.get("materialSlots") or []
    mat = mats.get(slots[0], {}) if slots else {}
    rgba = mat.get("baseColor", [0.6, 0.6, 0.6, 1.0])
    r, g, b, a = [float(x) for x in rgba[:4]]

    if kind == "item_placeholder" or obj.get("geometry", {}).get("placeholder"):
        return "minecraft:orange_stained_glass"
    if "lamp" in obj.get("id", "").lower() or "灯" in name or mat.get("emissive"):
        return "minecraft:glowstone"
    if "water" in kind or "river" in kind or "水" in name or "河" in name:
        return "minecraft:water"
    if a < 0.75 or "glass" in name or "窗" in name:
        return "minecraft:glass"
    if "tree" in kind or "foliage" in kind or "树" in name or "绿" in name:
        return "minecraft:oak_leaves"
    if "road" in kind or "path" in kind or "道" in name or "路" in name:
        return "minecraft:stone_bricks"
    if kind == "floor" or "地" in name:
        return "minecraft:smooth_stone"
    if kind == "wall" or "墙" in name:
        return "minecraft:quartz_block" if (r + g + b) / 3.0 > 0.72 else "minecraft:stone_bricks"
    if kind == "ceiling" or "roof" in kind or "顶" in name or "屋" in name:
        return "minecraft:deepslate_tiles" if (r + g + b) / 3.0 < 0.45 else "minecraft:bricks"
    if "desk" in kind or "shelf" in kind or "chair" in kind or "桌" in name or "书架" in name or "椅" in name:
        return "minecraft:spruce_planks" if (r + g + b) / 3.0 < 0.45 else "minecraft:oak_planks"
    # Fallback by RGB brightness/hue
    if b > r + 0.15 and b > g + 0.1:
        return "minecraft:blue_concrete"
    if g > r + 0.12 and g > b + 0.12:
        return "minecraft:moss_block"
    if r > 0.65 and g > 0.45 and b < 0.35:
        return "minecraft:gold_block" if mat.get("metallic", 0) > 0.5 else "minecraft:oak_planks"
    if r > 0.65 and g < 0.4 and b < 0.4:
        return "minecraft:bricks"
    avg = (r + g + b) / 3.0
    if avg > 0.78:
        return "minecraft:white_concrete"
    if avg < 0.32:
        return "minecraft:gray_concrete"
    return "minecraft:light_gray_concrete"


def _barycentric_weights(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    us, vs = [], []
    for i in range(n + 1):
        u = i / n
        for j in range(n - i + 1):
            v = j / n
            us.append(u)
            vs.append(v)
    u_arr = np.asarray(us, dtype=np.float64)
    v_arr = np.asarray(vs, dtype=np.float64)
    return u_arr, v_arr, 1.0 - u_arr - v_arr


def _sample_triangles_to_voxels(
    verts: np.ndarray,
    faces: np.ndarray,
    origin: np.ndarray,
    scale: float,
    dims: tuple[int, int, int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized rasterization of world triangles into MC (x, y_up, z_south) voxel indices."""
    w, h, l = dims
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    e1 = np.linalg.norm(v1 - v0, axis=1)
    e2 = np.linalg.norm(v2 - v0, axis=1)
    e3 = np.linalg.norm(v2 - v1, axis=1)
    max_edge = np.maximum(np.maximum(e1, e2), e3)
    step_m = 0.65 / scale

    pts_list = [verts]
    # Bucket large triangles by coarse subdivision level (2, 4, 8, 16) for fast NumPy broadcasting.
    subdiv = np.ceil(max_edge / step_m).astype(np.int32)
    for lo, hi, level in ((2, 3, 2), (4, 6, 4), (7, 12, 8), (13, 10**9, 16)):
        mask = (subdiv >= lo) & (subdiv <= hi)
        if not mask.any():
            continue
        u, v, w_b = _barycentric_weights(level)
        a = v0[mask][:, None, :]
        b = v1[mask][:, None, :]
        c = v2[mask][:, None, :]
        pts = u[None, :, None] * a + v[None, :, None] * b + w_b[None, :, None] * c
        pts_list.append(pts.reshape(-1, 3))

    all_pts = np.vstack(pts_list)
    # WIR (X east, Y north, Z up) -> MC (X east, Y up, Z south = maxY - Y)
    gx = np.floor((all_pts[:, 0] - origin[0]) * scale).astype(np.int32)
    gy = np.floor((all_pts[:, 2] - origin[2]) * scale).astype(np.int32)
    gz = np.floor((origin[1] - all_pts[:, 1]) * scale).astype(np.int32)
    gx = np.clip(gx, 0, w - 1)
    gy = np.clip(gy, 0, h - 1)
    gz = np.clip(gz, 0, l - 1)
    # Deduplicate voxels for this object
    packed = (gy.astype(np.int64) * l + gz.astype(np.int64)) * w + gx.astype(np.int64)
    uniq = np.unique(packed)
    uy = uniq // (l * w)
    rem = uniq % (l * w)
    uz = rem // w
    ux = rem % w
    return ux.astype(np.int32), uy.astype(np.int32), uz.astype(np.int32)


def _extract_clearances(scene: dict) -> list[dict]:
    """Collect declared corridors/aisles/clearances from WIR settings & constraints."""
    boxes: list[dict] = []
    settings = scene.get("settings", {})
    size = settings.get("sizeM")
    aisle = settings.get("aisle") or settings.get("aisleM")
    if isinstance(size, (list, tuple)) and len(size) == 3 and isinstance(aisle, (list, tuple)) and len(aisle) == 3:
        w = float(size[0])
        aw, ad, ah = map(float, aisle)
        if aw > 0 and ad > 0 and ah > 0:
            boxes.append(
                {
                    "id": "south_door_aisle",
                    "minM": [w / 2.0 - aw / 2.0, 0.0, 0.0],
                    "maxM": [w / 2.0 + aw / 2.0, ad, ah],
                }
            )
    for c in scene.get("constraints", []):
        if c.get("kind") in ("clearance", "corridor", "aisle") and "boxM" in c:
            lo, hi = c["boxM"]
            boxes.append({"id": str(c.get("id", "clearance")), "minM": list(lo), "maxM": list(hi)})
        elif c.get("kind") == "clearance" and "minM" in c and "maxM" in c:
            boxes.append({"id": str(c.get("id", "clearance")), "minM": list(c["minM"]), "maxM": list(c["maxM"])})
    return boxes


def voxelize(value, *, blocks_per_meter: float = 1.0) -> dict:
    """Voxelize a WIR-C2 Scene into a Sponge v3 grid + reverse-mapping & clearance report."""
    scene = value.data
    objs = table(scene["objects"])
    mats = table(scene["materials"])
    transforms = world(scene)

    world_meshes: list[tuple[dict, np.ndarray, np.ndarray]] = []
    min_pt = np.array([np.inf, np.inf, np.inf], dtype=np.float64)
    max_pt = np.array([-np.inf, -np.inf, -np.inf], dtype=np.float64)

    for oid in sorted(objs):
        obj = objs[oid]
        ref = obj.get("assetRef")
        if not ref:
            continue
        mesh = value.assets[ref].mesh
        xyz = points(transforms[oid], np.reshape(mesh["positions"], (-1, 3)))
        faces = np.reshape(mesh["indices"], (-1, 3))
        world_meshes.append((obj, xyz, faces))
        min_pt = np.minimum(min_pt, xyz.min(axis=0))
        max_pt = np.maximum(max_pt, xyz.max(axis=0))

    require(len(world_meshes) > 0, "场景没有可体素化的几何网格")

    span = np.maximum(max_pt - min_pt, 1e-3)
    scale = float(blocks_per_meter)
    w = max(1, int(math.ceil(span[0] * scale)))
    l = max(1, int(math.ceil(span[1] * scale)))
    h = max(1, int(math.ceil(span[2] * scale)))
    # Auto-clamp scale for huge urban scenes so memory stays bounded.
    effective_scale = scale
    if w * h * l > MAX_GRID_VOXELS:
        factor = (MAX_GRID_VOXELS / float(w * h * l)) ** (1.0 / 3.0)
        effective_scale = max(0.05, round(scale * factor, 4))
        w = max(1, int(math.ceil(span[0] * effective_scale)))
        l = max(1, int(math.ceil(span[1] * effective_scale)))
        h = max(1, int(math.ceil(span[2] * effective_scale)))

    # Origin for MC mapping: X_min, Y_max (so Z_mc = (Y_max - Y_wir) * scale >= 0), Z_min
    origin = np.array([min_pt[0], max_pt[1], min_pt[2]], dtype=np.float64)

    palette = {"minecraft:air": 0}
    grid = np.zeros((h, l, w), dtype=np.int32)
    owner_grid = np.full((h, l, w), -1, dtype=np.int32)

    object_map: list[dict] = []
    losses: list[dict] = []
    owner_ids: list[str] = []

    for obj_idx, (obj, xyz, faces) in enumerate(world_meshes):
        oid = obj["id"]
        owner_ids.append(oid)
        block_state = _choose_block_state(obj, mats)
        if block_state not in palette:
            palette[block_state] = len(palette)
        pid = palette[block_state]

        ux, uy, uz = _sample_triangles_to_voxels(xyz, faces, origin, effective_scale, (w, h, l))
        grid[uy, uz, ux] = pid
        owner_grid[uy, uz, ux] = obj_idx

        obj_lo = xyz.min(axis=0)
        obj_hi = xyz.max(axis=0)
        obj_span = obj_hi - obj_lo
        block_lo = [int(ux.min()), int(uy.min()), int(uz.min())]
        block_hi = [int(ux.max()), int(uy.max()), int(uz.max())]

        loss_codes = []
        voxel_m = 1.0 / effective_scale
        if any(s < voxel_m * 0.8 for s in obj_span):
            loss_codes.append("SUB_VOXEL_THIN")
        if obj.get("geometry", {}).get("type") == "recipe" or "ring" in oid.lower() or "lamp" in oid.lower():
            loss_codes.append("CURVE_VOXEL_APPROXIMATION")
        if effective_scale < scale - 1e-6:
            loss_codes.append("SCALE_DOWNSCALED_FOR_VOLUME_LIMIT")

        entry = {
            "objectId": oid,
            "name": obj["name"],
            "kind": obj["kind"],
            "blockState": block_state,
            "voxelCount": int(len(ux)),
            "wirBoundsM": [[round(float(v), 4) for v in obj_lo], [round(float(v), 4) for v in obj_hi]],
            "blockBounds": [block_lo, block_hi],
            "lossCodes": loss_codes,
        }
        object_map.append(entry)
        if loss_codes:
            losses.append(
                {
                    "objectId": oid,
                    "name": obj["name"],
                    "codes": loss_codes,
                    "blockState": block_state,
                    "detail": f"体素化分辨率 {voxel_m:.2f}m，已近似映射为 {block_state}",
                }
            )

    # Check declared corridors/clearances against voxelized blocks (exclude floor/wall/ceiling shells)
    clearance_violations: list[dict] = []
    clearances = _extract_clearances(scene)
    for clr in clearances:
        clo = np.array(clr["minM"], dtype=np.float64)
        chi = np.array(clr["maxM"], dtype=np.float64)
        x0 = max(0, int(math.floor((clo[0] - origin[0]) * effective_scale)))
        x1 = min(w - 1, int(math.floor((chi[0] - origin[0]) * effective_scale - 1e-6)))
        y0 = max(0, int(math.floor((clo[2] - origin[2]) * effective_scale)))
        y1 = min(h - 1, int(math.floor((chi[2] - origin[2]) * effective_scale - 1e-6)))
        z0 = max(0, int(math.floor((origin[1] - chi[1]) * effective_scale)))
        z1 = min(l - 1, int(math.floor((origin[1] - clo[1]) * effective_scale - 1e-6)))
        if x0 > x1 or y0 > y1 or z0 > z1:
            continue
        sub = owner_grid[y0 : y1 + 1, z0 : z1 + 1, x0 : x1 + 1]
        hit_indices = np.unique(sub[sub >= 0])
        for idx in hit_indices:
            oid = owner_ids[int(idx)]
            obj = objs[oid]
            if obj["kind"] in ("floor", "wall", "ceiling"):
                continue
            coords = np.argwhere(sub == idx)
            sample_blocks = [[int(x0 + c[2]), int(y0 + c[0]), int(z0 + c[1])] for c in coords[:6]]
            clearance_violations.append(
                {
                    "clearanceId": clr["id"],
                    "objectId": oid,
                    "name": obj["name"],
                    "intrudingVoxels": int(len(coords)),
                    "sampleBlockCoords": sample_blocks,
                    "detail": f"方块化后对象 {oid} ({obj['name']}) 侵入净空通道 {clr['id']} 共 {len(coords)} 格",
                }
            )

    return {
        "dims": (w, h, l),
        "originWirM": [round(float(v), 4) for v in origin],
        "requestedScale": scale,
        "effectiveScale": effective_scale,
        "palette": palette,
        "grid": grid,
        "nonAirVoxels": int(np.count_nonzero(grid)),
        "objectMap": object_map,
        "losses": losses,
        "clearancesChecked": len(clearances),
        "clearanceViolations": clearance_violations,
    }


def encode_schematic(header: dict, vox: dict) -> bytes:
    w, h, l = vox["dims"]
    src = identity(header)
    palette_compound = {k: (TAG_INT, int(v)) for k, v in vox["palette"].items()}
    data_bytes = _encode_varints(vox["grid"])

    schematic = {
        "Version": (TAG_INT, 3),
        "DataVersion": (TAG_INT, DATA_VERSION_1_21),
        "Width": (TAG_SHORT, w),
        "Height": (TAG_SHORT, h),
        "Length": (TAG_SHORT, l),
        "Offset": (TAG_INT_ARRAY, [0, 0, 0]),
        "Metadata": (
            TAG_COMPOUND,
            {
                "Name": (TAG_STRING, str(header.get("scene", {}).get("name", "WorldBuilder"))),
                "Author": (TAG_STRING, "World Builder C2.122"),
                "SourceProjectId": (TAG_STRING, str(src["projectId"])),
                "SourceRevision": (TAG_INT, int(src["revision"])),
                "SourceHash": (TAG_STRING, str(src["contentHash"])),
                "ScaleBlocksPerMeter": (TAG_STRING, f"{vox['effectiveScale']:.4g}"),
            },
        ),
        "Blocks": (
            TAG_COMPOUND,
            {
                "Palette": (TAG_COMPOUND, palette_compound),
                "Data": (TAG_BYTE_ARRAY, data_bytes),
                "BlockEntities": (TAG_LIST, (TAG_COMPOUND, [])),
            },
        ),
    }
    buf = io.BytesIO()
    _nbt_write_tag(buf, TAG_COMPOUND, "", {"Schematic": (TAG_COMPOUND, schematic)})
    return gzip.compress(buf.getvalue(), mtime=0)


def encode(header, value):
    vox = voxelize(value)
    return encode_schematic(header, vox)


def verify(path, header, value):
    raw = Path(path).read_bytes()
    root = decode_nbt(raw)
    require("Schematic" in root, "缺少 Sponge v3 Schematic 根节点")
    schem = root["Schematic"]
    require(schem.get("Version") == 3, "Schematic 版本不是 Sponge v3")
    w, h, l = int(schem["Width"]), int(schem["Height"]), int(schem["Length"])
    require(w > 0 and h > 0 and l > 0, "Schematic 尺寸无效")
    meta = schem.get("Metadata", {})
    src = identity(header)
    require(
        meta.get("SourceHash") == src["contentHash"]
        and int(meta.get("SourceRevision", -1)) == int(src["revision"]),
        "Schematic 源版本不符",
    )
    blocks = schem.get("Blocks", {})
    palette = blocks.get("Palette", {})
    require("minecraft:air" in palette and palette["minecraft:air"] == 0, "调色板缺少 air=0")
    decoded = _decode_varints(blocks.get("Data", b""), w * h * l)
    max_pid = max(palette.values())
    require(bool((decoded >= 0).all() and (decoded <= max_pid).all()), "方块索引越界")

    vox = voxelize(value)
    non_air = int(np.count_nonzero(decoded))
    require(non_air == vox["nonAirVoxels"], "读回非空气方块数与源体素化结果不符")

    return {
        "format": "SpongeSchematic-v3",
        "minecraftDataVersion": int(schem["DataVersion"]),
        "dimensionsBlocks": [w, h, l],
        "effectiveScaleBlocksPerM": vox["effectiveScale"],
        "paletteSize": len(palette),
        "nonAirVoxels": non_air,
        "mappedObjects": len(vox["objectMap"]),
        "clearancesChecked": vox["clearancesChecked"],
        "clearanceViolations": vox["clearanceViolations"],
        "differences": vox["losses"],
        "objectMap": vox["objectMap"],
        "importHint": "使用 WorldEdit (//schem load <file> -> //paste) 或 Axiom 导入 Minecraft Java 1.21+。",
        "sha256": digest(raw),
        "verified": True,
    }


class MinecraftExporter:
    suffix = ".schem"

    def write(self, project, path, expected=None):
        return write_verified(
            project, path, expected, self.suffix, SCOPE, encode, verify
        )
