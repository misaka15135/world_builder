"""LayoutScope-1 offline counterexamples. ENU metres, scripted roles and real cells."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_layout_followup import reply
from tests.test_layout_trials import fixture
from wb import layout_scope as scope
from wb import layout_trials as trial
from wb.common import Invalid, canonical, digest


def proposal(kind):
    return dict(
        kind=kind,
        extent="one" if kind == "activity" else "pair",
        parts=[[2, "folio1"]] if kind == "activity" else [],
        hypothesis="让交接材料的人少绕行，代价可能是两组间距缩小。",
    )


def vote(key, rows):
    row = rows[key]
    measured = row["comparison"]
    record = row["constraint"]
    return dict(
        choice=key,
        **measured["primary"],
        ref=record["ref"],
        effect=record["effect"],
        cost="gapM",
        lossDelta=-3.67,
        why="两站位保持连通，取送时比原稿少走2.6米。",
        loss="相邻外框净距比原稿小3.67米。",
    )


def session(mode, reverse=False):
    floors, build = fixture()
    original = deepcopy(floors)
    task = SimpleNamespace(id="scope")
    events = []
    frames = {}
    audit = {}
    kind = "access" if mode == "passage" else "activity"
    intent = (
        "两桌之间可以通行。" if kind == "access" else "在第二张桌前能看清台上的资料夹。"
    )
    view = "use"
    if mode == "stations":
        intent = "两张桌的各自站位都要看清台上的资料夹。"
        view = "stations"
    key = "B" if reverse else "A"

    def ask(role, action, guide, ctx, task=None, **kw):
        canonical(ctx)
        if guide == trial.FOCUS:
            return dict(
                mode="layout",
                index=2,
                room="level1/room1",
                kit="desk",
                surface="top1",
                activity="取送材料",
                question="如何减少来回绕行并保持使用条件？",
                quote=intent,
                goal=dict(peer=1, metric="walkM"),
            )
        if guide == scope.BIND:
            assert role == "D" and ctx["intent"] == intent
            assert "folio1" in ctx["inventory"][1][1]
            answer = proposal(kind)
            if mode == "stations":
                answer.update(extent="all", parts=[[2, "folio1"], [1, "folio1"]])
            if mode == "missing":
                answer["parts"] = [[2, "absent1"]]
            return answer
        if role == "E":
            assert ctx["scope"]["kind"] == kind and ctx["scope"]["quote"] == intent
            proposals = [
                dict(
                    idea="同侧相邻",
                    moves=[
                        [[1], "place", 2, 3, "south"],
                        [[2], "place", 7, 3, "south"],
                    ],
                ),
                dict(
                    idea="两人相向",
                    moves=[[[1], "shift", 0, 0, "east"], [[2], "shift", 0, 0, "west"]],
                ),
            ]
            return dict(trials=proposals[::-1] if reverse else proposals)
        if role == "Q":
            assert not ctx.keys() & {
                "scope",
                "intent",
                "focus",
                "goal",
                "choice",
                "kit",
                "targets",
            }
            if guide == scope.READ:
                assert len(kw["images"]) == 1 and set(ctx) == {"items", "widthPx"}
                return dict(
                    items=[
                        [
                            n,
                            "seen" if mode in ("inspect", "stations") else "unclear",
                            "薄片状，边缘清楚"
                            if mode in ("inspect", "stations")
                            else "遮挡",
                        ]
                        for n, _, _ in ctx["items"]
                    ]
                )
            return reply(True)
        assert role == "D" and guide == scope.DECIDE
        rows = ctx["trials"]
        assert set(rows) == {"base", "A", "B"}
        assert ctx["scope"]["quote"] == intent
        if mode == "passage":
            assert not ctx["availableViews"]
            assert all(r["constraint"]["effect"] == "preserved" for r in rows.values())
            return vote(key, rows)
        if mode == "unchecked":
            if ctx["correction"]:
                return dict(choice="refer", reason="仅能证明步行缩短，资料夹仍待核实。")
            return dict(vote(key, rows), effect="preserved")
        if ctx["availableViews"]:
            return dict(
                choice="inspect", view=view, reason="逐件查看同一操作位的资料夹轮廓。"
            )
        assert all(r["constraint"]["inspection"]["view"] == view for r in rows.values())
        if mode == "unclear":
            assert all(r["constraint"]["effect"] == "unverified" for r in rows.values())
            return dict(choice="base", reason="补看仍不能辨认资料夹，保留原稿。")
        assert rows[key]["constraint"]["effect"] == "preserved", rows[key]["constraint"]
        with pytest.raises(Invalid, match="代价"):
            scope.choose(dict(vote(key, rows), lossDelta=3.67), rows)
        return vote(key, rows)

    run = SimpleNamespace(
        ask=ask,
        model=SimpleNamespace(layout_trials=True, vision=kind == "activity"),
        check=lambda: None,
        warnings=[],
        log=lambda event, **r: events.append(deepcopy(dict(event=event, **r))),
        capture=lambda name, images: frames.update({name: images}),
    )
    selected = trial.rehearse(run, task, intent, "", floors, build, audit)
    assert floors == original
    if mode in ("passage", "inspect", "stations"):
        assert selected and not run.warnings, (run.warnings, events[-1])
        branch, report = selected
        c = build(branch)
        assert report["cellsHash"] == digest(canonical(c.cells))
        assert report["comparison"]["primary"]["delta"] == -2.6
        assert events[-1]["decision"]["choice"] == key
        assert events[-1]["decision"]["rationale"]["loss"]
        return run, task, c, report, events, frames
    assert selected is None
    return events, audit, run.warnings


def test_swap_requires_same_material_reference_and_rejects_stale_vote():
    a = session("passage")
    b = session("passage", True)
    assert a[3]["cellsHash"] == b[3]["cellsHash"]
    assert a[3]["constraint"]["ref"] == b[3]["constraint"]["ref"]
    old = next(r["reply"] for r in a[4] if r["stage"] == "scope_choice")
    swapped = next(r["trials"] for r in b[4] if r["stage"] == "scope_comparison")
    with pytest.raises(Invalid, match="不匹配"):
        scope.choose(old, {"A": dict(constraint=swapped["A"])})


def test_missing_part_refers_before_trial_without_substitution():
    events, audit, warnings = session("missing")
    assert warnings and events[-1]["stage"] == "refer"
    assert not any(r["stage"] == "apply" for r in events)
    assert audit["handoff"]["measured"]["coreAndActivity"] == "未证实"
    assert audit["handoff"]["binding"]["targets"] == ["level1/room1/desk2/absent1"]
    assert "desk2/absent1" in audit["handoff"]["question"]


def test_walk_alone_cannot_prove_activity():
    events, audit, warnings = session("unchecked")
    assert sum(r["stage"] == "contradiction" for r in events) == 1
    assert events[-1]["decision"]["choice"] == "base"
    assert audit["handoff"]["group"] == "level1/room1/desk2" and warnings


def test_matched_inspections_allow_a_local_tradeoff():
    _, _, _, report, events, _ = session("inspect")
    assert report["scope"]["targets"] == ["level1/room1/desk2/folio1"]
    assert sum(r["stage"] == "scope_observed" for r in events) == 3
    assert report["constraint"]["inspection"]["seen"] == [True]


def test_unclear_after_look_can_keep_base():
    events, audit, warnings = session("unclear")
    assert not warnings and "handoff" not in audit
    assert events[-1]["decision"]["choice"] == "base"
    assert sum(r["stage"] == "scope_observed" for r in events) == 3


def test_scope_does_not_shrink_and_surface_cannot_replace_part():
    focus = dict(
        index=2,
        quote="查看每张桌上的资料",
        goal=dict(peer=1, metric="walkM"),
        surface="top1",
    )
    initial = dict(cellsHash="origin", paths=["g1", "g2"])
    for parts in (
        [[2, "folio1"]],
        [[1, "top1"], [2, "folio1"]],
        [[1, "folio1"], [2, "../folio1"]],
    ):
        with pytest.raises(Invalid):
            scope.bind(
                dict(proposal("activity"), extent="all", parts=parts), focus, initial
            )
    contract = scope.bind(
        dict(proposal("activity"), extent="all", parts=[[1, "folio1"], [2, "folio1"]]),
        focus,
        initial,
    )
    record = dict(missing=[], inspection=dict(view="use", seen=[True, True]))
    assert (
        scope.effect(contract, record, dict(record, missing=["g1/folio1"]))
        == "unverified"
    )
    assert (
        scope.effect(
            contract,
            record,
            dict(record, inspection=dict(view="peer", seen=[True, True])),
        )
        == "unverified"
    )


def test_anonymous_claim_does_not_override_absence():
    answer = dict(items=[[1, "seen", "轮廓"], [2, "seen", "形状"]])
    assert scope.reading(answer, [[1, 0, None], [2, 1, [1, 1]]]) == [False, None]
    with pytest.raises(Invalid):
        scope.reading(answer, [[1, 0, None]])


def test_all_groups_bind_their_own_stations_even_with_reversed_target_ids():
    _, _, _, report, events, _ = session("stations")
    assert report["constraint"]["effect"] == "preserved"
    checks = [e["inspection"] for e in events if e["stage"] == "scope_observed"]
    assert len(checks) == 3
    for result in checks:
        assert [v["ids"] for v in result["shots"]] == [[2], [1]]
        assert [v["origin"] for v in result["shots"]] == report["scope"]["groups"]
        assert all(result["seen"])
        assert result["items"][0][2][0] >= result["widthPx"] > result["items"][1][2][0]


def test_explicit_clearance_and_other_gap_cost():
    spec = dict(kind="gap")
    old = dict(missing=[], side="north", gapM=1.4)
    assert scope.effect(spec, old, dict(old, gapM=0.7)) == "lost"
    assert scope.effect(spec, old, dict(old, side="west", gapM=2.1)) == "unverified"
    assert scope.effect(spec, old, dict(old, gapM=2.1)) == "gained"
    row = dict(
        comparison=dict(costs={"otherGap": "损失"}, deltas={}),
        edgeGapsM=[[1, 2, "南北", 1.4, 0.7], [1, 3, "东西", 2.3, 2.1]],
    )
    assert scope.cost_deltas(row) == {"otherGap": -0.7}


def test_formal_mesh_cannot_substitute_a_different_part():
    group = "room/station1"
    contract = dict(
        kind="activity",
        groups=[group],
        surfaces=[group + "/surface1"],
        targets=[group + "/model1"],
    )
    measurement = dict(
        pair=dict(side="east", gapM=1.2),
        useRoutes=dict(routes={group: dict(status="reached")}, components=[[group]]),
    )
    with pytest.raises(Invalid, match="缺少原话目标"):
        scope.verify(
            SimpleNamespace(cells=[]),
            None,
            dict(scope=contract, constraint={}),
            measurement,
            {group + "/surface1", group + "/model2"},
        )
