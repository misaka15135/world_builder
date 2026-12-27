"""NatureCorrection-1. Offline E, WIR-C2 terrain in ENU metres."""

from copy import deepcopy

import numpy as np
import pytest

from tests.test_mas_nature_trials import site
from wb import nature_correction as correction
from wb import nature_space, nature_trials, watershed
from wb.checkpoint import Checkpoint
from wb.common import Invalid, canonical, digest
from wb.tasks import Scheduler


class Replies:
    ready = habitat_design = True
    model = "offline"

    def __init__(self, repeat=False):
        self.repeat = repeat
        self.design = dict(
            A=dict(reason="甲", moves=[["9.6.0", 38.5, 90.67]]),
            B=dict(
                reason="乙", moves=[["10.6.0", 45.5, 104.1], ["9.7.0", 59.5, 95.88]]
            ),
        )
        self.retries = []

    def request(self, role, action, guide, ctx, rec):
        assert (role, action) == ("E", "propose")
        if "repair" in ctx:
            self.retries.append(ctx)
            assert "previous" not in ctx and "correction" not in ctx
            if ctx["repair"]["kind"] == "reason":
                assert ctx["current"] == self.decision
                assert ctx["repair"]["fields"] == [
                    dict(variant="", count=349, limit=300)
                ]
                return dict(reason="核对实物保留选择")
            assert ctx["current"]["A"] == self.design["A"]
            assert ctx["current"]["B"]["moves"][1] == self.design["B"]["moves"][1]
            (item,) = ctx["repair"]["fields"]
            assert (item["variant"], item["tree"], item["badAxes"]) == (
                "B",
                "10.6.0",
                ["u"],
            )
            assert item["xyM"] == ctx["current"]["B"]["moves"][0][1:]
            assert any(a < 101.37 < b for a, b in item["yAtX"])
            if self.repeat:
                return dict(B=dict(moves=[["10.6.0", 45.5, 104.1]]))
            if len(self.retries) == 1:
                return dict(
                    A=self.design["A"], B=dict(moves=[["10.6.0", 45.5, 101.37]])
                )
            return dict(B=dict(moves=[["10.6.0", 45.5, 101.37]]))
        if "stations" in ctx:
            return dict(focus=19, eye=19, aim=2, spanM=54, quote="", reason="观察")
        if "draft" in ctx:
            return deepcopy(self.design)
        views = ctx["observations"]["B"]
        self.decision = dict(
            choice="B",
            reading=[
                "water",
                *[views[v]["visiblePx"]["water"] for v in ("plan", "person")],
            ],
            reason="长" * 349,
        )
        return deepcopy(self.decision)


def simulate(model, home, old=None):
    p, shape, areas, seed = site()
    run = Scheduler(model, "offline")
    run.resume_home = home
    run.checkpoint = Checkpoint(run, "林缘")
    if old:
        run.checkpoint.old = deepcopy(old)
    task = run.delegate(None, "自然", ["world"], digest(canonical([p, shape, seed])))
    before = canonical(areas)
    output = nature_trials.build(run, task, "林缘", p, shape, areas, seed)
    assert canonical(areas) == before
    return run, output[0]


def test_scoped_retries_preserve_other_moves_and_checkpoint_complete_response(tmp_path):
    model = Replies()
    run, areas = simulate(model, tmp_path / "first")
    assert run.repairs == 3 and len(model.retries) == 3
    assert len([e for e in run.events if e["event"] == "design_rejected"]) == 3
    assert run.events[-1]["choice"] == "B"
    assert run.events[-1]["reason"] == "核对实物保留选择"
    assert run.events[-1]["reading"] == model.decision["reading"]
    rows = run.checkpoint.rows
    design = next(v for v in rows.values() if "A" in v)
    assert design["A"] == model.design["A"]
    assert design["B"]["moves"] == [
        ["10.6.0", 45.5, 101.37],
        model.design["B"]["moves"][1],
    ]
    replay, new = simulate(Replies(), tmp_path / "second", rows)
    assert not replay.calls and not replay.repairs
    assert canonical(areas) == canonical(new)


def test_repeated_margin_refusal_never_clamps_or_drops_a_tree(tmp_path):
    model = Replies(repeat=True)
    run, areas = simulate(model, tmp_path)
    assert run.repairs == 4 and len(model.retries) == 3
    assert run.events[-1]["choice"] == "draft"
    assert "relocation" not in areas[0]["habitat"]
    assert [e["variant"] for e in run.events if e["event"] == "nature_observation"] == [
        "draft"
    ]


def test_shortening_cannot_validate_a_bad_reading(tmp_path):
    class WrongReading(Replies):
        def request(self, role, action, guide, ctx, rec):
            reply = super().request(role, action, guide, ctx, rec)
            if "observations" in ctx:
                self.decision["reading"][1] = reply["reading"][1] = -1
            return reply

    run, areas = simulate(WrongReading(), tmp_path)
    assert run.events[-1]["choice"] == "draft"
    assert "relocation" not in areas[0]["habitat"]
    assert any(
        e["event"] == "design_rejected" and "像素" in e["reason"] for e in run.events
    )
    assert all("choice" not in value for value in run.checkpoint.rows.values())


def test_same_tree_in_two_variants_is_scoped_independently():
    cells = {(1, 2): [(5 * i, 5 * j, 1) for j in range(3) for i in range(3)]}
    plan = dict(aim=[5, 5, 0], span=24)
    row = {
        key: dict(moves=[["tree", x, 5], ["other", 7, 2]])
        for key, x in (("A", 0.1), ("B", 9.8))
    }
    repair = dict(kind="moves", fields=correction.margins(row, cells, plan))
    assert [d["variant"] for d in repair["fields"]] == ["A", "B"]
    edited = correction.apply(
        row,
        repair,
        dict(A=dict(moves=[["tree", 2, 5]]), B=dict(moves=[["tree", 9.7, 5]])),
    )
    again = dict(kind="moves", fields=correction.margins(edited, cells, plan))
    (item,) = again["fields"]
    assert item["variant"] == "B" and item["xyM"] == [9.7, 5]
    with pytest.raises(Invalid):
        correction.apply(edited, again, dict(B=dict(moves=[["other", 4, 5]])))
    final = correction.apply(edited, again, dict(B=dict(moves=[["tree", 8, 5]])))
    assert final["A"] == edited["A"] and final["B"]["moves"][1] == row["B"]["moves"][1]


def test_only_reason_fields_can_change_including_nested_request():
    row = dict(
        choice="A",
        reading=["leaf", 1, 2],
        reason="甲" * 301,
        routeRequest=dict(gap=0, reason="乙" * 201),
    )
    repair = dict(kind="reason", fields=correction.lengths(row))
    short = dict(reason="观测", routeRequest=dict(reason="复测"))
    assert correction.apply(row, repair, short) == dict(
        row, reason="观测", routeRequest=dict(gap=0, reason="复测")
    )
    for patch in [
        dict(short, choice="B"),
        dict(short, reading=["leaf", 2, 3]),
        dict(short, routeRequest=dict(gap=1, reason="改")),
        dict(reason="略"),
    ]:
        with pytest.raises(Invalid):
            correction.apply(row, repair, patch)
    assert len(row["reason"]) == 301 and row["routeRequest"]["gap"] == 0


@pytest.mark.parametrize("swap", [True, False])
def test_warped_cell_intervals_use_local_axes_and_the_actual_diagonal(swap):
    pts = [
        (i * 4 + j * j * 0.25, j * 5 + i * 0.7 + i * j * 0.16, 3 + i + j)
        for j in range(3)
        for i in range(3)
    ]
    if swap:
        pts = [(y, x, z) for x, y, z in pts]
    cells = {(1, 3): pts}
    near = [
        watershed.surface(pts, *uv) for uv in ((0.03, 0.58), (0.66, 0.97), (0.01, 0.01))
    ]
    plan = dict(aim=[5, 5, 0], span=18)
    row = dict(revision=dict(moves=[[str(i), *pt[:2]] for i, pt in enumerate(near)]))
    errors = correction.margins(row, cells, plan)
    assert [d["badAxes"] for d in errors] == [["u"], ["v"], ["u", "v"]]
    for i, item in enumerate(errors):
        assert item["variant"] == "revision"
        if i < 2:
            assert item["xAtY"] or item["yAtX"]
        for axis, key in enumerate(("xAtY", "yAtX")):
            for a, b in item[key]:
                for value in np.linspace(a, b, 21):
                    xy = item["xyM"].copy()
                    xy[axis] = value
                    assert abs(xy[1] - 5) <= 0.3 * plan["span"]
                    assert nature_space.anchor(cells, xy)[:2] == pytest.approx(xy)
