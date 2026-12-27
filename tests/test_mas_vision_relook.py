"""VisionContent-2. Isolated mask fixtures, ENU metres, pixels, scripted Q only."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import vision_content as v
from wb import vision_points as points
from wb.common import canonical
from wb.model import InvalidModelReply


def test_support_graph_excludes_floating_and_adjacent_groups():
    boxes = {
        "g/top": [0, 0, 0, 4, 4, 1],
        "g/a": [0, 0, 1, 1, 1, 2],
        "g/b": [1, 0, 1, 2, 1, 2],
        "g/c": [0, 0, 2, 2, 1, 3],
        "g/d": [0, 0, 3, 1, 1, 4],
        "g/e": [1, 0, 3.01, 2, 1, 4],
        "other/f": [0, 0, 3, 1, 1, 4],
    }
    roots = ["g/b", "g/a"]
    leaves, parents = points.stacked(boxes, "g/top", roots)
    assert leaves == [*roots, "g/c", "g/d"]
    assert parents == {3: [1, 2], 4: [3]}
    assert points.stacked(boxes, "g/top", []) == ([], {})


def observation(monkeypatch, *, request, empty=False, repeat=False, failed=False):
    """A lower slab and a divider. Both are in-frame in the two control views."""
    boxes = {
        "g/top": [0, 0, 0, 1, 1, 1],
        "g/plate": [0, 0, 1, 1, 1, 1.02],
        "g/divider": [0, 0, 1.02, 0.03, 0.7, 1.1],
    }
    direct = [] if empty else ["g/plate"]
    proof = dict(
        support="g/top",
        touch=direct,
        assetHash="mesh",
        cellsHash="cells",
        route=dict(standingM=[0, -1]),
    )
    shots = dict(
        station=[[0, -1, 1.62], [0, 0, 1.02], 86], high=[[0, -1, 2.3], [0, 0, 1.02], 61]
    )
    monkeypatch.setattr(v, "bind", lambda *a: (direct, boxes))
    calls, events = [], []

    def raster(built, point, poses, paths, *, samples):
        assert paths == ([] if empty else ["g/plate", "g/divider"])
        views, photos, masks = {}, {}, {}
        for name, pose in poses.items():
            mask = np.zeros((12, 12), int)
            if paths:
                mask[1:6, :5] = 1
                mask[2:7, 5:10] = 2
            mask[8:, 8:] = -1
            masks[name] = mask
            raw = np.where(mask == -1, 1, 0)
            samples[name] = (
                np.full((12, 12, 3), 25, dtype=np.uint8),
                raw,
                [None, "g/unbound"],
                {},
            )
            key = "high" if repeat and name not in shots else name
            photos[name] = key.encode()
            views[name] = dict(
                cameraMdeg=pose, hash=key, supportPx=78, partPx=[25] * len(paths)
            )
        return views, photos, masks

    monkeypatch.setattr(v.evidence, "project", raster)
    monkeypatch.setattr(points, "coverage", lambda *a: [25, 25, False])

    def ask(role, action, guide, data, *, images):
        assert role == "Q" and action == "assess"
        assert not any(
            s in str(data)
            for s in ("g/", "plate", "divider", "secret", "unbound", "首看")
        )
        calls.append(guide)
        if guide == v.BLIND:
            assert images == [b"station", b"high"]
            assert data["upper"] == ([] if empty else [[2, [1]]])
            return dict(
                observed="首看",
                unknown="接合不明",
                relook=request,
                features=[
                    dict(
                        kind="surface",
                        view=1,
                        ids=[1],
                        xy=[6, 3],
                        state="seen",
                        reason="误指底板",
                    ),
                    dict(
                        kind="surface",
                        view=2,
                        ids=[],
                        xy=[9, 9],
                        state="unclear",
                        reason="未编号处",
                    ),
                    dict(
                        kind="outline",
                        view=1,
                        ids=[1],
                        xy=[3, 3],
                        state="seen",
                        reason="浅色",
                        rgb=[240, 240, 240],
                    ),
                    dict(
                        kind="surface",
                        view=1,
                        ids=[1],
                        xy=[2, 2],
                        state="unclear",
                        reason="不清楚",
                    ),
                    dict(
                        kind="surface",
                        view=1,
                        ids=[999],
                        xy=[8, 8],
                        state="seen",
                        reason="越界",
                    ),
                ],
            )
        if guide == v.CHOOSE:
            assert data["target"] == 2 and "opposite" in data["available"]
            return dict(view="opposite", reason="换面")
        assert guide == v.RECHECK and images == [b"station", b"opposite"]
        if failed:
            raise InvalidModelReply("invalid")
        return dict(
            observed="侧板",
            unknown="用途",
            features=[
                dict(
                    kind="surface",
                    view=2,
                    ids=[2],
                    xy=[6, 3],
                    state="seen",
                    reason="侧面",
                )
            ],
            relook=request,
        )

    run = SimpleNamespace(ask=ask)
    result = v.record_geometry(
        run,
        SimpleNamespace(id="secret"),
        "base",
        None,
        proof,
        shots,
        [],
        log=lambda *a, **kw: events.append(kw),
    )
    assert result["views"]["high"]["partPx"] == ([] if empty else [25])
    assert result["contactPaths"] == direct and events[-1]["paths"] == direct
    assert events[-1]["upperPaths"] == ([] if empty else ["g/divider"])
    canonical(result)
    return result, calls


POINT = dict(id=0, view=1, xy=[6, 3], reason="位置关系不清")


def test_semantic_relook_even_with_full_coverage(monkeypatch):
    result, calls = observation(monkeypatch, request=POINT)
    assert calls == [v.BLIND, v.CHOOSE, v.RECHECK]
    report = v.describe(result)["vision"]
    assert not report["eligible"] and report["controlCommon"] == report["direct"] == [1]
    assert report["upper"] == [dict(id=2, on=[1], leaf="divider", partPx=[25, 25])]
    wrong, other, color, uncertain = report["features"]
    assert (
        wrong["state"] == "unclear" and wrong["hit"] == 2 and wrong["conflict"] == "id"
    )
    assert (
        other["neighbor"] == "g/unbound"
        and other["xy"] == [9, 9]
        and other["hit"] == -1
    )
    assert color["conflict"] == "rgb" and color["state"] == "unclear"
    assert (
        uncertain["xy"] == [2, 2]
        and uncertain["hit"] == 1
        and uncertain["rgb"] == [25] * 3
    )
    assert (
        report["discarded"] == 1
        and report["rejectedPoints"][0]["neighbor"] == "g/unbound"
    )
    extra = report["relook"]
    assert (
        extra["repeatRejected"]
        and extra["targetFeatureBound"]
        and extra["focus"]["target"] == 2
    )
    assert extra["vision"]["features"][0]["state"] == "seen"
    assert result["blind"]["unknown"] == "接合不明"


@pytest.mark.parametrize(
    "request_data,status",
    [
        (dict(stop="足够"), "declined"),
        (dict(POINT, id=1), "conflict"),
        (dict(POINT, id=True), "conflict"),
        (dict(POINT, xy=[9, 9]), "invalid"),
        (dict(POINT, xy=[-1, 0]), "invalid"),
        (None, "notRequested"),
    ],
)
def test_no_implicit_relook(monkeypatch, request_data, status):
    proof, calls = observation(monkeypatch, request=request_data)
    assert calls == [v.BLIND]
    assert proof["vision"]["relook"]["status"] == status


def test_empty_support_has_no_target_even_if_q_invents_one(monkeypatch):
    result, calls = observation(monkeypatch, request=POINT, empty=True)
    report = v.describe(result)["vision"]
    assert calls == [v.BLIND] and report["empty"] and not report["eligible"]
    assert not report["partPx"] and not report["direct"]
    assert all(f["state"] == "unclear" and not f["ids"] for f in report["features"])
    assert "首看" not in result["blind"]["observed"]


def test_duplicate_hash_cannot_trigger_a_second_look(monkeypatch):
    result, calls = observation(monkeypatch, request=POINT, repeat=True)
    assert calls == [v.BLIND] and result["vision"]["relook"]["status"] == "unavailable"
    assert len(result["visionSelection"]["candidates"]) == 3


def test_invalid_second_reply_preserves_failed_shot_and_uncertainty(monkeypatch):
    result, calls = observation(monkeypatch, request=POINT, failed=True)
    assert calls == [v.BLIND, v.CHOOSE, v.RECHECK]
    extra = result["vision"]["relook"]
    assert extra["hash"] == "opposite" and extra["status"] == "unreadable"
    assert result["blind"]["unknown"] == "接合不明" and "vision" not in extra
