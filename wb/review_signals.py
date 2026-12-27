"""Review transfers scoped to an actual building task or retained landscape."""

from .common import Invalid, canonical, digest, fields, require

VERSION = "ReviewSignals-2"


def art(run, task, owner, text, built, start, audit):
    """The recipient can reject a stale or misassigned question, never write remotely."""
    from . import art_review, design_review

    current = art_review.source(run, task, built)
    rows = [
        r
        for r in run.events[start:]
        if r["event"] == "art_review" and r["stage"] == "referral"
    ]
    if not rows:
        return
    required = "未决构图问题 · "
    try:
        require(len(rows) == 1, "不得拼接多次转交")
        row = rows[0]
        require(all(row.get(k) == v for k, v in current.items()), "构图证据已换稿")
        if row.get("kind") == "unbound":
            packet = audit.get("handoff", {})
            require(
                packet
                and all(row.get(k) == v for k, v in packet.items())
                and row["intent"] == text,
                "实物交接没有同稿原话或回执",
            )
        party = row.get("owner")
        permissions = {
            "content": ("E", "content_trials"),
            "lighting": ("E", "lighting_review"),
            "facade": ("E", "frontage_design"),
            "layout": ("D", "layout_trials"),
            "handoff": ("D", "room_handoff"),
        }
        require(party in permissions, "责任方未知")
        role, flag = permissions[party]
        require(design_review.allowed(run, task, owner, flag), "当前责任方没有复核权")
        ticket = digest(canonical(row))
        data = dict(intent=text, owner=party, referral=row, ticket=ticket)
        require(len(canonical(data)) <= 20000, "构图回执超过复核预算")
        response = run.ask(
            role,
            "propose",
            '仅以指定责任方身份审查同稿构图疑问，区分原话与自拟方案。交 {"decision":"accept 或 reject 或 counter","reason":"具体实物与责任依据"}。accept 只表示接收待办，不表示已改好，不能代替原作者设计。',
            data,
            task if role == "E" else None,
            retry=False,
        )
        fields(response, "decision reason")
        require(
            response["decision"] in ("accept", "reject", "counter")
            and isinstance(response["reason"], str)
            and response["reason"].strip(),
            "构图回报不完整",
        )
        require(
            design_review.owns(run, task, owner)
            and current == art_review.source(run, task, built),
            "回报时实物或授权已变",
        )
        run.log(
            "review_referral",
            version=VERSION,
            **current,
            recipient=party,
            role=role,
            ticket=ticket,
            response=response,
            applied=False,
        )
        run.warnings.append(required + party + " · " + row["question"][:170])
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        run.log(
            "review_referral_pending", version=VERSION, **current, reason=str(exc)[:180]
        )
        run.warnings.append(required + str(exc)[:180])


def trail(run, task, obj, state, src):
    """Associate only the selected response with the final asset, never certify a route."""
    if not any(r.get("trailSegments") for r in state["measurements"]["regions"]):
        return
    key = digest(canonical([src["plan"], src["shape"], src["areas"], src["seed"]]))
    events = [r for r in run.events if r.get("task") == task.id]
    choices = [
        r
        for r in events
        if r["event"] == "nature_result" and r.get("result", r.get("source")) == key
    ]
    outcome = dict(
        assetHash=obj["assetRef"],
        stateHash=digest(canonical(state)),
        passage="unverified",
        units="ENU m",
        limit="仅报告当前稿路心和测线抽样。缺测未知。未命中不能证明全程净空、跨区连通、全宽或到岸。",
    )
    if len(choices) == 1:
        chosen = choices[0]
        observations = [r for r in events if r.get("source") == chosen["source"]]
        net = [r["report"] for r in observations if r["event"] == "nature_path_survey"]
        sample = [
            r["report"]["overhead"]
            for r in observations
            if r["event"] == "nature_observation"
            and r["variant"] == chosen["choice"]
            and "overhead" in r["report"]
        ]
        if len(net) == 1 and net[0].get("status") == "unverified":
            outcome.update(status="unverified", missing=net[0].get("missing", []))
        if len(net) == 1 and net[0].get("status") == "measured":
            network = net[0]
            gaps = network["gaps"]
            outcome.update(
                components=network["components"],
                bankSegments=network.get("bankSegments"),
                gaps=gaps[:20],
                gapCount=len(gaps),
                gapIds=network.get("gapIds"),
                gapFields="记录号、路段、另一段或空、岸段或空、最短水平间距米。betweenRoutes 为不同连通组，toBank 为路心至岸，不能混用。仅展示前20条。",
            )
            if len(sample) == 1:
                outcome.update(
                    choice=chosen["choice"], samples=sample_summary(sample[0])
                )
        requests = [
            r["proposal"]
            for r in observations
            if r["event"] == "nature_path_request"
            and r.get("variant") == chosen["choice"]
        ]
        if requests:
            verified = []
            for request in requests:
                if "trial" in request:
                    trial = request["trial"]
                    studies = [
                        r
                        for r in observations
                        if r["event"] == "nature_route_trial"
                        and r.get("variant") == chosen["choice"]
                        and type(trial) is int
                        and r.get("trial") == trial
                        and r.get("request") == request.get("evidence")
                    ]
                    if len(studies) != 1:
                        continue
                    report = studies[0]["report"]
                    if (
                        report.get("status") != "measured"
                        or not report.get("receipt")
                        or request.get("receipt") != report["receipt"]
                        or request.get("applied") is not False
                    ):
                        continue
                verified.append(request)
            if verified:
                outcome.update(requests=verified, applied=False)
    run.log("retained_trail", task=task.id, version=VERSION, receipt=outcome)


def sample_summary(source):
    """Preserve measured point counts. Witness rows summarize whole lines."""
    summary = {
        k: v
        for k, v in source.items()
        if k not in ("segmentReceipts", "hits", "missing")
    }
    if "hits" not in source:
        return dict(
            summary, status="unverified", missing=source.get("missing", [])[:12]
        )
    hits = source["hits"]
    summary.update(hits=hits[:12], witnessRows=len(hits))
    if "hitCount" not in source and not source.get("version"):
        summary.update(hitCount=len(hits), status="legacy_sparse")
    if "missing" in source:
        summary["missing"] = source["missing"][:12]
    return summary


def floor_gaps(record, text):
    """Report unresolved coverage on this floor, without inventing requirements."""
    gaps = []
    if record.get("journeyIncomplete"):
        gaps.append("首层原话空间关系提取未完成，未认定任何额外途经要求")
    query = record.get("query") or {}
    quote = query.get("quote")
    if not isinstance(quote, str) or not quote.strip() or quote not in text:
        return gaps
    if query.get("tool") == "unbound":
        gaps.append("原话所需实物未绑定 · " + quote[:180])
    if query.get("tool") == "parts":
        blind = record.get("blindGaps") or {}
        unknown = set(blind.get("unresolved", []))
        unknown.update(row["id"] for row in blind.get("objections", []))
        if query.get("target") in unknown:
            gaps.append("所查房间实物尚未辨明 · " + quote[:180])
    return gaps


def final_trail(run, value):
    states = {
        o["assetRef"]: digest(canonical(o["geometry"]["landRegions"]))
        for o in value.data["objects"]
        if "landRegions" in o.get("geometry", {})
    }
    receipts = [
        e["receipt"]
        for e in run.events
        if e["event"] == "retained_trail"
        and states.get(e["receipt"]["assetHash"]) == e["receipt"]["stateHash"]
    ]
    return receipts[-1] if receipts else None
