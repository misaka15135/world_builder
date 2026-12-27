"""FacadeReview-1. Synthetic opaque panels, ENU m and horizontal FOV degrees."""

from types import SimpleNamespace

import numpy as np

from tests.test_mas_facade_citations import LEAF, POST, panel
from tests.test_mas_facade_review import PICK, TARGET, bounds, scheduler
from tests.test_mas_facade_screen import recipe
from wb import components, facade_review
from wb import facade_visibility as visibility
from wb.common import canonical, digest
from wb.composition.flow import propose

POSE = ([0, 0, 0], [0, 4, 0], 90)


def projected(parts):
    return visibility.raster(parts, *POSE[:2], visibility.WIDTH, POSE[2])[1]


def test_equal_pixel_masks_do_not_prove_a_leaf_is_fully_in_frame():
    def surface(right):
        return [panel(LEAF, (3 + right) / 2, 4, (right - 3) / 2)]

    inside = surface(3.999)
    cropped = surface(4.1)
    assert projected(inside).any()
    assert np.array_equal(projected(inside), projected(cropped))
    assert not visibility.framing(inside, POSE)["partial"]
    assert not visibility.framing(surface(4), POSE)["partial"]
    assert visibility.framing(cropped, POSE)["partial"] == [LEAF]


def test_no_vertex_inside_does_not_imply_no_projection():
    crossing = panel("wide", 0, 4, 5)
    outside = panel("left", -5, 4, 0.4)
    near = panel("near", 0, 0.1, 0.04)
    tiny = panel("small", 0.021, 4, 0.001)
    assert projected([crossing]).any()
    assert not projected([outside, near, tiny]).any()
    assert visibility.framing([crossing, outside, near, tiny], POSE) == dict(
        total=4, partial=[], outside=["left", "near"], uncertain=["wide"]
    )


def test_layout_receives_all_three_views_and_concurrent_evidence(monkeypatch):
    # A single off-axis surface crosses the border, a post and two apertures.
    c = components.restore(recipe())
    c.subdivision = {"level1": [{}]}
    mesh = {"components": {"fixture": True}}
    built = (c, SimpleNamespace(mesh=mesh, id=digest(canonical(mesh))), [])
    panels = [panel(LEAF, -1.5, 4, 2.6), panel(POST, 0, 1, 0.04)]
    poses = dict(
        street=POSE,
        oblique=([1, 0, 0], [0, 4, 0], 85),
        entrance=([0, 1, 0], [0, 4, 0], 86),
    )
    groups = {
        TARGET: dict(
            path=TARGET, centerM=[-1.5, 4], boundsM=[-4.1, 4, -0.4, 1.1, 4, 0.4]
        )
    }
    holes = dict(
        door1=dict(xM=[-0.45, 0.45], zM=[-1, 1], yM=2),
        window1=dict(xM=[-1.45, -0.55], zM=[-1, 1], yM=2),
    )
    monkeypatch.setattr(visibility, "survey", lambda built: (groups, holes, bounds(c)))
    monkeypatch.setattr(visibility.sight, "partition", lambda *args, **kw: panels)
    monkeypatch.setattr(visibility.facade_views, "poses_for", lambda *args: poses)
    run, task = scheduler()
    pick = dict(PICK, opening="door1", intent="show")
    seen = {}

    def request(role, action, guide, ctx, rec):
        if role == "D":
            assert ctx["selection"] == pick and ctx["order"] == ["base"]
            assert ctx["evidence"] == seen["evidence"]
            assert ctx["source"]["assetHash"] == ctx["evidence"]["assetHash"]
            assert ctx["review"]["refer"]["opening"] == "window1"
            assert "brief" not in ctx
            return dict(action="uncertain", reason="单稿无法判断是否需要移动")
        if "groups" in ctx:
            return pick
        e = seen["evidence"] = ctx["evidence"]
        assert e["camerasMdeg"] == poses and set(e["views"]) == set(poses)
        assert e["target"]["path"] == TARGET and e["target"]["centerM"] == [-1.5, 4]
        v = e["views"]["street"]
        f = v["base"]
        assert v["framing"]["partial"] == [LEAF]
        assert v["projectedPx"] > v["alignedPx"] > f["throughPx"] > 0
        assert f["blockers"] == [(POST, v["alignedPx"] - f["throughPx"])]
        neighbor = f["otherOpenings"]["window1"]["visiblePx"]
        assert 0 < neighbor <= f["elsewherePx"]
        return dict(
            view="street",
            throughPx=[f["throughPx"]],
            elsewherePx=[f["elsewherePx"]],
            finding="有柱遮挡且有部分出画",
            advice="revisit",
            refer=dict(
                opening="window1", visiblePx=neighbor, question="需结合室内视角复核吗？"
            ),
        )

    run.model.request = request
    result = facade_review.review(
        run, propose, task, "原话", built, complete=True, allow_layout=True
    )
    assert result["layout"]["reply"]["action"] == "uncertain"
    assert [call["role"] for call in run.calls] == ["E", "E", "D"]
    assert digest(canonical(built[1].mesh)) == built[1].id and not c.overrides
