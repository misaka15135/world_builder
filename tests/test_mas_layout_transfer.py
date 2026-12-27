"""LayoutTransfer-1. Ordered walking, WIR-C2 first-floor meshes and ENU m grids."""

from types import SimpleNamespace as NS

import pytest

from tests.test_floor_review import floor
from wb import access, architecture, geometry, use_routes
from wb import layout_transfer as transfer
from wb.common import Invalid, canonical

TEXT = "甲桌取阅后走向丙桌，乙室独立。"
A = "level1/room1/desk1/top1"
B = "level1/room2/reading1/top1"
C = "level1/room3/desk1/top1"


def query(ctx, **changes):
    req = dict(
        sourceRef=ctx["sourceRef"],
        start=A,
        end=C,
        basis="quoted",
        quote="甲桌取阅后走向丙桌",
        terms=["甲桌", "走向", "丙桌"],
        widthM=0.75,
        reason="按甲丙两室桌面正向核查一人行走，仅作几何抽查。",
    )
    return dict(req, **changes)


@pytest.fixture(scope="module")
def built():
    if not geometry.detect():
        pytest.skip("Blender required for bound mesh cases")
    c = floor()
    c.subdivision["level1"][2]["fixture"] = "desk"
    c = architecture.Construction(c.p, c.size, subdivision=c.subdivision).make()
    return c, *architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )


def test_model_selects_both_ends_and_width_without_editing_or_verifying_carry(built):
    source = canonical(built[0].subdivision)
    events = []

    def ask(role, action, guide, ctx):
        assert role == "D" and action == "propose" and guide == transfer.GUIDE
        assert {A, B, C} <= ctx["points"].keys()
        assert ctx["points"][C]["touch"]["folio"]
        return query(ctx, widthM=0.9)

    run = NS(ask=ask, log=lambda event, **data: events.append(data))
    result = transfer.inspect(run, NS(id="building"), TEXT, built)
    assert result["walkingVerified"] and not result["activityVerified"]
    assert result["request"]["widthM"] == 0.9 and result["bottleneck"]["widthM"] >= 0.9
    assert [p["surface"] for p in result["ends"]] == [A, C]
    assert [p["direction"] for p in result["crossings"]] == ["exit", "enter"]
    assert result["crossings"][0]["jambs"]
    assert result["pathM"][0] == result["ends"][0]["standingM"]
    assert result["pathM"][-1] == result["ends"][1]["standingM"]
    assert result["assetHash"] == built[1].id and events[0]["result"] == result
    assert canonical(built[0].subdivision) == source
    review = dict(
        activityEvidence=dict(accessOnly=True, selection={}),
        query={},
        access=dict(request=dict(tool="shared", reason="核查起点")),
        journey=dict(routeStatus="notRequired"),
        transfer=result,
    )
    evidence = access.decision_input(review)
    assert evidence["transfer"] == result
    assert evidence["journey"]["routeStatus"] == "notRequired"


def test_blocked_reading_table_not_replaced_by_reachable_desk(built):
    request = query(
        transfer.catalog(TEXT, built),
        end=B,
        basis="proposed",
        terms=[],
        reason="另查甲到乙，非原文顺序。",
    )
    result = transfer.measure(TEXT, built, request)
    assert [v["status"] for v in result["ends"]] == ["reached", "blocked"]
    assert result["ends"][1]["surface"] == B and result["ends"][1]["blockers"]
    assert not result["walkingVerified"] and "pathM" not in result


def test_proposed_reverse_stays_proposed_and_skip_has_no_result(built):
    req = query(
        transfer.catalog(TEXT, built),
        start=C,
        end=A,
        widthM=0.6,
        basis="proposed",
        terms=[],
        reason="另查逆向返程。",
    )
    result = transfer.measure(TEXT, built, req)
    assert result["walkingVerified"] and result["request"]["basis"] == "proposed"
    assert [v["surface"] for v in result["ends"]] == [C, A]
    run = NS(ask=lambda *a: {"skip": "仅查分区，行走未验。"}, log=lambda *a, **kw: None)
    assert transfer.inspect(run, NS(id="building"), TEXT, built) is None


def test_requires_current_rooms_exact_order_and_only_supported_widths():
    ctx = dict(
        intent=TEXT, sourceRef="current", points={A: dict(room="a"), C: dict(room="c")}
    )
    transfer.check(query(ctx), ctx)
    for patch in (
        dict(sourceRef="old"),
        dict(start=[]),
        dict(start=B),
        dict(end=A),
        dict(terms=["丙桌", "走向", "甲桌"]),
        dict(terms=["甲桌", "送到", "丙桌"]),
        dict(basis="proposed"),
        dict(quote="把书交还"),
        dict(widthM=0.65),
        dict(widthM=True),
        dict(activityVerified=True),
    ):
        with pytest.raises(Invalid):
            transfer.check(query(ctx, **patch), ctx)


def test_prior_request_with_the_same_paths_is_not_reused_after_intent_changes(built):
    choice = query(transfer.catalog(TEXT, built))
    run = NS(ask=lambda *args: choice, log=lambda *args, **kwargs: None)
    result = transfer.inspect(run, NS(id="building"), TEXT + "保留通道。", built)
    assert not result["walkingVerified"] and "过期" in result["unverified"]
    assert "pathM" not in result


def test_same_centerline_requires_correct_order_width_and_unbroken_sweep():
    door = dict(xM=[-1, 1], yM=[-3.1, -2.9], jambs=["left", "right"])
    space = dict(
        plannedFronts=[
            dict(room="a", xM=[-2, 2], yM=-1, side="north", opening="door"),
            dict(room="b", xM=[-2, 2], yM=1, side="south", opening="open"),
        ],
        measuredPortals=[dict(owner="a", xM=[-0.41, 0.41], jambs=["l", "r"])],
    )
    path = [[0, -2], [0, 2]]

    def probe(width=0.75, obstacles=None, points=path):
        walk = access.Walk((-2, -3, 2, 3), door, obstacles or {}, width)
        return use_routes.ordered_crossings(walk, space, points, ["a", "b"])

    assert [v["room"] for v in probe()] == ["a", "b"]
    with pytest.raises(Invalid, match="宽度"):
        probe(0.9)
    with pytest.raises(Invalid, match="顺序"):
        probe(points=path[::-1])
    with pytest.raises(Invalid, match="障碍"):
        probe(obstacles={"bar": [-2, -0.01, 2, 0.01]})
    with pytest.raises(Invalid, match="网格"):
        probe(points=[[0, -2], [0.2, 2]])
    space["measuredPortals"].clear()
    with pytest.raises(Invalid, match="门洞"):
        probe()
