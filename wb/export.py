"""Static glTF 2.0. ENU -> right-handed Y-up. No dependency on the display."""

import struct
from pathlib import Path
from time import perf_counter

import numpy as np

from .common import atomic, canonical, decode, digest, require
from .project import identity
from .scene import matrix, points, table, world

C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])


def convert(v):
    return [v[0], v[2], -v[1]]


PBR_MAPS = {"baseColorTexture", "metallicRoughnessTexture"}


def external_material(g, view, value, row, material):
    pbr = row["externalPbr"]
    for name, binding in pbr["maps"].items():
        texture = value.assets[binding["id"]]
        n = len(g.setdefault("images", []))
        g["images"].append(
            dict(bufferView=view(texture.data), mimeType=texture.record()["mediaType"])
        )
        s = len(g.setdefault("samplers", []))
        g["samplers"].append(binding["sampler"])
        g.setdefault("textures", []).append(dict(source=n, sampler=s))
        owner = material["pbrMetallicRoughness"] if name in PBR_MAPS else material
        owner[name] = dict(
            index=n,
            **{
                k: binding[k] for k in ("texCoord", "scale", "strength") if k in binding
            },
        )
    material.update(alphaMode=pbr["alphaMode"], doubleSided=pbr["doubleSided"])
    if pbr["alphaMode"] == "MASK":
        material["alphaCutoff"] = pbr["alphaCutoff"]
    if pbr["extensions"]:
        material["extensions"] = pbr["extensions"]
        g["extensionsUsed"] = sorted(
            set(g.get("extensionsUsed", [])) | set(pbr["extensions"])
        )


def check_external_material(g, view, row, material):
    pbr = row["externalPbr"]
    require(
        material.get("extensions", {}) == pbr["extensions"]
        and set(pbr["extensions"]) <= set(g.get("extensionsUsed", []))
        and material.get("alphaMode") == pbr["alphaMode"]
        and material.get("doubleSided") == pbr["doubleSided"]
        and (
            pbr["alphaMode"] != "MASK"
            or material.get("alphaCutoff") == pbr["alphaCutoff"]
        )
        and material.get("emissiveFactor") == row.get("emissive"),
        "外部材质属性不符",
    )
    for name in sorted(
        PBR_MAPS | {"normalTexture", "occlusionTexture", "emissiveTexture"}
    ):
        owner = material["pbrMetallicRoughness"] if name in PBR_MAPS else material
        info = pbr["maps"].get(name)
        if not info:
            require(name not in owner, "外部材质出现多余通道")
            continue
        entry = owner.get(name, {})
        require(
            "index" in entry
            and {k: v for k, v in entry.items() if k != "index"}
            == {k: info[k] for k in ("texCoord", "scale", "strength") if k in info},
            "外部纹理坐标或系数不符",
        )
        tex = g["textures"][entry["index"]]
        img = g["images"][tex["source"]]
        require(
            "uri" not in img
            and digest(view(img["bufferView"])) == info["id"]
            and g["samplers"][tex["sampler"]] == info["sampler"],
            "外部贴图摘要或采样器不符",
        )


def encode(header, value):
    s = value.data
    objs = table(s["objects"])
    ids = sorted(objs)
    mats = table(s["materials"])
    names = sorted(mats)
    g = dict(
        asset=dict(
            version="2.0",
            generator="World Builder C2",
            extras=dict(
                source=identity(header), units="m", axes="RH Y-up", scope="static"
            ),
        ),
        scene=0,
        scenes=[dict(nodes=[ids.index(s["rootId"])])],
        nodes=[],
        materials=[],
        meshes=[],
        bufferViews=[],
        accessors=[],
    )
    if s.get("settings", {}).get("generator") == "GameMap-1":
        from .game_map.runtime import manifest

        g["scenes"][0]["extras"] = dict(gameMap=manifest(value))
    binary = bytearray()

    def view(data):
        binary.extend(bytes(-len(binary) % 4))
        g["bufferViews"].append(
            dict(buffer=0, byteOffset=len(binary), byteLength=len(data))
        )
        binary.extend(data)
        return len(g["bufferViews"]) - 1

    def acc(data, kind):
        is_index = kind == "SCALAR"
        a = np.array(data, dtype="<u4" if is_index else "<f4")
        item = dict(
            bufferView=view(a.tobytes()),
            count=len(a),
            componentType=5125 if is_index else 5126,
            type=kind,
        )
        g["bufferViews"][item["bufferView"]]["target"] = 34963 if is_index else 34962
        if kind == "VEC3":
            item.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        g["accessors"].append(item)
        return len(g["accessors"]) - 1

    for k in names:
        m = mats[k]
        pbr = dict(
            baseColorFactor=m["baseColor"],
            metallicFactor=m["metallic"],
            roughnessFactor=m["roughness"],
        )
        if "externalPbr" not in m and (t := m.get("baseColorTextureId")):
            a = value.assets[t]
            n = len(g.setdefault("images", []))
            g["images"].append(
                dict(bufferView=view(a.data), mimeType=a.record()["mediaType"])
            )
            g.setdefault("textures", []).append(dict(source=n))
            pbr["baseColorTexture"] = dict(index=n)
        g["materials"].append(
            dict(
                name=k,
                pbrMetallicRoughness=pbr,
                **({"emissiveFactor": m["emissive"]} if "emissive" in m else {}),
            )
        )
        if "externalPbr" in m:
            external_material(g, view, value, m, g["materials"][-1])
        elif m["baseColor"][3] < 1:
            g["materials"][-1]["alphaMode"] = "BLEND"
    mesh_ids = {}
    geometry_ids = {}
    for i in ids:
        o = objs[i]
        t = o["transform"]
        q = t["rotationXyzw"]
        node = dict(
            name=i,
            extras=dict(displayName=o["name"]),
            translation=convert(t["translationM"]),
            rotation=[*convert(q), q[3]],
            scale=[t["scale"][j] for j in (0, 2, 1)],
        )
        if ext := o["geometry"].get("external"):
            node["extras"]["external"] = dict(
                binding=ext, source=value.assets[o["assetRef"]].record()["source"]
            )
        children = [j for j, k in enumerate(ids) if objs[k]["parentId"] == i]
        if children:
            node["children"] = children
        if ref := o["assetRef"]:
            slots = o["materialSlots"]
            colors = o["geometry"].get("partColors", {})
            token = (ref, tuple(slots), tuple(sorted(colors.items())))
            if token not in mesh_ids:
                m = value.assets[ref].mesh
                # A change of finish only needs a new material binding.
                if ref not in geometry_ids:
                    attrs = {
                        k: acc(np.reshape(m[src], (-1, 3)) @ C.T, "VEC3")
                        for k, src in [("POSITION", "positions"), ("NORMAL", "normals")]
                    }
                    if "uv0" in m:
                        attrs["TEXCOORD_0"] = acc(np.reshape(m["uv0"], (-1, 2)), "VEC2")
                    faces = []
                    for part in m["parts"]:
                        first = part["first"]
                        indices = m["indices"][first : first + part["count"]]
                        faces.append(acc(indices, "SCALAR"))
                    geometry_ids[ref] = attrs, faces
                attrs, faces = geometry_ids[ref]
                prim = []
                for part, face in zip(m["parts"], faces, strict=True):
                    prim.append(
                        dict(
                            attributes=attrs,
                            indices=face,
                            material=names.index(
                                colors.get(str(part["first"]), slots[part["slot"]])
                            ),
                            mode=4,
                            extras=dict(part=part["name"]),
                        )
                    )
                mesh_ids[token] = len(g["meshes"])
                g["meshes"].append(dict(name=i, primitives=prim))
            node["mesh"] = mesh_ids[token]
        g["nodes"].append(node)
    binary.extend(bytes(-len(binary) % 4))
    g["buffers"] = [dict(byteLength=len(binary))]
    meta = canonical(g)
    meta += b" " * (-len(meta) % 4)
    return (
        struct.pack(
            "<4s4I", b"glTF", 2, 28 + len(meta) + len(binary), len(meta), 0x4E4F534A
        )
        + meta
        + struct.pack("<II", len(binary), 0x004E4942)
        + binary
    )


def verify(path, header, value):
    raw = Path(path).read_bytes()
    magic, version, total, n, tag = struct.unpack_from("<4s4I", raw)
    require(
        (magic, version, total, tag) == (b"glTF", 2, len(raw), 0x4E4F534A)
        and n % 4 == 0,
        "GLB 头损坏",
    )
    g = decode(raw[20 : 20 + n])
    data = raw[28 + n :]
    require(
        struct.unpack_from("<II", raw, 20 + n) == (len(data), 0x004E4942)
        and g["buffers"] == [dict(byteLength=len(data))],
        "外部或损坏缓冲",
    )
    require(
        g["asset"]["version"] == "2.0"
        and g["asset"]["extras"]["source"] == identity(header),
        "源版本不符",
    )
    if value.data.get("settings", {}).get("generator") == "GameMap-1":
        from .game_map.runtime import manifest

        require(
            g["scenes"][g["scene"]].get("extras", {}).get("gameMap") == manifest(value),
            "地图运行数据与源场景不符",
        )

    def view(i):
        require(0 <= i < len(g["bufferViews"]), "缓冲视图越界")
        b = g["bufferViews"][i]
        x = b["byteOffset"]
        y = x + b["byteLength"]
        require(
            b["buffer"] == 0 and 0 <= x < y <= len(data) and x % 4 == 0, "缓冲范围错误"
        )
        return data[x:y]

    def read(i, dim):
        require(0 <= i < len(g["accessors"]), "访问器越界")
        a = g["accessors"][i]
        require(
            a["type"] == ["", "SCALAR", "VEC2", "VEC3"][dim]
            and a["componentType"] == (5125 if dim == 1 else 5126),
            "访问器类型不符",
        )
        ar = np.frombuffer(
            view(a["bufferView"]), dtype="<u4" if dim == 1 else "<f4"
        ).reshape(a["count"], dim)
        require(np.isfinite(ar).all(), "非有限顶点")
        if dim == 3:
            require(
                np.allclose(ar.min(0), a["min"]) and np.allclose(ar.max(0), a["max"]),
                "包围范围不符",
            )
        return ar

    s = value.data
    objs = table(s["objects"])
    mats = table(s["materials"])
    transforms = world(s)
    seen = {}

    def visit(index, parent, m):
        require(0 <= index < len(g["nodes"]), "节点越界")
        node = g["nodes"][index]
        k = node["name"]
        o = objs[k]
        require(k not in seen and o["parentId"] == parent, "层级或节点编号错误")
        seen[k] = index
        if ext := o["geometry"].get("external"):
            require(
                node.get("extras", {}).get("external")
                == dict(
                    binding=ext, source=value.assets[o["assetRef"]].record()["source"]
                ),
                "外部来源与实例引用不符",
            )
        mat = m @ matrix(
            dict(
                translationM=node["translation"],
                rotationXyzw=node["rotation"],
                scale=node["scale"],
            )
        )
        require(
            np.allclose(mat[:3, 3], C @ transforms[k][:3, 3])
            and np.allclose(mat[:3, :3], C @ transforms[k][:3, :3] @ C.T),
            "变换错误 " + k,
        )
        if o["assetRef"]:
            mesh = value.assets[o["assetRef"]].mesh
            primitives = g["meshes"][node["mesh"]]["primitives"]
            for j, (pr, part) in enumerate(zip(primitives, mesh["parts"], strict=True)):
                a = pr["attributes"]
                if j == 0:
                    attrs = a
                    pos = read(a["POSITION"], 3)
                    # glTF positions are rounded to float32 in local coordinates.
                    local = (np.reshape(mesh["positions"], (-1, 3)) @ C.T).astype("<f4")
                    require(np.array_equal(pos, local), "局部顶点不符 " + k)
                    require(
                        np.allclose(
                            points(mat, pos),
                            points(transforms[k], local @ C) @ C.T,
                            atol=1e-5,
                            rtol=0,
                        ),
                        "世界顶点不符 " + k,
                    )
                    require(
                        np.allclose(
                            read(a["NORMAL"], 3),
                            np.reshape(mesh["normals"], (-1, 3)) @ C.T,
                        ),
                        "法线不符",
                    )
                    if "uv0" in mesh:
                        require(
                            np.allclose(
                                read(a["TEXCOORD_0"], 2),
                                np.reshape(mesh["uv0"], (-1, 2)),
                            ),
                            "UV 不符",
                        )
                ix = read(pr["indices"], 1).ravel()
                start = part["first"]
                require(
                    a == attrs
                    and pr["mode"] == 4
                    and ix.max() < len(pos)
                    and np.array_equal(
                        ix, mesh["indices"][start : start + part["count"]]
                    ),
                    "面索引不符 " + k,
                )
                material = g["materials"][pr["material"]]
                key = (
                    o["geometry"]
                    .get("partColors", {})
                    .get(str(part["first"]), o["materialSlots"][part["slot"]])
                )
                p = material["pbrMetallicRoughness"]
                r = mats[key]
                require(
                    material["name"] == key
                    and material.get("emissiveFactor") == r.get("emissive")
                    and [
                        p[f + "Factor"] for f in ("baseColor", "metallic", "roughness")
                    ]
                    == [r[f] for f in ("baseColor", "metallic", "roughness")],
                    "材质不符 " + k,
                )
                if "externalPbr" in r:
                    check_external_material(g, view, r, material)
                else:
                    require(
                        material.get("alphaMode", "OPAQUE")
                        == ("BLEND" if r["baseColor"][3] < 1 else "OPAQUE"),
                        "透明模式不符 " + k,
                    )
                if t := r.get("baseColorTextureId"):
                    img = g["images"][
                        g["textures"][p["baseColorTexture"]["index"]]["source"]
                    ]
                    require(
                        "uri" not in img and digest(view(img["bufferView"])) == t,
                        "贴图不符",
                    )
        else:
            require("mesh" not in node, "组包含意外网格")
        for child in node.get("children", []):
            visit(child, k, mat)

    for root in g["scenes"][g["scene"]]["nodes"]:
        visit(root, None, np.eye(4))
    require(seen.keys() == objs.keys() and len(seen) == len(g["nodes"]), "节点丢失")
    return seen


def signature(path):
    if not path.exists():
        return None
    stat = path.stat()
    return (stat.st_ino, stat.st_mtime_ns, stat.st_size, digest(path.read_bytes()))


def write_verified(project, path, expected, suffix, scope, encode, readback):
    started = perf_counter()
    doc, value = project.formal()
    loaded = perf_counter()
    p = Path(path)
    require(not p.is_symlink() and p.suffix.lower() == suffix, f"请选择 {suffix} 文件")
    p = p.resolve()
    root = project.file.root
    require(
        not any(p.is_relative_to(root / f) for f in ("assets", "library", "tasks"))
        and p.parent.is_dir(),
        "目标路径冲突",
    )
    require(signature(p) == expected, "目标存在或已变化，未覆盖文件，请重新导出并确认")
    report = dict(
        source=identity(doc),
        path=str(p),
        differences=[],
        scope=scope,
        sourceReadMs=round((loaded - started) * 1000, 2),
        objects=len(doc["scene"]["objects"]),
    )

    def check(temp):
        report.update(readback(temp, doc, value))
        require(
            signature(p) == expected and identity(project.formal()[0]) == identity(doc),
            "源或输出目标已变化，请重新核对正式修订后再导出",
        )

    converting = perf_counter()
    payload = encode(doc, value)
    converted = perf_counter()
    atomic(p, payload, check, replace=expected is not None)
    report.update(
        bytes=len(payload),
        conversionMs=round((converted - converting) * 1000, 2),
        writeAndVerifyMs=round((perf_counter() - converted) * 1000, 2),
        deliveryMs=round((perf_counter() - started) * 1000, 2),
    )
    return report


def _readback(path, doc, value):
    return dict(
        nodes=verify(path, doc, value),
        sha256=digest(path.read_bytes()),
        verified=True,
        unity="未测",
    )


class GlbExporter:
    suffix = ".glb"

    def write(self, project, path, expected=None):
        return write_verified(
            project,
            path,
            expected,
            self.suffix,
            "GLB 2.0，静态网格与 PBR，米，右手 Y 向上",
            encode,
            _readback,
        )
