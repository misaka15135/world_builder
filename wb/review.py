"""Whole-scene approval before dispatch to B."""

import json
from copy import deepcopy

from .common import Invalid, require


def review(flow, text, plan, summary, validate):
    draft = plan
    error = instruction = ""
    revised = False
    while True:
        response = flow.confirm(
            dict(
                summary(plan),
                draft=deepcopy(draft),
                error=error,
                instruction=instruction,
            )
        )
        require(response, "用户取消确认")
        if not isinstance(response, dict):
            require(not error, "请先修正草案")
            intent = (
                "按用户最终确认方案建造：" + json.dumps(plan, ensure_ascii=False)
                if revised
                else text
            )
            return plan, intent
        draft = response.get("draft", plan)
        instruction = response.get("instruction", "")
        try:
            require(
                isinstance(draft, dict) and isinstance(instruction, str), "草案格式无效"
            )
            candidate = deepcopy(draft)
            if instruction.strip():
                candidate = flow.run.ask(
                    "A",
                    "propose",
                    "按修改要求重拟完整方案，保留未涉及的字段、类型和单位。仅返回与原方案同结构的 JSON 对象。",
                    dict(original=plan, draft=draft, instruction=instruction),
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
        revised = True
        error = instruction = ""
