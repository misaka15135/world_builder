"""VisionRooms-2. Isolated WIR floor manifest and scripted Q, no external services."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import handoff
from wb import vision_room_scope as scope
from wb import vision_rooms as rooms
from wb.common import Invalid, canonical, digest

ROOM, ENTRY = "level1/room1", "level1/entry"
DATA = [
    dict(id=ROOM, parts={"top": 1}),
    dict(id=ENTRY, parts={"leg": 2}),
]
TASK = SimpleNamespace(id="private")


def built():
    c = SimpleNamespace(
        subdivision={
            "level1": [
                dict(id=ROOM, name="内部房名"),
                dict(id=ENTRY, entrySlots=[["private"]], name="内部入口名"),
            ]
        },
        room_parts={ROOM: [0], ENTRY: [1, 2]},
        index=SimpleNamespace(
            paths=[
                ROOM + "/a/top1",
                ENTRY + "/b/leg1",
                ENTRY + "/b/leg2",
            ]
        ),
        cells=[
            ["level1", "top", "oak"],
            ["level1", "leg", "oak"],
            ["level1", "leg", "oak"],
        ],
    )
    return c, SimpleNamespace(id="mesh")


def reply(key, text="一件", **kw):
    return dict(id=key, observed=text, **kw)


class Run:
    def __init__(self, *answers):
        self.calls = []
        self.events = []
        self.answers = iter(answers)

    def ask(self, role, action, guide, context, *, retry):
        assert role == "Q" and action == "assess" and not retry
        assert set(context) == {"physical"}
        self.calls.append(deepcopy(context["physical"]))
        return dict(uses=next(self.answers))

    def log(self, event, **kwargs):
        assert event == "vision_rooms"
        self.events.append(kwargs)


def test_entry_is_bound_to_current_inventory_but_q_sees_only_anonymous_counts():
    draft = built()
    run = Run([reply(ENTRY, "两条腿"), reply(ROOM)])
    data = [dict(r, name="内部房名", source="private") for r in DATA]
    result = rooms.recognize(run, TASK, data, asset_hash="mesh", built=draft)
    assert result["ready"] and run.calls == [DATA]
    assert result["expected"] == [ROOM, ENTRY]
    assert result["uses"] == [reply(ROOM), reply(ENTRY, "两条腿")]
    event = run.events[0]
    assert event["sent"] == [ROOM, ENTRY] and event["returnedIds"] == [ENTRY, ROOM]
    assert event["sentHash"] == result["physicalHash"] == digest(canonical(DATA))
    assert event["assetHash"] == "mesh" and event["cellsHash"] == digest(
        canonical(draft[0].cells)
    )
    assert event["roomPathsHash"] == result["roomPathsHash"]
    assert scope.owns(ENTRY, ENTRY + "/b")
    assert not scope.owns(ROOM, ENTRY + "/b")
    assert rooms.recognize(Run(result["uses"]), TASK, DATA)["ready"]


def test_no_cross_credit_or_repeated_answer_on_entry_clarification():
    run = Run(
        [reply(ROOM), reply(ROOM), reply(ENTRY, "借用 " + ROOM), reply("level1/room9")],
        [reply(ROOM, "错误覆盖"), reply(ENTRY, "存疑", status="uncertain")],
    )
    result = rooms.recognize(run, TASK, DATA, built=built())
    assert not result["ready"] and run.calls == [DATA, DATA[1:]]
    first, second = result["attempts"]
    assert first["issues"]["duplicate"] == [2]
    assert first["issues"]["mixed"] == [3] and first["issues"]["extra"] == [4]
    assert second["issues"]["mixed"] == [1]
    assert second["sentHash"] == digest(canonical(DATA[1:]))
    assert result["uses"][0] == reply(ROOM)
    assert result["objections"] == [reply(ENTRY, "存疑", status="uncertain")]


@pytest.mark.parametrize(
    "key",
    [
        "level1/entry2",
        "level1/entry/x",
        "level1/entry/..",
        "level2/entry",
        "level2/room1",
        "level1/room0",
        "level1/room01",
        "level1/room１",
        "level1/ENTRY",
    ],
)
def test_address_grammar_is_limited_to_generated_first_floor_ids(key):
    run = Run()
    with pytest.raises(Invalid):
        rooms.recognize(run, TASK, [dict(id=key, parts={"leg": 1})])
    assert not run.calls


@pytest.mark.parametrize(
    "case",
    [
        "invented",
        "duplicate",
        "omitted",
        "extra",
        "count",
        "slots",
        "scope",
        "index",
        "reused",
        "duplicateLeaf",
        "stale",
    ],
)
def test_mismatched_manifest_never_reaches_q(case):
    draft = built()
    c = draft[0]
    data = deepcopy(DATA)
    if case == "invented":
        data[1]["id"] = "level1/room2"
    elif case == "duplicate":
        data.append(data[1])
    elif case == "omitted":
        data.pop()
    elif case == "extra":
        c.subdivision["level1"].pop()
    elif case == "count":
        data[1]["parts"]["leg"] = 3
    elif case == "slots":
        del c.subdivision["level1"][1]["entrySlots"]
    elif case == "scope":
        c.index.paths[1] = ROOM + "/b/leg1"
    elif case == "index":
        c.room_parts[ENTRY][0] = -1
    elif case == "reused":
        c.room_parts[ENTRY] = [1, 1]
    elif case == "duplicateLeaf":
        c.index.paths[2] = c.index.paths[1]
    elif case == "stale":
        draft[1].id = "replacement"
    run = Run()
    with pytest.raises(Invalid):
        rooms.recognize(run, TASK, data, asset_hash="mesh", built=draft)
    assert not run.calls


def test_reply_cannot_cross_a_same_count_draft_change():
    draft = built()
    run = Run()

    def ask(*args, **kwargs):
        draft[0].cells[1][2] = "walnut"
        return dict(uses=[reply(ROOM), reply(ENTRY)])

    run.ask = ask
    with pytest.raises(Invalid, match="实物已变化"):
        rooms.recognize(run, TASK, DATA, built=draft)
    assert not run.events


def test_other_floor_or_undeclared_entry_cannot_appear_in_a_description():
    run = Run([reply(ROOM, "沿用 " + ENTRY)], [reply(ROOM, "沿用 level2/room1")])
    result = rooms.recognize(run, TASK, DATA[:1])
    assert result["unresolved"] == [ROOM] and not result["ready"]
    assert all(r["issues"]["mixed"] == [1] for r in result["attempts"])


def test_handoff_receives_both_actual_ids_without_auto_approving_entry(monkeypatch):
    """Replay the public room_checks → early handoff payload with an isolated D."""
    draft = built()
    run = Run([reply(ENTRY), reply(ROOM)])
    reading = rooms.recognize(run, TASK, DATA, built=draft)
    assert reading["ready"]
    checks = [
        dict(id=k, status="uncertain", activity="取放", reason="待核实")
        for k in (ROOM, ENTRY)
    ]
    summary = dict(assessment=dict(checks=checks, decision="uncertain"))
    received = []

    def decide(run, parent, initial, request):
        received.append(request)
        return dict(skip="保留未决")

    monkeypatch.setattr(handoff.sight, "inventory", lambda c: c.subdivision["level1"])
    monkeypatch.setattr(handoff.responsibility, "decide", decide)
    flow = SimpleNamespace(
        run=SimpleNamespace(
            approved_changes=None,
            tasks={},
            log=lambda *a, **kw: None,
        )
    )
    selected, checked = handoff.review(
        flow,
        SimpleNamespace(id="parent", depth=1),
        "D",
        "取放",
        {},
        draft,
        summary,
        reading["uses"],
        early=True,
    )
    assert selected is draft and checked["assessment"]["decision"] == "uncertain"
    assert len(received) == 1
    for key in ("inventory", "blind", "checks"):
        assert [r["id"] for r in received[0][key]] == [ROOM, ENTRY]
