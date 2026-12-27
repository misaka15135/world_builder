"""MapRoom-1 checks in scaled WIR metres. No live projects or models required."""

import copy

import manifold3d as mf
import numpy as np
import pytest

from wb.common import Invalid, canonical
from wb.game_map import bespoke, bespoke_rooms
from wb.scene import solids

HALL = [
    "box stone 50 50 3 100 100 6",
    "box oak 42 51 39 72 74 68",
    "gable red 42 51 86 80 80 28",
    "box stone 87 51 20 18 24 32",
]
BAY = [
    "box stone 50 50 5 100 100 10",
    "box stone 50 50 90 96 96 10",
    "box orange 50 12 46 88 6 80",
    "box orange 50 88 46 88 6 80",
    "box orange 22 50 46 8 78 80 x 3 28",
    "gable white 50 50 96 96 96 8",
]


def _model(
    parts=HALL, size=(18, 14, 12), *, legacy=False, form="building", purpose="磨坊"
):
    size = list(size)
    m, ops, changes, count, key = bespoke._compile(
        parts, size, "legacy" if legacy else form
    )
    record = dict(
        version="MapBespoke-1" if legacy else "MapBespoke-2",
        purpose=purpose,
        feature="临街主体",
        materials=list(m.blocks),
        sizeM=size,
        triangles=count,
        ops=ops,
        meshId=key,
        adjustments=changes,
    )
    if not legacy:
        record["form"] = form
    return m, record


def _check_cut(mesh, scale, room):
    positions = np.reshape(mesh["positions"], (-1, 3)) * scale
    size = np.array(room["sizeM"])
    center = np.array(room["originM"])
    cut = mf.Manifold.cube(size + 0.02).translate(center - size * [0.5, 0.5, 0] - 0.01)
    remainder = cut
    for group in solids(mesh, positions):
        for body in group.decompose():
            hollow = body - cut
            assert hollow.status() == mf.Error.NoError
            assert (hollow ^ cut).volume() == pytest.approx(0, abs=1e-7)
            remainder = remainder - body
    assert remainder.status() == mf.Error.NoError
    if room["cavity"] == "solid":
        assert remainder.is_empty()
    else:
        assert remainder.volume() == pytest.approx(cut.volume())


@pytest.mark.parametrize("legacy", [True, False])
def test_measures_the_occupied_wing_not_the_site_or_rooftop(legacy):
    m, r = _model(legacy=legacy)
    asset, _ = m.pack("zone1_0", "game")
    original = canonical(r)
    scale = np.array([1.35, 0.88, 1.2])
    room = bespoke_rooms.envelope(r, scale, mesh=asset.mesh)
    assert room == bespoke_rooms.envelope(r, scale)
    assert canonical(r) == original
    assert canonical(room)
    assert room["front"] == "-Y" and room["host"] == "oak"
    assert room["originM"][0] < -1 and room["originM"][2] == 0.04
    assert room["recommended"] >= 2 and not room["compact"]
    assert 14 < room["sizeM"][0] < 19
    assert 7.5 < room["sizeM"][1] < 10
    assert room["sizeM"][2] < 12
    _check_cut(asset.mesh, scale, room)


def test_small_house_single_floor_and_unusable_after_rescaling():
    _, r = _model(size=(6.7, 6.0, 4.6), legacy=True)
    room = bespoke_rooms.envelope(r)
    assert room["compact"] and room["recommended"] == 1
    assert bespoke_rooms.envelope(r, [1, 1, 0.7]) is None
    assert bespoke_rooms.envelope(r, [1, 0.6, 1]) is None


def test_two_covered_workshop_bays_are_not_merged_through_a_dividing_wall():
    m, r = _model(BAY, (42, 30, 14), legacy=True, purpose="橙色门架维修库")
    room = bespoke_rooms.envelope(r)
    assert room["cavity"] == "enclosedBay"
    assert room["sizeM"] == pytest.approx([8.12, 20.72, 10.32])
    assert abs(room["originM"][0]) == pytest.approx(5.88)
    assert room["originM"][2] == pytest.approx(1.44)
    assert room["recommended"] == 1 and not room["entrance"]
    _check_cut(m.buffers()[0], np.ones(3), room)
    # A missing rear wall leaves both bays open. An exposed frame must not
    # pass as a sealed building, even when its stated purpose is a workshop.
    _, open_frame = _model(
        BAY[:3] + BAY[4:], (42, 30, 14), legacy=True, purpose="维修库"
    )
    assert bespoke_rooms.envelope(open_frame) is None


@pytest.mark.parametrize(
    "purpose,form",
    [
        ("溪边磨坊", "object"),
        ("瞭望塔", "structure"),
        ("开阔跑道，通往飞机库", "building"),
        ("跨溪石拱桥与渡口，连接磨坊与修道院主路", "auto"),
        ("石拱门，外有楼房", "auto"),
        ("大型储罐能源站，配泵房", "auto"),
        ("Monument near a church", "auto"),
        ("院墙残破拱门", "building"),
        ("室外旋转楼梯", "building"),
    ],
)
def test_purpose_cannot_be_borrowed_from_a_nearby_building(purpose, form):
    _, r = _model(legacy=form == "auto", form=form, purpose=purpose)
    assert bespoke_rooms.envelope(r) is None


def test_entry_needs_a_clear_south_approach():
    low_base = [
        HALL[0].replace("3 100 100 6", "0.75 100 100 1.5"),
        "box oak 42 51 37 72 74 72",
        *HALL[2:],
    ]
    _, r = _model(low_base, legacy=True)
    room = bespoke_rooms.envelope(r)
    assert room["entrance"] and room["entranceDepthM"] == pytest.approx(0.14)
    parts = [*low_base, "box oak 42 3 23 10 6 46"]
    _, blocked = _model(parts, legacy=True)
    room = bespoke_rooms.envelope(blocked)
    assert not room["entrance"] and "entranceDepthM" not in room


def test_lookup_binds_game_uv_mesh_to_the_selected_zone_and_detects_edits():
    m, r = _model()
    asset, slots = m.pack("zone1_0", "game")
    obj = dict(
        id="item_zone1_0001",
        kind="item_zone1",
        name="改名后",
        assetRef=asset.id,
        materialSlots=slots,
    )
    zones = dict(zone1=dict(model=r, anchor="zone1"))
    data = dict(
        settings=dict(
            generator="GameMap-1", parametric=dict(version="GameMap-1", zones=zones)
        )
    )
    assert bespoke_rooms.lookup(data, obj, asset) == r
    assert bespoke_rooms.lookup(data, dict(obj, kind="item_zone2"), asset) is None
    assert bespoke_rooms.lookup(data, dict(obj, assetRef="another"), asset) is None
    edited = copy.deepcopy(asset.mesh)
    edited["positions"][0] += 0.02
    assert bespoke_rooms.envelope(r, mesh=edited) is None
    assert bespoke_rooms.envelope(dict(r, sizeM=[18, 16, 12]), mesh=asset.mesh) is None
    assert bespoke_rooms.envelope(dict(r, version="unknown"), mesh=asset.mesh) is None
    for bad in ([1, 0, 1], [1, 1, -1], [1, np.inf, 1]):
        assert bespoke_rooms.envelope(r, bad) is None


class Session:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []
        self.warnings = []

    def ask(self, role, action, guide, ctx, task, retry):
        assert not retry
        self.calls.append(ctx)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


NARROW = dict(
    form="building",
    feature="首稿尖顶",
    parts=[
        "box stone 50 50 3 100 100 6",
        "box oak 50 50 39 20 24 68",
        "gable red 50 50 86 24 29 28",
        "box stone 64 50 20 12 20 32",
    ],
)
BRIEF = dict(sizeM=[12, 10, 7], purpose="山谷石木磨坊")


def test_habitable_first_floor_recovery_stays_within_two_calls():
    run = Session(NARROW, dict(form="building", parts=HALL, feature="成稿主厅"))
    _, _, r = bespoke.generate(run, "test", BRIEF)
    assert r["attempts"] == len(run.calls) == 2
    assert r["interiorFit"] and not r["fallback"]
    assert r["feature"] == "成稿主厅" and bespoke_rooms.envelope(r)
    assert "[50, 60, 50]" in run.calls[1]["correction"]
    assert run.calls[1]["priorParts"]


@pytest.mark.parametrize(
    "response", [NARROW, dict(parts=[]), Invalid("模型响应被截断")]
)
def test_failed_optional_repair_preserves_verified_design(response):
    run = Session(NARROW, response)
    mesh, _, r = bespoke.generate(run, "test", BRIEF)
    assert not r["interiorFit"] and not r["fallback"] and r["source"] == "agent"
    assert r["attempts"] == len(run.calls) == 2 and run.warnings
    assert r["feature"] == NARROW["feature"]
    assert bespoke.restore(r)[0].buffers() == mesh.buffers()


def test_repair_preserves_transport_and_cancellation_errors():
    with pytest.raises(Invalid, match="任务已取消"):
        bespoke.generate(Session(NARROW, Invalid("任务已取消")), "test", BRIEF)


@pytest.mark.parametrize(
    "purpose", ["院墙残破拱门", "木质观测塔架", "仓库遗迹", "河畔石桥"]
)
def test_no_occupancy_retry_for_open_landmarks(purpose):
    run = Session(NARROW)
    _, _, r = bespoke.generate(run, "test", dict(BRIEF, purpose=purpose))
    assert len(run.calls) == 1 and "interiorFit" not in r
