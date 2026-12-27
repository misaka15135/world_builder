"""SupportPlan-1. Resolve proposal-level support conflicts before layout and approval."""

from copy import deepcopy

from .common import Invalid, fields, require

GUIDE = """检查你准备交用户确认的独立原型。所有 mount=floor 的 items 都将独立落在地板上。请检查原文是否明确指出其中某个单件实际应放在另一个原型上。仅在这会造成重复落地时，明确把这一件移交给其承托物的底层 E。不能移交独立落地家具、建筑、吊装、未点名配景或多件组。不得改写原话。
返回 transfers 数组与单行 reason。每项只含 item 被承托的原型键、on 承托原型键、quote 同时说明该物与其位置的连续原文。两者数量均须为一，无链式支承，最多三项。没有冲突或不确定返回空数组。"""


def resolve(plan, text, proposal):
    from .composition.plan import validate

    fields(proposal, "transfers reason")
    require(
        isinstance(proposal["reason"], str) and proposal["reason"].strip(),
        "缺少承托理由",
    )
    requests = proposal["transfers"]
    require(isinstance(requests, list) and len(requests) <= 3, "承托关系超限")
    draft = deepcopy(plan)
    specs = validate(draft)
    hosted = set()
    hosts = set()
    links = []
    for row in requests:
        fields(row, "item on quote")
        child, host, quote = row["item"], row["on"], row["quote"]
        require(
            isinstance(quote, str) and quote.strip() and quote in text,
            "须引用原文承托要求",
        )
        for k in (child, host):
            require(isinstance(k, str) and k in specs, "承托原型不存在")
            it = specs[k]
            require(
                it["count"] == 1
                and it["mount"] == "floor"
                and "building" not in it["features"]
                and "use" not in it,
                "只允许单一独立原型",
            )
        require(
            child != host and child not in hosted | hosts and host not in hosted,
            "承托关系重复、嵌套或循环",
        )
        hosted.add(child)
        hosts.add(host)
        it = specs[child]
        detail = f"承托单件 {it['name']}，仅 1 件。原文「{quote}」。原型说明「{it['detail']}」。提议尺寸 {it['size']} 米，构造要点 {it['features']}。底层 E 选定后预留实面和净空，切勿重复建造。若未选定由本原型负责。"
        specs[host]["detail"] += " " + detail
        links.append(
            dict(row, subject=deepcopy(it), hostName=specs[host]["name"], detail=detail)
        )
    draft["items"] = [it for it in draft["items"] if it["id"] not in hosted]
    validate(draft)
    return draft, links


def prepare(flow, text, plan):
    run = flow.run
    flow.support_transfers = []
    if (
        not getattr(flow, "local_catalog", None)
        or run.approved_changes
        or plan["environment"] != "indoor"
        or len(plan["items"]) < 2
        or any("building" in item["features"] for item in plan["items"])
    ):
        return plan
    try:
        answer = run.ask(
            "A",
            "propose",
            GUIDE,
            dict(request=text, prototypes={it["id"]: it for it in plan["items"]}),
        )
        draft, links = resolve(plan, text, answer)
    except Invalid as exc:
        from .local_placement import fatal

        fatal(run, exc)
        run.log("support_declined", reason=str(exc)[:180])
        return plan
    flow.support_transfers = links
    run.log(
        "support_proposal",
        version="SupportPlan-1",
        links=links,
        reason=answer["reason"][:300],
    )
    return draft


def active(flow, plan):
    specs = {it["id"]: it for it in plan["items"]}
    return [
        row
        for row in flow.support_transfers
        if row["item"] not in specs
        and row["on"] in specs
        and row["detail"] in specs[row["on"]]["detail"]
    ]
