"""Studio-1. WIR-C2 ENU metres, part assembly in millimetres."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_stations import workshop
from tools.studio_report import rooms
from wb import (
    bench_piece,
    components,
    furniture_brief,
    interior_design,
    interiors,
    stations,
    studio,
    work_surfaces,
)
from wb.common import Invalid
from wb.component_edit import piece_context, preflight
from wb.parametric.kit import COLORS, surface


def study():
    return dict(
        name="门廊",
        parts=[
            ["底座", "maple", 0, 0, 600, 400, 20],
            ["西柱", "pine", 0, 20, 20, 40, 140],
            ["东柱", "pine", 580, 20, 600, 40, 140],
            ["梁", "oak", 0, 20, 600, 40, 20],
            ["檐板", "teal", 0, 0, 600, 220, 10],
        ],
        stages=[[1, 3], [2, 5]],
    )


def setup(reverse=False):
    recipe, room = workshop(reverse)
    room.update(suite=[], quantities=[2])
    spec, fixed = studio.brief(room, {})
    spec["processes"] = work_surfaces.PROCESSES
    return recipe, room, spec, fixed


def proposal():
    return dict(
        benches=[[2, 3, "south", "cut", "甲"], [7.5, 3, "west", "join", "乙"]],
        racks=[],
        reason="裁切与装配",
        passage="中间通路",
    )


@pytest.mark.parametrize("reverse", [True, False])
def test_agent_station_and_piece_roundtrip(reverse):
    recipe, room, spec, fixed = setup(reverse)
    trace = []

    def part(parent, owner, key, goal):
        return SimpleNamespace(
            depth=parent.depth + 1,
            scope={owner + "/" + key},
            id=key,
            brief=lambda: goal,
        )

    run = SimpleNamespace(
        part=part,
        tasks={},
        deliver=lambda *a: None,
        log=lambda event, **kw: trace.append(event),
    )

    def ask(run, role, action, guide, ctx, check, t, **kw):
        assert role == "E"
        if action == "delegate":
            assert t.depth == 3
            return check(proposal())
        assert action == "build" and t.depth == 4 and t.id == "piece"
        return check(study())

    parent = SimpleNamespace(scope={"building"}, depth=2)
    assert studio.design(run, ask, parent, "中间通路", room, {}, spec["processes"])
    assert trace == ["bench_piece", "studio_plan"]
    assert room["workroom"]["piece"]["parts"][-1][-1] == 180
    c = components.restore(recipe)
    preflight(c)
    assert components.restore(deepcopy(recipe)).cells == c.cells
    evidence = interiors.audit(c)["level1"]["spaces"][-1]
    assert (
        piece_context(recipe, room["id"] + "/workbench2/piecePart4")["selectedPiece"][
            "designLabel"
        ]
        == "梁"
    )
    assert not piece_context(recipe, room["id"] + "/workbench1/piecePart4")
    results = list(rooms(c))
    assert results[0]["observedStages"] == results[0]["stages"] == {"1": 3, "2": 5}
    loc = evidence["benchLocations"]
    assert [s["sample"]["parts"] for s in loc] == [3, 5]
    assert loc[1]["sample"]["extentM"] == [0.4, 0.6, 0.19]
    assert [s["designGroup"] for s in loc] == ["甲", "乙"]
    assert evidence["supportedProcesses"] == dict(cut=1, join=1)
    a, b, *_ = room["boundsM"]
    assert loc[0]["centerM"] == pytest.approx([a + 2, b + 3])
    assert evidence["taskLights"] == 2
    stations.edit(recipe, room, dict(kit="workbench", count=1, pattern="rows"))
    assert room["workroom"]["piece"]["stages"] == {"1": 3}
    assert len(room["workroom"]["lights"]) == 1
    preflight(components.restore(recipe))


def test_reject_overlap_bad_passage_unlocked_and_bad_mount():
    _, room, spec, fixed = setup()

    def check(data):
        return studio.check(data, room, spec, fixed, "中间通路")

    data = proposal()
    data["benches"][0][0] = 1.2
    assert check(data)["centersM"][0][0] == 1.28
    with pytest.raises(Invalid, match="依据"):
        check(dict(data, passage="不存在"))
    data["benches"][1][:2] = [1.3, 3]
    with pytest.raises(Invalid, match="参考点"):
        check(data)
    resolved = studio.check(data, room, spec, fixed, "中间通路", fit=True)
    assert resolved["processes"] == ["cut", "join"]
    assert len(resolved["centersM"]) == 2
    rebuilt = deepcopy(data)
    for bench, center in zip(rebuilt["benches"], resolved["centersM"], strict=True):
        bench[:2] = center
    assert check(rebuilt)["centersM"] == resolved["centersM"]
    data = proposal()
    data["benches"][1][0] = spec["sizeM"][0] / 2
    with pytest.raises(Invalid, match="参考点"):
        check(data)
    spec["locks"] = [dict(mount="paint")]
    with pytest.raises(Invalid, match="工序"):
        check(proposal())


def test_competing_walls_and_subtotals():
    room = {"anchors": [["workbench", "north"]] * 3}
    assert "workbench" in interior_design.line_kinds(room)
    room["anchors"].append(["workbench", "south"])
    assert "workbench" not in interior_design.line_kinds(room)
    total = dict(
        kit="workbench",
        noun="台",
        count=8,
        level=1,
        quote="八个台",
        exact=True,
        anchor="any",
    )
    rows = [
        total,
        dict(total, count=5, detail="打样"),
        dict(total, count=3, detail="试装"),
    ]
    furniture_brief.resolve_groups(rows)
    assert [r["count"] for r in rows] == [5, 3]
    rows.append(dict(total, quote="另八个台"))
    furniture_brief.resolve_groups(rows)
    assert len(rows) == 3


@pytest.mark.parametrize(
    "change", ["extent", "duplicate", "stage", "column", "color", "thin", "float"]
)
def test_assembly_bounds(change):
    data = study()
    if change == "extent":
        data["parts"][0][4] = 901
    if change == "duplicate":
        data["stages"][0] = [2, 3]
    if change == "stage":
        data["stages"][1] = [2, 4]
    if change == "column":
        data["parts"][2][-1] = 705
    if change == "color":
        data["parts"][2][1] = "invalid"
    if change == "thin":
        data["parts"][0][4] = 2
    if change == "float":
        data["parts"][0][4] = 599.1
    with pytest.raises(Invalid):
        bench_piece.assemble(data, {1, 2})


def test_material_contract():
    assert set(bench_piece.COLORS) <= COLORS.keys()


def test_reversed_edge_feedback_names_axis_and_minimum():
    data = study()
    data["parts"][2][4] = 300
    with pytest.raises(Invalid, match="东柱.*左=580、右=300.*右端至少为584"):
        bench_piece.assemble(data, {1, 2})


def test_optional_model_uses_same_support_and_limited_horizontal_adjustment():
    data = study()
    data["parts"][2][2:6] = [599, 20, 619, 40]
    with pytest.raises(Invalid, match="东柱.*底座.*只有1毫米"):
        bench_piece.assemble(data, {1, 2})
    fitted = bench_piece.assemble(data, {1, 2}, fit=True)
    assert fitted["parts"][2][2:] == [597, 20, 617, 40, 140, 20]
    assert data["parts"][2][2] == 599
    exact = dict(data, parts=[p[:-1] for p in fitted["parts"]])
    assert bench_piece.assemble(exact, {1, 2}) == fitted
    assert surface("work_light")["emissive"]
    assert not surface("opal").get("emissive")


def test_clear_benches_survive_optional_rack_rejection():
    _, room, spec, _ = setup()
    run = SimpleNamespace(
        tasks={},
        warnings=[],
        part=lambda *a: SimpleNamespace(
            scope={"room"}, depth=6, id="room", brief=lambda: None
        ),
        deliver=lambda *a: None,
        log=lambda *a, **kw: None,
    )

    def ask(run, role, action, guide, ctx, check, t, alternative):
        try:
            check(dict(proposal(), racks=[[2, 3, "stock"]]))
        except Invalid as error:
            return alternative(error)
        pytest.fail("a rack cannot occupy a bench")

    assert studio.design(
        run,
        ask,
        SimpleNamespace(scope={"floor"}, depth=5),
        "中间通路",
        room,
        {},
        spec["processes"],
    )
    assert run.warnings and not room["workroom"]["stores"]
    assert len(room["stations"]["poses"]) == 2


def test_stems_reach_high_roof_without_altering_old_rooms():
    recipe, room, _, _ = setup()
    recipe["plan"].update(levels=1, rooms=["hall"], roof="monitor")
    recipe["subdivision"].pop("level2", None)
    room["workroom"] = dict(
        version="Studio-1", lights=[[0, 0]], stores=[], roofMount=True
    )

    def height():
        c = components.restore(recipe)
        stems = [
            s
            for i, s in enumerate(c.cells)
            if "/taskLight" in c.index.paths[i] and s[1] == "stem"
        ]
        preflight(c)
        assert len(stems) == 2
        return stems[0][5] + stems[0][8] / 2 - c.pitch

    assert height() == pytest.approx(1.08)
    room["workroom"].pop("roofMount")
    assert height() == pytest.approx(0)
