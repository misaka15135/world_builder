"""Versioned landmark contract and physical placement checks. No model access."""

import json

import numpy as np
import pytest

from wb.common import Invalid, canonical
from wb.game_map import bespoke
from wb.geometry import validate_mesh
from wb.scene import solids

CONTEXT = dict(
    intent="建造悬崖气象园",
    district=dict(name="潮汐实验场", role="zone2"),
    purpose="海雾采样站，侧墙斜收，拱筒屋顶和迎风侧采集器",
    style="矿物白与氧化铜",
    sizeM=[17.2, 11.6, 8.8],
    palette=["patina", "ivory", "brass"],
)
STATION = dict(
    feature="拱筒顶、倾斜墙面和迎风采集柱",
    parts=[
        "box stone 50 50 4 100 100 8",
        ["profile", "ivory", 55, 70, [[23, 55], [77, 55], [95, 8], [5, 8]]],
        "block iron 50 55 58 65 77 7",
        "vault patina 50 55 75 60 69 29",
        "facade slate 50 20 32 48 3 22",
        "rail brass 50 17 66 55 4 11",
        "beam copper 8 9 7 29 26 48 4",
        "cylinder zinc 85 47 40 6 6 66 y 3 18",
        ["ball", "sky", 85, 47, 74, 8, 8, 8, ["y", 3, 18]],
    ],
)


class Session:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []
        self.warnings = []

    def ask(self, role, action, guide, ctx, task, retry=True):
        assert (role, action, task) == ("E", "build", "local")
        assert not retry
        self.calls.append((guide, ctx))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _verify(mesh, size, record):
    asset, mats = mesh.pack("station", "game")
    assert record["materials"] == mats
    # The record is independent of the map adapter's generated texture UVs.
    assert record["meshId"] == mesh.pack("station")[0].id
    assert record["triangles"] == len(asset.mesh["indices"]) // 3 <= bespoke.TRI_LIMIT
    points = validate_mesh(asset.mesh, len(mats))
    lo = np.array([-size[0] / 2, -size[1] / 2, 0.0])
    np.testing.assert_allclose(points.min(0), lo, atol=1e-6)
    np.testing.assert_allclose(points.max(0), lo + size, atol=1e-6)
    bodies = [b for p in solids(asset.mesh, points) for b in p.decompose()]
    connected = [bodies.pop()]
    while connected:
        support = connected.pop()
        for b in bodies[:]:
            if b.min_gap(support, 0.01) <= 1e-6:
                connected.append(b)
                bodies.remove(b)
    assert not bodies
    restored, dims = bespoke.restore(json.loads(canonical(record)))
    assert dims == size == record["sizeM"]
    assert restored.buffers() == mesh.buffers()


HALL = [
    "box stone 50 50 7 100 100 14",
    "box oak 50 52 45 78 70 62",
    "gable red 50 52 88 82 74 24",
    "facade brass 25 24 41 12 4 15",
]


def test_hall_resolves_a_buried_glazed_bay_and_scales_the_plinth_in_metres():
    mesh, size, r = bespoke.generate(
        Session(dict(form="building", parts=HALL)),
        "local",
        dict(CONTEXT, sizeM=[18, 13, 12]),
    )
    changes = {c["type"]: c for c in r["adjustments"]}
    assert r["version"] == "MapBespoke-2" and changes["face"]["offsetM"] > 0
    assert changes["plinth"]["fromM"] == 1.68
    assert mesh.blocks["stone"][0][0][:, 2].max() <= 0.4
    assert {"entry", "window", "roof", "cornice"} <= changes["finish"]["counts"].keys()
    _verify(mesh, size, r)


def test_object_exemption_and_legacy_recipe_preserve_authored_geometry():
    mesh, size, r = bespoke.generate(
        Session(dict(form="object", parts=HALL)), "local", CONTEXT
    )
    assert r["adjustments"] == []
    _verify(mesh, size, r)
    r.pop("form")
    r["version"] = "MapBespoke-1"
    _verify(mesh, size, r)


def test_high_braced_platform_has_load_bearing_posts_and_no_fake_windows():
    parts = [
        "box stone 50 50 4 100 100 8",
        "beam steel 20 20 6 80 80 84 4",
        "beam steel 20 80 6 80 20 84 4",
        "box steel 50 50 84 86 86 6",
    ]
    mesh, size, r = bespoke.generate(
        Session(dict(form="structure", parts=parts)),
        "local",
        dict(CONTEXT, sizeM=[14, 14, 39]),
    )
    assert r["adjustments"][-1]["counts"] == {"stanchions": 1}
    _verify(mesh, size, r)


@pytest.mark.parametrize("tool", ["clock", "wheel"])
def test_operational_feature_is_visible_on_the_outer_wall(tool):
    parts = HALL[:-1] + [f"{tool} brass 50 28 46 24 4 29"]
    mesh, size, record = bespoke.generate(
        Session(dict(form="building", parts=parts)), "local", CONTEXT
    )
    assert not record["fallback"]
    assert any(c["type"] == "face" and c["tool"] == tool for c in record["adjustments"])
    assert len(mesh.blocks["brass"]) >= 4
    _verify(mesh, size, record)


def test_missing_wall_below_glazed_gable_gets_an_enclosure():
    parts = [
        "box stone 50 50 4 100 100 8",
        "facade glass 50 12 40 25 4 66",
        "box slate 50 50 73 85 80 4",
        "gable red 50 50 87 90 84 26",
    ]
    mesh, size, r = bespoke.generate(
        Session(dict(form="building", parts=parts)), "local", CONTEXT
    )
    assert any(c["type"] == "wallShell" for c in r["adjustments"])
    _verify(mesh, size, r)


def test_dome_sits_above_the_lower_slab():
    parts = [
        "box stone 50 50 14 96 88 12",
        "dome glass 50 50 21 70 70 42",
        "box white 50 50 39 10 10 18",
        "cylinder steel 50 50 61 4 4 30",
    ]
    mesh, size, r = bespoke.generate(
        Session(dict(form="structure", parts=parts)), "local", CONTEXT
    )
    assert any(c["type"] == "domeSeat" for c in r["adjustments"])
    assert (
        abs(
            mesh.blocks["glass"][0][0][:, 2].min()
            - mesh.blocks["stone"][0][0][:, 2].max()
        )
        < 0.05
    )
    _verify(mesh, size, r)


def test_free_profile_beam_and_attachments_are_built_in_metres():
    run = Session(STATION)
    mesh, size, record = bespoke.generate(run, "local", CONTEXT)
    assert not record["fallback"] and record["attempts"] == 1
    assert record["source"] == "agent" and record["feature"] == STATION["feature"]
    assert len(run.calls) == 1
    _, ctx = run.calls[0]
    assert all(ctx[k] == v for k, v in CONTEXT.items())
    assert {"profile", "beam", "vault"}.issubset(op[0] for op in record["ops"])
    assert len(mesh.blocks["sky"]) == 3
    assert max(points[:, 1].max() for points, _, _ in mesh.blocks["glass"]) < 0
    _verify(mesh, size, record)
    record["ops"][5][4] += 1
    with pytest.raises(Invalid):
        bespoke.restore(record)


def test_supports_are_verified_on_the_curved_surface():
    # This instrument touches the dome's bounding box, but floats over its skin.
    run = Session(
        dict(
            parts=[
                "box stone 50 50 2 100 100 4",
                "dome brass 50 50 43 82 82 80",
                "cylinder teal 75 50 78 4 4 8",
                "box ink 50 10 4 40 6 4",
            ]
        )
    )
    mesh, size, record = bespoke.generate(run, "local", CONTEXT)
    assert any(a["type"] == "bracket" for a in record["adjustments"])
    _verify(mesh, size, record)


@pytest.mark.parametrize(
    "error",
    [
        {"parts": ["box steel 50 50 50 100 100 100"]},
        dict(parts=STATION["parts"] + ["box unknown 50 50 50 1 1 1"]),
        dict(
            parts=STATION["parts"]
            + [["profile", "stone", 50, 50, [[1, 2], [3, 4], [5, 6]]]]
        ),
        dict(parts=STATION["parts"] + ["gear iron 50 50 10 2 2 2 x 24 2"]),
        dict(parts=STATION["parts"] + ["beam iron 1 2 3 1 2 3 1"]),
        dict(
            parts=[
                "box steel 10 10 3 20 20 6",
                "box oak 10 10 9 20 20 6",
                "box brick 10 10 15 20 20 6",
                "vault copper 94 94 94 6 6 6",
            ]
        ),
    ],
)
def test_bad_design_gets_one_informed_retry(error):
    run = Session(error, STATION)
    mesh, size, record = bespoke.generate(run, "local", CONTEXT)
    assert record["attempts"] == 2 and not record["fallback"]
    assert record["failures"][0] in run.calls[1][1]["correction"]
    _verify(mesh, size, record)


def test_truncation_changes_instructions_and_counts_as_an_attempt():
    run = Session(Invalid("模型响应被截断"), STATION)
    _, _, record = bespoke.generate(run, "local", CONTEXT)
    assert len(run.calls) == 2 and not record["fallback"]
    assert run.calls[0][0] != run.calls[1][0] and "简短" in run.calls[1][0]
    assert "模型响应被截断" in run.calls[1][1]["correction"]


def test_verbose_rows_are_compacted_without_losing_windows_or_recalling_model():
    windows = [f"box sky {x} 15 31 3 3 10" for x in range(10, 91, 4)]
    run = Session(
        dict(
            parts=[
                "box stone 50 50 4 100 100 8",
                "box oak 50 55 41 96 79 68",
                "gable copper 50 55 86 100 83 28",
                "panel brass 50 15 15 15 4 14",
                *windows,
            ]
        )
    )
    mesh, size, record = bespoke.generate(run, "local", CONTEXT)
    assert len(run.calls) == 1
    assert record["ops"][-1][8] == ["x", len(windows), 4]
    assert len(mesh.blocks["sky"]) == len(windows)
    _verify(mesh, size, record)


def test_checkpoint_restores_validated_operations_without_another_request():
    class Checkpoint:
        saved = None

        def identity(self, role, action, guide, ctx, task):
            return role, action, guide, task

        def save(self, key, reply):
            self.saved = reply

        def take(self, key):
            return self.saved

    run = Session(STATION)
    run.checkpoint = Checkpoint()
    first = bespoke.generate(run, "local", CONTEXT)
    second = bespoke.generate(run, "local", CONTEXT)
    assert len(run.calls) == 1
    assert first[2] == second[2]
    _verify(*second)


@pytest.mark.parametrize(
    "name", ["双龙门", "极地天文台", "风暴灯塔", "机械作坊", "风信子交易所"]
)
def test_named_substitute_is_explicit_and_restorable(name):
    run = Session(Invalid("模型响应被截断"), Invalid("模型响应被截断"))
    mesh, size, record = bespoke.generate(run, "local", dict(CONTEXT, purpose=name))
    assert len(run.calls) == record["attempts"] == 2
    assert record["fallback"] and record["source"] == "fallback" and record["reason"]
    assert run.warnings and record["feature"] in run.warnings[0]
    _verify(mesh, size, record)


@pytest.mark.parametrize("message", ["模型通信失败或超时", "鉴权失败", "任务已取消"])
def test_operational_errors_cannot_be_hidden_by_a_substitution(message):
    run = Session(Invalid(message))
    with pytest.raises(Invalid, match=message):
        bespoke.generate(run, "local", CONTEXT)
    assert len(run.calls) == 1


def test_malformed_accessory_after_retry_preserves_verified_primary_mesh():
    incomplete = dict(parts=[*STATION["parts"], "box steel 55 1 10"])
    assert len(incomplete["parts"]) >= 8
    run = Session(incomplete, incomplete)
    mesh, size, record = bespoke.generate(run, "local", CONTEXT)
    assert record["source"] == "partial" and record["omitted"] == len(
        incomplete["parts"]
    )
    assert not record["fallback"] and run.warnings
    _verify(mesh, size, record)
