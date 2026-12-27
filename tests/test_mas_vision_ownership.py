"""VisionRooms-3. WIR construction in local ENU metres, simulated Q, no images."""

from collections import Counter
from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_architecture import BASE
from tests.test_layout_trials import fixture
from tests.test_mas_vision_entry import TASK, Run, reply
from wb import components, vision_rooms
from wb.common import Invalid

FIRST, SECOND = "level1/room1", "level1/room2"


def building():
    floors, _ = fixture()
    floors["level1"][0]["workroom"] = dict(stores=[["stock", 0, 2]], lights=[[0, 2]])
    floors["level1"][1].update(fixture="fitness", arrangement="paired")
    c = components.restore(
        dict(
            plan=dict(BASE, levels=2, rooms=["hall", "empty"], roof="flat"),
            subdivision=floors,
            sizeM=[16, 13, 7.6],
        )
    )
    return c, SimpleNamespace(id="mesh")


def rows(c):
    return [
        dict(id=k, parts=dict(Counter(c.cells[i][1] for i in c.room_parts[k])))
        for k in (FIRST, SECOND)
    ]


def post(c, room):
    return next(i for i in c.room_parts[room] if c.cells[i][1] == "post")


def test_room_posts_and_handrails_keep_real_paths_but_not_shared_stair_counts():
    draft = building()
    c = draft[0]
    before = deepcopy((c.cells, c.room_parts, c.index.paths, c.index.nodes))
    data = rows(c)
    run = Run([reply(FIRST)], [reply(SECOND, status="conflict")])
    result = vision_rooms.recognize(run, TASK, data, built=draft)
    assert not result["ready"] and result["objections"][0]["id"] == SECOND
    assert run.calls == [data, data[1:]]
    assert data[0]["parts"]["post"] == 4 and data[0]["parts"]["opal"] == 1
    assert data[1]["parts"]["post"] == data[1]["parts"]["handrail"] == 2
    assert any("/taskLight1/" in path for path in c.index.paths)
    assert any("/pendant1/" in path for path in c.index.paths)
    links = result["linkedParts"]
    assert all(event["linkedParts"] == links for event in run.events)
    assert Counter(r["unit"] for r in links) == {
        FIRST + "/supply1": 4,
        SECOND + "/fitness1": 4,
    }
    for row in links:
        assert row["index"] in c.room_parts[row["room"]]
        assert row["path"] == c.index.paths[row["index"]]
        assert row["path"].startswith("structure/stairs/guards/level1/")
    assert before == (c.cells, c.room_parts, c.index.paths, c.index.nodes)


@pytest.mark.parametrize(
    "case",
    ["stairs", "swap", "fake", "local", "node", "cell", "stale", "container"],
)
def test_identical_counts_do_not_authorize_another_source(case):
    draft = building()
    c, asset = draft
    data = rows(c)
    i = post(c, FIRST)
    first, second = c.room_parts[FIRST], c.room_parts[SECOND]
    if case == "stairs":
        stair = c.index.paths.index("structure/stairs/guards/level1/post1")
        assert stair not in first + second
        first[first.index(i)] = stair
    elif case == "swap":
        j = post(c, SECOND)
        first[first.index(i)], second[second.index(j)] = j, i
    elif case == "fake":
        c.index.paths[i] = "structure/stairs/guards/level1/post999"
    elif case == "local":
        c.index.paths[i] = FIRST + "/supply1/post1"
    elif case == "node":
        c.index.nodes[c.index.paths[i]]["parentId"] = SECOND
    elif case == "cell":
        c.cells[i][2] = "oak"
    elif case == "stale":
        asset.id = "old"
    elif case == "container":
        c.room_parts[FIRST] = tuple(first)
    assert rows(c) == data
    run = Run()
    with pytest.raises(Invalid):
        vision_rooms.recognize(run, TASK, data, asset_hash="mesh", built=draft)
    assert not run.calls


def test_recheck_active_unit_after_q_even_if_counts_and_mesh_id_stay_equal():
    draft = building()
    c = draft[0]
    run = Run()

    def change_unit(*args, **kwargs):
        c.index.nodes[FIRST + "/supply1"]["parentId"] = SECOND
        return dict(uses=[reply(FIRST), reply(SECOND)])

    run.ask = change_unit
    with pytest.raises(Invalid, match="归属错误"):
        vision_rooms.recognize(run, TASK, rows(c), built=draft)
    assert not run.events


def test_local_lamp_with_an_invented_address_is_not_a_manifest_leaf():
    floors, build = fixture()
    c = build(floors)
    draft = c, SimpleNamespace(id="mesh")
    data = rows(c)
    assert "linkedParts" not in vision_rooms.draft_source(
        draft, vision_rooms.physical_rows(data), "mesh"
    )
    i = next(i for i in c.room_parts[FIRST] if c.cells[i][1] == "shade")
    c.index.paths[i] = FIRST + "/pendant999/shade1"
    run = Run()
    with pytest.raises(Invalid, match="归属错误"):
        vision_rooms.recognize(run, TASK, data, built=draft)
    assert not run.calls
