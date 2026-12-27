"""VisionContent-2. Anonymous hits on the current WIR mesh, ENU m and image pixels."""

import numpy as np

from . import content_evidence as evidence
from . import sight


def stacked(boxes, point, direct):
    """Append same-component contacts upwards. Never renumber the original roots."""
    group = point.rpartition("/")[0]
    local = {p: b for p, b in boxes.items() if p.rpartition("/")[0] == group}
    paths = list(direct)
    numbers = {p: i for i, p in enumerate(paths, 1)}
    parents = {}
    # Increasing top Z prevents cycles. An upper leaf may rest on multiple parents.
    for i, path in enumerate(paths, 1):
        for p in evidence.contacts(local, path):
            if p == point or local[p][5] <= local[path][5]:
                continue
            if p not in numbers:
                paths.append(p)
                numbers[p] = len(paths)
                parents[numbers[p]] = []
            if numbers[p] in parents:
                parents[numbers[p]].append(i)
    return paths, parents


def valid_point(xy, mask):
    return (
        isinstance(xy, list)
        and len(xy) == 2
        and all(type(v) is int and 0 <= v < n for v, n in zip(xy, mask.shape[::-1]))
    )


def locate(mask, xy, sample=None):
    """Do not snap an uncertain point to a named or nearby leaf."""
    if not valid_point(xy, mask):
        if isinstance(xy, list) and len(xy) == 2 and all(type(n) is int for n in xy):
            return dict(xy=xy)
        return {}
    x, y = xy
    hit = int(mask[y, x])
    result = dict(xy=xy, hit=hit)
    if sample is not None:
        rgb, ids, sources, _ = sample
        result["rgb"] = rgb[y, x].tolist()
        if hit == -1:
            result["neighbor"] = sources[ids[y, x]]
    return result


def coverage(mask, number, path, sample, pose):
    """Compare the visible fragments with the same leaf alone inside this frame."""
    eye, aim, hfov = pose
    _, single = sight.raster([sample[3][path]], eye, aim, sight.WIDTH, hfov)
    edge = bool(single[[0, -1], :].any() or single[:, [0, -1]].any())
    return [int(np.count_nonzero(mask == number)), int(single.sum()), edge]


def focus(request, order, masks, samples, count):
    """Bind one Q-selected point or one existing ID. Do not infer a preferred target."""
    if request is None:
        return dict(status="notRequested")
    if not isinstance(request, dict):
        return dict(status="invalid")
    stop = request.get("stop")
    if set(request) == {"stop"} and isinstance(stop, str) and stop.strip():
        return dict(status="declined", reason=stop[:180])
    view, xy, number, reason = (request.get(k) for k in ("view", "xy", "id", "reason"))
    if not (
        type(view) is int
        and view in (1, 2)
        and isinstance(reason, str)
        and reason.strip()
    ):
        return dict(status="invalid")
    name = order[view - 1]
    result = dict(status="invalid", view=view, reason=reason[:180])
    if type(number) is int:
        result["id"] = number
    if xy is not None:
        result.update(locate(masks[name], xy, samples[name]))
        if "hit" not in result:
            return result
        if number is None or (type(number) is int and number == 0):
            number = result["hit"]
        if number != result["hit"]:
            return dict(result, status="conflict")
    if type(number) is not int or not 1 <= number <= count:
        return result
    return dict(result, status="requested", target=number)
