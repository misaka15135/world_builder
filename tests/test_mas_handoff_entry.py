"""EntryInquiry-1. Synthetic occupied furniture in ENU m, no model or construction."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import access, handoff, handoff_entry, sight
from wb.common import Invalid
from wb.tasks import Scheduler

OWNER = "building"
ENTRY = "level1/entry"
PEER = "level1/room1"
GROUP = ENTRY + "/desk1"
SUPPORT = GROUP + "/top1"
BOOK = GROUP + "/book1"
OTHER = PEER + "/desk1/top1"
PLAN = dict(
    main=ENTRY,
    aux=PEER,
    mainQuote="甲台放画册",
    auxQuote="乙室另备一册",
    link="同一物件",
    gap="未证实",
)
TEXT = PLAN["mainQuote"] + "。" + PLAN["auxQuote"]


@pytest.fixture
def scene(monkeypatch):
    rows = [
        dict(
            id=ENTRY, name="入口", entrySlots=["desk 1 1 2"], groups=[dict(path=GROUP)]
        ),
        dict(id=PEER, name="内室", groups=[dict(path=PEER + "/desk1")]),
    ]
    boxes = {
        SUPPORT: [0, 0, 0.9, 1.6, 0.8, 1],
        BOOK: [0.1, 0.1, 1, 0.2, 0.25, 1.05],
        OTHER: [2, 0, 0.9, 3.6, 0.8, 1],
        ENTRY + "/slab1": [-3, -2, 0, 4, 4, 0.12],
    }
    c = SimpleNamespace(
        subdivision=dict(level1=rows),
        index=SimpleNamespace(paths=list(boxes)),
        cells=[[p] for p in boxes],
    )
    built = (c, SimpleNamespace(id="source"), {}, {})
    monkeypatch.setattr(sight, "inventory", lambda _: deepcopy(rows))
    monkeypatch.setattr(access, "geometry", lambda *_: deepcopy(boxes))
    monkeypatch.setattr(
        access, "fronts", lambda _: {GROUP: "south", PEER + "/desk1": "south"}
    )
    monkeypatch.setattr(
        access, "shared_state", lambda *_: dict(stationsM={GROUP: [0.5, -0.6]})
    )
    monkeypatch.setattr(handoff, "exchange", lambda *a, **kw: pytest.fail("未授权试建"))
    return built, rows, boxes


def proposal(info):
    return dict(
        sourceRef=info["sourceRef"],
        role="main",
        support=SUPPORT,
        site="1",
        clearanceM=[0.05, 0.05, 0.12],
        keepAll=True,
        reason="只核对台面，保留原册页和过道",
    )


def review(scene, answer):
    built, rows, boxes = scene
    run = Scheduler(SimpleNamespace(portable_design=True, content_trials=True), {})
    parent = run.delegate(None, "建筑", {OWNER}, "offline")
    arrival = run.part(parent, OWNER, "arrival", "入口")
    owner_state = deepcopy(parent.delegated)
    original = deepcopy((built[0].cells, rows, boxes))
    seen = []

    def ask(role, action, guide, data, *a, **kw):
        seen.append(role)
        assert "entryRequest" in guide
        return answer(data["entrySurvey"])

    run.ask = ask
    checks = [
        dict(id=row["id"], activity="核对", status="uncertain", reason="未验证")
        for row in rows
    ]
    selected, summary = handoff.review(
        SimpleNamespace(run=run),
        parent,
        OWNER,
        TEXT,
        {},
        built,
        dict(assessment=dict(checks=checks)),
        [dict(observed="原件")],
        early=True,
    )
    assert selected is built and original == (built[0].cells, rows, boxes)
    assert (
        owner_state == parent.delegated
        and len(run.tasks) == 2
        and arrival.state == "active"
    )
    assert seen == ["D"] and not any(
        e["event"] in ("propose", "responsibility_claim") for e in run.events
    )
    if "handoff" not in summary:
        assert not any(e["event"] == "handoff_entry_return" for e in run.events)
        return None
    assert (
        not summary["handoff"]["adopted"]
        and summary["assessment"]["decision"] == "uncertain"
    )
    row = summary["handoff"]["entryInquiry"]
    retained = {item["id"]: item["reason"] for item in summary["assessment"]["checks"]}
    assert retained == {ENTRY: row["reason"], PEER: "未验证"}
    assert row["writeGranted"] is False and row["executor"] is None
    assert row["returnTo"] == dict(
        owner=OWNER, task=parent.id, review="content", preserve="arrival"
    )
    assert [
        e["status"] for e in run.events if e["event"] == "handoff_entry_return"
    ] == [row["status"]]
    return row


def test_current_leaf_request_returns_to_building_without_delegation(scene):
    def answer(info):
        assert list(info["leaves"]) == [SUPPORT] and info["readOnly"]
        return dict(PLAN, entryRequest=proposal(info))

    row = review(scene, answer)
    assert row["status"] == "no_executor" and row["assetHash"] == "source"
    leaf = row["leaf"]
    assert leaf["touch"] == [BOOK] and leaf["stationM"] == [0.5, -0.6]
    assert leaf["quote"] == PLAN["mainQuote"] and leaf["support"] == SUPPORT
    assert leaf["centerM"][2] == 1 and leaf["limitM"][2] == 0.37


@pytest.mark.parametrize(
    "change",
    [
        dict(support=OTHER),
        dict(support=ENTRY + "/slab1"),
        dict(role="aux"),
        dict(site="404"),
        dict(sourceRef="old"),
        dict(clearanceM=[0.1, 0.1, 0.38]),
        dict(clearanceM=[True, 0.1, 0.2]),
        dict(keepAll=False),
        dict(keepAll=1),
        dict(executor="arrival"),
        dict(reason=" "),
    ],
)
def test_untrusted_request_cannot_authorize_or_select_a_fallback(scene, change):
    row = review(
        scene, lambda info: dict(PLAN, entryRequest=dict(proposal(info), **change))
    )
    assert row["status"] == "invalid" and "leaf" not in row


def test_old_plan_remains_blocked_and_skip_stays_terminal(scene):
    assert review(scene, lambda _: PLAN)["status"] == "reserved"
    assert review(scene, lambda _: dict(skip="申请条件不具备")) is None


def test_same_hash_changed_touch_or_reservation_invalidates_prior_survey(scene):
    built, rows, boxes = scene
    original = handoff_entry.survey(built, rows)
    request = proposal(original)
    rows[0]["entrySlots"].append("desk -1 1 2")
    with pytest.raises(Invalid, match="测量"):
        handoff_entry.validate(request, PLAN, handoff_entry.survey(built, rows))
    rows[0]["entrySlots"].pop()
    boxes[BOOK][2] += 0.01
    with pytest.raises(Invalid, match="测量"):
        handoff_entry.validate(request, PLAN, handoff_entry.survey(built, rows))


def test_reserved_leaf_cannot_replace_earlier_binding_or_revive_a_finished_task(scene):
    built, rows, _ = scene
    info = handoff_entry.survey(built, rows)
    plan = dict(
        PLAN, placement=dict(room=ENTRY, original=dict(support=ENTRY + "/desk2/top1"))
    )
    with pytest.raises(Invalid, match="改换"):
        handoff_entry.validate(proposal(info), plan, info)
    run = Scheduler(SimpleNamespace(), {})
    task = run.delegate(None, "建筑", {OWNER}, "offline")
    task.state = "done"
    receipt = handoff_entry.decline(run, task, OWNER, built, PLAN, info, proposal(info))
    assert receipt["returnTo"]["task"] is None and not receipt["writeGranted"]
