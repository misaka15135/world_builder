"""FacadeReview-1. Simulated supplemental observations and live Scheduler grants."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_mas_facade_review import PICK, scheduler
from tests.test_mas_facade_screen import TEXT
from wb import facade_entry, facade_review, facade_visibility
from wb.common import Invalid, canonical, digest
from wb.composition.flow import propose

GROUP = "level1/entry/stand1"
SURFACE = GROUP + "/top1"
DOOR = "structure/facade/south/level1/door1"
INSIDE = "level1/foyer/orientation"
PICKED = dict(
    PICK, target=GROUP, opening="door1", supplement=dict(leaf="top1", turn="none")
)


def issue(owner="layout"):
    return dict(
        owner=owner,
        entry="passage" if owner == "layout" else "threshold",
        blocker={"layout": "", "interior": INSIDE, "facade": DOOR}[owner],
        blockedPx={"layout": 0, "interior": 4, "facade": 17}[owner],
        question="核实原入口视线？",
        preserve="保持门及通路",
        test="在原入口复看",
    )


def observation():
    views = dict(
        threshold=dict(
            leafPx=13,
            upperPx=5,
            projectedPx=34,
            blockers=[(DOOR, 17), (INSIDE, 4)],
            framing=dict(outside=[]),
            cameraMdeg=[[0, -2, 1], [0, 1, 1], 86],
            imageHash="a",
        ),
        passage=dict(
            leafPx=0,
            upperPx=0,
            projectedPx=0,
            blockers=[],
            framing=dict(outside=[SURFACE]),
            cameraMdeg=[[0, 1, 1], [0, 4, 1], 90],
            imageHash="b",
        ),
    )
    return dict(
        views=dict(
            street=dict(base=dict(throughPx=0, elsewherePx=0, otherOpenings={}))
        ),
        supplement=dict(case="base", path=SURFACE, order=list(views), views=views),
    )


def answer(ref):
    return dict(
        view="street",
        throughPx=[0],
        elsewherePx=[0],
        finding="入口观察仍有疑问",
        advice="revisit",
        refer=ref,
        supplementPx=[[13, 5], [0, 0]],
    )


@pytest.mark.parametrize("owner", ["facade", "interior", "layout"])
def test_real_entry_citation_does_not_require_a_visible_neighbor(owner):
    row = answer(issue(owner))
    assert facade_review.assess(row, observation(), ["base"]) == row


@pytest.mark.parametrize(
    "bad",
    [
        dict(owner="interior"),
        dict(owner="layout"),
        dict(owner="content"),
        dict(entry="passage"),
        dict(entry="west"),
        dict(blockedPx=True),
        dict(blockedPx=34),
        dict(blocker=DOOR + "/post1"),
        dict(test=""),
        dict(preserve=""),
        dict(moveM=[1, 0, 0]),
    ],
)
def test_reject_claims_not_bound_to_the_chosen_frame_and_scope(bad):
    with pytest.raises(Invalid):
        facade_review.assess(
            answer(dict(issue("facade"), **bad)), observation(), ["base"]
        )


def test_zero_pixels_alone_or_one_cropped_corner_cannot_prove_outside():
    for clip in (
        dict(outside=[]),
        dict(outside=[], partial=[SURFACE]),
        dict(outside=["level1/room1/stand1/top1"]),
    ):
        e = observation()
        e["supplement"]["views"]["passage"]["framing"] = clip
        with pytest.raises(Invalid):
            facade_review.assess(answer(issue()), e, ["base"])


def setup_review(monkeypatch, owner="layout", change=None):
    run, task = scheduler()
    c = SimpleNamespace(
        cells=[],
        index=SimpleNamespace(paths=[]),
        p={},
        subdivision={"level1": [{"id": "level1/entry", "entrySlots": []}]},
        arrival={"version": "Arrival-1"},
        overrides={},
        frontage={},
        sheltered=False,
    )
    mesh = dict(components=dict(fixture=True))
    built = (c, SimpleNamespace(id=digest(canonical(mesh)), mesh=mesh), [])
    monkeypatch.setattr(
        facade_visibility,
        "survey",
        lambda built: ({GROUP: {}}, {"door1": {}}, {SURFACE: []}),
    )
    monkeypatch.setattr(
        facade_visibility, "measure", lambda *args: (observation(), {"base": {}})
    )

    def request(role, action, guide, ctx, rec):
        if role == "D":
            assert owner == "layout" and "brief" not in ctx
            assert ctx["responsibility"]["entryReserved"] is True
            assert ctx["responsibility"]["returnTo"] == task.id
            assert ctx["responsibility"]["reviewOnly"] is True
            if change == "during_d":
                c.arrival["edit"] = True
            return dict(action="uncertain", reason="待核原站位")
        if "groups" in ctx:
            return deepcopy(PICKED)
        if change == "stale":
            c.subdivision["level1"][0]["changed"] = True
        if change == "scope":
            task.delegated.add("building")
        return answer(issue(owner))

    run.model.request = request

    def check(**kwargs):
        return facade_review.review(
            run, propose, task, TEXT, built, complete=True, **kwargs
        )

    return run, task, check


@pytest.mark.parametrize("owner", ["interior", "facade", "layout"])
def test_active_building_gets_one_question_not_a_write_or_second_delivery(
    monkeypatch, owner
):
    run, task, invoke = setup_review(monkeypatch, owner)
    first = invoke(allow_layout=True)
    handoff = first["handoff"]
    assert handoff["status"] == "pending" and handoff["owner"] == owner
    assert handoff["task"] == task.id and handoff["instance"] == task.instance
    assert handoff["returnTo"] == task.id and handoff["entryReserved"]
    assert handoff["surface"] == SURFACE and handoff["basis"] == "assumption"
    again = invoke(allow_layout=True)
    assert again["handoff"]["linkedTo"] == "facade_review" and "layout" not in again
    assert [r["role"] for r in run.calls].count("D") == int(owner == "layout")
    assert len(run.tasks) == 1 and task.state == "active"


def test_layout_permission_is_not_an_edit_grant(monkeypatch):
    run, _, invoke = setup_review(monkeypatch)
    reply = invoke()
    assert (
        reply["layout"]["stage"] == "outOfScope"
        and reply["handoff"]["status"] == "pending"
    )
    assert all(r["role"] == "E" for r in run.calls)


@pytest.mark.parametrize("change", ["scope", "stale", "during_d"])
def test_scope_or_source_changes_do_not_issue_a_live_question(monkeypatch, change):
    _, _, invoke = setup_review(monkeypatch, change=change)
    result = invoke(allow_layout=True)
    assert result["stage"] in ("pending", "outOfScope") and "handoff" not in result


def test_same_art_conflict_is_linked_but_missing_content_or_other_source_is_not(
    monkeypatch,
):
    run, _, invoke = setup_review(monkeypatch)
    candidate = invoke()["handoff"]
    art = dict(
        candidate,
        **candidate["artSource"],
        activity=dict(surfacePaths=[SURFACE]),
        entrySubject=dict(imageHash=candidate["entryImageHash"]),
    )
    assert facade_entry.same_issue(candidate, art)
    for patch in [
        dict(kind="unbound"),
        dict(assetHash="old"),
        dict(instance="other"),
        dict(activity=dict(surfacePaths=["level1/room1/stand1/top1"])),
        dict(question="另一个问题"),
        dict(owner="content"),
        dict(entry="threshold"),
        dict(cellsHash=candidate["cellsHash"]),
        dict(entrySubject=dict(imageHash="other")),
    ]:
        assert not facade_entry.same_issue(candidate, dict(art, **patch))
    linked = invoke(allow_layout=True, related=art)
    assert linked["handoff"]["linkedTo"] == "art_review"
    assert all(r["role"] == "E" for r in run.calls)
