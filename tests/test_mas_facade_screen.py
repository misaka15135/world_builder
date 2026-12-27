"""FacadeTrials-1. Local ENU metres. Scripted E receipts, real cells and projections."""

from copy import deepcopy

import pytest

from tests.test_architecture import BASE
from wb import components, facade_screen, frontage
from wb.common import Invalid, canonical, decode, digest
from wb.component_edit import apply, preflight
from wb.composition.flow import propose
from wb.tasks import Scheduler

PLAN = dict(BASE, levels=1, rooms=["hall"], roof="monitor", bays=5)
ITEM = dict(id="building", name="工作室", size=[14, 11, 5])
TEXT = "手工工作室有临街窗和朝南的主入口。"
FRONT = dict(mode="work", color="teal", goods="none", shade="none", quote="手工工作室")
A = dict(windows=[2, 3], axis="vertical", at=[0.12, 0.5, 0.88], thickM=0.1, outM=0.21)
B = dict(
    windows=[1, 2, 3, 4], axis="horizontal", at=[0.63, 0.81], thickM=0.09, outM=0.18
)
R = dict(A, at=[0.12, 0.88], outM=0.15)
REQUEST = dict(
    quote="朝南的主入口",
    assumption="行人从西侧接近",
    problem="窗洞看向工作面与门口节奏",
    focus=2,
    angleDeg=-40,
    A=dict(reason="框住门两侧", groups=[A]),
    B=dict(reason="只挡高处视线", groups=[B]),
)


def recipe(*rows, **front):
    value = dict(FRONT, version=frontage.VERSION)
    value.update(front)
    if rows:
        value["screen"] = dict(version=facade_screen.VERSION, groups=list(rows))
    return dict(plan=PLAN, sizeM=ITEM["size"], streetFront=value)


@pytest.mark.parametrize(
    "mode,shade", [("work", "none"), ("home", "cloth"), ("retail", "hood")]
)
def test_two_axis_blades_touch_frame_and_keep_the_original_shell(mode, shade):
    params = dict(mode=mode, shade=shade)
    base = components.restore(recipe(**params))
    c = components.restore(
        recipe(dict(A, outM=0.18), dict(B, windows=[1, 4]), **params)
    )
    preflight(c)
    parts = frontage.measure(c)["screen"]
    assert len(parts["paths"]) == 10
    assert sorted(parts["paths"]) == components.difference(base, c)
    assert all(p.startswith(facade_screen.ROOT + "window") for p in parts["paths"])
    assert base.rays == c.rays
    assert not any(
        frontage.intersects(start, end, v)
        for k, start, end in c.rays
        for path, v in zip(c.index.paths, c.cells)
        if path in parts["paths"]
    )


def test_one_leaf_edit_reopen_and_reject_detachment():
    r = recipe(A)
    before = components.restore(r)
    path = facade_screen.ROOT + "window2/fin2"
    apply(r, path, dict(moveM=[0.1, 0, 0]))
    after = components.restore(decode(canonical(r)))
    preflight(after)
    assert components.difference(before, after) == [path]
    assert (
        frontage.measure(after)["screen"]["cellsHash"]
        != frontage.measure(before)["screen"]["cellsHash"]
    )
    apply(r, path, dict(scale=[1, 1, 0.8]))
    with pytest.raises(Invalid, match="脱离支承"):
        frontage.measure(components.restore(r))


@pytest.mark.parametrize(
    "patch",
    [
        dict(windows=[5]),
        dict(windows=[1, 1]),
        dict(windows=[False]),
        dict(door=True),
        dict(at=[0.27]),
        dict(at=[0.4, 0.41]),
        dict(at=[0.39], axis="horizontal"),
        dict(at=[float("nan")]),
        dict(outM=0.26),
        dict(thickM=0),
        dict(axis="other"),
    ],
)
def test_reject_invalid_or_blocked(patch):
    with pytest.raises(Invalid):
        components.restore(recipe({**A, **patch}))


def test_existing_merchandise_and_fitout_are_protected():
    with pytest.raises(Invalid, match="篷沿"):
        components.restore(recipe(A, shade="hood"))
    for params in (dict(mode="retail", goods="pots"), dict(fitout={"use": "reserved"})):
        with pytest.raises(Invalid, match="空窗洞"):
            components.restore(recipe(A, **params))


class Receipts:
    ready = True
    frontage_design = True

    def __init__(self, *answers):
        self.answers = iter(answers)

    def request(self, role, action, guide, ctx, rec):
        assert role == "E" and action in ("delegate", "propose")
        reply = next(self.answers)
        if callable(reply):
            return reply(ctx)
        return deepcopy(reply)


def decide(choice, *, stale=False):
    def answer(ctx):
        view = "oblique"
        pixels = [
            ctx["evidence"][k][view]["clearPx"][ctx["focusWindow"]]
            for k in ctx["order"]
        ]
        if stale:
            pixels[0] += 1
        return dict(
            view=view,
            clearPx=pixels,
            reason="对照门前和斜看遮挡，门洞不变",
            choice=choice,
            **({"from": "A", "groups": [R]} if choice == "revise" else {}),
        )

    return answer


def simulate(*answers, first=None):
    run = Scheduler(Receipts(first or dict(FRONT, trial="screen"), *answers), {})
    run.retry_limit = 0
    images = {}
    run.capture = lambda name, frames: images.update({name: frames})
    parent = run.delegate(None, "building", {"building"}, "layout")
    result = frontage.design(run, propose, parent, "building", TEXT, ITEM, PLAN, 3.52)
    assert run.tasks["t2"].state == "done"
    assert run.events[-1]["design"] == result
    events = [e for e in run.events if e["event"] == "facade_trial"]
    return result, events, images


def test_e_observes_revises_and_retains_checked_geometry():
    result, events, images = simulate(REQUEST, decide("revise"), decide("R"))
    assert result == recipe(R)["streetFront"]
    seen = {e["case"]: e["evidence"] for e in events if e["stage"] == "observed"}
    assert list(seen) == ["base", "A", "B", "R"]
    assert len({e["shellHash"] for e in seen.values()}) == 4
    for key, e in seen.items():
        assert "省略楼板" in e["limits"]
        assert e["camerasMdeg"] == seen["base"]["camerasMdeg"]
        assert set(e["views"]) == {"street", "oblique", "entrance"}
        for view, facts in e["views"].items():
            assert facts["imageHash"] == digest(images[f"facade-t2-{key}"][view])
            assert (
                facts["clearPx"]["door1"]
                == seen["base"]["views"][view]["clearPx"]["door1"]
                > 0
            )
    assert (
        seen["A"]["views"]["oblique"]["clearPx"]["window2"]
        < seen["R"]["views"]["oblique"]["clearPx"]["window2"]
    )
    assert (
        events[-1]["retained"]
        == frontage.measure(components.restore(recipe(R)))["screen"]
    )


@pytest.mark.parametrize(
    "reply,expected",
    [
        (decide("base"), "decision"),
        (decide("A", stale=True), "rejected"),
        (decide("missing"), "rejected"),
    ],
)
def test_original_or_unverifiable_review_keeps_base(reply, expected):
    result, events, _ = simulate(REQUEST, reply)
    assert result == recipe()["streetFront"]
    assert events[-1]["stage"] == expected
    if expected == "decision":
        assert events[-1]["reply"]["choice"] == "base"
        assert events[-1]["retained"]["paths"] == []


@pytest.mark.parametrize(
    "reply",
    [
        dict(REQUEST, B=dict(reason="只改出挑", groups=[dict(A, outM=0.24)])),
        dict(REQUEST, quote="用户未说过"),
        dict(REQUEST, angleDeg=0),
        dict(REQUEST, A=dict(reason="移动入口", groups=[dict(A, entryX=2)])),
    ],
)
def test_reject_out_of_scope_or_fake_contrast(reply):
    result, events, images = simulate(reply)
    assert result == recipe()["streetFront"] and not images
    assert events[-1]["stage"] == "rejected"


def test_legacy_and_plain_skip_extra_calls():
    assert simulate(first=FRONT) == (recipe()["streetFront"], [], {})
    assert simulate(first=dict(FRONT, mode="plain", trial="screen")) == ({}, [], {})
    result, events, _ = simulate({"keep": "原状满足要求"})
    assert result == recipe()["streetFront"] and events[-1]["stage"] == "keep"
