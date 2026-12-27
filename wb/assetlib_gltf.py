"""Static glTF 2.0 inspection. Measure rendered triangles in metres, ENU."""

from collections import OrderedDict
from copy import deepcopy
from io import BytesIO
from pathlib import PurePosixPath
from threading import Lock

import numpy as np

from .assetlib_source import relative
from .common import Invalid, decode, digest, number, require, vector

TO_ENU = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
TYPES = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_decoded = OrderedDict()
_guard = Lock()


def _dimensions(data, mime):
    # Each reopen verifies every byte. Cache only sizes of previously decoded images.
    key = digest(data), mime
    with _guard:
        if key in _decoded:
            return list(_decoded[key])
    size = pixels(data, mime).size
    with _guard:
        _decoded[key] = size
        if len(_decoded) > 256:
            _decoded.popitem(last=False)
    return list(size)


def item(rows, i):
    require(type(i) is int and 0 <= i < len(rows), "glTF 索引越界")
    return rows[i]


def pixels(data, mime):
    try:
        from PIL import Image
    except ImportError:
        raise Invalid("解码纹理需要 Pillow") from None
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as im:
            require(
                im.get_format_mimetype() == mime
                and max(im.size) <= 8192
                and im.width * im.height <= 16777216
                and getattr(im, "n_frames", 1) == 1,
                "贴图类型、尺寸或帧数无效",
            )
            im.verify()
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as im:
            im.load()
            return im.convert("RGBA")
    except (SyntaxError, Image.DecompressionBombError, OSError, ValueError) as err:
        raise Invalid("贴图解码失败") from err


def _matrix(node):
    if "matrix" in node:
        require(
            vector(node["matrix"], 16)
            and not {"rotation", "scale", "translation"} & node.keys(),
            "节点矩阵错误",
        )
        m = np.array(node["matrix"], dtype=float).reshape(4, 4).T
        require(np.array_equal(m[3], [0, 0, 0, 1]), "节点须为仿射矩阵")
        return m
    t = node.get("translation", [0] * 3)
    s = node.get("scale", [1] * 3)
    q = node.get("rotation", [0, 0, 0, 1])
    require(
        vector(t) and vector(s) and vector(q, 4) and abs(np.linalg.norm(q) - 1) < 1e-5,
        "TRS 错误",
    )
    x, y, z, w = q
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    m = np.eye(4)
    m[:3, :3] = (np.eye(3) + 2 * w * cross + 2 * cross @ cross) * s
    m[:3, 3] = t
    return m


def _static(value):
    if isinstance(value, dict):
        require(
            not {
                "extensions",
                "extensionsUsed",
                "extensionsRequired",
                "animations",
                "skins",
                "skin",
                "targets",
                "weights",
                "sparse",
                "cameras",
                "camera",
            }
            & value.keys(),
            "仅支持无扩展的静态 glTF",
        )
        for child in value.values():
            _static(child)
    elif isinstance(value, list):
        for child in value:
            _static(child)


def _extensions(doc):
    allowed = {
        "KHR_materials_emissive_strength": ("emissiveStrength", 0),
        "KHR_materials_ior": ("ior", 1),
        "KHR_materials_specular": ("specularFactor", 0),
    }
    core = deepcopy(doc)
    used = set(core.pop("extensionsUsed", []))
    require(
        set(core.pop("extensionsRequired", [])) <= used <= allowed.keys(),
        "未知 glTF 扩展",
    )
    for mat in core["materials"]:
        for name, values in mat.pop("extensions", {}).items():
            require(name in used, "未声明的材质扩展")
            key, lower = allowed[name]
            specular = name == "KHR_materials_specular"
            require(
                set(values) <= ({key, "specularColorFactor"} if specular else {key})
                and number(values.get(key, 1), lower, 1 if specular else 1e6)
                and vector(values.get("specularColorFactor", [1] * 3), 3, 0, 1),
                "材质扩展错误",
            )
    _static(core)


def surface(mat, textures):
    pbr = mat.get("pbrMetallicRoughness", {})
    color = pbr.get("baseColorFactor", [1] * 4)
    metallic = pbr.get("metallicFactor", 1)
    roughness = pbr.get("roughnessFactor", 1)
    require(
        vector(color, 4, 0, 1)
        and number(metallic, 0, 1)
        and number(roughness, 0, 1)
        and vector(mat.get("emissiveFactor", [0] * 3), 3, 0, 1)
        and mat.get("alphaMode", "OPAQUE") in ("OPAQUE", "MASK", "BLEND"),
        "材质因子错误",
    )
    maps = {}
    for owner, names in [
        (pbr, ("baseColorTexture", "metallicRoughnessTexture")),
        (mat, ("normalTexture", "occlusionTexture", "emissiveTexture")),
    ]:
        for name in names:
            if name in owner:
                info = owner[name]
                require(info.get("texCoord", 0) == 0, "仅支持 UV0")
                item(textures, info["index"])
                maps[name] = info["index"]
    return dict(
        baseColorFactor=color,
        metallicFactor=metallic,
        roughnessFactor=roughness,
        maps=maps,
        alphaMode=mat.get("alphaMode", "OPAQUE"),
        extensions=mat.get("extensions", {}),
    )


class Model:
    def __init__(self, model, files):
        self.files = files
        self.base = PurePosixPath(model).parent
        self.used = {model}
        doc = self.doc = decode(files[model])
        require(
            doc["asset"]["version"] == "2.0" and len(doc["scenes"]) == 1,
            "需要单场景 glTF 2.0",
        )
        _extensions(doc)
        self.buffers = []
        for row in doc["buffers"]:
            data = self.resource(row, (".bin",))
            require(len(data) == row["byteLength"], "二进制缓冲长度不符")
            self.buffers.append(data)
        for view in doc["bufferViews"]:
            start = view.get("byteOffset", 0)
            length = view["byteLength"]
            require(
                type(start) is int
                and type(length) is int
                and start >= 0
                and length > 0
                and start + length <= len(item(self.buffers, view["buffer"])),
                "缓冲视图越界",
            )
        sizes = []
        for image in doc.get("images", []):
            data = self.resource(image, (".png", ".jpeg", ".jpg"))
            mime = (
                "image/png" if image["uri"].lower().endswith(".png") else "image/jpeg"
            )
            require(
                image.get("mimeType", mime) == mime and "bufferView" not in image,
                "贴图声明错误",
            )
            sizes.append(_dimensions(data, mime))
            require(sum(w * h for w, h in sizes) <= 128_000_000, "贴图总像素超限")
        require(self.used == files.keys(), "清单含未引用的文件")
        self.textures = doc.get("textures", [])
        for tex in self.textures:
            item(sizes, tex["source"])
            if "sampler" in tex:
                item(doc["samplers"], tex["sampler"])
        require(1 <= len(doc["materials"]) <= 64, "材质槽数量超限")
        materials = [surface(m, self.textures) for m in doc["materials"]]
        self.parts = []
        self.node_spans = {}
        self.visited = set()
        self.accessors = set()
        self.meshes = set()
        self.count = 0
        self.vertex_count = 0
        self.degenerate = 0
        scene = item(doc["scenes"], doc.get("scene", 0))
        for index in scene["nodes"]:
            self.visit(index, np.eye(4), (), materials)
        require(self.degenerate == 0, "零面积三角面")
        require(
            self.parts
            and len(self.visited) == len(doc["nodes"])
            and len(self.meshes) == len(doc["meshes"])
            and len(self.accessors) == len(doc["accessors"]),
            "存在未检查的节点、网格、访问器或无有效面",
        )
        low = np.min([p[0][p[1].ravel()].min(axis=0) for p in self.parts], axis=0)
        high = np.max([p[0][p[1].ravel()].max(axis=0) for p in self.parts], axis=0)
        self.facts = dict(
            minM=low.tolist(),
            maxM=high.tolist(),
            sizeM=(high - low).tolist(),
            triangles=self.count,
            degenerate=self.degenerate,
            vertices=self.vertex_count,
            primitives=len(self.parts),
            imageSizesPx=sizes,
            materials=materials,
        )

    def resource(self, row, suffixes):
        uri = relative(row["uri"])
        path = (self.base / uri).as_posix()
        require(
            uri.lower().endswith(suffixes) and path in self.files,
            "外部引用不在清单或类型不符",
        )
        self.used.add(path)
        return self.files[path]

    def array(self, i, kind):
        row = item(self.doc["accessors"], i)
        self.accessors.add(i)
        view = item(self.doc["bufferViews"], row["bufferView"])
        code = row["componentType"]
        require(
            row["type"] == kind
            and code in TYPES
            and (code == 5126) == (kind != "SCALAR")
            and not row.get("normalized", False),
            "访问器类型不支持",
        )
        dtype = np.dtype(TYPES[code])
        width = {"SCALAR": 1, "VEC3": 3, "VEC2": 2, "VEC4": 4}[kind]
        size = width * dtype.itemsize
        step = view.get("byteStride", size)
        offset = row.get("byteOffset", 0)
        start = view.get("byteOffset", 0) + offset
        count = row["count"]
        require(
            type(count) is int
            and 0 < count <= 3_000_000
            and type(step) is int
            and size <= step <= 252
            and step % dtype.itemsize == 0
            and type(offset) is int
            and offset >= 0
            and start % dtype.itemsize == 0
            and offset + (count - 1) * step + size <= view["byteLength"],
            "访问器越界",
        )
        a = np.ndarray(
            (count, width),
            dtype,
            self.buffers[view["buffer"]],
            start,
            (step, dtype.itemsize),
        )
        if code == 5126:
            require(
                np.isfinite(a).all() and np.max(np.abs(a)) <= 1e6,
                "非有限或越界顶点数据",
            )
        return a

    def visit(self, i, parent, ancestors, materials):
        node = item(self.doc["nodes"], i)
        require(
            i not in self.visited and len(ancestors) <= 64 and len(self.visited) < 4096,
            "节点循环、重复或过深",
        )
        self.visited.add(i)
        world = parent @ _matrix(node)
        require(
            np.max(np.abs(world)) <= 1e6 and abs(np.linalg.det(world[:3, :3])) > 1e-18,
            "无效节点变换",
        )
        path = ancestors + (i,)
        # Insertion order is the actual DFS draw order, including mesh instances.
        transform = np.eye(4)
        transform[:3, :] = TO_ENU @ world[:3, :]
        span = self.node_spans[path] = dict(
            start=len(self.parts),
            mesh=node.get("mesh"),
            matrix=transform.flatten("F").tolist(),
        )
        if "mesh" in node:
            mesh = item(self.doc["meshes"], node["mesh"])
            self.meshes.add(node["mesh"])
            for primitive in mesh["primitives"]:
                self.primitive(primitive, world, materials)
        span["own"] = len(self.parts)
        for child in node.get("children", []):
            self.visit(child, world, path, materials)
        span["subtree"] = len(self.parts)

    def primitive(self, p, world, materials):
        slot = p["material"]
        mat = item(materials, slot)
        attr = p["attributes"]
        require(
            p.get("mode", 4) == 4
            and set(attr) <= {"POSITION", "NORMAL", "TEXCOORD_0", "TANGENT"},
            "需要静态三角网格",
        )
        xyz = self.array(attr["POSITION"], "VEC3")
        faces = self.array(p["indices"], "SCALAR").reshape(-1, 3)
        self.count += len(faces)
        self.vertex_count += len(xyz)
        require(
            self.count <= 1_000_000
            and self.vertex_count <= 1_500_000
            and len(self.parts) < 4096
            and faces.max() < len(xyz),
            "网格超限或三角形索引越界",
        )
        normals = self.array(attr["NORMAL"], "VEC3")
        require(
            len(normals) == len(xyz)
            and np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-4),
            "法线错误",
        )
        if "TANGENT" in attr:
            require(len(self.array(attr["TANGENT"], "VEC4")) == len(xyz), "切线错误")
        uv = self.array(attr["TEXCOORD_0"], "VEC2") if "TEXCOORD_0" in attr else None
        require(
            (uv is None and not mat["maps"])
            or (uv is not None and len(uv) == len(xyz)),
            "贴图缺少 UV0",
        )
        linear = TO_ENU @ world[:3, :3]
        pos = xyz @ linear.T + TO_ENU @ world[:3, 3]
        require(np.max(np.abs(pos)) <= 1e6, "网格坐标超限")
        a, b, c = pos[faces].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        self.degenerate += int(np.count_nonzero(area <= 1e-13))
        self.parts.append((pos, faces, normals @ np.linalg.inv(linear), uv, slot))
