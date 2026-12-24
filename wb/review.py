"""Whole-scene approval before dispatch to B."""

from copy import deepcopy

from .common import Invalid, require


def _changes(previous, final):
    """Send final values, including manual reversions of earlier instructions."""
    versions = [*previous, final]
    if all(isinstance(v, list) for v in versions):
        for key in ("name", "id"):
            if all(
                isinstance(r, dict) and isinstance(r.get(key), str)
                for rows in versions
                for r in rows
            ):
                indexed = [{r[key]: r for r in rows} for rows in versions]
                if all(
                    len(rows) == len(index) for rows, index in zip(versions, indexed)
                ):
                    # Order alone may matter for a layout.
                    return _changes(indexed[:-1], indexed[-1]) or final
    if all(isinstance(v, dict) for v in versions):
        changes = {k: None for v in previous for k in v if k not in final}
        for k, value in final.items():
            if any(k not in v for v in previous):
                changes[k] = value
            elif any(value != v[k] for v in previous):
                changes[k] = _changes([v[k] for v in previous], value)
        return changes
    return final


def review(flow, text, plan, summary, validate):
    draft = plan
    previous = [plan]
    error = instruction = ""
    instructions = []
    while True:
        details = summary(plan)
        if flow.run.intent and "description" in details:
            from .intent import describe

            details["description"] = {
                **describe(flow.run.intent),
                **details["description"],
            }
        response = flow.confirm(
            dict(
                details,
                draft=deepcopy(draft),
                error=error,
                instruction=instruction,
            )
        )
        require(response, "用户取消确认")
        if not isinstance(response, dict):
            require(not error, "请先修正草案")
            changes = _changes(previous, plan)
            changes.pop("refine", None)  # Review mode does not change the scene.
            if changes or instructions:
                flow.run.approved_changes = dict(
                    fields=deepcopy(changes), instructions=instructions
                )
            # Local terrain and road rules parse the original prose directly.
            return plan, text
        draft = response.get("draft", plan)
        instruction = response.get("instruction", "")
        try:
            require(
                isinstance(draft, dict) and isinstance(instruction, str), "草案格式无效"
            )
            candidate = deepcopy(draft)
            if instruction.strip():
                context = dict(intent=text, draft=draft, instruction=instruction)
                if plan != draft:
                    context["original"] = plan
                if instructions:
                    context["priorInstructions"] = list(instructions)
                candidate = flow.run.ask(
                    "A",
                    "propose",
                    "按最新修改要求重拟完整方案，保留草案中未涉及的字段、类型和单位。intent 为最初需求，修改要求优先。仅返回与原方案同结构的 JSON 对象。",
                    context,
                )
            require(
                isinstance(candidate, dict)
                and candidate.get("kind") == plan.get("kind"),
                "不能切换场景类别",
            )
            checked = validate(candidate)
            summary(checked)
        except (
            Invalid,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            AttributeError,
        ) as exc:
            error = str(exc) or "请检查草案字段"
            continue
        plan = draft = checked
        if instruction.strip():
            instructions.append(instruction.strip())
            previous.append(checked)
        error = instruction = ""
