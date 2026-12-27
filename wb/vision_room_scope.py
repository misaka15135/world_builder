"""VisionRoomScope-1. WIR-C2 floor follow-ups, local ENU m, HFOV degrees, pixels."""

from .common import canonical, digest
from .vision_rooms import ROOM

VERSION = "VisionRoomScope-1"


def owns(room, group):
    """Group names and human-readable labels are never addresses."""
    return (
        isinstance(room, str)
        and ROOM.fullmatch(room) is not None
        and isinstance(group, str)
        and group.rpartition("/")[0] == room
        and bool(group.rpartition("/")[2])
    )


def probe(reading, request, before, context, after, *, asset_hash, image_hashes):
    """Bind a synchronous FOLLOW reply to what Q actually received, before any merge."""
    room = request["id"]
    observation = context["observation"]
    groups = [g["path"] for g in observation["groups"]]
    pixels = observation.get("visiblePx", {})
    sent = [a["sent"] for a in reading["attempts"]]
    accepted = [
        row
        for a in reading["attempts"]
        if room in a["sent"]
        for row in a["accepted"].get(room, [])
    ]
    result = dict(
        version=VERSION,
        assetHash=asset_hash,
        source=reading["assetHash"],
        physicalHash=reading["physicalHash"],
        room=room,
        sent=sent,
        tool=request["tool"],
        groups=groups,
        imageHashes=list(image_hashes),
        observationHash=digest(canonical(observation)),
        visiblePx=pixels,
        applicable=False,
    )
    if (
        not asset_hash
        or reading["assetHash"] != asset_hash
        or observation.get("assetHash", asset_hash) != asset_hash
    ):
        return dict(result, state="stale")
    if (
        room != observation["id"]
        or room != before["id"]
        or context["activity"] != before["activity"]
        or request["tool"] != observation["tool"]
        or not groups
        or len(set(groups)) != len(groups)
        or not all(owns(room, path) for path in groups)
    ):
        return dict(result, state="foreign")
    if not accepted or room not in reading["expected"]:
        return dict(result, state="unsent")
    blind = [dict(id=room, observed="\n".join(r["observed"] for r in accepted))]
    if context["blind"] != blind or blind != [
        r for r in reading["uses"] if r["id"] == room
    ]:
        return dict(result, state="blindMismatch")
    result.update(blind=blind, before=before)
    if not reading["ready"]:
        return dict(
            result,
            state="pending",
            objections=[row for row in reading["objections"] if row["id"] == room],
        )
    if context.get("imageHashes", image_hashes) != image_hashes or len(image_hashes) > (
        1 if request["tool"] == "doorway" else 0
    ):
        return dict(result, state="imageMismatch")
    if request["tool"] == "doorway" and (
        set(pixels) != set(groups)
        or any(type(n) is not int or n < 0 for n in pixels.values())
    ):
        return dict(result, state="incomplete")
    path = after["path"]
    if not isinstance(path, str) or after["status"] not in (
        "uncertain",
        "supported",
        "conflict",
    ):
        return dict(result, state="invalid")
    if path and path not in groups:
        return dict(result, state="foreign")
    if after["status"] == "supported" and (
        not path or (request["tool"] == "doorway" and not pixels[path])
    ):
        return dict(result, state="unseen")
    # A negative or unresolved room reading may have no individual path.
    return dict(result, state="scoped", applicable=True, after=after)


def pending(local, built, *, support=None):
    """Carry the obligation forward. Reuse local reasons only on the owning draft."""
    c, asset = built[:2]
    query = local["query"]
    room = query["target"]
    prior = local["assessment"]
    proof = local.get("existing") or {}
    group = proof.get("choice", {}).get("path")
    result = dict(
        version=VERSION,
        quote=query["quote"],
        room=room,
        group=group,
        source=proof.get("assetHash"),
        assetHash=asset.id,
        sameSupport=False,
        reason="局部证据未绑定当前实物，原活动待复核",
    )
    if not proof:
        return dict(result, state="unbound")
    if not asset.id or result["source"] != asset.id:
        return dict(result, state="stale")
    if not owns(room, group) or [row["id"] for row in prior["checks"]] != [room]:
        return dict(result, state="foreign")
    leaves = {p for p in c.index.paths if p.startswith(group + "/")}
    if "paths" in proof:
        sent = proof["paths"]
        if not isinstance(sent, list) or any(
            not isinstance(p, str) or p not in leaves for p in sent
        ):
            return dict(result, state="foreign")
        leaves = set(sent)
    verdict = proof["verdict"]
    claimed = {
        key: verdict[key]
        for key in ("corePaths", "primaryPaths", "surfacePaths")
        if key in verdict
    }
    if not leaves or any(
        not isinstance(paths, list)
        or not paths
        or any(not isinstance(p, str) or p not in leaves for p in paths)
        for paths in claimed.values()
    ):
        return dict(result, state="foreign")
    if verdict["status"] == "match" and (
        len(claimed) != 3
        or not set(claimed["primaryPaths"]).issubset(claimed["corePaths"])
    ):
        return dict(result, state="incomplete")
    if (
        support
        and support.get("assetHash") == asset.id
        and support.get("group") == group
        and not support.get("unavailable")
    ):
        point = support.get("support")
        result["sameSupport"] = point in leaves and point in claimed.get(
            "surfacePaths", []
        )
    return dict(
        result,
        state="scoped",
        reason=group + " · " + (prior["reason"] or "交接后须复核原活动"),
        status=verdict["status"],
        finding=verdict["reason"],
        **claimed,
    )
