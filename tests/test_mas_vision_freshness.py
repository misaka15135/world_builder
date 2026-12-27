"""Vision r010. Offline WIR-C2 receipt checks. ENU m, HFOV degrees, image pixels."""

from types import SimpleNamespace

import numpy as np
import pytest

from wb import sight, vision_room_scope, vision_rooms
from wb.common import canonical, digest
from wb.tasks import Scheduler

ROOM = "level1/room1"
GROUP = ROOM + "/unit1"
LEAVES = [GROUP + "/panel1", GROUP + "/post1"]
TASK = SimpleNamespace(id="local")
PHYSICAL = [dict(id=ROOM, parts={"panel": 1, "post": 1})]
REQUEST = dict(id=ROOM, tool="doorway")
BEFORE = dict(id=ROOM, activity="取放", status="uncertain", reason="待补证")


class Offline:
    ready = vision = True

    def __init__(self):
        self.sent = []

    def request(self, role, action, guide, ctx, rec, **kwargs):
        assert role == "Q" and action == "assess"
        self.sent.append(ctx)
        if guide == vision_rooms.READ:
            assert ctx["physical"] == PHYSICAL and not kwargs
            return dict(uses=[dict(id=ROOM, observed="面板与立柱")])
        assert ctx["imageHashes"] == [digest(im) for im in kwargs["images"]]
        if len(self.sent) == 2:
            return dict(status="supported", path=GROUP, reason="首次回执")
        return dict(status="uncertain", path="", reason="改色后仍不能辨认")


def frame(color):
    """Same path, triangles, pose and coverage, different RGB."""
    triangles = np.array([[[-1, 0, 0], [1, 0, 0], [0, 0, 2]]], dtype=float)
    rgb, mask = sight.raster(
        [({"id": GROUP}, triangles, np.array([color], dtype=float))],
        [0, -3, 1],
        [0, 0, 1],
        80,
        78,
    )
    return sight.png(rgb), mask


def test_sender_binds_image_changes_even_when_pose_and_projection_are_identical():
    run = Scheduler(Offline(), "base")
    reading = vision_rooms.recognize(run, TASK, PHYSICAL, asset_hash="draft")
    dark, mask = frame([34, 24, 20])
    light, mask2 = frame([145, 95, 60])
    assert mask.any() and np.array_equal(mask, mask2) and dark != light
    context = dict(
        activity=BEFORE["activity"],
        blind=reading["uses"],
        observation=dict(
            id=ROOM,
            tool="doorway",
            groups=[dict(path=GROUP)],
            visiblePx={GROUP: int(mask.sum())},
        ),
    )
    old, new = [
        run.ask("Q", "assess", "复核", context, images=[image])
        for image in (dark, light)
    ]
    # Scheduler copies context. Only the actual sent payload has the image stamps.
    assert "imageHashes" not in context
    _, first, second = run.model.sent
    assert run.calls[1]["inputHash"] == digest(canonical(first))
    assert run.calls[2]["inputHash"] == digest(canonical(second))
    assert run.calls[1]["inputHash"] != run.calls[2]["inputHash"]

    def check(sent, answer, asset_hash):
        return vision_room_scope.probe(
            reading,
            REQUEST,
            BEFORE,
            sent,
            answer,
            asset_hash=asset_hash,
            image_hashes=run.calls[2]["imageHashes"],
        )

    wrong = check(first, old, "draft")
    assert wrong["state"] == "imageMismatch" and "after" not in wrong
    assert check(second, new, "changed")["state"] == "stale"
    current = check(second, new, "draft")
    assert current["applicable"] and current["after"]["status"] == "uncertain"
    assert len(run.calls) == 3


def test_identical_physical_input_does_not_rebind_prior_objections():
    run = Scheduler(Offline(), "base")
    old = vision_rooms.recognize(run, TASK, PHYSICAL, asset_hash="original")

    def uncertain(*args, **kwargs):
        return dict(uses=[dict(id=ROOM, observed="表面不清", status="uncertain")])

    run.model.request = uncertain
    current = vision_rooms.recognize(run, TASK, PHYSICAL, asset_hash="replacement")
    assert current["physicalHash"] == old["physicalHash"]
    assert old["ready"] and not current["ready"]
    summary = vision_rooms.pending(REQUEST, {}, current)
    assert summary["assessment"]["decision"] == "uncertain"
    assert summary["blindGaps"]["objections"][0]["observed"] == "表面不清"
    assert len(run.calls) == 2


@pytest.mark.parametrize("state", ["match", "uncertain", "missing"])
def test_same_group_and_leaf_names_do_not_transfer_old_status_to_new_asset(state):
    verdict = dict(status=state, reason="旧局部判断")
    if state == "match":
        verdict.update(
            corePaths=LEAVES, primaryPaths=LEAVES[:1], surfacePaths=LEAVES[1:]
        )
    local = dict(
        query=dict(target=ROOM, quote="仍需核实的活动"),
        assessment=dict(checks=[dict(id=ROOM)], reason="旧稿理由"),
        existing=dict(
            choice=dict(path=GROUP),
            assetHash="previous",
            verdict=verdict,
        ),
    )
    c = SimpleNamespace(index=SimpleNamespace(paths=LEAVES))
    old = vision_room_scope.pending(local, (c, SimpleNamespace(id="previous")))
    new = vision_room_scope.pending(local, (c, SimpleNamespace(id="current")))
    assert old["status"] == state and old["state"] == "scoped"
    assert new["state"] == "stale" and new["quote"] == old["quote"]
    assert "status" not in new and "finding" not in new and "待复核" in new["reason"]
