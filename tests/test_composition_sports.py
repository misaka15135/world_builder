"""SportsFields-1. Static assemblies and Compose-1 registration. Local ENU metres."""

import numpy as np
import pytest

from wb.common import Invalid
from wb.composition import geometry, plan, sports
from wb.composition.flow import compile_group
from wb.composition.sports_equipment import DECK
from wb.geometry import validate_mesh
from wb.parametric.kit import COLORS
from wb.scene import solids

LANDMARKS = {
    "athletics_track": {
        "弯道分道线",
        "直道分道线",
        "起终点",
        "跑道编号",
        "球门后网",
        "中圈",
    },
    "football_pitch": {"草坪剪纹", "罚球区", "横梁", "球门后网", "角球弧"},
    "basketball_court": {"篮圈", "篮板", "篮网", "三分弧", "限制区线"},
    "volleyball_court": {"标志杆", "立柱护套", "进攻线", "上沿织带", "纵向网绳"},
    "tennis_court": {"网心带", "发球线", "单打边线", "上沿织带", "横向网绳"},
}


def _grounded(asset, xyz):
    """Walk actual touching solids. Thin lines cannot float above the field."""
    bodies = []
    names = []
    for part, manifold in zip(
        asset.mesh["parts"], solids(asset.mesh, xyz), strict=True
    ):
        for s in manifold.decompose():
            bodies.append(s)
            names.append(part["name"])
    bounds = np.array([s.bounding_box() for s in bodies])
    lo, hi = bounds[:, :3], bounds[:, 3:]
    reach = (lo[:, None] <= hi[None, :] + 1e-6).all(axis=2)
    attached = lo[:, 2] < 1e-6
    queue = list(np.flatnonzero(attached))
    while queue:
        i = queue.pop()
        for j in np.flatnonzero(reach[i] & reach[:, i] & ~attached):
            if bodies[i].min_gap(bodies[j], 0.01) <= 1e-5:
                attached[j] = True
                queue.append(j)
    assert attached.all(), [
        name for name, ok in zip(names, attached, strict=True) if not ok
    ]


@pytest.mark.parametrize("tool", LANDMARKS)
@pytest.mark.parametrize("compact", (False, True))
def test_complete_components_and_measured_shape_program(tool, compact):
    assert tool in geometry.TOOLS and tool in geometry.PARTS and tool in sports.GUIDE
    assert geometry.scenery_sizes([tool])[tool] == sports.DEFAULTS[tool]
    dims = (sports.MINIMUM if compact else sports.DEFAULTS)[tool]
    size = [dims[1], dims[0], dims[2]] if compact else list(dims)
    assert sports.plan_size(tool, [*size[:2], 0.02]) == size
    spec = {"field": dict(size=size, features={tool: 1}, count=1)}
    programs, art = compile_group(dict(parts=sports.program(tool)), spec, lambda: None)
    assert programs["field"] == sports.program(tool)
    asset, slots = art["field"]
    xyz = validate_mesh(asset.mesh, len(slots))
    assert set(slots) <= COLORS.keys()
    assert LANDMARKS[tool] <= {p["name"] for p in asset.mesh["parts"]}
    assert np.ptp(xyz, axis=0) == pytest.approx(size, abs=1e-6)
    assert xyz.min(0) == pytest.approx([-size[0] / 2, -size[1] / 2, 0], abs=1e-6)
    assert 1000 < len(asset.mesh["indices"]) // 3 < geometry.TRI_LIMIT
    _grounded(asset, xyz)


def _vertices(m, name):
    return np.vstack(
        [
            points
            for k, blocks in m.blocks.items()
            if k.endswith("@" + name)
            for points, _, _ in blocks
        ]
    )


@pytest.mark.parametrize(
    "size", [[58, 34, 2.62], [99, 58, 2.62], [132, 72, 2.62], [182, 98, 2.62]]
)
def test_track_bends_clear_the_goals_and_pitch(size):
    m = sports.build("athletics_track", size)
    lanes = _vertices(m, "直道分道线")
    radius = np.min(np.abs(lanes[:, 1]))
    tangent = lanes[:, 0].max()
    for name in ("球门后网", "足球边线", "门柱", "球门底框"):
        xy = abs(_vertices(m, name)[:, :2])
        distance = np.hypot(np.maximum(xy[:, 0] - tangent, 0), xy[:, 1])
        assert distance.max() < radius - 0.5
    assert np.isclose(_vertices(m, "横梁")[:, 2].min() - DECK, 2.44)


def test_apron_growth_does_not_distort_sporting_equipment():
    for size in ([24, 14, 4.12], [46, 28, 4.12]):
        m = sports.build("basketball_court", size)
        hoops = _vertices(m, "篮圈")
        assert hoops[:, 2].max() == pytest.approx(DECK + 3.05)
        assert np.ptp(hoops[:, 1]) == pytest.approx(0.502)
        assert np.ptp(_vertices(m, "篮板")[:, 1]) == pytest.approx(1.80)
    tennis = sports.build("tennis_court", [42, 24, 1.22])
    assert np.ptp(_vertices(tennis, "单打边线")[:, 0]) == pytest.approx(23.77)
    assert _vertices(tennis, "网心带")[:, 2].max() == pytest.approx(DECK + 0.914)


def test_invalid_site_cannot_silently_stretch_the_assembly():
    assert sports.plan_size("basketball_court", [2, 4, 20]) == [14, 24, 4.12]
    with pytest.raises(Invalid):
        geometry.assemble(
            sports.program("basketball_court"), [2, 4, 20], {"basketball_court": 1}
        )
    with pytest.raises(Invalid):
        sports.plan_size("unused", [12, 12, 12])


def test_real_court_reservation_keeps_building_scale_and_fixed_site_contract():
    p = dict(
        kind="compose",
        name="社区运动中心",
        environment="outdoor",
        style="浅色外墙，蓝色球场",
        problem="",
        size=[34, 26, 10],
        aisle=[0, 0, 0],
        items=[
            dict(
                id="club",
                name="服务楼",
                detail="训练室与器材库",
                mount="floor",
                region="north",
                features={"building": 1},
                count=1,
                size=[24, 14, 9],
            ),
            dict(
                id="pitch",
                name="田径场",
                detail="场内有草坪",
                mount="floor",
                region="south",
                features={"athletics_track": 1},
                count=1,
                size=[28, 14, 0.25],
            ),
        ],
    )
    with pytest.raises(Invalid):
        plan.validate(dict(p, fixedSite=True))
    specs = plan.validate(p)
    assert specs["pitch"]["size"] == sports.MINIMUM["athletics_track"]
    assert specs["club"]["size"] == [24, 14, 9]
    assert plan.size_site(p, specs)["size"] == [58, 34, 10]


@pytest.mark.parametrize("size", [[40, 40, 2.62], [106, 19, 2.62]])
def test_pitch_has_a_clear_long_axis_even_when_the_parcel_does_not(size):
    m = sports.build("football_pitch", size)
    length, width = np.ptp(_vertices(m, "足球边线"), axis=0)[:2]
    assert 1.3 * width < length < 2.31 * width
    assert np.min(abs(_vertices(m, "罚球弧")[:, 0])) < np.min(
        abs(_vertices(m, "罚球区")[:, 0])
    )
