"""HandoffDraft-1. Scripted E choices, real assembly input tools. Local XYZ m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from wb import assembly, assembly_draft, handoff_draft, sample_tools
from wb.common import Invalid
from wb.tasks import Scheduler


def assembly_reply():
    return dict(
        mounts=[
            ["root", 0, "top", 0, 0, 0.22, 0.2, 0.1, "jade"],
            ["disc", 1, "front", 0, 0, 0.06, 0.02, "iron"],
            ["cap", 1, "top", 0, 0, 0.03, 0.05, 0.04, "oak"],
        ],
        reason="圆件贴于正面，操作件在上方",
    )


def too_many():
    reply = assembly_reply()
    reply["mounts"] *= 2
    return reply


def session(*answers):
    run = Scheduler(SimpleNamespace(), {})
    parent = run.delegate(None, "首层", {"item"}, "layout")
    task = run.part(parent, "item", "handoff_main", "主区")
    calls = []
    scripted = iter(answers)

    def ask(role, action, guide, context, owner):
        assert (role, action) == ("E", "propose") and owner is task
        assert sample_tools.DESIGN in guide and "stop" in guide
        calls.append(context)
        result = next(scripted)
        if isinstance(result, Exception):
            raise result
        return result

    run.ask = ask
    book = assembly_draft.Drafts(
        dict(limitM=[0.45, 0.4, 0.37]), list(assembly.MATERIALS)
    )
    data = dict(
        intent="两室使用同一件样品",
        plan=dict(main="甲", aux="乙"),
        sampleScope=dict(quotes=["样品"]),
        materials=book.materials,
        support="level1/room1/reading1/top1",
        limitM=book.site["limitM"],
    )

    def seed(reply, **kwargs):
        return handoff_draft.seed(
            run,
            task,
            book,
            data,
            reply,
            sample_tools.DESIGN,
            asset_hash="source",
            binding="claim",
            **kwargs,
        )

    return run, book, calls, data, seed


@pytest.mark.parametrize(
    "bad", ["count", "row", "face", "parent", "ratio", "material", "profiles"]
)
def test_same_owner_corrects_invalid_input_once_without_template(bad):
    prior = assembly_reply()
    if bad == "count":
        prior = too_many()
    elif bad == "row":
        prior["mounts"][1].pop()
    elif bad == "profiles":
        prior["roundParts"] = [1]
    else:
        field, value = {
            "face": (2, "unknown"),
            "parent": (1, 5),
            "ratio": (3, 2.1),
            "material": (-1, "missing"),
        }[bad]
        prior["mounts"][1][field] = value
    original = deepcopy(prior)
    selected = assembly_reply()
    run, book, calls, data, seed = session(selected)
    state, radial, violations = seed(prior)
    assert prior == original and len(calls) == 1
    request = calls[0]
    assert request["prior"] == original and all(
        request[k] == v for k, v in data.items()
    )
    assert request["preflight"]["error"] and request["preflight"]["binding"] == "claim"
    assert request["preflight"]["assetHash"] == "source"
    assert state["valid"] and radial == [2] and not violations
    assert (
        list(book.states) == [1]
        and book.states[1]["mounts"] == sample_tools.expand(selected["mounts"])[0]
    )
    assert [e["event"] for e in run.events[-3:]] == [
        "handoff_seed_invalid",
        "handoff_seed_revision",
        "handoff_seed_result",
    ]
    assert run.events[-1]["geometry"] == state["geometry"]


def test_valid_draft_or_recorded_collision_does_not_trigger_repair():
    for overlap in (False, True):
        run, book, calls, _, seed = session()
        reply = assembly_reply()
        if overlap:
            reply["mounts"].append(["other", 1, "top", 0, 0, 0.03, 0.05, 0.04, "iron"])
        state, _, _ = seed(reply)
        assert state["valid"] is not overlap and not calls
        assert bool(state["overlapsM"]) == overlap
        with pytest.raises(Invalid, match="首稿已存在"):
            seed(too_many())
        assert not calls and len(book.states) == 1


def test_dimension_only_goes_to_existing_scoped_resize_and_never_stacks():
    reply = assembly_reply()
    reply["mounts"][0][5] = 0.002
    _, book, calls, _, seed = session()
    state, radial, violations = seed(reply)
    assert not state and radial == [2] and not calls and not book.states
    fixed = sample_tools.resize(
        reply["mounts"], violations, dict(setM=[[1, 6, 0.2]], reason="改正底宽")
    )
    assert book.record(sample_tools.expand(fixed)[0])["valid"]
    run, book, calls, _, seed = session(reply)
    with pytest.raises(Invalid, match="超限尺寸"):
        seed(too_many())
    assert len(calls) == 1 and not book.states and not run.events[-1]["recorded"]


@pytest.mark.parametrize(
    "answer",
    [
        dict(stop="无法保留结构"),
        dict(reject="拒绝改稿"),
        too_many(),
        dict(mounts=[], reason="不合法"),
    ],
)
def test_stop_or_second_error_preserves_first_reason(answer):
    run, book, calls, _, seed = session(answer)
    with pytest.raises(Invalid, match="初稿需3至5件"):
        seed(too_many())
    assert len(calls) == 1 and not book.states
    assert run.events[-2]["reply"] == answer
    assert (
        not run.events[-1]["recorded"]
        and run.events[-1]["error"] in calls[0]["preflight"]["error"]
    )
    assert run.events[-1]["reason"]


@pytest.mark.parametrize(
    "answer",
    [
        dict(reject="现有支承无法交付"),
        dict(stop="主动放弃"),
        dict(observed="仅见方块", unknown="用途不明"),
        {"pass": False, "issues": ["无实物依据"]},
        dict(mounts=[], reject="缺少功能依据"),
        dict(accept=False, reason="不同意接收"),
    ],
)
def test_no_structural_repair_for_content_decisions(answer):
    _, book, calls, _, seed = session()
    with pytest.raises(Invalid):
        seed(answer)
    assert not calls and not book.states


def test_permission_error_propagates_and_unchanged_site_is_required():
    _, book, calls, data, seed = session(Invalid("动作未获授权"))
    with pytest.raises(Invalid, match="^动作未获授权"):
        seed(too_many())
    assert len(calls) == 1 and not book.states
    data["limitM"] = [3, 3, 3]
    with pytest.raises(Invalid, match="约束不符"):
        seed(assembly_reply())
    assert len(calls) == 1 and not book.states
