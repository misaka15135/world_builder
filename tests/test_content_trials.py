"""ContentTrial-1. Isolated test scenes. ENU metres, no model or network."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_layout_trials import fixture
from wb import (
    components,
    geometry,
    layout_trials,
    portable,
)
from wb import content_evidence as ev
from wb import content_trials as t
from wb.common import Invalid

POINT = "level1/room1/desk2/top1"
ROWS = [
    ["foot", 0, "top", 0, 0, 0.18, 0.16, 0.04, "oak"],
    ["body", 1, "top", 0, 0, 0.1, 0.12, 0.15, "iron"],
    ["cap", 2, "top", 0, 0, 0.13, 0.08, 0.03, "brass"],
]
BOX = [1.58, 0.005, 0.92, 3.44, 0.865, 1]
SITE = dict(centerM=[2.51, 0.435, 1], limitM=[0.75, 0.356, 0.37])


def kit(rows):
    return t.assemble(dict(mounts=rows, reason="试"), SITE, "south", POINT, BOX, {})


def test_real_differences_and_actual_contact():
    a = kit(ROWS)
    assert a["sourcePaths"] == next(portable.addresses(a))[2]
    b = deepcopy(ROWS)
    b[0][-1] = "brass"
    b[1][0] = "fake"
    b[0][3] = 0.5
    assert not t.different(a, kit(b))
    b[1][5] = 0.101
    assert not t.different(a, kit(b))
    b[2][2] = "front"
    assert t.different(a, kit(b))
    b[0][2] = "bottom"
    with pytest.raises(Invalid):
        kit(b)


def test_no_station_or_neighbor_regression():
    before = dict(
        support=POINT,
        boxM=BOX,
        route=dict(standingM=[1, 2]),
        neighbors=dict(a=True, b=False),
    )
    ev.preserve(before, dict(before, neighbors=dict(a=True, b=True)))
    for update in (
        dict(support="other"),
        dict(boxM=[]),
        dict(route=dict(standingM=[2, 1])),
        dict(neighbors={}),
    ):
        with pytest.raises(Invalid):
            ev.preserve(before, dict(before, **update))


def test_locked_carrier_does_not_lock_unrelated_desk():
    floors, _ = fixture()
    room = floors["level1"][0]
    room["portableKit"] = kit(ROWS)
    assert layout_trials.brief(room, "desk")["protectedIndices"] == [2]
    with pytest.raises(Invalid, match="承载组"):
        layout_trials.arrange(room, "desk", [[[2], "shift", 0.7, 0, "keep"]])
    assert all(2 not in row[0] for row in layout_trials.freedom(room, "desk"))
    assert layout_trials.freedom(room, "desk")


def test_skip_no_implicit_need():
    f, b = fixture()
    log = []
    run = SimpleNamespace(
        ask=lambda *a: dict(mode="skip", reason="无要求"),
        log=lambda event, **kw: log.append(kw),
    )
    assert not t.rehearse(
        SimpleNamespace(run=run), SimpleNamespace(id="a"), "建大厅", "", f, b, {}
    )
    assert [r["stage"] for r in log] == ["survey", "focus"]


@pytest.mark.parametrize("needs_repair", [False, True])
def test_one_position_real_mesh_two_drafts_and_single_revision(needs_repair):
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    original = deepcopy(floors)
    log = []

    def ask(role, action, guide, data, task=None, **kwargs):
        if guide == t.SCOPE:
            return dict(
                mode="inspect",
                quote="样件",
                content="装配样件",
                support=POINT,
                reason="核对",
            )
        if guide == t.PICK:
            return dict(site="6", reason="空余")
        if guide == t.ANGLE:
            return dict(view="right", reason="遮挡")
        if guide == t.BLIND:
            assert not {"intent", "support", "focus", "reason"}.intersection(data)
            assert "cap" not in str(data)
            assert role == "Q" and len(kwargs["images"]) == 2
            return dict(observed="立体物", unknown="顶件不清")
        if guide == t.ASSESS:
            return dict(mode="trial", reason="缺少")
        if guide == t.DESIGN:
            rows = deepcopy(ROWS)
            if data["other"]:
                if needs_repair:
                    rows.append(["extra", 2, "top", 0, 0, 0.04, 0.04, 0.03, "iron"])
                else:
                    rows[2][2] = "front"
            return dict(mounts=rows, reason="试")
        if "moves" in data:
            assert needs_repair and role == "E"
            assert data["moves"]["3-front"]["left"] == 0
            return dict(select=["3-front"], reason="移到外侧")
        if guide.startswith(t.REFINE):
            assert set(data["drafts"]) == {"A", "B"}, log[-1]
            row = deepcopy(ROWS[2])
            row[5] = 0.16
            return dict(key="A", part=3, row=row, reason="加宽")
        if guide == t.DECIDE:
            assert set(data["trials"]) == {"A", "B", "R"}, log[-1]
            return dict(choice="R", reason="比较")
        assert guide == t.CHECK and role == "F" and not kwargs.get("images")
        return {"pass": True, "issues": []}

    run = SimpleNamespace(
        log=lambda name, **kw: log.append(kw),
        active=lambda: True,
        check=lambda: None,
        ask=ask,
        warnings=[],
    )
    flow = SimpleNamespace(run=run, builder=geometry.BlenderBuilder(exe))
    out = t.rehearse(flow, SimpleNamespace(id="a"), "样件", "", floors, build, {})
    assert out, run.warnings
    assert floors == original
    assert set(components.difference(build(floors), out["built"][0])) == set(
        out["kit"]["sourcePaths"]
    )
    assert build(out["built"][0].subdivision).cells == out["built"][0].cells
    assert ev.guard(out, out["built"])["views"] == out["proof"]["views"]
    assert [e["stage"] for e in log].count("reattached") == int(needs_repair)
    assert [e["stage"] for e in log].count("observed") == 4
    assert (
        len(
            {
                str(e["proof"]["views"]["station"]["cameraMdeg"])
                for e in log
                if e["stage"] == "measured"
            }
        )
        == 1
    )


def test_measure_edges_along_the_correct_axis():
    before = dict(boxesM=[[0, 0, 2, 1], [0, 3, 2, 4], [3, 3, 4, 4]])
    after = dict(boxesM=[[0, 0, 2, 1], [0, 1.5, 2, 2.5], [3, 3, 4, 4]])
    gap = layout_trials.spacing(before, after)
    assert [1, 2, "南北", 2, 0.5] in gap
    assert [2, 3, "东西", 1, None] in gap


def test_single_factor_rejects_multiple_parameters():
    row = deepcopy(ROWS[1])
    row[5] = 0.12
    row[6] = 0.14
    with pytest.raises(Invalid, match="一个尺寸"):
        t.single(dict(mounts=ROWS), dict(key="A", part=2, row=row, reason="变宽"))


@pytest.mark.parametrize("approved", [True, False])
def test_existing_object_requires_visible_contact_and_review(monkeypatch, approved):
    log = []

    def ask(role, action, guide, data, task=None):
        if role == "E":
            return dict(mode="existing", reason="可辨")
        assert role == "F"
        assert data["actual"]["touch"] == 1
        return {"pass": approved, "issues": [] if approved else ["用途不清"]}

    run = SimpleNamespace(log=lambda event, **kw: log.append(kw), ask=ask)
    monkeypatch.setattr(t.access, "geometry", lambda *args: {})
    monkeypatch.setattr(t, "source_kits", lambda *args: {})
    proof = dict(
        route=dict(status="reached", standingM=[0, 0], lengthM=1),
        neighbors={},
        support=POINT,
        touch=["thing"],
        contactPaths=["thing"],
        views=dict(station=dict(supportPx=3, partPx=[2])),
        blind=dict(observed="矩形", unknown="用途"),
    )

    def check():
        return t.attempt(
            SimpleNamespace(run=run),
            SimpleNamespace(id="t"),
            (None, None),
            POINT,
            SITE,
            {},
            proof,
            dict(intent="测试", focus=dict(quote="测试")),
            {POINT: dict(front="south")},
        )

    if approved:
        assert check() is None
    else:
        with pytest.raises(Invalid, match="旧物用途缺证"):
            check()
    assert log[-1]["stage"] == "checked"
    proof["views"]["station"]["partPx"] = [0]
    with pytest.raises(Invalid, match="未证实接触"):
        check()


def test_article_sides_use_same_leaf_and_do_not_replace_front():
    f, build = fixture()
    c = build(f)
    boxes = ev.use_routes.construction(c)
    front = ev.route(c, boxes, POINT)
    sides = ev.edge_routes(c, boxes, POINT)
    assert front["front"] not in sides and len(sides) == 3
    for side, trace in sides.items():
        assert trace["front"] == front["front"]
        assert trace["observedFrom"] == side and trace["surface"] == POINT
        if trace["status"] == "reached":
            assert trace["crossingM"] and trace["standingM"] != front["standingM"]
    assert front == ev.route(c, boxes, POINT)


def test_mount_choices_are_independent_and_combination_is_rechecked():
    from wb import content_mounts

    rows = deepcopy(ROWS)
    rows[1][5:8] = [0.12, 0.12, 0.15]
    rows[2][5:8] = [0.06, 0.06, 0.03]
    rows.extend(
        [[name, 2, "top", 0, 0, 0.04, 0.03, 0.03, "oak"] for name in ("x", "y")]
    )
    previous = dict(mounts=rows, reason="试")
    moves = content_mounts.options(previous, SITE["limitM"])
    assert moves["4-left"]["left"] == 1 and moves["5-right"]["left"] == 1
    assert not any(x["part"] in (1, 2) for x in moves.values())

    def select(*choices):
        return content_mounts.apply(
            previous, moves, dict(select=list(choices), reason="试")
        )["mounts"]

    revised = select("4-left", "5-right")
    assert revised[:-2] == rows[:-2] and rows[-1][2] == "top"
    assert kit(revised)
    with pytest.raises(Invalid, match="穿插"):
        kit(select("4-left", "5-left"))
    with pytest.raises(Invalid, match="同一件"):
        select("4-left", "4-right")
    with pytest.raises(Invalid, match="不存在"):
        select("1-bottom")
    assert not content_mounts.options(dict(mounts=revised), SITE["limitM"])
    assert not content_mounts.options(dict(stop="不适用"), SITE["limitM"])
