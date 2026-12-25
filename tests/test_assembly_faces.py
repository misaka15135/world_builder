"""AssemblyLayout-3 and Assembly-2. Static ENU, metres, radian yaw."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_floor_review import floor
from wb import (
    architecture,
    assembly,
    assembly_faces,
    assembly_layout,
    component_edit,
    components,
    geometry,
    scene,
)
from wb.common import Invalid

LIMIT = [1.3, 0.65, 1.95]


def mounts():
    return [
        ["底", 0, "top", 0, 0, 0.12, 0.12, 0.32, "oak"],
        ["主体", 1, "top", 0, 0, 0.6, 0.32, 0.72, "steel"],
        ["前", 2, "front", -0.5, 0.6, 0.18, 0.06, 0.16, "teal"],
        ["后", 2, "back", 0, -1, 0.1, 0.1, 0.12, "wine"],
        ["左", 2, "left", 0.7, 0.8, 0.16, 0.14, 0.12, "iron"],
        ["右", 2, "right", -0.7, -0.8, 0.16, 0.14, 0.12, "iron"],
        ["下", 2, "bottom", 1, 1, 0.08, 0.07, 0.2, "slate"],
        ["前子件", 3, "front", 1, 1, 0.04, 0.05, 0.06, "ebony"],
    ]


def preview(rows=None, site=None):
    return assembly_layout.preview(rows or mounts(), LIMIT, assembly.MATERIALS, site)


def test_alignment_and_propagation():
    rows = mounts()
    parts, check = preview(rows)
    assert check["outside"] == check["overlapsM"] == []
    front = check["boxesM"][2]
    assert front["axes"] == "XZ"
    assert front["centerRangesM"] == [[-0.21, 0.21], [0.4, 0.96]]
    assert front["maxThicknessM"] == 0.165
    assert front["center"] == pytest.approx([-0.105, -0.19, 0.848])
    assert front["localBoundsM"] == pytest.approx(
        [-0.195, -0.22, 0.768, -0.015, -0.16, 0.928]
    )
    cells = assembly.positions(parts, LIMIT)
    assert cells[4][:3] == pytest.approx([-0.38, 0.063, 0.92])
    assert cells[6][:3] == pytest.approx([0.26, 0.125, 0.22])
    assert cells[7][:3] == pytest.approx([-0.035, -0.245, 0.898])
    change = rows[2].copy()
    change[3] = 0.5
    revised = assembly_layout.patch(
        rows, dict(replace=[[3, change]], reason="横向改位")
    )
    new = assembly.positions(preview(revised)[0], LIMIT)
    assert [i for i, (a, b) in enumerate(zip(cells, new), 1) if a != b] == [3, 8]
    assert new[7][0] - cells[7][0] == pytest.approx(0.21)
    assert rows == mounts()


@pytest.mark.parametrize(
    "wall,normal",
    [
        ("north", [0, -1, 0]),
        ("east", [-1, 0, 0]),
        ("south", [0, 1, 0]),
        ("west", [1, 0, 0]),
    ],
)
def test_inverse_after_wall_rotation_and_overrides(wall, normal):
    c = floor()
    room = c.subdivision["level1"][1]
    site = next(s for s in assembly.sites(c, room) if s["wall"] == wall)
    parts, measure = preview(site=site)
    assert measure["boxesM"][2]["normalBuilding"] == normal
    trial = assembly.design_trial(
        c, room["id"], [site], dict(name="试件", wall=wall, parts=parts, purpose="测量")
    )
    path = room["id"] + "/assembly1"
    for i, box, cell in zip(
        trial.index.members(path), measure["boxesM"], assembly.positions(parts, LIMIT)
    ):
        actual = trial.cells[i][3:9]
        assert assembly_faces.local_cell(actual, site, 0.16) == pytest.approx(cell)
        assert assembly_faces.bounds(actual[:3], actual[3:]) == pytest.approx(
            box["buildingBoundsM"]
        )
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(trial.subdivision))
    leaf = path + "/module3"
    component_edit.apply(recipe, leaf, dict(color="wine"))
    assert components.difference(trial, components.restore(recipe)) == [leaf]
    recipe["overrides"][leaf] = dict(moveM=[v * 0.01 for v in normal])
    with pytest.raises(Invalid):
        components.restore(recipe)
    recipe["overrides"][leaf] = dict(moveM=[0, 0, -0.05])
    with pytest.raises(Invalid):
        components.restore(recipe)  # Child would detach.


def test_unsupported_or_inverted_face_fails_closed():
    for i, value in [(0, "front"), (1, "side"), (3, [])]:
        rows = mounts()
        rows[i][2] = value
        with pytest.raises(Invalid):
            preview(rows)
    parts, _ = preview()
    for i, k, v in [
        (0, 8, 0.17),
        (2, 7, "back"),
        (2, 3, -0.2),
        (2, 8, float("nan")),
        (2, 1, 6),
    ]:
        edited = deepcopy(parts)
        edited[i][k] = v
        with pytest.raises(Invalid):
            assembly.positions(edited, LIMIT)
    with pytest.raises(Invalid):
        assembly.positions(parts, LIMIT, "Assembly-1")
    with pytest.raises(Invalid):
        assembly.positions([parts[0][:7] + ["oak"], *parts[1:]], LIMIT)
    rows = mounts()
    rows[6][7] = 0.4
    parts, measure = preview(rows)
    assert measure["outside"] == [[7, 0, 0, 0.08]]
    with pytest.raises(Invalid):
        assembly.positions(parts, LIMIT)


def test_agent_repairs_measured_collision_without_solver():
    rows = mounts()
    rows[3][2:5] = rows[2][2:5]
    site = dict(wall="west", centerM=[2, 3], limitM=LIMIT)
    evidence = []

    def ask(role, action, guide, data, task):
        assert role == "E" and "fit" not in data
        assert data["overlapsM"][0][:2] == [3, 4]
        return dict(reason="改用相反面", replace=[[4, mounts()[3]]])

    run = SimpleNamespace(
        log=lambda name, **data: evidence.append((name, data)), ask=ask
    )
    resolved = assembly_layout.prepare(
        run,
        SimpleNamespace(id="t"),
        1,
        dict(intent="试", gap={}, materials=assembly.MATERIALS),
        dict(mounts=rows),
        site,
    )
    assert resolved == preview()[0]
    assert evidence[-1][0] == "assembly_remeasured" and not evidence[-1][1]["overlapsM"]
    assert rows[3][2] == "front"


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_world_mesh_contacts_and_reuse_after_leaf_edit():
    c = floor()
    room = c.subdivision["level1"][1]
    offers = assembly.sites(c, room)
    site = next(s for s in offers if s["wall"] == "north")
    parts, _ = preview()
    trial = assembly.design_trial(
        c,
        room["id"],
        offers,
        dict(name="试件", wall="north", parts=parts, purpose="测量"),
    )
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(trial.subdivision))
    path = room["id"] + "/assembly1"
    component_edit.apply(recipe, path + "/module3", dict(color="wine"))
    edited = components.restore(recipe)
    builder = geometry.BlenderBuilder(geometry.detect())
    asset = components.attach(
        edited, architecture.realize(edited, builder, lambda: True)[0]
    )
    root = scene.empty_object("r", "r", "group", None, [1, 2, 3])
    obj = dict(
        id="o",
        parentId="r",
        transform=scene.trs([5, 6, 0], np.pi / 2),
        geometry=dict(architecture=recipe),
        assetRef=asset.id,
    )
    source = SimpleNamespace(
        data=dict(rootId="r", objects=[root, obj]), assets={asset.id: asset}
    )
    world = list(assembly_faces.world_evidence(source))[0]
    assert world["parts"][2]["normalWorld"] == [1, 0, 0]
    box = preview(site=site)[1]["boxesM"][2]["buildingBoundsM"]
    assert world["parts"][2]["worldBoundsM"] == pytest.approx(
        [6 - box[4], 8 + box[0], 3 + box[2], 6 - box[1], 8 + box[3], 3 + box[5]],
        abs=3e-6,
    )
    saved = assembly.reusable(source, offers)[0]
    assert saved["parts"][2][-1] == "wine"
    site = next(s for s in offers if s["wall"] == "east")
    restored = assembly.design_trial(
        c,
        room["id"],
        offers,
        dict(name="复用", wall="east", parts=saved["parts"], purpose="测量"),
    )
    mesh = architecture.realize(restored, builder, lambda: True)[0]
    boxes, local = assembly.inspect_parts(restored, mesh, path, site)
    detail = dict(boxesM=boxes, localM=local)
    assert assembly.matches(saved["parts"], detail)
    obs = dict(groups=[dict(path=path, minM=[0, 0, 0], maxM=[1, 1, 1])])
    contacts = assembly.contact_evidence(path, "east", obs, detail, saved["parts"])
    assert contacts["supportFaces"][2] == dict(
        face="front", normalBuilding=[-1, 0, 0], areaM2=0.0288
    )
    local[2][1] += 0.01
    with pytest.raises(Invalid):
        assembly.contact_evidence(path, "east", obs, detail, saved["parts"])


def test_field_patch_remaps_parents_without_guessing_orphans():
    rows = mounts()
    patch = dict(change=[dict(id=3, d=0.025, u=1)], remove=[4, 6], reason="保留子件")
    result = assembly_layout.amend(rows, patch)
    assert result[2][3:7] == [1, 0.6, 0.18, 0.025]
    assert result[-1][1] == 3
    assert len(result) == 6 and rows == mounts()
    assert assembly.positions(preview(result)[0], LIMIT)
    patch = dict(patch, change=[dict(id=8, on=5)], remove=[3, 4])
    assert assembly_layout.amend(rows, patch)[-1][1] == 3
    for changes, removed in [
        ([], [3]),
        ([dict(id=4, v=1)], [4]),
        ([dict(id=True, u=1)], []),
        ([dict(id=2, x=0)], []),
        ([dict(id=2, on=2)], []),
    ]:
        with pytest.raises(Invalid):
            assembly_layout.amend(rows, dict(patch, change=changes, remove=removed))


def test_endpoint_intervals_follow_subtree_and_leave_sibling_fixed():
    rows = mounts()
    rows[3][2:5] = rows[2][2:5]
    _, measure = preview(rows)
    ranges = {b["id"]: b for b in measure["freeUV"]}
    assert ranges[4]["u"] == [[-1, -0.98], [0.14, 1]]
    assert ranges[3]["v"] == [[-1, 0.142857]]
    assert ranges[2]["u"] == ranges[2]["v"] == []
    assert ranges[1]["u"] == [[-0.322034, 0.322034]]
    for row in (3, 4):
        for axis, key in [(3, "u"), (4, "v")]:
            for pair in ranges[row][key]:
                for position in pair:
                    moved = deepcopy(rows)
                    moved[row - 1][axis] = position
                    _, after = preview(moved)
                    assert not after["overlapsM"] and not after["outside"]
    # Moving a branch does not eliminate a collision between its own children.
    rows[0][3] = 0.32
    assert preview(rows)[1]["overlapsM"]
    rows[0][3] = 0.33
    assert preview(rows)[1]["outside"]


def test_first_floor_offers_preserve_standing_strip_on_larger_site():
    c = floor()
    room = c.subdivision["level1"][1]
    sites = assembly.sites(c, room)
    assert len(sites) == 4
    assert any(s["limitM"][:2] == [1.85, 1.25] for s in sites)
    assert all(s["limitM"][2] == 1.95 for s in sites)


def test_second_edit_uses_measured_base_without_restart():
    rows = mounts()
    rows[3][2:5] = rows[2][2:5]
    before = deepcopy(rows)
    changes = iter(
        [
            dict(change=[dict(id=4, u=-0.4)], remove=[], reason="第一次"),
            dict(change=[dict(id=4, u=0.8)], remove=[], reason="错开"),
        ]
    )
    observations = []

    def ask(role, action, guide, data, task):
        observations.append(data)
        return next(changes)

    run = SimpleNamespace(log=lambda *args, **kwargs: None, ask=ask)
    brief = dict(materials=assembly.MATERIALS, intent="测试", gap={})
    site = dict(wall="north", centerM=[2, 2], limitM=LIMIT)
    task = SimpleNamespace(id="t")
    with pytest.raises(assembly_layout.Unresolved) as exc:
        assembly_layout.prepare(run, task, 1, brief, dict(mounts=rows), site)
    resolved = assembly_layout.prepare(
        run, task, 2, dict(brief, resumeMounts=True), exc.value.proposal, site
    )
    assert assembly.positions(resolved, LIMIT)
    assert observations[1]["proposal"]["mounts"][3][3] == -0.4
    assert (
        observations[0]["boxesM"][3]["center"] != observations[1]["boxesM"][3]["center"]
    )
    assert rows == before


def test_blocked_face_reports_normal_dimension_and_never_drops_parts():
    rows = mounts()
    rows[6][1] = 1
    parts, check = preview(rows)
    assert check["blockedFaces"] == [
        dict(
            id=7, on=1, face="bottom", thicknessField="h", availableM=0, minimumM=0.012
        )
    ]
    assert len(parts) == len(rows)
    with pytest.raises(Invalid):
        assembly.positions(parts, LIMIT)
    fixed = assembly_layout.amend(
        rows, dict(change=[], remove=[7], reason="地面没有空间")
    )
    assert len(assembly.positions(preview(fixed)[0], LIMIT)) == 7


def test_only_undecodable_reply_may_be_requested_again():
    from wb.model import InvalidModelReply

    task = SimpleNamespace(id="t")
    events = []
    responses = [
        InvalidModelReply("格式"),
        dict(decision="reject", reason="缺失", status="uncertain"),
        Invalid("动作未获授权"),
    ]

    def ask(*args, **kwargs):
        response = responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    run = SimpleNamespace(ask=ask, log=lambda name, **kwargs: events.append(name))
    assert assembly.review_increment(run, task, 1, {}, None)["decision"] == "reject"
    assert events == ["assembly_format"] and len(responses) == 1
    with pytest.raises(Invalid, match="动作未获授权"):
        assembly.review_increment(run, task, 1, {}, None)
    assert events == ["assembly_format"]


def test_spread_is_explicit_ordered_single_axis_only():
    rows = mounts()
    for i in (3, 4):
        rows[i][2] = "front"
    group = dict(ids=[5, 3, 4], axis="v", start=0.7, end=-0.9)
    edits = dict(change=[], remove=[], reason="同面纵向排布", spread=[group])
    result = assembly_layout.amend(rows, edits)
    assert [result[i - 1][4] for i in group["ids"]] == [0.7, -0.1, -0.9]
    assert all(a[:4] + a[5:] == b[:4] + b[5:] for a, b in zip(rows, result))
    assert assembly.positions(preview(result)[0], LIMIT)
    for ids in [[1, 3], [3, 3], [8, 4], [False, 3]]:
        with pytest.raises(Invalid):
            assembly_layout.amend(rows, dict(edits, spread=[dict(group, ids=ids)]))
    with pytest.raises(Invalid):
        assembly_layout.amend(rows, dict(edits, change=[dict(id=3, v=0.1)]))
