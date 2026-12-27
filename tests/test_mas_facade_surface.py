"""FacadeSurface-1. Isolated meshes and scripted E only. Local ENU m, HFOV deg."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_arrival import ready
from tests.test_mas_facade_review import PICK, scheduler
from tests.test_mas_facade_screen import FRONT, ITEM, PLAN, TEXT
from wb import (
    architecture,
    components,
    facade_review,
    facade_surface,
    frontage,
    geometry,
)
from wb.common import Invalid, canonical, digest
from wb.composition.flow import propose


def plain(run, task):
    receipts = []
    assert (
        frontage.design(
            run,
            propose,
            task,
            "building",
            TEXT,
            ITEM,
            PLAN,
            3.5,
            on_decision=receipts.append,
        )
        == {}
    )
    assert receipts[0]["status"] == "pending" and not receipts[0]["screenAllowed"]
    return receipts[0]


VERIFY = dict(FRONT, mode="plain", trial="verify", trialReason="补看使用面")
ENTRY = "level1/entry/fixture1"
OPTION = dict(leaf="top1", turn="west")


def test_plain_verify_without_bound_entrance_keeps_design_and_records_failure():
    run, task = scheduler(VERIFY)
    decision = plain(run, task)
    c = SimpleNamespace(cells=[], frontage={}, arrival={}, sheltered=False)
    built = (c, SimpleNamespace(id="old"), [])
    assert (
        facade_review.review(run, propose, task, TEXT, built, decision=decision)[
            "stage"
        ]
        == "pending"
    )
    reply = facade_review.review(
        run, propose, task, TEXT, built, complete=True, decision=decision
    )
    assert reply["stage"] == "unavailable" and "Arrival-1" in reply["reason"]
    assert len(run.calls) == 1 and not c.frontage


def test_supplement_uses_the_selected_group_including_entry():
    other = "level1/room1/fixture1"
    groups = {ENTRY: dict(leaves=["top1"]), other: dict(leaves=["top1", "leg1"])}
    holes = {"window2": {}}
    pick = dict(PICK, target=ENTRY, supplement=OPTION)
    assert facade_review.select(pick, "", groups, holes) == pick
    for bad in (
        dict(leaf="leg1"),
        dict(leaf=other + "/top1"),
        dict(turn="custom"),
        dict(turn="passage"),
    ):
        with pytest.raises(Invalid):
            facade_review.select(
                dict(pick, supplement=dict(OPTION, **bad)), "", groups, holes
            )


def test_turn_cannot_replace_passage_or_leaf_count_replace_upper_face():
    facts = dict(
        views=dict(street=dict(base=dict(throughPx=0, elsewherePx=20))),
        supplement=dict(
            order=["threshold", "passage", "west"],
            views={
                key: dict(leafPx=n, upperPx=m)
                for key, n, m in (
                    ("threshold", 10, 1),
                    ("passage", 0, 0),
                    ("west", 79, 17),
                )
            },
        ),
    )
    ok = dict(
        view="street",
        throughPx=[0],
        elsewherePx=[20],
        advice="uncertain",
        finding="正视待核",
        supplementPx=[[10, 1], [0, 0], [79, 17]],
    )
    assert facade_review.assess(ok, facts, ["base"]) == ok
    for bad in (
        [[10, 1], [79, 17], [0, 0]],
        [[10, 10], [0, 0], [79, 79]],
        [[10, True], [0, 0], [79, 17]],
        [[79, 17]],
    ):
        with pytest.raises(Invalid):
            facade_review.assess(dict(ok, supplementPx=bad), facts, ["base"])
    ok.pop("supplementPx")
    with pytest.raises(Invalid):
        facade_review.assess(ok, facts, ["base"])


def test_vertical_surface_cannot_claim_horizontal_area():
    piece = (
        dict(id="unit/panel1"),
        np.array([[[-1, 0, 0.4], [1, 0, 0.4], [1, 0, 2.0]]]),
        np.zeros((1, 3), np.uint8),
    )
    measured, images = facade_surface.observe([piece], "unit/panel1", 9, "none")
    assert measured["order"] == ["threshold", "passage"] and len(images) == 2
    for row in measured["views"].values():
        assert row["leafPx"] > 0 and row["upperPx"] is None


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_original_arrival_fins_and_bound_target_survive_optional_observation():
    recipe = ready()
    recipe["arrival"]["screen"] = "fins"
    c = components.restore(recipe)
    raw, slots, _ = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    asset = components.attach(c, raw)
    before = digest(canonical(c.cells))
    path = "level1/room3/reception1"

    def choose(ctx):
        assert "top1" in ctx["groups"][path]["leaves"]
        return dict(PICK, target=path, opening="door1", supplement=OPTION)

    def reply(ctx):
        e = ctx["evidence"]
        assert not e["screenPaths"] and ctx["order"] == ["base"]
        assert set(e["views"]) == {"street", "oblique", "entrance"}
        extra = e["supplement"]
        assert extra["path"] == path + "/top1" and extra["order"] == [
            "threshold",
            "passage",
            "west",
        ]
        values = []
        for key in extra["order"]:
            row = extra["views"][key]
            assert 0 <= row["upperPx"] <= row["leafPx"] <= row["projectedPx"]
            values.append([row["leafPx"], row["upperPx"]])
        s = e["views"]["street"]["base"]
        return dict(
            view="street",
            throughPx=[s["throughPx"]],
            elsewherePx=[s["elsewherePx"]],
            finding="仅核对上表面",
            advice="uncertain",
            supplementPx=values,
        )

    run, task = scheduler(VERIFY, choose, reply)
    decision = plain(run, task)
    result = facade_review.review(
        run, propose, task, TEXT, (c, asset, slots), complete=True, decision=decision
    )
    assert result["stage"] == "advisory" and result["comparison"] == "baselineOnly"
    assert asset.id == digest(canonical(asset.mesh)) and before == digest(
        canonical(c.cells)
    )
    assert len(run.calls) == 3 and task.state == "active"
