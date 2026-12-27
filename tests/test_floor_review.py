"""FloorReview-1 and Sight-1. WIR-C2 isolated local ENU metres."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import architecture, components, floor_review, geometry, interiors, sight
from wb.common import Invalid, canonical
from wb.tasks import Scheduler


def floor():
    size = [16, 11, 4.5]
    plan = dict(
        levels=1,
        bays=5,
        sides=3,
        door=True,
        windows=True,
        wall="ivory",
        accent="teal",
        floor="oak",
        roofColor="slate",
        trim="classic",
        roof="parapet",
        stairs="east",
        rooms=["hall"],
    )
    rooms = interiors.divide(
        1,
        "首层",
        dict(
            level=1,
            north=[
                ["甲", 3, "teal", "paired", ["desk"], [1], "door"],
                ["乙", 4, "maple", "paired", ["reading"], [1], "door"],
                ["丙", 3, "oak", "axial", ["meeting"], [1], "open"],
            ],
            south=[],
        ),
        interiors.space(size, "east", 1),
        dict(technology="modern", spaces=[]),
    )
    return architecture.Construction(plan, size, subdivision={"level1": rooms}).make()


def test_depth_mask_attributes_nearest_blocker_and_excludes_out_of_frame():
    def face(name, y):
        tri = np.array([[[-1, y, -1], [1, y, -1], [0, y, 1]]], float)
        return ({"id": name}, tri, np.zeros((1, 3), np.uint8))

    camera = ([0, 0, 0], [0, 1, 0], 90)
    target = face("t", 4)
    near = face("n", 1)
    far = face("f", 2)
    for pieces in [[near, far, target], [target, far, near]]:
        record, image = sight.measure(pieces, "t", camera, 100)
        assert image.startswith(b"\x89PNG")
        assert record["visiblePx"] == 0 and record["projectedPx"] > 0
        assert record["blockers"] == [("n", record["projectedPx"])]
    hits, _ = sight.measure([target], "t", camera, 100)
    assert hits["visiblePx"] == hits["projectedPx"] > 0
    behind, _ = sight.measure([face("t", -1)], "t", camera, 100)
    assert behind == dict(visiblePx=0, projectedPx=0, blockers=[])


def test_query_must_bind_an_actual_group_and_original_text():
    rooms = sight.inventory(floor())
    req = dict(tool="scan", target="level1/room3/meeting1", quote="观察", reason="方向")
    assert floor_review.select(req, "观察东西", rooms) == "level1/room3"
    for patch in [
        dict(target="level1/room1/meeting1"),
        dict(target="level1/room3"),
        dict(quote="编造"),
        dict(tool="run"),
        dict(quote=""),
    ]:
        with pytest.raises(Invalid):
            floor_review.select(dict(req, **patch), "观察东西", rooms)


def test_revision_scope_preserves_bounds_ids_and_original():
    c = floor()
    original = canonical(c.subdivision)
    row = c.subdivision["level1"]
    a, b, d = [r["id"] for r in row]
    request = dict(order=[a, d, b], arrangement={d: "offset"}, reason="移动")
    changed, _ = floor_review.layout(c, d, request)
    after = changed["level1"]
    assert [r["id"] for r in after] == [a, d, b]
    assert [r["firstInRow"] for r in after] == [True, False, False]
    assert after[1]["arrangement"] == "offset"
    assert after[1]["boundsM"][0] == after[0]["boundsM"][2]
    assert after[2]["boundsM"][2] == row[2]["boundsM"][2]
    for r in after:
        old = next(v for v in row if v["id"] == r["id"])
        assert r["opening"] == old["opening"]
        assert r["boundsM"][2] - r["boundsM"][0] == pytest.approx(
            old["boundsM"][2] - old["boundsM"][0]
        )
    assert canonical(c.subdivision) == original
    for patch in [
        dict(order=[a, b]),
        dict(order=[a, a, d]),
        dict(order=[a, b, "unknown"]),
        dict(arrangement={b: "offset"}),
        dict(order=[a, b, d], arrangement="keep"),
    ]:
        with pytest.raises(Invalid):
            floor_review.layout(c, d, dict(request, **patch))
    row[1]["serviceSlots"] = []
    with pytest.raises(Invalid):
        floor_review.layout(c, d, request)


def test_sampling_does_not_count_the_exterior_or_substitute_the_spare_view():
    views = {k: dict(visiblePx=0) for k in sight.cameras(12)}
    for key in ["threshold", "verify", "west"]:
        views[key]["visiblePx"] = 2000
    assert not floor_review.sufficient(views, "forward")
    assert floor_review.sufficient(views, "scan")
    views["verify"]["visiblePx"] = 0
    assert not floor_review.sufficient(views, "scan")


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
@pytest.mark.parametrize("approve", [True, False])
def test_mesh_revision_requires_f_and_leaves_source_unchanged(approve):
    c = floor()
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, lambda: True))
    before = canonical(c.subdivision)

    class Model:
        ready = True
        vision = False

        def request(self, role, action, guide, ctx, rec, **kwargs):
            assert "images" not in kwargs
            if role == "Q":
                if "views" not in ctx:
                    return dict(
                        tool="forward",
                        target="level1/room3/meeting1",
                        quote="进门观察",
                        reason="取证",
                    )
                assert ctx["views"]["passage"]["visiblePx"] == 0
                return dict(decision="repair", reason="遮挡")
            if role == "E":
                assert [r["crossesOpening"] for r in ctx["moves"]] == [
                    False,
                    True,
                    False,
                ]
                return dict(
                    order=ctx["moves"][1]["order"], arrangement="keep", reason="试建"
                )
            assert role == "F" and ctx["views"]["passage"]["visiblePx"] > 530
            return {"pass": approve, "issues": [] if approve else ["保留旧稿"]}

    run = Scheduler(Model(), "base")
    parent = run.delegate(None, "设计", {"building"}, "plan")
    selected, review = floor_review.inspect(
        SimpleNamespace(run=run, builder=builder),
        parent,
        "building",
        "进门观察",
        dict(name="实验"),
        {},
        initial,
    )
    assert bool(review["revision"]) == approve
    assert (selected[1].id != initial[1].id) == approve
    assert canonical(c.subdivision) == before
    assert [r["role"] for r in run.calls] == ["Q", "Q", "E", "F"]
    assert all(t.state == "done" for t in run.tasks.values() if t.virtual)
    assert components.binding(selected[0], selected[1].mesh)["spans"]


def test_activity_verdict_must_cover_distinct_actual_rooms():
    rooms = sight.inventory(floor())
    checks = [
        dict(id=r["id"], activity="活动", status="supported", reason="实建依据")
        for r in rooms
    ]
    assert floor_review.activities(dict(checks=checks), rooms)["decision"] == "keep"
    checks[1].update(status="uncertain", reason="缺少站位")
    result = floor_review.activities(dict(checks=checks), rooms)
    assert result["decision"] == "uncertain" and checks[1]["id"] in result["reason"]
    for bad in [
        checks[:1],
        [checks[0]] * len(checks),
        [dict(row, status="unknown") for row in checks],
    ]:
        with pytest.raises(Invalid):
            floor_review.activities(dict(checks=bad), rooms)


def test_inspection_does_not_require_visual_permission_or_send_any_image_for_parts():
    c = floor()

    class Model:
        ready = True
        vision = True

        def request(self, role, action, guide, ctx, rec, **kwargs):
            assert "images" not in kwargs and role == "Q"
            if "physical" in ctx:
                assert "intent" not in ctx and "rooms" not in ctx
                assert all(set(r) == {"id", "parts"} for r in ctx["physical"])
                return dict(
                    uses=[dict(id=r["id"], observed="物件") for r in ctx["physical"]]
                )
            if "floorParts" not in ctx:
                return dict(
                    tool="parts", target="level1/room3", quote="活动", reason="核对"
                )
            assert len(ctx["floorParts"]) == 3 and all(
                r["parts"] for r in ctx["floorParts"]
            )
            return dict(
                checks=[
                    dict(
                        id=r["id"], activity="活动", status="conflict", reason="需核对"
                    )
                    for r in ctx["floorParts"]
                ]
            )

    run = Scheduler(Model(), "base")
    parent = run.delegate(None, "建造", {"building"}, "plan")
    initial = (c, SimpleNamespace(id="fixture-mesh"), None, {})
    chosen, summary = floor_review.inspect(
        SimpleNamespace(run=run),
        parent,
        "building",
        "活动",
        dict(name="测试"),
        {},
        initial,
    )
    assert chosen is initial and summary["assessment"]["decision"] == "uncertain"
    assert len(run.tasks) == 1


def test_common_modifier_is_grounded_and_does_not_downgrade_rooms():
    from wb import furniture_brief

    text = "独立的甲室、乙室，丙室开放"
    rows = [
        dict(level=1, name=n, separate=i == 0, quote=n)
        for i, n in enumerate(["甲室", "乙室", "丙室"])
    ]
    task = SimpleNamespace(id="t")

    def run_for(index, quote):
        return SimpleNamespace(
            ask=lambda *a: dict(extend=[dict(index=index, quote=quote)], uncertain=[]),
            log=lambda *a, **kw: None,
            warnings=[],
        )

    for index, q in [(1, "甲室"), (2, "乙室"), (2, "假引文"), (0, text)]:
        with pytest.raises(Invalid):
            furniture_brief.review_separation(run_for(index, q), task, text, rows)
    furniture_brief.review_separation(run_for(2, "独立的甲室、乙室"), task, text, rows)
    assert [r["separate"] for r in rows] == [True, True, False]
    assert rows[1]["quote"] == "独立的甲室、乙室"


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_supplement_checks_ownership_and_measures_without_transmitting(monkeypatch):
    c = floor()
    initial = (
        c,
        *architecture.realize(
            c, geometry.BlenderBuilder(geometry.detect()), lambda: True
        ),
    )
    run = Scheduler(SimpleNamespace(vision=False), "base")
    task = SimpleNamespace(id="t")
    rooms = sight.inventory(c)
    probe = dict(id=rooms[1]["id"], tool="doorway")
    reply = dict(
        probe=probe,
        checks=[
            dict(id=r["id"], status="uncertain", activity="操作", reason="需核对")
            for r in rooms
        ],
    )

    def ask(role, action, guide, ctx, **kwargs):
        assert kwargs["images"] is None
        assert ctx["observation"]["visiblePx"]
        assert ctx["observation"]["groups"][0]["minM"]
        return dict(
            status="supported", path=rooms[0]["groups"][0]["path"], reason="其他房间"
        )

    monkeypatch.setattr(run, "ask", ask)
    with pytest.raises(Invalid, match="未绑定本室"):
        floor_review.probe_activity(run, task, initial, rooms, "操作", reply, [])
    monkeypatch.setattr(
        run, "ask", lambda *a, **kw: dict(status="uncertain", path="", reason="未证实")
    )
    result, obs = floor_review.probe_activity(
        run, task, initial, rooms, "操作", reply, []
    )
    assert obs["tool"] == "doorway" and result["decision"] == "uncertain"


def test_duplicate_component_mentions_go_back_to_designer():
    from wb import furniture_brief

    unit = dict(
        level=1,
        room="甲",
        kit="pair",
        quote="组合",
        anchor="any",
        count=1,
        exact=False,
        noun="部件甲",
    )
    same = dict(unit, noun="部件乙")
    with pytest.raises(Invalid, match="重复申请"):
        furniture_brief.check_group_counts([unit, same])
    for patch in [
        dict(room="乙"),
        dict(anchor="east"),
        dict(count=2, exact=True),
        dict(kit="archive"),
    ]:
        furniture_brief.check_group_counts([unit, dict(same, **patch)])
