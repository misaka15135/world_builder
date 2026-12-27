"""FacadeReview-1. Fixed apertures and target, local ENU m. No model service."""

from types import SimpleNamespace

import numpy as np
import pytest

from tests.test_mas_facade_review import PICK, TARGET, bounds
from tests.test_mas_facade_screen import recipe
from wb import components, facade_review, facade_visibility
from wb.common import Invalid

LEAF = TARGET + "/top1"
POST = "structure/facade/south/level1/door1/shopPost1"


def panel(path, x, y, radius):
    left, right = x - radius, x + radius
    points = np.array(
        [[left, y, -0.4], [right, y, -0.4], [right, y, 0.4], [left, y, 0.4]]
    )
    return dict(id=path), points[[[0, 1, 2], [0, 2, 3]]], np.zeros((2, 3), np.uint8)


@pytest.mark.parametrize("x,source", [(0, "throughParts"), (-2, "window1")])
def test_only_translating_the_target_changes_its_opening(monkeypatch, x, source):
    c = components.restore(recipe())
    geometry = [panel(LEAF, x, 4, 0.45), panel(POST, 0, 1, 0.04)]
    monkeypatch.setattr(
        facade_visibility.sight, "partition", lambda *args, **kw: geometry
    )
    monkeypatch.setattr(
        facade_visibility.facade_views,
        "poses_for",
        lambda *args: {"street": ([0, 0, 0], [0, 4, 0], 90)},
    )
    holes = dict(
        door1=dict(xM=[-0.45, 0.45], zM=[-1, 1], yM=2),
        window1=dict(xM=[-1.45, -0.55], zM=[-1, 1], yM=2),
    )
    groups = {TARGET: dict(path=TARGET, boundsM=[x - 0.45, 4, -0.4, x + 0.45, 4, 0.4])}
    facts, frames = facade_visibility.measure(
        (c, SimpleNamespace(id="fixture"), []),
        dict(PICK, opening="door1"),
        (groups, holes, bounds(c)),
    )
    view = facts["views"]["street"]
    frame = view["base"]
    assert list(frames) == ["base"] and not facts["screenPaths"]
    assert frame["unassignedPx"] == 0
    citation = dict(view="street", case="base", source=source, path=LEAF)
    if x:
        assert view["alignedPx"] == frame["throughPx"] == 0 and not frame["blockers"]
        assert frame["elsewherePx"] == view["projectedPx"] > 0
        rows = [dict(citation, px=frame["elsewherePx"])]
    else:
        assert view["alignedPx"] == view["projectedPx"] > frame["throughPx"] > 0
        assert not frame["otherOpenings"] and frame["elsewherePx"] == 0
        rows = [
            dict(citation, px=frame["throughPx"]),
            dict(
                citation,
                source="blockers",
                path=POST,
                px=view["alignedPx"] - frame["throughPx"],
            ),
        ]
    reply = dict(
        view="street",
        throughPx=[frame["throughPx"]],
        elsewherePx=[frame["elsewherePx"]],
        finding="仅核对叶件及阻挡",
        advice="uncertain",
        citations=rows,
    )
    assert facade_review.assess(reply, facts, list(frames)) == reply
    for patch in (
        dict(source="window2"),
        dict(path=TARGET),
        dict(case="proposal"),
        dict(px=True),
        dict(px=0),
        dict(view="oblique"),
        dict(source="blockers"),
    ):
        with pytest.raises(Invalid):
            facade_review.assess(
                dict(reply, citations=[dict(rows[0], **patch)]), facts, list(frames)
            )


def test_cross_view_citations_are_bound_to_parts_not_group_totals():
    def case(n):
        return dict(
            throughPx=0,
            elsewherePx=19,
            throughParts=[],
            blockers=[],
            otherOpenings={"window1": dict(visiblePx=19, parts=[[LEAF, n]])},
        )

    facts = dict(
        views=dict(
            street=dict(base=case(9), proposal=case(6)),
            oblique=dict(base=case(1), proposal=dict(case(1), blockers=[(POST, 4)])),
        )
    )
    leaf = dict(view="street", case="proposal", source="window1", path=LEAF, px=6)
    blocker = dict(view="oblique", case="proposal", source="blockers", path=POST, px=4)
    order = ["base", "proposal"]
    reply = dict(
        view="street",
        throughPx=[0, 0],
        elsewherePx=[19, 19],
        advice="revisit",
        finding="另一个视角有原框遮挡",
        citations=[leaf, blocker],
        refer=dict(opening="window1", visiblePx=19, question="复核工位视线？"),
    )
    assert facade_review.assess(reply, facts, order) == reply
    for citations in (
        [],
        [dict(leaf, px=19)],
        [dict(leaf, px=9)],
        [leaf, dict(blocker, view="street")],
        [dict(blocker, path=LEAF)],
    ):
        with pytest.raises(Invalid):
            facade_review.assess(dict(reply, citations=citations), facts, order)
