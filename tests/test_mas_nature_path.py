"""TrailAccess-1. Actual walk slabs and deterministic E receipts, WIR-C2 ENU m."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.test_mas_nature_low import source as low_source
from tests.test_mas_nature_trail import Responses, inspect, source
from wb import (
    land_regions,
    land_trails,
    nature_path,
    nature_trail,
    nature_trials,
    nature_views,
    open_land,
)
from wb.common import Invalid, canonical, decode, digest
from wb.parametric.kit import Mesh
from wb.tasks import Scheduler


def slabs():
    layers = {"water": Mesh()}
    rows = []
    for i, x in enumerate((0, 17, 35), 1):
        pts = [(x + j * 6, k * 6, 1) for k in range(3) for j in range(3)]
        if i == 3:
            open_land.patch(layers["water"], "water", pts)
            continue
        layer = layers[f"land{i}"] = Mesh()
        layer.trail_stations = {(0, 0): pts}
        land_trails.walk(layer, "grass" if i == 1 else "sand", pts, {3, 5}, edged=True)
        rows.append(dict(trailCells=1, trailSegments=2, trailLengthM=12))
    return layers, dict(regions=rows), [48, 24, 9]


def test_traced_gaps_are_not_walkability_and_missing_geometry_is_unknown():
    layers, measured, size = slabs()
    access, lines = nature_path.survey(layers, measured, size)
    assert access["components"] == 2 and len(lines) == 4
    assert [r[-1] for r in access["gaps"]] == [23, 5, 6]
    assert access["gaps"][1][1:4] == [2, 1, None]
    assert access["gapIds"] == {"toBank": [0, 2], "betweenRoutes": [1]}
    for i, kind in enumerate(["toBank", "betweenRoutes", "toBank"]):
        gap = nature_path.request(dict(gap=i, reason="复核"), access, {})
        assert gap["gapKind"] == kind and not gap["applied"]
    layers.pop("water")
    dry, _ = nature_path.survey(layers, measured, size)
    assert dry["bankSegments"] == 0 and len(dry["gaps"]) == 1
    assert dry["gapIds"] == {"toBank": [], "betweenRoutes": [0]}
    layers["land2"].blocks.pop("ochre")
    bad, lines = nature_path.survey(layers, measured, size)
    assert not lines and bad["status"] == "unverified" and bad["missing"] == ["land2"]
    assert "gaps" not in bad


def test_overhead_and_explicit_segment_measurement_survive_round_trip():
    layers, measured, size = slabs()
    access, lines = nature_path.survey(layers, measured, size)

    def observe():
        return nature_path.overhead(list(nature_views.meshes(layers, None, {})), lines)

    assert observe()["hits"] == []
    layers["land1"].box("oak", [9, 6, 2.6], [0.8, 0.8, 0.2])
    check = observe()
    assert check["hits"] == [[1, 1, 1.5]] and check["probes"] == 12
    proposal = nature_path.request(
        dict(hit=0, reason="复查低枝"), access, dict(overhead=check)
    )
    assert not proposal["applied"] and proposal["evidence"] == check["hits"][0]
    for row in (dict(hit=1), dict(gap=-1), dict(hit=False), dict(gap=1, hit=0)):
        with pytest.raises(Invalid):
            nature_path.request(
                dict(row, reason="未实测"), access, dict(overhead=check)
            )
    request = inspect(0, None)
    del request["station"]
    request.update(segment=1)
    atlas = [[0, "land1", 6, 6, 1]]
    spec = nature_trail.setup(request, layers, size, atlas, 0, "保留步道", lines=lines)
    spec = decode(canonical(spec))
    result = nature_trail.measure(layers, spec)
    assert len(result["protection"]["firstHitM"]) == 9
    assert result["protection"]["firstHitM"][0] == 1.5
    assert result["landscape"]["status"] == "no_target"
    layers["land1"].blocks.pop("sand")
    assert nature_trail.measure(layers, spec)["protection"]["status"] == "unverified"


class Review(Responses):
    def __init__(self, keep):
        self.keep = keep

    def request(self, role, action, guide, ctx, rec):
        assert "previous" not in ctx
        assert ctx["trailAccess"]["gaps"][0][-1] > 0
        proposal = dict(gap=0, reason="核对路心与主岸的间隔")
        if self.keep:
            return dict(reason="只请求复核，不移植", routeRequest=proposal)
        if "stations" in ctx or "draft" in ctx:
            return super().request(role, action, guide, ctx, rec)
        if "trailOptions" in ctx:
            query = inspect(0, None)
            del query["station"]
            return dict(inspect=dict(query, segment=0))
        assert ctx["trailReview"]["spec"]["request"]["segment"] == 0
        assert set(ctx["trailReview"]["variants"]) == {"draft", "A", "B"}
        for v in ctx["observations"].values():
            if "sameAs" in v["overhead"]:
                v = ctx["observations"][v["overhead"]["sameAs"]]
            assert v["overhead"]["probes"] >= 3 * len(ctx["trailAccess"]["segments"])
            assert v["overhead"]["maxStepM"] <= 0.30
            assert v["overhead"]["offsetsM"] == [0, -0.3, 0.3]
        view = ctx["observations"]["draft"]
        return dict(
            choice="draft",
            reason="道路保持原状",
            routeRequest=proposal,
            reading=[
                "water",
                view["plan"]["visiblePx"]["water"],
                view["person"]["visiblePx"]["water"],
            ],
            assessment=dict(protection="仅单段净空", landscape="没有指定景观目标"),
        )


@pytest.mark.parametrize("keep", (True, False))
def test_agent_can_request_a_change_without_modifying_roads(keep):
    run = Scheduler(Review(keep), "offline")
    p, shape, areas, seed = source(True)
    previous = canonical(areas)
    root = run.delegate(
        None, "地表与生境分区", ["world"], digest(canonical([p, shape, seed]))
    )
    output, _, _ = nature_trials.build(run, root, "保留步道", p, shape, areas, seed)
    assert canonical(output) == previous
    assert not run.repairs and len(run.calls) == (1 if keep else 4)
    proposal = next(e for e in run.events if e["event"] == "nature_path_request")
    assert not proposal["proposal"]["applied"] and proposal["variant"] == "draft"


def test_duplicate_unchanged_legacy_proposals_report_the_exact_fields():
    src = low_source()
    model, state = land_regions.build(**src)
    asset, slots = model.pack("terrain", "openland")
    obj = dict(
        id="floor",
        assetRef=asset.id,
        materialSlots=slots,
        geometry=dict(landRegions=state),
    )
    original = deepcopy(obj)

    class Same:
        ready = True

        def request(self, role, action, guide, ctx, rec):
            if action == "propose":
                return dict(
                    layer="region", direction="none", quote="群落", reason="复查群落"
                )
            a = ctx["current"]
            return dict(
                use=a["use"],
                detail=a["detail"],
                problem="",
                growth=dict(zones=a["habitat"]["zones"]),
            )

    flow = SimpleNamespace(run=Scheduler(Same(), "offline"), assets={asset.id: asset})
    data = dict(settings=dict(parametric=src, layoutRef="0" * 64), materials=[])
    with pytest.raises(Invalid, match="重复提交"):
        land_regions.edit(flow, "复查群落", data, obj, "land1")
    reasons = [e["reason"] for e in flow.run.events if e["event"] == "design_rejected"]
    assert "growth.zones" in reasons[0] and "重复提交" in reasons[1]
    assert obj == original
