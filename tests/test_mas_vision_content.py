"""VisionContent-2. Isolated WIR-C2 and synthetic ID masks, ENU m and pixels. No network."""

from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_content_trials import POINT, ROWS, SITE, kit
from tests.test_layout_trials import fixture
from wb import architecture, geometry, portable
from wb import content_evidence as ev
from wb import content_trials as trials
from wb import vision_content as v
from wb.common import Invalid, canonical, digest


def claim(kind="outline", ids=None, xy=None, view=1, state="seen"):
    return dict(
        kind=kind,
        ids=ids or [1],
        xy=xy or [2, 3],
        view=view,
        state=state,
        reason="外观",
    )


def read(row, *, hidden=False, obstruction=False, existing=False):
    mask = np.zeros((9, 18), dtype=int)
    mask[1:8, 1:5] = 1
    mask[1:8, 12:16] = 2
    if obstruction:
        mask[:, 7] = -1
    pair = [np.zeros_like(mask) if hidden else mask, mask]
    counts = [[int(np.sum(m == i)) for m in pair] for i in (1, 2)]
    boxes = dict(a=[0, 0, 0, 1, 1, 1], b=[2, 0, 0, 3, 1, 1])
    proof = dict(touch=["a"])
    if not existing:
        proof["parts"] = [
            dict(parent=0, profile="block"),
            dict(parent=0, profile="cylinder-Z"),
        ]
    return v.verify(row, pair, counts, proof, ["a", "b"], boxes)


def test_wrong_or_hidden_part_never_proves_presence_or_absence():
    assert read(claim(xy=[13, 3]))["state"] == "unclear"
    assert read(claim(xy=[17, 3]))["hit"] == 0
    assert read(claim(xy=[7, 3]), obstruction=True)["hit"] == -1
    assert read(claim("round", state="missing"), hidden=True)["state"] == "unclear"
    assert read(claim(view=2), hidden=True)["partPx"] == [[0, 28]]
    assert read(claim("outline", state="missing"))["state"] == "unclear"
    for row in (
        claim(ids=[3]),
        claim(ids=[True]),
        claim("gap", [1, 1]),
        claim(view=True),
    ):
        assert read(row) is None
    assert read(claim(xy=[-1, 0]))["state"] == "unclear"


def test_same_instance_geometry_and_support_have_distinct_meanings():
    assert read(claim("round"))["state"] == "unclear"
    assert read(claim("round", state="missing"))["state"] == "missing"
    assert read(claim("round", [2], [13, 3]))["state"] == "seen"
    assert read(claim("support"))["state"] == "seen"
    assert read(claim("support", [2], [13, 3]))["state"] == "unclear"
    assert read(claim("support", [2], [13, 3], state="missing"))["state"] == "missing"
    gap = claim("gap", [1, 2], [9, 3])
    assert read(gap)["separationM"] == 1
    assert read(gap, obstruction=True)["state"] == "unclear"
    assert read(gap, existing=True)["state"] == "unclear"
    assert read(claim("gap", [1, 2], state="missing"))["state"] == "unclear"
    mask = np.array([[1] * 5 + [2] * 5] * 5)
    pair = [mask, mask]
    joined = v.verify(
        claim("gap", [1, 2], state="missing"),
        pair,
        [[25, 25], [25, 25]],
        dict(parts=[dict(parent=0), dict(parent=1)]),
        ["a", "b"],
        {},
    )
    assert joined["state"] == "missing" and "接合处" in joined["basis"]


def test_veto_needs_one_same_id_and_grounded_outline():
    a = dict(partPx=[100, 0], supportPx=100)
    b = dict(partPx=[0, 100], supportPx=100)
    assert not v.shared([a, b])
    assert not v.shared([a, dict(a, partPx=[12, 100])])
    assert not v.shared([a, dict(a, supportPx=0)])
    report = dict(
        controlCommon=[1], pairCommon=[2], structured=True, features=[read(claim())]
    )
    proof = dict(vision=report)
    assert not v.eligible(proof)
    report["pairCommon"] = [1]
    assert v.eligible(proof)
    for r in [claim("support"), claim("gap", [1, 2], [8, 3]), claim(xy=[13, 3])]:
        report["features"] = [read(r)]
        assert not v.eligible(proof)
    assert v.describe({}) == {} and v.eligible({})


def test_cross_group_or_duplicate_ids_refused_before_raster():
    for paths in ([POINT], ["other/leaf"], [POINT + "x", POINT + "x"]):
        with pytest.raises(Invalid, match="重复或跨"):
            ev.frames(None, POINT, {}, paths)


@pytest.fixture(scope="module")
def actual():
    exe = geometry.detect()
    if not exe:
        pytest.skip("Blender required")
    floors, build = fixture()
    rows = deepcopy(ROWS)
    rows[1][5:8] = [0.16, 0.08, 0.22]
    rows[2][2] = "back"
    rows[2][5:8] = [0.06, 0.03, 0.04]
    model = kit(rows)
    c = portable.realize_source(build(floors), model)
    built = (c, *architecture.realize(c, geometry.BlenderBuilder(exe), lambda: True))
    proof = ev.measure(built, POINT, model)
    shots = ev.cameras(ev.access.geometry(c, built[1]), "south", SITE, proof["route"])
    return built, proof, dict(station=shots["station"], front=shots["front"]), model


def test_actual_same_mesh_post_build_choice_and_anonymity(actual):
    built, prior, shots, model = actual
    paths = model["sourcePaths"]
    frozen = deepcopy(shots)
    views, images = ev.frames(built, POINT, shots, paths)
    assert views["front"]["partPx"][2] == 0
    calls, logs, captured = [], [], {}

    def ask(role, action, guide, data, *, images):
        assert role == "Q" and action == "assess"
        assert digest(images[0]) == views["station"]["hash"]
        assert not any(
            s in str(data)
            for s in (
                "level1",
                "cap",
                "secret",
                "prompt",
                "previous",
                "wine",
                "brass",
                "profile",
                "parent",
                "reason",
            )
        )
        calls.append(guide)
        if guide == v.BLIND:
            assert digest(images[1]) == views["front"]["hash"]
            assert data["parts"][2][1][1] == 0
            _, projected, covered, _ = next(r for r in data["zero"][1] if r[0] == 3)
            assert projected == covered > 0
            return dict(
                observed="初看",
                unknown="后件不可见",
                features=[
                    claim(xy=data["parts"][1][2][0], ids=[2]),
                    dict(
                        kind="target",
                        view=2,
                        ids=[3],
                        state="occluded",
                        xy=None,
                        reason="被前件遮住",
                    ),
                ],
                relook=dict(view=2, xy=None, id=3, reason="遮挡"),
            )
        if guide == v.CHOOSE:
            assert data["geometry"]["opposite"][0] >= v.MIN_PX
            assert (
                data["geometry"]["front"][0] == 0 and data["geometry"]["front"][1] > 0
            )
            assert "front" not in data["available"]
            return dict(view="opposite", reason="看背面")
        assert guide == v.RECHECK and len(images) == 2
        assert data["target"] == 3 and "初看" not in str(data)
        first, second, third = data["parts"]
        assert third[2][1] and third[0] == 3
        return dict(
            observed="可见块状物",
            unknown="用途",
            features=[
                claim("surface", ids=[3], xy=third[2][1], view=2),
                claim(ids=[3], xy=third[2][1], view=2),
                claim(ids=[3], xy=second[2][1], view=2),
            ],
            relook=dict(view=2, id=3, xy=None, reason="再次"),
        )

    run = SimpleNamespace(
        ask=ask,
        log=lambda event, **kw: logs.append(kw),
        capture=lambda tag, imgs: captured.update(imgs),
    )
    task = SimpleNamespace(id="secret")
    proof = v.record_geometry(
        run, task, "secret", built, deepcopy(prior), shots, paths, log=trials.log
    )
    assert shots == frozen and proof["views"] == views
    assert calls == [v.BLIND, v.CHOOSE, v.RECHECK]
    assert [r["stage"] for r in logs] == ["measured", "vision_request", "observed"]
    assert logs[1]["paths"] == paths
    assert captured["station"] == images["station"]
    assert (
        digest(captured["opposite"])
        == proof["visionSelection"]["candidates"]["opposite"]["hash"]
    )
    report = v.describe(proof)["vision"]
    assert (
        report["pair"] == ["station", "front"] and proof["blind"]["observed"] == "初看"
    )
    assert report["eligible"] and report["direct"] == [1]
    assert report["features"][1]["state"] == "occluded"
    assert 3 in report["presence"]["unresolvedIds"]
    follow = report["relook"]
    assert follow["targetFeatureBound"] and follow["repeatRejected"]
    second = follow["vision"]
    assert second["pair"] == ["station", "opposite"]
    assert [r["state"] for r in second["features"]] == ["seen", "unclear", "unclear"]
    assert second["features"][1]["basis"] == "表面可见，未形成外缘"
    assert second["features"][2]["hit"] == 2
    assert second["features"][2]["conflict"] == "id"
    assert (
        ev.guard(dict(kit=model, built=built, shots=shots, proof=proof), built)["views"]
        == views
    )
    canonical(proof)


def test_wrong_receipt_or_instance_rejected_before_q(actual):
    built, proof, shots, model = actual
    paths = model["sourcePaths"]
    wrong = deepcopy(proof)
    wrong["parts"][1]["parent"] = 0
    for p, ids in [
        (dict(proof, assetHash="other"), paths),
        (wrong, paths),
        (proof, paths[::-1]),
        (proof, []),
    ]:
        with pytest.raises(Invalid):
            v.record_geometry(None, None, "", built, p, shots, ids, log=None)
    with pytest.raises(Invalid, match="修改上下文"):
        v.record_geometry(
            SimpleNamespace(approved_changes=["secret"]),
            None,
            "",
            built,
            proof,
            shots,
            paths,
            log=None,
        )


@pytest.mark.parametrize(
    "choice,status",
    [
        (dict(view="invented", reason="不可用"), "invalid"),
        (dict(view="front", reason="旧图"), "invalid"),
        (dict(stop="已有充分观察"), "declined"),
    ],
)
def test_invalid_supplement_keeps_frozen_view(monkeypatch, choice, status):
    frame = dict(
        partPx=[27, 0], supportPx=30, cameraMdeg=[[0, -1, 2], [0, 0, 1], 61], hash="old"
    )
    extra = dict(frame, partPx=[19, 32], hash="new")
    monkeypatch.setattr(
        ev, "project", lambda *a, **kw: (dict(cw=extra), {}, dict(cw=np.zeros((4, 4))))
    )
    monkeypatch.setattr(v.vision_points, "coverage", lambda *a: [32, 32, False])
    views = dict(station=frame, front=frame)
    run = SimpleNamespace(ask=lambda *a, **kw: choice)
    images = dict(station=b"", front=b"")
    name, receipt = v.supplement(
        run,
        None,
        None,
        ["a", "b"],
        {},
        views,
        images,
        {k: np.zeros((3, 3)) for k in views},
        samples=dict(front=None, station=None, cw=None),
        focus=dict(status="requested", target=2),
        primary=2,
    )
    assert name == "front" and receipt["status"] == status
    assert "cw" not in images and receipt["candidates"]["cw"]["hash"] == "new"


def test_legacy_and_invalid_feature_arrays_are_distinct():
    report = dict(
        controlCommon=[1], pairCommon=[1], direct=[2], structured=False, legacy=True
    )
    assert not v.eligible(dict(vision=report))
    report["direct"] = [1]
    assert v.eligible(dict(vision=report))
    report["legacy"] = False
    assert not v.eligible(dict(vision=report))


def test_station_must_match_measurement(actual):
    built, proof, shots, model = actual
    moved = deepcopy(shots)
    moved["station"][0][0] += 0.1
    with pytest.raises(Invalid, match="站位"):
        v.record_geometry(
            None, None, "", built, proof, moved, model["sourcePaths"], log=None
        )
