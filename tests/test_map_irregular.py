"""MapEnvelope-1 and MapRoom-1. Synthetic WIR-C2 geometry, metres in local ENU."""

from copy import deepcopy

import manifold3d as mf
import numpy as np
import pytest

from wb.common import Invalid, canonical
from wb.game_map import bespoke, creative
from wb.game_map.bespoke_rooms import envelope, measure
from wb.parametric.kit import Mesh
from wb.scene import solids


def building(*boxes):
    m = Mesh()
    for offset, size in boxes:
        m.box("stone", offset, size)
    return m.buffers()[0]


def verify(mesh, **options):
    original = canonical(mesh)
    result = measure(mesh, purpose="图书馆", **options)
    assert canonical(mesh) == original
    assert result and result["cavity"] == "solid"
    size = np.array(result["sizeM"])
    origin = np.array(result["originM"])
    cutter = mf.Manifold.cube(size + [0.21, 0.21, 0.14]).translate(
        origin - size * [0.5, 0.5, 0] - [0.105, 0.105, 0.029]
    )
    xyz = np.reshape(mesh["positions"], (-1, 3)) * options.get("scale", 1)
    for group in solids(mesh, xyz):
        for wall in group.decompose():
            cutter = cutter - wall
            assert cutter.status() == mf.Error.NoError
    assert cutter.is_empty()
    return result


def test_seam_across_short_wings_and_inside_corner():
    mesh = building(
        ((-3, 0, 2), (6, 6, 4)),
        ((3, 0, 2), (6, 6, 4)),
        ((4.5, 5, 2), (3, 4, 4)),
    )
    room = verify(mesh)
    assert room["sizeM"] == [11.72, 5.72, 3.82]
    assert room["originM"] == [0, 0, 0.04]
    # Moving the face out by 20 mm breaks the common structural support.
    gapped = building(((-3.01, 0, 2), (6, 6, 4)), ((3.01, 0, 2), (6, 6, 4)))
    assert verify(gapped)["sizeM"][0] == 5.72


def test_stepped_wing_prioritizes_requested_levels_over_broad_podium():
    mesh = building(((0, 0, 1.8), (16, 12, 3.6)), ((3, 0, 5.4), (10, 9, 3.6)))
    assert verify(mesh)["sizeM"] == [15.72, 11.72, 3.42]
    requested = verify(mesh, text="楼内设计两层")
    assert requested["sizeM"] == [9.72, 8.72, 7.02]
    assert requested["originM"] == [3, 0, 0.04]
    assert requested["recommended"] == 2 and requested["entrance"]
    assert requested["entranceDepthM"] == 1.64


def test_faceted_round_tower_after_non_uniform_scale():
    m = Mesh()
    m.rod("stone", (0, 0, -2), (0, 0, 6), 7, 24)
    result = verify(m.buffers()[0], scale=(1.2, 0.9, 1))
    w, d, h = result["sizeM"]
    assert h == 7.82 and w * d > 94
    assert result["originM"][2] == -1.96
    assert result["entrance"] and result["entranceDepthM"] > 1.22
    assert np.hypot(w / 2 / 1.2, d / 2 / 0.9) < 7


def test_substantial_rectangular_courtyard_cannot_be_used_as_a_floor():
    outside = mf.Manifold.cube((14, 14, 6))
    hole = mf.Manifold.cube((8, 8, 7)).translate((3, 3, -0.5))
    model = (outside - hole).to_mesh64()
    m = Mesh()
    m.add("stone", model.vert_properties[:, :3], model.tri_verts)
    assert measure(m.buffers()[0], purpose="庭院式美术馆") is None


def test_open_shelter_and_outdoor_objects_cannot_become_a_building():
    pavilion = building(
        ((0, 0, 0.10), (12, 12, 0.20)),
        ((0, 0, 5), (12, 12, 0.36)),
        *[((x, y, 2.5), (0.42, 0.42, 5)) for x in (-5, 5) for y in (-5, 5)],
    )
    assert measure(pavilion, purpose="车站候车厅") is None
    monolith = building(((0, 0, 4), (12, 12, 8)))
    for label in (
        "露天市场",
        "院墙残破拱门",
        "凉亭与楼梯",
        "图书馆模型道具",
        "钢结构桥墩",
    ):
        assert measure(monolith, purpose=label) is None


def design(**kw):
    row = dict(
        sizeM=[15, 13, 13],
        signature="oak",
        feature="有外挑斜屋顶的木质主楼",
        grouping="rows",
        objects=[],
        intensity=1,
    )
    return creative.details(dict(row, **kw), {})


def test_design_reserves_floors_only_for_its_own_building():
    row = design(levels=3, pitchM=3.4)
    plan = creative.envelope_plan(dict(purpose="六层住宅"), row, "六层住宅和十二层酒店")
    assert row["levels"] == plan["levels"] == 6
    assert plan["mainSizeM"][2] >= 3.4 * 6 + 0.18
    assert row["sizeM"][2] > plan["mainSizeM"][2]
    assert plan["front"] == "-Y" and plan["windowBandM"] == [1, 2.46]
    fixed = design()
    creative.envelope_plan(dict(purpose="六层住宅"), fixed, "住宅总高13米")
    assert fixed["sizeM"] == [15, 13, 13]
    assert creative.envelope_plan(dict(purpose="露天市场"), design(), "") is None
    assert (
        creative.envelope_plan(dict(purpose="木屋"), design(levels=0, pitchM=0), "")
        is None
    )


def test_replay_includes_metric_window_bands_and_verified_story_count():
    row = design(levels=3, pitchM=3.4)
    district = dict(purpose="三层住宅")
    plan = creative.envelope_plan(district, row, "")

    class Builder:
        def ask(self, *args, **kw):
            return dict(
                form="building",
                feature="有烟囱的木屋",
                parts=[
                    "box stone 50 50 1 100 100 2",
                    "box oak 50 50 41 90 88 82",
                    "gable red 50 50 91 94 90 18",
                    "box stone 80 58 76 8 6 40",
                ],
            )

    context = dict(sizeM=row["sizeM"], purpose=district["purpose"], envelopePlan=plan)
    m, size, record = bespoke.generate(Builder(), None, context)
    assert record["interiorFit"] and record["attempts"] == 1
    assert record["envelopePlan"] == plan
    replay, replay_size = bespoke.restore(record)
    assert size == replay_size and replay.buffers()[0] == m.buffers()[0]
    room = envelope(record)
    assert room["recommended"] == 3
    pitch = room["sizeM"][2] / 3
    panes = [(min(v[:, 2]), max(v[:, 2])) for v, _, _ in m.blocks["warm_window"]]
    for j in range(3):
        base = room["originM"][2] + j * pitch
        assert any(
            np.allclose([a, b], np.array(plan["windowBandM"]) + base, atol=0.02)
            for a, b in panes
        )
    broken = deepcopy(record)
    broken["envelopePlan"]["levels"] = -4
    with pytest.raises(Invalid):
        bespoke.restore(broken)


def test_slight_height_difference_does_not_erase_the_wing_or_fill_a_gap():
    mesh = building(((0, 0, 5.01), (18, 12, 10)), ((8, 3, 1), (3, 3, 2)))
    room = verify(mesh, text="三层")
    assert room["originM"][2] == 0.05
    assert room["recommended"] == 3
    suspended = building(((0, 0, 6), (18, 12, 10)), ((8, 3, 1), (3, 3, 2)))
    assert measure(suspended, purpose="工坊") is None


def test_alternative_spellings_share_canonical_checks():
    assert bespoke._parse("profile steel 50 76 [[0,78],[76,78],[76,100],[0,86]]") == [
        "profile",
        "steel",
        50,
        76,
        [[0, 78], [76, 78], [76, 100], [0, 86]],
    ]
    assert bespoke._parse("cylinder brick 50 50 30 75 60") == bespoke._parse(
        ["cylinder", "brick", 50, 50, 30, 75, 75, 60]
    )
    assert bespoke._parse("cylinder stone 10 50 5 8 10 x 4 20") == [
        "cylinder",
        "stone",
        10,
        50,
        5,
        8,
        8,
        10,
        ["x", 4, 20],
    ]
    for invalid in (
        "profile steel 50 40 [[0,0],[200,0],[0,10]]",
        "profile steel 50 40 [[0,0],[1,0],[1,0]]",
        "profile steel 50 40 [[0,0],null,[1,0]]",
        "profile steel 50 40 [[0,0],[1,0],[0,1]] trailing",
        "cylinder stone 50 50 3 -5 10",
        "cylinder stone 50 50 3 5 10 x 40 1",
    ):
        with pytest.raises(Invalid):
            bespoke._parse(invalid)


def test_alley_does_not_accept_a_rail_across_the_passage():
    m = Mesh()
    m.box("stone", (0, 0, 0.08), (8, 18, 0.16))
    m.box("brick", (3, 0, 2), (2, 18, 4))
    bespoke._clear_lane(m, [8, 18, 4])
    m.box("steel", (0, -8, 0.55), (8, 0.12, 0.04))
    with pytest.raises(Invalid, match="街巷"):
        bespoke._clear_lane(m, [8, 18, 4])


@pytest.mark.parametrize(
    "purpose,size,roof",
    [
        ("锯齿顶工坊", [28, 18, 11], "profile"),
        ("圆形天文馆", [24, 24, 14], "dome"),
        ("四层住宅", [32, 16, 18], "gable"),
        ("步行巷道，串联工坊与学校", [8, 10, 5.5], None),
    ],
)
def test_substitute_preserves_site_type_even_with_doors_and_windows_in_brief(
    purpose, size, roof
):
    class Failed:
        def ask(self, *args, **kwargs):
            raise Invalid("模型响应被截断")

    row = design(sizeM=size, levels=1, feature="双扇玻璃门和窗")
    plan = creative.envelope_plan(dict(purpose=purpose), row, "")
    context = dict(
        purpose=purpose + " · " + row["feature"],
        sizeM=row["sizeM"],
        palette=["brick"],
        envelopePlan=plan,
    )
    m, _, record = bespoke.generate(Failed(), None, context)
    assert record["fallback"] and record["attempts"] == 2
    assert bespoke.restore(record)[0].buffers()[0] == m.buffers()[0]
    room = envelope(record)
    if roof:
        assert record["form"] == "building" and record["interiorFit"]
        assert room["entrance"] and room["recommended"] == plan["levels"]
        assert any(op[0] == roof for op in record["ops"])
    else:
        assert record["form"] == "structure" and not room and not plan
        corridor = mf.Manifold.cube((2, size[1], 2)).translate((-1, -size[1] / 2, 0.18))
        mesh = m.buffers()[0]
        for group in solids(mesh, np.reshape(mesh["positions"], (-1, 3))):
            assert (corridor ^ group).is_empty()
