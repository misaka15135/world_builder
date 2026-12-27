"""WIR-C2 spatial validation and immutable projection."""

import base64
import hashlib
import json
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

import manifold3d as mf
import numpy as np
import orjson

from .common import (
    AXES,
    UNITS,
    Invalid,
    canonical,
    digest,
    number,
    require,
    uid,
    vector,
)
from .geometry import check_input, measurements, validate_mesh

if TYPE_CHECKING:
    from .composition.insertion import Addition
    from .composition.revision import Change

COLLECTIONS = "objects styles materials recipes relations constraints".split()


def table(records):
    result = {v["id"]: v for v in records}
    require(
        len(result) == len(records) and all(isinstance(k, str) and k for k in result),
        "重复或无效编号",
    )
    return result


def trs(xyz, yaw=0):
    return dict(
        translationM=xyz,
        rotationXyzw=[0, 0, float(np.sin(yaw / 2)), float(np.cos(yaw / 2))],
        scale=[1, 1, 1],
    )


def empty_object(k, name, kind, parent, position):
    return dict(
        id=k,
        name=name,
        kind=kind,
        parentId=parent,
        transform=trs(position),
        geometry=dict(type="group"),
        assetRef=None,
        materialSlots=[],
        styleRef="interior",
        requirementIds=[kind],
    )


def matrix(t):
    p, q, s = t["translationM"], t["rotationXyzw"], t["scale"]
    require(
        vector(p)
        and vector(q, 4)
        and vector(s, 3, 1e-8)
        and abs(np.dot(q, q) - 1) < 1e-7,
        "TRS 变换无效",
    )
    x, y, z, w = q
    m = np.eye(4)
    m[:3, 3] = p
    m[:3, :3] = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    ) @ np.diag(s)
    return m


def world(scene):
    objs = table(scene["objects"])
    root = scene["rootId"]
    require(
        [i for i, o in objs.items() if o["parentId"] is None] == [root],
        "场景必须有唯一根",
    )
    result = {}
    for ident in objs:
        chain = []
        k = ident
        while k is not None and k not in result:
            require(k in objs and k not in chain, f"{ident} 父链无效 {k}")
            chain.append(k)
            k = objs[k]["parentId"]
        m = result.get(k, np.eye(4))
        for i in reversed(chain):
            m = m @ matrix(objs[i]["transform"])
            require(
                np.isfinite(m).all() and np.linalg.det(m[:3, :3]) > 0, f"{i} 变换不可逆"
            )
            result[i] = m
    return result


def points(m, xyz):
    return np.asarray(xyz) @ m[:3, :3].T + m[:3, 3]


def overlap(a, b):
    return (np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]) > 1e-7).all()


def candidate_pairs(bounds):
    """Sweep east; return potential intersections in original object order."""
    if len(bounds) > 2048:
        # A large floor may have thousands of coincident X coordinates. Scan
        # candidate ranges in C and keep the scalar sweep's strict tolerances.
        keys = list(bounds)
        data = np.asarray(list(bounds.values()), dtype=float)
        indices = np.argsort(data[:, 0, 0], kind="stable")
        indices = indices[data[indices, 1, 0] - data[indices, 0, 0] > 1e-7]
        low, high = data[indices, 0, :3], data[indices, 1, :3]
        stops = np.searchsorted(low[:, 0], high[:, 0], side="left")
        pairs = []
        for i, stop in enumerate(stops):
            if stop <= i + 1:
                continue
            tail = slice(i + 1, stop)
            hit = high[i, 0] - low[tail, 0] > 1e-7
            for axis in (1, 2):
                hit &= (
                    np.minimum(high[i, axis], high[tail, axis])
                    - np.maximum(low[i, axis], low[tail, axis])
                    > 1e-7
                )
            a = int(indices[i])
            for j in indices[tail][hit]:
                pairs.append((a, int(j)) if a < j else (int(j), a))
        for i, j in sorted(pairs):
            yield keys[i], keys[j]
        return
    order = {k: i for i, k in enumerate(bounds)}
    active = []
    pairs = []
    for k in sorted(bounds, key=lambda i: bounds[i][0][0]):
        lo, hi = bounds[k]
        if hi[0] - lo[0] <= 1e-7:
            continue
        active = [i for i in active if bounds[i][1][0] - lo[0] > 1e-7]
        for i in active:
            a, b = bounds[i]
            if (
                min(b[1], hi[1]) - max(a[1], lo[1]) > 1e-7
                and min(b[2], hi[2]) - max(a[2], lo[2]) > 1e-7
            ):
                pairs.append((i, k) if order[i] < order[k] else (k, i))
        active.append(k)
    yield from sorted(pairs, key=lambda pair: (order[pair[0]], order[pair[1]]))


def solids(mesh, xyz):
    # Each labelled component is a closed solid. Weld split normal seams.
    parts = []
    for p in mesh["parts"]:
        indices = mesh["indices"][p["first"] : p["first"] + p["count"]]
        corners = np.ascontiguousarray(xyz[indices], dtype=np.float64)
        if len(indices) > 1024:
            # Compare entire finite XYZ triples. Match -0 and +0 exactly as
            # numeric equality does. Sorting byte records avoids a field sort.
            corners[corners == 0] = 0
            records = corners.view(np.dtype((np.void, 24))).ravel()
            _, keep, i = np.unique(records, return_index=True, return_inverse=True)
            v = corners[keep]
        else:
            v, i = np.unique(corners, axis=0, return_inverse=True)
        solid = mf.Manifold(
            mf.Mesh64(
                np.ascontiguousarray(v, dtype="d"),
                np.ascontiguousarray(i.reshape(-1, 3), dtype="uint64"),
            )
        )
        require(
            solid.status() == mf.Error.NoError and solid.volume() > 0,
            "构件未闭合或面向错误 " + p["name"],
        )
        parts.append(solid)
    return parts


class _TerrainIndex:
    """Reject separated terrain components before requesting exact solids.

    A material may contain hundreds of disconnected lane markings. Use the
    transformed manifold's own double coordinates and indexed connectivity.
    Connected shells, including a surrounding shell of a cavity, stay intact.
    A possible hit brings the entire original material back for the CSG test.
    """

    def __init__(self, parts):
        bounds = []
        rows = []
        for row, part in enumerate(parts):
            source = part.to_mesh64()
            xyz, tris = source.vert_properties[:, :3], source.tri_verts
            if len(source.merge_from_vert) or part.num_vert() != len(xyz):
                # Property seams can split a connected shell into separate
                # index islands. The original bounds remain conservative.
                bounds.append(np.asarray([part.bounding_box()]))
                rows.append(row)
                continue
            labels = np.arange(len(xyz))
            # Propagate a shared representative along triangle edges. A long
            # chain has a conservative fallback to the unsplit material.
            for _ in range(32):
                old = labels.copy()
                np.minimum.at(labels, tris, labels[tris].min(axis=1)[:, None])
                labels = labels[labels]
                if np.array_equal(old, labels):
                    break
            else:
                labels.fill(0)
            ids, indices = np.unique(labels, return_inverse=True)
            low = np.full((len(ids), 3), np.inf)
            high = np.full((len(ids), 3), -np.inf)
            np.minimum.at(low, indices, xyz)
            np.maximum.at(high, indices, xyz)
            bounds.append(np.hstack((low, high)))
            rows.extend([row] * len(ids))
        boxes = np.vstack(bounds)
        # Split at the test object's bottom. Most marks are coplanar with its
        # feet and therefore fail the same strict comparison as part_bounds.
        order = boxes[:, 5].argsort()
        self.boxes = boxes[order]
        self.materials = np.asarray(rows)[order]

    def query(self, other):
        low, high = other[:, :3].min(0), other[:, 3:].max(0)
        first = self.boxes[:, 5].searchsorted(low[2], side="right")
        boxes = self.boxes[first:]
        hit = ((boxes[:, :3] < high) & (low < boxes[:, 3:])).all(axis=1)
        return tuple(np.unique(self.materials[first:][hit]))


class Conflict(Invalid):
    def __init__(self, code, ids, **info):
        self.detail = dict(code=code, objects=ids, **info)
        super().__init__(str(self.detail))


def material_images(material):
    keys = set()
    if tex := material.get("baseColorTextureId"):
        keys.add(tex)
    if "externalPbr" in material:
        from .assetlib_bridge import texture_ids

        pbr = material["externalPbr"]
        require(
            isinstance(pbr, dict)
            and pbr.get("version") == "ExternalPbr-1"
            and isinstance(pbr.get("maps"), dict),
            "外部材质版本或贴图表无效",
        )
        maps = pbr["maps"]
        require(
            set(maps)
            <= {
                "baseColorTexture",
                "metallicRoughnessTexture",
                "occlusionTexture",
                "normalTexture",
                "emissiveTexture",
            }
            and all(
                isinstance(t, dict)
                and isinstance(t.get("id"), str)
                and t.get("texCoord") == 0
                and t.get("colorSpace")
                == (
                    "sRGB"
                    if name in ("baseColorTexture", "emissiveTexture")
                    else "linear"
                )
                and isinstance(t.get("sampler"), dict)
                for name, t in maps.items()
            )
            and maps.get("baseColorTexture", {}).get("id")
            == material.get("baseColorTextureId"),
            "外部材质映射无效",
        )
        keys.update(texture_ids(material))
    return keys


def external_binding(obj, asset, objects, mats):
    info = obj["geometry"].get("external")
    if not (
        info
        or obj["kind"] == "item_external"
        or "externalRef" in asset.mesh
        or getattr(asset, "tool", None) == "external.gltf"
    ):
        return
    from .assetlib_bridge import TOOL, VERSION

    primary = info.get("primary") if isinstance(info, dict) else None
    if primary is not None:
        require(
            isinstance(primary, dict)
            and primary.get("version") == "Primary-1"
            and obj["kind"].startswith("item_")
            and obj["kind"] != "item_external"
            and primary.get("kind") == obj["kind"]
            and primary.get("objectId") == obj["id"]
            and primary.get("group") == obj["parentId"]
            and objects[obj["parentId"]]["kind"] == "group"
            and isinstance(primary.get("priorMesh"), str)
            and len(primary["priorMesh"]) == 64,
            "主体替换绑定无效",
        )

    require(
        isinstance(info, dict)
        and info.get("version") == VERSION
        and (obj["kind"] == "item_external" or primary is not None)
        and obj["geometry"]["type"] == "instance"
        and not obj["geometry"].get("partColors")
        and asset.tool == TOOL
        and info.get("meshId") == asset.id
        and info.get("origin") == "external"
        and info.get("license") == asset.record()["license"] == "CC0-1.0"
        and info.get("sourceRef")
        == asset.mesh.get("externalRef")
        == asset.parameters.get("assetRef")
        and info.get("sourceId") == asset.parameters.get("assetId"),
        "外部实物来源或网格绑定错误",
    )
    rev = info.get("revision", {})
    host = info.get("support", {})
    parent = host.get("host") if primary is not None else obj["parentId"]
    require(
        rev.get("ref") == info["sourceRef"]
        and rev.get("track") in ("R", "A")
        and isinstance(parent, str)
        and parent in objects
        and (primary is None or objects[parent]["kind"] == "floor")
        and host.get("host") == parent
        and host.get("assetRef") == objects[parent]["assetRef"],
        "外部实例版本或承载物已变",
    )
    images = set()
    for slot, key in enumerate(obj["materialSlots"]):
        require(
            key == "ext_" + rev["version"] + "_" + str(slot)
            and "externalPbr" in mats[key],
            "外部实例材质与修订不符",
        )
        images.update(material_images(mats[key]))
    require(sorted(images) == info.get("textureIds"), "外部实例纹理清单不符")


@dataclass
class Scene:
    data: dict
    assets: dict
    # Ephemeral confirmation receipts. Never obtained from a WIR document.
    group_writes: dict | None = None
    # Ephemeral, only for a verified architecture finish change with unchanged children.
    support_refresh: dict | None = None
    membership: "Change | Addition | None" = None

    def subset(self):
        mats = table(self.data["materials"])
        used = {o["assetRef"] for o in self.data["objects"] if o["assetRef"]}
        used.update(t for m in mats.values() for t in material_images(m))
        used.update(r["resultAssetRef"] for r in self.data["recipes"])
        return {k: self.assets[k] for k in sorted(used)}

    def diff(self, old, target=None):
        a, b = table(old["objects"]) if old else {}, table(self.data["objects"])
        changed = sorted(i for i in a.keys() | b.keys() if a.get(i) != b.get(i))
        if target and self.membership:
            require(
                changed and not self.group_writes and not self.support_refresh,
                "实例增减不能混用其他修改",
            )
            self.membership.verify(old, self.data, target)
            return changed
        if target:
            if self.support_refresh:
                self._check_refresh(target, a, b, changed)
            if self.group_writes:
                require(
                    a.keys() == b.keys()
                    and target in a
                    and target.startswith("group_")
                    and a[target]["kind"] == "group"
                    and a[target]["parentId"] == old["rootId"]
                    and set(changed) == self.group_writes.keys(),
                    "组内实际变化与确认清单不一致",
                )
                for key in changed:
                    left, right = a[key], b[key]
                    require(
                        left["parentId"] == target
                        and left["kind"].startswith("item_")
                        and left["assetRef"]
                        and digest(canonical(right)) == self.group_writes[key],
                        "修改越过所选组或成员回执失效",
                    )
                    require(
                        dict(
                            left,
                            materialSlots=right["materialSlots"],
                            geometry=right["geometry"],
                            assetRef=right["assetRef"],
                            transform=dict(
                                left["transform"],
                                scale=[
                                    *left["transform"]["scale"][:2],
                                    right["transform"]["scale"][2],
                                ],
                            ),
                        )
                        == right,
                        "组成员身份、位置、朝向和占地不可变",
                    )
            require(
                a.keys() == b.keys()
                and target in a
                and (
                    self.group_writes
                    or self.support_refresh
                    or changed in ([], [target])
                ),
                "修改超出单对象范围",
            )
            kids = [x for x in a.values() if x["parentId"] == target]
            if kids and not self.group_writes and a[target]["geometry"].get("external"):
                old_binding = a[target]["geometry"]["external"]
                updated = b[target]["geometry"].get("external", {})
                require(
                    dict(
                        a[target],
                        geometry=b[target]["geometry"],
                        materialSlots=b[target]["materialSlots"],
                    )
                    == b[target]
                    and all(
                        updated.get(n) == old_binding.get(n)
                        for n in ("sourceRef", "support", "meshId", "primary")
                    )
                    and all(o["geometry"].get("external") for o in kids),
                    "有上部物件时只允许在原位修改同一网格材质",
                )
            elif kids and a[target]["kind"] in ("floor", "wall"):
                require(
                    dict(a[target], materialSlots=b[target]["materialSlots"])
                    == b[target],
                    "所选场地承载了其他对象，仅可修改材质",
                )
            elif kids and not self.group_writes and not self.support_refresh:
                require(
                    target.startswith("group_")
                    and a[target]["parentId"] == old["rootId"]
                    and a[target]["kind"] == "group"
                    and all(
                        o["kind"].startswith("item_") and o["assetRef"] for o in kids
                    )
                    and dict(a[target], transform=b[target]["transform"]) == b[target]
                    and b[target]["transform"]["translationM"][2]
                    == a[target]["transform"]["translationM"][2]
                    and b[target]["transform"]["rotationXyzw"][:2] == [0, 0]
                    and b[target]["transform"]["scale"]
                    == a[target]["transform"]["scale"],
                    "父组仅允许平面刚体变换",
                )
            for key in ("rootId", "settings", "relations", "constraints", "styles"):
                require(self.data[key] == old[key], "公共约束或风格不可变")
            for key in ("materials", "recipes"):
                before, after = table(old[key]), table(self.data[key])
                require(
                    all(after.get(k) == v for k, v in before.items()),
                    "不能改写共享材质或配方",
                )
            for k in ("id", "parentId", "kind", "requirementIds", "anchors"):
                require(
                    a[target].get(k) == b[target].get(k), "目标身份或公共接口不可变"
                )
        require(changed, "无实际变化")
        return changed

    def _check_refresh(self, target, old, new, changed):
        from copy import deepcopy

        stamp = self.support_refresh
        require(
            not self.group_writes
            and target in old
            and target in new
            and stamp.get("host") == target
            and old[target]["geometry"].get("architecture")
            and digest(canonical(old[target])) == stamp.get("before")
            and digest(canonical(new[target])) == stamp.get("after")
            and old[target]["transform"] == new[target]["transform"],
            "承载物更新记录已失效",
        )
        children = [o for o in old.values() if o["parentId"] == target]
        require(
            children and set(changed) == {target, *[o["id"] for o in children]},
            "承载物变更越界",
        )
        for child in children:
            expected = deepcopy(child)
            support = expected["geometry"].get("external", {}).get("support", {})
            require(
                support.get("host") == target
                and support.get("assetRef") == old[target]["assetRef"],
                "附件承载关系已变",
            )
            support["assetRef"] = new[target]["assetRef"]
            require(new.get(child["id"]) == expected, "只允许同步承载资产引用")


# No project supplies reusable proofs. Keep only bounded digests of in-process
# checks, never manifold objects, mutable buffers, file paths or scene results.
_clear_city_geometry = deque(maxlen=6)
_clear_maps = deque(maxlen=3)


def _map_instances(objs, local, signatures):
    result = {}
    for position, (key, obj) in enumerate(objs.items()):
        ref = obj["assetRef"]
        if ref:
            token = hashlib.sha256(orjson.dumps([position, key, ref, obj["kind"]]))
            token.update(local[key].astype("<f8").tobytes())
            token.update(signatures[ref])
            result[key] = token.digest()
    return result


def city_geometry_key(objs, assets, local):
    hasher = hashlib.sha256()
    refs = set()
    for key, o in objs.items():
        ref = o["assetRef"]
        if ref:
            hasher.update(json.dumps([key, ref, o["kind"]]).encode())
            hasher.update(local[key].astype("<f8").tobytes())
            if ref not in refs:
                # Hash the in-memory mesh, even if its declared asset id is stale.
                hasher.update(hashlib.sha256(orjson.dumps(assets[ref].mesh)).digest())
                refs.add(ref)
    return hasher.digest()


class SceneCheck:
    def run(self, value):
        scene, assets = value.data, value.assets
        objs, styles, mats, recipes, relations, constraints = [
            table(scene[k]) for k in COLLECTIONS
        ]
        transforms = world(scene)
        frame = scene["rootId"]
        inverse = np.linalg.inv(transforms[frame])
        local = {i: inverse @ m for i, m in transforms.items()}
        cfg = scene["settings"]
        extent = cfg["sizeM"]
        plan = cfg.get("parametric", {}).get("plan", {})
        skew_street = None
        if plan.get("terrain"):
            from .composition.landscape import reserved

            corridors = list(reserved(plan))
        else:
            alignment = cfg.get("parametric", {}).get("design", {})
            corridors = []
            if (
                isinstance(alignment, dict)
                and alignment.get("version") == "StreetBlock-1"
            ):
                from .composition.block import corridors as street_corridors

                corridors = list(street_corridors(alignment))
                if alignment.get("path", {}).get("driftM"):
                    skew_street = alignment
        require(vector(extent, 3, 0.01), "房间尺寸无效")
        for k in styles:
            seen = set()
            while k is not None:
                require(k in styles and k not in seen, "风格父链无效")
                seen.add(k)
                k = styles[k].get("parentId")
        for k, m in mats.items():
            require(
                vector(m["baseColor"], 4, 0, 1)
                and ("emissive" not in m or vector(m["emissive"], 3, 0, 1))
                and all(number(m[f], 0, 1) for f in ["metallic", "roughness"]),
                f"{k} 材质无效",
            )
            for tex in material_images(m):
                require(
                    tex in assets
                    and assets[tex].record()["mediaType"]
                    in ("image/png", "image/jpeg"),
                    f"{k} 缺失贴图 {tex}",
                )
        for k, r in recipes.items():
            require(
                r["resultAssetRef"] in assets and r["material"] in mats,
                f"{k} 配方引用无效",
            )
            if r["tool"] == "hanging_ring" and r["toolVersion"] == "1.0":
                check_input(r["tool"], r["parameters"])
                measurements(
                    assets[r["resultAssetRef"]].mesh, r["tool"], r["parameters"]
                )
        evidence = []
        bounds = {}
        vertices = {}
        waterfront = cfg.get("generator") == "Urban-1" and cfg.get(
            "parametric", {}
        ).get("waterEvidence")
        meshes = {}
        closed_meshes = {}
        # External bindings and thin prisms also depend on omission records.
        # Run their entire proof on every check. Bound both history and row count.
        memo = (
            cfg.get("generator") == "GameMap-1"
            and 100 < len(objs) <= 8192
            and len(assets) <= 512
            and not any(o["geometry"].get("external") for o in objs.values())
        )
        recent = tuple(_clear_maps) if memo else ()
        signatures = {}
        for i, o in objs.items():
            g = o["geometry"]
            ref = o["assetRef"]
            require(not o["styleRef"] or o["styleRef"] in styles, f"{i} 风格引用错误")
            if g["type"] == "group":
                require(ref is None and not o["materialSlots"], f"{i} 组不能携带网格")
                continue
            require(
                g["type"] in ("primitive", "instance", "mesh", "recipe")
                and ref in assets,
                f"{i} 未知几何或缺失 {ref}",
            )
            if g["type"] == "recipe":
                r = recipes.get(g["ref"])
                require(
                    r
                    and r["resultAssetRef"] == ref
                    and r["material"] == o["materialSlots"][0],
                    f"{i} 配方结果不符",
                )
            mesh = assets[ref].mesh
            for omission in (g.get("architecture") or {}).get("libraryOmissions", []):
                from .primary_carry import validate as check_carried

                linked = objs.get(omission.get("instance"))
                require(
                    linked
                    and linked["parentId"] == i
                    and linked["geometry"].get("external"),
                    "建筑替换记录缺少独立实物或原件重复",
                )
                check_carried(value, i, omission)
            colors = g.get("partColors", {})
            require(
                isinstance(colors, dict)
                and (
                    not colors
                    or not g.get("architecture")
                    and colors.keys() <= {str(p["first"]) for p in mesh["parts"]}
                    and all(
                        k in mats
                        and "externalPbr" not in mats[k]
                        and (
                            not mats[k].get("baseColorTextureId")
                            or (
                                "uv0" in mesh
                                and assets[mats[k]["baseColorTextureId"]].record()[
                                    "version"
                                ]
                                == "SurfaceMap-1"
                            )
                        )
                        for k in colors.values()
                    )
                ),
                i + " 构件饰面引用无效",
            )
            slots = o["materialSlots"]
            require(
                all(
                    k in mats and (not material_images(mats[k]) or "uv0" in mesh)
                    for k in slots
                ),
                f"{i} 材质或 UV 无效",
            )
            external_binding(o, assets[ref], objs, mats)
            token = (ref, len(slots))
            if token not in meshes:
                meshes[token] = validate_mesh(mesh, len(slots))
                # Always validate types, indices, normals, UVs, components and
                # slot counts. Only reuse the closed-solid check for identical
                # geometry; a stale asset id alone is never sufficient.
                if memo and ref not in signatures:
                    signatures[ref] = hashlib.sha256(orjson.dumps(mesh)).digest()
                if mesh.get("thin"):
                    memo = False
                elif ref not in closed_meshes and not any(
                    signatures.get(ref) in valid for valid, _ in recent
                ):
                    closed_meshes[ref] = solids(mesh, meshes[token])
            v = points(local[i], meshes[token])
            vertices[i] = v
            if len(v) >= 512:
                # Single-axis reductions avoid a slow three-column inner loop.
                lo, hi = (np.array([f(col) for col in v.T]) for f in (np.min, np.max))
            else:
                lo, hi = v.min(0), v.max(0)
            bounds[i] = lo, hi
            if primary := g.get("external", {}).get("primary"):
                actual = points(transforms[i], meshes[token])
                saved = primary.get("boundsM")
                require(
                    isinstance(saved, list)
                    and len(saved) == 2
                    and all(vector(p) for p in saved)
                    and np.allclose(
                        [actual.min(axis=0), actual.max(axis=0)],
                        saved,
                        atol=1e-6,
                        rtol=0,
                    ),
                    "库件已超出原主体约定的尺寸或位置",
                )
            if o["kind"] not in ("floor", "wall", "ceiling") and (
                (
                    lo
                    < [
                        -1e-6,
                        -1e-6,
                        (
                            -0.850001
                            if cfg["parametric"].get("settlement")
                            else -1.210001
                        )
                        if waterfront and o["kind"] in ("item_pier", "item_vessel")
                        else -0.350001
                        if plan.get("riverService")
                        and o["kind"] in ("landing", "ferry")
                        else -1.200001
                        if o["kind"] == "river" and plan.get("terrain")
                        else -1e-6,
                    ]
                ).any()
                or (hi > np.array(extent) + 1e-6).any()
            ):
                raise Conflict(
                    "OUTSIDE_ROOM",
                    [i],
                    minM=lo.tolist(),
                    maxM=hi.tolist(),
                    sizeM=extent,
                )
            if corridors and o["kind"].startswith("item_"):
                reserved_boxes = (
                    street_corridors(skew_street, (lo, hi))
                    if skew_street
                    else corridors
                )
                require(
                    not any(
                        lo[0] < x1 - 1e-6
                        and hi[0] > x0 + 1e-6
                        and lo[1] < y1 - 1e-6
                        and hi[1] > y0 + 1e-6
                        for x0, y0, _, x1, y1, _ in reserved_boxes
                    ),
                    i + " 侵占坡地、河岸或公共路线",
                )
        if plan.get("riverService"):
            from .composition import passage

            passage.verify(cfg, objs, vertices)
        if waterfront:
            from .urban.waterfront import verify

            verify(cfg, objs, vertices)
        for kind, count in cfg["counts"].items():
            actual = sum(o["kind"] == kind for o in objs.values())
            require(
                type(count) is int and count == actual,
                f"{kind} 数量要求 {count}，实际 {actual}",
            )
            evidence.append(
                dict(rule="count", kind=kind, actual=actual, required=count)
            )
        mounted = set()
        for k, r in relations.items():
            i, h = r["objectId"], r["hostId"]
            require(
                i in objs
                and h in objs
                and i != h
                and r["type"] in ("mounted_on", "supported_by"),
                k + " 关系无效",
            )
            anchor = objs[h].get("anchors", {}).get(r["anchor"])
            require(
                vector(anchor)
                and np.linalg.norm(points(transforms[h], anchor) - transforms[i][:3, 3])
                < 1e-6,
                k + " 挂点或支撑点错误",
            )
            mounted.add(i)
        require(
            all(i in mounted for i, o in objs.items() if o["kind"] == "hanging_lamp"),
            "吊灯缺少挂点",
        )

        terrain = {
            i
            for i in bounds
            if objs[i]["kind"] == "floor"
            and len(assets[objs[i]["assetRef"]].mesh["indices"]) > 10000
        }

        @lru_cache(None)
        def transformed(i):
            ref = objs[i]["assetRef"]
            mesh = assets[ref].mesh
            require(not mesh.get("thin"), "薄面干涉无法判定")
            if ref not in closed_meshes:
                closed_meshes[ref] = solids(
                    mesh, meshes[(ref, len(objs[i]["materialSlots"]))]
                )
            # Transforms have positive scale. Transform checked closed solids
            # without re-welding identical seams for every instance.
            transform = np.ascontiguousarray(local[i][:3, :4])
            return [part.transform(transform) for part in closed_meshes[ref]]

        @lru_cache(None)
        def components(i, row):
            item = transformed(i)[row]
            split = item.decompose()
            # Retain any shell with cavities as one solid.
            return split if split and all(c.volume() > 0 for c in split) else [item]

        @lru_cache(None)
        def terrain_index(i):
            return _TerrainIndex(transformed(i))

        @lru_cache(None)
        def parts(i, rows=None):
            if i not in terrain:
                return transformed(i)
            if rows is None:
                rows = range(len(transformed(i)))
            return [s for row in rows for s in components(i, row)]

        for k, r in constraints.items():
            lo, hi = np.array(r["minM"]), np.array(r["maxM"])
            require(
                r["type"] == "keep_clear"
                and r["frame"] == frame
                and r["required"] is True
                and (hi > lo).all()
                and (lo >= 0).all()
                and (hi <= extent).all(),
                k + " 保留空间无效",
            )
            space = mf.Manifold.cube(tuple(hi - lo)).translate(tuple(lo))
            for i, (a, b) in bounds.items():
                if b[2] <= lo[2] + 1e-7 or not overlap(
                    (a[:2], b[:2]), (lo[:2], hi[:2])
                ):
                    continue
                measured = round(float(a[2]), 6)
                volume = 0.0
                if overlap((a, b), (lo, hi)):
                    volume = max((s ^ space).volume() for s in parts(i))
                if volume > 1e-12:
                    raise Conflict(
                        "CLEARANCE_CONFLICT",
                        [i, k],
                        measured_m=measured,
                        required_m=float(hi[2]),
                        intrusion_m=round(float(hi[2] - a[2]), 6),
                    )
                evidence.append(
                    dict(
                        rule=k,
                        object=i,
                        frame=frame,
                        minimumM=float(hi[2]),
                        bottomM=measured,
                        maxPartIntrusionM3=volume,
                        basis="mesh",
                    )
                )

        @lru_cache(None)
        def part_bounds(i, rows=None):
            return np.asarray([part.bounding_box() for part in parts(i, rows)])

        def intersects(i, j):
            # An open imported mesh has no volume to test. Its entire enclosing
            # prism can still be proven clear of a closed multi-part host.
            for thin, other in ((i, j), (j, i)):
                mesh = assets[objs[thin]["assetRef"]].mesh
                if not mesh.get("thin"):
                    continue
                require(
                    objs[thin]["geometry"].get("external"),
                    "薄面干涉无法判定",
                )
                boxes = [bounds[thin]]
                if any(
                    o.get("instance") == thin and o.get("layer")
                    for o in (objs[other]["geometry"].get("architecture") or {}).get(
                        "libraryOmissions", []
                    )
                ):
                    from .primary_carry import prisms

                    boxes = list(prisms(mesh, vertices[thin]))
                closed = parts(other)  # A second thin object remains unverified.
                closed_bounds = part_bounds(other)
                if len(boxes) > 1:
                    # A material batch can contain a whole storey. Break it into
                    # solids so a shared support plane is tested at the normal tolerance.
                    closed = [
                        component for part in closed for component in part.decompose()
                    ]
                    require(
                        closed
                        and all(
                            p.volume() > 0 and p.status() == mf.Error.NoError
                            for p in closed
                        ),
                        "分体支承无法判定",
                    )
                    closed_bounds = np.asarray([p.bounding_box() for p in closed])
                for low, high in boxes:
                    prism = mf.Manifold.cube(tuple(high - low)).translate(tuple(low))
                    require(
                        prism.status() == mf.Error.NoError and not prism.is_empty(),
                        "薄面干涉无法判定",
                    )
                    for part, row in zip(closed, closed_bounds, strict=True):
                        if not overlap((low, high), (row[:3], row[3:])):
                            continue
                        clip = part ^ prism
                        require(
                            clip.status() == mf.Error.NoError and clip.is_empty(),
                            "薄面干涉无法判定",
                        )
                evidence.append(
                    dict(
                        rule="external_prism_clear",
                        **({"shells": len(boxes)} if len(boxes) > 1 else {}),
                        object=thin,
                        other=other,
                        parts=len(closed),
                        frame=frame,
                        toleranceM=1e-7,
                    )
                )
                return False
            # Large terrain/bridge meshes contain many distant closed components.
            # Only disjoint component bounds are pruned; keep exact volume tests.
            if i in terrain:
                i, j = j, i
            a = part_bounds(i)
            rows = terrain_index(j).query(a) if j in terrain else None
            if rows == ():
                return False
            b = part_bounds(j, rows)
            left, right = parts(i), parts(j, rows)
            if len(a) > len(b):
                left, right, a, b = right, left, b, a
            for k, row in enumerate(a):
                mask = ((row[:3] < b[:, 3:]) & (b[:, :3] < row[3:])).all(axis=1)
                for n in np.flatnonzero(mask):
                    if (left[k] ^ right[n]).volume() > 1e-12:
                        return True
            return False

        key = None
        unchanged = frozenset()
        if memo:
            instances = _map_instances(objs, local, signatures)
            current = frozenset(instances.values())
            # Both endpoints must have passed together in ONE earlier scene.
            # A union of separate passes would hide new pairwise collisions.
            unchanged = max(
                (current & rows for _, rows in recent), key=len, default=frozenset()
            )
        elif cfg.get("generator") == "Urban-1" and len(bounds) > 100:
            key = city_geometry_key(objs, assets, local)
        if (not memo or len(unchanged) < len(bounds)) and (
            key is None or key not in tuple(_clear_city_geometry)
        ):
            for i, j in candidate_pairs(bounds):
                if memo and instances[i] in unchanged and instances[j] in unchanged:
                    continue
                if overlap(bounds[i], bounds[j]) and intersects(i, j):
                    raise Conflict("COLLISION", [i, j])
            if key is not None:
                _clear_city_geometry.append(key)
        connections = {}
        if cfg.get("generator") == "GameMap-1":
            from .game_map.proof import inspect as inspect_map

            connections["gameAccess"] = inspect_map(value, vertices, bounds=bounds)
            if memo and (not recent or current != recent[-1][1]):
                _clear_maps.append((frozenset(signatures.values()), current))
        if cfg.get("generator") == "Habitat-1":
            from .composition.habitat import inspect

            connections["pressureNetwork"] = inspect(value)
        if (
            cfg.get("generator") == "Compose-1"
            and isinstance(design := cfg["parametric"].get("design"), dict)
            and design.get("version") == "Skywalk-1"
        ):
            from .composition.skywalk import inspect

            connections["skywalks"] = inspect(value)
            initial = cfg["parametric"].get("initialLinks", [])
            require(
                all(
                    not original["clear"] or current["clear"]
                    for original, current in zip(
                        initial, connections["skywalks"], strict=True
                    )
                ),
                "局部修改阻断原有跨楼步廊",
            )
        return dict(
            **connections,
            frame=frame,
            units=UNITS,
            bounds={k: np.round(v, 6).tolist() for k, v in bounds.items()},
            checks=evidence,
            collision="pass",
            mounts=sorted(mounted),
        )


def project(value, header, candidate=None, select=True):
    from .retrofit import walking

    s = value.data
    matrices = world(s)
    objects = []
    meshes = {}
    textures = {}
    for o in s["objects"]:
        if ref := o["assetRef"]:
            colors = o["geometry"].get("partColors", {})
            slots = list(o["materialSlots"])
            source = value.assets[ref].mesh
            if colors:
                ref = ref + "@" + o["id"]
            if ref not in meshes:
                mesh = meshes[ref] = dict(source, meshId=ref)
                if colors:
                    mesh["parts"] = [dict(p) for p in source["parts"]]
                    for part in mesh["parts"]:
                        if key := colors.get(str(part["first"])):
                            if key not in slots:
                                slots.append(key)
                            part["slot"] = slots.index(key)
                recipe = o["geometry"].get("architecture")
                if recipe and "components" not in mesh:
                    from . import components

                    try:
                        tree = components.binding(components.restore(recipe), mesh)
                        components.validate(tree, len(mesh["indices"]))
                        mesh["components"] = tree
                    except (Invalid, KeyError, TypeError, IndexError):
                        mesh["componentDiagnostic"] = (
                            "旧网格与配方无法逐件对应，仅支持整体查看"
                        )
                elif (
                    not recipe
                    and len(mesh["parts"]) > 1
                    and (
                        o["kind"] not in ("wall", "floor")
                        or s["settings"].get("generator") == "Compose-1"
                    )
                ):
                    from .components import mesh_tree

                    mesh["components"] = mesh_tree(mesh)
            objects.append(
                dict(
                    objectId=o["id"],
                    meshId=ref,
                    **walking(o),
                    materialIds=slots,
                    worldMatrix=matrices[o["id"]].flatten("F").tolist(),
                    selectable=select
                    and (
                        o["kind"] not in ("wall", "floor")
                        or s["settings"].get("generator") == "Compose-1"
                    ),
                )
            )
    materials = []
    for m in s["materials"]:
        for tex in sorted(material_images(m)):
            a = value.assets[tex]
            textures[tex] = dict(
                textureId=tex,
                mimeType=a.record()["mediaType"],
                dataBase64=base64.b64encode(a.data).decode(),
            )
        materials.append(dict(m, materialId=m["id"]))
    xyz = np.vstack(
        [
            points(
                matrices[i["objectId"]],
                np.reshape(meshes[i["meshId"]]["positions"], (-1, 3)),
            )
            for i in objects
        ]
    )
    center = (xyz.min(0) + xyz.max(0)) / 2
    radius = max(0.1, np.linalg.norm(np.ptp(xyz, axis=0)) * 0.5)
    center[2] -= radius * 0.052
    eye = center + np.array([0.9, -1.86, 1.02]) * radius
    cfg = s.get("settings", {})
    kind = cfg.get("parametric", {}).get("plan", {}).get("kind")
    fov = 0.87
    hall = (
        (kind == "compose" and cfg["parametric"]["plan"]["environment"] == "indoor")
        or kind == "hall"
        or (cfg.get("generator") == "Showcase-1" and "case" in cfg["counts"])
    )
    if (
        cfg.get("generator") == "OpenLand-1"
        and cfg["parametric"]["plan"].get("water") == "stream"
    ):
        # Look along the water. A low cross-valley view hides the channel behind the near slope.
        along_x = cfg["parametric"]["plan"]["axis"] == "x"
        eye = (
            center
            + np.array([1.77, -0.40, 1.49] if along_x else [0.40, -1.77, 1.49]) * radius
        )
    if kind == "urban":
        eye = center + np.array([0.67, -1.47, 0.94]) * radius
        center[2] = cfg["sizeM"][2] * 0.21
        fov = 0.88
    if hall:
        size = np.asarray(cfg["sizeM"])
        eye = size * [0.5, 0.091, 0.15]
        center = size * [0.5, 0.70, 0.36]
        fov = 1.12
        if kind == "compose":
            eye = size * [0.5, -0.14, 0]
            eye[2] = min(1.60, size[2] * 0.58)
            center = size * [0.5, 0.60, 0]
            center[2] = min(1.08, size[2] * 0.35)
    stage = {}
    if cfg.get("generator") == "GameMap-1":
        game = cfg["gameMap"]
        stage = dict(gameMap=game, presentation="site", stageDirection=[0.54, -1, 0.63])
    if kind == "compose":
        from .composition.camera import stage as compose_stage

        stage = compose_stage(cfg["parametric"])
    return dict(
        format="Preview-1",
        **stage,
        projectId=header["projectId"],
        revision=header["revision"],
        candidateId=candidate,
        snapshotId=uid(),
        units=UNITS,
        axes=AXES,
        objects=objects,
        meshes=list(meshes.values()),
        materials=materials,
        textures=list(textures.values()),
        **(dict(presentation="room" if hall else "site") if kind == "compose" else {}),
        **(
            {"lighting": "reading"}
            if hall
            else {"lighting": cfg["lighting"]}
            if cfg.get("lighting") in ("night", "dusk", "dawn")
            else {}
        ),
        camera=dict(
            eye=eye.tolist(),
            target=center.tolist(),
            up=[0, 0, 1],
            near=0.01,
            far=float(radius * 100),
            fovY=fov,
        ),
    )
