"""LightingTrial-1. Synthetic E replies, isolated ENU metres, camera HFOV degrees."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from wb import architecture, components, geometry, interiors
from wb import lighting_material as mat
from wb import lighting_surface as probe
from wb import lighting_trials as trials
from wb.common import Invalid, canonical, digest
from wb.parametric.kit import World
from wb.project import Project
from wb.tasks import Scheduler

GROUP = "level1/room1/reading1"
TOP, LEG = GROUP + "/top1", GROUP + "/leg1"
VIEW = dict(eyeM=[0, -3, 1.6], aimM=[0, 0, 1], hfovDeg=65)
SURVEY = dict(quotes=["阅读"], reason="看桌面与支腿的交界", groups=[GROUP], camera=VIEW)
LIGHT = dict(path=TOP, color="light_oak", reason="区分桌面")
DARK = dict(path=LEG, color="dark_walnut", reason="尝试压低邻面")
PLAN = dict(focus=TOP, reference=LEG, diagnosis="读数接近", plans=[LIGHT])


def recipe():
    size = [10, 9, 4.2]
    plan = dict(
        levels=1,
        bays=3,
        sides=3,
        door=True,
        windows=True,
        wall="ivory",
        accent="teal",
        floor="oak",
        roofColor="slate",
        trim="none",
        roof="flat",
        stairs="east",
        rooms=["hall"],
    )
    spec = dict(
        level=1,
        north=[["阅读", 1, "oak", "paired", ["reading"], [1], "door"]],
        south=[],
    )
    rooms = interiors.divide(
        1,
        "首层",
        spec,
        interiors.space(size, "east", 1),
        dict(technology="modern", spaces=[]),
    )
    return dict(
        version=architecture.VERSION,
        sizeM=size,
        plan=plan,
        subdivision={"level1": rooms},
    )


def test_masks_exclude_occlusion_and_silhouette():
    mesh = dict(
        positions=[-1, 0, 0, 1, 0, 0, 0, 0, 2, -1, 1, 0, 1, 1, 0, 0, 1, 2],
        indices=[0, 1, 2, 3, 4, 5],
        components=dict(spans={TOP: [0, 3], LEG: [3, 3]}),
    )
    regions = probe.masks(mesh, [TOP, LEG], dict(VIEW, eyeM=[0, -3, 1]))
    assert regions[TOP][0].sum() > 100
    assert not regions[LEG][0].any()
    assert not probe.masks(mesh, [LEG], dict(VIEW, eyeM=[0, -3, 1]))[LEG][0].any()


def test_luma_is_display_referred_and_tiny_samples_are_unknown():
    image = np.zeros((3, 8, 3), np.uint8)
    image[:, 4:] = 255
    all_px = np.ones((3, 8), bool)
    data = probe.measure(image, dict(full=(all_px, ~all_px), tiny=(~all_px, all_px)))
    assert data["full"] == dict(
        px=24,
        y10_50_90=[0, 127.5, 255],
        darkPx=12,
        brightPx=12,
        medianRGB=[127.5] * 3,
        surroundPx=0,
    )
    with pytest.raises(Invalid):
        trials.compare(data, "tiny", "full")


def test_lamp_change_can_leave_work_surface_and_surround_unchanged():
    base = np.full((20, 20, 3), 40, np.uint8)
    core = np.zeros((20, 20), bool)
    core[:5, :5] = True
    base[core] = 32
    ring = probe.surround(core)
    assert not ring[:5, 5].any()
    assert ring[0, 6] and ring[0, 8] and not ring[0, 9] and not ring[-1].any()
    lit = base.copy()
    lit[-3:] = 230
    region = (core, ring)
    assert probe.measure(lit, {"target": region})["target"]["surroundGap"] == -8
    change = probe.delta(base, lit, region)
    assert change["frame"]["over5Px"] == 60
    assert change["focus"]["meanAbs"] == change["surround"]["meanAbs"] == 0


def test_tone_and_lamp_choices_preserve_named_materials():
    assert mat.options(["level1", "opal", "opal"], "") == ["work_light"]
    assert not mat.options(["level1", "opal", "opal"], "乳白灯罩")
    assert not mat.options(["level1", "top", "opal"], "")
    assert not mat.options(["level1", "top", "light_walnut"], "黑胡桃木")
    assert not mat.options(["level1", "top", "ebony"], "黑檀木")
    assert mat.options(["level1", "top", "light_oak"], "") == ["oak", "dark_oak"]


def test_signed_zero_survives_wir_but_changed_normal_is_rejected():
    mesh = dict(
        positions=[0, 0, 1],
        normals=[0.0, 0, 1],
        indices=[0],
        components=dict(spans={TOP: [0, 1]}),
    )
    before = mat.geometry(mesh)
    mesh["normals"][0] = -0.0
    assert before == mat.geometry(mesh)
    mesh["normals"][0] = 1e-10
    assert before != mat.geometry(mesh)


def _quad():
    mesh = dict(
        positions=[0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0],
        normals=[0, 0, 1] * 4,
        indices=[0, 1, 2, 0, 2, 3],
        components=dict(spans={TOP: [0, 6]}),
    )
    return SimpleNamespace(mesh=mesh, id=digest(canonical(mesh)))


@pytest.mark.parametrize(
    "kind,indices",
    [
        ("order", [0, 2, 3, 0, 1, 2]),
        ("order", [1, 2, 0, 2, 3, 0]),
        ("triangles", [0, 2, 1, 0, 2, 3]),
        ("triangles", [0, 1, 3, 1, 2, 3]),
        ("normals", None),
        ("vertices", None),
        ("count", None),
        ("membership", None),
    ],
)
def test_geometry_diagnosis_never_overrides_a_strict_rejection(kind, indices):
    left, right = _quad(), _quad()
    right.mesh["normals"][0] = -0.0
    assert mat.check_geometry(left, right) == mat.geometry(left.mesh)
    if indices:
        right.mesh["indices"] = indices
    elif kind == "normals":
        right.mesh["normals"][0] = 1e-10
    elif kind == "vertices":
        right.mesh["positions"][0] = 1e-10
    elif kind == "count":
        right.mesh["components"]["spans"][TOP] = [0, 3]
    else:
        right.mesh["components"]["spans"] = {LEG: [0, 6]}
    right.id = digest(canonical(right.mesh))
    with pytest.raises(mat.GeometryMismatch) as error:
        mat.check_geometry(left, right)
    witness = error.value.details
    assert witness["kind"] == kind
    assert witness["sourceAsset"] == left.id and witness["trialAsset"] == right.id
    assert witness["changedLeaves"] == (2 if kind == "membership" else 1)
    assert canonical(witness)


@pytest.fixture
def replay(monkeypatch):
    original = (
        recipe(),
        (SimpleNamespace(id=digest(canonical({})), mesh={}), ["oak", "walnut"]),
    )
    c = components.restore(original[0])
    monkeypatch.setattr(mat, "inspect", lambda result: c)
    changes = []

    def build(result, path, color, *args):
        assert result is original
        changes.append((path, color))
        return result[0], (SimpleNamespace(id=color), [color])

    monkeypatch.setattr(mat, "rebuild", build)
    monkeypatch.setattr(
        probe,
        "masks",
        lambda mesh, paths, camera: {
            k: (np.full((4, 4), k in (TOP, LEG), bool), np.zeros((4, 4), bool))
            for k in paths
        },
    )

    def render(builder, pair, camera, run):
        assert camera == VIEW
        level = {"light_oak": 120, "dark_walnut": 35}.get(pair[0].id, 60)
        return dict(view=camera, ev=1.5), b"mock", np.full((4, 4, 3), level, np.uint8)

    monkeypatch.setattr(probe, "render", render)

    def exercise(replies, text="阅读", **kwargs):
        answers = iter(replies)
        calls = []

        def request(role, action, guide, context, receipt):
            assert (role, action) == ("E", "propose")
            calls.append(deepcopy(context))
            reply = next(answers)
            if callable(reply):
                return reply(original)
            return reply

        run = Scheduler(SimpleNamespace(ready=True, request=request), {})
        task = run.delegate(None, "局部设计", ["owner"], "test")
        value = trials.review(run, task, "owner", text, original, None, **kwargs)
        return (
            ("source" if value is original else value[1][0].id),
            changes,
            calls,
            run.events[-1],
        )

    return exercise


def test_agent_revises_from_original_and_selects_among_measured_trials(replay):
    result, changes, calls, event = replay(
        [SURVEY, PLAN, dict(revise=DARK), dict(select="trial2", reason="回放决策")]
    )
    assert changes == [(TOP, "light_oak"), (LEG, "dark_walnut")]
    assert result == "dark_walnut" and event["selected"] == "trial2"
    assert calls[2]["canRevise"] and not calls[3]["canRevise"]
    assert set(calls[3]["trials"]) == {"base", "trial1", "trial2"}
    assert calls[1]["surfaces"][TOP]["measured"]["px"] == 16
    assert calls[3]["trials"]["trial2"]["delta"]["focus"]["meanDelta"] == -25


def test_rejected_geometry_is_reported_once_without_retry_or_trial_frame(
    replay, monkeypatch
):
    attempts = []

    def reject(*args):
        attempts.append(args[1])
        left, right = _quad(), _quad()
        right.mesh["normals"][0] = 1e-10
        right.id = digest(canonical(right.mesh))
        mat.check_geometry(left, right)

    monkeypatch.setattr(mat, "rebuild", reject)
    value, _, calls, event = replay([SURVEY, PLAN])
    assert attempts == [TOP] and len(calls) == 2
    assert value == "source" and event["selected"] == "base"
    details = event["geometryMismatch"]
    assert details["kind"] == "normals" and details["firstCorner"] == 0
    assert details["xyzMNormal"][1][3] == 1e-10 and details["firstLeaf"] == TOP


@pytest.mark.parametrize(
    "errors",
    [dict(quotes=[]), dict(groups=[GROUP] * 4), dict(groups=[GROUP] * 4, quotes=[])],
)
def test_survey_correction_uses_the_same_scope_before_measurement(replay, errors):
    bad = dict(SURVEY, **errors)
    result, changes, calls, event = replay(
        [bad, SURVEY, PLAN, dict(select="trial1", reason="对照使用面")]
    )
    initial, retry, plan, compare = calls
    assert "correction" not in initial
    assert retry["correction"]["previous"] == bad
    issues = retry["correction"]["issues"]
    assert set(issues) == set(errors)
    if "quotes" in errors:
        assert "intent" in issues["quotes"] and "连续原文" in issues["quotes"]
    if "groups" in errors:
        assert all(s in issues["groups"] for s in ("4", "1 至 3", "watch"))
    for key in ("intent", "rooms", "source", "locked", "sizeM", "floorHeightM"):
        assert initial[key] == retry[key]
    assert plan["survey"] == SURVEY and plan["coverage"] == compare["coverage"]
    assert plan["coverage"]["visibleLeaves"] == {GROUP: 2}
    assert changes == [(TOP, "light_oak")]
    assert result == "light_oak" and event["selected"] == "trial1"


@pytest.mark.parametrize(
    "second,expected",
    [
        (dict(keep="没有明确的重点"), "没有明确的重点"),
        (dict(SURVEY, quotes=[], groups=[GROUP] * 4), "连续原文"),
        (dict(SURVEY, quotes=["拼造"]), "与 intent 不符"),
        (dict(SURVEY, watch=["level1/room2/reading1"]), "同室"),
        (dict(SURVEY, camera=dict(VIEW, exposureEV=4)), "字段不匹配"),
    ],
)
def test_survey_retry_cannot_loop_or_bypass_guards(
    replay, monkeypatch, second, expected
):
    monkeypatch.setattr(probe, "render", lambda *a: pytest.fail("未通过调查"))
    value, changes, calls, event = replay([dict(SURVEY, quotes=[]), second])
    assert len(calls) == 2 and value == "source" and not changes
    assert expected in event["reason"]
    if second.get("quotes") == []:
        assert "4 个观察组" in event["reason"]


def test_explicit_abstention_does_not_trigger_retry(replay):
    value, changes, calls, event = replay([dict(keep="不需要试验")])
    assert len(calls) == 1 and value == "source" and not changes
    assert event["reason"] == "不需要试验"


@pytest.mark.parametrize("stop", [True, False])
def test_cross_room_retry_returns_untrimmed_options_and_quota(
    replay, monkeypatch, stop
):
    inventory = trials.inventory
    other = "level1/entry"
    extra = other + "/reading1"
    ref = other + "/bench1"
    window = "structure/facade/south/level1/window1"

    def rooms(c):
        result = inventory(c)
        result["level1/room1"]["windows"] = [window]
        result[other] = dict(name="入口", groups={extra: [], ref: []}, windows=[])
        return result

    monkeypatch.setattr(trials, "inventory", rooms)
    bad = dict(SURVEY, groups=[GROUP, extra], watch=[window, ref])
    retry = [dict(keep="不推断另一间房")] if stop else [SURVEY, dict(keep="仅核对此室")]
    value, changes, calls, event = replay([bad, *retry])
    assert event["selected"] == "base" and value == "source" and not changes
    assert len(calls) == (2 if stop else 3)
    correction = calls[1]["correction"]
    assert correction["previous"] == bad and set(correction["issues"]) == {"room"}
    assert correction["quota"] == dict(
        rooms=1, minGroups=1, maxGroups=3, maxWatch=2, maxLeaves=96
    )
    assert correction["requested"] == dict(groups=2, watch=2)
    first = correction["byRoom"]["level1/room1"]
    assert first["requestedGroups"] == [GROUP] and first["requestedWatch"] == [window]
    assert first["groupLeaves"][GROUP] > 0
    assert correction["byRoom"][other]["requestedGroups"] == [extra]
    assert correction["byRoom"][other]["requestedWatch"] == [ref]
    if not stop:
        assert calls[2]["survey"] == SURVEY


def test_retry_detects_watch_only_conflict_and_overflow():
    rooms = {
        "level1/room1": dict(groups={GROUP: []}, windows=["w1", "w2"]),
        "level1/entry": dict(groups={}, windows=["w3"]),
    }
    assert set(trials.survey_issues(dict(SURVEY, watch=["w3"]), "阅读", rooms)) == {
        "room"
    }
    assert set(
        trials.survey_issues(dict(SURVEY, watch=["w1", "w2", "w3"]), "阅读", rooms)
    ) == {"watch", "room"}


def test_retry_can_leave_a_larger_room_with_similar_groups(monkeypatch, replay):
    inventory = trials.inventory
    other = "level1/room2"
    groups = {f"{other}/reading{i}": [0, 0, 1] for i in range(1, 5)}

    def rooms(c):
        return {
            other: dict(name="借阅", boundsM=[-5, -4, 5, 4], groups=groups, windows=[]),
            **inventory(c),
        }

    monkeypatch.setattr(trials, "inventory", rooms)
    bad = dict(SURVEY, groups=list(groups), quotes=[])
    value, changes, calls, event = replay(
        [bad, SURVEY, dict(keep="台面可见，观察到此为止")]
    )
    assert len(calls) == 3 and not changes and value == "source"
    assert calls[1]["correction"]["previous"] == bad
    assert calls[2]["coverage"] == dict(
        room="level1/room1",
        name="阅读",
        visibleLeaves={GROUP: 2},
        outsideSelection={other: "借阅"},
    )
    assert event["selected"] == "base"


def test_no_measured_change_cannot_be_accepted(monkeypatch, replay):
    monkeypatch.setattr(
        probe, "render", lambda *args: ({}, b"mock", np.ones((4, 4, 3), np.uint8))
    )
    result, _, _, event = replay([SURVEY, PLAN, dict(select="trial1", reason="无依据")])
    assert result == "source" and "均未变化" in event["reason"]


def test_agent_may_keep_original_after_two_alternatives(replay):
    result, changes, _, event = replay(
        [
            SURVEY,
            dict(PLAN, plans=[LIGHT, DARK]),
            dict(select="base", reason="无实测收益"),
        ]
    )
    assert len(changes) == 2 and result == "source" and event["selected"] == "base"


@pytest.mark.parametrize("refer", [False, True])
def test_empty_plan_distinguishes_locked_paths_and_unverified_objects(replay, refer):
    reply = dict(PLAN, plans=[], diagnosis="两面读数接近，目标物可能在台上，待核")
    if refer:
        reply["referral"] = dict(
            to="content", question="请核对目标实物与承载叶的直接接触"
        )
    result, changes, calls, event = replay([SURVEY, reply], locked=[GROUP])
    assert result == "source" and not changes and len(calls) == 2
    assert calls[1]["surfaces"][TOP]["restrictions"] == dict(lockedPaths=[GROUP])
    assert event["selected"] == "base" and event["outcome"] == "no_trial"
    assert event["agentHypothesis"] == reply["diagnosis"]
    assert event["settings"]["ev"] == 1.5 and event["rgbHash"]
    ev = event["evidence"]
    assert ev["objectPresence"] == "unverified" and ev["focusReading"]["px"] == 16
    assert ev["writableInGroup"] == [] and ev["writableElsewhere"] == 0
    assert ev["restrictions"][TOP] == dict(lockedPaths=[GROUP])
    if refer:
        assert event["referral"] == dict(status="requested", **reply["referral"])
    else:
        assert "referral" not in event


def test_empty_plan_may_decline_an_available_alternative(replay):
    result, changes, calls, event = replay(
        [SURVEY, dict(PLAN, plans=[])], text="阅读桌用橡木"
    )
    assert result == "source" and not changes and len(calls) == 2
    assert calls[1]["surfaces"][TOP]["restrictions"] == dict(finishMention="橡木")
    assert event["evidence"]["writableInGroup"] == [LEG]
    assert "referral" not in event and event["outcome"] == "no_trial"


def test_restrictions_keep_independent_authority_and_material_reasons():
    c = components.restore(recipe())
    row = mat.catalog(c, [GROUP], "橡木", [GROUP])[TOP]
    assert row["choices"] == []
    assert row["restrictions"] == dict(finishMention="橡木", lockedPaths=[GROUP])
    assert mat._choices(["level1", "item", "paper"], "观察") == (
        [],
        dict(noToneFamily="paper"),
    )
    assert mat._choices(["level1", "shade", "opal"], "照明") == (
        [],
        dict(lightMention="照明"),
    )


@pytest.mark.parametrize(
    "extra",
    [
        dict(focus="missing"),
        dict(reference=TOP),
        dict(diagnosis=" "),
        dict(plans=None),
        dict(referral=dict(to="other", question="核对")),
        dict(referral=dict(to="content", question=" ")),
        dict(referral=dict(to="owner", question="核对", approved=True)),
        dict(plans=[LIGHT], referral=dict(to="content", question="核对")),
    ],
)
def test_abstention_cannot_bypass_validation_or_grant_a_write(replay, extra):
    plan = dict(PLAN, plans=[])
    plan.update(extra)
    result, changes, _, event = replay([SURVEY, plan])
    assert result == "source" and not changes
    assert "referral" not in event and "outcome" not in event


def test_stale_plan_cannot_generate_referral(replay):
    def stale(source):
        source[1][1].append("oak")
        return dict(PLAN, plans=[], referral=dict(to="content", question="核对"))

    result, changes, _, event = replay([SURVEY, stale])
    assert result == "source" and not changes and "referral" not in event
    assert "已变化" in event["reason"]


@pytest.mark.parametrize(
    "survey,plan,kwargs",
    [
        (SURVEY, PLAN, dict(text="阅读桌使用橡木")),
        (SURVEY, PLAN, dict(locked=[TOP])),
        (SURVEY, PLAN, dict(locked=[GROUP])),
        (SURVEY, PLAN, dict(text="阅读桌保持原样")),
        (dict(SURVEY, quotes=["伪造"]), PLAN, {}),
        (dict(SURVEY, camera=dict(VIEW, exposureEV=3)), PLAN, {}),
        (SURVEY, dict(PLAN, plans=[dict(LIGHT, path=GROUP + "/seat1")]), {}),
        (SURVEY, dict(PLAN, plans=[dict(LIGHT, color="work_light")]), {}),
        (SURVEY, dict(PLAN, plans=[dict(LIGHT, path="structure/roof")]), {}),
        (SURVEY, dict(PLAN, plans=[dict(LIGHT, color="light_walnut")]), {}),
        (SURVEY, dict(PLAN, focus=LEG), {}),
    ],
)
def test_veto_without_writing(replay, survey, plan, kwargs):
    result, changes, _, event = replay([survey, plan], **kwargs)
    assert result == "source" and not changes and event["selected"] == "base"


def test_stale_decision_and_unmeasured_winner_are_invalid(replay):
    def stale(source):
        source[1][1].append("oak")
        return dict(select="trial1", reason="过期")

    assert replay([SURVEY, PLAN, stale])[0] == "source"
    assert replay([SURVEY, PLAN, dict(select="trial8", reason="不存在")])[0] == "source"


def test_changed_exposure_rejects_candidate(monkeypatch, replay):
    render = probe.render

    def changed(builder, pair, camera, run):
        settings, image, rgb = render(builder, pair, camera, run)
        if pair[0].id == "light_oak":
            settings["ev"] = 2
        return settings, image, rgb

    monkeypatch.setattr(probe, "render", changed)
    result, _, _, event = replay([SURVEY, PLAN])
    assert result == "source" and "不一致" in event["reason"]


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_real_single_leaf_rebuild_and_wir_reopen(tmp_path):
    builder = geometry.BlenderBuilder(geometry.detect())
    r = recipe()
    before = components.restore(r)
    asset, slots, r["evidence"] = architecture.realize(before, builder, lambda: True)
    original = r, (components.attach(before, asset), slots)
    stamp = digest(canonical(r))
    mat.inspect(original)
    updated, pair = mat.rebuild(original, TOP, "light_oak", builder, lambda: True)
    assert stamp == digest(canonical(r))
    world = World("test", [12, 11, 5], "static")
    world.define("room", None)
    world.ready["room"] = pair
    world.put("room", [6, 5.5, 0], "world")
    value = world.scene()
    value.data["objects"][-1]["geometry"]["architecture"] = updated
    project = Project(tmp_path / "WIR", True)
    project.accept(project.offer(project.base, value), project.base)
    _, saved = Project(tmp_path / "WIR").formal()
    obj = saved.data["objects"][-1]
    after = components.restore(obj["geometry"]["architecture"])
    assert components.difference(before, after) == [TOP]
    assert "light_oak" in obj["materialSlots"]
    mesh = saved.assets[obj["assetRef"]].mesh
    assert components.binding(after, mesh) == mesh["components"]
    assert mat.geometry(mesh) == mat.geometry(original[1][0].mesh)
