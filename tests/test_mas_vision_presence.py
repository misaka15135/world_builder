"""VisionContent-3. Offline Q receipts, WIR-C2 ENU m, HFOV degrees and xy pixels."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import vision_content as v
from wb import vision_presence as presence
from wb.common import Invalid, canonical


def row(kind, state, xy, ids=None):
    return dict(kind=kind, state=state, view=1, ids=ids or [], xy=xy, reason="原始说明")


def replay(monkeypatch, rows, *, touch=(), bound=False, solo=0, blocked=True):
    """A support, one neighbour, background and optionally an ID in the second view."""
    leaves = ["g/a"] if bound else []
    proof = dict(
        support="g/top",
        touch=list(touch),
        assetHash="m",
        cellsHash="w",
        route=dict(standingM=[0, -1]),
    )
    shots = dict(
        station=[[0, -1, 1.62], [0, 0, 1], 86],
        front=[[0, -1, 1.24], [0, 0, 1], 61],
    )
    monkeypatch.setattr(v, "bind", lambda *args: (leaves, {}))
    monkeypatch.setattr(v.vision_points, "stacked", lambda *args: (leaves, {}))

    def project(built, point, poses, paths, *, samples):
        views, masks = {}, {}
        for name, pose in poses.items():
            mask = np.zeros((12, 20), dtype=int)
            mask[0, :2] = -1
            if bound and name == "front":
                mask[2:7, 2:7] = 1
            masks[name] = mask
            front = mask + 1
            front[0, 1] = 3
            samples[name] = (
                np.ones((12, 20, 3), dtype=np.uint8),
                front,
                [None, point, "g/a", "g/neighbor"],
                {"g/a": "mesh", point: (point, np.ones((1, 3, 3)), np.ones((1, 3)))},
            )
            views[name] = dict(
                cameraMdeg=pose,
                hash=name,
                supportPx=int((mask == 0).sum()),
                partPx=[int((mask == 1).sum())] if paths else [],
            )
        return views, {k: k.encode() for k in views}, masks

    def raster(meshes, eye, aim, width, hfov):
        mask = np.zeros((12, 20), dtype=int)
        if meshes[0] != "mesh":
            mask[:8] = 1
            return None, mask
        assert width == 20 and hfov == 86
        mask[3, 2 : 2 + solo] = 1
        if not blocked:
            mask[0, 0] = 1
        return None, mask

    monkeypatch.setattr(v.evidence, "project", project)
    monkeypatch.setattr(presence.sight, "raster", raster)
    calls = []

    def ask(role, action, guide, data, *, images):
        calls.append(guide)
        assert role == "Q" and guide == v.BLIND and images == [b"station", b"front"]
        assert not any(
            k in str(data) for k in ("g/", "scope", "noDirectContact", "secret")
        )
        assert all(data["supportPoints"])
        return dict(
            observed="浅色面",
            unknown="连接不明",
            upper=[],
            features=rows,
            relook=dict(stop="不再补看"),
        )

    result = v.record_geometry(
        SimpleNamespace(ask=ask),
        SimpleNamespace(id="secret"),
        "base",
        None,
        proof,
        shots,
        [],
        log=lambda *a, **kw: None,
    )
    assert calls == [v.BLIND]
    packet = v.receipt(result)
    canonical(packet)
    assert packet["paths"] == leaves and packet["imageHashes"] == dict(
        station="station", front="front"
    )
    assert packet["vision"]["relook"]["focus"] == dict(
        status="declined", reason="不再补看"
    )
    assert not packet["vision"]["eligible"]
    return packet["vision"]


@pytest.mark.parametrize(
    "touch,scope,state",
    [
        ([], "noDirectContact", "missing"),
        (["other/leaf"], "unbound", "unclear"),
    ],
)
def test_carrier_point_is_not_a_target_or_proof_of_absence(
    monkeypatch, touch, scope, state
):
    report = replay(
        monkeypatch,
        [
            row("carrier", "seen", [5, 4]),
            row("target", "missing", [5, 4]),
            row("target", "missing", [1, 0]),
            row("carrier", "seen", [0, 0]),
            row("target", "missing", [4, 10]),
        ],
        touch=touch,
    )
    assert report["empty"] and report["relook"]["status"] == "empty"
    assert report["presence"]["scope"] == scope
    assert [r["state"] for r in report["features"]] == [
        "seen",
        state,
        "unclear",
        "unclear",
        "unclear",
    ]
    assert report["features"][2]["hitClass"] == "neighbor"
    assert report["features"][4]["hit"] == 0 and not report["features"][4]["onTop"]


def test_empty_legacy_reply_preserves_rejections_without_converting_q_claims(
    monkeypatch,
):
    xy = [[2, 1], [2, 2]] + [[1, 0]] * 5 + [[0, 0]]
    report = replay(monkeypatch, [row("outline", "seen", p) for p in xy])
    assert report["discarded"] == 8 and not report["features"]
    assert report["presence"]["upperEcho"] == "matched"
    assert report["presence"]["rejectedHits"] == dict(
        carrier=2, neighbor=5, background=1
    )
    for n, r in enumerate(report["rejectedPoints"], 1):
        assert r["index"] == n and r["xy"] == xy[n - 1] and r["reason"] == "原始说明"
        assert r["claim"] == "seen" and "件号" in r["basis"]
    assert report["rejectedPoints"][2]["neighbor"] == "g/neighbor"


@pytest.mark.parametrize(
    "solo,blocked,expected",
    [
        (0, True, "unclear"),
        (14, False, "unclear"),
        (14, True, "occluded"),
    ],
)
def test_zero_pixels_need_isolated_projection_and_blockers(
    monkeypatch, solo, blocked, expected
):
    hidden = row("target", "occluded", None, [1])
    report = replay(
        monkeypatch,
        [
            hidden,
            dict(hidden, view=2),
            row("target", "missing", [5, 4]),
            dict(hidden, xy=[1, 0]),
        ],
        touch=["g/a"],
        bound=True,
        solo=solo,
        blocked=blocked,
    )
    assert report["presence"]["scope"] == "bound"
    assert report["presence"]["zero"] == [
        [[1, solo + int(not blocked), solo, not blocked]],
        [],
    ]
    assert report["presence"]["unresolvedIds"] == [1]
    assert [r["state"] for r in report["features"]] == [expected, "unclear", "unclear"]
    assert report["rejectedPoints"][0]["hitClass"] == "neighbor"
    assert report["relook"]["status"] == "declined"


def test_control_veto_keeps_projection_evidence_before_q(monkeypatch):
    proof = dict(support="g/top", touch=["g/a"], route=dict(standingM=[0, -1]))
    paths = ["g/a", "g/b"]
    proof.update(assetHash="mesh", cellsHash="cells", paths=paths)
    shots = dict(
        station=[[0, -1, 1.62], [0, 0, 1], 86],
        front=[[0, -1, 1.24], [0, 0, 1], 61],
    )
    monkeypatch.setattr(v, "bind", lambda *args: (paths, {}))

    def project(built, point, poses, leaves, *, samples):
        samples.update(station=None)
        return (
            dict(
                station=dict(
                    cameraMdeg=shots["station"], supportPx=30, partPx=[0, 0], hash="a"
                ),
                front=dict(
                    cameraMdeg=shots["front"], supportPx=25, partPx=[10, 16], hash="b"
                ),
            ),
            {},
            dict(station=None),
        )

    monkeypatch.setattr(v.evidence, "project", project)
    monkeypatch.setattr(
        presence, "zero_parts", lambda *args: [[1, 24, 24, False], [2, 0, 0, False]]
    )
    logs = []
    with pytest.raises(Invalid, match=r"画内被遮件号=\[1\]，未决件号=\[2\]"):
        v.record_geometry(
            SimpleNamespace(),
            None,
            "A",
            None,
            proof,
            shots,
            paths,
            log=lambda run, task, stage, **kw: logs.append((stage, kw["proof"])),
        )
    assert len(logs) == 1 and logs[0][0] == "measured"
    veto = logs[0][1]["visibilityVeto"]["views"]
    assert list(veto) == ["station"] and veto["station"]["occluded"] == [1]
    assert not v.eligible(proof) and not v.receipt(proof)["eligible"]
