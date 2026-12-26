"""UseRoutes-1 and LayoutTrials-2. Synthetic measurement fixtures, local ENU m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_layout_trials import fixture
from wb import components, use_routes
from wb import layout_trials as t
from wb.common import Invalid


def mixed():
    floors, build = fixture()
    room = floors["level1"][0]
    room.update(
        suite=["divider", "workbench"],
        quantities=[2, 1, 1],
        equipment=["draft"],
        stations=dict(
            version="Stations-1",
            kit="workbench",
            pattern="rows",
            poses=[
                ["desk", -5, 2, 0],
                ["desk", 1, 0, 0],
                ["divider", -5, 0.55, 0],
                ["workbench", 1, 3, 0],
            ],
        ),
        workroom=dict(version="Workroom-1", lights=[[1, 3]], stores=[], reason="照明"),
    )
    return floors, build


def focus():
    return dict(
        room="level1/room1",
        kit="desk",
        index=1,
        quote="使用",
        activity="使用桌面",
        question="能否走到每一组前面？",
        mode="repair",
        surface="top1",
    )


@pytest.mark.parametrize(
    "obj,choice,safe",
    [
        ("desk", "B", True),
        ("divider", "B", True),
        ("desk", "base", True),
        ("desk", "B", False),
    ],
)
def test_repair_needs_both_measured_gain_and_agent_approval(obj, choice, safe):
    floors, build = mixed()
    saved = deepcopy(floors)
    audit = {}
    events = []
    observed = []

    def ask(role, action, guide, ctx, task=None, **kw):
        if guide == t.FOCUS:
            assert ctx["site"][0]["movable"] == {"desk": 2}
            assert not ctx["screen"]["level1/room1/desk1"]["reached"]
            assert "top1" in ctx["surfaces"]["level1/room1"]["desk"]
            return focus()
        if role == "E":
            assert ctx["checks"]["fronts"][0]["status"] == "blocked"
            assert ctx["checks"]["fronts"][1]["status"] == "reached"
            assert all(v["kit"] != "workbench" for v in ctx["tools"].values())
            key = next(
                k
                for k, v in ctx["tools"].items()
                if v["kit"] == obj and abs(v["northM"]) == 1.2
            )
            return dict(action=key, idea="虚构说明，不应转交负责人")
        if role == "Q":
            assert "idea" not in ctx and "intent" not in ctx
            assert sum(a["examined"] for a in ctx["neighbors"]) == 1
            observed.append(ctx["route"])
            if ctx["route"] == "reached":
                assert ctx["leafPx"]["use"] > 0
                assert len(kw["images"]) == 3
            else:
                assert len(kw["images"]) == 2
            return dict(
                entry="门",
                room="间距",
                use="核查",
                risk="静态",
                peer="邻桌可达",
                safe=safe,
            )
        assert role == "D" and "虚构说明" not in str(ctx)
        assert ctx["trials"]["B"]["actualChange"][0]["northM"] == (
            1.2 if obj == "desk" else -1.2
        )
        return dict(choice=choice, advantage="通行", cost="位置")

    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **kw: events.append(kw),
        model=SimpleNamespace(vision=True),
        check=lambda: None,
        warnings=[],
    )
    selected = t.rehearse(
        run, SimpleNamespace(id="t"), "使用桌面", "", floors, build, audit
    )
    assert floors == saved
    assert audit["surface"] == "top1"
    assert observed == ["blocked", "reached"], run.warnings
    if not safe or choice == "base":
        assert selected is None
        return
    branch, report = selected
    assert report["useRoutes"]["components"] == [report["paths"]]
    assert report["useRoutes"]["links"][0]["pathM"]
    assert len(use_routes.reached(report["useRoutes"])) == 2
    before, after = floors["level1"][0], branch["level1"][0]
    assert before["workroom"] == after["workroom"]
    assert before["equipment"] == after["equipment"]
    assert (
        after["stations"]["kit"] == "workbench"
        and after["stations"]["pattern"] == "rows"
    )
    assert before["stations"]["poses"][-1] == after["stations"]["poses"][-1]
    assert all(
        p.startswith("level1/room1/" + obj + "1/")
        for p in components.difference(build(floors), build(branch))
    )


def test_final_screen_keeps_unexamined_blocker_and_warning(monkeypatch):
    floors, build = mixed()
    c = build(floors)
    events = []
    run = SimpleNamespace(log=lambda event, **kw: events.append(kw), warnings=[])
    monkeypatch.setattr(t.access, "geometry", lambda c, a: use_routes.construction(c))
    t.final_check(run, SimpleNamespace(id="t"), c, SimpleNamespace(id="hash"), {})
    assert events[-1]["unverified"] == ["level1/room1/desk1"]
    assert run.warnings


def test_restricted_rooms_and_group_locks():
    floors, build = mixed()
    r = floors["level1"][0]
    r["anchors"] = [["divider", "west"]]
    data, _ = t.measure(build(floors), r, focus())
    assert all(v["kit"] == "desk" for v in t.local_tools(r, data).values())
    r["relations"] = [["desk", "face", "divider", "面向"]]
    assert not t.choices(r)
    assert not t.local_tools(r, data)


def test_leaf_cannot_be_substituted_and_connected_stands_cannot_be_lost():
    floors, build = mixed()
    r = floors["level1"][0]
    with pytest.raises(Invalid, match="缺少对应"):
        t.measure(build(floors), r, dict(focus(), surface="absent"))
    a = dict(
        routes={p: dict(status="reached") for p in ["a", "b"]}, components=[["a", "b"]]
    )
    with pytest.raises(Invalid, match="连通"):
        use_routes.preserve(a, dict(a, components=[["a"], ["b"]]))
    with pytest.raises(Invalid, match="站位"):
        use_routes.preserve(a, dict(a, routes={"a": dict(status="reached")}))


def test_displacement_does_not_repeat_intent():
    assert t.delta([[2, 2, 4.4, "north"]], [[2, 2, 3.7, "north"]]) == [
        dict(index=2, eastM=0, northM=-0.7, oldFace="north", newFace="north")
    ]
