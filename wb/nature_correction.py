"""NatureCorrection-1. E-only scoped replies, WIR-C2 ENU m, local u/v unitless."""

import math
from copy import deepcopy

from . import nature_space
from .common import Invalid, fields, number, require
from .watershed import surface

VERSION = "NatureCorrection-1"
LIMIT = 300
GUIDE = """只回复 repair 指定的 JSON 字段。current 是本轮原提案，未开放的值由系统原样保留。仅在完整复验通过后生效。"""
SHORTEN = """仅缩短列出的 reason，保留原意和实测依据。count 是去首尾空白后的字符数，须非空且不超过 limit。按原嵌套返回。variant 为空串表示顶层，只返回 {"reason":"精简依据"}。"""
MOVE = """只交所列稿号和树号的新绝对坐标，例如 {"B":{"moves":[["树号",东,北]]}}。每稿按所列次序提交。revision 表示返工稿。ENU 米。uv 为当前落点在实际地格的局部比例，badAxes 标明越界局部轴。xAtY 是固定原 y 时可选的 x 连续区间，yAtX 同理。两者不可当成矩形组合。区间只核对当前格留边和俯视范围。可自选同区其他可种植位置。仍须避水路、避眼站至少 0.6 米、平移至少 0.25 米、满足株距和整树边界，不改其余落点。"""


def slices(pts, xy, plan):
    """Slice the inset mapped across all eight terrain triangles, not its AABB."""
    import shapely as sh

    lo = nature_space.MARGIN
    hi = 1 - lo
    # The four inset edges cross the half-grid and the u-v diagonal seams.
    knots = (lo, 0.5 - lo, 0.5, 0.5 + lo, hi)
    boundary = (
        [(t, lo) for t in knots[:-1]]
        + [(hi, t) for t in knots[:-1]]
        + [(t, hi) for t in knots[:0:-1]]
        + [(lo, t) for t in knots[:0:-1]]
    )
    patch = sh.Polygon([surface(pts, u, v)[:2] for u, v in boundary])
    cx, cy = plan["aim"][:2]
    dx, dy = plan["span"] / 2, plan["span"] * 0.3
    x, y = xy

    def intervals(line, axis):
        if not patch.is_valid:
            return []
        result = []
        for part in sh.get_parts(patch.intersection(sh.LineString(line))):
            if part.is_empty or not part.length:
                continue
            a, b = part.bounds[axis], part.bounds[axis + 2]
            # Inward millimetre bounds avoid giving a rounded-out invalid end.
            left = (math.floor(a * 1000) + 1) / 1000
            right = (math.ceil(b * 1000) - 1) / 1000
            if left <= right:
                result.append([left, right])
        return sorted(result)

    return dict(
        xAtY=intervals([(cx - dx, y), (cx + dx, y)], 0) if abs(y - cy) <= dy else [],
        yAtX=intervals([(x, cy - dy), (x, cy + dy)], 1) if abs(x - cx) <= dx else [],
    )


def margins(row, cells, plan, retry=()):
    failed = []
    for name in ("A", "B", "revision"):
        design = row.get(name)
        if not isinstance(design, dict) or not isinstance(design.get("moves"), list):
            continue
        moves = design["moves"]
        if not 1 <= len(moves) <= 8:
            continue
        for i, move in enumerate(moves):
            if not (
                isinstance(move, list)
                and len(move) == 3
                and isinstance(move[0], str)
                and all(number(v) for v in move[1:])
            ):
                continue
            tree, x, y = move
            item = dict(variant=name, index=i, tree=tree, xyM=[x, y])
            if retry and (name, i) not in retry:
                continue
            try:
                key, u, v = nature_space.locate(cells, [x, y])
            except Invalid:
                if retry:
                    failed.append(
                        dict(item, cell=None, uv=None, badAxes=None, xAtY=[], yAtX=[])
                    )
                continue
            bad = [
                a
                for a, t in (("u", u), ("v", v))
                if min(t, 1 - t) < nature_space.MARGIN
            ]
            if bad or retry:
                failed.append(
                    dict(
                        item,
                        cell=list(key),
                        uv=[round(u, 9), round(v, 9)],
                        badAxes=bad,
                        **slices(cells[key], [x, y], plan),
                    )
                )
    return failed


def lengths(row):
    errors = []
    for name in ("", "A", "B", "revision", "routeRequest"):
        parent = row.get(name) if name else row
        text = parent.get("reason") if isinstance(parent, dict) else None
        limit = 200 if name == "routeRequest" else LIMIT
        if isinstance(text, str) and len(text.strip()) > limit:
            errors.append(dict(variant=name, count=len(text.strip()), limit=limit))
    return errors


def apply(current, repair, reply):
    """Reassemble only named fields. The caller validates the complete result."""
    result = deepcopy(current)
    groups = {}
    for item in repair["fields"]:
        groups.setdefault(item["variant"], []).append(item)
    fields(reply, " ".join(k or "reason" for k in groups))
    for name, batch in groups.items():
        src = reply[name] if name else reply
        dest = result[name] if name else result
        if repair["kind"] == "reason":
            if name:
                fields(src, "reason")
            require(
                isinstance(src["reason"], str) and src["reason"].strip(),
                "请只交非空的精简理由",
            )
            dest["reason"] = src["reason"]
        else:
            fields(src, "moves")
            moves = src["moves"]
            require(
                isinstance(moves, list) and len(moves) == len(batch),
                "请仅回复列出的落点",
            )
            for item, move in zip(batch, moves, strict=True):
                require(
                    isinstance(move, list)
                    and len(move) == 3
                    and move[0] == item["tree"]
                    and all(number(v) for v in move[1:]),
                    "请按原顺序交指定树号及两个坐标",
                )
                dest["moves"][item["index"]] = move
    return result


class Scoped:
    """Adapt E replies before Compose validates and checkpoints the complete proposal."""

    def __init__(self, run, task, log, cells=None):
        self.run, self.task, self.record, self.cells = run, task, log, cells
        self.repair = self.current = None

    def __getattr__(self, name):
        return getattr(self.run, name)

    @property
    def repairs(self):
        return self.run.repairs

    @repairs.setter
    def repairs(self, value):
        self.run.repairs = value

    def ask(self, role, action, guide, ctx, task):
        if not self.repair or task is not self.task:
            return self.run.ask(role, action, guide, ctx, task)
        short = self.repair["kind"] == "reason"
        local = dict(
            current=deepcopy(self.current),
            repair=deepcopy(self.repair),
            failure=ctx["failedAttempts"][-1],
        )
        if not short:
            for key in ("intent", "path", "trees", "centersM", "cameras", "sizeM"):
                local[key] = ctx[key]
        patch = self.run.ask(
            role, action, GUIDE + (SHORTEN if short else MOVE), local, task
        )
        return apply(self.current, self.repair, patch)

    def validate(self, check, row, args):
        try:
            return check(row)
        except Invalid as exc:
            if overlong := lengths(row):
                self.repair = dict(version=VERSION, kind="reason", fields=overlong)
            elif self.cells is not None and (
                isinstance(exc, nature_space.CellMargin)
                or self.repair
                and self.repair["kind"] == "moves"
            ):
                retry = set()
                if not isinstance(exc, nature_space.CellMargin):
                    retry = {
                        (item["variant"], item["index"])
                        for item in self.repair["fields"]
                    }
                failed = margins(row, self.cells, args["cameras"]["plan"], retry)
                if not failed:
                    raise
                m = nature_space.MARGIN
                self.repair = dict(
                    version=VERSION, kind="moves", fields=failed, uvRange=[m, 1 - m]
                )
            else:
                # A valid shortening cannot authorize a new choice or reading.
                # Leave the rejected patch out of the locked proposal.
                raise
            self.current = deepcopy(row)
            self.record("nature_correction", repair=self.repair, current=self.current)
            raise
