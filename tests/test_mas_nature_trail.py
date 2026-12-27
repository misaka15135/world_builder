"""TrailReview-1. Real ENU geometry, scripted E receipts only."""

import json

import numpy as np
import pytest

from tests.test_mas_nature_trials import site
from tests.test_stands import recipe
from wb import (
    land_regions,
    nature_trail,
    nature_trials,
    nature_views,
    open_land,
    stand_design,
    watershed,
)
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler


def source(water):
    p, shape, rows, seed = site(True)
    if water:
        shape = watershed.bind(p, dict(shape, bankAreas=["forest"]))
        rows[0]["detail"]["cover"] = "grass"
    else:
        p.update(form="hills", water="none", axis="y")
    survey = {}
    open_land.landscape(p, shape, rows, seed, survey=survey)
    rows[0]["habitat"] = stand_design.check(
        dict(recipe(), heightM=9, understory="none"), survey[0], False
    )
    return p, shape, rows, seed


def inspect(station, target):
    return dict(
        station=station,
        target=target,
        protect="保留步道",
        intent="检查树冠遮挡",
        nearM=12,
        headM=2.3,
    )


class Responses:
    ready = habitat_design = True

    def request(self, role, action, guide, ctx, rec):
        assert role == "E" and action == "propose"
        assert len(json.dumps(ctx, ensure_ascii=False)) < 32000
        assert "previous" not in ctx, ctx.get("correction")
        if "stations" in ctx:
            return dict(
                focus=8, spanM=96, eye=19, aim=2, quote="保留步道", reason="比较林缘"
            )
        if "draft" in ctx:
            return dict(
                A=dict(reason="近树向西", moves=[["9.6.0", 38.5, 90.67]]),
                B=dict(reason="岸边小树上移", moves=[["10.6.0", 45.5, 101.37]]),
            )
        if "trailOptions" in ctx:
            assert 16 in [row[0] for row in ctx["trailOptions"]["trail"]]
            assert 19 not in [row[0] for row in ctx["trailOptions"]["trail"]]
            return dict(inspect=inspect(16, dict(bank=25)))
        review = ctx["trailReview"]["variants"]
        assert (
            review["A"]["landscape"]["quadrantsPx"][1]
            > review["draft"]["landscape"]["quadrantsPx"][1]
        )
        chosen = "draft" if "C" in review else "A"
        observed = ctx["observations"][chosen]
        answer = dict(
            choice=chosen,
            reading=[
                "water",
                observed["plan"]["visiblePx"]["water"],
                observed["person"]["visiblePx"]["water"],
            ],
            assessment=dict(
                protection="抽样未命中，不能证明整路净空", landscape="A 右上方冠层增加"
            ),
            reason="保留原有框景",
        )
        if chosen == "A":
            answer["revision"] = dict(
                reason="试让近树退向坡上", moves=[["9.6.0", 45.5, 101.37]]
            )
        return answer


def simulation(capture=None):
    run = Scheduler(Responses(), "offline")
    p, shape, rows, seed = source(True)
    root = run.delegate(
        None, "地表与生境分区", ["world"], digest(canonical([p, shape, seed]))
    )
    result, _, _ = nature_trials.build(
        run, root, "保留步道", p, shape, rows, seed, capture=capture
    )
    assert result is rows
    return run


def test_agent_requested_recheck_survives_revision():
    run = simulation()
    assert len(run.calls) == 5 and not run.repairs
    assert run.events[-1]["choice"] == "draft"
    assert set(run.events[-1]["assessment"]) == {"protection", "landscape"}
    visits = [e for e in run.events if e["event"] == "nature_trail_observation"]
    assert [e["variant"] for e in visits] == ["draft", "A", "B", "C"]
    draft, a, b, c = [e["report"] for e in visits]
    assert a["protection"] == draft["protection"] == b["protection"] == c["protection"]
    assert a["protection"]["firstHitM"] == [None] * 9
    assert a["landscape"]["bank"] == draft["landscape"]["bank"]
    assert a["deltaFromDraft"]["landscape"]["visibleM"] == 0
    assert a["deltaFromDraft"]["landscape"]["nearCrownPx"] > 0
    assert sum(a["landscape"]["quadrantsPx"]) == a["landscape"]["nearCrownPx"]
    assert (
        a["landscape"]["byTreePx"]["land1/9.6.0"]
        > draft["landscape"]["byTreePx"]["land1/9.6.0"]
    )


def dry_site():
    p, shape, rows, seed = source(False)
    surface, _ = land_regions.build(p, shape, rows, seed)
    return surface.layers, p["size"], nature_views.stations(surface.layers, False)


def test_dry_edge_no_target_obstruction_and_unverifiable_station():
    layers, size, atlas = dry_site()

    def setup(station, target):
        return nature_trail.setup(
            inspect(station, target), layers, size, atlas, 0, "保留步道"
        )

    assert nature_trail.options(layers, size, atlas, 0)["bank"] == []
    assert not nature_trail.options(layers, size, atlas, 1)
    for station, target in [(0, None), (4, None), (1, dict(bank=0)), (1, dict(edge=2))]:
        with pytest.raises(Invalid):
            setup(station, target)
    view = setup(1, dict(edge=4))
    report = nature_trail.measure(layers, view)
    assert report["landscape"]["bank"] == dict(status="no_main_water")
    assert report["protection"]["status"] == "sampled"
    assert report["protection"]["hitOwner"][3] == "land1/verge/9.22.1"
    assert report["protection"]["firstHitM"][3] == pytest.approx(1.5362, abs=1e-4)
    assert "9.22.1" not in layers["land1"].stand_trees
    only = setup(1, None)
    x, y, z = only["samplesM"][0]
    layers["land1"].box("oak", (x, y, z + 1.8), [0.28, 0.28, 0.2])
    measured = nature_trail.measure(layers, only)
    assert measured["landscape"] == dict(status="no_target")
    assert measured["protection"]["firstHitM"][0] == pytest.approx(1.7)
    assert measured["protection"]["hitOwner"][0] == "land1"
    delta = nature_trail.difference(report, measured)
    assert delta["protection"]["newHits"] == 1 and delta["landscape"] is None
    layers["land1"].blocks.pop("sand")
    assert nature_trail.measure(layers, view)["protection"]["status"] == "unverified"
    lost = nature_trail.measure(layers, setup(1, None))
    assert lost["protection"]["status"] == lost["landscape"]["status"] == "unverified"


def test_bank_segments_with_occlusion_and_out_of_frame():
    camera = dict(eye=[0.0, 0.0, 1.0], aim=[0.0, 10.0, 1.0], hfov=78)
    wall = np.array([[[0.0, 5.0, 0.0], [2.0, 5.0, 1.0], [0.0, 5.0, 2.0]]])
    edge = [[-2.0, 10.0, 1.0], [2.0, 10.0, 1.0]]
    shown = nature_trail.shoreline(wall, camera, edge)
    assert shown["spansM"] == [[0.0, 2.0]] and shown["visibleM"] == 2
    lost = nature_trail.shoreline(wall, dict(camera, aim=[0.0, -10.0, 1.0]), edge)
    assert lost["status"] == "outside" and lost["visibleM"] is None
