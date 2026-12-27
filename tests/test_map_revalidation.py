"""MapAccess-1 regression. WIR-C2 local ENU metres, no model or live assets."""

from collections import deque

import manifold3d as mf
import numpy as np
import pytest

from wb import scene
from wb.common import Invalid, canonical, decode
from wb.parametric.kit import Mesh, World
from wb.project import Project, content_hash


@pytest.fixture
def town(monkeypatch):
    monkeypatch.setattr(scene, "_clear_maps", deque(maxlen=3))
    w = World("校验地图", [320, 320, 20], "离线地面和地物")
    terrain = Mesh()
    terrain.box("stone", (160, 160, -0.5), (320, 320, 1))
    for i in range(288):
        terrain.box("white", (200 + i % 24, 220 + i // 24, 0.10), (0.42, 0.42, 0.2))
    w.define("tile", terrain)
    w.put("tile", [0, 0, 0], "world", kind="floor")
    w.group("yard", "可移动组")
    for name, color in (("unit", "steel"), ("moving", "oak")):
        m = Mesh()
        m.box(color, (0, 0, 0.5), (1, 1, 1))
        w.define(name, m)
    ids = [
        w.put(
            "unit" if i else "moving",
            [50 + i % 11 * 4, 50 + i // 11 * 4, 0],
            "world" if i else "yard",
            kind="item_house",
        )
        for i in range(110)
    ]
    p = [[10, 10, 0], [20, 10, 0], [20, 20, 0], [10, 20, 0], [10, 10, 0]]
    game = dict(
        version="GameMap-1",
        sizeM=[320, 320],
        theme="custom",
        name="地面",
        time="day",
        verticalProfileM=[[0, 0], [320, 0]],
        water=[],
        spawnM=p[0],
        roads=[dict(kind="street", widthM=4, pointsM=p)],
        routes=[
            dict(name="通路", id="loop", mode="walk", loop=True, lengthM=40, pointsM=p)
        ],
        places=[
            dict(
                id="square",
                name="会场",
                object=ids[2],
                pointM=p[0],
                lookAtM=[58, 50, 0.5],
            )
        ],
    )
    value = w.scene()
    value.data["settings"].update(gameMap=game, generator="GameMap-1")
    return value


def test_unchanged_geometry_reuses_only_closed_and_collision_proofs(town, monkeypatch):
    original = scene.solids
    calls = []

    def checked(*args):
        calls.append(1)
        return original(*args)

    monkeypatch.setattr(scene, "solids", checked)
    evidence = scene.SceneCheck().run(town)
    assert calls
    calls.clear()
    assert scene.SceneCheck().run(town) == evidence and not calls
    evidence["gameAccess"]["routes"][0]["stops"].clear()
    assert scene.SceneCheck().run(town)["gameAccess"]["routes"][0]["stops"]
    town.data["settings"]["gameMap"]["routes"][0]["lengthM"] = 48
    with pytest.raises(Invalid, match="路线长度"):
        scene.SceneCheck().run(town)


def test_independent_successes_never_certify_a_new_pair(town):
    objects = scene.table(town.data["objects"])
    a = objects["item_house_0001"]["transform"]["translationM"]
    b = objects["item_house_0002"]["transform"]["translationM"]
    a[0] = 52
    scene.SceneCheck().run(town)
    a[0], b[0] = 50, 52
    scene.SceneCheck().run(town)
    a[0] = 52
    with pytest.raises(scene.Conflict, match="COLLISION"):
        scene.SceneCheck().run(town)


def test_parent_pose_and_small_terrain_island_are_rechecked(town):
    scene.SceneCheck().run(town)
    outside = scene.table(town.data["objects"])["yard"]["transform"]
    outside["translationM"] = [150, 170, 0]
    with pytest.raises(scene.Conflict, match="COLLISION") as exc:
        scene.SceneCheck().run(town)
    assert "floor_0001" in exc.value.detail["objects"]


def test_same_asset_id_cannot_conceal_mutated_positions_or_open_facets(town):
    scene.SceneCheck().run(town)
    item = scene.table(town.data["objects"])["item_house_0001"]
    m = town.assets[item["assetRef"]].mesh
    m["positions"][::3] = [x + 4 for x in m["positions"][::3]]
    with pytest.raises(scene.Conflict, match="COLLISION"):
        scene.SceneCheck().run(town)
    m["positions"][::3] = [x - 4 for x in m["positions"][::3]]
    m["parts"][0]["count"] -= 3
    del m["indices"][-3:]
    with pytest.raises(Invalid, match="未闭合"):
        scene.SceneCheck().run(town)


def test_retained_geometry_has_bounded_history_and_rechecks_keep_clear(town):
    objects = scene.table(town.data["objects"])
    for x in range(42, 48):
        objects["item_house_0001"]["transform"]["translationM"][0] = x
        scene.SceneCheck().run(town)
    assert len(scene._clear_maps) == 3
    assert all(
        type(k) is bytes and len(k) == 32
        for entry in scene._clear_maps
        for keys in entry
        for k in keys
    )
    town.data["constraints"].append(
        dict(
            id="keep",
            type="keep_clear",
            required=True,
            frame="world",
            minM=[46, 49, 0.05],
            maxM=[48, 51, 1.5],
        )
    )
    with pytest.raises(scene.Conflict, match="CLEARANCE_CONFLICT"):
        scene.SceneCheck().run(town)


def test_terrain_index_never_culls_a_volume_inside_a_transformed_shell():
    solid = mf.Manifold.cube((24, 20, 12), center=True) - mf.Manifold.cube(
        (4, 8, 2), center=True
    )
    shell = solid.rotate((0, 0, 23)).translate((10.0, 10.0, 6.0))
    index = scene._TerrainIndex([shell])
    assert index.query(np.array([[8.0, 8.0, 2.0, 10.0, 10.0, 3.0]])) == (0,)
    assert index.query(np.array([[80.0, 8.0, 2.0, 81.0, 10.0, 3.0]])) == ()


def test_project_reads_retain_fresh_mesh_buffers_and_recheck_all_bytes(tmp_path, town):
    p = Project(tmp_path / "map", True)
    p.accept(p.offer(p.base, town), p.base)
    key = scene.table(p.value.data["objects"])["item_house_0001"]["assetRef"]
    asset = p.value.assets[key]
    old = asset.mesh["positions"][0]
    asset.mesh["positions"][0] += 3
    assert p.file.read()[1].assets[key].mesh["positions"][0] == old
    assert p.file.current() == p.base
    path = p.file.root / asset.record()["path"]
    path.write_bytes(b"!" + asset.data[1:])
    for read in (p.file.read, p.file.current, lambda: Project(p.file.root)):
        with pytest.raises(Invalid, match="资源缺失或损坏.*item_house_0001"):
            read()


def test_only_exact_document_bytes_are_shared_between_reopens(
    tmp_path, town, monkeypatch
):
    p = Project(tmp_path / "map", True)
    p.accept(p.offer(p.base, town), p.base)
    check = scene.SceneCheck.run
    calls = []

    def count(self, value):
        calls.append(value.data["rootId"])
        return check(self, value)

    monkeypatch.setattr(scene.SceneCheck, "run", count)
    again = Project(p.file.root)
    assert again.base == p.base and not calls
    key = next(iter(p.value.assets))
    assert again.value.assets[key].mesh is not p.value.assets[key].mesh
    doc = decode(p.file.path.read_bytes())
    objects = scene.table(doc["scene"]["objects"])
    objects["item_house_0001"]["transform"]["translationM"][0] += 4
    p.file.path.write_bytes(canonical(doc))
    with pytest.raises(Invalid, match="摘要不一致"):
        Project(p.file.root)
    doc["contentHash"] = content_hash(doc)
    p.file.path.write_bytes(canonical(doc))
    with pytest.raises(scene.Conflict, match="COLLISION"):
        Project(p.file.root)
    assert calls == ["world"]
