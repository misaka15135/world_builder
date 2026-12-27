"""FacadeReview-1. Scripted E, one isolated rebuild. Local ENU m, HFOV deg and px."""

from copy import deepcopy

import pytest

from tests.test_floor_review import floor
from tests.test_mas_facade_decision import fixture
from tests.test_mas_facade_review import PICK, TARGET, scheduler
from tests.test_mas_facade_screen import A, recipe
from wb import (
    architecture,
    components,
    facade_review,
    facade_screen,
    facade_surface,
    frontage,
    geometry,
)
from wb import facade_visibility as visibility
from wb.common import Invalid, canonical, digest
from wb.component_edit import apply, preflight
from wb.composition.flow import propose

TEXT = "进门后的台面上有一件样品"
GROUP = "level1/room2/table1"
OPTION = dict(
    group=GROUP,
    leaf="top1",
    quote="台面上有一件样品",
    reason="核实承载关系",
    turn="none",
)
REF = dict(
    owner="content",
    quote=OPTION["quote"],
    question="可确认承载关系吗？",
    preserve="保留入口",
    test="按实物位置与原镜头核对",
)
REPLY = dict(
    view="street",
    throughPx=[62],
    elsewherePx=[0],
    advice="revisit",
    finding="部分台面可见，样品与承载关系待核",
    refer=REF,
)
COUNTS = [[8, 3, 7], [4, 1, None], [10, 5, None]]
FINAL = dict(REPLY, supportPx=COUNTS)


def setup(monkeypatch, *replies):
    built = fixture()
    built[0].subdivision["level1"] = [dict(id="level1/room2", entrySlots=[])]
    groups = {g: dict(path=g, boundsM=[0, 0, 0, 1, 1, 1]) for g in (TARGET, GROUP)}
    boxes = {GROUP + "/top1": [], TARGET + "/tray1": []}
    monkeypatch.setattr(
        visibility, "survey", lambda _: (groups, {"window2": {}}, boxes)
    )
    facts = dict(
        views=dict(street=dict(base=dict(throughPx=62, elsewherePx=0))),
        opening=dict(yM=-3),
    )
    monkeypatch.setattr(visibility, "measure", lambda *a: (facts, dict(base={})))
    keys = ["street", "threshold", "passage"]

    def inspect(built, option, original, case):
        assert original is facts and case == "base"
        views = {
            k: dict(leafPx=a, upperPx=b, throughLeafPx=c, groupPx=85)
            for k, (a, b, c) in zip(keys, COUNTS)
        }
        return dict(
            path=GROUP + "/top1", case=case, request=option, order=keys, views=views
        ), {}

    monkeypatch.setattr(facade_surface, "inspect", inspect)
    run, task = scheduler(PICK, *replies)
    run.retry_limit = 10

    def invoke():
        return facade_review.review(
            run, propose, task, TEXT, built, complete=True, allow_layout=True
        )

    return run, task, built, invoke


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_one_blade_can_expose_more_of_a_group_and_less_of_the_table():
    """A measured gain for adjacent seating cannot stand in for the chosen table."""
    sample = floor()
    initial = dict(
        plan=sample.p,
        sizeM=sample.size,
        subdivision=sample.subdivision,
        streetFront=recipe(dict(A, windows=[3], at=[0.54], thickM=0.13))["streetFront"],
    )
    blade = facade_screen.ROOT + "window3/fin1"
    moved = deepcopy(initial)
    apply(moved, blade, dict(moveM=[-0.59, 0, 0]))
    selection = dict(PICK, opening="window3", angleDeg=-35, intent="show")
    choice = dict(OPTION, group=TARGET, quote="会议桌面")

    def sample_view(spec):
        c = components.restore(spec)
        preflight(c)
        frontage.measure(c)
        raw, slots, _ = architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        )
        asset = components.attach(c, raw)
        built = (c, asset, slots)
        facts, _ = visibility.measure(built, selection, visibility.survey(built))
        leaf, images = facade_surface.inspect(built, choice, facts, "proposal")
        for key, camera in facts["camerasMdeg"].items():
            result = leaf["views"][key]
            assert result["cameraMdeg"] == camera
            assert (
                result["imageHash"]
                == digest(images["surface-" + key])
                == facts["views"][key]["proposal"]["imageHash"]
            )
        assert leaf["order"] == [
            "street",
            "oblique",
            "entrance",
            "threshold",
            "passage",
        ]
        assert asset.id == digest(canonical(asset.mesh))
        return c, facts, leaf["views"]

    c, before, a = sample_view(initial)
    d, after, b = sample_view(moved)
    assert components.difference(c, d) == [blade] and c.rays == d.rays
    assert (
        before["camerasMdeg"] == after["camerasMdeg"]
        and before["openings"] == after["openings"]
    )
    assert (
        before["entry"] == after["entry"]
        and before["entry"]["proposal"]["status"] == "clear"
    )
    for key, frame in before["views"].items():
        assert frame["base"] == after["views"][key]["base"]
    assert a["street"]["groupPx"] < b["street"]["groupPx"]
    assert a["street"]["throughLeafPx"] > b["street"]["throughLeafPx"]
    assert a["street"]["leafPx"] > b["street"]["leafPx"]
    assert a["street"]["upperPx"] < b["street"]["upperPx"]
    assert (
        dict(a["street"]["blockers"])[blade] > dict(b["street"]["blockers"])[blade] > 0
    )
    for key in ("oblique", "entrance", "threshold", "passage"):
        for metric in ("leafPx", "groupPx", "upperPx", "throughLeafPx"):
            assert a[key][metric] == b[key][metric]


def test_e_can_question_a_different_leaf_without_replacing_the_original(monkeypatch):
    def inspect(ctx):
        assert ctx["selection"] == PICK
        assert ctx["candidates"][GROUP]["leaves"] == ["top1"]
        return dict(inspect=OPTION)

    def answer(ctx):
        assert "candidates" not in ctx
        assert ctx["evidence"]["support"]["path"] == GROUP + "/top1"
        return FINAL

    run, task, _, invoke = setup(monkeypatch, inspect, answer, PICK, inspect, answer)
    result = invoke()
    assert result["stage"] == "advisory" and result["selection"] == PICK
    assert result["reply"] == FINAL and "layout" not in result
    original = next(e for e in run.events if e.get("stage") == "observed")
    assert "support" not in original["evidence"]
    issue = result["handoff"]
    assert issue["observedGroup"] == TARGET and issue["observation"]["throughPx"] == [
        62
    ]
    assert issue["surface"] == GROUP + "/top1" and issue["path"] == GROUP
    assert (
        issue["binding"] == "hypothesis"
        and issue["entryReserved"]
        and issue["reviewOnly"]
    )
    assert issue["status"] == "pending" and issue["owner"] == "content"
    assert issue["returnTo"] == task.id and issue["instance"] == task.instance
    assert invoke()["handoff"]["linkedTo"] == "facade_review"
    assert len(run.calls) == 6 and all(c["task"] == task.id for c in run.calls)


def test_no_leaf_means_no_inferred_subject_or_second_request(monkeypatch):
    run, _, _, invoke = setup(monkeypatch, REPLY)
    issue = invoke()["handoff"]
    assert issue["binding"] == "unbound" and issue["observedGroup"] == TARGET
    assert (
        issue["surface"]
        is issue["path"]
        is issue["evidence"]
        is issue["entryReserved"]
        is None
    )
    assert len(run.calls) == 2


@pytest.mark.parametrize(
    "bad",
    [
        dict(group="level2/room2/table1"),
        dict(group=TARGET),
        dict(leaf="tray1"),
        dict(leaf=GROUP + "/top1"),
        dict(leaf="../tray1"),
        dict(turn="street"),
        dict(quote="未要求的陈列"),
        dict(quote=""),
        dict(reason=""),
        dict(move=True),
    ],
)
def test_inspect_requires_an_existing_group_leaf_and_exact_quote(monkeypatch, bad):
    run, _, _, invoke = setup(monkeypatch, dict(inspect=dict(OPTION, **bad)))
    assert invoke()["stage"] == "unreviewed" and len(run.calls) == 2
    assert not any(e.get("stage") == "support_requested" for e in run.events)


@pytest.mark.parametrize(
    "bad",
    [
        dict(throughPx=[7]),
        dict(supportPx=[[62, 3, 7], *COUNTS[1:]]),
        dict(supportPx=[[85, 3, 7], *COUNTS[1:]]),
        dict(supportPx=[[8, 3, 8], *COUNTS[1:]]),
        dict(supportPx=[*COUNTS[:2], [10, 5, 0]]),
        dict(supportPx=COUNTS[::-1]),
        dict(advice="retain"),
        dict(refer=dict(REF, quote="进门后")),
        dict(refer=dict(REF, owner="layout")),
        dict(refer=dict(REF, move=True)),
    ],
)
def test_no_substitution_of_group_leaf_gate_or_intent(monkeypatch, bad):
    run, _, _, invoke = setup(monkeypatch, dict(inspect=OPTION), dict(FINAL, **bad))
    result = invoke()
    assert result["stage"] == "unreviewed" and len(run.calls) == 3
    assert "handoff" not in result and "support" in result["evidence"]


def test_inspect_is_not_a_retry_or_a_second_verdict(monkeypatch):
    run, _, _, invoke = setup(monkeypatch, dict(inspect=OPTION), dict(inspect=OPTION))
    assert invoke()["stage"] == "unreviewed" and len(run.calls) == 3
    run, _, _, invoke = setup(monkeypatch, dict(FINAL, inspect=OPTION))
    assert invoke()["stage"] == "unreviewed" and len(run.calls) == 2


@pytest.mark.parametrize("stage", ["inspect", "measure", "reply"])
def test_source_changes_stop_supplement_or_delivery(monkeypatch, stage):
    def inspect(ctx):
        if stage == "inspect":
            task.delegated.add("building")
        return dict(inspect=OPTION)

    def reply(ctx):
        built[0].cells.append("change")
        return FINAL

    run, task, built, invoke = setup(monkeypatch, inspect, reply)
    if stage == "measure":

        def stale(*args):
            built[1].mesh["changed"] = True
            return {}, {}

        monkeypatch.setattr(facade_surface, "inspect", stale)
    result = invoke()
    assert result["stage"] in ("unreviewed", "pending") and "handoff" not in result
    assert len(run.calls) == (3 if stage == "reply" else 2)


def test_long_finding_can_only_reword_the_original_checked_support(monkeypatch):
    def shorten(ctx):
        assert ctx["original"]["supportPx"] == COUNTS
        return dict(finding=FINAL["finding"])

    run, _, _, invoke = setup(
        monkeypatch, dict(inspect=OPTION), dict(FINAL, finding="见" * 241), shorten
    )
    result = invoke()
    assert result["reply"] == FINAL and len(run.calls) == 4 and run.repairs == 1
    assert result["handoff"]["surface"] == GROUP + "/top1"


def test_prior_supplement_cannot_be_relabelled_as_a_new_check():
    with pytest.raises(Invalid):
        facade_surface.check(
            OPTION,
            {GROUP: dict(leaves=["top1"])},
            TEXT,
            dict(supplement=dict(path=GROUP + "/top1")),
        )
