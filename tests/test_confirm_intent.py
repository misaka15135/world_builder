"""Check consistency between plan approval, construction, recovery and review."""

from types import SimpleNamespace

import pytest

from tests.test_composition import Synthetic
from wb.checkpoint import Checkpoint
from wb.common import Invalid
from wb.composition.landscape import road_limits
from wb.creation import CreationFlow
from wb.library import Library
from wb.project import Project
from wb.review import review
from wb.tasks import Scheduler


def test_final_counts_reach_build_and_review(tmp_path):
    text = "设计陶艺工坊，四个拉坯台，北墙放电窑。"
    seen = set()

    class Workshop(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            if role == "A":
                assert "approvedChanges" not in ctx
                initial = super().request(role, action, guide, ctx, rec)
                initial["items"][1]["count"] = 4
                return initial
            assert ctx["approvedChanges"] == dict(
                fields={"items": {"拉坯台": {"count": 6}}}, instructions=[]
            )
            assert "approvedChanges" in guide
            if role in ("B", "C", "D", "F"):
                assert ctx["intent"] == text
            seen.add(role)
            return super().request(role, action, guide, ctx, rec)

    def confirm(view):
        draft = view["draft"]
        if draft["items"][1]["count"] == 4:
            draft["items"][1]["count"] = 6
            return dict(draft=draft)
        return True

    project = Project(tmp_path / "ceramics", True)
    flow = CreationFlow(project, Library(project), Workshop(), None, confirm)
    flow.execute(text)
    assert seen == set("BCDEF")


def test_only_confirmed_instructions_change_recovery(tmp_path):
    text = "河谷小镇，禁止东西道路。"

    class Revision(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            assert role == "A" and ctx["intent"] == text
            assert "approvedChanges" not in ctx
            if ctx["instruction"] == "无效修改":
                return dict(kind="other")
            return ctx["draft"]

    run = Scheduler(Revision(), "base")
    run.resume_home = tmp_path
    run.intent = {"links": []}
    checkpoint = Checkpoint(run, text)

    def key():
        return checkpoint.identity("B", "propose", "design", {"intent": text}, None)

    proposal = key()
    draft = dict(kind="urban", style="村镇", refine=False)
    answers = iter(
        [
            dict(instruction="无效修改"),
            dict(instruction="河岸留白"),
            dict(draft=dict(draft, style="南北大道风格")),
            True,
        ]
    )
    flow = SimpleNamespace(run=run, confirm=lambda view: next(answers))
    _, local = review(flow, text, draft, dict, dict)
    assert road_limits(local) == dict(ban=False, blocked={"y"}, required=set())
    assert run.approved_changes == dict(
        fields={"style": "南北大道风格"}, instructions=["河岸留白"]
    )
    assert key() != proposal
    revised = key()
    run.approved_changes["instructions"] = []
    assert key() not in (proposal, revised)


def test_manual_reversion_overrides_earlier_instruction():
    class Replan(Synthetic):
        def request(self, role, action, guide, ctx, rec):
            assert "original" not in ctx
            return dict(landmarks=[dict(name="哨塔", count=5)])

    run = Scheduler(Replan(), "base")
    original = dict(landmarks=[dict(name="哨塔", count=2)])
    answers = iter([dict(instruction="哨塔改为五座"), dict(draft=original), True])
    flow = SimpleNamespace(run=run, confirm=lambda view: next(answers))
    review(flow, "两座哨塔", original, dict, dict)
    assert run.approved_changes["fields"] == {"landmarks": {"哨塔": {"count": 2}}}


@pytest.mark.parametrize("refine", [False, True])
def test_unchanged_approval_keeps_original_intent(refine):
    run = Scheduler(Synthetic(), "base")
    plan = dict(kind="urban", refine=False)
    answers = iter([dict(draft=dict(plan, refine=refine)), True])
    flow = SimpleNamespace(run=run, confirm=lambda view: next(answers))
    _, text = review(flow, "山镇", plan, dict, dict)
    assert text == "山镇" and run.approved_changes is None


def test_cancel_discards_pending_edits():
    run = Scheduler(Synthetic(), "base")
    answers = iter([dict(draft=dict(name="小镇")), False])
    flow = SimpleNamespace(run=run, confirm=lambda view: next(answers))
    with pytest.raises(Invalid, match="取消"):
        review(flow, "村庄", dict(name="村庄"), dict, dict)
    assert run.approved_changes is None
