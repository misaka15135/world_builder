"""Metric comparisons remain distinct from evidence of in-scene visibility."""

from math import pi

import pytest

from wb.assetlib_scene import evidence
from wb.common import Invalid, canonical, digest

from .test_mas_assetlib_design import look, order, session
from .test_mas_assetlib_scene import scene


def setup_pair(tmp_path):
    d = session(tmp_path)
    d.read(dict(tool="search", query="凳子", reason="查找"))
    d.read(dict(tool="inspect", ids=["c1"], reason="观察"))
    assert "compare" not in d.menu()
    d.bind(scene())
    return d


def compare(**params):
    return dict(
        tool="compare",
        reason="对照实际边界",
        target="desk",
        path="part1",
        view="front",
        span_m=5,
        **params,
    )


def test_metric_pair_does_not_assert_scene_visibility(tmp_path):
    d = setup_pair(tmp_path)
    photos = []

    def vision(views, images):
        assert views == ["front", "front"]
        photos.extend(map(digest, images))
        return ["第一件轮廓", "第二件轮廓"]

    d.reader.vision = vision
    before = (d.catalog.root / "catalog.json").read_bytes()
    pair = d.read(compare(candidate="c1", yaw_rad=0))
    assert pair["status"] == "observed"
    assert pair["camera"]["pixelsPerM"] == 160
    assert pair["camera"]["imageSizePx"] == [800, 480]
    left, right = pair["existing"], pair["alternative"]
    assert [left["pngSHA256"], right["pngSHA256"]] == photos
    assert left["yawRad"] == pytest.approx(pi / 2)
    assert left["path"] == "part1" and left["scene"] == d.scene
    assert right["sizeM"] == pytest.approx([0.2, 0.6, 0.4])
    x0, _, x1, _ = right["outline"]["boundsPx"]
    assert right["subjectSizePx"][0] == x1 - x0 + 1
    assert right["frameFraction"] == right["pixels"] / (800 * 480)
    assert x1 - x0 == pytest.approx(32, abs=2)
    assert evidence(d.reader)["existingEvidence"] == []
    d.reader.vision = None
    replay = d.read(compare(candidate="c1", yaw_rad=0))
    assert replay["pairId"] == pair["pairId"] and replay["status"] == "unconfirmed"
    assert b"Ignore all" not in canonical(pair)
    assert (d.catalog.root / "catalog.json").read_bytes() == before


@pytest.mark.parametrize(
    "changes",
    [
        {"candidate": "c2"},
        {"span_m": 0.1},
        {"path": "unknown"},
        {"view": []},
        {"yaw_rad": False},
        {"trial_scene": "no"},
    ],
)
def test_invalid_pair(tmp_path, changes):
    d = setup_pair(tmp_path)
    with pytest.raises(Invalid):
        d.read(compare(candidate="c1", yaw_rad=0) | changes)


def test_design_pair_after_adaptation_and_moved_trial(tmp_path):
    d = setup_pair(tmp_path)
    pre = d.read(compare(candidate="c1", yaw_rad=pi / 2))
    assert pre["alternative"]["sizeM"] == pytest.approx([0.6, 0.2, 0.4])
    receipt = d.execute(
        order(
            "adapt",
            edit={"uniform": {"axis": "Z", "target_m": 0.2}},
            selected="c1",
            reasons={"c1": "检验局改"},
        )
    )

    def place(x):
        return d.place(
            receipt["id"], site=look(d), xy_m=[x, 4], yaw_rad=pi / 2, reason="对照"
        )

    t = place(14)
    post = d.read(compare(trial_id=t["id"]))
    assert pre["existing"] == post["existing"]
    item = post["alternative"]
    assert (
        item["track"] == "A"
        and item["target"] == "first"
        and item["scene"] == t["scene"]
    )
    assert item["sizeM"] == pytest.approx([0.3, 0.1, 0.2])
    assert item["sourceRef"] == pre["alternative"]["sourceRef"]
    t2 = place(14.3)
    with pytest.raises(Invalid, match="当前"):
        d.read(compare(trial_id=t["id"]))
    assert d.read(compare(trial_id=t2["id"]))["pairId"] != post["pairId"]


def test_live_trial_invalidated_on_revision(tmp_path):
    d = setup_pair(tmp_path)
    tools = d.reader
    tools.call(dict(tool="decide", selected="c1", reasons={"c1": "核对修改"}))
    tools.call(dict(tool="reuse", reason="建立版本"))
    pose = dict(tool="place", site=look(d), xy_m=[14, 4], yaw_rad=0, reason="量测")
    trial = tools.call(pose)
    pair = tools.call(compare(trial_scene=trial["scene"]))
    assert pair["alternative"]["revision"] == trial["revision"]
    tools.call(
        dict(tool="revise", uniform={"axis": "Z", "target_m": 0.35}, reason="改高")
    )
    with pytest.raises(Invalid, match="重新试放"):
        tools.call(compare(trial_scene=trial["scene"]))
    updated = tools.call(pose)
    second = tools.call(compare(trial_scene=updated["scene"]))
    assert second["alternative"]["sizeM"][2] == pytest.approx(0.35)
    assert second["pairId"] != pair["pairId"]
    tools.call(dict(tool="undo", reason="撤销改高"))
    assert "submit" not in tools.menu()
    for stale in (trial, updated):
        with pytest.raises(Invalid, match="重新试放"):
            tools.call(compare(trial_scene=stale["scene"]))
    restored = tools.call(pose)
    with pytest.raises(Invalid, match="重新试放"):
        tools.call(compare(trial_scene=trial["scene"]))
    third = tools.call(compare(trial_scene=restored["scene"]))
    assert third["pairId"] not in (pair["pairId"], second["pairId"])
    assert third["alternative"]["pngSHA256"] == pair["alternative"]["pngSHA256"]
    assert third["alternative"]["revision"] != pair["alternative"]["revision"]
    assert tools.call(dict(tool="keep", reason="不予采纳")) == {"end": "kept"}


def test_stale_during_vision(tmp_path):
    d = setup_pair(tmp_path)

    def stale(angles, images):
        d.value.data["objects"][-1]["name"] = "变化"
        return ["一", "二"]

    d.reader.vision = stale
    with pytest.raises(Invalid, match="场景已变"):
        d.read(compare(candidate="c1", yaw_rad=0))
    assert not d.reader.comparisons
