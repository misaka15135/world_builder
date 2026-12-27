"""FacadeReview-1. Scripted receipts, synthetic occlusions and one local Mesh-1."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_floor_review import floor
from tests.test_mas_facade_screen import A, Receipts, recipe
from wb import (
    architecture,
    components,
    facade_review,
    facade_screen,
    facade_visibility,
    geometry,
)
from wb.common import Invalid, canonical, digest
from wb.composition.flow import propose
from wb.tasks import Scheduler

TARGET = "level1/room3/meeting1"
PICK = dict(
    target=TARGET,
    opening="window2",
    intent="shield",
    quote="",
    reason="验证假设",
    angleDeg=-40,
    widthM=0.75,
)


def scheduler(*answers):
    run = Scheduler(Receipts(*answers), {})
    run.retry_limit = 0
    return run, run.delegate(None, "building", {"building"}, "layout")


def test_incomplete_or_unbound_never_requests_a_verdict():
    run, task = scheduler()
    c = components.restore(recipe(A))
    asset = SimpleNamespace(id="shell", mesh={})
    for built, complete in [
        (None, True),
        ((c, asset, []), False),
        ((c, asset, []), True),
    ]:
        result = facade_review.review(
            run, propose, task, "原话", built, complete=complete
        )
        assert result["stage"] == "pending" and "reply" not in result
    assert not run.calls


@pytest.mark.parametrize(
    "bad",
    [
        dict(target="level1/room3"),
        dict(target=TARGET + "0"),
        dict(opening="window9"),
        dict(quote="编造的硬要求"),
        dict(widthM=True),
        dict(intent="pass"),
        dict(angleDeg=0),
    ],
)
def test_e_must_choose_bound_target_and_separate_assumptions(bad):
    with pytest.raises(Invalid):
        facade_review.select(dict(PICK, **bad), "原话", {TARGET: {}}, {"window2": {}})


def test_receipt_cannot_report_aperture_or_total_as_target():
    frame = dict(
        base=dict(throughPx=0, elsewherePx=19),
        proposal=dict(throughPx=0, elsewherePx=11),
    )
    evidence = dict(views=dict(street=frame))
    ok = dict(
        view="street",
        throughPx=[0, 0],
        elsewherePx=[19, 11],
        finding="仍然部分可见",
        advice="revisit",
    )
    assert facade_review.assess(ok, evidence, list(frame)) == ok
    for patch in [
        dict(throughPx=[19, 11]),
        dict(elsewherePx=[0, 0]),
        dict(throughPx=[False, False]),
        dict(advice="pass"),
    ]:
        with pytest.raises(Invalid):
            facade_review.assess(dict(ok, **patch), evidence, list(frame))


def bounds(c):
    result = {}
    for path, v in zip(c.index.paths, c.cells):
        mid = np.array(v[3:6])
        radius = np.array(v[6:9]) / 2
        result[path] = [*(mid - radius).tolist(), *(mid + radius).tolist()]
    return result


def test_static_entrance_can_be_blocked_despite_full_view():
    c = components.restore(recipe(A))
    boxes = bounds(c)
    assert facade_visibility.approach(c, boxes, 0.75)["status"] == "clear"
    boxes["lowObstacle"] = [-0.5, -5.1, 0.16, 0.5, -4.8, 0.4]
    entry = facade_visibility.approach(c, boxes, 0.75)
    assert entry["status"] == "blocked" and "lowObstacle" in entry["blockers"]
    boxes.pop("level1/slab1")
    assert facade_visibility.approach(c, boxes, 0.75)["status"] == "unverified"


def test_same_subject_partly_shielded_but_visible_elsewhere(monkeypatch):
    def panel(key, x, y, w):
        a, b, d, e = [[x - w, y, -1], [x + w, y, -1], [x + w, y, 1], [x - w, y, 1]]
        return (
            dict(id=key),
            np.array([[a, b, d], [a, d, e]], float),
            np.zeros((2, 3), np.uint8),
        )

    c = components.restore(recipe(A))
    paths = facade_screen.report(c)["paths"]
    pieces = [panel(TARGET + "/leg1", 0, 4, 1.8), panel(paths[0], 0, 1, 0.16)]
    pieces.extend(panel(key, 4, 1, 0.2) for key in paths[1:])
    monkeypatch.setattr(
        facade_visibility.sight, "partition", lambda *args, **kw: pieces
    )
    pose = ([0, 0, 0], [0, 4, 0], 90)
    monkeypatch.setattr(
        facade_visibility.facade_views,
        "poses_for",
        lambda *args: dict.fromkeys(("street", "oblique", "entrance"), pose),
    )
    holes = dict(window2=dict(xM=[-0.6, 0.6], zM=[-1, 1], yM=2))
    inventory = (
        {TARGET: dict(path=TARGET, boundsM=[-1.8, 4, -1, 1.8, 4, 1])},
        holes,
        bounds(c),
    )
    facts, images = facade_visibility.measure(
        (c, SimpleNamespace(id="fixture"), []), PICK, inventory
    )
    for name, row in facts["views"].items():
        assert row["base"]["throughPx"] > row["proposal"]["throughPx"] > 0
        assert row["base"]["elsewherePx"] == row["proposal"]["elsewherePx"] > 0
        assert row["proposal"]["blockers"] == [(paths[0], row["lostThroughPx"])]
        assert row["proposal"]["throughParts"] == [
            (TARGET + "/leg1", row["proposal"]["throughPx"])
        ]
        assert (
            digest(images["proposal"][name + "-target"]) == row["proposal"]["maskHash"]
        )
    assert facts["entry"]["proposal"]["status"] == "clear"
    assert "passed" not in facts

    # An independently stored original must attribute blockers at the same
    # level as the control reconstructed from the finished proposal.
    original = components.restore(recipe())
    roots = []

    def partition(c, asset, slots, root, *, individual):
        assert individual
        roots.append(root)
        return pieces[:1]

    monkeypatch.setattr(facade_visibility.sight, "partition", partition)
    original_facts, _ = facade_visibility.measure(
        (original, SimpleNamespace(id="original"), []),
        PICK,
        (inventory[0], holes, bounds(original)),
    )
    assert roots == [TARGET, facade_screen.ROOT.rstrip("/")]
    for name, row in original_facts["views"].items():
        assert "proposal" not in row
        assert row["base"] == facts["views"][name]["base"]


def reply(ctx):
    row = ctx["evidence"]["views"]["oblique"]
    return dict(
        view="oblique",
        finding="正街与门前仍需独立辨认",
        advice="uncertain",
        **{
            key: [row[n][key] for n in ctx["order"]]
            for key in ("throughPx", "elsewherePx")
        },
    )


@pytest.mark.skipif(not geometry.detect(), reason="Blender required")
def test_active_e_checks_attached_mesh_without_writing_it():
    initial = floor()
    c = architecture.Construction(
        initial.p,
        initial.size,
        subdivision=initial.subdivision,
        street_front=recipe(A)["streetFront"],
    ).make()
    raw, slots, _ = architecture.realize(
        c, geometry.BlenderBuilder(geometry.detect()), lambda: True
    )
    asset = components.attach(c, raw)
    before = canonical(c.cells)
    run, task = scheduler(dict(PICK, opening="door1", intent="show"), reply)
    result = facade_review.review(
        run, propose, task, "原话", (c, asset, slots), complete=True
    )
    assert result["stage"] == "advisory" and result["comparison"] == "paired"
    facts = result["evidence"]
    assert set(facts["views"]) == {"street", "oblique", "entrance"}
    assert facts["target"]["path"] == TARGET
    assert facts["entry"]["proposal"]["status"] == "clear"
    assert asset.data == canonical(asset.mesh) and before == canonical(c.cells)
    assert len(run.calls) == 2 and all(r["task"] == task.id for r in run.calls)
    assert task.state == "active"
    asset.id = "stale"
    rejected = facade_review.review(
        run, propose, task, "原话", (c, asset, slots), complete=True
    )
    assert rejected["stage"] == "pending" and len(run.calls) == 2
