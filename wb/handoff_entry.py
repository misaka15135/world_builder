"""EntryInquiry-1. Read-only first-floor support requests. WIR-C2 ENU m."""

from . import access, content_evidence, portable
from .common import Invalid, canonical, digest, fields, require, vector

VERSION = "EntryInquiry-1"
GUIDE = """ entrySurvey 只供协商。入口流线、地面和现有物件全部保留，无入口试建权限。leaves 是实测家具叶，sites 的 centerM 为建筑 ENU 米，limitM 为朝向局部宽深高米。stationM 只表示原稿入口到家具前方的站位抽查，不能证明交接。若主辅关系涉及入口且需要在已有叶上放置物件，可随主辅分派附 entryRequest，含 sourceRef、role 所属侧 main 或 aux、support 完整叶路径、site 空区字符串编号、clearanceM 所需宽深高三数米、keepAll 布尔真、reason 说明选择依据和如何保留原物及通道。不得换室、改动旧件或把空区当成授权。无把握可交 skip。"""


def survey(built, inventory):
    """Restrict the measured list to existing furniture groups in reserved rooms."""
    from . import responsibility

    c, asset = built[:2]
    reserved = {
        row["id"]: row["entrySlots"]
        for row in c.subdivision["level1"]
        if "entrySlots" in row
    }
    if not reserved:
        return None
    groups = {
        group["path"]: room["id"]
        for room in inventory
        if room["id"] in reserved
        for group in room.get("groups", ())
        if group["path"].rpartition("/")[0] == room["id"]
    }
    # No listed group can offer support. A room inventory alone has no mesh.
    if not groups:
        return None
    boxes, fronts = access.geometry(c, asset), access.fronts(c)
    leaves = {}
    for path in c.index.paths:
        group = path.rpartition("/")[0]
        if group not in groups or not responsibility.horizontal(
            boxes[path], path, fronts
        ):
            continue
        front = fronts[group]
        leaves[path] = dict(
            room=groups[group],
            group=group,
            front=front,
            boxM=boxes[path],
            touch=content_evidence.contacts(boxes, path),
            sites=portable.rects(boxes, path, front),
        )
    if not leaves:
        return None
    try:
        access_state = access.shared_state(built, 0.60)
    except Invalid:
        access_state = {}
    for leaf in leaves.values():
        leaf["stationM"] = access_state.get("stationsM", {}).get(leaf["group"])
    data = dict(
        version=VERSION,
        axes="ENU",
        units="m",
        assetHash=asset.id,
        cellsHash=digest(canonical(c.cells)),
        leaves=leaves,
        probeWidthM=0.60,
        readOnly=True,
    )
    data["sourceRef"] = digest(canonical([data, reserved]))
    return data


def core(plan):
    if isinstance(plan, dict) and "entryRequest" in plan:
        return {k: v for k, v in plan.items() if k != "entryRequest"}
    return plan


def validate(request, plan, measured):
    """The agent chooses the surface and the required volume. No implicit substitution."""
    fields(request, "sourceRef role support site clearanceM keepAll reason")
    require(
        measured and request["sourceRef"] == measured["sourceRef"],
        "入口测量已变化或不存在",
    )
    path, site = request["support"], request["site"]
    leaf = measured["leaves"].get(path) if isinstance(path, str) else None
    role = request["role"]
    require(
        leaf and role in ("main", "aux") and leaf["room"] == plan[role],
        "须引用所属侧入口室的完整家具承载叶",
    )
    held = plan.get("placement")
    if held and held["room"] == leaf["room"]:
        require(path == held["original"]["support"], "不得以入口申请改换原承载叶")
    require(isinstance(site, str) and site in leaf["sites"], "所选承载叶没有该净空")
    rect = leaf["sites"][site]
    size = request["clearanceM"]
    require(
        vector(size) and all(0 < v <= m for v, m in zip(size, rect["limitM"])),
        "所需净空无效或超出实测范围",
    )
    require(
        request["keepAll"] is True
        and isinstance(request["reason"], str)
        and 0 < len(request["reason"].strip()) <= 500,
        "须明确保留原物和通道并说明依据",
    )
    return dict(
        room=leaf["room"],
        group=leaf["group"],
        support=path,
        front=leaf["front"],
        quote=plan[role + "Quote"],
        boxM=leaf["boxM"],
        touch=leaf["touch"],
        stationM=leaf["stationM"],
        probeWidthM=measured["probeWidthM"],
        **rect,
    )


def decline(run, parent, owner, built, plan, offered, request):
    """Return to the active building owner. A virtual room scope cannot grant a write."""
    tasks = getattr(run, "tasks", {})
    live = (
        isinstance(tasks, dict)
        and tasks.get(parent.id) is parent
        and parent.state == "active"
        and owner in parent.scope - parent.delegated
    )
    result = dict(
        version=VERSION,
        task=parent.id,
        assetHash=built[1].id,
        axes="ENU",
        units="m",
        plan=plan,
        request=request,
        writeGranted=False,
        executor=None,
        returnTo=dict(
            owner=owner,
            task=parent.id if live else None,
            review="content",
            preserve="arrival",
        ),
        status="reserved",
        reason="预留入口不可占用",
    )
    if request is not None:
        from . import sight

        try:
            require(
                offered
                and isinstance(request, dict)
                and request.get("sourceRef") == offered["sourceRef"],
                "未引用本次入口清单",
            )
            current = survey(built, sight.inventory(built[0]))
            leaf = validate(request, plan, current)
        except Invalid as exc:
            result.update(status="invalid", reason=str(exc))
        else:
            result.update(
                status="no_executor",
                leaf=leaf,
                cellsHash=current["cellsHash"],
                reason="入口原叶申请仅供核对，当前无获准新增的执行者，退回建筑负责人复核内容与通道",
            )
    if not live:
        result["reason"] += " · 原建筑写域已失效，须由调度核对归属"
    run.log("handoff_entry_return", **result)
    return result
