"""FacadeVisibility-1. Opaque Mesh-1 projections, building ENU m, HFOV degrees."""

import numpy as np

from . import access, activity_space, components, facade_screen, facade_views, sight
from .common import Invalid, canonical, digest, require
from .facade_screen import ROOT
from .projection import raster
from .urban.observer import png

VERSION = "FacadeVisibility-1"
WIDTH = 480


def survey(built):
    """Rebind finished first-floor groups and actual opening bounds."""
    c, asset, slots = built[:3]
    mesh = asset.mesh
    require(asset.id == digest(canonical(mesh)), "网格摘要过期")
    require(
        all(
            0 <= p["slot"] < len(slots) and p["name"].split("/")[-1] == slots[p["slot"]]
            for p in mesh["parts"]
        ),
        "材质槽与实物不符",
    )
    boxes = access.geometry(c, asset)
    require(set(mesh["components"].get("spans", {})) == set(boxes), "实物路径已过期")
    groups = {}
    for room in sight.inventory(c):
        for group in room["groups"]:
            path = group["path"]
            parts = [boxes[c.index.paths[i]] for i in c.index.members(path)]
            if parts:
                groups[path] = dict(
                    group,
                    room=room["name"],
                    boundsM=[
                        *np.min(np.array(parts)[:, :3], axis=0).tolist(),
                        *np.max(np.array(parts)[:, 3:], axis=0).tolist(),
                    ],
                )
    holes = {}
    for name in facade_views.openings(c):
        path = ROOT + name + "/"
        left, right = sorted([boxes[path + "jamb1"], boxes[path + "jamb2"]])
        bottom = boxes[path + ("threshold1" if name == "door1" else "sill1")][5]
        top = min(
            boxes[path + k][2] for k in ("lintel1", "canopy1") if path + k in boxes
        )
        require(left[3] < right[0] and bottom < top, "实物开口无效")
        holes[name] = dict(
            path=path[:-1],
            xM=[left[3], right[0]],
            zM=[bottom, top],
            yM=max(left[4], right[4]),
        )
    return groups, holes, boxes


def approach(c, boxes, width):
    """Only the local entry sweep. No site, destination or accessibility claim."""
    result = dict(
        version=access.VERSION, widthM=width, heightM=access.HEIGHT, stepM=access.STEP
    )
    threshold = boxes[ROOT + "door1/threshold1"]
    slab = boxes.get("level1/slab1")
    if (
        not slab
        or abs(threshold[4] - slab[1]) > 2e-5
        or abs(threshold[5] - slab[5]) > 2e-5
    ):
        return dict(result, status="unverified", reason="门槛与楼板接合未证实")
    portals, _ = activity_space.openings(c, [], boxes.__getitem__)
    try:
        walk = access.entrance_walk(c, dict(measuredPortals=portals), boxes, width)
    except Invalid as exc:
        return dict(result, status="unverified", reason=str(exc)[:120])
    if not walk.entrance and (
        walk.start[0] - width / 2 < max(threshold[0], slab[0])
        or walk.start[0] + width / 2 > min(threshold[3], slab[3])
    ):
        return dict(result, status="unverified", reason="门槛或楼板未覆盖抽查宽度")
    return dict(
        result,
        status="blocked" if walk.entrance else "clear",
        blockers=walk.entrance[:8],
        fromM=walk.start,
        toM=[walk.start[0], float(walk.y[0])],
    )


def gate_mask(hole, pose):
    """A separate projection of the aperture plane. It never replaces target pixels."""
    x, u = hole["xM"]
    z, w = hole["zM"]
    y = hole["yM"]
    quad = np.array([[x, y, z], [u, y, z], [u, y, w], [x, y, w]])
    _, ids = raster(
        [(None, quad[[[0, 1, 2], [0, 2, 3]]], np.zeros((2, 3)))],
        *pose[:2],
        WIDTH,
        pose[2],
    )
    return ids > 0


def visible_parts(subject, pixels):
    """Nearest target leaves only, never credit a support to the work surface."""
    counts = np.bincount(pixels, minlength=len(subject) + 1)
    return sorted(
        ((subject[i - 1][0]["id"], int(n)) for i, n in enumerate(counts) if i and n),
        key=lambda pair: -pair[1],
    )[:5]


def other_openings(subject, silhouette, other, gates):
    """Assign only uniquely projected rays. Leave ambiguous edges unassigned."""
    unique = other & (sum(gates.values()) == 1)
    neighbors = {}
    for name, region in gates.items():
        seen = unique & region
        if seen.any():
            neighbors[name] = dict(
                visiblePx=int(seen.sum()),
                parts=visible_parts(subject, silhouette[seen]),
            )
    return neighbors, int((other & ~unique).sum())


def framing(subject, pose):
    """Check Mesh-1 leaf vertices against Projection-1 before depth or pixel sampling."""
    eye, aim, hfov = pose
    forward = np.subtract(aim, eye, dtype=float)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    # All three facade cameras face the street wall.
    right /= np.linalg.norm(right)
    basis = np.stack([right, np.cross(right, forward), forward], axis=1)
    slope = np.tan(np.radians(hfov / 2))
    report = dict(total=len(subject), partial=[], outside=[], uncertain=[])
    for part, triangles, _ in subject:
        x, y, z = ((triangles.reshape(-1, 3) - eye) @ basis).T
        w = z * slope
        h = w * round(WIDTH * 0.60) / WIDTH
        # Same perspective and 0.17 m near plane as projection.raster / clip.
        beyond = np.array([-w - x, x - w, -h - y, y - h, 0.17 - z]) > 1e-9
        if not beyond.any():
            continue
        if beyond.all(axis=1).any():
            status = "outside"
        elif (~beyond.any(axis=0)).any():
            status = "partial"
        else:
            # Triangles can cross the frame with no vertex inside it.
            status = "uncertain"
        report[status].append(part["id"])
    return report


def measure(built, selection, inventory):
    """Hide only the bound screen leaves for the control. Lock every other triangle."""
    c, asset, slots = built[:3]
    groups, holes, boxes = inventory
    target = selection["target"]
    hole = holes[selection["opening"]]
    require(groups[target]["boundsM"][1] > hole["yM"], "目标未处于所选立面内侧")
    # Arrival-1 also names some original members "fin". They are never a trial.
    blades = set(facade_screen.report(c)["paths"]) if c.frontage else set()
    require(bool(blades) == ("screen" in c.frontage), "窗翼实物不完整")
    # Sight-1 splits one root per call. Always identify facade blockers by
    # leaf, including when measuring an independently saved unscreened asset.
    individual = sight.partition(c, asset, slots, target, individual=True)
    subject = [
        piece for piece in individual if components.within(piece[0]["id"], target)
    ]
    require(subject, "目标实物已失效")
    pieces = sight.partition(c, asset, slots, ROOT.rstrip("/"), individual=True)
    ids = {p["id"] for p, _, _ in pieces}
    require(blades <= ids, "窗翼绑定不完整")
    poses = facade_views.poses_for(c, sum(hole["xM"]) / 2, selection["angleDeg"])
    cases = {"base": [piece for piece in pieces if piece[0]["id"] not in blades]}
    if blades:
        cases["proposal"] = pieces
    frames = {k: {} for k in cases}
    views = {}
    for key, pose in poses.items():
        _, silhouette = raster(subject, *pose[:2], WIDTH, pose[2])
        gates = {
            name: gate_mask(h, pose)
            for name, h in holes.items()
            if groups[target]["boundsM"][1] > h["yM"]
        }
        gate = gates.pop(selection["opening"])
        within = gate & (silhouette > 0)
        row = views[key] = dict(
            projectedPx=int((silhouette > 0).sum()),
            alignedPx=int(within.sum()),
            framing=framing(subject, pose),
        )
        for case, scene in cases.items():
            rgb, hit = raster(scene, *pose[:2], WIDTH, pose[2])
            labels = [""] + [part[0]["id"] for part in scene]
            visible = np.array([components.within(p, target) for p in labels])[hit]
            require(
                not np.any(visible & (silhouette == 0)), "目标组与逐件实物投影不一致"
            )
            blocked = np.bincount(hit[within & ~visible].ravel(), minlength=len(labels))
            blockers = sorted(
                ((labels[i], int(n)) for i, n in enumerate(blocked) if n and i),
                key=lambda pair: -pair[1],
            )
            picture = frames[case][key] = png(rgb)
            # Cyan belongs to the chosen opening, orange to the same subject elsewhere.
            mask = np.zeros_like(rgb)
            mask[visible & gate] = [0, 224, 255]
            mask[visible & ~gate] = [255, 145, 0]
            mask_image = frames[case][key + "-target"] = png(mask)
            other = visible & ~gate
            neighbors, unassigned = other_openings(subject, silhouette, other, gates)
            row[case] = dict(
                throughPx=int((visible & gate).sum()),
                elsewherePx=int(other.sum()),
                otherOpenings=neighbors,
                unassignedPx=unassigned,
                throughParts=visible_parts(subject, silhouette[visible & gate]),
                elsewhereParts=visible_parts(subject, silhouette[visible & ~gate]),
                blockers=blockers[:3],
                imageHash=digest(picture),
                maskHash=digest(mask_image),
            )
        if blades:
            row["lostThroughPx"] = (
                row["base"]["throughPx"] - row["proposal"]["throughPx"]
            )
            require(row["lostThroughPx"] >= 0, "同一网格增加遮挡后出现额外目标像素")
    entry = {
        case: approach(
            c,
            boxes
            if case == "proposal"
            else {p: b for p, b in boxes.items() if p not in blades},
            selection["widthM"],
        )
        for case in cases
    }
    evidence = dict(
        version=VERSION,
        assetHash=asset.id,
        target=groups[target],
        opening=hole,
        openings=holes,
        screenPaths=sorted(blades),
        widthPx=WIDTH,
        camerasMdeg=poses,
        entry=entry,
        views=views,
    )
    if "supplement" in selection:
        from . import facade_surface

        option = selection["supplement"]
        path = target + "/" + option["leaf"]
        final = next(reversed(cases))
        extra, images = facade_surface.observe(
            individual, path, c.size[1], option["turn"]
        )
        leaf = [p for p in subject if p[0]["id"] == path]
        for sample in extra["views"].values():
            sample["framing"] = framing(leaf, sample["cameraMdeg"])
        evidence["supplement"] = dict(extra, case=final)
        frames[final].update(images)
    return evidence, frames
