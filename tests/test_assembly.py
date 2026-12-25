"""Assembly-1. Local ENU metres. Static support and bounded editable parts."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_floor_review import floor
from wb import (
    architecture,
    assembly,
    assembly_layout,
    component_edit,
    components,
    geometry,
    sight,
)
from wb.common import Invalid


def model():
    return [
        ["底板", 0, 0, 0, 0.34, 0.20, 0.05, "slate"],
        ["柱", 1, 0, 0, 0.06, 0.05, 0.7, "oak"],
        ["托板", 2, 0, 0, 0.32, 0.20, 0.04, "copper"],
        ["物件", 3, -0.08, 0, 0.05, 0.10, 0.23, "walnut"],
        ["附件", 3, 0.08, 0, 0.05, 0.08, 0.18, "teal"],
    ]


@pytest.mark.parametrize(
    "index,col,value",
    [
        (1, 1, 2),
        (1, 1, False),
        (2, 4, 3),
        (3, 2, 0.24),
        (4, 2, -0.08),
        (2, 7, "undefined"),
        (3, 3, float("nan")),
    ],
)
def test_reject_unsafe_parts(index, col, value):
    parts = model()
    parts[index][col] = value
    with pytest.raises(Invalid):
        assembly.positions(parts, [1.3, 0.65, 1.95])


def test_reuse_and_leaf_binding_without_mutating_original():
    c = floor()
    for room in c.subdivision["level1"]:
        offers = assembly.sites(c, room)
        assert offers
        req = dict(
            name="小型展架", wall=offers[0]["wall"], parts=model(), purpose="展品支承"
        )
        built = assembly.design_trial(c, room["id"], offers, req)
        assert "assemblies" not in room
        component_edit.preflight(built)
        recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(built.subdivision))
        path = room["id"] + "/assembly1/module4"
        component_edit.apply(recipe, path, dict(color="wine"))
        edited = components.restore(recipe)
        assert components.difference(built, edited) == [path]
        assert edited.index.nodes[path]["name"] == "物件"
        recipe["overrides"][path] = {"moveM": [0, 0, 0.02]}
        with pytest.raises(Invalid):
            components.restore(recipe)


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_actual_mesh_and_same_room_probes():
    c = floor()
    room = c.subdivision["level1"][0]
    sites = assembly.sites(c, room)
    request = dict(name="展具", wall=sites[0]["wall"], parts=model(), purpose="布置")
    trial = assembly.design_trial(c, room["id"], sites, request)
    asset, slots, evidence = architecture.realize(
        trial, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    assert evidence["overlaps"] == evidence["blocked"] == 0
    assert (
        room["id"] + "/assembly1/module1"
        in components.binding(trial, asset.mesh)["spans"]
    )


def mounts():
    return [
        ["基脚", 0, 0, 0, 0.46, 0.4, 0.1, "steel"],
        ["立柱", 1, 0, 0, 0.14, 0.18, 0.7, "oak"],
        ["操作台", 2, 0, 0, 0.48, 0.4, 0.1, "oak"],
        ["左件", 3, -0.8, 0.9, 0.15, 0.14, 0.25, "teal"],
        ["右件", 3, 0.8, -0.9, 0.16, 0.15, 0.22, "wine"],
    ]


def test_resolve_support_plane_and_contact():
    rows = mounts()
    limit = [1, 0.6, 1.95]
    parts, measured = assembly_layout.preview(rows, limit, assembly.MATERIALS)
    assert measured["overlapsM"] == measured["outside"] == []
    assert parts[3][2:4] == [-0.132, 0.117]
    assert parts[4][2:4] == [0.128, -0.1125]
    assert parts[2][4] == 0.48
    assert assembly.positions(parts, limit)
    for i, value in [(1, 4), (1, True), (2, 1.1), (4, 1.94)]:
        invalid = deepcopy(rows)
        invalid[3][i] = value
        with pytest.raises(Invalid):
            bad, _ = assembly_layout.preview(invalid, limit, assembly.MATERIALS)
            assembly.positions(bad, limit)


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
@pytest.mark.parametrize("accept", [True, False])
def test_anonymous_trial_with_actual_frames_and_veto(accept):
    c = floor()
    rooms = sight.inventory(c)
    room = rooms[0]
    key = room["id"]
    offers = assembly.sites(c, c.subdivision["level1"][0])
    checks = [
        dict(id=r["id"], activity="创作", status="uncertain", reason="缺证")
        for r in rooms
    ]
    summary = dict(assessment=dict(checks=checks), floorParts=[dict(id=key)])
    events = []

    def ask(role, action, guide, data, *args, images=None):
        if role == "E":
            if "boxesM" in data:
                return dict(replace=[], reason="尺寸无需调整")
            if "error" in data:
                assert data["error"]["verdict"]["pass"] is False
                return dict(skip="放弃")
            return dict(
                wall=offers[0]["wall"], name="新件", mounts=mounts(), purpose="创作"
            )
        if role == "Q" and "localM" in data:
            assert set(data) == {"localM", "materials"} and len(images) == 1
            return dict(observed="实测平面和方块", unknown="细节未知")
        assert data["blind"]["observed"] == "实测平面和方块"
        assert "新件" not in str(data) and "操作台" not in str(data)
        assert len(data["detail"]["boxesM"]) == 5
        assert data["detail"]["supportOn"] == [[0], [1], [2], [3], [3]]
        assert data["detail"]["blockedBy"] == []
        assert data["detail"]["localM"][3] == pytest.approx(
            [-0.132, 0.117, 0.9, 0.15, 0.14, 1.15], abs=3e-6
        )
        assert data["before"]["cameraMdeg"] == data["after"]["cameraMdeg"]
        if role == "Q":
            assert len(images) == 3
            return dict(decision="adopt", status="uncertain", reason="部分改善")
        assert role == "F" and not images and "decision" not in data
        return {"pass": accept, "issues": [] if accept else ["无改善"]}

    run = SimpleNamespace(
        ask=ask,
        active=lambda: True,
        check=lambda: None,
        model=SimpleNamespace(vision=True),
        log=lambda name, **kw: events.append((name, kw)),
    )
    builder = geometry.BlenderBuilder(geometry.detect())
    initial = (c, *architecture.realize(c, builder, run.active))
    result, review = assembly.attempt(
        SimpleNamespace(run=run, builder=builder),
        SimpleNamespace(id="tx"),
        dict(intent="创作", rooms=rooms),
        initial,
        summary,
        offers,
        checks[0],
    )
    if accept:
        assert result[1].id != initial[1].id
        assert review["floorParts"][0]["parts"]["module"] == 5
        assert review["assessment"]["checks"][0]["reason"] == "部分改善"
        assert review["assessment"]["decision"] == "uncertain"
    else:
        assert result is initial and review is summary
        assert events[-1][1]["retainedHash"] == initial[1].id


def test_measurement_and_patch_only_change_selected_row():
    base = mounts()
    bad = deepcopy(base)
    bad[4][2:4] = bad[3][2:4]
    original = deepcopy(bad)
    limit = [1, 0.6, 1.95]
    _, result = assembly_layout.preview(bad, limit, assembly.MATERIALS)
    assert result["overlapsM"][0][:2] == [4, 5]
    assert min(result["overlapsM"][0][2:]) > 0
    edits = dict(reason="错开并保留其他构件", replace=[[5, base[4]]])
    adjusted = assembly_layout.patch(bad, edits)
    assert adjusted == base and bad == original
    _, after = assembly_layout.preview(adjusted, limit, assembly.MATERIALS)
    assert after["overlapsM"] == []
    for change in [[[0, base[4]]], [[True, base[4]]], [[1, base[4]], [1, base[4]]]]:
        with pytest.raises(Invalid):
            assembly_layout.patch(bad, dict(edits, replace=change))


def test_descendants_follow_parent_and_excess_is_reported():
    rows = mounts()
    rows[0][2] = 1
    parts, result = assembly_layout.preview(rows, [1, 0.6, 1.95], assembly.MATERIALS)
    assert result["outside"][0] == [3, 0.01, 0, 0]
    assert parts[3][2] == pytest.approx(0.27 - 0.132)
    assert result["boxesM"][3]["top"] == pytest.approx(1.15)


def test_same_wir_parts_bind_to_four_walls():
    c = floor()
    room = c.subdivision["level1"][0]
    offers = assembly.sites(c, room)
    assert len(offers) == 4
    original = None
    for site in offers:
        parts, _ = assembly_layout.preview(mounts(), site["limitM"], assembly.MATERIALS)
        if original is None:
            original = parts
        assert original == parts
        req = dict(wall=site["wall"], name="多面试装", parts=original, purpose="使用")
        trial = assembly.design_trial(c, room["id"], offers, req)
        target = room["id"] + "/assembly1/module4"
        cell = trial.cells[trial.index.members(target)[0]]
        x, y = site["centerM"]
        a, b = cell[3] - x, cell[4] - y
        actual = {"north": (a, b), "south": (-a, -b), "west": (b, -a), "east": (-b, a)}[
            site["wall"]
        ]
        assert actual == pytest.approx((-0.132, 0.117))


def test_fit_never_changes_mounts_or_sizes_and_requires_agent_choice():
    rows = mounts()
    rows[3][2:4] = [-0.1, 0.1]
    rows[4][2:4] = [0.1, -0.1]
    original = deepcopy(rows)
    limit = [1, 0.6, 1.95]
    _, first = assembly_layout.preview(rows, limit, assembly.MATERIALS)
    assert first["overlapsM"]
    assert assembly_layout.fit(rows, limit, first, budget=0) is None
    suggestion = assembly_layout.fit(rows, limit, first)
    assert suggestion and rows == original
    for row, new in zip(rows, suggestion):
        assert row[:2] == new[:2] and row[4:] == new[4:]
    _, after = assembly_layout.preview(suggestion, limit, assembly.MATERIALS)
    assert after["overlapsM"] == after["outside"] == []

    def ask(role, act, guide, ctx, task):
        assert ctx["fit"]
        return dict(
            useFit=task.accept,
            reason="依据实测选择",
            **({} if task.accept else dict(replace=[])),
        )

    run = SimpleNamespace(log=lambda *a, **kw: None, ask=ask)

    def request(accept):
        return assembly_layout.prepare(
            run,
            SimpleNamespace(id="t", accept=accept),
            1,
            dict(intent="设计", gap={}, materials=assembly.MATERIALS),
            dict(mounts=rows),
            dict(limitM=limit),
        )

    with pytest.raises(Invalid):
        request(False)
    assert (
        request(True)
        == assembly_layout.preview(suggestion, limit, assembly.MATERIALS)[0]
    )
    assert rows == original


def test_flat_or_nested_replacement_has_same_validation():
    rows = mounts()
    row = rows[3].copy()
    row[3] = 1
    assert assembly_layout.patch(
        rows, dict(replace=[[4, *row]], reason="调整")
    ) == assembly_layout.patch(rows, dict(replace=[[4, row]], reason="调整"))
    with pytest.raises(Invalid):
        assembly_layout.patch(rows, dict(replace=[[True, *row]], reason="调整"))


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_confirmed_asset_reuse_reads_current_overrides_and_checks_site_size():
    c = floor()
    room = c.subdivision["level1"][0]
    offers = assembly.sites(c, room)
    req = dict(name="多面试装", wall=offers[0]["wall"], parts=model(), purpose="使用")
    initial = assembly.design_trial(c, room["id"], offers, req)
    recipe = dict(plan=c.p, sizeM=c.size, subdivision=deepcopy(initial.subdivision))
    path = room["id"] + "/assembly1/module2"
    component_edit.apply(recipe, path, dict(color="moss"))
    edited = components.restore(recipe)
    asset, _, _ = architecture.realize(
        edited, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    asset = components.attach(edited, asset)
    obj = dict(geometry=dict(architecture=recipe), assetRef=asset.id)
    source = SimpleNamespace(
        data=dict(objects=[dict(geometry=None), obj]), assets={asset.id: asset}
    )
    original = deepcopy(recipe)
    catalog = assembly.reusable(
        source,
        [
            dict(wall="north", limitM=[0.1, 0.1, 0.2]),
            dict(wall="west", limitM=[1, 0.6, 1.95]),
        ],
    )
    assert catalog[0]["walls"] == ["west"]
    assert catalog[0]["parts"][1][-1] == "moss"
    boxes, local = assembly.inspect_parts(
        edited, asset, room["id"] + "/assembly1", offers[0]
    )
    detail = dict(boxesM=boxes, localM=local)
    assert assembly.matches(catalog[0]["parts"], detail)
    assert not assembly.matches(model(), detail)
    detail["localM"][0][1] += 0.02
    assert not assembly.matches(catalog[0]["parts"], detail)
    assert recipe == original
    assert assembly.reusable(None, offers) == []


def test_site_decision_can_challenge_supported_room_and_respects_quotes(monkeypatch):
    c = floor()
    rooms = sight.inventory(c)
    first = rooms[0]["id"]
    second = rooms[1]["id"]
    checks = [
        dict(
            id=r["id"],
            status="uncertain" if r["id"] == second else "supported",
            activity="使用",
            reason="待查",
        )
        for r in rooms
    ]
    summary = dict(assessment=dict(checks=checks), query=dict(target=first))
    intent = "主要活动需要操作台"
    choice = dict(
        id=first, quote="主要活动", source="", reason="实物缺失", activity="操作"
    )
    task = SimpleNamespace(id="t", brief=lambda: {}, scope={"x"})
    run = SimpleNamespace(
        tasks={},
        log=lambda *args, **kw: None,
        part=lambda *a: task,
        active=lambda: True,
        deliver=lambda *a: None,
        ask=lambda *a: choice,
    )
    selected = []

    def attempt(flow, task, ctx, initial, summary, offers, gap, **opts):
        selected.append(gap["id"])
        return initial, summary

    monkeypatch.setattr(assembly, "attempt", attempt)

    def decide():
        return assembly.improve(
            SimpleNamespace(run=run),
            SimpleNamespace(depth=2),
            "x",
            dict(rooms=rooms, intent=intent),
            (c, SimpleNamespace(id="asset")),
            summary,
        )

    _, pending = decide()
    assert pending["assessment"]["decision"] == "uncertain"
    assert pending["assessment"]["checks"][0]["status"] == "uncertain"
    assert checks[0]["status"] == "supported"
    assert selected == [first]
    choice["quote"] = "伪造引文"
    with pytest.raises(Invalid):
        decide()
    assert selected == [first]


def test_contact_strip_and_actual_support_do_not_depend_on_labels():
    target = dict(path="g", minM=[0, 0, 0.16], maxM=[1, 0.4, 1.1])
    obstacle = dict(path="o", minM=[0, -0.7, 0.16], maxM=[1, -0.6, 2])
    detail = dict(localM=[[0, 0, 0, 1, 0.4, 0.72], [0, 0.12, 0.72, 0.1, 0.1, 0.78]])
    obs = dict(groups=[target, obstacle])
    result = assembly.contact_evidence("g", "north", obs, detail)
    assert result["blockedBy"] == ["o"] and result["supportOn"] == [[0], [1]]
    assert not assembly.contact_evidence("g", "south", obs, detail)["blockedBy"]
    detail["localM"][1][2] += 0.005
    with pytest.raises(Invalid):
        assembly.contact_evidence("g", "north", obs, detail)


def test_retries_structure_once_and_stops_on_reject():
    reject = dict(decision="reject", reason="无法辨认", status="uncertain")
    replies = [{}, reject, {}, {}]
    run = SimpleNamespace(
        ask=lambda *a, **kw: replies.pop(0), log=lambda *a, **kw: None
    )
    assert (
        assembly.review_increment(run, SimpleNamespace(id="t"), 1, {}, None) == reject
    )
    assert len(replies) == 2
    with pytest.raises(Invalid):
        assembly.review_increment(run, SimpleNamespace(id="t"), 2, {}, None)
    assert not replies


def test_reuse_only_offers_distinct_compatible_sites_after_rejection():
    kit = dict(walls=["west", "north"])
    offers = [dict(wall=w) for w in ["west", "east", "north"]]
    assert assembly.remaining_sites(kit, offers, "west") == [offers[-1]]
    assert assembly.remaining_sites(kit, offers[:2], "west") == []
    assert len(offers) == 3
