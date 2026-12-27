"""Target visibility and fixed-aim trail rechecks. Synthetic replies, ENU m."""

import pytest

from tests.test_mas_nature_trail import Responses, inspect, source
from wb import nature_trials, nature_views
from wb.common import canonical, digest
from wb.parametric.kit import Mesh
from wb.tasks import Scheduler


@pytest.mark.parametrize(
    "x,y,status", [(0, 6, "occluded"), (0, -6, "behind"), (30, 6, "no_projection")]
)
def test_zero_pixels_have_distinct_causes(x, y, status):
    layer = Mesh()
    layer.box("moss", (x, y, 1), [1, 1, 1])
    layer.box("stone", (0, 3, 1), [3, 0.5, 3])
    from wb.nature_space import Tree

    tree = Tree((x, y, 0), 2, 0.5, (("moss", 0),))
    view = nature_views.observe(
        {"land1": layer},
        "land1",
        {"t": tree},
        dict(person=dict(eye=[0, 0, 1], aim=[0, 6, 1], hfov=78)),
    )["person"]
    assert view["visiblePx"]["t"] == 0
    why, pixels = view["hidden"]["t"]
    assert why == status and (pixels > 0) == (status == "occluded")


class Recheck(Responses):
    def request(self, role, action, guide, ctx, rec):
        if "trailOptions" in ctx:
            assert set(ctx["moved"]) == {"9.6.0", "10.6.0"}
            assert ctx["focusSite"]["onTrailCell"] is False
            assert ctx["focusSite"]["nearestKnotM"] > 0
            self.initial = canonical(ctx["observations"])
            self.camera = ctx["cameras"]["person"]
            return dict(inspect=inspect(16, dict(original=True)))
        if "trailReview" not in ctx:
            return super().request(role, action, guide, ctx, rec)
        assert canonical(ctx["observations"]) == self.initial
        review = ctx["trailReview"]
        spec = review["spec"]
        assert spec["camera"]["eye"] != self.camera["eye"]
        assert spec["camera"]["aim"] == self.camera["aim"]
        assert spec["camera"]["hfov"] == self.camera["hfov"]
        assert set(review["variants"]) == {"draft", "A", "B"}
        for result in review["variants"].values():
            target = result["landscape"]["targets"]
            assert set(target) == {"9.6.0", "10.6.0"}
            for row in target.values():
                assert 0 <= row["visiblePx"] <= row["isolatedPx"]
        observed = ctx["observations"]["draft"]
        return dict(
            choice="draft",
            reason="补充镜头不能代替原机位",
            reading=[
                "water",
                observed["plan"]["visiblePx"]["water"],
                observed["person"]["visiblePx"]["water"],
            ],
            assessment=dict(protection="仅核对站点", landscape="保留原观察方向"),
        )


def test_original_aim_and_union_of_subjects_are_locked_without_new_selection():
    run = Scheduler(Recheck(), "offline")
    p, shape, areas, seed = source(True)
    root = run.delegate(None, "地表", ["world"], digest(canonical([p, shape, seed])))
    rows, _, _ = nature_trials.build(run, root, "保留步道", p, shape, areas, seed)
    assert rows is areas and run.events[-1]["choice"] == "draft"
    assert len(run.calls) == 4 and not run.repairs
    assert len([e for e in run.events if e["event"] == "nature_trail_request"]) == 1
