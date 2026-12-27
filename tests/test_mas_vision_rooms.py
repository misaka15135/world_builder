"""VisionRooms-1. WIR-C2 component counts, no live model or external files."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import vision_rooms as rooms
from wb.common import Invalid, canonical, digest
from wb.model import InvalidModelReply
from wb.tasks import Scheduler

A, B, C = "level1/room3", "level1/room11", "level1/room12"
TASK = SimpleNamespace(id="task-private")
DATA = [
    dict(id=B, parts={"panel": 2}, name="秘密房名", intent="秘密用途"),
    dict(id=A, parts={"post": 4}, name="另一室"),
]


def item(key, text, **kw):
    return dict(id=key, observed=text, **kw)


def respond(*rows):
    return dict(uses=list(rows))


class Script:
    approved_changes = None

    def __init__(self, *answers):
        self.answers = iter(answers)
        self.calls = []
        self.events = []

    def ask(self, role, action, guide, context, *, retry):
        assert (role, action, retry) == ("Q", "assess", False)
        assert set(context) == {"physical"}
        assert all(set(row) == {"id", "parts"} for row in context["physical"])
        assert all(
            s not in str(context) + guide
            for s in ("秘密", "另一室", "task-private", "网格哈希", "旧判断")
        )
        self.calls.append(context["physical"])
        reply = next(self.answers)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def log(self, name, **row):
        assert name == "vision_rooms"
        self.events.append(row)


def test_split_evidence_is_not_missing_and_never_votes():
    physical = deepcopy(DATA)
    raw = respond(
        item(A, "a"),
        item(B, "b"),
        item(A, "c"),
        item(B, "d"),
        item(A, "e"),
        item(A, "f"),
    )
    script = Script(raw)
    result = rooms.recognize(script, TASK, physical, asset_hash="网格哈希")
    assert physical == DATA
    assert result["ready"] and result["unresolved"] == []
    assert len(script.calls) == len(result["attempts"]) == 1
    assert result["physicalHash"] == digest(canonical(script.calls[0]))
    assert script.events[0]["assetHash"] == "网格哈希"
    assert result["expected"] == [B, A]
    assert result["uses"] == [item(B, "b\nd"), item(A, "a\nc\ne\nf")]
    assert result["attempts"][0]["issues"]["multiple"] == {A: 4, B: 2}
    assert not {"pass", "decision", "assessment"} & result.keys()
    with pytest.raises(Invalid):
        rooms.pending({}, {}, result)


def test_exact_ids_not_equal_row_counts_and_only_missing_room_can_be_clarified():
    script = Script(
        respond(item(B, "旧判断"), item(B, "旧判断")),
        respond(item(B, "不得覆盖"), item(C, "额外"), item(A, "补述")),
    )
    result = rooms.recognize(script, TASK, DATA)
    assert script.calls[1] == [dict(id=A, parts={"post": 4})]
    first, second = result["attempts"]
    assert first["issues"]["duplicate"] == [2] and first["issues"]["missing"] == [A]
    assert second["sent"] == [A] and second["issues"]["mixed"] == [1]
    assert second["returnedIds"] == [B, C, A]
    assert second["issues"]["extra"] == [2]
    assert result["uses"] == [item(B, "旧判断"), item(A, "补述")]
    assert result["ready"]


def test_mixed_invalid_and_extra_are_never_substituted_for_missing_ids():
    script = Script(
        respond(
            item(B, "清楚"),
            item(A, "此处与" + B + "合并"),
            item([A, B], "跨室"),
            item(C, "旁室"),
            item(A, " "),
            item(None, "无编号"),
        ),
        respond(item(B, "回答错室"), item(A, "x" * 301)),
    )
    result = rooms.recognize(script, TASK, DATA)
    first, second = result["attempts"]
    assert first["issues"] == dict(
        mixed=[2, 3], extra=[4], malformed=[5, 6], duplicate=[], multiple={}, missing=[]
    )
    assert first["unresolved"] == second["unresolved"] == [A]
    assert not result["ready"] and len(script.calls) == 2
    summary = rooms.pending(dict(tool="parts"), dict(floorParts=DATA), result)
    assert summary["assessment"]["decision"] == "uncertain"
    assert summary["blind"] == [item(B, "清楚")]
    assert (
        summary["blindGaps"]["unresolved"] == [A]
        and A in summary["assessment"]["reason"]
    )


@pytest.mark.parametrize("status", ["conflict", "uncertain"])
def test_distinct_positive_rows_cannot_cancel_valid_denial(status):
    denial = item(B, "无法证实", status=status)
    script = Script(
        respond(denial, item(B, "有平板"), denial),
        respond(item(B, "改判"), item(A, "有立柱")),
    )
    result = rooms.recognize(script, TASK, DATA)
    assert result["unresolved"] == [] and not result["ready"]
    assert script.calls[1] == [dict(id=A, parts={"post": 4})]
    assert result["objections"] == [denial]
    assert result["uses"][0] == item(B, "无法证实\n有平板")
    assessment = rooms.pending({}, {}, result)["assessment"]
    assert assessment["decision"] == "uncertain" and status in assessment["reason"]


def test_legacy_free_text_negative_is_not_retried_or_rewritten():
    script = Script(respond(item(A, "无法确认活动"), item(B, "没有可辨构件")))
    result = rooms.recognize(script, TASK, DATA)
    assert len(script.calls) == 1
    assert result["uses"] == [item(B, "没有可辨构件"), item(A, "无法确认活动")]
    assert "pass" not in result


@pytest.mark.parametrize(
    "bad",
    [None, dict(uses="无"), InvalidModelReply("格式错误"), Invalid("模型响应被截断")],
)
def test_only_one_bounded_clarification_and_no_false_pass(bad):
    script = Script(bad, bad)
    result = rooms.recognize(script, TASK, DATA)
    assert len(script.calls) == 2 and not result["ready"]
    assert result["unresolved"] == [B, A] and not result["uses"]


def test_unavailable_followup_retains_completed_room_and_authorization_errors_propagate():
    first = respond(item(A, "有金属柱"))
    result = rooms.recognize(
        Script(first, Invalid("DeepSeek 通信失败或超时")), TASK, DATA
    )
    assert result["attempts"][-1]["failure"] == "unavailable"
    assert result["uses"] == [item(A, "有金属柱")] and result["unresolved"] == [B]
    with pytest.raises(Invalid, match="鉴权失败"):
        rooms.recognize(Script(first, Invalid("鉴权失败")), TASK, DATA)


def test_empty_parts_and_approved_instructions_never_produce_blind_evidence():
    data = [DATA[0], dict(id=A, parts={})]
    script = Script(respond(item(B, "两片板"), item(A, "幻觉")))
    result = rooms.recognize(script, TASK, data)
    assert result["empty"] == result["unresolved"] == [A]
    assert not result["ready"] and [r["id"] for r in script.calls[0]] == [B]
    script = Script()
    script.approved_changes = dict(intent="秘密用途")
    result = rooms.recognize(script, TASK, DATA)
    assert not script.calls and not result["ready"] and result["unresolved"] == [B, A]


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [DATA[0], DATA[0]],
        [dict(id="秘密房名", parts={"top": 1})],
        [dict(id=A, parts={"top": True})],
    ],
)
def test_invalid_scope_rejected_before_sending(bad):
    with pytest.raises(Invalid):
        rooms.recognize(Script(), TASK, bad)


def test_scheduler_never_exposes_brief_or_spatial_plan_and_keeps_call_bound():
    class Model:
        ready = True

        def request(self, role, action, guide, ctx, rec, **kwargs):
            assert role == "Q" and action == "assess" and not kwargs
            assert set(ctx) == {"base", "run_id", "physical"}
            assert "秘密" not in str(ctx) and "task-private" not in str(ctx)
            if guide == rooms.READ:
                return respond(item(A, "柱"))
            assert [r["id"] for r in ctx["physical"]] == [B]
            return respond(item(B, "板"))

    run = Scheduler(Model(), "base")
    run.intent = dict(name="秘密用途")
    result = rooms.recognize(run, TASK, DATA)
    assert result["ready"] and len(run.calls) == 2
    assert all(call["task"] == "Q" for call in run.calls)
