"""VisionContent-3. Bound WIR-C2 contacts and projections, ENU m, HFOV degrees, xy px."""

from collections import Counter

import numpy as np

from . import sight, vision_points


def top_mask(mask, path, sample, camera):
    """Intersect visible carrier pixels with its highest horizontal triangles."""
    eye, aim, hfov = camera
    mesh = sample[3].get(path)
    empty = np.zeros_like(mask, dtype=bool)
    if mesh is None:
        return empty
    part, tri, colors = mesh
    z = tri[:, :, 2]
    if not z.size or eye[2] <= z.max():
        return empty
    top = (z.max() - z < 2e-5).all(axis=1)
    if not top.any():
        return empty
    _, ids = sight.raster(
        [(part, tri[top], colors[top])], eye, aim, mask.shape[1], hfov
    )
    return (ids != 0) & (mask == 0)


def mark_top(result, tops):
    if result.get("hit") == 0:
        x, y = result["xy"]
        result["onTop"] = bool(tops[result["view"] - 1][y, x])


def projection(mask, number, leaf, sample, camera):
    """Count actual foreground on the same leaf's isolated in-frame footprint."""
    eye, aim, hfov = camera
    _, solo = sight.raster([leaf], eye, aim, mask.shape[1], hfov)
    projected = int(np.count_nonzero(solo))
    covered = int(np.count_nonzero(sample[1][(solo != 0) & (mask != number)]))
    edge = bool(solo[[0, -1], :].any() or solo[:, [0, -1]].any())
    return projected, covered, edge


def zero_parts(mask, paths, sample, camera):
    """Only isolate IDs absent from the full raster. Never infer absence from zero."""
    rows = []
    present = set(np.unique(mask))
    for number, path in enumerate(paths, 1):
        if number in present:
            continue
        rows.append(
            [number, *projection(mask, number, sample[3][path], sample, camera)]
        )
    return rows


def scope(paths, touch):
    """An empty local binding is weaker than a measured lack of contacts."""
    if paths:
        return "bound"
    return "noDirectContact" if touch == [] else "unbound"


def veto(views, masks, paths, samples):
    """Retain the original all-hidden rejection with evidence before any Q call."""
    failures = {}
    for name, view in views.items():
        if view["supportPx"] and sum(view["partPx"]):
            continue
        zero = zero_parts(masks[name], paths, samples[name], view["cameraMdeg"])
        failures[name] = dict(
            carrierHidden=not view["supportPx"],
            zero=zero,
            occluded=[i for i, n, covered, _ in zero if n and n == covered],
            unresolved=[i for i, n, covered, _ in zero if not n or n != covered],
        )
    return failures


def classify(result, presence):
    """Check explicit Q claims within this carrier and this particular frame."""
    kind, state, ids = (result[k] for k in ("kind", "claim", "ids"))
    if state == "occluded":
        rows = presence["zero"][result["view"] - 1]
        row = next((r for r in rows if r[0] == ids[0]), None)
        if not row:
            return dict(result, basis="该图仍有该件可见像素")
        _, projected, covered, edge = row
        if not projected:
            return dict(result, basis="单件无画内投影，不能确认遮挡或缺失")
        if projected != covered:
            return dict(result, basis="投影未被其他实物完整覆盖")
        return dict(
            result,
            state="occluded",
            basis="仅画内投影被其他实物全部覆盖" + ("，触及画框" if edge else ""),
        )
    if result.get("hit") != 0:
        return dict(result, basis="未命中承托面")
    if not result.get("onTop"):
        return dict(result, basis="仅命中承托实体，未确认上表面")
    if "conflict" in result:
        return dict(result, basis="承托面点位目测色与实测不符")
    if kind == "carrier":
        return dict(result, state="seen", basis="点位命中承托实体上表面")
    if presence["scope"] == "noDirectContact":
        return dict(result, state="missing", basis="仅该承托面无实测直接接触件")
    return dict(result, basis="已有绑定或接触未排除，不能断言无件")


def hit_class(result):
    if "hit" not in result:
        return "unlocated"
    if result["hit"] > 0:
        return "part"
    if result["hit"] == 0:
        return "carrier"
    if "neighbor" not in result:
        return "unlocated"
    return "neighbor" if result["neighbor"] else "background"


def rejected(index, row, pair, samples, count):
    """Keep bounded source claims for diagnosis without granting them feature status."""
    result = dict(index=index, basis="特征字段或组合无效")
    if not isinstance(row, dict):
        return result
    for key in ("kind", "state", "reason"):
        if isinstance(row.get(key), str):
            result[key if key != "state" else "claim"] = row[key][:180]
    ids, view = row.get("ids"), row.get("view")
    if isinstance(ids, list) and all(type(i) is int for i in ids):
        result["ids"] = ids[:2]
        if not ids:
            result["basis"] = "该特征缺少有效件号"
        elif any(i < 1 or i > count for i in ids):
            result["basis"] = "件号超出实发清单"
        elif row.get("state") == "occluded" and row.get("xy") is not None:
            result["basis"] = "整件遮挡不得以其他表面点代指"
    if type(view) is int and view in (1, 2):
        result["view"] = view
        result.update(
            vision_points.locate(pair[view - 1], row.get("xy"), samples[view - 1])
        )
    else:
        result["basis"] = "图号无效"
    return result


def summarize(presence, features, refused, count):
    """Separate point provenance from the validity of an observation."""
    covered = set()
    for row in features:
        if row["state"] in ("seen", "missing"):
            covered.update(row["ids"])
    for row in features + refused:
        row["hitClass"] = hit_class(row)
    presence.update(
        rejectedHits=dict(Counter(row["hitClass"] for row in refused)),
        unresolvedIds=[n for n in range(1, count + 1) if n not in covered],
    )
