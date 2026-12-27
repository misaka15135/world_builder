"""ArtReview-6. Synthetic opaque mesh, fixed ENU m cameras, scripted roles."""

from types import SimpleNamespace as NS

import pytest

from tests.test_mas_art_survey import ENTRIES, FRONT, GROUP, OTHER, ROOM, panel
from wb import access, art_evidence, art_observation, sight
from wb import art_review as art
from wb.common import Invalid
from wb.tasks import Scheduler

TARGET = GROUP + "/label1"
SIDE = ([0.5, 0, 1], [0, 2, 1], 80)
TEXT = "看清展板上的标记，保留侧面操作位置。"


class Display:
    ready = True
    vision = True
    model = "offline"

    def __init__(self, mode):
        self.mode = mode

    def request(self, role, action, guide, ctx, receipt, *, images=None):
        if guide == art.SELECT:
            return dict(
                quote="看清展板上的标记",
                assumption="从正面接近",
                goal="先读标记再转向操作位",
                focus=GROUP,
                scope="parts",
                subject="标记",
                reason="核对遮挡",
            )
        if guide == art.BIND:
            return dict(parts=[TARGET], reason="标记自身")
        if guide == art.VIEWS:
            return dict(views=["front", "side"], reason="正面及侧向操作")
        if role == "Q":
            assert "gain" not in ctx and "gone" not in ctx
            return dict(
                first="中央色块", basis="轮廓", unknown="用途", point=[500, 500]
            )
        if guide == art.DESIGN:
            return dict(
                gap="左缘被挡",
                options=[
                    dict(
                        view="front",
                        lead=GROUP,
                        idea="解除标记遮挡",
                        cost="遮挡移至右侧",
                    ),
                    dict(
                        view="side",
                        lead=GROUP,
                        idea="优先保证操作位",
                        cost="正面仍遮挡",
                    ),
                ],
                pick=1,
                reason="先检查正面",
                path=OTHER,
                change="移开前景板",
                test="解除前景板的遮挡",
                veto="侧向失去标记",
                gain=dict(kind="unblock", path=TARGET, blocker=OTHER),
            )
        if role == "E":
            return dict(
                ticket=ctx["ticket"],
                path=OTHER,
                decision="accept",
                deltaM=[0.04 if self.mode in ("keep", "overclaim") else 0.62, 0],
                reason="试移",
            )
        g = ctx["gain"]
        assert g["path"] == TARGET and g["view"] == "front"
        assert g["supported"] == (self.mode not in ("keep", "overclaim"))
        if guide == art.COMPARE:
            assert ctx["changedPx"]["front"] > 0
            return dict(
                choice="base" if self.mode == "keep" else "trial",
                evidenceView="front",
                checks={"front": "核对左缘", "side": "核对操作位置"},
                reason="按原来遮挡者复查",
                hardReview="两处均有投影",
                lossReview="未失去标记",
                gainReview="按遮挡实测",
                entryReview="原入口无投影",
                useReview="侧向仍见标记",
            )
        assert (
            role == "F"
            and "proposal" not in ctx
            and "opinion" not in ctx["views"]["front"]
        )
        if self.mode == "bare":
            return {"pass": True, "issues": []}
        return {
            "pass": self.mode != "veto",
            "issues": ["操作位存疑"] if self.mode == "veto" else [],
            "gainVerified": True,
            "gainReview": "标记正面无遮挡",
            "entryReview": "原入口不提供证明",
            "useReview": "仅证实侧面可见",
        }


def exercise(patch, mode):
    pieces = [panel(TARGET, 0, 2, 0.35), panel(OTHER, -0.115, 1, 0.075)]
    patch.setattr(sight, "partition", lambda *a, **kw: pieces)
    patch.setattr(
        sight,
        "inventory",
        lambda c: [dict(id=ROOM, groups=[dict(path=p) for p in (GROUP, OTHER)])],
    )
    patch.setattr(sight, "entry_cameras", lambda depth: ENTRIES)
    patch.setattr(
        art_observation.Survey,
        "menu",
        lambda *args: dict(ENTRIES, front=FRONT, side=SIDE),
    )
    patch.setattr(access, "shared_state", lambda *a: dict(neighbors={}, stationsM={}))
    patch.setattr(access, "movable", lambda *args: {OTHER: dict(locked=False)})
    patch.setattr(art.movement, "ranges", lambda *args, **kw: {})

    def move(flow, initial, study, path, reply):
        assert path == OTHER
        changed = [pieces[0], panel(OTHER, -0.115 + reply["deltaM"][0], 1, 0.075)]
        patch.setattr(sight, "partition", lambda *a, **kw: changed)
        return (initial[0], NS(id="trial"), [], {}), [OTHER]

    patch.setattr(art, "build", move)
    c = NS(
        index=NS(paths=[]),
        cells=[],
        p=dict(door=True),
        subdivision={"level1": [{}]},
        overrides={},
        arrival={},
        size=[4, 6, 3],
        sheltered=False,
        sky_ports={},
    )
    initial = (c, NS(id="original"), [], {})
    run = Scheduler(Display(mode), {"contentHash": "isolated"})
    task = run.delegate(None, TEXT, {"unit"}, "fixture")
    result = art.inspect(NS(run=run), task, TEXT, {}, initial)
    events = {r["stage"]: r for r in run.events if r["event"] == "art_review"}
    assert (result is initial) == (mode != "adopt"), run.events[-1]
    return events, run


@pytest.mark.parametrize("mode", ["adopt", "veto", "bare", "keep", "overclaim"])
def test_measured_occlusion_and_independent_veto(monkeypatch, mode):
    e, run = exercise(monkeypatch, mode)
    assert ("adopt" in e) == (mode == "adopt")
    assert ("verify" in e) == (mode in ("adopt", "bare", "veto"))
    assert "referral" not in e and sum(c["role"] == "E" for c in run.calls) == 1
    a, b = e["delta"]["gain"]["measurements"]
    assert a["blockedPx"] > 0
    assert (b["blockedPx"] == 0) == (mode not in ("keep", "overclaim"))


def test_missing_leaf_is_not_a_clipped_or_hidden_leaf(monkeypatch):
    patch = [
        panel(TARGET, 0, 2, 0.35),
        panel(OTHER, 0, 1, 0.2),
        panel(GROUP + "/side1", 4, 2, 0.1),
    ]
    monkeypatch.setattr(sight, "partition", lambda *a, **kw: patch)
    s = art_observation.Survey((), GROUP)
    loss = {
        "front": {p: [18, 0] for p in (TARGET, GROUP + "/side1", GROUP + "/removed1")}
    }
    gone = art_evidence.disappearances(loss, {"front": dict(cameraMdeg=FRONT)}, s)
    assert [r["cause"] for r in gone["front"].values()] == [
        "occluded",
        "outside",
        "missing",
    ]
    for bad in ({}, {"side": {TARGET: "操作位"}}, {"front": {TARGET: "仍可见"}}):
        with pytest.raises(Invalid):
            art_evidence.check_reviews(dict(lostReview=bad), gone)


def test_wrong_loss_cause_or_missing_effect_is_not_a_review():
    gone = {"side": {TARGET: dict(beforePx=11, projectedAfterPx=0, cause="outside")}}

    def verify(cause, effect):
        art_evidence.check_reviews(
            dict(lostReview={"side": {TARGET: dict(cause=cause, effect=effect)}}), gone
        )

    verify("outside", "近处看不到该部位，仍需保留另一机位。")
    with pytest.raises(Invalid):
        verify("missing", "已删除。")
    with pytest.raises(Invalid):
        verify("outside", " ")


def test_recovering_a_clipped_leaf_is_not_just_pixel_growth(monkeypatch):
    def measure(x):
        pieces = [panel(TARGET, x, 2, 0.35)]
        monkeypatch.setattr(sight, "partition", lambda *args, **kw: pieces)
        sample = art_observation.Survey((), GROUP, [TARGET])
        _, pix, report = sample.project(FRONT)
        shot = NS(
            report=dict(report, cameraMdeg=FRONT),
            leaves={TARGET: report["subjectPx"]},
            pixels=pix,
        )
        return sample, {"front": shot}

    proposal = dict(
        pick=1, options=[dict(lead=GROUP)], gain=dict(kind="inFrame", path=TARGET)
    )
    a, before = measure(1.6)
    for x, supported in [(1.5, False), (0, True)]:
        b, after = measure(x)
        g = art_evidence.objective(proposal, "front", before, after, (a, b), TARGET)
        assert g["supported"] == supported
        assert not art_evidence.objective(
            proposal, "front", before, after, (a, b), OTHER
        )["supported"]


def test_missing_focus_cannot_prove_a_gain_by_falling_out_of_view():
    proposal = dict(
        pick=1, options=[dict(lead=GROUP)], gain=dict(kind="inFrame", path=TARGET)
    )
    a = NS(focus=GROUP, parts=(), leaves={1: TARGET})
    b = NS(focus=GROUP, parts=(), leaves={1: GROUP + "/another1"})
    result = art_evidence.objective(proposal, "front", {}, {}, (a, b))
    assert not result["supported"] and "缺少原焦点" in result["reason"]


@pytest.mark.parametrize(
    "mode,first,hit,expected",
    [
        ("projection", "标记", TARGET, False),
        ("image", "前景板", TARGET, False),
        ("image", "标记", GROUP + "/another1", False),
        ("image", "标记", TARGET, True),
    ],
)
def test_first_read_needs_image_description_and_exact_hit(mode, first, hit, expected):
    def report(path, description):
        opinion = dict(mode=mode, reply=dict(first=description), hitPath=path)
        return {"front": NS(report=dict(opinion=opinion))}

    sample = NS(focus=GROUP, parts=(TARGET,), leaves={1: TARGET})
    proposal = dict(
        pick=1, options=[dict(lead=GROUP)], gain=dict(kind="firstRead", path=TARGET)
    )
    result = art_evidence.objective(
        proposal, "front", report(OTHER, "前景板"), report(hit, first), (sample, sample)
    )
    assert result["supported"] is expected
