"""LayoutTargets-1. D focus corrections on isolated WIR-C2, building ENU metres."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest

from tests.test_layout_trials import fixture
from wb import layout_scope, layout_targets, layout_trials
from wb.common import Invalid, canonical

MAIN, OTHER = "level1/room1", "level1/room2"
TEXT = "一室两张桌子互相递送，二室柜子靠东。"


def focus(**changes):
    return dict(
        dict(
            mode="layout",
            room=OTHER,
            kit="locker",
            index=1,
            surface="case1",
            quote=TEXT,
            question="使用面能否互通？",
            activity="递送",
            goal=dict(peer=2, metric="walkM"),
        ),
        **changes,
    )


def exercise(strategy):
    floors, build = fixture()
    floors["level1"][1].update(anchors=[["locker", "east"]])
    before = deepcopy(floors)
    calls, events = [], []
    audit = {}

    def ask(role, action, guide, ctx):
        assert role == "D" and action == "propose"
        canonical(ctx)
        if guide == layout_scope.BIND:
            assert strategy == "correct" and ctx["focus"]["room"] == MAIN
            return dict(kind="refer", reason="仅核实更正后原稿，使用条件仍待复核。")
        assert guide == layout_trials.FOCUS
        calls.append(deepcopy(ctx))
        targets = ctx["targets"]
        eligible = targets["eligible"]
        assert {v["path"] for v in eligible.values()} == {
            MAIN + "/desk1",
            MAIN + "/desk2",
        }
        assert "east" in targets["protected"][OTHER + "/locker1"]
        key = next(k for k, v in eligible.items() if v["index"] == 1)
        changed = focus(room=MAIN, kit="desk", surface="top1", groupRef=key)
        if len(calls) == 1:
            if strategy == "mutate":
                floors["level1"][0]["anchors"] = [["desk", "north"]]
                return changed
            if strategy == "quote":
                return dict(changed, quote="错误转述")
            return focus()
        assert len(calls) == 2
        assert calls[0]["targets"] == targets
        if strategy == "quote":
            assert ctx["correction"]["quoteStatus"] == "notInIntent"
            assert "quote" in ctx["error"]
        else:
            assert ctx["correction"] == dict(
                quoteStatus="matched", requireGroupRef=True
            )
            assert "east" in ctx["error"] and "引用" not in ctx["error"]
        if strategy == "repeat":
            return dict(reversed(list(focus().items())))
        if strategy == "stale":
            return dict(changed, groupRef="expired")
        if strategy == "mismatch":
            return dict(changed, index=2, goal=dict(peer=1, metric="walkM"))
        if strategy == "missing":
            changed.pop("groupRef")
            return changed
        if strategy == "correct":
            return changed
        return dict(
            mode="stop",
            sourceRef=targets["sourceRef"],
            quote=TEXT,
            reason="可改的桌子无法解决柜子朝向问题。",
        )

    run = NS(
        model=NS(layout_trials=True),
        ask=ask,
        check=lambda: None,
        warnings=[],
        log=lambda ev, **kw: events.append(kw),
    )
    assert (
        layout_trials.rehearse(run, NS(id="b"), TEXT, "", floors, build, audit) is None
    )
    if strategy != "mutate":
        assert floors == before
        assert len(calls) == 2
    return run, events, audit, calls


@pytest.mark.parametrize("strategy", ["stop", "quote"])
def test_stop_preserves_original_without_claiming_success(strategy):
    run, events, audit, _ = exercise(strategy)
    assert events[-1]["stage"] == "keep" and events[-1]["activityVerified"] is False
    assert not run.warnings and "focus" not in audit and "handoff" not in audit


def test_only_d_can_choose_a_different_current_group():
    _, events, audit, _ = exercise("correct")
    assert audit["focus"]["kit"] == "desk"
    assert sum(e["stage"] == "base" for e in events) == 1


@pytest.mark.parametrize(
    "strategy,reason",
    [
        ("repeat", "重复"),
        ("stale", "过期"),
        ("mismatch", "不一致"),
        ("missing", "groupRef"),
    ],
)
def test_reject_repeated_or_unbound_correction(strategy, reason):
    run, events, audit, _ = exercise(strategy)
    assert reason in events[-1]["reason"] and events[-1]["stage"] == "declined"
    assert run.warnings and "focus" not in audit
    assert not any(e["stage"] == "base" for e in events)


def test_changed_anchor_expires_table_even_with_identical_geometry():
    _, events, audit, calls = exercise("mutate")
    assert (
        len(calls) == 1 and "原稿已变" in events[-1]["reason"] and "focus" not in audit
    )


def test_preserved_path_rejects_prior_revision_and_fixed_support():
    floors, build = fixture()
    rows = floors["level1"]
    base = build(deepcopy(floors))
    offers = {r["id"]: layout_trials.choices(r) for r in rows}
    paths = [MAIN + "/desk1", MAIN + "/desk2"]

    def catalog(fixed):
        return layout_targets.catalog(
            rows,
            base,
            offers,
            {MAIN: {"desk": ["top1"]}},
            {MAIN: {"desk": paths}, OTHER: {}},
            fixed,
        )

    old = catalog(set())
    ref = next(iter(old["eligible"]))
    rows[1]["anchors"] = [["locker", "west"]]
    now = catalog(set())
    assert now["sourceRef"] != old["sourceRef"]
    with pytest.raises(Invalid, match="过期"):
        layout_trials.check_focus(
            focus(room=MAIN, kit="desk", surface="top1", groupRef=ref),
            offers,
            TEXT,
            targets=now,
        )
    locked = catalog(set(paths))
    assert not locked["eligible"] and set(locked["protected"]) == set(paths)


def test_all_anchored_or_singleton_skips_before_request_or_compile():
    floors, _ = fixture()
    floors["level1"][0]["anchors"] = [["desk", "east"]]
    events = []
    run = NS(model=NS(layout_trials=True), log=lambda ev, **kw: events.append(kw))
    assert layout_trials.compare(run, NS(id="b"), TEXT, "", floors, None, {}) is None
    assert [e["stage"] for e in events] == ["skip"]
    assert events[0]["applicable"] is False


def test_stop_is_bound_to_current_source_and_cannot_claim_verified():
    answer = dict(mode="stop", sourceRef="old", quote=TEXT, reason="可改对象无关。")
    with pytest.raises(Invalid, match="过期"):
        layout_targets.stop(answer, dict(sourceRef="current"), TEXT)
    with pytest.raises(Invalid, match="字段"):
        layout_targets.stop(
            dict(answer, activityVerified=True), dict(sourceRef="old"), TEXT
        )
