"""LightingOverhead-1. Synthetic isolated Mesh-1 fixtures in local ENU metres."""

from types import SimpleNamespace

import pytest

from wb import lighting_overhead as oh
from wb.common import Invalid, canonical, digest


def fixture(monkeypatch, x=0, z=3, occluded=False):
    mesh = dict(positions=[], indices=[], parts=[], components=dict(spans={}))
    slots = ["oak", "work_light"]
    cells = []

    def plate(key, x, z, slot):
        i = len(mesh["indices"])
        j = len(mesh["positions"]) // 3
        half = 0.1 if slot else 0.5
        mesh["positions"].extend(
            [
                x - half,
                -half,
                z,
                x + half,
                -half,
                z,
                x + half,
                half,
                z,
                x - half,
                half,
                z,
            ]
        )
        mesh["indices"].extend([j, j + 1, j + 2, j, j + 2, j + 3])
        mesh["parts"].append(dict(name="level1/" + slots[slot], slot=slot))
        mesh["components"]["spans"][key] = [i, 6]
        cells.append(["level1", "item", slots[slot]])

    plate("target", 0, 1, 0)
    plate("remote", 4, 1, 0)
    plate("emitter", x, z, 1)
    if occluded:
        plate("shelf", 0, 2, 0)
    asset = SimpleNamespace(mesh=mesh, id=digest(canonical(mesh)))
    monkeypatch.setattr(oh.components, "attach", lambda c, a: a)
    c = SimpleNamespace(
        index=SimpleNamespace(paths=list(mesh["components"]["spans"])), cells=cells
    )
    return c, asset, slots, {}


@pytest.mark.parametrize("blocked", [False, True])
def test_actual_vertical_sample_and_intervening_leaf(monkeypatch, blocked):
    built = fixture(monkeypatch, occluded=blocked)
    result = oh.measure(built, ["target", "remote"])
    assert result["targets"]["remote"] == []
    assert result["targets"]["target"] == [
        dict(
            emitter="emitter", gapM=2, surfaceM=1, blockers=["shelf"] if blocked else []
        )
    ]
    assert result["sourceAsset"] == built[1].id and result["materials"] == "kit"


@pytest.mark.parametrize("x,z", [(2, 3), (0, 0.3)])
def test_emitter_count_alone_is_insufficient(monkeypatch, x, z):
    result = oh.measure(fixture(monkeypatch, x, z), ["target"])
    assert len(result["emitters"]) == 1 and not result["targets"]["target"]


def test_material_source_and_binding_cannot_be_substituted(monkeypatch):
    built = fixture(monkeypatch)
    palette = [dict(id="oak"), dict(id="work_light", emissive=[0, 0, 0])]
    r = oh.measure(built, ["target"], materials=palette)
    assert (
        r["materials"] == "WIR" and r["emitters"] == {} and r["targets"]["target"] == []
    )
    with pytest.raises(Invalid):
        oh.measure(built, ["target"], materials=palette[:1])
    with pytest.raises(Invalid):
        oh.measure(built, ["absent"])
    built[2].reverse()
    with pytest.raises(Invalid):
        oh.measure(built, ["target"])
    built[1].mesh["positions"][0] = 42
    with pytest.raises(Invalid):
        oh.measure(built, ["target"])
