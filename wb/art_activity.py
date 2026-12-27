"""Activity-1 adapter for ArtReview-4. WIR-C2 local ENU m, HFOV deg, opaque px."""

from . import activity
from .common import require


def prepare(built, rooms, plan):
    """Bind the actor's room before exposing its candidate contact surfaces."""
    room = next((r for r in rooms if r["id"] == plan["room"]), None)
    path = plan["focus"]
    secondary = plan.get("secondary", "")
    require(
        room is not None
        and path.rpartition("/")[0] == room["id"]
        and any(g["path"] == path for g in room["groups"]),
        "活动房间与重点实物不一致",
    )
    groups = {g["path"] for r in rooms for g in r["groups"]}
    require(
        isinstance(secondary, str) and (not secondary or secondary in groups - {path}),
        "次要对象必须另指当前稿的实物组",
    )
    catalog = activity.physical(*built[:2], [room])
    require(path in catalog, "活动实物未绑定网格")
    return room, catalog


def bind(room, catalog, path, parts, reply):
    require(reply["primary"] in parts, "活动首要内容必须是必要叶件")
    selection = dict(
        exact=True,
        path=path,
        corePaths=parts,
        primaryPaths=[reply["primary"]],
        surfacePaths=[reply["surface"]],
    )
    return dict(
        selection=selection,
        physical=activity.exact(room, catalog, selection),
    )


def facts(binding):
    row = binding["physical"]
    return dict(
        version=activity.VERSION,
        room=row["room"],
        path=row["path"],
        corePaths=row["corePaths"],
        primaryPaths=row["primaryPaths"],
        surfacePaths=row["surfacePaths"],
        surfaceBoxesM=row["surfaceBoxesM"],
    )


def stations(room, cameras, access):
    """Only identify existing diagnostic stands. They do not prove operability."""
    return [
        key
        for key in cameras
        if (path := key.removeprefix("toward:")) in access["stationsM"]
        and path.rpartition("/")[0] == room
    ]


def annotate(shot, binding, secondary):
    row = binding["physical"]
    report = shot.report
    report["primaryPx"] = shot.leaves[row["primaryPaths"][0]]
    report["surfacePx"] = shot.leaves[row["surfacePaths"][0]]
    if secondary:
        report["secondaryGroupPx"] = report["visiblePx"].get(secondary, 0)
    hit = report["opinion"].get("hitPath")
    if hit:
        report["firstOnSubject"] = hit in row["corePaths"]


def conflict(reply, context, carrier, entries):
    """A routed question with a reproducible counterexample, never edit authority."""
    use, entry = reply["useView"], reply["entry"]
    require(
        reply["owner"] in ("layout", "handoff", "facade")
        and use in context["useViews"]
        and use in context["before"]
        and not context["before"][use]["limitation"]
        and entry in entries
        and context["entryBefore"][entry]["limitation"],
        "转交须绑定受阻入口、有效的同室站位与责任方",
    )
    view = context["before"][use]
    plan = context["goal"]
    return dict(
        kind="entryConflict",
        path=plan["focus"],
        owner=reply["owner"],
        reason=reply["reason"],
        question=reply["question"],
        preserve=reply["preserve"],
        test=reply["test"],
        quote=plan["quote"],
        action=plan["action"],
        assumption=plan["assumption"],
        secondary=plan.get("secondary", ""),
        activity=context["activity"],
        entry=entry,
        entryCameraMdeg=entries[entry],
        entrySubject=context["entryBefore"][entry],
        entryCarrier=carrier[entry],
        useView=use,
        useCameraMdeg=view["cameraMdeg"],
        useImageHash=view["imageHash"],
        primaryPx=view["primaryPx"],
        surfacePx=view["surfacePx"],
    )
