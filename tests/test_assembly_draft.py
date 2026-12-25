"""AssemblyDraft-1. Test-only geometry in local metres, no live model calls."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import assembly
from wb import assembly_draft as draft
from wb.common import Invalid

SITE = dict(wall="north", limitM=[1.4, 0.9, 1.95], centerM=[0, 0])
TASK = SimpleNamespace(id="t")
CORE = [
    ["1", 0, "top", 0, 0, 0.8, 0.4, 0.15, "oak"],
    ["2", 1, "top", 0, 0, 0.7, 0.2, 0.8, "brass"],
    ["3", 2, "front", 0, 0, 0.6, 0.03, 0.55, "iron"],
]
EXTRA = ["4", 2, "front", 0, 0, 0.45, 0.02, 0.5, "jade"]


def edit(ref, *items, remove=None):
    return dict(
        tool="edit", draft=ref, change=list(items), remove=remove or [], reason="修订"
    )


def append(ref, *items):
    return dict(tool="append", draft=ref, mounts=list(items), reason="补足")


def build(ref):
    return dict(tool="build", draft=ref, reason="确认")


@pytest.fixture
def book():
    session = draft.Drafts(SITE, assembly.MATERIALS)
    first = session.record(deepcopy(CORE))
    assert first["valid"] and first["draft"] == 1
    return session


def test_incremental_build_immutable_core_and_reparent(book):
    original = deepcopy(book.states[1])
    conflict = book.control(append(1, EXTRA))
    assert not conflict["valid"] and book.latest_valid == 1
    assert conflict["lockedPairs"] == [
        dict(ids=[3, 4], axes="XZ", minOverlapM=[0.35, 0.25])
    ]
    assert conflict["diff"]["appended"] == [4]
    with pytest.raises(Invalid):
        book.control(build(2))
    fixed = book.control(edit(2, dict(id=4, on=3)))
    assert fixed["valid"] and fixed["bodies"][-1]["chain"] == [1, 2, 3, 4]
    assert fixed["diff"]["modified"] == [dict(old=4, new=4, fields=dict(on=[2, 3]))]
    assert book.states[1] == original and not book.states[2]["valid"]
    assert book.control(build(3))["build"] == 3
    with pytest.raises(Invalid):
        book.control(build(3))
    assert book.control(build(1))["build"] == 1


def test_geometry_not_intention_controls_duplicates(book):
    reply = edit(1, dict(id=2, h=0.8))
    reply["reason"] = "已经降低"
    same = book.control(reply)
    assert same["duplicateOf"] == 1 and same["diff"]["modified"] == []
    # The new u has no effect on an oversized child.
    larger = book.control(edit(1, dict(id=3, w=0.81)))
    assert larger["valid"]
    assert book.control(edit(2, dict(id=3, u=0.7)))["duplicateOf"] == 2
    assert book.latest_valid == 2 and len(book.states) == 2


def test_excess_height_and_remaining_dimensions_are_real(book):
    high = book.control(edit(1, dict(id=2, h=1.87)))
    assert not high["valid"] and high["outside"][0] == [2, 0, 0, 0.07]
    assert high["bodies"][1]["remainingM"][-1] == -0.07
    low = book.control(edit(2, dict(id=2, h=1.75)))
    assert low["valid"] and low["bodies"][1]["remainingM"][-1] == 0.05
    assert low["diff"]["modified"][0]["fields"] == dict(h=[1.87, 1.75])


def test_remove_and_renumber_only_when_requested(book):
    piece = ["5", 2, "back", 0, 0, 0.2, 0.03, 0.12, "teal"]
    book.control(append(1, EXTRA, piece))
    amended = book.control(edit(2, remove=[4]))
    assert amended["valid"] and amended["diff"]["removed"] == [4]
    assert amended["diff"]["modified"][0] == dict(old=5, new=4, fields={})
    assert len(book.states[2]["mounts"]) == 5
    with pytest.raises(Invalid):
        book.control(edit(3, remove=[2]))


@pytest.mark.parametrize(
    "bad",
    [
        build(True),
        build(0),
        append(1),
        append(1, *([EXTRA] * 5)),
        edit(1, dict(id=2, on=3)),
        edit(1, dict(id=2, h="0.5")),
        dict(tool="invent", draft=1, reason="说明"),
    ],
)
def test_rejected_action_does_not_change_drafts(book, bad):
    with pytest.raises(Invalid):
        book.control(bad)
    assert list(book.states) == [1] and book.latest_valid == 1


class Agent:
    model = SimpleNamespace(vision=False)

    def __init__(self, *items):
        self.items = iter(items)
        self.calls = []
        self.events = []

    def log(self, event, **data):
        self.events.append((event, data))

    def check(self):
        pass

    def ask(self, role, action, guide, context, *args, **kw):
        self.calls.append((role, context))
        return next(self.items)


def test_explicit_rollback_to_verified_core_after_invalid_addition():
    session = draft.Drafts(SITE, assembly.MATERIALS)
    agent = Agent(append(1, EXTRA), build(2), build(1))
    initial = dict(name="试件", mounts=CORE, wall="north", purpose="实测")
    proposal, parts = draft.draft(
        agent,
        TASK,
        1,
        dict(intent="检查", gap={}, materials=assembly.MATERIALS),
        initial,
        SITE,
        session,
    )
    assert proposal == initial and len(parts) == 3
    assert [c[0] for c in agent.calls] == ["E"] * 3
    assert agent.calls[1][1]["lastValid"] == 1 and agent.calls[1][1]["recent"] == 2
    assert agent.calls[2][1]["previous"]["error"]
    assert session.tried == {1}


def test_no_implicit_build_or_pruning_on_stalled_revision():
    session = draft.Drafts(SITE, assembly.MATERIALS)
    agent = Agent(*[edit(1, dict(id=2, h=0.8)) for _ in range(7)])
    assert (
        draft.draft(
            agent,
            TASK,
            1,
            dict(intent="检查", gap={}, materials=assembly.MATERIALS),
            dict(name="试件", mounts=CORE),
            SITE,
            session,
        )
        is None
    )
    assert (
        not session.tried
        and agent.events[-1][0] == "draft_stalled"
        and len(agent.calls) == 2
    )


def test_feature_audit_uses_only_actual_leaf_ids():
    data = dict(detail=dict(localM=[[], []], boxesM=[["oak"], ["iron"]]), blind={})
    quotes = draft.criteria(
        Agent(dict(quotes=["外壳", "面板"])), TASK, "外壳和面板", {}
    )
    with pytest.raises(Invalid):
        draft.criteria(Agent(dict(quotes=["添加物"])), TASK, "外壳和面板", {})
    for ids in ([], [True], [3], [1, 1]):
        run = Agent(
            dict(
                checks=[dict(ids=[1], reason="外壳"), dict(ids=ids, reason="未能确认")]
            )
        )
        features = draft.check_features(run, TASK, 1, quotes, data, ["a", "b"], None)
        assert features[0]["paths"] == ["a"] and not features[1]["paths"]
        assert bool(features[1].get("invalid")) == bool(ids)
        assert [x["quote"] for x in features] == quotes
    unmatched = draft.check_features(
        Agent(dict(checks=[dict(ids=[1], reason="外壳")])),
        TASK,
        1,
        quotes,
        data,
        ["a", "b"],
        None,
    )
    assert all(item["invalid"] and not item["paths"] for item in unmatched)


def test_tried_geometry_not_offered_and_semantic_feedback_persists(book):
    book.control(build(1))
    agent = Agent(
        edit(1, dict(id=3, h=0.55)),
        dict(
            tool="array",
            draft=1,
            row=["件", 3, "front", 0, 0, 0.03, 0.03, 0.4, "oak"],
            axis="u",
            count=5,
            start=-0.8,
            end=0.8,
            reason="依据",
        ),
        build(2),
    )
    trial = dict(
        error=dict(
            blind=dict(observed="实物待改"), fieldCheck=dict(features=[dict(paths=[])])
        ),
        intent="检查",
        gap={},
        materials=assembly.MATERIALS,
    )
    proposal, _ = draft.draft(
        agent, TASK, 2, trial, dict(name="试件", mounts=CORE), SITE, book
    )
    assert [r[3] for r in proposal["mounts"][3:]] == [-0.8, -0.4, 0, 0.4, 0.8]
    assert "build" not in agent.calls[0][1]["nextTools"]
    assert agent.calls[1][1]["rejectedTrial"]["blind"]["observed"] == "实物待改"
    assert agent.calls[2][1]["nextTools"]["build"] == [2]
    assert book.states[1]["mounts"] == CORE


def test_known_lock_forbids_offset_only_successor(book):
    book.control(append(1, EXTRA))
    assert not book.control(edit(2, dict(id=4, v=0.95)))["valid"]
    assert len(book.states) == 2 and book.latest_valid == 1
    assert book.tools(False)["append"] == [1]
    assert "edit" not in book.tools(True)
    assert book.control(edit(2, dict(id=4, on=3)))["valid"]


@pytest.mark.parametrize(
    "kw",
    [
        dict(axis="z"),
        dict(count=True),
        dict(count=13),
        dict(start=1),
        dict(row=[]),
        dict(row=[*EXTRA[:1], 5, *EXTRA[2:]]),
    ],
)
def test_array_requires_author_explicit_ranges_and_prior_parent(book, kw):
    op = dict(
        tool="array",
        draft=1,
        axis="u",
        row=EXTRA,
        count=3,
        start=-1,
        end=1,
        reason="说明",
    )
    with pytest.raises(Invalid):
        book.control(dict(op, **kw))
    assert len(book.states) == 1


def test_named_attachment_and_propagated_bounds_are_explicit(book):
    book.control(append(1, EXTRA))
    attach = dict(
        tool="attach",
        draft=2,
        part="4",
        parent="3",
        face="front",
        u=0,
        v=0,
        reason="贴在第三件前方",
    )
    changed = book.control(attach)
    assert changed["valid"] and changed["diff"]["modified"] == [
        dict(old=4, new=4, fields={"on": [2, 3]})
    ]
    resized = book.control(
        dict(tool="resize", draft=3, part="2", axis="h", valueM=0.92, reason="加高")
    )
    assert resized["valid"]
    assert [row["old"] for row in resized["diff"]["boundsChangedM"]] == [2, 3, 4]
    assert book.context(4)["snapshots"]["4"]["names"]["4"] == 4
    for op in (
        dict(attach, part="2"),
        dict(attach, parent="缺失"),
        dict(attach, part=None),
    ):
        with pytest.raises(Invalid):
            book.control(op)
    # The agent's explanation does not override the selected parent.
    same = book.control(dict(attach, parent="2"))
    assert same["duplicateOf"] == 2 and same["diff"]["modified"] == []


def test_non_unique_labels_cannot_drive_named_edits(book):
    child = EXTRA.copy()
    child[0] = "2"
    book.control(append(1, child))
    assert "2" not in book.context(2)["snapshots"]["2"]["names"]
    with pytest.raises(Invalid):
        book.control(
            dict(tool="resize", draft=2, part="2", axis="h", valueM=0.9, reason="说明")
        )


@pytest.mark.parametrize("bad", ["missing", "bad_id", "veto", "uncertain", None])
def test_complete_trial_uses_feature_guard_real_mesh_station_and_f(bad):
    from tests.test_floor_review import floor
    from wb import architecture, components, geometry, sight

    if not geometry.detect():
        pytest.skip("Blender required")
    c = floor()
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, lambda: True))
    room = c.subdivision["level1"][1]
    offers = assembly.sites(c, room)
    key = room["id"]
    path = key + "/assembly1"
    gap = dict(
        activity="操作", id=key, quote="面板", status="uncertain", reason="缺部件"
    )
    # The gap includes the quoted requirement, while assessment rows carry
    # only the four fields accepted by floor_review.activities.
    prior = {k: v for k, v in gap.items() if k != "quote"}
    summary = dict(assessment=dict(checks=[prior]), floorParts=[dict(id=key)])
    request = dict(
        tool="shared", surface=path + "/module3", widthM=0.6, reason="操作面"
    )
    operation = append(1, ["配件", 2, "back", 0, 0, 0.1, 0.03, 0.1, "oak"])
    agent = Agent(
        dict(quotes=["面板"]),
        dict(wall="north", name="新件", mounts=CORE, purpose="实测"),
        operation,
        build(2),
        dict(observed="匿名三层结构", unknown="未知"),
        dict(core=[3], surface=3, status="match", reason="实测面板"),
        dict(
            checks=[
                dict(
                    ids=[] if bad == "missing" else [50] if bad == "bad_id" else [3],
                    reason="构件对应",
                )
            ]
        ),
        request,
        dict(
            decision="adopt",
            status="uncertain" if bad == "uncertain" else "supported",
            reason="改善",
        ),
        {"pass": bad != "veto", "issues": ["未通过"] if bad == "veto" else []},
        dict(tool="stop", reason="未达到要求"),
    )
    agent.model = SimpleNamespace(vision=False, assembly_drafts=True)
    agent.active = lambda: True
    old = dict(
        choice=dict(quote="面板"),
        assetHash=initial[1].id,
        verdict=dict(status="missing"),
        blind={},
    )
    built, review = assembly.attempt(
        SimpleNamespace(run=agent, builder=builder),
        TASK,
        dict(intent="面板", rooms=[sight.inventory(c)[1]]),
        initial,
        summary,
        offers,
        gap,
        inspection=dict(spec=None, proof=old, tool="scan"),
    )
    check = next(data for name, data in agent.events if name == "fixture_trial_check")
    assert check["verified"] == (bad not in ("missing", "bad_id")), check.get(
        "access", {}
    ).get("status")
    assert check["stationView"]["sampled"] and not check["lost"]
    assert check["activityEvidence"]["physical"]["surfacePaths"] == [path + "/module3"]
    assert not c.subdivision["level1"][1].get("assemblies")
    if bad:
        assert built is initial and review is summary
        assert agent.calls[-1][1]["rejectedTrial"] and agent.calls[-1][1]["nextTools"][
            "build"
        ] == [1]
    else:
        assert review["addition"]["path"] == path
        assert review["addition"]["features"][0]["paths"] == [path + "/module3"]
        assert review["addition"]["blind"]["observed"] == "匿名三层结构"
        assert built[1].id != initial[1].id and len(built[0].index.members(path)) == 4
        assert all(
            components.within(k, path) for k in components.difference(c, built[0])
        )


def test_earlier_valid_snapshot_can_be_read_and_reused_without_new_geometry(book):
    book.control(append(1, EXTRA))
    book.control(edit(2, dict(id=4, on=3)))
    assert book.tools(False, 3)["inspect"] == [1, 2]
    choice = book.control(dict(tool="inspect", draft=1, reason="对照原案"))
    assert list(book.states) == [1, 2, 3] and choice["draft"] == 1
    assert book.context(1)["snapshots"]["1"]["mounts"] == CORE
    assert book.control(build(1))["build"] == 1
    assert (
        book.last_trial == 1
        and book.latest_valid == 3
        and book.context(1)["lastTrial"] == 1
    )
