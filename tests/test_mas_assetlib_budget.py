"""AssetTools-1.5. No automatic choice, delivery, retry or budget extension."""

from types import SimpleNamespace

import pytest

from wb.assetlib_local import LocalAssets
from wb.assetlib_scene import enrich
from wb.assetlib_tools import DEFAULT_ASSET_BUDGET, AssetTools, run_asset_task
from wb.common import Invalid
from wb.project import Project
from wb.tasks import Scheduler

from .test_mas_assetlib_design import session
from .test_mas_assetlib_scene import scene


class Script:
    model = "offline"
    vision = False
    ready = True

    def __init__(self, orders, fail=None):
        self.orders = iter(orders)
        self.ctx = []
        self.fail = fail

    def request(self, role, action, guide, ctx, rec, **kwargs):
        if role == "E":
            assert ctx["remaining"] == ctx["reviewBudget"]["remainingIncludingThisTurn"]
            self.ctx.append(ctx)
            return next(self.orders)
        assert role in ("Q", "F")
        return {
            "pass": role != self.fail,
            "issues": [] if role != self.fail else ["模拟退回"],
        }


def flow(tmp_path, orders, fail=None, **kw):
    d = session(tmp_path)
    p = Project(d.catalog.root.parents[1])
    model = Script(orders, fail)
    run = Scheduler(model, p.base)
    outcome = run_asset_task(p, run, "测试", **kw)
    return outcome, model, [c["role"] for c in run.calls], d.catalog


def initial():
    return [
        dict(tool="search", query="", reason="查阅"),
        dict(tool="inspect", ids=["c1"], reason="检查"),
    ]


def decide(name="decide_reuse"):
    return dict(tool=name, selected="c1", reasons={"c1": "本次选择"})


def op(tool, **args):
    return dict(tool=tool, reason="操作", **args)


def test_default_allows_manual_path_after_turn_fourteen(tmp_path):
    orders = (
        initial()
        + [op("recall", search_id="q1")] * 11
        + [decide("decide"), op("reuse"), op("observe"), op("submit")]
    )
    out, m, roles, cat = flow(tmp_path, orders)
    assert DEFAULT_ASSET_BUDGET == 22 and len(m.ctx) == 17
    assert m.ctx[13]["remaining"] == 9
    assert m.ctx[14]["reviewBudget"]["stepwise"] == ["reuse", "observe", "submit"]
    assert m.ctx[-1]["reviewBudget"]["steps"] == ["submit"]
    assert roles == ["E"] * 17 + ["Q", "F"] and out["accepted"]
    assert len(cat._state()["instances"]) == 1


def test_explicit_budget_is_not_extended(tmp_path):
    orders = initial() + [op("browse")] * 11 + [decide("decide"), op("reuse")]
    out, m, roles, cat = flow(tmp_path, orders, budget=14)
    assert m.ctx[-1]["reviewBudget"]["spare"] == -1
    assert roles == ["E"] * 14 and out["status"] == "budget"
    assert not cat._state()["instances"]


@pytest.mark.parametrize("fail", [None, "Q", "F"])
def test_explicit_combined_action_and_separate_review(tmp_path, fail):
    out, m, roles, cat = flow(
        tmp_path, initial() + [decide(), op("submit")], fail, budget=4
    )
    assert [c["reviewBudget"]["minimum"] for c in m.ctx] == [4, 3, 2, 1]
    assert set(m.ctx[-1]["tools"]) >= {"revise", "submit", "stop"}
    assert (
        m.ctx[-1]["last"]["submitted"] is False
        and m.ctx[-1]["last"]["actual"]["triangles"] == 1
    )
    assert out["accepted"] == (fail is None) and roles == ["E"] * 4 + ["Q", "F"]
    assert len(cat._state()["instances"]) == 1


def test_combined_action_never_submits_by_itself(tmp_path):
    out, m, roles, cat = flow(tmp_path, initial() + [decide()], budget=3)
    assert not out["accepted"] and out["status"] == "budget"
    assert roles == ["E"] * 3 and len(cat._state()["instances"]) == 1


@pytest.mark.parametrize(
    "bad", [{"selected": None}, {"selected": "c9"}, {"reasons": {}}, {"reason": "冲突"}]
)
def test_no_partial_choice_when_invalid(tmp_path, bad):
    out, m, roles, cat = flow(tmp_path, initial() + [decide() | bad, op("stop")])
    assert out["status"] == "stopped" and "error" in m.ctx[-1]["last"]
    assert not cat._state()["decisions"] and not cat._state()["instances"]


def test_missing_reason_can_be_supplied_without_losing_views(tmp_path, monkeypatch):
    d = session(tmp_path)
    seen = []

    def vision(angles, images):
        seen.append(angles)
        return ["已见"] * len(angles)

    monkeypatch.setattr("wb.assetlib_tools.render", lambda model, view: view.encode())
    tools = AssetTools(d.catalog, vision=vision)
    for action in initial():
        tools.call(action)
    views = [dict(id="c1", view="side"), dict(id="c1", view="top")]
    with pytest.raises(Invalid, match="retry_look"):
        tools.call(dict(tool="look", views=views))
    assert not seen and tools.context()["pendingLook"] == views
    tools.call(op("retry_look"))
    assert seen == [["side", "top"]] and "retry_look" not in tools.menu()
    assert tools.context()["pendingLook"] is None
    assert tools.viewed.keys() == {"c1"}


def test_local_failures_cost_budget_and_handoff_is_host_only(tmp_path):
    d = session(tmp_path)
    t = LocalAssets(d.run, d.task, target="first", catalog=d.catalog, budget=4)
    with pytest.raises(Invalid):
        t.call({"tool": "search", "query": ""})
    assert t.context()["remaining"] == 3
    with pytest.raises(Invalid):
        t.context(remaining=4)
    key = t.call(initial()[0])["hits"][0]["id"]
    t.call(op("inspect", ids=[key]))
    t.call(dict(tool="decide_reuse", selected=key, reasons={key: "外部件"}))
    assert not t.context()["tools"] and t.handoff()["track"] == "R"
    with pytest.raises(Invalid):
        t.call(op("observe"))
    assert not d.run.calls


def test_same_session_enrich_inherits_inspection_and_budget(tmp_path):
    d = session(tmp_path)
    for action in initial():
        d.read(action)
    d.inventory = d.catalog.browse()
    d.discovery = d.reader.discovery()
    model = Script([decide(), op("keep")])
    d.run.model = model
    p = Project(d.catalog.root.parents[1])
    v = scene()
    out, receipt = enrich(
        SimpleNamespace(project=p, run=d.run),
        v,
        d.text,
        task=d.task,
        catalog=d.catalog,
        session=d,
    )
    assert out is v and not receipt["accepted"] and d.task.state == "active"
    assert model.ctx[0]["remaining"] == 22 and model.ctx[0]["reviewBudget"][
        "steps"
    ] == ["decide_reuse", "surfaces", "place", "submit"]
    assert model.ctx[1]["reviewBudget"]["steps"] == ["surfaces", "place", "submit"]
    assert len(d.run.tasks) == 1


def test_observer_only_draft_survives_menu_but_cannot_submit(tmp_path):
    from wb.assetlib_scene import PlacementTools

    from .test_mas_assetlib_scene import place

    d = session(tmp_path)
    cat = d.catalog
    ref = cat.search()["hits"][0]["ref"]
    row = cat.reuse(cat.decide({ref: "试放"}, ref)["decision"])
    base = scene()
    viewer = PlacementTools(cat, base, (), None)
    viewer.offer, viewer.report = place(cat, base, row)
    viewer.call(op("hosts"))
    assert viewer.report and viewer.offer and "submit" not in viewer.menu()
    with pytest.raises(Invalid):
        viewer.call(op("submit"))


def test_selected_source_revocation_still_clears_trial(tmp_path):
    from wb.assetlib_scene import PlacementTools

    d = session(tmp_path)
    tools = PlacementTools(d.catalog, scene(), (), None)
    for action in initial() + [decide()]:
        tools.call(action)
    site = tools.call(op("surfaces", host="desk", path="part1"))["items"][0]["site"]
    tools.call(op("place", site=site, xy_m=[14, 4], yaw_rad=0))
    assert "submit" in tools.menu()
    d.catalog.quarantine(tools.results["c1"], "撤回")
    assert "submit" not in tools.menu() and tools.report is None and tools.offer is None
