"""AssetPose-1. Six explicit ENU resting attitudes before world yaw, m and rad."""

from math import atan2, cos, sin, sqrt

import numpy as np
from shapely import MultiPoint, Point

from .common import require
from .scene import matrix, trs

Q = sqrt(0.5)
ATTITUDES = {
    "+Z": [0, 0, 0, 1],
    "-Z": [1, 0, 0, 0],
    "+Y": [Q, 0, 0, Q],
    "-Y": [-Q, 0, 0, Q],
    "+X": [0, -Q, 0, Q],
    "-X": [0, Q, 0, Q],
}


def tilt(up):
    require(
        isinstance(up, str) and up in ATTITUDES, "up_axis 须为 +X、-X、+Y、-Y、+Z 或 -Z"
    )
    pose = trs([0, 0, 0])
    pose["rotationXyzw"] = ATTITUDES[up]
    return np.rint(matrix(pose)[:3, :3])


def oriented_size(size, up):
    return (np.abs(tilt(up)) @ size).tolist()


def pose_evidence(model):
    """Unranked measurements, all supplied by the same immutable revision."""
    xyz = np.vstack([p[0] for p in model.parts])
    options = {}
    for axis in ATTITUDES:
        rotated = xyz @ tilt(axis).T
        contact = base_band(rotated)
        options[axis] = dict(
            sizeM=np.ptp(rotated, axis=0).round(6).tolist(),
            bottomSpanM=contact["spanM"],
            hullM2=contact["hullM2"],
            boxCenterInside=contact["boxCenterInside"],
        )
    return dict(
        options=options,
        limit=contact["limit"]
        + "横向尺寸为 yaw_rad=0。在 fit 和 place 中传同一 up_axis。",
    )


def local_pose(host, desired, up):
    local = np.linalg.inv(host) @ desired
    scale = np.linalg.norm(local[:3, :3], axis=0)
    require((scale > 0).all(), "父链尺度无效")
    yaw = (local[:3, :3] / scale) @ tilt(up).T
    angle = atan2(yaw[1, 0], yaw[0, 0])
    result = trs(local[:3, 3].tolist(), angle)
    c, s = cos(angle / 2), sin(angle / 2)
    x, y, z, w = ATTITUDES[up]
    result["rotationXyzw"] = [
        c * x - s * y,
        c * y + s * x,
        c * z + s * w,
        c * w - s * z,
    ]
    result["scale"] = scale.tolist()
    require(
        np.allclose(host @ matrix(result), desired, rtol=0, atol=1e-8),
        "父链含无法用局部 TRS 表达的倾斜或剪切",
    )
    return result


def base_band(xyz):
    """Geometric evidence only. No inference of mass, balance or static friction."""
    low = xyz.min(0)
    span = xyz.max(0) - low
    tol = min(0.002, float(span[2]) * 0.01)
    near = xyz[xyz[:, 2] <= low[2] + tol, :2]
    outline = MultiPoint(near).convex_hull
    return dict(
        thicknessM=tol,
        spanM=np.ptp(near, axis=0).tolist(),
        hullM2=outline.area,
        boxCenterInside=bool(outline.covers(Point(low[:2] + span[:2] * 0.5))),
        limit="底部薄层顶点的水平凸包。含空隙，不代表接触面积。包围盒中心不是重心，不能推断稳定性。",
    )
