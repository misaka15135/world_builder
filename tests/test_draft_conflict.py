"""DraftConflict-1. Synthetic poses in local metres, no live model."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_assembly_draft import CORE, SITE, TASK, Agent, build, edit
from wb import assembly
from wb import assembly_draft as draft
from wb import draft_conflict as conflict
from wb.common import Invalid


def crossed():
    book = draft.Drafts(SITE, assembly.MATERIALS)
    assert book.record(CORE)["valid"]
    bars = [
        ["横", 3, "front", 0, 0, 0.52, 0.02, 0.03, "oak"],
        ["竖", 3, "front", 0.24, 0, 0.025, 0.02, 0.41, "iron"],
    ]
    assert not book.record([*CORE, *bars], 1)["valid"]
    return book


def test_menu_is_noncommitting_and_references_match_executed_geometry():
    book = crossed()
    initial = deepcopy(vars(book))
    menu = conflict.measure(book, 2)
    assert vars(book) == initial and menu["focus"] == [4, 5]
    assert {"layer", "slide"} <= {o["kind"] for o in menu["options"]}
    identities = set()
    for option in menu["options"]:
        b = deepcopy(book)
        command = conflict.resolve(menu, dict(pick=option["ref"], reason="实测接触"))
        result = b.control(command)
        assert result["valid"] and not result["overlapsM"] and not result["outside"]
        assert result["geometry"] not in identities
        identities.add(result["geometry"])
        assert [r["new"] for r in result["diff"]["boundsChangedM"]] == option["moved"]
        assert option["after"] == conflict.relation(
            result, [4, 5], option["change"]["id"]
        )
        if option["kind"] == "layer":
            assert result["bodies"][4]["chain"] == [1, 2, 3, 4, 5]
            assert option["after"] == [dict(position="件5在件4前方", gapM=0)]
            assert option["centerShiftM"][1] == -0.02


@pytest.mark.parametrize("bad", ["1A", "2Z", "", None, True, ["2A", "2B"], "2A 2B"])
def test_no_default_and_no_stale_or_multiple_choices(bad):
    book = crossed()
    menu = conflict.measure(book, 2)
    with pytest.raises(Invalid):
        conflict.resolve(menu, dict(pick=bad, reason="说明"))
    with pytest.raises(Invalid):
        conflict.resolve(menu, dict(pick="2A", change=[], reason="歧义"))
    assert book.latest_valid == 1 and list(book.states) == [1, 2]


def test_author_can_decline_restore_or_propose_directly():
    book = crossed()
    menu = conflict.measure(book, 2)
    assert book.control(conflict.resolve(menu, dict(pick="stop", reason="不可用")))[
        "stop"
    ]
    assert (
        book.control(conflict.resolve(menu, dict(pick="back", reason="回到主体")))[
            "draft"
        ]
        == 1
    )
    proposed = conflict.resolve(
        menu, dict(change=[dict(id=5, on=4, face="front", u=-0.42)], reason="另提靠位")
    )
    assert book.control(proposed)["valid"]
    assert book.states[3]["mounts"][4][3] == -0.42 and not book.tried
    assert not any(o["change"].get("u") == -0.42 for o in menu["options"])


def test_overflow_is_distinct_and_does_not_offer_fictitious_contact():
    book = draft.Drafts(SITE, assembly.MATERIALS)
    rows = deepcopy(CORE)
    rows[1][7] = 1.9
    assert not book.record(rows)["valid"]
    menu = conflict.measure(book, 1)
    assert menu["focus"] == [2] and menu["overlapM"] is None and menu["back"] is None
    assert menu["outsideM"] == [0, 0, 0.1]
    with pytest.raises(Invalid):
        conflict.resolve(menu, dict(pick="back", reason="无可退稿"))
    option = next(o for o in menu["options"] if o["kind"] == "resize")
    assert option["after"] == [] and option["change"] == dict(id=2, h=1.8)
    assert book.control(
        conflict.resolve(menu, dict(pick=option["ref"], reason="保留顶面"))
    )["valid"]


def test_author_chooses_direction_after_noop_without_other_tool_catalog():
    book = draft.Drafts(SITE, assembly.MATERIALS)
    rows = [*CORE, ["4", 2, "front", 0, 0, 0.36, 0.02, 0.04, "oak"]]

    class Author(Agent):
        model = SimpleNamespace(draft_conflicts=True)

        def ask(self, role, action, guide, context, *args, **kw):
            if "conflict" in context:
                assert "nextTools" not in context and "snapshots" not in context
                assert (
                    role == "E"
                    and not kw.get("images")
                    and context["attemptsLeft"] == 6
                )
                option = next(
                    o
                    for o in context["conflict"]["options"]
                    if o["kind"] == "slide"
                    and o["after"][0]["position"] == "件4在件3上方"
                )
                return dict(pick=option["ref"], reason="选上方")
            return super().ask(role, action, guide, context, *args, **kw)

    agent = Author(edit(1, dict(id=4, v=0)), build(2))
    proposal, _ = draft.draft(
        agent,
        TASK,
        1,
        dict(intent="面板上方", gap={}, materials=assembly.MATERIALS),
        dict(name="试件", mounts=rows),
        SITE,
        book,
    )
    assert proposal["mounts"][3][4] > 0 and rows[3][4] == 0
    assert len([name for name, e in agent.events if name == "draft_conflict"]) == 1
    assert book.tried == {2}


def test_material_edit_is_separate_from_structural_delta():
    book = crossed()
    changed = book.control(edit(1, dict(id=3, material="jade")))
    assert changed["valid"] and changed["diff"]["boundsChangedM"] == []
    assert changed["diff"]["modified"][0]["fields"] == dict(material=["iron", "jade"])
    with pytest.raises(Invalid):
        book.control(edit(1, dict(id=3, material="absent")))
    assert len(book.states) == 3 and book.states[1]["mounts"] == CORE


def test_valid_noop_exposes_applied_edit_and_limits_next_action_to_same_draft():
    book = draft.Drafts(SITE, assembly.MATERIALS)
    agent = Agent(edit(1, dict(id=3, w=0.54)), edit(2, dict(id=3, w=0.54)), build(2))
    agent.model = SimpleNamespace(draft_conflicts=True)
    proposal, _ = draft.draft(
        agent,
        TASK,
        1,
        dict(intent="操作面", gap={}, materials=assembly.MATERIALS),
        dict(name="试件", mounts=CORE),
        SITE,
        book,
    )
    ctx = agent.calls[-1][1]
    assert "edit" not in ctx["nextTools"] and ctx["nextTools"]["build"] == [2]
    assert ctx["current"]["3"][5] == proposal["mounts"][2][5] == 0.54
    assert ctx["alreadyApplied"]["modified"][0]["fields"] == dict(w=[0.6, 0.54])
    assert set(book.states) == {1, 2}


def test_floor_count_retry_changes_only_mismatched_column_and_is_idempotent():
    from wb import interiors

    row = ["工位", 4, "oak", "paired", ["workbench", "locker"], [2, 1], "open", ["cut"]]
    valid = ["工位", 3, "oak", "paired", ["workbench"], [1], "door", ["join"]]
    original = dict(north=[row], south=[valid], level=1)
    old = deepcopy(original)
    author = Agent(dict(byStation={"2": "join", "1": "cut"}, reason="工序对应"))
    answers = {}
    fixed = interiors.reconcile_mounts(author, TASK, "制作", original, answers)
    assert original == old
    assert fixed["north"] == [[*row[:7], ["cut", "join"]]] and fixed["south"] == [valid]
    assert interiors.reconcile_mounts(author, TASK, "制作", original, answers) == fixed
    assert len(author.calls) == 1 and author.calls[0][1]["stationIds"] == ["1", "2"]
    with pytest.raises(Invalid):
        interiors.check_mounts(row[7], row[4], row[5])
    interiors.check_mounts(fixed["north"][0][7], row[4], row[5])


@pytest.mark.parametrize(
    "values",
    [{}, {"1": "cut"}, {"1": "x", "2": "join"}, {"1": "cut", "2": "join", "3": "cut"}],
)
def test_indexed_station_choices_cannot_change_capacity(values):
    from wb import interiors

    row = ["台", 4, "oak", "paired", ["workbench"], [2], "door", ["join"]]
    author = Agent(dict(byStation=values, reason="分工"))
    with pytest.raises(Invalid):
        interiors.reconcile_mounts(
            author, TASK, "制作", dict(north=[row], south=[], level=1), {}
        )
    assert row[-1] == ["join"]


def test_reopened_menu_does_not_reuse_a_consumed_label():
    book = crossed()
    old = conflict.measure(book, 2)
    choice = dict(pick=old["options"][0]["ref"], reason="改案")
    assert book.control(conflict.resolve(old, choice))["valid"]
    later = conflict.measure(book, 2)
    assert later["options"] == old["options"][1:]
    with pytest.raises(Invalid):
        conflict.resolve(later, choice)


def test_no_extra_mount_request_for_confirmed_changes():
    from wb import interiors

    agent = Agent()
    agent.approved_changes = {"confirmed": True}
    row = ["台", 3, "oak", "paired", ["workbench"], [2], "wide", ["join"]]
    initial = dict(north=[row], south=[], level=1)
    assert interiors.reconcile_mounts(agent, TASK, "原要求", initial, {}) is initial
    assert not agent.calls
