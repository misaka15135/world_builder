"""AssetContact-1. Diagnostic evidence after a failed solid check. Never acceptance."""

import manifold3d as mf
import numpy as np

from .common import AXES, UNITS, Invalid, canonical, digest
from .scene import overlap, points, solids, table, world

VERSION = "AssetContact-1"
EPS = 1e-7


class UnverifiedContact(Invalid):
    def __init__(self, detail):
        self.detail = detail
        super().__init__(
            "薄面干涉无法判定。试放退回。" + detail["finding"] + "。" + detail["retry"]
        )


def _probe(solid, probe, tri, root):
    clipped = solid ^ probe
    if clipped.status() != mf.Error.NoError:
        return dict(status="unresolved")
    if clipped.is_empty():
        return dict(status="disjoint")
    bounds = np.asarray(clipped.bounding_box()).reshape(2, 3)
    low, high = bounds
    data = dict(clipBoundsRootM=bounds.tolist())
    if np.any(high - low <= EPS):
        return dict(data, status="boundaryBand")
    # A vertex or triangle centroid strictly inside a closed part proves penetration.
    # Never infer it from a nonempty clipped box or infer safety from absent samples.
    mask = ((tri.max(1) >= low - EPS) & (tri.min(1) <= high + EPS)).all(1)
    rows = np.flatnonzero(mask)
    data["possibleTriangles"] = len(rows)
    if not len(rows):
        return dict(data, status="disjointTriangleBounds")
    for block in range(0, len(rows), 8192):
        indices = rows[block : block + 8192]
        group = tri[indices]
        samples = np.concatenate([group, group.mean(1, keepdims=True)], axis=1)
        inside = ((samples > low + EPS) & (samples < high - EPS)).all(2)
        pairs = np.argwhere(inside)
        if not len(pairs):
            continue
        for a, b in pairs[
            np.linspace(0, len(pairs) - 1, min(8, len(pairs))).astype(int)
        ]:
            point = samples[a, b]
            cube = mf.Manifold.cube((2e-6,) * 3, center=True).translate(tuple(point))
            rest = cube - solid
            if rest.status() == mf.Error.NoError and rest.is_empty():
                return dict(
                    data,
                    status="surfaceInsideSolid",
                    witnessWorldM=points(root, point).tolist(),
                    triangle=int(indices[a]),
                    sample=["v0", "v1", "v2", "centroid"][b],
                    halfWidthM=1e-6,
                )
        break
    if len(rows) <= 16:
        for face in tri[rows]:
            n = np.cross(face[1] - face[0], face[2] - face[0])
            if np.linalg.norm(n) < 1e-12:
                break
            delta = n * (1e-6 / np.linalg.norm(n))
            prism = mf.Manifold.hull_points(np.vstack((face - delta, face + delta)))
            if prism.status() != mf.Error.NoError or prism.is_empty():
                break
            contact = solid ^ prism
            if contact.status() != mf.Error.NoError or not contact.is_empty():
                break
        else:
            return dict(
                data,
                status="disjointPrisms",
                halfThicknessM=1e-6,
                triangles=rows.tolist(),
            )
    return dict(data, status="unresolved")


def _neighbor(name, mesh, xyz, probe, tri, root):
    row = dict(objectId=name)
    if mesh.get("thin") or len(mesh["parts"]) > 128:
        return dict(row, status="unresolved")
    checks = []
    for slot, g in enumerate(solids(mesh, xyz)):
        info = _probe(g, probe, tri, root)
        if info["status"] != "disjoint":
            checks.append(
                dict(info, partIndex=slot, indexFirst=mesh["parts"][slot]["first"])
            )
        if info["status"] == "surfaceInsideSolid":
            return dict(row, status=info["status"], checks=checks[-4:])
    status = (
        "unresolved"
        if any(c["status"] == "unresolved" for c in checks)
        else "boundsOnly"
    )
    return dict(row, status=status, checks=checks[:4], checkedParts=len(mesh["parts"]))


def diagnose(value, key, site):
    data = value.data
    objs = table(data["objects"])
    obj = objs[key]
    transforms = world(data)
    root = transforms[data["rootId"]]
    inverse = np.linalg.inv(root)
    mesh = value.assets[obj["assetRef"]].mesh
    xyz = points(transforms[key], np.reshape(mesh["positions"], (-1, 3)))
    local = points(inverse, xyz)
    low, high = local.min(0), local.max(0)
    bounds = (low, high)
    ext = obj["geometry"]["external"]
    result = dict(
        version=VERSION,
        units=UNITS,
        axes=AXES,
        code="THIN_UNVERIFIED",
        accepted=False,
        sourceScene=site["scene"],
        trialScene=digest(canonical(data)),
        rootId=data["rootId"],
        target=key,
        meshId=obj["assetRef"],
        revision=ext["revision"]["version"],
        support=ext["support"],
        bottomGapM=float(xyz[:, 2].min() - site["zM"]),
        bottomSamples=int((np.abs(xyz[:, 2] - site["zM"]) <= 1e-6).sum()),
        toleranceM=EPS,
        bottomToleranceM=1e-6,
        limits="仅诊断当前试放件。根坐标系包络裁剪缩小检查范围，内部见证点来自实物三角面。未发现穿插不证明安全或稳定。",
    )
    neighbors = []
    constraints = [
        zone["id"]
        for zone in data["constraints"]
        if overlap(bounds, (np.array(zone["minM"]), np.array(zone["maxM"])))
    ]
    skipped = 0
    if (
        mesh.get("thin")
        and len(mesh["indices"]) <= 1500000
        and np.all(high - low > EPS)
    ):
        probe = mf.Manifold.cube(tuple(high - low)).translate(tuple(low))
        tri = local[np.reshape(mesh["indices"], (-1, 3))]
        for name, other in objs.items():
            if name == key or not other["assetRef"]:
                continue
            m = value.assets[other["assetRef"]].mesh
            other_xyz = points(
                inverse @ transforms[name], np.reshape(m["positions"], (-1, 3))
            )
            if not overlap(bounds, (other_xyz.min(0), other_xyz.max(0))):
                continue
            if len(neighbors) >= 8 or len(m["indices"]) > 900000:
                skipped += 1
                continue
            neighbors.append(_neighbor(name, m, other_xyz, probe, tri, root))
    else:
        skipped += 1
    states = {n["status"] for n in neighbors}
    if "surfaceInsideSolid" in states:
        finding = "试放三角面有采样点进入封闭实体"
        status = "surfaceInsideSolid"
    elif constraints or skipped or not neighbors or "unresolved" in states:
        finding = "薄面或采样证据不足，不能确认穿插"
        status = "unresolved"
    else:
        finding = "仅检出整件包络重叠或容差带接触，未证实穿插"
        status = "boundsOnly"
    return dict(
        result,
        status=status,
        finding=finding,
        neighbors=neighbors,
        constraints=constraints[:8],
        skipped=skipped,
        retry="可用 surfaces 和 headroom 复核支承片与上方占用，自选调整位置、方向、尺寸、更换实物或退回。必须重新试放验收",
    )
