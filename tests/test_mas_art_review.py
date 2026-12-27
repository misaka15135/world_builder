"""ArtReview-1. Simulated model replies, isolated ENU m mesh, no app or credentials."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_floor_review import floor
from wb import architecture, art_observation, art_review, components, geometry
from wb.common import Invalid, canonical
from wb.tasks import Scheduler

ROOM = "level1/room3"
GROUP = ROOM + "/meeting1"
TEXT = "留出讨论空间，能看清桌面。"
PLAN = dict(
    quote="能看清桌面",
    assumption="从侧面接近",
    goal="由前景引向桌面",
    focus=GROUP,
    views=[ROOM, GROUP],
    reason="比较门口和桌旁",
)
WALL = dict(PLAN, views=[ROOM, "east"], reason="检查门口和入口东向所见")
PROPOSAL = dict(
    gap="门口首读落在白色纸张，未引向桌面",
    options=[
        dict(view=ROOM, lead=GROUP, idea="偏轴露出右侧边线", cost="桌角可能出画"),
        dict(view=GROUP, lead=GROUP, idea="优先近看完整桌边", cost="门口仍重叠"),
    ],
    pick=1,
    reason="尝试从门口读出右边线",
    path=GROUP,
    change="在桌组右侧留出更多空隙",
    test="从门口首读指向桌面",
    gain=dict(kind="firstRead", path=GROUP + "/top1"),
    veto="近景看不清桌面",
)


class Replay:
    ready = True
    model = "simulated-art"

    def __init__(
        self,
        *,
        vision=True,
        owner=None,
        verdict=True,
        pick="trial",
        plan=None,
        recheck=None,
    ):
        self.vision = vision
        self.owner = owner or {}
        self.verdict = verdict
        self.pick = pick
        self.plan = plan or PLAN
        self.recheck = recheck or dict(
            view=GROUP, reason="东望未见桌组，回到已到达的桌旁看边角"
        )
        self.inputs = []
        self.first_view = True

    def request(self, role, action, guide, ctx, receipt, *, images=None):
        self.inputs.append((role, ctx))
        if role == "Q":
            assert set(ctx) == {
                "base",
                "run_id",
                "sizePx",
                "imageHashes" if self.vision else "rows",
            }
            assert not any(s in str(ctx) for s in (TEXT, ROOM, "meeting", "proposal"))
            if self.vision:
                assert len(images) == 1 and images[0].startswith(b"\x89PNG")
                # Deliberately scripted positive control. The original unchanged
                # observer response is tested separately as a negative control.
                if self.first_view:
                    self.first_view = False
                    return dict(
                        first="右侧白纸",
                        basis="亮色块",
                        unknown="字迹",
                        point=[553, 518],
                    )
                if not getattr(self, "after_first", False) and any(
                    r == "E" for r, _ in self.inputs
                ):
                    self.after_first = True
                    return dict(
                        first="横向桌面",
                        basis="棕色长边",
                        unknown="具体用途",
                        point=[530, 526],
                    )
                return dict(
                    first="棕色平面",
                    basis="中央大块色面",
                    unknown="具体用途",
                    point=[500, 518],
                )
            assert not images
            return dict(
                first="色块",
                basis="边界与均色",
                unknown="没有图像",
                id=ctx["rows"][0][0],
            )
        if guide == art_review.SELECT:
            if "keep" in self.plan:
                return deepcopy(self.plan)
            assert "camerasMdeg" not in ctx
            return dict(
                {k: v for k, v in self.plan.items() if k != "views"},
                scope="group",
                subject="整组位置",
            )
        if guide == art_review.VIEWS:
            assert ctx["probe"][GROUP]["subjectPx"] > 0
            return dict(views=self.plan["views"], reason=self.plan["reason"])
        if guide == art_review.RECHECK:
            assert ctx["before"]["east"]["limitation"] in ("noProjection", "occluded")
            assert GROUP in ctx["available"] and "east" not in ctx["available"]
            return self.recheck
        if guide == art_review.DESIGN or guide.startswith(art_review.LIMIT):
            return deepcopy(PROPOSAL)
        if role == "E":
            assert ctx["path"] == GROUP and ctx["ranges"]["axes"]["east"]["allowedM"]
            return dict(
                dict(
                    ticket=ctx["ticket"],
                    path=GROUP,
                    decision="accept",
                    reason="沿西向试移，保留右侧空间",
                    deltaM=[-0.45, 0],
                ),
                **self.owner,
            )
        if guide == art_review.COMPARE:
            checks = {ROOM: "首读由纸张转到桌面", GROUP: "椅背出画，桌面仍可见"}
            if "east" in ctx["before"]:
                assert not ctx["comparison"]["east"]["canSupport"]
                checks["east"] = "只见墙和洞口，不能支持本案"
            return dict(
                choice=self.pick,
                checks=checks,
                evidenceView=ROOM,
                hardReview="原话要求看清桌面，两处仍能见台面",
                lossReview="近桌边缘裁切，原站位可用，局部损失可接受",
                reason="权衡桌缘裁切和侧边空隙",
                **notes(ctx),
            )
        assert (role, action) == ("F", "check")
        assert "proposal" not in ctx and "opinion" not in ctx["views"][ROOM]
        return {
            "pass": self.verdict,
            "issues": [] if self.verdict else ["净空未证实"],
            "gainVerified": self.verdict,
            **notes(ctx),
        }


def notes(ctx):
    return dict(
        gainReview="模拟首读由纸张转到桌面，仍不能证明讨论体验。",
        entryReview="室门用同一眼点，建筑入口另计。",
        useReview="仍看得到台面，近处一张椅背不在画内。",
        lostReview={
            v: {
                p: dict(
                    cause=row["cause"],
                    effect="近处不能确认此部位，原位通行未失去，保留其他视角复核",
                )
                for p, row in paths.items()
            }
            for v, paths in ctx["gone"].items()
        },
    )


def play(initial, builder, model, *, approved=None, capture=None, protected=()):
    run = Scheduler(model, {"contentHash": "isolated"})
    run.approved_changes = approved
    if capture:
        run.capture = capture
    task = run.delegate(None, TEXT, {"unit"}, "isolated")
    result = art_review.inspect(
        SimpleNamespace(run=run, builder=builder),
        task,
        TEXT,
        {},
        initial,
        protected=protected,
    )
    return result, run


def test_binding_uses_frontmost_id_and_never_accepts_model_path():
    rgb = np.zeros((3, 3, 3), dtype=np.uint8)
    ids = np.array([[0, 1, 1], [2, 3, 2], [4, 4, 4]])
    reply = dict(
        first="中央轮廓",
        basis="对比",
        unknown="用途",
        point=[500, 500],
        path="invented",
        id=99,
    )
    run = SimpleNamespace(
        approved_changes=None,
        model=SimpleNamespace(vision=True),
        ask=lambda *a, **kw: reply,
    )
    assert art_observation.blind(run, rgb, ids, b"data")["hit"] == 3
    reply["point"] = []
    assert art_observation.blind(run, rgb, ids, b"data")["hit"] == 0
    reply["point"] = [False, 1]
    with pytest.raises(Invalid):
        art_observation.blind(run, rgb, ids, b"data")
    run.model.vision = False
    with pytest.raises(Invalid):
        art_observation.blind(run, rgb, ids, b"data")


def test_cannot_swap_camera_or_claim_a_change_from_other_pixels():
    report = dict(cameraMdeg=([0, 0, 1], [0, 1, 1], 90))
    rgb = np.zeros((1, 2, 3), dtype=np.uint8)
    a = art_observation.Shot(rgb, np.array([[0, 1]]), [None, GROUP], report)
    b = deepcopy(a)
    b.rgb[0, 0] = 100
    assert not a.change(b, GROUP)
    b.report["cameraMdeg"][0][1] = 0.4
    with pytest.raises(Invalid):
        a.change(b, GROUP)


def test_intent_must_differ_and_view_and_target_must_exist():
    poses = {ROOM: ([0, 0, 1], [0, 1, 1], 90), GROUP: ([0, 2, 1], [1, 2, 1], 80)}
    for patch in (dict(quote="虚构"), dict(views=[ROOM, ROOM]), dict(focus="absent")):
        with pytest.raises(Invalid):
            art_review.choices(dict(PLAN, **patch), TEXT, [GROUP], poses)
    base = {k: dict(visiblePx={GROUP: 10}) for k in poses}
    opts = PROPOSAL["options"]
    for patch in (
        dict(options=[opts[0], dict(opts[0], idea="另一种措辞")]),
        dict(pick=True),
        dict(path="other"),
        dict(options=[opts[0], dict(opts[1], lead="absent")]),
    ):
        with pytest.raises(Invalid):
            art_review.select(dict(PROPOSAL, **patch), base, GROUP, [GROUP], [GROUP])
    assert (
        art_review.select(dict(PROPOSAL, pick=2), base, GROUP, [GROUP], [GROUP])
        == GROUP
    )


@pytest.fixture(scope="module")
def scene():
    if not geometry.detect():
        pytest.skip("Blender required")
    builder = geometry.BlenderBuilder(geometry.detect())
    c = floor()
    return (c, *architecture.realize(c, builder, lambda: True)), builder


def test_real_shift_anonymous_views_and_wir_override_round_trip(scene):
    initial, builder = scene
    prior = canonical(initial[0].cells)
    result, run = play(initial, builder, Replay(plan=WALL))
    events = {r["stage"]: r for r in run.events if r["event"] == "art_review"}
    assert "adopt" in events, run.events[-1]
    assert [r["role"] for r in run.calls] == list("CCQQCQCEQQQCF")
    assert GROUP not in events["before"]["views"]
    assert initial[1].id != result[1].id and prior == canonical(initial[0].cells)
    assert set(result[0].overrides) == {GROUP} and not initial[0].overrides
    assert all(components.within(k, GROUP) for k in events["built"]["changed"])
    base = events["before"]["views"] | events["supplement"]["views"]
    assert base["east"]["imageHash"] == events["after"]["views"]["east"]["imageHash"]
    assert not events["delta"]["comparison"]["east"]["canSupport"]
    assert events["delta"]["loss"][GROUP]
    assert events["delta"]["gain"]["hits"] == [False, True]
    gone = events["delta"]["gone"]
    assert gone[GROUP][GROUP + "/backrest1"]["cause"] == "outside"
    assert gone[ROOM][GROUP + "/leg1"]["cause"] == "occluded"
    for review in (events["compare"]["reply"], events["verify"]["verdict"]):
        assert review["lostReview"][GROUP][GROUP + "/backrest1"]["cause"] == "outside"
    for key in PLAN["views"]:
        a, b = base[key], events["after"]["views"][key]
        assert a["cameraMdeg"] == b["cameraMdeg"]
        assert a["firstPath"] == b["firstPath"] == GROUP
        assert (
            a["imageHash"] != b["imageHash"] and events["delta"]["changedPx"][key] > 0
        )
    assert (
        events["built"]["beforeAccess"]["stationsM"][GROUP]
        != events["built"]["afterAccess"]["stationsM"][GROUP]
    )
    c = result[0]
    reopened = components.restore(
        dict(plan=c.p, sizeM=c.size, subdivision=c.subdivision, overrides=c.overrides)
    )
    assert not components.difference(c, reopened)
    canonical(run.report())


@pytest.mark.parametrize(
    "recheck",
    [
        dict(keep="无相关视角"),
        dict(view="east", reason="重复机位"),
        dict(view="west", reason="复看仍无关"),
    ],
)
def test_wall_only_cannot_support_a_design(scene, recheck):
    initial, _ = scene
    result, run = play(initial, None, Replay(plan=WALL, recheck=recheck))
    assert result is initial and "E" not in [r["role"] for r in run.calls]
    assert run.events[-1]["stage"] == ("keep" if "keep" in recheck else "rollback")


@pytest.mark.parametrize(
    "owner",
    [
        dict(decision="reject"),
        dict(decision="counter"),
        dict(ticket="old"),
        dict(path=ROOM),
        dict(deltaM=[0, 0]),
        dict(deltaM=[3, 0]),
    ],
)
def test_receipt_denied_or_invalid_never_builds(scene, owner):
    initial, _ = scene
    result, run = play(initial, None, Replay(vision=False, owner=owner))
    assert result is initial
    assert [r["role"] for r in run.calls] == list("CCQQCE")
    assert run.events[-1]["stage"] == ("keep" if "decision" in owner else "rollback")


def test_approved_or_design_keep_no_blind_leak(scene):
    initial, _ = scene
    for approved, stages in [({"instructions": TEXT}, []), (None, ["C"])]:
        result, run = play(
            initial, None, Replay(plan=dict(keep="没有跨视角要求")), approved=approved
        )
        assert result is initial and [r["role"] for r in run.calls] == stages


def test_protected_leaf_cannot_be_moved_by_selecting_its_group(scene):
    initial, _ = scene
    result, run = play(initial, None, Replay(), protected=[GROUP + "/top1"])
    assert result is initial and run.events[-1]["stage"] == "rollback"
    assert [r["role"] for r in run.calls] == list("CCQQC")
    assert GROUP not in run.model.inputs[-1][1]["movable"]


def test_stale_base_after_owner_response_never_builds(scene):
    initial, _ = scene

    class Stale(Replay):
        def request(self, role, action, guide, ctx, receipt, **kwargs):
            result = super().request(role, action, guide, ctx, receipt, **kwargs)
            if role == "E":
                ctx["base"]["contentHash"] = "changed"
            return result

    result, run = play(initial, None, Stale())
    assert result is initial and "源稿变化" in run.events[-1]["reason"]


def test_replacement_station_cannot_rescue_lost_original_view(scene):
    initial, builder = scene
    result, run = play(initial, builder, Replay(owner=dict(deltaM=[0, -0.35])))
    built = next(r for r in run.events if r.get("stage") == "built")
    assert built["afterAccess"]["neighbors"][GROUP]
    assert result is initial and "原诊断站位不可达" in run.events[-1]["reason"]


@pytest.mark.parametrize("pick,last", [("base", "C"), ("trial", "F")])
def test_original_is_returned_after_comparison_or_independent_veto(scene, pick, last):
    initial, builder = scene
    result, run = play(
        initial, builder, Replay(vision=pick == "trial", pick=pick, verdict=False)
    )
    assert run.calls[-1]["role"] == last and result is initial
    assert (
        run.events[-1]["stage"] == "rollback"
        and run.events[-1]["retainedHash"] == initial[1].id
    )
    assert not initial[0].overrides
