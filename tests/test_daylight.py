"""Daylight-1. Test the finished WIR in local ENU metres, including occlusion."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_infill import source
from wb import (
    components,
    daylight,
    inherited,
    interiors,
    relight,
    room_finish,
    static_building,
)
from wb.composition.flow import propose
from wb.game_map import bespoke_rooms
from wb.geometry import Asset, validate_mesh
from wb.scene import solids
from wb.tasks import Scheduler


def test_explicit_typical_storey_keeps_its_service_use():
    class Planner:
        ready = True

        def request(self, role, action, guide, ctx, receipt):
            assert action == "delegate"
            return dict(
                purpose="研究中心",
                floors=[
                    dict(name=n, theme="hall")
                    for n in ("接待", "实验与准备标准层", "实验与准备标准层")
                ],
            )

    run = Scheduler(Planner(), {})
    task = run.delegate(None, "研究中心", ["a"], "site")
    program = interiors.programme(
        run,
        propose,
        task,
        "按原功能设计内部",
        dict(name="研究中心", size=[18, 20, 12]),
        dict(levels=3, stairs="east"),
        4,
    )
    assert program["floors"][1] == program["floors"][2]
    assert len(run.calls) == 1


def test_soft_finish_fits_clear_floor_only_and_replays_older_recipe():
    def furnish(version, obstacle=False, omit=False):
        cells = []

        def box(tag, color, *p):
            cells.append(["level1", tag, color, *p])

        model = SimpleNamespace(
            index=SimpleNamespace(unit="room"),
            pitch=3.8,
            size=[9, 9, 3.8],
            cells=cells,
            cell_limit=1500,
            box=box,
        )
        if obstacle:
            box("table", "oak", 0, 0, 0.25, 3, 3, 0.5)
        room_finish.furnish(
            model,
            dict(
                boundsM=[-4, -4, 4, 4],
                fixture="bed",
                finishVersion=version,
                omitAutoRug=omit,
            ),
            0,
            0,
        )
        assert model.index.unit == "room"
        return [r[1] for r in cells]

    assert "carpet" in furnish("RoomFinish-2")
    assert "carpet" not in furnish("RoomFinish-2", obstacle=True)
    assert "carpet" not in furnish("RoomFinish-2", omit=True)
    assert "carpet" not in furnish("RoomFinish-1")


def test_continuous_low_porch_can_be_cut_but_not_an_obstacle():
    def gate(height, gap=0):
        faces = [
            ("wall", None, np.array([-7, -5.4, 0]), np.array([7, 5.4, 8])),
            ("stone", None, np.array([-2, -7.2, 0]), np.array([2, -5.4 - gap, height])),
        ]
        return bespoke_rooms._door(faces, [0, 0, 0.04], [13, 10, 7.8], [])

    assert gate(0.44)["entranceDepthM"] == pytest.approx(2.2)
    assert not gate(1.25)
    assert not gate(0.44, 0.4)


def test_storey_replan_clears_tall_storage_without_moving_anchored_furniture():
    room = dict(boundsM=[-5, -5, 5, 5], northDoor=False)
    poses = [["archive", 4.5, 1, -1], ["desk", -2, 1, 0]]
    windows = [["east", 5, 1, 1.8]]
    moved = daylight.clear_shelves(room, poses, windows)
    assert moved[0][1] < 4.1
    assert moved[1] == poses[1] and poses[0][1] == 4.5
    room["anchors"] = [["archive", "east"]]
    assert daylight.clear_shelves(room, poses, windows) == poses


def test_initial_view_prefers_occupied_room_to_large_service_bay():
    from wb.retrofit import walking

    recipe = dict(
        infill=True,
        retained=dict(infill=dict(entrance=True)),
        sizeM=[12, 12, 4],
        plan=dict(levels=1),
        evidence=dict(pitchM=4),
        subdivision=dict(
            level1=[
                dict(fixture="washroom", boundsM=[-5, -5, 5, -1]),
                dict(fixture="lounge", boundsM=[-4, 1, 0, 5]),
            ]
        ),
    )
    room = walking(dict(geometry=dict(architecture=recipe)))["interior"]
    assert room["entriesM"][0] == [[-2, 1, 1], [0, -5, 1]]


def test_windows_cut_all_wall_layers_and_have_transparent_sightlines():
    obj, data, asset = source()
    unchanged = deepcopy(data)
    _, metric, before = static_building.envelope(data, obj, asset)
    text = "增加自然采光"
    faces = []
    meta, _ = inherited.carve(data, obj, asset, metric, text, None, faces)
    room = meta["infill"]
    room["daylight"] = daylight.schedule(faces, room, text)
    assert room["daylight"]["facades"]
    assert not daylight.schedule(faces, room, "不要打通外墙")["facades"]
    recipe = dict(sizeM=meta["coreM"], plan=dict(levels=1, floor="oak"))
    core = Asset(
        dict(
            positions=[],
            indices=[],
            normals=[],
            parts=[],
            components=dict(nodes=[], spans={}, version=components.VERSION),
        ),
        "fixture",
        {},
    )
    windows = daylight.layout(faces, room, recipe, core.mesh)
    assert len(windows) >= 2
    room["windowsM"] = windows
    _, layers = inherited.carve(data, obj, asset, metric, text, windows=windows)
    layers.extend(daylight.lining(recipe, room))
    joined, slots = inherited.join(core, [], recipe, meta, layers)
    vertices = validate_mesh(joined.mesh, len(slots))
    assert all(not s.is_empty() for s in solids(joined.mesh, vertices))
    check = daylight.audit(joined.mesh, slots, windows)
    assert check["clear"] == check["windows"] == len(windows)
    assert check["byLevel"] == {"1": len(windows)}
    assert all(1 <= w["clearRays"] <= 3 for w in windows)
    opaque = ["oak" if c in daylight.GLAZING else c for c in slots]
    assert daylight.audit(joined.mesh, opaque, deepcopy(windows))["clear"] == 0
    upgraded = dict(
        obj, transform=metric, geometry=dict(architecture=recipe), materialSlots=slots
    )
    static_building.verify(
        before,
        static_building.envelope(dict(data, objects=[upgraded]), upgraded, joined)[2],
    )
    assert data == unchanged


@pytest.mark.parametrize(
    "intent", ["不要打通外墙", "禁止开窗", "不改动门窗", "无窗", "no windows"]
)
def test_relight_respects_sealed_walls_and_scope(intent):
    room = dict(selected=2)
    recipe = dict(retained=dict(infill=room))
    assert relight.requested(recipe, "加上能看出去的窗户")
    assert relight.requested(recipe, "补窗，保留家具", "retained")
    assert not relight.requested(recipe, intent + "，改善采光")
    assert not relight.requested(recipe, "补窗", "level1/room2")
    assert not relight.requested(recipe, "重新设计二楼并增加自然采光")
    room["windowsM"] = [{"level": 1}]
    assert not relight.requested(recipe, "补窗")
