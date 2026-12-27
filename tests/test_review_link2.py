"""ReviewLink-2. Fail closed on changed assets, unresolved reviews and stale grants."""

from types import SimpleNamespace as NS

import pytest

from tests.test_review_link import owner
from wb import components, design_review, floor_review, handoff, lighting_recheck, sight
from wb.common import Invalid


@pytest.mark.parametrize("axis", [0, 1])
def test_content_bridge_uses_actual_site_limit_and_passes_both_roots(axis):
    from tests import test_mas_geometry_external as ext
    from wb import content_trials, portable

    site = dict(centerM=[0, 0, 1], limitM=ext.LIMIT)
    request = dict(mounts=ext.rows(axis), reason="测量两处接触")
    model = content_trials.assemble(request, site, "south", ext.POINT, ext.BOX, {})
    assert model["version"] == portable.BRIDGED
    assert model == ext.pack(request["mounts"], "south")
    assert model["supportBridge"] == [3, 1, 2]
    with pytest.raises(Invalid):
        content_trials.assemble(
            request,
            dict(site, limitM=[0.05, 0.05, 0.2]),
            "south",
            ext.POINT,
            ext.BOX,
            {},
        )


@pytest.mark.parametrize(
    "case",
    [
        "accepted",
        "uncertain",
        "moved",
        "route",
        "blank",
        "error",
        "deny",
        "missing",
        "duplicate",
        "foreign",
    ],
)
def test_light_must_pass_fresh_floor_inspection_or_original_is_rechecked(
    monkeypatch, case
):
    run, task = owner()
    base = object(), NS(id="raw")
    trial = NS(subdivision=dict(level1=[dict(id="r1"), dict(id="r2")])), NS(id="trial")
    record = dict(
        task=task.id,
        owner="item",
        sourceRaw="raw",
        sourceAsset="bound",
        trialRaw="trial",
        trialAsset="lit",
        status="pending_floor_review",
    )
    calls = []

    def offer(*args, locked):
        assert locked == ["approved", "surface"]
        return trial, record

    monkeypatch.setattr(lighting_recheck, "before_floor", offer)
    monkeypatch.setattr(components, "attach", lambda c, a: NS(id="lit"))

    def inspect(built):
        calls.append(built[1].id)
        if built is base:
            return built, {"original": True}
        if case == "deny":
            raise Invalid("鉴权失败")
        if case == "error":
            raise Invalid("测量失败")
        if case == "blank":
            return built, None
        return (base if case == "moved" else built), dict(
            assessment=dict(
                decision="uncertain" if case == "uncertain" else "keep",
                checks=[
                    dict(id=i, status="supported")
                    for i in {
                        "missing": [],
                        "duplicate": ["r1", "r1"],
                        "foreign": ["r1", "r3"],
                    }.get(case, ["r1", "r2"])
                ],
            ),
            access=dict(routeVerified=case != "route"),
        )

    def review():
        return design_review.floor(
            NS(run=run, builder=None),
            task,
            "item",
            "原话",
            {},
            base,
            inspect,
            enabled=True,
            locked={"surface", "approved"},
        )

    if case == "deny":
        with pytest.raises(Invalid, match="鉴权"):
            review()
        assert calls == ["trial"]
        return
    retained, note, receipt = review()
    if case == "accepted":
        assert retained is trial and receipt is record and calls == ["trial"]
    else:
        assert retained is base and note == {"original": True} and receipt is None
        assert calls == ["trial", "raw"]
        assert run.events[-1]["event"] == "lighting_rollback"
    assert not any(e["event"] == "floor_evidence" for e in run.events)


@pytest.mark.parametrize("prior", ["keep", "uncertain"])
def test_conflicting_anonymous_reading_preserves_objection_and_local_gap(
    monkeypatch, prior
):
    run, task = owner()
    rooms = [dict(id="level1/room1", name="甲"), dict(id="level1/room2", name="乙")]
    built = (
        NS(
            room_parts={r["id"]: [i] for i, r in enumerate(rooms)},
            cells=[(0, "leg"), (1, "leg")],
            subdivision=dict(level1=rooms),
            index=NS(paths=[r["id"] + "/unit/leg" for r in rooms]),
        ),
        NS(id="raw"),
    )
    ctx = dict(rooms=rooms, intent="原话")
    local = dict(
        query=dict(quote="原话", target=rooms[0]["id"]),
        assessment=dict(decision=prior, reason="原意见"),
    )
    monkeypatch.setattr(sight, "inventory", lambda _: rooms)
    monkeypatch.setattr(
        handoff, "review", lambda *_: pytest.fail("unexpected exchange")
    )
    calls = []

    def blind(*args, retry):
        calls.append(args[-1])
        return dict(
            uses=[
                dict(id=rooms[0]["id"], observed="立柱"),
                dict(id=rooms[1]["id"], observed="缺口", status="conflict"),
            ]
        )

    run.ask = blind
    retained, note = floor_review.after_targeted(
        NS(run=run), task, "item", ctx, {}, built, local
    )
    assert retained is built and len(calls) == 1
    assert note["assessment"]["decision"] == "uncertain"
    assert all(reason in note["assessment"]["reason"] for reason in ("原意见", "缺口"))
    assert local["assessment"]["decision"] == prior
