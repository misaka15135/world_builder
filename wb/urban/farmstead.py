"""Farmstead-1. Walk-in timber buildings constructed in metres then instanced in ENU."""

import math

import numpy as np

from wb.common import fields, require
from wb.parametric.kit import Mesh, X

VERSION = "Farmstead-1"
USES = dict(
    hostelry="有廊旅店与客房",
    byre="带分栏和饲槽的马牛舍",
    hayloft="高位装料的干草库",
    granary="通风谷物仓与料斗",
)
MINIMUM = dict(
    hostelry=(12, 10, 8), byre=(10, 9, 5), hayloft=(9, 9, 6.5), granary=(9, 9, 6.5)
)
GUIDE = """ 对步行聚落中用途确切相符的传统木造建筑，优先明确标注 use，使内部作业成为可验收的构件。按临街宽、进深、总高给尺寸。hostelry 带门廊的两层旅店（至少12×10×8米），byre 有分隔栏、通风口与饲槽的马牛舍（至少10×9×5米，不用仅围场的 stable），hayloft 干草仓、granary 通风谷物仓（均至少9×9×6.5米，含高处装货口）。只有对应的地标用途才可用，不代替现代厂房、塔仓、架高干藏廊或特殊风格。没有指定尺寸时，建议每栋宽深在10至22米内，并给装载及进出留足高度。"""
BRIEF = """你是该楼独立的木构和使用空间设计师。只返回 {"roof":"slate","bays":4,"side":"both","canopy":"porch","reason":"与用途和原文相符的依据"}。roof 选 slate、clay、tile、rust 或 oak。bays 是单侧开间数，服从给出的 minBays 和 maxBays。side 选 left、right 或 both，指定畜栏或料仓在过道哪侧，单侧时对侧布置器材，旅店用 both。canopy 选 porch 覆盖门前廊、hood 局部门罩或 clear 留空，旅店用 porch。装料库使用 hood 或 clear，保持高处入口无遮挡。结合进深、实际使用、使用者数量和地区气候确定开间与装卸面，reason 简述选择。"""


def check_interiors(landmarks):
    uses = {a.get("use") for a in landmarks}
    require(
        "stable" not in uses,
        "stable 仅有外部围场。分栏、饲喂等室内需求须用 byre，单独的外部设施可省略 use。",
    )
    require(uses.intersection(USES), "需给承担乡建室内要求的地标指定对应 use")


def constraints(target):
    use = target["use"]
    width, depth, height = target["size"]
    require(
        all(a >= b for a, b in zip((width, depth, height), MINIMUM[use])),
        f"{use} 宽、深、高至少为 {MINIMUM[use]} 米，若与指定尺寸不符请改用常规翼楼",
    )
    bays = (
        min(6, int((width - 1.5) / 2.45))
        if use == "hostelry"
        else min(7, int((depth - 2.25) / (2.65 if use == "byre" else 2.1)))
    )
    return dict(minBays=2, maxBays=bays)


def design(reply, target):
    fields(reply, "roof bays side canopy reason")
    use = target["use"]
    limits = constraints(target)
    require(
        reply["roof"] in ("slate", "tile", "rust", "clay", "oak")
        and type(reply["bays"]) is int
        and limits["minBays"] <= reply["bays"] <= limits["maxBays"],
        f"核对屋面和可用开间 {limits}",
    )
    require(
        reply["side"] in ("left", "right", "both")
        and reply["canopy"] in ("porch", "hood", "clear")
        and isinstance(reply["reason"], str)
        and 0 < len(reply["reason"].strip()) <= 180,
        "请给出侧向、门廊与设计依据",
    )
    if use == "hostelry":
        require(
            reply["side"] == "both" and reply["canopy"] == "porch",
            "旅店需要两侧使用空间和有顶门廊",
        )
    if use in ("hayloft", "granary"):
        require(reply["canopy"] != "porch", "装料口须露空")
    return dict(
        reply,
        version=VERSION,
        use=use,
        sizeM=target["size"],
        guestFit=use == "hostelry",
    )


def palette(recipe):
    return dict(
        cover=recipe["roof"],
        manger="maple",
        bale="honey",
        hatch="cherry",
        bunk="linen",
        binWall="oak",
        gate="walnut",
    )


def build(r):
    w, d, h = r["sizeM"]
    kind = r["use"]
    inn = kind == "hostelry"
    stable = kind == "byre"
    loft = not (inn or stable)
    n = r["bays"]
    m = Mesh()
    X0 = w / 2 - 0.50
    back = d / 2 - 0.50
    front = -back + (
        1.56 if r["canopy"] == "porch" else 0.68 if r["canopy"] == "hood" else 0
    )
    length = back - front
    center = (front + back) / 2
    base = 0.16
    eave = h * (0.76 if inn else 0.66 if stable else 0.69)
    deck = eave / 2 if inn else max(3.10, h * 0.43)
    opening = 1.02 if inn else min(2.05, w * 0.17)
    top = min(2.45 if inn else 3.42, (eave if stable else deck) - 0.27)

    def b(c, x, y, z, a, g, k):
        m.box(c, (x, y, z + k / 2), (a, g, k))

    def beam(c, x, y, z, u, v, t, a=0.105):
        m.beam(c, (x, y, z), (u, v, t), a)

    b("stone", 0, center, 0, 2 * X0 + 0.26, length + 0.30, base)
    if inn and r.get("guestFit"):
        # Rear guest windows open at the head of each bay, clear of the flue.
        width = (2 * X0 - 2.25) / n
        b("wall", 0, back, base, 2 * X0, 0.16, deck + 0.91 - base)
        b("wall", 0, back, deck + 2.18, 2 * X0, 0.16, eave - deck - 2.18)
        cursor = -X0
        for j in range(n):
            left = -X0 + 0.13 + j * width
            wx = left + width / 2
            if abs(wx - 0.6) < 1.0:
                wx = left + 0.64 if wx <= 0.6 else left + width - 0.64
            b(
                "wall",
                (cursor + wx - 0.49) / 2,
                back,
                deck + 0.91,
                wx - 0.49 - cursor,
                0.16,
                1.27,
            )
            b("window", wx, back, deck + 0.91, 0.98, 0.04, 1.27)
            b("trim", wx, back, deck + 0.91, 0.064, 0.2, 1.27)
            b("trim", wx, back, deck + 1.6, 1, 0.21, 0.055)
            b("oak", wx, back, deck + 0.84, 1.23, 0.39, 0.089)
            cursor = wx + 0.49
        b("wall", (cursor + X0) / 2, back, deck + 0.91, X0 - cursor, 0.16, 1.27)
        guest_fittings(b, X0, back, base, deck)
    else:
        b("wall", 0, back, base, 2 * X0, 0.16, eave - base)
    # The central entrance and the loft hatch have real voids through the front.
    for sign in (-1, 1):
        x = sign * (X0 + opening) / 2
        # A bay is a reveal and a real opening, with room for a sliding door.
        start = opening + 0.2 if inn else min(X0 - 0.12, 2 * opening + 0.32)
        b(
            "wall",
            sign * (opening + start) / 2,
            front,
            base,
            start - opening,
            0.16,
            eave - base,
        )
        span = X0 - start
        count = max(1, int(span / 2.24)) if inn else int(span / 1.52)
        if not count:
            b("wall", sign * (X0 + start) / 2, front, base, span, 0.16, eave - base)
        for bay in range(count):
            width = span / count
            at = sign * (start + (bay + 0.5) * width)
            clear = min(1.22, width * 0.57)
            zs = (
                [(0.94, 2.18), (deck + 0.78, deck + 2.03)]
                if inn
                else [(1.68, min(2.32, top - 0.18))]
            )
            lower = base
            for bot, upper in zs:
                b("wall", at, front, lower, width, 0.16, bot - lower)
                for t in (-1, 1):
                    b(
                        "wall",
                        at + t * (width + clear) / 4,
                        front,
                        bot,
                        (width - clear) / 2,
                        0.16,
                        upper - bot,
                    )
                    b(
                        "trim",
                        at + t * (clear + 0.09) / 2,
                        front - 0.13,
                        bot - 0.04,
                        0.10,
                        0.12,
                        upper - bot + 0.09,
                    )
                    if inn:
                        b(
                            "teal",
                            at + t * (clear * 0.5 + 0.235),
                            front - 0.12,
                            bot,
                            0.19,
                            0.07,
                            upper - bot,
                        )
                b("trim", at, front - 0.12, bot - 0.096, clear + 0.36, 0.24, 0.10)
                b("trim", at, front - 0.12, upper, clear + 0.31, 0.18, 0.10)
                if inn:
                    b("window", at, front, bot, clear, 0.034, upper - bot)
                    b("trim", at, front - 0.06, (bot + upper) / 2, clear, 0.08, 0.061)
                for divider in [0] if inn else [-0.26, 0, 0.26]:
                    b(
                        "trim",
                        at + divider * clear,
                        front - 0.085,
                        bot,
                        0.046,
                        0.08,
                        upper - bot,
                    )
                lower = upper
            b("wall", at, front, lower, width, 0.16, eave - lower)
            b(
                "trim",
                at + sign * width / 2,
                front - 0.1,
                base,
                0.126,
                0.14,
                eave - base,
            )
        b(
            "trim",
            sign * (X0 + opening) / 2,
            front - 0.09,
            base,
            X0 - opening,
            0.12,
            0.20,
        )
        for k in range(1, 6):
            b(
                "oak",
                sign * (X0 + start) / 2,
                front - 0.086,
                base + 0.15 * k,
                span,
                0.025,
                0.026,
            )
        if not inn:
            for j in range(max(1, int((X0 - opening) / 0.32))):
                at = sign * (opening + 0.20 + j * 0.32)
                b(
                    "trim",
                    at,
                    front - 0.098,
                    top + 0.22,
                    0.037,
                    0.045,
                    max(0.06, eave - top - 0.23),
                )

        b("trim", sign * (opening + 0.09), front - 0.1, base, 0.18, 0.18, eave - base)
        b("trim", sign * X0, front - 0.08, base, 0.2, 0.20, eave - base)
        b("trim", sign * X0, back, base, 0.2, 0.22, eave - base)
        if not inn:
            # Sliding leaves parked either side of the loading aisle.
            a = min(opening, X0 - opening - 0.31)
            x = sign * (opening + 0.20 + a / 2)
            b("gate", x, front - 0.22, base + 0.045, a, 0.08, top - base - 0.12)
            for j in range(6):
                b(
                    "burr" if j % 3 else "oak",
                    x + (j - 2.5) * a / 6,
                    front - 0.27,
                    base + 0.07,
                    a / 6 - 0.014,
                    0.032,
                    top - base - 0.16,
                )
            for z in (base + 0.21, top - 0.28):
                b("trim", x, front - 0.31, z, a, 0.065, 0.115)
            beam(
                "trim",
                x - sign * a * 0.44,
                front - 0.31,
                base + 0.32,
                x + sign * a * 0.44,
                front - 0.31,
                top - 0.25,
            )
        # Side walls leave a continuous clerestory articulated by individual posts.
        sill = 1.05 if inn else 1.74
        high = min(eave - 0.3, sill + (0.96 if inn else 0.69))
        x = sign * X0
        b("wall", x, center, base, 0.16, length, sill - base)
        b("wall", x, center, high, 0.16, length, eave - high)
        if not inn:
            b("trim", x + sign * 0.075, center, high, 0.11, length, 0.11)
        for j in range(n):
            step = length / n
            y = front + (j + 0.5) * step
            for t in (-1, 1):
                b("wall", x, y + t * step * 0.39, sill, 0.16, step * 0.22, high - sill)
            if inn:
                b("window", x, y, sill, 0.035, step * 0.56, high - sill)
            for t in (-1, 0, 1):
                b("trim", x, y + t * 0.21 * step, sill, 0.17, 0.065, high - sill)
            b("trim", x + sign * 0.08, y, sill - 0.08, 0.23, 0.59 * step, 0.09)
            b("trim", x, y - step / 2, base, 0.23, 0.18, eave - base)
            if not inn:
                for j2 in range(1, 6):
                    b(
                        "trim",
                        x + sign * 0.083,
                        y + (j2 - 3) * step / 6,
                        base,
                        0.045,
                        0.04,
                        sill - base,
                    )
    b("trim", 0, front - 0.10, top, 2 * opening + 0.46, 0.24, 0.18)
    if loft:
        hatch = min(1.75, eave - deck - 0.16)
        b("wall", 0, front, top, 2 * opening, 0.16, deck - top)
        b("wall", 0, front, deck + hatch, 2 * opening, 0.16, eave - deck - hatch)
        for sign in (-1, 1):
            x = sign * (opening + 0.21 + opening * 0.39)
            b("hatch", x, front - 0.15, deck, opening * 0.78, 0.12, hatch)
            beam(
                "trim",
                x - 0.34 * opening,
                front - 0.24,
                deck + 0.12,
                x + 0.34 * opening,
                front - 0.24,
                deck + hatch - 0.12,
            )
        b("trim", 0, front - 0.15, deck - 0.16, 2 * opening + 0.34, 0.39, 0.16)
        b("trim", 0, front, deck + hatch, 2 * opening + 0.24, 0.32, 0.16)
        # Front mezzanine behind the open hoist door.
        b(
            "oak",
            0,
            front + length * 0.16,
            deck - 0.14,
            2 * X0 - 0.18,
            length * 0.32,
            0.14,
        )
        for side in (-1, 1):
            b(
                "trim",
                side * (opening + 0.26),
                front + length * 0.31,
                base,
                0.19,
                0.19,
                deck - 0.14 - base,
            )
            b(
                "bale" if kind == "hayloft" else "sand",
                side * (opening + 0.48),
                front + 0.81,
                deck,
                0.75,
                0.82,
                0.57,
            )
    elif inn:
        b("wall", 0, front, top, 2 * opening, 0.16, deck - top)
        b("wall", 0, front, deck + 2.16, 2 * opening, 0.16, eave - deck - 2.16)
        b("trim", 0, front - 0.08, deck + 2.16, 2 * opening + 0.28, 0.19, 0.18)
    else:
        b("wall", 0, front, top, 2 * opening, 0.16, eave - top)
    # Paired pitched roof planes, gable infill and ridge cap.
    radius = (X0 if loft else length / 2) + 0.39
    span = (length if loft else 2 * X0) + 0.72
    rise = h - eave - 0.19

    def pitch(x, z):
        return eave + rise * (1 - abs(x) / radius) + z

    for side in (-1, 1):
        a, c = sorted([0, radius * side])
        path = [
            (a, pitch(a, 0)),
            (c, pitch(c, 0)),
            (c, pitch(c, 0.12)),
            (a, pitch(a, 0.12)),
        ]
        if loft:
            m.profile("cover", path, center, span)
        else:
            m.profile("cover", [(x - center, z) for x, z in path], 0, span, axis=X)
        g = radius - 0.39
        face = [(-g, eave), (g, eave), (0, h - 0.21)]
        if loft:
            y = center + side * length / 2
            m.profile("wall", face, y, 0.15)
            for t in (-1, 1):
                beam("trim", 0, y + side * 0.10, h - 0.24, t * g, y + side * 0.10, eave)
            b("trim", 0, y + side * 0.09, eave, 0.17, 0.13, rise)
        else:
            m.profile(
                "wall", [(x - center, z) for x, z in face], X0 * side, 0.15, axis=X
            )
        b("trim", 0, center + side * length / 2, eave - 0.18, 2 * X0 + 0.34, 0.24, 0.18)
    b("trim", 0, center, h - 0.10, 0.23 if loft else span, span if loft else 0.23, 0.10)
    if r["canopy"] != "clear":
        extent = front + d / 2 - 0.08
        a = X0 if r["canopy"] == "porch" else opening + 0.46
        z = top + 0.24 if not inn else deck - 0.115
        b("cover" if not inn else "oak", 0, front - extent / 2, z, 2 * a, extent, 0.115)
        if inn:
            line = front - extent + 0.19
            b("trim", 0, line, deck + 0.94, 2 * a, 0.11, 0.106)
            b("trim", 0, line, deck + 0.10, 2 * a, 0.09, 0.086)
            rails = math.ceil(2 * a / 0.36)
            for k in range(rails):
                b(
                    "trim",
                    a * (2 * (k + 0.5) / rails - 1),
                    line,
                    deck + 0.18,
                    0.053,
                    0.063,
                    0.76,
                )
            for sign in (-1, 1):
                b(
                    "trim",
                    sign * (a - 0.2),
                    front - extent / 2,
                    deck + 0.93,
                    0.09,
                    extent,
                    0.11,
                )
                for x in (a - 0.22, opening + 0.47):
                    b("trim", sign * x, line, deck, 0.14, 0.14, eave - deck)
            b("cover", 0, line + 0.72, eave - 0.105, 2 * a, 1.83, 0.105)
            for sign in (-1, 1):
                bx = sign * (a + opening) / 2
                b("oak", bx, front - 0.43, base + 0.41, 1.91, 0.46, 0.084)
                for t in (-1, 1):
                    b("walnut", bx + t * 0.74, front - 0.43, base, 0.13, 0.43, 0.41)
        if extent > 1.2:
            b("stone", 0, front - extent / 2, 0, 2 * a, extent, base)
            for sign in (-1, 1):
                for dx in (a - 0.22, opening + 0.47):
                    x = sign * dx
                    b("trim", x, front - extent + 0.20, base, 0.17, 0.17, z - base)
                    beam(
                        "trim",
                        x,
                        front - extent + 0.20,
                        z - 0.56,
                        x - sign * 0.53,
                        front - extent + 0.20,
                        z - 0.04,
                    )
        else:
            for sign in (-1, 1):
                x = sign * (a - 0.18)
                beam("trim", x, front - 0.13, z - 0.43, x, front - extent + 0.08, z)
    if inn:
        lodging(b, beam, X0, front, back, base, deck, eave, n, r.get("guestFit"))
    else:
        service(b, beam, X0, front, back, base, eave, n, r, opening)
    # WIR uses unit geometry and a metric scale on each instance.
    scale = np.asarray(r["sizeM"], dtype=float)
    for blocks in m.blocks.values():
        for vertices, _, normals in blocks:
            vertices /= scale
            normals *= scale
            normals /= np.linalg.norm(normals, axis=1)[:, None]
    return m


def service(b, beam, x, front, back, base, eave, n, r, opening):
    # Stalls and storage terminate on either side of a continuous centre aisle.
    stable = r["use"] == "byre"
    step = (back - front - 0.68) / n
    for sign in (-1, 1):
        side = "left" if sign == -1 else "right"
        inside = sign * (opening + 0.24)
        outer = sign * (x - 0.2)
        depth = abs(outer - inside)
        cx = (inside + outer) / 2
        if r["side"] not in (side, "both"):
            for j in range(n):
                y = front + 0.34 + (j + 0.5) * step
                for t in (-1, 1):
                    b(
                        "trim",
                        outer - sign * 0.23,
                        y + t * step * 0.36,
                        base,
                        0.11,
                        0.11,
                        1.65,
                    )
                for k in range(3):
                    z = base + 0.18 + 0.52 * k
                    b("burr", outer - sign * 0.23, y, z, 0.53, step * 0.80, 0.07)
                    b(
                        "maple",
                        outer - sign * 0.23,
                        y,
                        z + 0.07,
                        0.39,
                        step * (0.55 - 0.12 * k),
                        0.23,
                    )
            continue
        for j in range(n + 1):
            y = front + 0.34 + j * step
            b("trim", inside, y, base, 0.16, 0.16, eave - base)
            b("trim", cx, y, eave - 0.28, depth, 0.155, 0.15)
            beam("trim", inside, y, eave - 1, inside + sign * 0.8, y, eave - 0.28)
            if stable:
                for k in range(4):
                    b("burr", cx, y, base + 0.17 + 0.34 * k, depth, 0.09, 0.18)
            if j == n:
                continue
            y += step * 0.5
            if stable:
                # Entry gate occupies only the rear portion of the bay.
                b("oak", inside, y + 0.21 * step, base, 0.12, 0.12, 1.35)
                for t in (0.28, 0.7, 1.12):
                    b(
                        "trim",
                        inside,
                        y + 0.35 * step,
                        base + t,
                        0.11,
                        0.28 * step,
                        0.095,
                    )
                tx = outer - sign * 0.37
                for v in (-1, 1):
                    b("trim", tx, y + v * 0.28 * step, base, 0.32, 0.13, 0.54)
                b("manger", tx, y, base + 0.54, 0.67, step * 0.72, 0.09)
                for v in (-1, 1):
                    b("oak", tx + v * 0.30, y, base + 0.63, 0.07, step * 0.72, 0.25)
                    b(
                        "oak",
                        tx,
                        y + v * (step * 0.36 - 0.04),
                        base + 0.63,
                        0.53,
                        0.08,
                        0.25,
                    )
                b("honey", tx, y, base + 0.63, 0.48, 0.59 * step, 0.16)
                for k in range(4):
                    b(
                        "sand",
                        tx - sign * (0.63 + 0.15 * k),
                        y + 0.21 * math.sin(j + k),
                        base,
                        0.13,
                        0.35,
                        0.024,
                    )
            elif r["use"] == "granary":
                a, g = depth * 0.83, step * 0.79
                b("walnut", cx, y, base, a, g, 0.17)
                for v in (-1, 1):
                    b("binWall", cx + v * (a - 0.09) / 2, y, base + 0.17, 0.09, g, 0.98)
                    b(
                        "oak",
                        cx,
                        y + v * (g - 0.09) / 2,
                        base + 0.17,
                        a - 0.18,
                        0.09,
                        0.98,
                    )
                b("sand", cx, y, base + 0.17, a - 0.19, g - 0.19, 0.83)
                for k in range(4):
                    b(
                        "maple",
                        cx + (k - 1.5) * a * 0.17,
                        y,
                        base + 1,
                        a * 0.16,
                        g * 0.64,
                        0.09,
                    )
            else:
                count = max(1, min(4, int(depth / 1.14)))
                for level in range(2 + (j % 2)):
                    for k in range(max(1, count - level)):
                        at = inside + sign * (0.66 + 1.1 * k)
                        z = base + level * 0.55
                        b(
                            "bale" if level % 2 == 0 else "ochre",
                            at,
                            y,
                            z,
                            1.04,
                            step * 0.68,
                            0.55,
                        )
                        for v in (-1, 1):
                            b("burr", at + v * 0.32, y, z, 0.036, step * 0.70, 0.562)


def guest_fittings(b, x, back, base, deck):
    # Letter cubbies with brass key hooks behind reception.
    b("walnut", -1.84, back - 0.12, base + 1.14, 2.12, 0.08, 1.22)
    for i in range(4):
        b("oak", -1.84, back - 0.265, base + 1.14 + i * 0.39, 2.12, 0.26, 0.05)
    for i in range(7):
        px = -2.87 + i * 0.342
        b("oak", px, back - 0.265, base + 1.16, 0.053, 0.25, 1.17)
        if i < 6:
            for j in range(3):
                z = base + 1.19 + j * 0.39
                if (i + j) % 4 == 0:
                    b("paper", px + 0.17, back - 0.26, z, 0.24, 0.14, 0.12)
                elif (i + j) % 3:
                    b("brass", px + 0.17, back - 0.21, z + 0.19, 0.047, 0.15, 0.042)
                    b("brass", px + 0.17, back - 0.265, z + 0.064, 0.033, 0.035, 0.13)
    # Framed static lanterns above the public area, with clearance below.
    for px in (-x * 0.36, x * 0.36):
        z = min(2.95, deck - 0.35)
        b("iron", px, back - 2.46, z, 0.04, 0.04, deck - 0.17 - z)
        b("honey", px, back - 2.46, z - 0.36, 0.265, 0.265, 0.36)
        for a in (-0.36, 0):
            b("iron", px, back - 2.46, z + a - 0.034, 0.34, 0.34, 0.052)
        for i in (-1, 1):
            for j in (-1, 1):
                b(
                    "walnut",
                    px + 0.13 * i,
                    back - 2.46 + 0.13 * j,
                    z - 0.36,
                    0.04,
                    0.04,
                    0.36,
                )
    # Bell, ledger and page markings at counter height.
    b("brass", -2.58, back - 1.72, base + 1.13, 0.22, 0.19, 0.053)
    b("bronze", -2.58, back - 1.72, base + 1.183, 0.146, 0.13, 0.09)
    b("brass", -2.58, back - 1.72, base + 1.273, 0.051, 0.05, 0.04)
    for j in range(4):
        b("ink", -1.48, back - 1.81 + j * 0.052, base + 1.175, 0.31, 0.013, 0.004)


def lodging(b, beam, x, front, back, base, deck, eave, n, guest):
    depth = back - front
    middle = (front + back) / 2
    # Double-height slot at the east. Ascend from the back toward the gallery.
    stair_x = x - 1.04
    run = min(5.1, depth - 2.6)
    start = back - (1.31 if guest else 0.55)
    arrival = start - run
    b("oak", -0.95, middle, deck - 0.17, 2 * x - 2.1, depth - 0.18, 0.17)
    for l, u in ((front + 0.09, arrival), (start, back - 0.09)):
        b("oak", stair_x, (l + u) / 2, deck - 0.17, 1.8, u - l, 0.17)
    count = math.ceil((deck - base) / 0.19)
    for i in range(count):
        z = (deck - base) * (i + 1) / count
        b(
            "walnut",
            stair_x,
            start - run * (i + 0.5) / count,
            base,
            1.52,
            run / count,
            z,
        )
    beam("trim", stair_x - 0.78, start, base + 0.9, stair_x - 0.78, arrival, deck + 0.9)
    for j in range(5):
        b(
            "trim",
            stair_x - 0.78,
            start - run * (j + 0.5) / 5,
            base + (deck - base) * (j + 0.5) / 5,
            0.07,
            0.07,
            0.90,
        )
    # Sleeping chambers, opening onto the long front gallery.
    width = (2 * x - 2.25) / n
    split = back - depth * 0.52
    for i in range(n):
        left = -x + 0.13 + i * width
        cx = left + width / 2
        if i:
            b(
                "wall",
                left,
                (split + back) / 2,
                deck,
                0.095,
                back - split,
                eave - deck - 0.08,
            )
        b(
            "wall",
            left + (width - 0.97) / 2,
            split,
            deck,
            width - 0.97,
            0.09,
            eave - deck - 0.08,
        )
        b("trim", left + width - 0.485, split, deck + 2.12, 0.97, 0.115, 0.14)
        bx = left + 0.72
        by = back - 1.27
        b("walnut", bx, by, deck, 1.15, 2.16, 0.36)
        b("bunk", bx, by, deck + 0.36, 1.12, 2.10, 0.18)
        b("ivory", bx, by + 0.71, deck + 0.54, 0.86, 0.38, 0.14)
        b("wine" if i % 2 else "pine", bx, by - 0.33, deck + 0.54, 1.13, 1.35, 0.07)
        if guest:
            b("trim", bx, by + 1.08, deck, 1.17, 0.074, 0.82)
            b("brass", left + 0.55, split + 0.075, deck + 0.24, 0.11, 0.039, 0.145)
            b("oak", left + width - 0.13, split + 0.14, deck + 1.88, 0.08, 0.23, 0.16)
            if width > 3.1:
                b("walnut", left + width - 0.47, back - 1.45, deck, 0.72, 1.08, 1.65)
                for j in (-1, 1):
                    b(
                        "oak",
                        left + width - 0.84,
                        back - 1.45 + j * 0.26,
                        deck + 0.10,
                        0.045,
                        0.48,
                        1.46,
                    )
                    b(
                        "brass",
                        left + width - 0.87,
                        back - 1.45 + j * 0.079,
                        deck + 0.73,
                        0.06,
                        0.05,
                        0.19,
                    )
        if width > 2.63:
            b("walnut", bx + 1.01, by + 0.52, deck, 0.57, 0.63, 0.57)
            b("cream", bx + 1.01, by + 0.52, deck + 0.57, 0.23, 0.22, 0.15)
        b("burr", left + 0.55, split + 0.33, deck, 0.82, 0.47, 0.42)
        b("oak", left + 0.55, split + 0.33, deck + 0.42, 0.86, 0.51, 0.07)
        b("rug", cx, split - 0.56, deck, width - 0.12, 0.79, 0.021)
        b("trim", left + width - 1.02, split, deck, 0.093, 0.14, 2.1)
    b(
        "wall",
        x - 2.08,
        (split + back) / 2,
        deck,
        0.11,
        back - split - 0.12,
        eave - deck - 0.06,
    )
    # Ground-floor dining, reception, masonry hearth and an exterior chimney.
    for side in (-1, 1):
        cx = -x + 1.94 if side < 0 else x - 3.38
        for k in range(max(1, int((depth - 1.95) / 3.65))):
            y = front + 2.05 + 3.65 * k
            for t in (-1, 1):
                for q in (-1, 1):
                    b("trim", cx + t * 0.41, y + q * 0.88, base, 0.11, 0.11, 0.76)
                b("walnut", cx + t * 0.89, y, base, 0.36, 1.86, 0.43)
            b("oak", cx, y, base + 0.76, 1.08, 2.12, 0.09)
            for q in (-1, 1):
                b("ivory", cx, y + q * 0.56, base + 0.85, 0.33, 0.34, 0.05)
                b("clay", cx + 0.24, y + q * 0.31, base + 0.85, 0.16, 0.16, 0.21)
    # A runner and cross beams orient the reception hall.
    b("rug", 0, middle - 1, base, 1.58, depth - 3, 0.025)
    for y in (front + 0.32, middle, back - 0.37):
        b("trim", -1, y, deck - 0.39, 2 * x - 2.12, 0.20, 0.22)
    b("burr", -1.80, back - 1.72, base, 2.35, 0.6, 1.02)
    b("oak", -1.80, back - 1.72, base + 1.02, 2.49, 0.73, 0.11)
    b("paper", -1.48, back - 1.72, base + 1.13, 0.49, 0.29, 0.045)
    b("brick", 0.6, back - 0.42, base, 1.48, 0.61, deck - base - 0.17)
    b("ink", 0.6, back - 0.75, base, 1.06, 0.09, 1.04)
    b("stone", 0.6, back - 0.73, base + 1.05, 1.65, 0.29, 0.18)
    for i in (-1, 0, 1):
        b("burr", 0.60 + 0.24 * i, back - 0.91, base, 0.22, 0.34, 0.16)
    b("brick", 0.6, back + 0.215, 0, 0.68, 0.41, eave * 1.19)
    b("stone", 0.6, back + 0.215, eave * 1.19, 0.82, 0.50, 0.15)


def tally(mesh):
    """Read back counts from named solid box slots, not from the brief."""
    return {
        name: sum(p["count"] for p in mesh["parts"] if p["name"] == name) // 36
        for name in ("manger", "gate", "hatch", "bunk", "binWall", "bale")
        if any(p["name"] == name for p in mesh["parts"])
    }
