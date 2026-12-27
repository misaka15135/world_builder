"""Infill-1. Measured WIR interior checks, local ENU metres."""

from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import manifold3d as mf
import numpy as np
import pytest

from wb import architecture, components, inherited, interiors, retrofit, static_building
from wb.common import Invalid
from wb.composition.surfaces import project_uv
from wb.game_map import plan
from wb.game_map.buildings import building
from wb.geometry import Asset, validate_mesh
from wb.scene import matrix, solids, trs


def source():
    prototype, _ = building("shop", 0)
    raw, slots = prototype.pack("shop_0", "game")
    asset = Asset(dict(raw.mesh, uv0=project_uv(raw.mesh)), raw.tool, {})
    obj = dict(
        id="store",
        name="小店",
        kind="item_shop",
        assetRef=asset.id,
        parentId=None,
        geometry={"type": "instance"},
        materialSlots=slots,
        transform=dict(trs([50, 74, 0], 1.1), scale=[0.91, 0.91, 0.83]),
    )
    data = dict(rootId=obj["id"], settings=dict(generator="GameMap-1"), objects=[obj])
    return obj, data, asset


def test_offer_is_instance_specific_and_measurements_match_the_cut():
    obj, data, asset = source()
    old = deepcopy(data)
    rows = [dict(obj)]
    snap = dict(
        objects=[
            dict(
                objectId="store",
                worldMatrix=matrix(obj["transform"]).flatten("F").tolist(),
            )
        ]
    )
    retrofit.offers(SimpleNamespace(data=data, assets={asset.id: asset}), rows, snap)
    assert data == old
    offer = rows[0]["interiorOffer"]
    assert offer["available"] and offer["levels"] == [1] and offer["entrance"]
    _, metric, before = static_building.envelope(data, obj, asset)
    meta, layers = inherited.carve(data, obj, asset, metric, "给这个小店设计内部")
    assert meta["coreM"] == offer["coreM"]
    info = meta["infill"]
    assert abs(info["doorX"]) > 1
    rec = dict(sizeM=meta["coreM"], plan=dict(levels=1))
    layers.extend(retrofit.lining(rec, info))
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
    joined, slots = inherited.join(core, [], rec, meta, layers)
    vertices = validate_mesh(joined.mesh, len(slots))
    assert len(joined.mesh["uv0"]) == len(vertices) * 2
    lo, hi = np.asarray(info["doorM"])
    lo[2] = 0.16
    portal = mf.Manifold.cube(hi - lo - 0.002).translate(lo + 0.001)
    assert all((portal ^ part).is_empty() for part in solids(joined.mesh, vertices))
    upgraded = dict(
        obj, transform=metric, geometry=dict(architecture=rec), materialSlots=slots
    )
    static_building.verify(
        before,
        static_building.envelope(dict(data, objects=[upgraded]), upgraded, joined)[2],
    )
    again, colors = inherited.carry(upgraded, joined, {}, core, [])
    assert joined.id == again.id and colors == slots
    assert data == old


def test_explicit_floor_overflow_or_door_lock_preserves_existing_instance():
    o, s, a = source()
    scale = o["transform"]["scale"]
    with pytest.raises(Invalid, match="可选层数"):
        retrofit.map_room(s, o, a, scale, "请生成三层的内部")
    assert not retrofit.map_room(s, o, a, scale, "帮我设计内部，不要打通外墙")[
        "entrance"
    ]
    assert retrofit.levels([3.7, 4.04, 2.80]) == [1]
    assert not retrofit.levels([3.7, 4.03, 2.80])
    assert not retrofit.levels([3.7, 4.04, 2.79])


def test_single_storey_scope():
    assert retrofit.redesign_level("把二楼改成图书阅览室，其他楼层不动") == 2
    assert retrofit.redesign_level("改成实验室", "level4") == 4
    assert not retrofit.redesign_level("把二楼的桌子改成木质")
    assert not retrofit.redesign_level("二楼地板改成胡桃木", "level2")
    assert not retrofit.redesign_level("改成办公室", "level1/room2")
    with pytest.raises(Invalid, match="选中楼层"):
        retrofit.redesign_level("把二楼改成办公室", "level1")


def test_compact_layout_keeps_requested_items_without_merging_named_rooms():
    bounds = [-3.18, -1.01, 3.18, 1.87]
    spec = dict(
        level=1,
        north=[
            [
                "寝居",
                2,
                "oak",
                "perimeter",
                ["bed", "locker", "lounge", "kitchen", "dining"],
                [1] * 5,
                "open",
            ]
        ],
        south=[],
    )
    needs = [dict(kit=k, anchor="any", level=1) for k in ("bed", "locker")]
    study = dict(requirements=needs, technology="traditional")
    limits = dict(maxRooms=1)
    locked = dict(study, spaces=[dict(name=n, level=1) for n in ("休息区", "库房")])
    assert retrofit.levels([6.66, 4.16, 3.01]) == [1]
    assert interiors.compact_room(spec, 1, locked, limits) == spec
    adjusted = interiors.compact_room(spec, 1, study, limits)
    room = interiors.divide(1, "木屋", adjusted, bounds, study)[0]
    room.update(compactEntry=True, anchors=[["bed", "any"], ["locker", "any"]])
    assert room["opening"] == "door"
    assert {k for k, *_ in interiors.groups(room, 16)} >= {"bed", "locker"}


def test_fill_uses_reachable_equipment_while_honoring_explicit_counts():
    r = dict(
        boundsM=[-8, -6, 8, 7],
        fixture="reception",
        suite=["waitingBench"],
        arrangement="perimeter",
        placement=interiors.VERSION,
        northDoor=False,
        quantities=[1, 2],
    )
    interiors.fit_activity(
        r, dict(requirements=[dict(level=1, exact=True)]), 1, "只放两组等候座椅"
    )
    assert r["quantities"] == [1, 2]
    interiors.fit_activity(r, {}, 1, "作为公共候车厅")
    count = Counter(k for k, *_ in interiors.groups(r, 16))
    assert count["reception"] == 1 and count["waitingBench"] > 2


@pytest.mark.parametrize("north", [False, True])
@pytest.mark.parametrize(
    "kits",
    [
        {"archive": 2, "reading": 2},
        {"waitingBench": 3, "reception": 1, "ticketBooth": 1},
        {"workbench": 2, "storageRack": 2},
    ],
)
def test_optional_density_preserves_the_aisle_and_usable_faces(north, kits):
    from wb.interior_design import accessible
    from wb.room_relations import footprint

    room = dict(
        boundsM=[-9.5, -5.9, 6.5, 7.4],
        fixture=next(iter(kits)),
        suite=list(kits)[1:],
        arrangement="perimeter",
        placement=interiors.VERSION,
        northDoor=north,
        quantities=list(kits.values()),
    )
    interiors.fit_activity(room, {}, 1, "公共活动空间")
    rows = interiors.groups(room, 16)
    assert Counter(k for k, *_ in rows) > Counter(kits)
    assert len(rows) == sum(room["quantities"])
    boxes = [
        footprint((k, x + 9.5, 7.4 - y if north else y + 5.9, t)) for k, x, y, t in rows
    ]
    assert accessible(16, 13.3, boxes)
    for (l, f, r, t), kind, turn in boxes:
        assert 0 < l < r < 16 and 0 < f < t < 13.3
        if kind in ("archive", "storageRack"):
            assert 13.3 - t <= 0.4
        else:
            assert r <= 7.13 or l >= 8.87
            if kind == "waitingBench":
                assert turn == 2
            if kind == "reading":
                assert l > 1 and r < 15


def test_infill_does_not_subtract_an_extra_roof_or_wall():
    p = dict(
        levels=1,
        bays=1,
        sides=1,
        door=True,
        windows=False,
        trim="none",
        roof="flat",
        wall="stone",
        accent="oak",
        roofColor="slate",
        floor="oak",
        stairs="west",
        rooms=["hall"],
    )
    assert architecture.validate(p, [6.66, 4.16, 3.01], infill=True) == 3.01
    with pytest.raises(Invalid):
        architecture.validate(p, [6.66, 4.16, 3.01])


def test_dry_site_gives_a_specific_height_correction():
    p = dict(theme="harbor", water="dry")
    site = dict(layout="bend", entry="east", seed=19, skew=0.6, riseM=18)
    with pytest.raises(Invalid, match="riseM"):
        plan.site(p, site)
    assert plan.site(p, dict(site, riseM=7))["wave"] == [0] * 7
