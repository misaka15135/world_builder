"""VisionRooms-3. Anonymous first-floor WIR component counts, no poses or images."""

import re
from collections import Counter
from copy import deepcopy

from .common import Invalid, canonical, digest, require
from .model import InvalidModelReply

VERSION = "VisionRooms-3"
ROOM = re.compile(r"level1/(?:room[1-9][0-9]*|entry)")
# Detect foreign addresses in prose even when they cannot be valid first-floor IDs.
REFERENCE = re.compile(r"level[0-9]+/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*")
READ = """逐室匿名观察。physical 每行只含一个实际编号 id 和实物构件计数 parts。每个编号只交一行，用同一行保留该室能辨认的多项实物、构造依据与疑点。不能跨室借证、从零件数量猜整件数量或推断目标用途。
交 {"uses":[{"id":"原编号","observed":"该室实物及依据，限300字"}]}。无法区分时保留原始疑点，该行另加 status 为 uncertain；实物依据相互矛盾时另加 status 为 conflict。不得用同室其他正面描述抵消。"""
READ += """ 只核对零件直接表明的可辨认实体。房名、场所、经营类型、整件数量、不同实物之间的使用关系都不在本轮盲辨范围，不据此判定不明。不要引用本室 parts 中没有的零件。实物本身辨不清时仍要报 uncertain。不得仅复述计数或回传 parts。"""
CLARIFY = "仅补齐本次 physical 中未取得有效回执的编号，不评价其他编号。"


def physical_rows(physical):
    """Use only generated room addresses and the existing construction tool counters."""
    require(isinstance(physical, list) and physical, "首层缺少实物清单")
    rooms = {}
    for row in physical:
        require(isinstance(row, dict), "首层实物清单行无效")
        key, parts = row.get("id"), row.get("parts")
        require(
            isinstance(key, str) and ROOM.fullmatch(key) and key not in rooms,
            "匿名房间地址无效或重复",
        )
        require(
            isinstance(parts, dict)
            and all(
                isinstance(k, str) and k and type(n) is int and n > 0
                for k, n in parts.items()
            ),
            "匿名构件计数无效",
        )
        rooms[key] = dict(id=key, parts=dict(parts))
    return rooms


def _furniture_links(c, candidates):
    """Replay only ambiguous manifests. Keep original WIR paths and capture active units."""
    from . import components
    from .architecture import Construction

    require(isinstance(c, Construction), "跨路径构件缺少可复核的当稿构造")
    owners = {}

    class Trace(components.Index):
        def cell(self, layer, tool):
            i = len(self.paths)
            if i in candidates and self.floor == layer == "level1":
                owners[i] = self.room, self.unit
            super().cell(layer, tool)

    # Rebuild cells only. No mesh, model, shared index mutation or path renumbering.
    inputs = dict(
        p=c.p,
        size=c.size,
        clearance=c.clearance,
        fittings=c.fittings,
        subdivision=c.subdivision,
        facade=c.motif,
        overrides=c.overrides,
        elevation=c.elevation,
        repeat_limits=c.repeat_limits,
        sheltered=c.sheltered,
        deck_inset=c.size[0] / 2 - c.x,
        street_front=c.frontage,
        sky_ports=c.sky_ports,
        entry_design=c.arrival,
        public_profile=c.public_profile,
    )
    replay = Construction(**deepcopy(inputs))
    replay.index = Trace()
    replay.make()
    links = []
    for i, key in candidates.items():
        path = c.index.paths[i]
        room, unit = owners.get(i, (None, None))
        require(
            room == key
            and unit
            and unit.startswith(key + "/")
            and i in replay.room_parts.get(key, ())
            and i < len(replay.index.paths)
            and replay.index.paths[i] == path
            and all(
                k in replay.index.nodes
                and c.index.nodes.get(k) == replay.index.nodes[k]
                for k in (unit, path)
            ),
            f"匿名构件归属错误 {key} [{i}] {path}",
        )
        links.append(dict(index=i, room=key, unit=unit, path=path))
    require(
        replay.room_parts == c.room_parts
        and replay.index.paths == c.index.paths
        and replay.cells == c.cells,
        "跨路径构件与当稿重建不一致",
    )
    return links


def draft_source(built, rooms, asset_hash):
    """Validate the anonymous projection against the same current WIR used by room_checks."""
    c, asset = built[:2]
    floor = c.subdivision["level1"]
    require(
        isinstance(asset.id, str)
        and asset.id
        and (asset_hash is None or asset.id == asset_hash),
        "匿名观察资产已变化",
    )
    require(
        [r["id"] for r in floor] == list(rooms),
        "匿名清单与当稿首层地址不一致",
    )
    paths = {}
    candidates = {}
    seen = set()
    nodes = getattr(c.index, "nodes", None)
    for r in floor:
        key = r["id"]
        if key == "level1/entry":
            require(
                isinstance(r.get("entrySlots"), list) and r["entrySlots"],
                "入口缺少实际预留位",
            )
        else:
            require("entrySlots" not in r, "首层入口地址与预留位不一致")
        indices = c.room_parts.get(key)
        require(isinstance(indices, list), f"匿名清单构件下标须为列表 {key}")
        for offset, i in enumerate(indices):
            require(
                type(i) is int and 0 <= i < min(len(c.cells), len(c.index.paths)),
                f"匿名清单构件越界 {key} 第 {offset + 1} 项 [{i}]",
            )
            path = c.index.paths[i]
            require(isinstance(path, str), f"匿名构件路径无效 {key} [{i}]")
            require(i not in seen, f"匿名清单构件重复 {key} [{i}] {path}")
            seen.add(i)
            # Components-1 routes these two furniture tools through the stairs index.
            # An address alone cannot grant access, even if rewritten as room-local.
            if c.cells[i][1] in ("post", "handrail"):
                candidates[i] = key
            else:
                require(
                    path.startswith(key + "/") and (nodes is None or path in nodes),
                    f"匿名构件归属错误 {key} [{i}] {path}",
                )
        require(
            Counter(c.cells[i][1] for i in indices) == rooms[key]["parts"],
            "匿名构件计数与当稿不一致",
        )
        paths[key] = [c.index.paths[i] for i in indices]
        require(len(set(paths[key])) == len(paths[key]), "匿名清单构件路径重复")
    links = _furniture_links(c, candidates) if candidates else []
    return dict(
        assetHash=asset.id,
        cellsHash=digest(canonical(c.cells)),
        roomPathsHash=digest(canonical(paths)),
        **(dict(linkedParts=links) if links else {}),
    )


def collect(reply, sent, known):
    """Group by the IDs in this call. A valid negative observation settles its ID."""
    rows = reply.get("uses") if isinstance(reply, dict) else None
    issues = dict(extra=[], mixed=[], malformed=[], duplicate=[])
    groups = {key: [] for key in sent}
    present = set()
    returned = []
    if not isinstance(rows, list):
        issues["invalidEnvelope"] = True
        rows = []
    for index, row in enumerate(rows, 1):
        key = row.get("id") if isinstance(row, dict) else None
        returned.append(key if isinstance(key, str) and ROOM.fullmatch(key) else None)
        if isinstance(key, list) and len({k for k in key if isinstance(k, str)}) > 1:
            issues["mixed"].append(index)
            continue
        if not isinstance(key, str) or not key.strip():
            issues["malformed"].append(index)
            continue
        if key not in groups:
            why = (
                "mixed"
                if key in known or len(set(REFERENCE.findall(key))) > 1
                else "extra"
            )
            issues[why].append(index)
            continue
        present.add(key)
        text = row.get("observed")
        status = row.get("status", "observed")
        if not (
            set(row) <= {"id", "observed", "status"}
            and isinstance(text, str)
            and 0 < len(text.strip()) <= 300
            and status in ("observed", "uncertain", "conflict")
        ):
            issues["malformed"].append(index)
            continue
        if set(REFERENCE.findall(text)) - {key}:
            issues["mixed"].append(index)
            continue
        item = dict(observed=text, status=status)
        if item in groups[key]:
            issues["duplicate"].append(index)
            continue
        groups[key].append(item)
    issues["missing"] = [key for key in groups if key not in present]
    issues["multiple"] = {k: len(v) for k, v in groups.items() if len(v) > 1}
    return dict(
        sent=list(groups),
        received=len(rows),
        returnedIds=returned,
        issues=issues,
        accepted={k: v for k, v in groups.items() if v},
        unresolved=[k for k, v in groups.items() if not v],
    )


def recognize(run, task, physical, *, asset_hash=None, built=None):
    """At most two Q calls, never repeat an ID with usable evidence. No activity verdict."""
    rooms = physical_rows(physical)
    empty = [k for k, v in rooms.items() if not v["parts"]]
    todo = [k for k in rooms if k not in empty]
    binding = (
        draft_source(built, rooms, asset_hash)
        if built is not None
        else dict(assetHash=asset_hash)
    )
    source = dict(
        version=VERSION,
        **binding,
        physicalHash=digest(canonical(list(rooms.values()))),
    )
    accepted = {}
    attempts = []
    for attempt in (1, 2):
        if not todo or getattr(run, "approved_changes", None):
            break
        data = [rooms[key] for key in todo]
        sent_hash = digest(canonical(data))
        failure = None
        try:
            reply = run.ask(
                "Q",
                "assess",
                READ if attempt == 1 else READ + CLARIFY,
                dict(physical=data),
                retry=False,
            )
        except Invalid as exc:
            # Do not convert authorization, cancellation or model errors into evidence.
            if isinstance(exc, InvalidModelReply) or str(exc) in (
                "模型响应被截断",
                "字段不匹配，要求 action arguments",
            ):
                failure = "invalidReply"
            elif str(exc).startswith(("DeepSeek 通信失败", "模型服务异常 HTTP 5")):
                failure = "unavailable"
            else:
                raise
            reply = None
        require(digest(canonical(data)) == sent_hash, "匿名观察实发清单已变化")
        if built is not None:
            require(
                draft_source(built, rooms, asset_hash) == binding,
                "匿名观察期间实物已变化",
            )
        receipt = collect(reply, todo, rooms)
        receipt["sentHash"] = sent_hash
        if failure:
            receipt["failure"] = failure
        run.log("vision_rooms", task=task.id, **source, attempt=attempt, **receipt)
        attempts.append(receipt)
        accepted.update(receipt["accepted"])
        todo = receipt["unresolved"]
        if failure == "unavailable":
            break
    # Keep each distinct observation verbatim, with no synthetic consensus or vote.
    uses = [
        dict(id=key, observed="\n".join(r["observed"] for r in accepted[key]))
        for key in rooms
        if key in accepted
    ]
    objections = [
        dict(id=key, **r)
        for key in rooms
        for r in accepted.get(key, [])
        if r["status"] != "observed"
    ]
    unresolved = [key for key in rooms if key not in accepted]
    return dict(
        **source,
        expected=list(rooms),
        empty=empty,
        uses=uses,
        attempts=attempts,
        unresolved=unresolved,
        objections=objections,
        ready=not (unresolved or objections),
    )


def pending(request, evidence, reading):
    """Return an unchanged-floor summary before any positive decision or dispatch."""
    require(not reading["ready"], "逐室证据已齐，应交活动复核")
    reasons = []
    if reading["unresolved"]:
        reasons.append("匿名实物缺证 " + "、".join(reading["unresolved"]))
    reasons.extend(
        f"{r['id']} {r['status']} · {r['observed']}" for r in reading["objections"]
    )
    return dict(
        query=request,
        **evidence,
        blind=reading["uses"],
        blindGaps=dict(
            unresolved=reading["unresolved"], objections=reading["objections"]
        ),
        assessment=dict(decision="uncertain", reason="。".join(reasons)),
    )
