"""DraftObservation-1. Simulated agents, actual building meshes and ENU cameras."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_assembly_draft import CORE, TASK, Agent, build, edit
from tests.test_floor_review import floor
from wb import architecture, assembly, geometry, sight
from wb import draft_observation as observation
from wb.common import digest


def sample():
    return observation.Frame(
        ([0, 0, 1], [1, 0, 1], 90),
        np.zeros((3, 3, 3), dtype=np.uint8),
        np.array([[0, 0, 2], [0, 1, 2], [0, 1, 2]]),
        3,
    )


class Witness(Agent):
    def __init__(self, *items):
        super().__init__(*items)
        self.images = {}
        self.model = SimpleNamespace(
            vision=True, assembly_drafts=True, draft_observation=True
        )

    def active(self):
        return True

    def capture(self, key, frames):
        self.images.update({(key, k): v for k, v in frames.items()})

    def ask(self, role, action, guide, context, *args, **kw):
        if kw.get("images"):
            assert role == "Q" and action == "assess"
        if guide == observation.DESCRIBE:
            assert set(context) == {"sizePx"} and len(kw["images"]) == 1
        return super().ask(role, action, guide, context, *args, **kw)


def test_raster_points_include_misses_and_occluded_parts():
    frame = sample()
    agent = Witness(
        dict(
            observed="图",
            unknown="未知",
            points=[[0, 0, "背景"], [500, 500, "中心"], [1000, 1000, "边缘"]],
        )
    )
    row = observation.describe(agent, frame, sight.png(frame.rgb))
    assert row["parts"] == [[1, 2, [1, 1, 1, 2]], [2, 3, [2, 0, 2, 2]], [3, 0, None]]
    assert [pt["id"] for pt in row["hits"]] == [0, 1, 2]
    assert row["mode"] == "indirect"


@pytest.mark.parametrize("vision,approved", [(False, False), (True, True)])
def test_geometry_only_never_sends_pixels(vision, approved):
    agent = Witness()
    agent.model.vision = vision
    agent.approved_changes = approved
    row = observation.describe(agent, sample(), b"unused")
    assert row["mode"] == "projection" and "observed" not in row and not agent.calls


def test_only_changed_target_pixels_count():
    a, b = sample(), sample()
    b.rgb[0, 0] = 12
    b.ids[1, 1] = 2
    assert observation.changes(a, b)["changedPx"] == 0
    b.rgb[1, 1] = 1
    b.rgb[1, 0] = 2
    b.ids[1, 0] = 1
    delta = observation.changes(a, b)
    assert delta["changedPx"] == 2
    assert delta["fromPartsPx"] == [1, 0, 0]
    assert delta["toPartsPx"] == [1, 1, 0]


@pytest.mark.parametrize(
    "views", [[], ["bad"], ["front", "front"], ["front"], ["station"]]
)
def test_no_fabricated_camera_or_unseen_diagnosis(monkeypatch, views):
    frame = sample()
    agent = Witness(
        dict(views=views, reason="核查"),
        dict(observed="图", unknown="未知"),
        dict(view="front", ids=[3], difference="猜测", plan="猜测"),
    )
    monkeypatch.setattr(observation, "render", lambda b, p, c: {k: frame for k in c})
    data = dict(
        path="p",
        intent="需实物",
        blind={},
        detail=dict(cameraMdeg=frame.camera),
        fieldCheck={},
        after={},
    )
    frames, out = observation.inspect(
        agent, TASK, (None, SimpleNamespace(id="x")), data, {}, 1, CORE
    )
    assert list(frames) == ["front"] and not out.get("diagnosis")
    assert len(agent.calls) == (3 if views == ["front"] else 1)


@pytest.mark.parametrize("veto", [False, True])
def test_rejected_trial_reobserved_then_rebuilt_and_checked(veto):
    if not geometry.detect():
        pytest.skip("Blender required")
    c = floor()
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, lambda: True))
    room = c.subdivision["level1"][1]
    key = room["id"]
    path = key + "/assembly1"
    gap = dict(activity="观察", id=key, status="uncertain", reason="缺形态")
    summary = dict(assessment=dict(checks=[gap]), floorParts=[dict(id=key)])

    def review(second):
        return [
            dict(observed="可见面板", unknown="功能未知"),
            dict(core=[3], surface=3, status="match", reason="实测面板"),
            dict(checks=[dict(ids=[3] if second else [], reason="件宽")]),
            dict(tool="shared", surface=path + "/module3", widthM=0.6, reason="实测"),
            dict(
                decision="adopt" if second else "reject",
                status="supported" if second else "uncertain",
                reason="核对形态",
            ),
            {
                "pass": second and not veto,
                "issues": [] if second and not veto else ["拒收"],
            },
        ]

    agent = Witness(
        dict(quotes=["宽面板"]),
        dict(wall="north", name="组件", mounts=CORE, purpose="操作"),
        dict(views=["front"], reason="先看主体"),
        dict(observed="正面", unknown="未知", points=[]),
        dict(view="front", ids=[3], difference="看见金属板", plan="送审"),
        build(1),
        *review(False),
        dict(views=["station", "oblique"], reason="核对使用面"),
        dict(observed="使用面", unknown="未知", points=[]),
        dict(observed="斜侧", unknown="未知", points=[]),
        dict(view="station", ids=[3], difference="可见面太窄", plan="加宽"),
        edit(1, dict(id=3, w=0.68)),
        build(2),
        *review(True),
    )
    proof = dict(
        choice=dict(quote="宽面板"),
        assetHash=initial[1].id,
        verdict=dict(status="missing"),
        blind={},
    )
    built, _ = assembly.attempt(
        SimpleNamespace(run=agent, builder=builder),
        TASK,
        dict(intent="宽面板", rooms=[sight.inventory(c)[1]]),
        initial,
        summary,
        assembly.sites(c, room),
        dict(gap, quote="宽面板"),
        inspection=dict(spec=None, proof=proof, tool="scan"),
    )
    events = dict(agent.events)
    assert (built is initial) == veto
    assert events["draft_view_read"]["grounded"]
    assert events["fixture_trial_check"]["verified"]
    operations = [
        ctx
        for role, ctx in agent.calls
        if role == "E" and "nextTools" in ctx and "observation" in ctx
    ]
    assert operations[0]["observation"]["diagnosis"]["ids"] == [3]
    assert sum(name == "assembly_blind" for name, _ in agent.events) == 2
    first, second = [e for name, e in agent.events if name == "draft_view_comparison"]
    assert first["fromDraft"] == first["toDraft"] == 1
    assert first["views"]["front"]["changedPx"] == 0 and second["toDraft"] == 2
    assert (
        agent.images["inspect-t-preview", "front"]
        == agent.images["inspect-t-trial", "front"]
    )
    delta = events["draft_view_comparison"]["views"]
    for name in ("station", "front", "oblique"):
        assert delta[name]["changedPx"] > 0 and delta[name]["toPartsPx"][2] > 0
        assert delta[name]["beforeHash"] == digest(agent.images["inspect-t-1", name])
        assert delta[name]["afterHash"] == digest(agent.images["inspect-t-2", name])
    assert agent.images["inspect-t-1", "front"] == agent.images["sight-t-1", "detail"]
    assert (
        agent.images["inspect-t-1", "station"]
        == agent.images["fixture-t-trial1", "station"]
    )


def test_ancestor_collision_limit_is_measurement_not_a_move():
    from tests.test_assembly_draft import SITE
    from wb import assembly_draft

    book = assembly_draft.Drafts(SITE, assembly.MATERIALS)
    initial = book.record(CORE)
    assert initial["valid"] and not initial["tangentLimits"]
    child = ["4", 3, "top", 0, 0, 0.2, 0.06, 0.04, "oak"]
    result = book.record([*CORE, child], 1)
    assert not result["valid"] and book.latest_valid == 1
    assert (
        dict(id=4, against=2, field="d", currentM=0.06, maxAtCenterM=0.03)
        in result["tangentLimits"]
    )
    assert book.states[2]["mounts"][3][6] == 0.06
    assert book.control(edit(2, dict(id=4, d=0.03)))["valid"]


@pytest.mark.parametrize(
    "update",
    [
        {"interval": True},
        {"interval": 0},
        {"interval": 3},
        {"axis": "u"},
        {"id": 90},
        {"id": True},
        {"at": "auto"},
        {"moves": [{"id": 4, "interval": 1}, {"id": 4, "interval": 2}]},
        {},
    ],
)
def test_slide_measures_only_the_explicit_draft_interval(update):
    from tests.test_assembly_draft import SITE
    from wb import assembly_draft
    from wb.common import Invalid

    book = assembly_draft.Drafts(SITE, assembly.MATERIALS)
    book.record(CORE)
    layer = ["4", 2, "front", 0, 0, 0.36, 0.02, 0.04, "jade"]
    assert not book.record([*CORE, layer], 1)["valid"]
    assert book.tools(False, 2)["slide"] == [2]
    assert "slide" not in book.tools(True, 2)
    move = dict(id=4, axis="v", interval=2, at="middle")
    move.update(update)
    order = dict(tool="slide", draft=2, reason="选择第二段中点", **move)
    if update:
        with pytest.raises(Invalid):
            book.control(order)
        assert len(book.states) == 2
    else:
        result = book.control(order)
        assert result["valid"] and result["diff"]["modified"] == [
            dict(old=4, new=4, fields={"v": [0, 0.888158]})
        ]
        assert book.states[2]["mounts"][3] == layer
        assert book.states[3]["mounts"][:3] == CORE
        assert "slide" not in book.tools(False, 3)


def test_after_no_op_select_interval_then_inspect_only_valid_draft():
    from tests.test_assembly_draft import SITE
    from wb import assembly_draft

    source = [*CORE, ["4", 2, "front", 0, 0, 0.36, 0.02, 0.04, "jade"]]
    agent = Agent(
        edit(1, dict(id=4, v=0)),
        dict(
            tool="slide",
            draft=1,
            id=4,
            axis="v",
            interval=1,
            at="middle",
            reason="选低位段",
        ),
        build(2),
    )
    book = assembly_draft.Drafts(SITE, assembly.MATERIALS)
    seen = []
    revised, _ = assembly_draft.draft(
        agent,
        TASK,
        1,
        dict(intent="实物", gap={}, materials=assembly.MATERIALS),
        dict(name="新件", mounts=source),
        SITE,
        book,
        preview=lambda n, st: seen.append((n, st["valid"])),
    )
    assert seen == [(2, True)] and "edit" not in agent.calls[1][1]["nextTools"]
    assert revised["mounts"][3][4] == -0.888158 and source[3][4] == 0


def test_invalid_image_description_can_fall_back_but_auth_failure_propagates(
    monkeypatch,
):
    from wb.common import Invalid
    from wb.model import InvalidModelReply

    agent = Witness()

    def failed(*a, **kw):
        raise InvalidModelReply("解析失败")

    monkeypatch.setattr(agent, "ask", failed)
    assert observation.describe(agent, sample(), b"frame")["mode"] == "projection"
    assert (
        observation.choose(agent, TASK, dict(draft=1, cameras=["front"]))["views"] == []
    )

    def denied(*a, **kw):
        raise Invalid("访问被拒")

    monkeypatch.setattr(agent, "ask", denied)
    with pytest.raises(Invalid, match="访问被拒"):
        observation.describe(agent, sample(), b"frame")
    with pytest.raises(Invalid, match="访问被拒"):
        observation.choose(agent, TASK, dict(draft=1, cameras=["front"]))


def test_compare_uses_source_camera_even_if_new_bounds_shift(monkeypatch):
    initial, after = sample(), sample()
    after.rgb[1, 1] = 60
    agent = Witness()
    frozen = {"oblique": initial}

    def project(built, path, cameras):
        assert cameras == {"oblique": initial.camera}
        return {"oblique": after}

    monkeypatch.setattr(observation, "render", project)
    delta = observation.compare(
        agent, TASK, (None, SimpleNamespace(id="asset")), "p", frozen, 1, 2
    )
    assert delta["oblique"]["changedPx"] == 1 and delta["oblique"]["toPartsPx"] == [
        1,
        0,
        0,
    ]
    assert len(agent.events) == 1 and not agent.calls
