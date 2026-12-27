"""User-visible changes derived from the retained WIR-C2 objects and meshes."""

from bisect import bisect_right
from collections import Counter
from math import dist

from ..components import NAMES
from ..finish_brief import label
from ..scene import table


def surfaces(value, obj):
    """Resolve overrides and mesh slots by persistent component path when present."""
    mesh = value.assets[obj["assetRef"]].mesh
    parts = mesh["parts"]
    overrides = obj["geometry"].get("partColors", {})

    def finish(part):
        return overrides.get(str(part["first"]), obj["materialSlots"][part["slot"]])

    tree = mesh.get("components")
    if tree and obj["geometry"].get("architecture"):
        offsets = [p["first"] for p in parts]
        names = {r["id"]: NAMES.get(r["kind"], r["name"]) for r in tree["nodes"]}
        return {
            key: (
                names.get(key, key),
                finish(parts[bisect_right(offsets, span[0]) - 1]),
            )
            for key, span in tree["spans"].items()
        }
    return {
        i: (NAMES.get(p["name"], p["name"]), finish(p)) for i, p in enumerate(parts)
    }


def describe(before, candidate):
    if not before or not candidate.edit_target:
        return None
    after = candidate.value
    left, right = table(before.data["objects"]), table(after.data["objects"])
    changes = Counter()
    changed_items = 0
    support_refs = 0
    focus = None
    for key in candidate.recent:
        old = left.get(key)
        new = right.get(key)
        item = new or old
        if not old or not new:
            if item["assetRef"]:
                changes[("新增 " if new else "移除 ") + item["name"]] += 1
                changed_items += 1
                if new:
                    focus = key
            continue
        if (
            after.support_refresh
            and key != candidate.edit_target
            and new["geometry"].get("external")
        ):
            support_refs += 1
            continue
        changed_items += 1
        previous, current = old["transform"], new["transform"]
        name = item["name"]
        n = len(changes)
        if previous["translationM"] != current["translationM"]:
            length = dist(previous["translationM"], current["translationM"])
            changes[f"{name} · 平移 {length:.3f} m"] += 1
        if previous["rotationXyzw"] != current["rotationXyzw"]:
            changes[name + " · 旋转"] += 1
        if previous["scale"] != current["scale"]:
            changes[name + " · 缩放"] += 1
        if not item["assetRef"] or not old["assetRef"]:
            continue
        if new["geometry"].get("external"):
            changes[name + " · 更新外部实例"] += 1
            continue
        first, last = surfaces(before, old), surfaces(after, new)
        for part in first.keys() & last.keys():
            title, material = last[part]
            prior = first[part][1]
            if material != prior:
                part_name = title if any(ord(x) > 127 for x in title) else name
                changes[f"{part_name} · {label(prior)} → {label(material)}"] += 1
        if first.keys() != last.keys():
            added = len(last.keys() - first.keys())
            lost = len(first.keys() - last.keys())
            if added:
                changes[f"{name} · 新增 {added} 个构件"] += 1
            if lost:
                changes[f"{name} · 移除 {lost} 个构件"] += 1
        elif old["assetRef"] != new["assetRef"] and len(changes) == n and first == last:
            changes[name + " · 几何调整"] += 1
    lines = [
        message + (f" × {count}" if count > 1 else "")
        for message, count in changes.most_common(16)
    ]
    return dict(
        lines=lines,
        affected=changed_items,
        refreshes=support_refs,
        otherTypes=max(0, len(changes) - len(lines)),
        focus=focus,
    )
