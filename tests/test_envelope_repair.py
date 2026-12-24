"""Envelope-1 duplicate geometry and retry boundaries. Offline, ENU metres."""

from copy import deepcopy

import pytest

from wb.common import Invalid
from wb.composition.flow import propose
from wb.geometry import validate_mesh
from wb.scene import solids
from wb.tasks import Scheduler
from wb.urban import envelope


def proposal(*wings):
    return dict(
        variants=[dict(wings=list(wings), roof="slate", detail="timber", bays=3)]
    )


def test_duplicate_wing_uses_one_request():
    wing = [50, 30, 88, 26, 100, "gable"]
    reply = proposal(wing, wing.copy(), wing.copy())

    class Model:
        ready = True
        model = "fixture"

        def request(self, role, action, guide, ctx, rec):
            return deepcopy(reply)

    run = Scheduler(Model(), {})
    task = run.delegate(None, "外观", ["building"], "layout")
    (row,) = propose(
        run,
        "E",
        "build",
        envelope.GUIDE,
        {},
        lambda r: envelope.validate(r, True),
        task,
    )
    assert len(run.calls) == 1 and run.repairs == 0
    assert run.calls[0]["response"] == reply
    assert row["wings"] == [[50, 50, 100, 100, 100, "gable"]]
    assert envelope.validate(dict(variants=[deepcopy(row)]), True) == [row]


def test_partial_duplicate_keeps_original_order_and_mesh():
    a = [50, 54, 68, 60, 100, "hip"]
    b = [25, 10, 32, 26, 60, "flat"]
    # Both centres are clamped to y=13 by the existing bounds policy.
    twin = [25, 12, 32, 26, 60, "flat"]
    (single,) = envelope.validate(proposal(a, b), False)
    (fixed,) = envelope.validate(proposal(a, b, a.copy(), twin), False)
    assert fixed == single
    asset, slots = envelope.build(fixed, 4, 1).pack("test", "compose")
    ref, _ = envelope.build(single, 4, 1).pack("test", "compose")
    assert asset.id == ref.id
    solids(asset.mesh, validate_mesh(asset.mesh, len(slots)))


@pytest.mark.parametrize(
    "height,roof", [(60, "flat"), (100, "hip"), (99.99999, "flat")]
)
def test_same_footprint_with_different_height_or_roof_requires_revision(height, roof):
    with pytest.raises(Invalid, match="重合"):
        envelope.validate(
            proposal([50, 50, 80, 80, 100, "flat"], [50, 50, 80, 80, height, roof]),
            True,
        )


def test_deduplication_does_not_bypass_raw_count_or_dimension_checks():
    wing = [50, 50, 80, 80, 100, "flat"]
    with pytest.raises(Invalid, match="1至8"):
        envelope.validate(proposal(*[wing] * 9), True)
    with pytest.raises(Invalid, match="翼楼参数"):
        envelope.validate(proposal(wing, [50, 50, 80, 80, True, "flat"]), True)
