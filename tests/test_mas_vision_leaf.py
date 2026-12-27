"""VisionLeaf-1. Offline Sight-1 masks, ENU m, HFOV degrees and image pixels."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import vision_leaf as leaf
from wb.common import canonical, digest
from wb.model import InvalidModelReply

PATH = "level1/entry/unit1/top1"
KEYS = ("threshold", "passage", "west")
VIEWS = {
    k: dict(cameraMdeg=[[i, -1, 2], [0, 0, 1], 78], imageHash=digest(k.encode()))
    for i, k in enumerate(KEYS)
}
FRAMES = {k: k.encode() for k in KEYS}


def claim(n, state, xy=None, **kw):
    return dict(view=n, state=state, xy=xy, reason="图内证据", **kw)


def test_contact_claim_needs_both_a_real_top_point_and_no_measured_contacts():
    mask = np.zeros((4, 4), int)
    mask[0, 0] = -1
    top = mask == 0
    top[3] = False
    row = claim(1, "seen", [1, 1], emptyXY=[2, 1])
    assert leaf.check(row, {}, mask, top, [])["directContact"] == "missing"
    for xy, touch in [([0, 0], []), ([2, 3], []), ([2, 1], ["part"]), ([True, 1], [])]:
        answer = leaf.check(dict(row, emptyXY=xy), {}, mask, top, touch)
        assert answer["directContact"] == "unknown" and answer["state"] == "seen"
    assert leaf.check(dict(row, xy=[0, 0]), {}, mask, top, [])["state"] == "unclear"


@pytest.mark.parametrize(
    "state,projected,covered,outside,expected",
    [
        ("outside", 0, 0, None, "unclear"),
        ("outside", 0, 0, True, "outside"),
        ("outside", 20, 20, False, "unclear"),
        ("occluded", 0, 0, True, "unclear"),
        ("occluded", 20, 19, False, "unclear"),
        ("occluded", 20, 20, False, "occluded"),
        ("missing", 0, 0, True, "unclear"),
    ],
)
def test_zero_visible_pixels_alone_prove_neither_absence_nor_occlusion(
    state,
    projected,
    covered,
    outside,
    expected,
):
    data = dict(leafPx=0, projectedPx=projected, coveredPx=covered, outside=outside)
    result = leaf.check(claim(1, state), data, None, None, [])
    assert result["state"] == expected and result["directContact"] == "unknown"


@pytest.mark.parametrize(
    "changes",
    [
        dict(authorized=False),
        dict(vision=False),
        dict(approved_changes=["改动"]),
        dict(edit_target="edit"),
        dict(frames=None),
        dict(frames=dict(FRAMES, west=b"")),
        dict(views={}),
        dict(asset_hash="old"),
        dict(path="unbound"),
    ],
)
def test_no_visual_claim_or_fallback_call_without_scope_and_actual_images(changes):
    args = dict(
        authorized=True, asset_hash="current", path=PATH, views=VIEWS, frames=FRAMES
    )
    run = SimpleNamespace(
        model=SimpleNamespace(vision=changes.get("vision", True)),
        approved_changes=changes.get("approved_changes"),
        edit_target=changes.get("edit_target"),
    )
    args.update({k: v for k, v in changes.items() if k in args})
    built = (
        SimpleNamespace(index=SimpleNamespace(paths=[PATH])),
        SimpleNamespace(id="current"),
    )
    result = leaf.read(run, built, **args)
    assert result["status"] == "unverified" and "views" not in result


@pytest.fixture
def review(monkeypatch):
    """One visible fragment, a wholly offscreen leaf and a visible side view."""
    c = SimpleNamespace(index=SimpleNamespace(paths=[PATH]), cells=[[1, 2, 3]])
    built = (c, SimpleNamespace(id="current"), [])

    def project(built, point, shots, paths, *, samples):
        assert point == PATH and not paths and list(shots) == list(KEYS)
        masks = {k: np.full((12, 20), -1, int) for k in KEYS}
        masks["threshold"][5:7, 2:4] = 0
        masks["west"][4:9, 9:16] = 0
        fresh = {}
        for k, mask in masks.items():
            samples[k] = (None, np.ones_like(mask), None, {PATH: "only-mesh"})
            fresh[k] = dict(
                hash=VIEWS[k]["imageHash"], supportPx=int((mask == 0).sum())
            )
        return fresh, FRAMES, masks

    monkeypatch.setattr(leaf.content_evidence, "project", project)
    monkeypatch.setattr(leaf.access, "geometry", lambda *a: {PATH: [0, 0, 0, 1, 1, 1]})
    monkeypatch.setattr(leaf.vision_presence, "top_mask", lambda m, *a: m == 0)
    monkeypatch.setattr(
        leaf.vision_presence.sight,
        "raster",
        lambda meshes, eye, *a: (None, np.full((12, 20), int(eye[0] != 1), int)),
    )

    def framing(meshes, pose):
        assert meshes == ["only-mesh"] and pose == VIEWS["passage"]["cameraMdeg"]
        return dict(outside=[PATH])

    def invoke(rows, frames=FRAMES):
        calls = []

        def ask(role, action, guide, data, *, images, retry):
            assert (role, action, retry) == ("Q", "assess", False)
            assert images == list(FRAMES.values()) and set(data) == {"views"}
            assert not any(
                k in str(data)
                for k in (*KEYS, "level1", "top1", "intent", "assetHash", "purpose")
            )
            calls.append(data)
            if rows is None:
                raise InvalidModelReply("invalid")
            return dict(views=rows)

        run = SimpleNamespace(model=SimpleNamespace(vision=True), ask=ask)
        result = leaf.read(
            run,
            built,
            PATH,
            VIEWS,
            frames,
            asset_hash="current",
            authorized=True,
            framing=framing,
        )
        canonical(result)
        return result, calls

    return invoke


def test_side_view_only_supports_itself_and_no_automatic_semantic_pass(review):
    rows = [claim(1, "seen", [2, 5]), claim(2, "outside"), claim(3, "seen", [12, 5])]
    result, calls = review(rows)
    assert len(calls) == 1 and result["order"] == list(KEYS)
    assert [v["observation"]["state"] for v in result["views"].values()] == [
        "seen",
        "outside",
        "seen",
    ]
    assert result["views"]["threshold"]["coveredPx"] == 236
    assert "eligible" not in result and "decision" not in result
    result, _ = review([rows[0], claim(2, "seen", [12, 5]), rows[2]])
    assert result["status"] == "unverified"
    assert result["views"]["passage"]["observation"]["state"] == "unclear"
    assert result["views"]["west"]["observation"]["state"] == "seen"


def test_duplicates_missing_and_unreadable_results_cannot_trigger_another_call(review):
    result, calls = review([claim(1, "seen", [2, 5])] * 2 + [claim(2, "outside")])
    assert len(calls) == 1 and result["status"] == "unverified"
    assert result["views"]["threshold"]["observation"]["state"] == "unclear"
    result, calls = review(None)
    assert len(calls) == 1 and result["status"] == "unverified"


def test_mismatched_image_cannot_reach_q(review):
    result, calls = review([], dict(FRAMES, threshold=FRAMES["west"]))
    assert not calls and result["status"] == "unverified"
