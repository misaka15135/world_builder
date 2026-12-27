"""SupportTask-1. WIR-C2 local ENU m. The quote owns the task, the full path identifies the leaf."""

from . import access, content_evidence, responsibility
from .common import Invalid, canonical, digest, fields, require

VERSION = "SupportTask-1"

SEPARATE = """原承载任务仍属于内容负责人。根据完整原文、已领引文和刚检查的实物，判断本次是否另有独立落地设施要求。引文不重叠也可能是同一件、同款关联物或另一个台上要求。不能仅凭换房间、换家具、存在地面空位就改成落地。判定参数只交 {"disposition":"hold","quote":"照抄 choice.quote","reason":"依据"}。只有原话支持独立落地，且不代替原任务或其他支承时才用 independent。"""
OFFER = """ supportTask 是已选的主区承载叶。优先按原要求核验。若主张更换，在 reason 逐项对照原叶和拟选叶的真实可用条件及原文依据。仅同类支承可提案，不能因同名或换房间自动转移。原文指定的位置不能替换。不能满足则拒绝。"""
CHECK = """ 另独立验收 supportComparison 中的承载叶重选。根据原文、两处实测、主区提案及候选实物判断是否有充分理由换位、是否同类同用途且仍满足位置和可见性。不得凭同名、空位或自拟约定放宽用户要求。证据不足必须拒绝。除 pass、issues 外须再交 supportReview 对象，含 original 和 selected 两个完整叶路径、accept 布尔、reason 具体依据。"""


def overlaps(text, left, right):
    """Include partial overlap and repeated citations, without splitting an activity by topic."""
    start = text.find(left)
    while start >= 0:
        i = text.find(right, max(0, start - len(right) + 1))
        if 0 <= i < start + len(left):
            return True
        start = text.find(left, start + 1)
    return False


def _leaf(built, point, boxes=None):
    c, asset = built[:2]
    if boxes is None:
        boxes = access.geometry(c, asset)
    require(
        isinstance(point, str)
        and point in boxes
        and responsibility.horizontal(boxes[point], point, access.fronts(c)),
        "承载叶不存在或非可用水平支承",
    )
    return dict(
        support=point,
        kind=c.index.nodes[point]["kind"],
        boxM=boxes[point],
        touch=content_evidence.contacts(boxes, point),
    )


def binding(built, text, question):
    """Rebind legacy supportQuestion without converting a stale packet to a fresh one."""
    from .handoff_pending import delivery_state

    point = question.get("support")
    quote = question.get("quote")
    group = question.get("group")
    require(
        isinstance(point, str)
        and point.rpartition("/")[0] == group
        and question.get("intent", text) == text
        and isinstance(quote, str)
        and quote.strip()
        and quote in text,
        "原承载任务范围无效",
    )
    fact = _leaf(built, point)
    fact.update(
        version=VERSION,
        group=group,
        quote=quote,
        assetHash=built[1].id,
        cellsHash=digest(canonical(built[0].cells)),
        axes="ENU",
        units="m",
    )
    require(
        not question.get("unavailable")
        and all(
            question[k] == fact[k]
            for k in ("boxM", "touch", "assetHash", "cellsHash")
            if k in question
        ),
        "承载任务与当前保留稿不符",
    )
    state = delivery_state(built, text, question.get("delivery"))
    require(state["state"] != "stale", state.get("reason", "原承载任务须重测"))
    if state["state"] == "current":
        packet = state["packet"]
        require(
            all(packet[k] == fact[k] for k in ("group", "support", "quote")),
            "交付包与原承载任务冲突",
        )
        fact.update(
            status=packet["status"],
            unresolved=packet.get("unresolved"),
            measurement={
                k: packet["measurement"][k]
                for k in (
                    "frontStatus",
                    "observedFrom",
                    "status",
                    "standingM",
                    "lengthM",
                )
            },
        )
    return fact


def fixture_guard(run, task, built, text, question, proof):
    """Call after each fixture inspection, before advertising sites or allowing use."""
    if not question:
        return dict(protected=False, mayUse=True)
    choice = proof["choice"]
    quote = choice["quote"]
    result = dict(
        version=VERSION,
        protected=True,
        mayUse=False,
        assetHash=built[1].id,
        quote=question.get("quote"),
        support=question.get("support"),
        choice=choice,
    )
    try:
        require(
            proof.get("assetHash") == built[1].id
            and isinstance(quote, str)
            and quote.strip()
            and quote in text,
            "实物取证已过期或缺少原文",
        )
        held = binding(built, text, question)
    except Invalid as exc:
        result.update(remeasure=True, reason=str(exc))
    else:
        if overlaps(text, held["quote"], quote):
            verdict = proof["verdict"]
            result["mayUse"] = bool(
                choice["path"] == held["group"]
                and verdict["status"] == "match"
                and set(held["touch"]).intersection(verdict.get("corePaths", []))
            )
        else:
            reply = run.ask(
                "D",
                "propose",
                SEPARATE,
                dict(
                    intent=text,
                    supportTask=held,
                    choice=choice,
                    observed=proof.get("blind"),
                    verdict=proof["verdict"],
                ),
            )
            # The wire reserves action for the envelope. Keep the SupportTask-1 event stable.
            fields(reply, "disposition quote reason")
            disposition = reply["disposition"]
            require(
                disposition in ("independent", "hold")
                and reply["quote"] == quote
                and isinstance(reply["reason"], str)
                and reply["reason"].strip(),
                "独立落地范围未确认",
            )
            separate = disposition == "independent"
            result.update(
                protected=not separate,
                mayUse=separate,
                decision=dict(action=disposition, quote=quote, reason=reply["reason"]),
            )
    run.log("handoff_fixture_guard", task=task.id, **result)
    return result


def for_exchange(built, text, question, scope):
    """A cross-room owner must not silently move an already scoped item."""
    if not question:
        return None
    obj = scope.get("objectQuote")
    if not obj:
        return None
    quote = question.get("quote")
    require(
        isinstance(quote, str) and quote.strip() and quote in text, "原承载引文须重核"
    )
    if overlaps(text, quote, obj):
        return binding(built, text, question)
    return None


def check_selection(built, held, point):
    if held and point != held["support"]:
        require(
            held.get("status") == "pending",
            "仅待解决且有当前交付证据的承载任务可提改选",
        )
        selected = _leaf(built, point)
        require(selected["kind"] == held["kind"], "重选必须保持承载叶类别")
        return selected


def comparison(source, built, held, point, roots, reason):
    """Recheck the original and candidate leaves before Q and F inspect the trial."""
    require(
        source[1].id == held["assetHash"]
        and digest(canonical(source[0].cells)) == held["cellsHash"],
        "承载任务来源变化",
    )
    prior = check_selection(source, held, point)
    boxes = access.geometry(*built[:2])
    old = _leaf(built, held["support"], boxes)
    target = _leaf(built, point, boxes) if prior else old
    require(
        old["boxM"] == held["boxM"]
        and old["kind"] == held["kind"]
        and set(held["touch"]) <= set(old["touch"]),
        "原承载叶或原接触关系丢失",
    )
    base = target["boxM"]
    require(
        roots
        and set(roots) <= set(target["touch"])
        and all(
            base[i] - 2e-5 <= boxes[p][i] and boxes[p][i + 3] <= base[i + 3] + 2e-5
            for p in roots
            for i in (0, 1)
        ),
        "交接物未直接接触约定承载叶或超出边界",
    )
    if point == held["support"]:
        if held.get("status") in ("existing", "retained"):
            require(set(roots) <= set(held["touch"]), "已负责的单点不得重复新增")
        return None
    require(
        target["kind"] == prior["kind"]
        and target["boxM"] == prior["boxM"]
        and set(prior["touch"]) <= set(target["touch"]),
        "候选支承或已有接触关系变化",
    )
    require(isinstance(reason, str) and reason.strip(), "改选缺少依据")
    return dict(
        version=VERSION,
        original=held,
        before=prior,
        selected=target,
        roots=roots,
        candidate=built[1].id,
        reason=reason,
    )


def accepted(verdict, change):
    """A generic pass is insufficient for an exceptional support change."""
    if not change:
        fields(verdict, "pass issues")
        return True
    fields(verdict, "pass issues supportReview")
    review = verdict["supportReview"]
    fields(review, "original selected accept reason")
    return (
        review["original"] == change["original"]["support"]
        and review["selected"] == change["selected"]["support"]
        and review["accept"] is True
        and isinstance(review["reason"], str)
        and bool(review["reason"].strip())
    )
