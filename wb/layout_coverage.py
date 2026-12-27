"""LayoutCoverage-1. First-floor WIR-C2 cell groups, building-local ENU metres."""

from . import interior_design, layout_targets, studio
from .common import canonical, digest, fields, require

VERSION = "LayoutCoverage-1"
GUIDE = """ 有 coverage 时，按 intent 自选目标房间和活动，先比较原稿各室 inventory 同类实物（缺键计零）。screen 只测正面，stationEvidence 的 process 只核构件支承，designGroup 和 rationale 是原设计分工。单点 contentReview 不能证明别处缺件，别处有同类也不能补本区缺口。不得把分工、额外设备或设计意见当用户排他要求。可换焦点直接提 layout 或 repair。
若不试排，有 coverage 时只交 {"mode":"keep 或 refer","room":"目标房间id","kit":"待核实的实物种类","quote":"完整相关连续原话","counts":{"逐室id":0},"issue":"distribution 或 missing 或 activity 或 boundary","owner":"责任任务id或空串","reason":"逐室对照原稿并说明不改或交回原因及未证实之处"}。counts 含所有房间的该类实物数。keep 仅用于本室有对应实物、没有依据重排时，issue=distribution 且 owner 留空，不表示活动通过。缺组 missing、活动证据不足 activity、跨间改动 boundary 须 refer，从目标室 owners 选具体负责人。缺组或跨间仅交楼层或建筑。禁止以空房间或无证据意见退出。"""

QUESTIONS = {
    "missing": "目标室未查到该类实物组，请核对原话范围和配置。",
    "activity": "请逐组核对活动实物及其使用条件。",
    "boundary": "请结合原话与实物分布复核是否需要调整房间边界。",
    "anchor": "请求建筑负责人核对原话与工位锚定依据。保留原稿，未授权改动。",
}


def owners(run, task, rows):
    """Follow actual Scheduler.part scopes. A delivered task is provenance only."""
    tasks = getattr(run, "tasks", {}).copy()

    def child(parent, key):
        if parent:
            for t in tasks.values():
                if t.parent == parent.id and any(
                    f"{prefix}/{key}" in t.scope for prefix in parent.scope
                ):
                    return t

    floor = child(task, "band1")
    result = {}
    for room in rows:
        rid = room["id"]
        station = child(floor, rid.replace("/", "_"))
        result[rid] = {
            role: t.id
            for role, t in (
                ("building", task),
                ("floor", floor),
                ("stations", station),
                ("piece", child(station, "piece")),
            )
            if t
        }
    return result


def survey(run, task, c, screen):
    """Count constructed subtrees independently of mobility or route success."""
    rooms = {r["id"]: r for r in c.subdivision["level1"]}
    inventory = {rid: {} for rid in rooms}
    evidence = {}
    for path, node in c.index.nodes.items():
        rid, kit = node["parentId"], node["kind"]
        if rid not in rooms or (
            kit not in interior_design.SIZES and path not in screen
        ):
            continue
        parts = c.index.members(path)
        if not parts:
            continue
        inventory[rid].setdefault(kit, []).append(path)
        room = rooms[rid]
        if kit == studio.KIT and room.get("workroom"):
            key = path.rpartition("/")[2]
            data = studio.measure(room, {key: [c.cells[i] for i in parts]})
            if data:
                evidence[path] = data[0]
    return dict(
        version=VERSION,
        cellsHash=digest(canonical(c.cells)),
        inventory=inventory,
        owners=owners(run, task, rooms.values()),
        stationEvidence=evidence,
        rationale={
            rid: room["workroom"]["reason"]
            for rid, room in rooms.items()
            if room.get("workroom", {}).get("reason")
        },
    )


def observation(content):
    """Retain the observed site without importing the suggested remedy as a fact."""
    keys = ("group", "support", "frontStatus", "observedFrom")
    return dict(
        scope="仅此处的上游抽查，其他位置、活动及排他性未核实。",
        **{k: content[k] for k in keys if k in content},
    )


def check(answer, text, coverage, inspection=None, *, targets=None):
    anchor = isinstance(answer, dict) and answer.get("issue") == "anchor"
    fields(
        answer,
        "mode room kit quote counts issue owner reason"
        + (" ref reading" if inspection else "")
        + (" sourceRef groups question" if anchor else ""),
    )
    extra = {}
    if inspection:
        require(
            answer["ref"] == inspection["ref"]
            and inspection["cellsHash"] == coverage["cellsHash"]
            and all(answer[k] == inspection["probe"][k] for k in ("room", "kit"))
            and answer["reading"] in ("reserve", "shared", "allocation", "uncertain"),
            "请按被查室和种类提交 inspection.ref、reading 和量测依据",
        )
        extra["inspection"] = inspection
        extra["designHypothesis"] = answer["reading"]
    rid, kit = answer["room"], answer["kit"]
    inventory = coverage["inventory"]
    layout_targets.check_quote(answer, text)
    require(
        all(
            isinstance(answer[k], str) and 0 < len(answer[k].strip()) <= 300
            for k in ("room", "kit", "reason")
        )
        and rid in inventory,
        "请选当稿目标室、家具种类并说明依据",
    )
    groups = {room: row.get(kit, []) for room, row in inventory.items()}
    counts = {room: len(paths) for room, paths in groups.items()}
    require(
        (any(counts.values()) or kit in interior_design.SIZES)
        and answer["counts"] == counts
        and all(type(v) is int for v in answer["counts"].values()),
        "按目标种类核对各室原稿实物数，含单件、不可移动组和零组",
    )
    issue, owner = answer["issue"], answer["owner"]
    roles = coverage["owners"][rid]
    if answer["mode"] == "keep":
        require(
            counts[rid] and issue == "distribution" and owner == "",
            "不能用别室设备补目标室缺口或以保留代替活动验收",
        )
    else:
        require(
            answer["mode"] == "refer"
            and issue in tuple(QUESTIONS)
            and (issue == "missing") == (counts[rid] == 0),
            "仅目标室零组时交回缺组，有实物请另核活动或跨区依据",
        )
        require(
            owner in roles.values()
            and (
                issue == "activity" or owner in (roles["building"], roles.get("floor"))
            ),
            "从目标室 owners 选责任任务，缺组或跨区交楼层或建筑",
        )
        if anchor:
            review = (targets or {}).get("anchorReview")
            require(
                review and answer["sourceRef"] == targets["sourceRef"],
                "工位锚定复核须回指当稿 sourceRef 和 anchorReview",
            )
            require(owner == roles["building"], "锚定解释须交建筑负责人复核")
            paths = answer["groups"]
            require(
                isinstance(paths, list)
                and paths
                and all(
                    isinstance(p, str)
                    and p in groups[rid]
                    and p in review["groups"]
                    and p in targets["protected"]
                    for p in paths
                )
                and len(set(paths)) == len(paths),
                "请从 anchorReview.groups 选同室同类受保护工位，不可重复",
            )
            question = answer["question"]
            require(
                isinstance(question, str) and 0 < len(question.strip()) <= 300,
                "请说明要核实的锚定依据、应保持的条件和复测问题",
            )
            extra["anchorReview"] = dict(
                version=review["version"],
                sourceRef=targets["sourceRef"],
                groups={p: review["groups"][p] for p in paths},
                designQuestion=question,
                status="requested",
                authorization="none",
            )
    return dict(
        version=VERSION,
        cellsHash=coverage["cellsHash"],
        room=rid,
        kit=kit,
        quote=answer["quote"],
        issue=issue,
        owner=owner,
        returnTo=roles["building"] if owner else "",
        measured=dict(groups=groups, counts=counts, coreAndActivity="未证实"),
        **extra,
    )


def finish(run, log, audit, record):
    """No local write, scheduling or acceptance. Free-form opinions stay in focus."""
    if not record["owner"]:
        log("keep", comparison=record)
        return
    issue = dict(
        **record,
        question=QUESTIONS[record["issue"]],
        scope="原稿分布复核，尚未确认活动或排他要求。责任任务仅供追溯。",
    )
    if audit is not None:
        audit["handoff"] = issue
    log("refer", question=issue)
    if "anchorReview" in issue:
        run.warnings.append(
            f"布局待复核 {issue['returnTo']} · {issue['room']} · {issue['question']}"
        )
        return
    run.warnings.append(
        f"布局交回 {issue['returnTo']} 追溯 {issue['owner']} · "
        f"{issue['room']}/{issue['kit']} · {issue['question']}"
    )
