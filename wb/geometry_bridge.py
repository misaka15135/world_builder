"""Bridge-1. One rectangular crosspiece between two arms. Local XYZ in metres."""

from math import floor

from . import assembly, assembly_faces, assembly_layout
from .common import number, require, vector

VERSION = "Bridge-1"


def _face(axis, sign):
    return next(
        face for face, axes in assembly_faces.AXES.items() if axes[:2] == (axis, sign)
    )


def connect(row, previous, radial):
    """Compile the requested joint to one Assembly-2 mount, keeping all IDs."""
    name, first, tool, second, thickness, material = row
    require(
        tool == "bridge"
        and all(type(n) is int and 1 <= n <= len(previous) for n in (first, second))
        and first != second,
        "桥接须用 bridge 引用两根不同的在先方杆",
    )
    left, right = previous[first - 1], previous[second - 1]
    parent, face = left[1:3]
    require(
        type(parent) is int
        and 1 <= parent < min(first, second)
        and type(right[1]) is int
        and right[1:3] == [parent, face]
        and isinstance(face, str)
        and face in assembly_faces.AXES
        and not any(i in radial for i in (first, second, parent)),
        "两杆须贴同一长方体的同一面",
    )
    base = previous[parent - 1][5:8]
    size = left[5:8]
    require(
        all(vector(v, 3, 0.012, 1.95) for v in (base, size, right[5:8]))
        and size == right[5:8]
        and number(thickness, 0.012, 1.95),
        "桥接须用等尺寸方杆，尺寸和梁厚均为0.012至1.95米",
    )
    normal, sign, a, b = assembly_faces.AXES[face]
    require(
        all(vector(r[3:5], 2, -1, 1) for r in (left, right))
        and all(size[k] <= base[k] for k in (a, b))
        and sum(left[j] != right[j] for j in (3, 4)) == 1,
        "两杆面内不可越边，u、v 均在[-1,1]且只在一个轴上分开",
    )
    index, span = (3, a) if left[3] != right[3] else (4, b)
    delta = (right[index] - left[index]) * (base[span] - size[span]) / 2
    # Both arm centres are rounded to micrometres by resolve(). Use the
    # lower possible separation so independent rounding cannot cause intrusion.
    gap = round(floor(abs(delta) * 1e6 + 1e-9) / 1e6 - size[span], 9)
    depth = round(size[normal] - thickness, 9)
    require(
        min(gap, depth) >= 0.012,
        f"桥接净跨{gap}米、孔深{depth}米，均须至少0.012米",
    )
    joint = _face(span, 1 if delta > 0 else -1)
    uv = [sign if k == normal else 0 for k in assembly_faces.AXES[joint][2:]]
    dims = size.copy()
    dims[span], dims[normal] = gap, thickness
    return [name, first, joint, *uv, *dims, material]


def measure(cells, link, first, second, face, joint):
    """Check both joints and the void on local (x,y,z,w,d,h) boxes in metres."""
    ids = (link, first, second)
    require(
        all(type(i) is int and 1 <= i <= len(cells) for i in ids)
        and len(set(ids)) == 3
        and all(isinstance(f, str) and f in assembly_faces.AXES for f in (face, joint)),
        "桥接实测需要三个不同件号、杆贴面和梁贴面",
    )
    beam, one, two = (cells[i - 1] for i in (link, first, second))
    k, sign, *_ = assembly_faces.AXES[face]
    j, direction, *_ = assembly_faces.AXES[joint]
    require(k != j, "横梁须沿父面延伸")
    areas = [
        assembly_faces.check_contact(beam, one, joint),
        assembly_faces.check_contact(beam, two, _face(j, -direction)),
    ]
    # Require aligned ends, not merely overlapping projections.
    outer = beam[k] + sign * beam[k + 3] / 2
    require(
        all(abs(outer - arm[k] - sign * arm[k + 3] / 2) <= 3e-6 for arm in (one, two)),
        "横梁未与两杆外端齐平",
    )
    depth = min(arm[k + 3] for arm in (one, two)) - beam[k + 3]
    require(min(beam[j + 3], depth) >= 0.012 - 3e-6, "桥接孔隙不足")
    void = list(beam)
    void[k] -= sign * (beam[k + 3] + depth) / 2
    void[k + 3] = depth
    for i, cell in enumerate(cells, 1):
        if i not in ids:
            require(
                any(
                    abs(cell[t] - void[t]) >= (cell[t + 3] + void[t + 3]) / 2 - 3e-6
                    for t in range(3)
                ),
                f"第{i}件占用桥接孔隙",
            )
    return dict(
        version=VERSION,
        axes="local XYZ",
        units="m",
        link=link,
        arms=[first, second],
        spanM=round(beam[j + 3], 6),
        depthM=round(depth, 6),
        voidBoundsM=assembly_faces.bounds(void[:3], void[3:]),
        contactBoundsM2=areas,
    )


def preflight(rows, links):
    """Root-relative only. The caller still checks site limits and collisions."""
    require(sum(r[1] == 0 for r in rows) == 1, "桥接样件须有唯一底件")
    _, report = assembly_layout.preview(rows, rows[0][5:8], assembly.MATERIALS)
    cells = [[*b["center"], *b["size"]] for b in report["boxesM"]]
    for link, first, second in links:
        measure(cells, link, first, second, rows[first - 1][2], rows[link - 1][2])
