"""TrailStudy-1. Scripted E, real dry and wet terrain meshes, WIR-C2 ENU m."""

from copy import deepcopy

import numpy as np
import pytest
import shapely as sh

from tests.test_mas_nature_trials import site
from wb import land_trails, nature_path, nature_route, nature_trials, open_land
from wb.common import Invalid, canonical, digest
from wb.parametric.kit import Mesh
from wb.tasks import Scheduler


def ground(x, z=1):
    return [(x + i * 6, j * 6, z if i == 1 else 1) for j in range(3) for i in range(3)]


def two_walks(*, middle=True, z=1):
    mesh = Mesh()
    mesh.trail_stations = {(0, 0): ground(0), (2, 0): ground(24)}
    for pts in mesh.trail_stations.values():
        land_trails.walk(mesh, "grass", pts, {3, 5}, edged=True)
    if middle:
        open_land.patch(mesh, "grass", ground(12, z))
    layers = {"land1": mesh, "land2": Mesh()}
    open_land.patch(layers["land2"], "olive", ground(36))
    access, lines = nature_path.survey(
        layers, dict(regions=[dict(trailSegments=4, trailLengthM=24), {}]), [48, 12, 8]
    )
    assert access["components"] == 2
    return layers, lines


def proposal(**changes):
    return dict(
        dict(
            start=[1, 1],
            end=[2, 1],
            viaM=[],
            widthM=1.4,
            headM=2.3,
            maxGrade=0.2,
            reason="试核两个铺装端点之间的地表",
        ),
        **changes,
    )


def test_disconnected_local_ends_and_two_independent_draped_surfaces():
    layers, lines = two_walks(z=1.6)
    before = nature_route.fingerprints(layers)
    trials = []
    faces = []
    for via in ([], [[18, 8]]):
        r = nature_route.measure(
            layers, lines, ["land1"], proposal(viaM=via), capture=faces.append
        )
        assert (
            r["status"] == "measured"
            and r["passage"] == "unverified"
            and not r["applied"]
        )
        assert r["pavingGapM"] == pytest.approx(12)
        assert np.allclose(r["endsM"], [[12, 6, 1], [24, 6, 1]])
        assert r["maxJumpM"] < 1e-6 and r["profileGapM"] < 1e-6
        assert r["unsupportedM2"] < 1e-6
        assert r["clearance"]["maxStepM"] <= 0.3 and r["clearance"]["unsupported"] == 0
        assert r["originalUnchanged"] and nature_route.fingerprints(layers) == before
        assert len(faces[-1]) == r["faceCount"] and faces[-1][
            :, :, 2
        ].max() == pytest.approx(1.6)
        trials.append(r)
    a, b = trials
    assert a["maxGrade"] == pytest.approx(0.1)
    assert a["addedM2"] < b["addedM2"] and a["surfaceHash"] != b["surfaceHash"]
    assert a["receipt"] != b["receipt"]
    assert sh.union_all(sh.polygons(faces[1][:, :, :2])).covers(sh.Point(18, 8))
    assert not sh.union_all(sh.polygons(faces[0][:, :, :2])).covers(sh.Point(18, 8))


def test_refuse_wrong_owner_and_water_even_when_only_shoulders_are_wet():
    layers, lines = two_walks()
    denied = nature_route.measure(layers, lines, [], proposal())
    assert denied["blockers"] == ["no_path_authority"]
    layer = layers["land2"]
    layer.trail_stations = {(4, 0): ground(48)}
    land_trails.walk(layer, "grass", ground(48), {3, 5}, edged=True)
    lines.extend(("land2", s) for s in nature_path.segments(layer))
    layers["water"] = Mesh()
    layers["water"].box("water", [18, 6.8, 1], [1, 0.5, 0.1])
    wet = nature_route.measure(layers, lines, ["land1"], proposal())
    assert wet["blockers"] == ["water"] and wet["waterM"] == 0 and wet["wetM2"] > 0
    layers["water"].box("water", [20, 6, 1], [1, 2, 0.3])
    cross = nature_route.measure(
        layers, lines, ["land1", "land2"], proposal(end=[4, 1])
    )
    assert cross["blockers"] == ["cross_region", "water"]
    assert cross["waterM"] == pytest.approx(1) and cross["pavingGapM"] == pytest.approx(
        36
    )
    assert "surfaceHash" not in cross and not cross["applied"]


def test_refuse_missing_support_grade_step_branch_and_stale_ends():
    layers, lines = two_walks(middle=False)

    def measure():
        return nature_route.measure(layers, lines, ["land1"], proposal())

    missing = measure()
    assert missing["unsupportedM2"] > 15 and missing["status"] == "refused"
    open_land.patch(layers["land1"], "grass", ground(12, 4))
    layers["land1"].box("leaf", [18, 6.3, 4.9], [0.3, 0.2, 0.2])
    failed = measure()
    assert failed["blockers"] == ["grade", "overhead"] and failed[
        "maxGrade"
    ] == pytest.approx(0.5)
    hit = failed["clearance"]["hits"][0]
    assert hit[2:4] == [0.8, 0.3] and hit[7] == "land1/leaf"
    vertices = layers["land1"].blocks["grass"][-1][0]
    vertices[vertices[:, 2] > 0, 2] += 0.3
    step = measure()
    assert "discontinuous_support" in step["blockers"] and step[
        "maxJumpM"
    ] == pytest.approx(0.3)
    layers["land1"].blocks.pop("sand")
    assert measure()["blockers"] == ["unverified_pavement"]


def test_fields_and_guards():
    layers, lines = two_walks()
    for bad in (
        dict(start=[True, 1]),
        dict(end=[4, 0]),
        dict(viaM=[[0, False]]),
        dict(widthM=-1),
        dict(extra=0),
    ):
        with pytest.raises(Invalid):
            nature_route.measure(layers, lines, ["land1"], proposal(**bad))

    def mutate(_):
        layers["land2"].blocks["olive"][0][0][0, 2] += 0.3

    with pytest.raises(Invalid, match="原场景实物变化"):
        nature_route.measure(layers, lines, ["land1"], proposal(), capture=mutate)


def test_unpermitted_region_foreign_ground_and_refused_referral():
    layers, lines = two_walks()
    areas = [
        dict(name=name, use=use, detail=dict(path=enabled))
        for name, use, enabled in (
            ("left", "meadow", True),
            ("field", "crop", True),
            ("right", "forest", False),
        )
    ]
    assert nature_route.permitted(
        areas, dict(trailAreas=["left", "field", "right"])
    ) == ["land1"]
    assert nature_route.permitted(areas, dict(trailAreas=[])) == []
    open_land.patch(layers["land2"], "olive", ground(12))
    r = nature_route.measure(layers, lines, ["land1"], proposal())
    assert r["blockers"] == ["foreign_ground"] and r["foreignM2"]["land2"] > 15
    for i in (False, 0, -1, 1):
        with pytest.raises(Invalid):
            nature_route.referral(
                dict(trial=i, reason="不应引用"), [dict(report=r, request=proposal())]
            )


def test_unmeasurable_and_missing_faces_cannot_pass(monkeypatch):
    layers, lines = two_walks()
    measure = nature_route.measure
    drape = nature_route.drape

    def drop(*args):
        top, sections, grade = drape(*args)
        return top[:1], sections, grade

    monkeypatch.setattr(nature_route, "drape", drop)
    r = measure(layers, lines, ["land1"], proposal())
    assert r["blockers"] == ["incomplete_trial"] and r["surfaceErrorM2"] > 1

    def invalid(*args):
        raise np.linalg.LinAlgError()

    monkeypatch.setattr(nature_route, "drape", invalid)
    assert measure(layers, lines, ["land1"], proposal())["blockers"] == [
        "unverified_geometry"
    ]


class Replies:
    ready = habitat_design = True

    def request(self, role, action, guide, ctx, rec):
        assert role == "E" and action == "propose" and "previous" not in ctx
        assert "stations" in ctx and not ctx["stations"]
        trials = ctx.get("routeStudies", [])
        if not trials:
            assert ctx["studyRegions"] == ["land1"]
            return dict(routeTrial=proposal(start=[1, 0], end=[2, 0], viaM=[[98, 146]]))
        assert trials[0]["report"]["status"] == "refused"
        if len(trials) == 1:
            return dict(
                routeTrial=proposal(start=[1, 0], end=[2, 0], viaM=[[98, 141.1]])
            )
        assert trials[1]["report"]["status"] == "measured"
        return dict(
            reason="保留原路", routeRequest=dict(trial=1, reason="复核局部弯线")
        )


def test_production_study_before_tree_focus_and_no_plantable_trees():
    p, shape, areas, seed = site(True)
    areas[0]["detail"].update(trees="none", density=0)
    shape["trailAreas"] = [areas[0]["name"]]
    original = deepcopy(areas)
    run = Scheduler(Replies(), "offline")
    root = run.delegate(None, "自然", ["world"], digest(canonical([p, shape, seed])))
    result, _, _ = nature_trials.build(run, root, "核实步道", p, shape, areas, seed)
    assert result is areas and areas == original
    assert (
        len(run.calls) == 3 and not run.repairs and run.events[-1]["choice"] == "draft"
    )
    observations = [e for e in run.events if e["event"] == "nature_route_trial"]
    proposal = next(e for e in run.events if e["event"] == "nature_path_request")[
        "proposal"
    ]
    assert (
        len(observations) == 2
        and proposal["receipt"] == observations[1]["report"]["receipt"]
    )
    assert not proposal["applied"] and proposal["status"] == "requested"
