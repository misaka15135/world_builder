"""ReviewLink-5. Dispatch optional trials within the live owner's write scope."""

from .common import Invalid, require

VERSION = "ReviewLink-5"


def allowed(run, task, owner, feature, *, images=False):
    if not getattr(getattr(run, "model", None), feature, False):
        return False
    run.check()
    limit = getattr(run, "retry_limit", 0)
    if (
        getattr(run, "approved_changes", None)
        or getattr(run, "edit_target", None)
        or (images and not getattr(run.model, "vision", False))
        or getattr(run, "repairs", 0) >= limit
        or len(run.tasks) >= 96
        or not owns(run, task, owner)
    ):
        run.log(
            "review_skip",
            task=task.id,
            owner=owner,
            feature=feature,
            reason="已确认修改、权限、额度或写域未满足",
            version=VERSION,
        )
        return False
    return True


def owns(run, task, owner):
    return (
        run.tasks.get(task.id) is task
        and task.state == "active"
        and owner in task.scope - task.delegated
    )


def land(run, root, text, plan, shape, areas, seed):
    from . import land_regions, nature_trials

    if not allowed(run, root, "world", "nature_trials"):
        return areas, *land_regions.build(plan, shape, areas, seed)

    def capture(key, name, rgb):
        from .urban.observer import png

        run.capture(f"nature-{root.id}-{key}", {name: png(rgb)})

    result = nature_trials.build(
        run,
        root,
        text,
        plan,
        shape,
        areas,
        seed,
        capture=capture if hasattr(run, "capture") else None,
    )
    run.check()
    require(owns(run, root, "world"), "场地试验结束时写域已变")
    return result


def checked_light(record, owner, original, proposed, review, study):
    """A lighting receipt alone never grants a room or activity approval."""
    from . import components, journey

    require(
        record["status"] == "pending_floor_review"
        and record["owner"] == owner
        and record["sourceRaw"] == original[1].id
        and proposed[1].id == record["trialRaw"]
        and components.attach(*proposed[:2]).id == record["trialAsset"],
        "首层复核与光材试稿未绑定同一实物",
    )
    require(
        review
        and review.get("revision") != 0
        and review.get("assessment", {}).get("decision") == "keep"
        and not any(k in review for k in ("localPending", "blindGaps"))
        and ("handoff" not in review or review["handoff"].get("adopted") is True)
        and all(
            row["status"] == "supported"
            for row in review["assessment"].get("checks", ())
        ),
        "首层复核仍有未决活动或交接",
    )
    delivery = study.get("supportQuestion", {}).get("delivery") or {}
    require(
        delivery.get("status") != "pending", "原承载任务未决，不能仅凭室内复核保留光材"
    )
    checks = review["assessment"].get("checks", [])
    rooms = proposed[0].subdivision["level1"]
    require(
        rooms
        and sorted(row["id"] for row in checks) == sorted(row["id"] for row in rooms),
        "光材保留须逐室复核当前首层，单一站位不能证明整层",
    )
    route = review.get("access")
    if route is not None:
        require(
            route.get("routeVerified")
            and route.get("stationView", {}).get("sampled", True),
            "首层通行或站位待核实",
        )
    if study.get("journey"):
        require(
            journey.inspect(study["journey"], proposed[0].subdivision["level1"], route)[
                "passed"
            ],
            "首层使用顺序未验证",
        )


def floor(flow, task, owner, text, study, original, inspect, *, enabled, locked):
    """Only the retained asset may reach floor_evidence. Retry the original on rollback."""
    from . import lighting_recheck

    run = flow.run
    pending = None
    if enabled and allowed(run, task, owner, "lighting_review"):
        pending = lighting_recheck.before_floor(
            run, task, owner, text, original, flow.builder, locked=sorted(locked)
        )
        require(owns(run, task, owner), "光材复核后写域已变")
    if pending:
        trial, record = pending
        start = len(run.warnings)
        with run.lock:
            before_trial = set(run.tasks)
        try:
            require(
                record["task"] == task.id and record["trialRaw"] == trial[1].id,
                "首层试稿与任务不符",
            )
            proposed, review = inspect(trial)
            run.check()
            require(owns(run, task, owner), "首层复核后写域已变")
            checked_light(record, owner, original, proposed, review, study)
            require(len(run.warnings) == start, "首层试稿产生未决告警")
            return proposed, review, record
        except Invalid as exc:
            run.check()
            if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                raise
            run.log(
                "lighting_rollback",
                version=VERSION,
                task=task.id,
                owner=owner,
                trial=record["trialAsset"],
                source=record["sourceAsset"],
                reason=str(exc)[:240],
                warnings=run.warnings[start:],
            )
            # A discarded mesh cannot keep a virtual write grant for its recheck.
            require(owns(run, task, owner), "光材撤回时原任务已失去写域")
            run.release(task, before_trial)
            require(
                allowed(run, task, owner, "lighting_review"),
                "光材试稿未获确认，原稿复核额度或写域不足",
            )
    proposed, review = inspect(original)
    run.check()
    require(owns(run, task, owner), "原稿首层复核后写域已变")
    return proposed, review, None


def finishes(flow, task, owner, text, result):
    """Do not transfer image evidence or geometry approvals onto another asset."""
    from . import lighting_trials

    run = flow.run
    if not allowed(run, task, owner, "lighting_review"):
        return result
    original = result[1][0].id
    locked = set()
    observed = False
    for event in run.events:
        if event.get("task") != task.id:
            continue
        if event["event"] == "floor_evidence" and event["assetHash"] == original:
            observed = True
        if event["event"] == "layout_trial" and event.get("stage") == "checkpoint":
            locked.update(event["groups"])
        if event["event"] == "content_trial" and event.get("stage") == "final":
            locked.add(event["support"].rpartition("/")[0])
            locked.update(event["paths"])
    start = len(run.calls)
    proposal = lighting_trials.review(
        run, task, owner, text, result, flow.builder, locked=sorted(locked)
    )
    run.check()
    for call in run.calls[start:]:
        failure = call.get("error", "")
        if call.get("task") == task.id and failure.startswith(
            ("拒绝", "动作未获授权", "鉴权", "访问被拒")
        ):
            raise Invalid(failure)
    require(owns(run, task, owner), "光材审核后所有权已变")
    changed = proposal[1][0].id != original
    if changed and observed:
        run.log(
            "lighting_retention",
            task=task.id,
            owner=owner,
            version=VERSION,
            trial=proposal[1][0].id,
            retained=original,
            reason="已有首层验收绑定原资产，光材稿需重新验证，保留原稿",
        )
        return result
    run.log(
        "lighting_retention",
        task=task.id,
        owner=owner,
        version=VERSION,
        trial=proposal[1][0].id,
        retained=proposal[1][0].id,
    )
    return proposal


def circulation(run, task, owner, text, initial, study, realize):
    """Try one walk before room approval, never modify a prior layout or content decision."""
    from . import (
        access,
        components,
        layout_transfer,
        layout_transfer_trial,
        layout_trials,
    )

    rooms = initial[0].subdivision["level1"]
    if len(rooms) < 2 or not allowed(run, task, owner, "layout_trials"):
        return initial, None
    if any(
        set(r).intersection(("entrySlots", "portableKit", "shelfStock", "assemblies"))
        for r in rooms
    ):
        return initial, None
    writable = set()
    for room in rooms:
        for kind, n in layout_trials.choices(room, minimum=1).items():
            if room.get("workroom") and room["stations"]["kit"] == kind:
                continue
            writable.update(f"{room['id']}/{kind}{i + 1}" for i in range(n))
    fixed = set(access.fronts(initial[0])) - writable
    if not writable:
        return initial, None

    def once(branch):
        require(allowed(run, task, owner, "layout_trials"), "试排前写域或额度已变")
        return realize(branch)

    def guard(before, after):
        changed = {
            p.rpartition("/")[0] for p in components.difference(before[0], after[0])
        }
        return (
            owns(run, task, owner)
            and len(changed) == 1
            and changed <= writable
            and before[0].size == after[0].size
            and after[3]["triangles"] <= 2400000
        )

    selected, proof = layout_transfer_trial.rehearse(
        run,
        task,
        text,
        initial,
        study=study,
        writable=writable,
        protected=fixed,
        owners={"building": task.id},
        realize=once,
        guard=guard,
    )
    require(allowed(run, task, owner, "layout_trials"), "试排后写域或额度已变")
    if not proof:
        return initial, {}
    require(
        proof["assetHash"] == selected[1].id
        and proof.get("request", proof).get("sourceRef")
        == layout_transfer.source(text, selected),
        "试排回执与原稿或保留稿不符",
    )
    changed = {
        p.rpartition("/")[0] for p in components.difference(initial[0], selected[0])
    }
    return selected, dict(proof=proof, protected=sorted(changed))


def measured_again(run, task, text, built, previous):
    """Keep the same agent-selected endpoints and width. Discard superseded conclusions."""
    from . import layout_transfer

    before = previous.get("proof")
    if not before:
        return
    require("request" in before, "跨室步行申请无效")
    choice = dict(before["request"], sourceRef=layout_transfer.source(text, built))
    current = layout_transfer.measure(text, built, choice)
    run.log(
        "transfer_recheck", task=task.id, previous=before["assetHash"], result=current
    )
    return current


def transfer(run, task, owner, text, built, review, *, previous=None):
    """A retained two-room walk neither grants writes nor replaces local evidence."""
    from . import layout_transfer

    if not allowed(run, task, owner, "layout_trials"):
        return review
    key = layout_transfer.source(text, built)
    try:
        result = (
            layout_transfer.inspect(run, task, text, built)
            if previous is None
            else measured_again(run, task, text, built, previous)
        )
        if result is None:
            return review
        require(
            owns(run, task, owner)
            and result["assetHash"] == built[1].id
            and layout_transfer.source(text, built) == key
            and result.get("request", result).get("sourceRef") == key,
            "步行复核来源或责任已变",
        )
        retained = dict(review or {}, transfer=result)
        if (
            len(built) >= 3
            and result.get("walkingVerified")
            and getattr(run.model, "portable_design", False)
            and allowed(run, task, owner, "room_handoff", images=True)
        ):
            from . import handoff_pickup

            try:
                pickup = handoff_pickup.inspect(
                    run, task, text, built, result, previous=retained.get("existing")
                )
                require(
                    owns(run, task, owner)
                    and layout_transfer.source(text, built) == key
                    and pickup
                    and pickup["assetHash"] == built[1].id,
                    "取送凭证与当前稿不符",
                )
                retained["pickup"] = pickup
            except Invalid as exc:
                run.check()
                if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
                    raise
                run.log(
                    "pickup_incomplete",
                    task=task.id,
                    assetHash=built[1].id,
                    reason=str(exc)[:180],
                )
                run.warnings.append("取放复核未完成 · " + str(exc)[:180])
        return retained
    except Invalid as exc:
        run.check()
        if str(exc).startswith(("拒绝", "动作未获授权", "鉴权", "访问被拒")):
            raise
        run.log(
            "transfer_incomplete",
            task=task.id,
            assetHash=built[1].id,
            reason=str(exc)[:180],
        )
        run.warnings.append("跨室步行抽查未完成 · " + str(exc)[:180])
        return review
