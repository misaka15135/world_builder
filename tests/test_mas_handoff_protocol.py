"""SupportTask-1, WIR-C2 ENU m. Use the real scheduler and parser with offline HTTP."""

import json
from copy import deepcopy

import pytest

from tests import test_mas_handoff_pending as cases
from wb import handoff_support, model
from wb.common import Invalid, canonical
from wb.tasks import Scheduler

counters = cases.counters
HOLD = dict(disposition="hold", quote=cases.GROUND, reason="保留承载要求，缺乏独立依据")
INDEPENDENT = dict(
    disposition="independent", quote=cases.GROUND, reason="另有独立落地要求"
)


@pytest.fixture
def offline(monkeypatch, counters):
    source, _, question, proof = counters
    sent = []

    class Transport:
        status = 200

        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, target, body, headers):
            sent.append(json.loads(body)["messages"])

        def getresponse(self):
            return self

        def read(self, limit):
            return canonical(
                dict(
                    choices=[
                        dict(
                            finish_reason="stop",
                            message=dict(content=json.dumps(self.answer)),
                        )
                    ]
                )
            )

        def close(self):
            pass

    monkeypatch.setattr(model, "credential", lambda ref: "offline-fixture")
    monkeypatch.setattr(model.http.client, "HTTPSConnection", Transport)
    client = model.ModelClient()
    client.ready = True
    run = Scheduler(client, {})
    task = run.delegate(None, "单室核对", {"item"}, "local")

    def decide(answer, quote=cases.GROUND):
        Transport.answer = answer
        proof["choice"]["quote"] = quote
        before = deepcopy((question, proof, source[0].cells))
        try:
            return handoff_support.fixture_guard(
                run, task, source, cases.INTENT, question, proof
            )
        finally:
            assert before == (question, proof, source[0].cells)
            assert not task.delegated and len(run.tasks) == 1

    return run, sent, decide


@pytest.mark.parametrize("wrapped", [False, True])
@pytest.mark.parametrize("answer", [HOLD, INDEPENDENT])
def test_d_separation_preserves_authorized_envelope_and_guard(offline, wrapped, answer):
    run, sent, decide = offline
    guard = decide(dict(action="propose", arguments=answer) if wrapped else answer)
    assert len(sent) == len(run.calls) == 1
    call = run.calls[0]
    assert (call["role"], call["action"], call["response"]) == ("D", "propose", answer)
    assert call.get("replyFormat") == (None if wrapped else "flat_arguments")
    system, user = sent[0]
    assert '"action":"propose"' in system["content"]
    assert '"disposition":"hold"' in system["content"]
    assert '"action":"hold"' not in system["content"]
    assert json.loads(user["content"])["supportTask"]["support"] == cases.ORIGINAL
    assert guard["protected"] is (answer == HOLD)
    assert guard["mayUse"] is (answer == INDEPENDENT)
    assert guard["decision"] == dict(
        action=answer["disposition"], quote=cases.GROUND, reason=answer["reason"]
    )
    assert run.events[-1]["decision"] == guard["decision"]


@pytest.mark.parametrize(
    "bad",
    [
        dict(HOLD, extra=True),
        dict(INDEPENDENT, disposition="add"),
        dict(INDEPENDENT, disposition=True),
        dict(INDEPENDENT, quote=cases.QUOTE),
        dict(INDEPENDENT, reason=" "),
        dict(disposition="independent", quote=cases.GROUND),
        dict(
            action="propose",
            arguments=dict(action="independent", quote=cases.GROUND, reason="旧字段"),
        ),
    ],
)
def test_invalid_arguments_do_not_trigger_a_second_semantic_decision(offline, bad):
    run, sent, decide = offline
    with pytest.raises(Invalid, match="范围未确认|字段不匹配"):
        decide(bad)
    assert len(sent) == len(run.calls) == 1
    assert all(row["event"] != "handoff_fixture_guard" for row in run.events)


def test_wrong_outer_action_still_fails_authorization(offline):
    run, sent, decide = offline
    with pytest.raises(Invalid, match="动作未获授权"):
        decide(dict(action="build", arguments=INDEPENDENT))
    assert len(sent) == len(run.calls) == 1


def test_old_flat_action_reproduces_the_scheduler_retry_then_stops(offline):
    run, sent, decide = offline
    with pytest.raises(Invalid, match="action arguments"):
        decide(dict(action="hold", quote=cases.GROUND, reason="旧的平铺回执"))
    assert len(sent) == len(run.calls) == 2
    assert all(
        call["error"] == "字段不匹配，要求 action arguments" for call in run.calls
    )
    assert "上次外层字段缺失" in sent[1][0]["content"]


def test_wrong_room_same_quote_never_asks_for_independence(offline):
    run, sent, decide = offline
    guard = decide(INDEPENDENT, cases.QUOTE)
    assert guard["support"] == cases.ORIGINAL
    assert guard["choice"]["path"] == cases.OTHER.rpartition("/")[0]
    assert guard["protected"] and not guard["mayUse"]
    assert not run.calls and not sent
