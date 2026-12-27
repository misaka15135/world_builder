"""SupportFrame-1. Bind a selected free rectangle to a Portable-1/2 source.

Building ENU, metres. Site and sample share axes but not their XY origins.
"""

from copy import deepcopy

import numpy as np

from . import (
    access,
    assembly,
    assembly_draft,
    assembly_faces,
    components,
    content_evidence,
    geometry_bridge,
    portable,
    responsibility,
    sample_tools,
)
from .common import canonical, digest, require

VERSION = "SupportFrame-1"


def _selection(c, boxes, support, key, source_hash):
    """Derive the same frame before and after adding just the selected sample."""
    require(isinstance(support, str) and support in boxes, "未找到选中的支承面路径")
    group = support.rpartition("/")[0]
    frames = access.fronts(c)
    base = boxes[support]
    require(responsibility.horizontal(base, support, frames), "支承面或使用朝向失效")
    front = frames[group]
    sites = portable.rects(boxes, support, front)
    require(isinstance(key, str) and key in sites, "原支承面没有所选空区")
    site = sites[key]
    w, d, h = site["limitM"]
    origin = portable.support_origin(base)
    delta = assembly_faces.local_point(site["centerM"], origin, portable.WALL[front])
    # Include exact leaf paths and cells. A label or the bounds of one leaf
    # cannot distinguish a replacement with the same footprint.
    context = [
        [path, cell]
        for path, cell in zip(c.index.paths, c.cells, strict=True)
        if path in boxes
    ]
    return dict(
        version=VERSION,
        units="m",
        axes="building ENU, site/sample XYZ right back up",
        sourceAssetHash=source_hash,
        contextHash=digest(
            canonical(
                [source_hash, support, key, c.size, c.index.nodes[group], context]
            )
        ),
        support=support,
        front=front,
        supportBoxM=base,
        supportOriginM=origin,
        priorTouch=sorted(content_evidence.contacts(boxes, support)),
        siteId=key,
        siteOriginM=site["centerM"],
        siteInSupportM=[round(v, 6) for v in delta],
        limitM=site["limitM"],
        siteBoundsM=[-w / 2, -d / 2, 0, w / 2, d / 2, h],
    )


def select(base, support, site_id):
    """Bind an explicit choice from portable.rects. Never rank or move a site."""
    c, asset = base[:2]
    return _selection(c, access.geometry(c, asset), support, site_id, asset.id)


def _source(c, support):
    group = support.rpartition("/")[0]
    room = group.rpartition("/")[0]
    kits = [
        r["portableKit"]
        for r in c.subdivision["level1"]
        if r["id"] == room and "portableKit" in r
    ]
    require(len(kits) == 1, "所选支承面缺少唯一主样件")
    kit = kits[0]
    require(len(kit["placements"]) == 1, "须在主样件上核对选区")
    _, place, paths = next(portable.addresses(kit))
    require(
        place["support"] == support and paths == kit["sourcePaths"],
        "样件和选中支承面不属于同一实例",
    )
    return kit, place, paths


def _authored(mounts, kit, limit, parts):
    """Compare the E-selected rows to measured boxes in site coordinates."""
    rows, radial = sample_tools.expand(mounts, limit=limit)
    require(
        geometry_bridge.external(mounts) == kit.get("supportBridge"),
        "零号桥接的原稿与已存双端引用不符",
    )
    state, _, _ = assembly_draft.inspect(rows, dict(limitM=limit), assembly.MATERIALS)
    require(
        state["valid"] and len(parts) == len(rows) and radial == kit["roundParts"],
        "原装配行与实测件数、轮廓或可用范围不符",
    )
    bridges = []
    for row, part, body in zip(mounts, parts, state["bodies"], strict=True):
        i = part["id"]
        expanded = rows[i - 1]
        require(
            expanded[1:3] == [part["parent"], part["face"]]
            and expanded[-1] == part["material"]
            and all(
                abs(a - b) <= 3e-5 for a, b in zip(body["boundsM"], part["siteBoundsM"])
            ),
            f"第{i}件实测贴面、材质或选区坐标与原稿不符",
        )
        part["operation"] = {6: "bridge", 8: "cylinder", 9: "block"}[len(row)]
        if part["operation"] == "bridge":
            bridge = geometry_bridge.measure(
                [p["localM"] for p in parts],
                i,
                row[1],
                row[3],
                parts[row[1] - 1]["face"],
                part["face"],
            )
            part["attachedTo"] = bridge["arms"]
            bridges.append(bridge)
    return bridges


def _on_face(triangles, axis, point):
    """Test just the declared contact centre against coplanar mesh triangles."""
    plane = np.all(np.abs(triangles[:, :, axis] - point[axis]) <= 3e-6, axis=1)
    vectors = np.delete(triangles[plane] - point, axis, axis=2)
    x, y = vectors[:, :, 0], vectors[:, :, 1]
    cross = x * np.roll(y, -1, axis=1) - y * np.roll(x, -1, axis=1)
    inside = (cross >= -1e-12).all(1) | (cross <= 1e-12).all(1)
    return np.any(inside & (np.abs(cross.sum(1)) > 1e-12))


def _contacts(part, wall, paths, boxes, triangles):
    """One building ENU witness per declared end, or null if unconfirmed."""
    normal = assembly_faces.normal(wall, part["face"])
    axis = next(k for k, v in enumerate(normal) if v)
    path = part["path"]
    box = boxes[path]
    results = []
    for end, parent in enumerate(part["attachedTo"] or [0]):
        base = paths[parent]
        low = (normal[axis] > 0) != bool(end)
        point = [(box[k] + box[k + 3]) / 2 for k in range(3)]
        point[axis] = box[axis if low else axis + 3]
        confirmed = (
            abs(point[axis] - boxes[base][axis + 3 if low else axis]) <= 3e-6
            and _on_face(triangles[path], axis, point)
            and _on_face(triangles[base], axis, point)
        )
        results.append(
            dict(
                parent=parent,
                pointBuildingM=[round(v, 9) for v in point] if confirmed else None,
            )
        )
    return results


def feedback(built, selection, mounts=None):
    """Recheck the selected support and reverse-map measured leaves after build/reopen.

    Without the authored rows, report only attachments explicitly stored in WIR.
    """
    c, asset = built[:2]
    require(
        isinstance(selection, dict)
        and selection.get("version") == VERSION
        and isinstance(selection.get("sourceAssetHash"), str)
        and isinstance(selection.get("support"), str),
        "缺少有版本的支承面选区",
    )
    support = selection["support"]
    kit, place, paths = _source(c, support)
    boxes = access.geometry(c, asset)
    prior = {p: box for p, box in boxes.items() if p not in paths}
    current = _selection(
        c, prior, support, selection.get("siteId"), selection["sourceAssetHash"]
    )
    require(
        canonical({k: selection.get(k) for k in current}) == canonical(current)
        and place["front"] == current["front"],
        "支承面、朝向、源场景或可用范围变化，请重新选区",
    )
    # Keep the original survey precision for comparing site IDs above. Resolve
    # contact planes from the actual bound vertices, not the rounded survey.
    mesh = asset.mesh
    spans = components.binding(c, mesh)["spans"]
    xyz = np.asarray(mesh["positions"]).reshape(-1, 3)
    bound = [support, *paths]
    triangles = {}
    for path in bound:
        start, count = spans[path]
        vertices = xyz[mesh["indices"][start : start + count]]
        triangles[path] = vertices.reshape(-1, 3, 3)
        boxes[path] = [*vertices.min(0).tolist(), *vertices.max(0).tolist()]
    origin = portable.origin(place, boxes[support])
    wall = portable.WALL[place["front"]]
    delta = assembly_faces.local_point(origin, current["siteOriginM"], wall)
    parts = content_evidence.measured_parts(built, kit, paths, place, boxes)
    touched = content_evidence.contacts(boxes, support)
    limit = current["siteBoundsM"]
    for path, part in zip(paths, parts, strict=True):
        cell = part["localM"]
        bounds = assembly_faces.bounds([cell[k] + delta[k] for k in range(3)], cell[3:])
        require(
            all(
                limit[k] - 3e-5 <= bounds[k] and bounds[k + 3] <= limit[k + 3] + 3e-5
                for k in range(3)
            ),
            f"{path} 越出所选空区",
        )
        part.update(
            path=path,
            siteBoundsM=bounds,
            touchesSupport=path in touched,
            operation=None,
            attachedTo=[part["parent"]] if part["parent"] else [],
        )
    require(
        all(p["touchesSupport"] for p in parts if not p["parent"]),
        "底件没有直接接触所选支承面",
    )
    bridges = []
    if mounts is not None:
        bridges = _authored(mounts, kit, current["limitM"], parts)
    elif "supportBridge" in kit:
        bridge = geometry_bridge.check_roots(
            kit["parts"],
            kit["roundParts"],
            kit["supportBridge"],
            [p["localM"] for p in parts],
        )
        parts[bridge["link"] - 1].update(operation="bridge", attachedTo=bridge["arms"])
        bridges.append(bridge)
    for part in parts:
        part["meshContacts"] = _contacts(part, wall, bound, boxes, triangles)
    return dict(
        deepcopy(selection),
        assetHash=asset.id,
        mountsHash=digest(canonical(mounts)) if mounts is not None else None,
        sampleOriginM=[round(v, 6) for v in origin],
        sampleInSiteM=[round(v, 6) for v in delta],
        parts=parts,
        bridges=bridges,
    )
