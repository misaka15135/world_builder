"""AssetNavigation-1. Successful scene pages, scoped to one reader and scene."""

from copy import deepcopy

from .common import canonical, digest

VERSION = "AssetNavigation-1"
PAGED = {"hosts", "leaves", "surfaces", "zones"}


def filters(params):
    result = {}
    for key, value in params.items():
        if key in ("reason", "offset", "tool", "draft") or value is None:
            continue
        if key == "contains" and isinstance(value, str):
            value = value.casefold()
            if not value:
                continue
        if key == "min_area_m2" and value == 0:
            continue
        if key in ("min_area_m2", "radius_m") and type(value) in (int, float):
            value = float(value) or 0.0
        if (
            key == "near_m"
            and isinstance(value, list)
            and all(type(x) in (int, float) for x in value)
        ):
            value = [float(x) or 0.0 for x in value]
        result[key] = value
    return result


class Navigation:
    def __init__(self):
        self.groups = {}
        self.recent = []
        self.repeats = 0

    def record(self, scene, order, page, *, available, remaining=None):
        name = order["tool"]
        params = filters(order)
        total = page["total"]
        key = digest(canonical([scene, name, params, total]))
        seen, visits = self.groups.setdefault(key, (set(), {}))
        start = page["offset"]
        end = start + len(page["items"])
        fresh = set(range(start, end)) - seen
        seen.update(fresh)
        visits[start] = visits.get(start, 0) + 1
        ranges = []
        for i in sorted(seen):
            if ranges and ranges[-1][1] == i:
                ranges[-1][1] += 1
            else:
                ranges.append([i, i + 1])
        unseen = ranges[0][1] if ranges and ranges[0][0] == 0 else 0
        no_progress = not fresh and (visits[start] > 1 or end > start)
        self.repeats += int(no_progress)
        result = dict(
            version=VERSION,
            scene=scene,
            tool=name,
            filters=params,
            rangeHalfOpen=[start, end],
            seenRangesHalfOpen=ranges,
            seenCount=len(seen),
            total=total,
            newCount=len(fresh),
            visitsAtOffset=visits[start],
            noProgress=no_progress,
            firstUnseenOffset=unseen if unseen < total else None,
        )
        self.recent = [r for r in self.recent if r[0] != key] + [
            (key, deepcopy(result))
        ]
        result["remainingAfter"] = remaining
        if no_progress:
            options = []
            if unseen < total:
                options.append("保留筛选并自行填写 offset 查看未读范围")
            if name == "leaves":
                options.append("可用 contains 或 near_m 和 radius_m 收窄范围")
            elif name == "surfaces":
                options.append("可用 path、contains 或 min_area_m2 收窄范围")
            if "scene_view" in available:
                options.append("可选 scene_view 自定目标、路径和机位核查")
            if "search" in available:
                options.append("可选 search 查库")
            if "stop" in available:
                options.append("可 stop 或 keep 未证实保留")
            result.update(
                options=options,
                note="此页没有新增条目，改变 reason 不会翻页。可说明复看依据继续查看。列表不证明细节。",
            )
        return result

    def summary(self):
        return dict(
            version=VERSION,
            noProgressCount=self.repeats,
            recent=deepcopy([x for _, x in self.recent[-3:]]),
        )
