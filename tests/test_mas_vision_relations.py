"""VisionRelations-1. Two local WIR instances in ENU metres, no model or service."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_architecture import BASE
from wb import architecture, content_evidence, geometry
from wb import vision_relations as relations
from wb.common import Invalid, canonical

ROOM = "level1/room1"
ONE, TWO = ROOM + "/desk1", ROOM + "/desk2"


@pytest.fixture(scope="module")
def built():
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    room = dict(id=ROOM, name="内部名称")
    c = architecture.Construction(
        dict(BASE, levels=1, rooms=["hall"], roof="flat"),
        [16, 13, 4.2],
        sheltered=True,
        subdivision={"level1": [room]},
    )
    c.layer = c.index.floor = "level1"
    c.index.start_room(room)
    for x in (-1, 1):
        c.index.item("desk")
        # Same shape label below and above. Only the upper pair has its own instance.
        c.box("panel", "oak", x, 0, 0.95, 1.4, 1, 0.1)
        c.box("case", "oak", x, 0, 0.45, 0.6, 0.6, 0.9)
        c.box("handle", "brass", x, -0.33, 0.49, 0.2, 0.06, 0.08)
        c.index.unit = c.index.numbered(c.index.unit, "portable")
        c.box("case", "oak", x, 0, 1.12, 0.42, 0.38, 0.24)
        c.box("handle", "brass", x, 0, 1.28, 0.2, 0.06, 0.08)
    c.room_parts[ROOM] = list(range(len(c.cells)))
    return (c, *architecture.realize(c, geometry.BlenderBuilder(exe), lambda: True))


def inspect(built, group=ONE, images=False):
    c, asset = built[:2]
    paths = [c.index.paths[i] for i in c.index.members(group)]
    views, frames = {}, {}
    if images:
        cameras = dict(private=[[0, -3, 1.4], [0, 0, 0.8], 76])
        raw, frames = content_evidence.frames(built, paths[0], cameras, paths[1:])
        views = {
            k: dict(cameraMdeg=v["cameraMdeg"], imageHash=v["hash"])
            for k, v in raw.items()
        }
    return relations.Survey(
        built, group, views, frames, asset_hash=asset.id, paths=paths
    )


def query(s, a, b, **kwargs):
    return dict(ticket=s.packet()["ticket"], part=a, reference=b, **kwargs)


def test_support_side_same_assembly_and_motion_are_distinct(built):
    s = inspect(built)
    packet = s.packet()
    assert not packet["views"]
    for word in ("desk", "handle", "level1", "内部名称", "portable", "brass"):
        assert word.encode() not in canonical(packet)
    lower = s.resolve(built, ONE, query(s, 3, 1))
    assert lower["zFromReferenceTopM"] == [-0.55, -0.47]
    assert lower["directOn"] == [] and lower["contact"] is None
    assert lower["sameAssembly"] is None
    side = s.resolve(built, ONE, query(s, 3, 2))
    assert side["contact"][:3] == [3, 2, "Y"] and side["contact"][3] > 0
    upper = s.resolve(built, ONE, query(s, 4, 1))
    assert upper["zFromReferenceTopM"] == [0, 0.24] and upper["directOn"] == [1]
    assert upper["contact"][:3] == [1, 4, "Z"] and upper["sameAssembly"] is False
    pair = s.resolve(built, ONE, query(s, 5, 4))
    assert pair["sameAssembly"] and pair["directOn"] == [4]
    for row in (lower, side, upper, pair):
        assert row["separation"] == row["fixed"] == "unknown"
        assert ROOM.encode() not in canonical(row)


def test_neighbor_cannot_lend_a_number_or_a_visible_pixel(built):
    s = inspect(built, images=True)
    other = inspect(built, TWO, images=True)
    assert s.ticket != other.ticket
    with pytest.raises(Invalid):
        other.resolve(built, TWO, query(s, 3, 1))
    with pytest.raises(Invalid):
        s.resolve(built, TWO, query(s, 3, 1))
    mask = s.masks["private"]
    for number, hit in [(3, 3), (5, 5), (0, None)]:
        y, x = np.argwhere(mask == number - 1)[0]
        row = s.resolve(built, ONE, query(s, 3, 1, view=1, xy=[int(x), int(y)]))
        assert row["point"]["hit"] == hit
        assert row["point"]["matched"] == (hit == 3)
    rect = row["views"][0]["rectPx"]
    assert rect and row["views"][0]["visiblePx"] > 0
    assert s.packet()["views"][0]["visible"][2][2] == rect
    assert b"private" not in canonical(s.packet())
    # Point at the other desk's identically named handle in the exact same frame.
    assert s.frames == other.frames
    y, x = np.argwhere(other.masks["private"] == 2)[0]
    point = s.resolve(built, ONE, query(s, 3, 1, view=1, xy=[int(x), int(y)]))["point"]
    assert point["otherGroup"] and not point["matched"] and point["hit"] is None
    assert TWO.encode() not in canonical(point)


@pytest.mark.parametrize(
    "case",
    [
        "cells",
        "paths",
        "owner",
        "pixels",
        "camera",
        "mesh",
        "id",
        "number",
        "subdivision",
        "roomParts",
    ],
)
def test_reject_stale_or_invalid_binding_before_emitting_any_receipt(built, case):
    local = deepcopy(built)
    c, a = local[:2]
    s = inspect(local, images=True)
    request = query(s, 3, 1)
    if case == "cells":
        c.cells[1][2] = "maple"
    elif case == "paths":
        c.index.paths[1], c.index.paths[2] = c.index.paths[2], c.index.paths[1]
    elif case == "owner":
        c.index.nodes[c.index.paths[2]]["parentId"] = TWO
    elif case == "pixels":
        s.frames["private"] += b"x"
    elif case == "camera":
        s.views["private"]["cameraMdeg"][0][2] += 0.5
    elif case == "mesh":
        a.mesh["positions"][1] += 0.5
    elif case == "id":
        a.id = "stale"
    elif case == "number":
        request["part"] = True
    elif case == "subdivision":
        c.subdivision["level1"].clear()
    elif case == "roomParts":
        c.room_parts[ROOM].remove(2)
    with pytest.raises(Invalid):
        s.resolve(local, ONE, request)


def test_reject_wrong_image_and_altered_leaf_order_at_issue(built):
    s = inspect(built, images=True)
    with pytest.raises(Invalid):
        relations.Survey(
            built, ONE, s.views, {"private": b"wrong"}, asset_hash=built[1].id
        )
    with pytest.raises(Invalid):
        relations.Survey(
            built, ONE, {}, {}, asset_hash=built[1].id, paths=s.paths[::-1]
        )


def test_box_contact_without_a_shared_triangle_patch_does_not_prove_support():
    # Bounding rectangles overlap, actual triangular patches share only a line.
    lower = np.array([[[0, 0, 1], [1, 0, 1], [0, 1, 1]]], float)
    upper = np.array([[[1, 1, 1], [1, 0, 1], [0, 1, 1]]], float)
    meshes = {1: (None, lower), 2: (None, upper)}
    boxes = {1: [0, 0, 0, 1, 1, 1], 2: [0, 0, 1, 1, 1, 2]}
    assert content_evidence.contacts(boxes, 1) == [2]
    assert relations._contacts(meshes, boxes) == []
