"""NodeBranch-1. Rebuild a static, indexed glTF subset from immutable parent bytes."""

from copy import deepcopy

import numpy as np

from .assetlib_gltf import Model
from .assetlib_nodes import _group
from .assetlib_source import checked
from .common import canonical, digest, require

VERSION = "NodeBranch-1"


def _geometry(source, doc, meshes):
    # Retain original material indices, textures and samplers. Repack only the
    # selected meshes, including only indexed vertices in shared accessors.
    buf = bytearray()
    doc["accessors"] = []
    doc["bufferViews"] = []

    def append(array, kind, component):
        while len(buf) % 4:
            buf.append(0)
        start = len(buf)
        buf.extend(array.tobytes())
        i = len(doc["accessors"])
        doc["bufferViews"].append(
            dict(buffer=0, byteOffset=start, byteLength=len(buf) - start)
        )
        info = dict(bufferView=i, componentType=component, type=kind, count=len(array))
        doc["accessors"].append(info)
        return i, info

    doc["meshes"] = []
    for index in meshes:
        mesh = deepcopy(source.doc["meshes"][index])
        for primitive in mesh["primitives"]:
            indices = source.array(primitive["indices"], "SCALAR").ravel()
            used, reindex = np.unique(indices, return_inverse=True)
            primitive["indices"] = append(reindex.astype("<u4"), "SCALAR", 5125)[0]
            for key, idx in primitive["attributes"].items():
                kind = source.doc["accessors"][idx]["type"]
                data = source.array(idx, kind)[used]
                primitive["attributes"][key], row = append(data, kind, 5126)
                if key == "POSITION":
                    row.update(min=data.min(0).tolist(), max=data.max(0).tolist())
        doc["meshes"].append(mesh)
    uri = source.doc["buffers"][0]["uri"]
    doc["buffers"] = [dict(uri=uri, byteLength=len(buf))]
    return (source.base / uri).as_posix(), bytes(buf)


def subset(source, model_name, selection):
    paths = selection["paths"]
    require(
        selection["version"] == VERSION
        and digest(canonical(source.doc)) == selection["gltfSHA256"],
        "分支父原件已变化",
    )
    require(
        isinstance(paths, list)
        and 1 <= len(paths) <= 64
        and all(
            isinstance(path, list)
            and all(type(i) is int for i in path)
            and tuple(path) in source.node_spans
            for path in paths
        ),
        "源节点路径不属于父原件",
    )
    ranges, parts = _group(source, paths, selection["scope"])
    require(len(parts) < len(source.parts), "选区已覆盖全部图元，可以直接复用原件")
    require(
        sorted({part[-1] for part in parts}) == selection["slots"], "选区材质槽不符"
    )
    included = {i for item in ranges for i in range(*item["primitiveRange"])}
    draws = {
        path
        for path, span in source.node_spans.items()
        if span["own"] > span["start"] and span["start"] in included
    }
    keep = {i for path in draws for i in path}
    nodes = {i: j for j, i in enumerate(sorted(keep))}
    meshids = sorted({source.node_spans[path]["mesh"] for path in draws})
    meshes = {i: j for j, i in enumerate(meshids)}
    doc = deepcopy(source.doc)
    scene = doc["scenes"][0]
    scene["nodes"] = [nodes[i] for i in scene["nodes"] if i in nodes]
    doc["nodes"] = [doc["nodes"][i] for i in nodes]
    drawing = {p[-1] for p in draws}
    for old, new in nodes.items():
        node = doc["nodes"][new]
        children = [nodes[i] for i in node.pop("children", []) if i in nodes]
        if children:
            node["children"] = children
        if old in drawing:
            node["mesh"] = meshes[node["mesh"]]
        else:
            node.pop("mesh", None)
    name, binary = _geometry(source, doc, meshids)
    files = {model_name: canonical(doc), name: binary}
    for image in doc.get("images", []):
        uri = (source.base / image["uri"]).as_posix()
        files[uri] = source.files[uri]
    result = checked(Model, model_name, files)
    require(len(result.parts) == len(parts), "选区图元数量不符")
    for original, branch in zip(parts, result.parts):
        require(original[-1] == branch[-1], "图元槽位丢失")
        for attr in (0, 2, 3):
            a, b = original[attr], branch[attr]
            require(
                (a is None and b is None)
                or (
                    a is not None
                    and b is not None
                    and np.array_equal(a[original[1]], b[branch[1]])
                ),
                "选区顶点、法线或 UV0 与原件不符",
            )
    return result
