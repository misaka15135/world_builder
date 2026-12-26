"""LayoutTrials-3. Synthetic two-stage trials, ENU metres, never delivery samples."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_use_routes import focus, mixed
from wb import architecture, components, geometry
from wb import layout_followup as follow
from wb import layout_trials as t
from wb.common import Invalid, canonical, digest


def double():
    floors, build = mixed()
    r = floors["level1"][0]
    r["quantities"] = [2, 2, 1]
    r["stations"]["poses"] = [
        ["desk", -5, 2, 0],
        ["desk", 1, 2, 0],
        ["divider", -5, 0.55, 0],
        ["divider", 1, 0.55, 0],
        ["workbench", -2, 4, 0],
    ]
    r["workroom"]["lights"] = [[-2, 4]]
    return floors, build


def reply(safe):
    return dict(
        entry="门口",
        room="分区",
        use="只辨认到面板",
        peer="有遮挡",
        risk="未证实用途",
        safe=safe,
    )


def session(mode):
    events = []

    def ask(role, action, guide, ctx, task=None, **kw):
        if guide == t.FOCUS:
            return focus()
        if guide == follow.NEXT:
            assert ctx["groups"]["level1/room1/desk1"]["status"] == "reached"
            assert ctx["groups"]["level1/room1/desk2"]["status"] == "blocked"
            return dict(
                next="review" if mode == "handoff" else "repair",
                group="level1/room1/desk2",
                question="复核另一站位",
            )
        if role == "E":
            n = ctx["focus"]["index"]
            if n == 2:
                assert "level1/room1/desk1" in ctx["protected"]
                assert all(
                    x["group"] != "level1/room1/desk1" for x in ctx["tools"].values()
                )
            return dict(
                pick=next(
                    k
                    for k, v in ctx["tools"].items()
                    if v["kit"] == "desk" and v["northM"] == 1.2 and v["index"] == n
                ),
                idea="试移",
            )
        if role == "Q":
            assert not ctx.keys() & {"intent", "question", "kit", "idea", "activity"}
            return reply(
                ctx["route"] == "reached"
                and not (ctx["sample"] == 2 and mode == "veto")
            )
        assert role == "D"
        assert len(ctx["trials"]) == 2 and len(ctx["measuredChange"]["gained"]) == 1
        assert ctx["measuredChange"]["coreAndActivity"] == "未验收"
        key = "base" if mode == "decline" and ctx["focus"]["index"] == 2 else "B"
        return dict(choice=key, advantage="可达", cost="待验核心物品")

    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **kw: events.append(dict(event=event, **kw)),
        check=lambda: None,
        warnings=[],
        model=SimpleNamespace(vision=True),
    )
    return run, SimpleNamespace(id="t"), events


@pytest.mark.parametrize("mode", ["failure", "veto", "decline", "handoff", "success"])
def test_two_decisions_preserve_first_success(mode, monkeypatch):
    floors, build = double()
    orig = deepcopy(floors)
    run, task, events = session(mode)
    audit = {}
    actual = mode == "success" and geometry.detect()
    if not actual:
        monkeypatch.setattr(
            t.access, "geometry", lambda c, a: t.use_routes.construction(c)
        )
        monkeypatch.setattr(
            t.access,
            "shared_state",
            lambda built, w: dict(
                widthM=w,
                neighbors=t.use_routes.survey(
                    built[0], t.use_routes.construction(built[0])
                )["neighbors"],
            ),
        )

    def realize(c):
        if actual:
            return architecture.realize(
                c, geometry.BlenderBuilder(actual), lambda: True
            )
        return SimpleNamespace(id=digest(canonical(c.cells))), {}, dict(triangles=42)

    first, summary = t.rehearse(run, task, "使用桌面", "", floors, build, audit)
    assert orig == floors
    c = build(first)
    built = (c, *realize(c))
    measured = t.verify(run, task, summary, *built[:2])
    state = follow.checkpoint(run, task, built, summary, measured)

    def again(draft):
        if mode == "failure":
            raise Invalid("正式网格失败")
        return realize(draft)

    final, report, retained = follow.follow(
        run, task, "使用桌面", "", built, summary, state, audit, build, again
    )
    assert (
        final[0].subdivision["level1"][0]["workroom"] == orig["level1"][0]["workroom"]
    )
    assert len(t.use_routes.reached(retained["measurement"]["useRoutes"])) == (
        2 if mode == "success" else 1
    )
    assert [x["stage"] for x in events].count("checkpoint") == (
        2 if mode == "success" else 1
    )
    assert [x["stage"] for x in events].count("observed") == (
        2 if mode == "handoff" else 4
    )
    if mode == "success":
        assert report["cellsHash"] != summary["cellsHash"]
        assert retained["groups"] == ["level1/room1/desk1", "level1/room1/desk2"]
        assert len(retained["measurement"]["useRoutes"]["links"]) == 1
        assert all(
            p.startswith("level1/room1/desk2/")
            for p in components.difference(c, final[0])
        )
    else:
        assert final is built and report is summary and retained is state
        if mode == "handoff":
            assert audit["handoff"]["group"] == "level1/room1/desk2"
        else:
            assert events[-1]["stage"] == "kept"
    # A later first-floor revision must not silently discard the adopted station.
    reverted = (build(orig), SimpleNamespace(id="unverified"), {}, {})
    kept, review = follow.retain_review(
        run, task, retained, final, reverted, dict(stale=True)
    )
    assert kept is final and review is None
    assert events[-1]["stage"] == "review_rollback"


@pytest.mark.parametrize(
    "malformed,expected",
    [(dict(entry="门"), 2), (dict(safe=False), 1), (reply(False), 1)],
)
def test_only_format_errors_allow_one_correction(malformed, expected):
    calls = []

    def ask(*args, **kwargs):
        calls.append(1)
        return malformed if len(calls) == 1 else reply(True)

    run = SimpleNamespace(
        ask=ask, log=lambda *a, **kw: None, model=SimpleNamespace(vision=False)
    )
    report = dict(
        boxesM=[],
        views=dict(groupPx={}, leafPx={}),
        target="g",
        paths=["g"],
        route=dict(status="reached"),
        widthM=0.6,
        useRoutes=dict(
            routes={"g": dict(status="reached", front="south", boxM=[1, 2, 3, 4])},
            components=[["g"]],
        ),
        neighbors={},
        cellsHash="h",
    )
    if malformed == dict(safe=False):
        with pytest.raises(Invalid):
            t.view_report(run, report, {})
    else:
        assert t.view_report(run, report, {})["safe"] == (expected == 2)
    assert len(calls) == expected
