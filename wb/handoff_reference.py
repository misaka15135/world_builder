"""HandoffReference-1. Preserve a pending placement across rooms, WIR-C2 ENU m."""

from . import handoff_support
from .common import require

VERSION = "HandoffReference-1"
ROUTE = """ placement 是原任务的一处承载叶。按 inventory 的完整房间、组和 supports 叶路径核实，不能凭同名末段、旧误选或猜测替换原叶。reserved 只可观察，不可占用。主区 mainQuote 须给出原物及原话点名的结构，辅区 auxQuote 给出另一位置的关联原文。后文省略物件时回看 outside，不能用一个位置的原话充当两处证据。原任务属于哪一侧由你的引文和实际房间共同确定。无法同时满足请交 skip 并说明。"""


def prior_evidence(run, parent, held):
    """Only report negative evidence for the current parent and unchanged source."""
    tasks = getattr(run, "tasks", {})
    if not isinstance(tasks, dict):
        return {}
    evidence = {}
    bound = {}
    for row in list(getattr(run, "events", ())):
        if not isinstance(row, dict):
            continue
        task, event = row.get("task"), row.get("event")
        same = row.get("assetHash") == held["assetHash"]
        if event == "activity_binding" and task == parent.id:
            bound = row if same else {}
        elif event == "activity_audit" and task == parent.id:
            if (
                bound
                and bound["step"] == row["step"]
                and row["result"].get("eligible") is False
            ):
                evidence["rejectedCore"] = dict(
                    paths=bound["physical"]["corePaths"], reason=row["result"]["reason"]
                )
            bound = {}
        elif (
            event == "handoff_fixture_guard"
            and same
            and row.get("mayUse") is False
            and getattr(tasks.get(task), "parent", None) == parent.id
            and row.get("support") == held["support"]
            and row.get("quote") == held["quote"]
            and row["choice"]["path"] != held["group"]
            and row["choice"]["quote"] == held["quote"]
        ):
            evidence["rejectedGroup"] = row["choice"]["path"]
    return evidence


def placement(run, parent, built, text, question):
    """Use current delivery measurements, never a prior inspection as ownership."""
    packet = (question or {}).get("delivery")
    if not isinstance(packet, dict) or packet.get("status") != "pending":
        return None
    held = handoff_support.binding(built, text, question)
    quote = held["quote"]
    before, _, after = text.partition(quote)
    outside = [s for s in (before, after) if s.strip()]
    if not outside:
        return None
    room = held["group"].rpartition("/")[0]
    result = dict(
        version=VERSION,
        room=room,
        original=held,
        outside=outside,
        reserved=[r["id"] for r in built[0].subdivision["level1"] if "entrySlots" in r],
    )
    result.update(prior_evidence(run, parent, held))
    return result


def role(text, plan, placement):
    """Match a quoted obligation to a side, without selecting an alternative."""
    if not placement:
        return None
    original = placement["original"]["quote"]
    roles = [
        key
        for key in ("main", "aux")
        if handoff_support.overlaps(text, original, plan[key + "Quote"])
    ]
    if not roles and "rejectedGroup" not in placement:
        return None
    require(
        len(roles) == 1
        and not handoff_support.overlaps(text, plan["mainQuote"], plan["auxQuote"]),
        "须分别引用原物要求与另一处放置要求，不能仅引用同一位置",
    )
    key = roles[0]
    require(
        plan[key] == placement["room"],
        f"{key} 引文对应的原承载叶不在所报房间，请复查完整清单或停止",
    )
    return key


def check_single(scope, agreed):
    """A prior rejected core is not new evidence for the same unchanged loose item."""
    placement = scope.get("placement")
    if not placement or "rejectedGroup" not in placement:
        return
    rejected = placement.get("rejectedCore", {}).get("paths", ())
    require(
        not any(item["source"] in rejected for item in agreed.values()),
        "本稿已否决的活动核心不能直接作为单件交接",
    )
