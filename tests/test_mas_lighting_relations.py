"""LightingRelations-1. Synthetic linear geometry in metres, displayed RGB8 probes."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import lighting_relations as relations
from wb import lighting_surface as probe
from wb import lighting_trials as trials
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler

WINDOW = "structure/facade/north/level1/window2"
GROUP = "level1/room1/group1"
FOCUS = GROUP + "/side1"
NEIGHBOR = "level1/room1/group2"
CAMERA = dict(eyeM=[0, -3, 1.5], aimM=[0, 0, 1.5], hfovDeg=70)


def test_losses_do_not_cancel_equal_recoveries():
    prior = np.tile([0, 60, 255, 60], (5, 1))
    now = np.tile([60, 255, 60, 0], (5, 1))
    mask = np.ones_like(now, bool)
    row = relations.readings(now, mask, prior)
    assert row["newDarkPx"] == row["leftDarkPx"] == 5
    assert row["newBrightPx"] == row["leftBrightPx"] == 5
    assert row["whitePx"] == row["blackPx"] == 5
    assert row["over5Px"] == 20
    assert relations.readings(now, ~mask, prior) == {"px": 0}


def test_boundary_with_sky_does_not_create_internal_detail():
    y = np.zeros((8, 8), float)
    y[:, 4:] = 255
    mask = y == 0
    assert relations.readings(y, mask)["step90"] == 0
    y[:, 1:3] = 50
    assert relations.readings(y, mask)["step90"] == 50


@pytest.mark.parametrize(
    "watch",
    [
        [GROUP],
        [NEIGHBOR, NEIGHBOR],
        ["level1/room2/group1"],
        [WINDOW + "/wall1"],
        ["unknown"],
        [1],
        None,
    ],
)
def test_survey_excludes_cross_room_and_overlapping_watch(watch):
    rooms = {"room": dict(groups={GROUP: [], NEIGHBOR: []}, windows=[WINDOW])}
    reply = dict(quotes=["观察"], reason="观察", groups=[GROUP], camera=CAMERA)
    c = SimpleNamespace(pitch=3, size=[10, 10, 3])
    trials.validate_survey(reply, rooms, c, "观察")
    trials.validate_survey(dict(reply, watch=[WINDOW, NEIGHBOR]), rooms, c, "观察")
    with pytest.raises(Invalid):
        trials.validate_survey(dict(reply, watch=watch), rooms, c, "观察")


def bay_mesh(occluder=False):
    mesh = dict(positions=[], indices=[], components=dict(spans={}))

    def plane(name, x0, x1, y, z0, z1):
        start = len(mesh["indices"])
        index = len(mesh["positions"]) // 3
        mesh["positions"].extend([x0, y, z0, x1, y, z0, x1, y, z1, x0, y, z1])
        mesh["indices"].extend([index + i for i in (0, 1, 2, 0, 2, 3)])
        mesh["components"]["spans"][name] = [start, 6]

    plane(WINDOW + "/wall1", -1, 1, 0, 0, 1)
    plane(WINDOW + "/wall2", -1, 1, 0, 2, 3)
    plane(FOCUS, -1.5, -1.2, -0.5, 0, 3)
    if occluder:
        plane("other/object", -1, 1, -1, 1, 2)
    return mesh


def test_window_solid_hole_and_unselected_occluder_are_distinct():
    regions = probe.masks(bay_mesh(), [FOCUS], CAMERA, width=180, watch=[WINDOW])
    solids = regions[WINDOW][0]
    gap = regions[WINDOW + "#opening"][0]
    assert solids.sum() > 12 and gap.sum() > 12 and not (solids & gap).any()
    hidden = probe.masks(bay_mesh(True), [FOCUS], CAMERA, width=180, watch=[WINDOW])
    assert not hidden[WINDOW + "#opening"][0].any()
    # A missing wall must never turn the whole unoccupied frame into a window.
    mesh = bay_mesh()
    del mesh["components"]["spans"][WINDOW + "/wall2"]
    assert WINDOW + "#opening" not in probe.masks(
        mesh, [FOCUS], CAMERA, width=180, watch=[WINDOW]
    )


@pytest.mark.parametrize(
    "reference", ["@surround", NEIGHBOR, WINDOW, WINDOW + "#opening"]
)
def test_small_gain_is_visible_separately_from_rest_of_group_and_neighbor(reference):
    rgb = np.full((12, 20, 3), 40, np.uint8)
    x = np.indices(rgb.shape[:2])[1]
    masks = {
        k: probe.region((x >= 4 * i) & (x < 4 * i + 4))
        for i, k in enumerate(
            (FOCUS, GROUP + "/side2", NEIGHBOR, WINDOW, WINDOW + "#opening")
        )
    }
    before = rgb.copy()
    rgb[:, :4] = 90
    rgb[:, 8:12] = 0
    rows = probe.measure(rgb, masks)
    reading = trials.measured(
        rows, rgb, masks, [NEIGHBOR, WINDOW], FOCUS, reference, before
    )
    detail = reading["relations"]
    assert detail["@focus"]["over5Px"] == 20
    assert detail["@siblings"]["over5Px"] == 0
    assert reading["neighbors"] == {
        GROUP + "/side2": dict(px=20, y50=40, darkPx=0, brightPx=0, focusGap=50)
    }
    assert detail[NEIGHBOR]["newDarkPx"] == 20
    assert detail[WINDOW]["focusGap"] == 50
    assert reading["medianGap"] == detail[reference]["focusGap"]
    with pytest.raises(Invalid):
        trials.measured(rows, rgb, masks, [NEIGHBOR, WINDOW], FOCUS, "@frame")


def test_horizontal_cap_excludes_side_and_occluded_pixels():
    # Two horizontal triangles and a vertical apron in one leaf.
    xyz = [
        [-1, -0.5, 1],
        [1, -0.5, 1],
        [1, 0.5, 1],
        [-1, 0.5, 1],
        [-1, -0.5, 0.55],
        [1, -0.5, 0.55],
    ]
    mesh = dict(
        positions=np.ravel(xyz).tolist(),
        indices=[0, 1, 2, 0, 2, 3, 4, 5, 1, 4, 1, 0],
        components=dict(spans={FOCUS: [0, 12]}),
    )
    camera = dict(CAMERA, eyeM=[0, -3, 2], aimM=[0, 0, 1])
    regions = probe.masks(mesh, [FOCUS], camera, width=240)
    core = regions[FOCUS][0]
    height, cap = probe.upper_face(mesh, FOCUS, camera, core)
    assert height == 1 and 12 < cap.sum() < core.sum()
    assert not (cap & ~core).any()
    assert probe.upper_face(mesh, FOCUS, dict(camera, eyeM=[0, -3, 0.9]), core) is None
    mesh["positions"] += [-0.5, -0.4, 1.1, 0.5, -0.4, 1.1, 0, 0.4, 1.1]
    mesh["indices"] += [6, 7, 8]
    mesh["components"]["spans"][NEIGHBOR] = [12, 3]
    blocked = probe.upper_face(mesh, FOCUS, camera, core)[1]
    assert 12 < blocked.sum() < cap.sum()
    before = np.full((*core.shape, 3), 15, np.uint8)
    after = before.copy()
    after[core & ~cap] = 100
    rows = probe.measure(after, regions)
    reading = trials.measured(
        rows, after, regions, [], FOCUS, "@surround", before, upper=(height, cap)
    )
    assert reading["relations"]["@focus"]["over5Px"] > 0
    assert reading["relations"]["@upper"]["over5Px"] == 0
    assert reading["relations"]["@upper"]["darkPx"] == int(cap.sum())


def test_missing_or_tiny_upper_face_does_not_claim_luminance():
    mesh = dict(
        positions=[0, 0, 1, 1, 0, 1, 0, 1, 0.9],
        indices=[0, 1, 2],
        components=dict(spans={FOCUS: [0, 3]}),
    )
    core = np.ones((12, 20), bool)
    assert probe.upper_face(mesh, FOCUS, CAMERA, core) is None
    mask = np.zeros_like(core)
    mask[0, :5] = True
    readings = relations.report(
        np.zeros((12, 20, 3), np.uint8),
        {FOCUS: (core, ~core)},
        [],
        FOCUS,
        upper=(1, mask),
    )
    assert readings["@upper"] == dict(px=5, zM=1)


def test_nearby_leaves_can_change_oppositely_under_a_stable_aggregate():
    y, x = np.indices((12, 24))
    a, b = GROUP + "/a", GROUP + "/b"
    masks = {
        FOCUS: probe.region(x < 6),
        a: probe.region((x >= 6) & (x < 12)),
        b: probe.region((x >= 12) & (x < 18)),
        GROUP + "/tiny": probe.region((x >= 18) & (y < 3)),
    }
    before = np.full((12, 24, 3), 80, np.uint8)
    before[:, 6:12] = 20
    before[:, 12:18] = 240
    after = before.copy()
    after[:, 6:12] = 240
    after[:, 12:18] = 20

    def read(rgb):
        return trials.measured(probe.measure(rgb, masks), rgb, masks, [], FOCUS, a)

    left, right = read(before), read(after)
    assert (
        left["relations"]["@siblings"]["darkPx"]
        == right["relations"]["@siblings"]["darkPx"]
    )
    assert set(right["neighbors"]) == {a, b}
    assert left["neighbors"][a]["darkPx"] == right["neighbors"][a]["brightPx"] > 0
    assert right["neighbors"][b]["darkPx"] > 0


@pytest.mark.parametrize("path", [FOCUS, NEIGHBOR + "/side1", WINDOW + "/wall1"])
def test_single_visible_leaf_and_independent_watch_are_separate_grants(
    monkeypatch, path
):
    room = dict(id="level1/room1", name="室内", boundsM=[-4, -4, 4, 4])
    source = dict(subdivision={"level1": [room]})
    fixture = SimpleNamespace(
        subdivision=source["subdivision"],
        pitch=3,
        size=[10, 10, 3],
        index=SimpleNamespace(
            nodes={room["id"]: dict(windows=[WINDOW])},
            paths=[FOCUS, NEIGHBOR + "/side1", WINDOW + "/wall1"],
        ),
        cells=[["level1", "case", "oak", i, 0, 1] for i in range(3)],
    )
    asset = SimpleNamespace(id=digest(canonical({})), mesh={})
    result = source, (asset, ["oak"])
    monkeypatch.setattr(trials.material, "inspect", lambda source: fixture)
    x = np.indices((12, 24))[1]

    def masks(mesh, leaves, camera, *, watch):
        assert set(leaves) == {FOCUS} and watch == [WINDOW, NEIGHBOR]
        return {
            FOCUS: probe.region(x < 8),
            NEIGHBOR: probe.region((x >= 8) & (x < 16)),
            WINDOW: probe.region(x >= 16),
        }

    monkeypatch.setattr(probe, "masks", masks)

    def render(builder, pair, camera, run):
        rgb = np.full((12, 24, 3), 32, np.uint8)
        if pair[0] is not asset:
            rgb[x < 8] = 65
            rgb[x >= 16] = 255
        return {"ev": 1.5}, b"stub", rgb

    monkeypatch.setattr(probe, "render", render)
    builds = []

    def rebuild(original, leaf, color, builder, active):
        builds.append(leaf)
        return source, (SimpleNamespace(id="test"), [color])

    monkeypatch.setattr(trials.material, "rebuild", rebuild)

    def request(role, action, guide, ctx, receipt):
        if "rooms" in ctx:
            assert WINDOW in ctx["rooms"][room["id"]]["windowCentersM"]
            return dict(
                quotes=["观察"],
                reason="观察邻组及窗边",
                groups=[GROUP],
                watch=[WINDOW, NEIGHBOR],
                camera=CAMERA,
            )
        assert set(ctx["surfaces"]) == {FOCUS}
        if "trials" not in ctx:
            assert ctx["relations"][NEIGHBOR]["px"] == 60
            return dict(
                focus=FOCUS,
                reference=WINDOW,
                diagnosis="看窗边与内部",
                plans=[dict(path=path, color="light_oak", reason="试调明度")],
            )
        readings = ctx["trials"]["trial1"]["relations"]
        assert readings[WINDOW]["newBrightPx"] == 60
        assert readings[NEIGHBOR]["over5Px"] == 0
        return dict(select="base", reason="窗边高光损失")

    run = Scheduler(SimpleNamespace(ready=True, request=request), {})
    task = run.delegate(None, "局部试改", ["owner"], "test")
    assert trials.review(run, task, "owner", "观察", result, None) is result
    assert builds == ([FOCUS] if path == FOCUS else [])
    assert run.events[-1]["selected"] == "base"
    if path == FOCUS:
        assert run.events[-1]["reason"] == "窗边高光损失"
