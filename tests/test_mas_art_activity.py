"""ArtReview-4. Simulated roles, WIR-C2 building ENU m, opaque px."""

from types import SimpleNamespace

import pytest

from tests import test_mas_art_review as original
from tests.test_mas_art_review import GROUP, ROOM, Replay, play
from wb import activity, art_activity, art_review
from wb.common import Invalid

TOP = GROUP + "/top1"
OTHER = "level1/room1/meeting1"
ELSEWHERE = OTHER + "/top1"
CORE = GROUP + "/item1"
actual_build = original.scene


class ActivityReplay(Replay):
    def request(self, role, action, guide, ctx, receipt, **kwargs):
        if guide == art_review.SELECT:
            return dict(
                super().request(role, action, guide, ctx, receipt, **kwargs),
                room=ROOM,
                scope="activity",
                action="围桌讨论",
                subject="讨论时共同看的桌面",
                secondary="level1/room1/desk1",
            )
        if guide.startswith(art_review.BIND):
            assert TOP in ctx["leaves"] and ctx["kinds"]
            return dict(parts=[TOP], primary=TOP, surface=TOP, reason="共同使用桌面")
        if guide.startswith(art_review.VIEWS):
            assert GROUP in ctx["useViews"]
            guide = art_review.VIEWS
        if guide.startswith(art_review.DESIGN):
            assert ctx["before"][GROUP]["surfacePx"] > 0
            guide = art_review.DESIGN
        if role == "E":
            assert ctx["activity"]["surfacePaths"] == [TOP]
        if role == "F":
            assert ctx["activity"]["path"] == ctx["activityAfter"]["path"] == GROUP
            assert ctx["activityAfter"]["surfacePaths"] == [TOP]
            assert (
                ctx["activityAfter"]["surfaceBoxesM"]
                != ctx["activity"]["surfaceBoxesM"]
            )
        return super().request(role, action, guide, ctx, receipt, **kwargs)


class RoomActivityReplay(ActivityReplay):
    def request(self, role, action, guide, ctx, receipt, **kwargs):
        if guide == art_review.SELECT:
            return dict(
                super().request(role, action, guide, ctx, receipt, **kwargs), focus=ROOM
            )
        if guide == art_review.REFOCUS:
            return dict(
                focus=GROUP,
                excerpt="看清桌面",
                witness="top1",
                basis="共同观看同一块桌面",
                remaining="讨论空间的其他用途仍需复核",
            )
        if role == "E":
            assert ctx["goal"]["check"]["originalFocus"] == ROOM
            assert ctx["goal"]["action"] == "围桌讨论"
        if role == "F":
            assert ctx["localCheck"] == dict(excerpt="看清桌面", witness=TOP)
        return super().request(role, action, guide, ctx, receipt, **kwargs)


@pytest.mark.parametrize("replay", [ActivityReplay, RoomActivityReplay])
def test_activity_keeps_exact_surface_identity_across_real_build(actual_build, replay):
    initial, builder = actual_build
    result, run = play(initial, builder, replay())
    events = {e["stage"]: e for e in run.events if e["event"] == "art_review"}
    assert "adopt" in events, run.events[-1]
    assert events["activity_after"]["observedHash"] == result[1].id != initial[1].id
    assert events["activity"]["activity"]["surfacePaths"] == [TOP]
    if replay is RoomActivityReplay:
        assert events["refocused"]["goal"]["focus"] == GROUP
        assert events["receipt"]["reply"]["ticket"] == events["adopt"]["ticket"]


def sample(monkeypatch):
    # Same group name and number, larger room comes first.
    rooms = [
        dict(
            id=path.rpartition("/")[0],
            boundsM=[0, 0, n, n],
            opening="open",
            groups=[dict(path=path)],
        )
        for path, n in [(OTHER, 12), (GROUP, 4)]
    ]
    catalog = {
        GROUP: dict(
            room=ROOM,
            kinds={
                "top": [dict(path=TOP, boxM=[1, 1, 0.5, 2, 2, 1])],
                "item": [dict(path=CORE, boxM=[1, 1, 1, 1.2, 1.2, 1.1])],
            },
        )
    }

    def physical(c, asset, selected):
        assert selected == [rooms[1]]
        return catalog

    monkeypatch.setattr(activity, "physical", physical)
    plan = dict(
        room=ROOM,
        focus=GROUP,
        secondary=OTHER,
        quote="使用",
        action="取物",
        assumption="从入口可见",
    )
    return rooms, plan


@pytest.mark.parametrize("wrong", ["room", "focus", "secondary", "primary", "surface"])
def test_no_substitution_by_an_identically_named_group(monkeypatch, wrong):
    rooms, plan = sample(monkeypatch)
    reply = dict(primary=CORE, surface=TOP)
    if wrong in reply:
        reply[wrong] = ELSEWHERE
    else:
        plan[wrong] = dict(room=rooms[0]["id"], focus=OTHER, secondary=GROUP)[wrong]
    with pytest.raises(Invalid):
        room, catalog = art_activity.prepare((None, None), rooms, plan)
        art_activity.bind(room, catalog, GROUP, [CORE], reply)


def test_surface_and_larger_secondary_are_not_the_first_read_of_the_core(monkeypatch):
    rooms, plan = sample(monkeypatch)
    room, catalog = art_activity.prepare((None, None), rooms, plan)
    binding = art_activity.bind(
        room, catalog, GROUP, [CORE], dict(primary=CORE, surface=TOP)
    )
    report = dict(
        visiblePx={OTHER: 500, GROUP: 93},
        opinion=dict(hitPath=TOP),
        firstOnSubject=True,
    )
    art_activity.annotate(
        SimpleNamespace(report=report, leaves={TOP: 90, CORE: 3}), binding, OTHER
    )
    assert report["primaryPx"] == 3 and report["surfacePx"] == 90
    assert report["secondaryGroupPx"] == 500 and not report["firstOnSubject"]
    assert art_activity.facts(binding)["room"] == ROOM


@pytest.mark.parametrize("case", ["valid", "foreign", "clear", "unobserved", "owner"])
def test_entry_conflict_preserves_original_evidence_and_use_station(monkeypatch, case):
    rooms, plan = sample(monkeypatch)
    room, catalog = art_activity.prepare((None, None), rooms, plan)
    binding = art_activity.bind(
        room, catalog, GROUP, [CORE], dict(primary=CORE, surface=TOP)
    )
    pose = ([0, 0, 1.76], [1, 1, 1], 90)
    entry = ([0, -2, 1.65], [1, 1, 1], 86)
    use = art_activity.stations(
        ROOM,
        [GROUP, OTHER, "toward:" + OTHER, "toward:" + GROUP],
        dict(stationsM={GROUP: [0, 0], OTHER: [2, 2]}),
    )
    assert use == [GROUP, "toward:" + GROUP]
    blocked = dict(
        projectedPx=7,
        subjectPx=0,
        blockersPx={"door": 7},
        limitation="occluded",
        imageHash="entry",
    )
    seen = dict(
        primaryPx=3,
        surfacePx=90,
        limitation=None,
        imageHash="original",
        cameraMdeg=pose,
    )
    context = dict(
        goal=plan,
        useViews=use,
        before={GROUP: seen, OTHER: seen},
        entryBefore={"threshold": blocked},
        activity=art_activity.facts(binding),
    )
    reply = dict(
        owner="layout",
        entry="threshold",
        useView=GROUP,
        reason="近处可见，入口未见",
        test="从两处原眼点复核同一件",
        preserve="不遮挡取用面",
        question="能否另试入口与取用面之间的布局？",
    )
    if case == "valid":
        issue = art_activity.conflict(
            reply, context, {"threshold": dict(subjectPx=120)}, {"threshold": entry}
        )
        assert issue["entrySubject"]["blockersPx"] == {"door": 7}
        assert issue["entryCarrier"]["subjectPx"] == 120
        assert issue["useImageHash"] == "original" and issue["activity"][
            "surfacePaths"
        ] == [TOP]
        return
    if case == "clear":
        blocked.update(limitation=None, subjectPx=7, blockersPx={})
    elif case == "foreign":
        reply["useView"] = OTHER
    elif case == "unobserved":
        reply["useView"] = "toward:" + GROUP
    else:
        reply["owner"] = "unknown"
    with pytest.raises(Invalid):
        art_activity.conflict(reply, context, {"threshold": {}}, {"threshold": entry})
