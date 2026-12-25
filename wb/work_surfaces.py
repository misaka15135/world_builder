"""BenchProcess-2. Static equipment in bench-local metres, +Z up, -Y aisle."""

PROCESSES = {
    "cut": "片材裁切，叠料、展开的半成品、直尺与裁刀",
    "join": "硬质条板装配，备料、组装中的框架、锤与凿",
    "paint": "手绘上色，画板、颜料格与画笔",
    "draft": "制图，铺开的图纸、线稿、样板、平行尺与铅笔",
    "plane": "木工刨削，工件、手刨、压块和边角料",
}

PARTS = {
    "cut": {"stockSheet", "workpiece", "ruler", "knifeBlade", "toolGrip"},
    "join": {"stockBar", "workpiece", "malletHead", "chisel", "toolGrip"},
    "paint": {"paintWell", "workpiece", "brushTip", "toolGrip"},
    "draft": {"workpiece", "linework", "ruler", "pencil", "swatch"},
    "plane": {"workpiece", "planeBody", "planeGrip", "planeIron", "offcut"},
}


def measured(tools, parts):
    """After edits, count only parts supported from this bench's top."""
    process = next((k for k, required in PARTS.items() if required <= tools), None)
    top = next((v for v in parts if v[1] == "top"), None) if process else None
    if top is None:
        return None
    supported = [top]
    for v in sorted(parts, key=lambda p: p[5] - p[8] / 2):
        if v[1] not in PARTS[process]:
            continue
        if any(
            abs(v[j] - top[j]) + v[j + 3] / 2 > top[j + 3] / 2 + 2e-6 for j in (3, 4)
        ):
            return None
        if not any(
            abs(v[5] - p[5] - (v[8] + p[8]) / 2) <= 2e-6
            and all(abs(v[j] - p[j]) < (v[j + 3] + p[j + 3]) / 2 - 2e-6 for j in (3, 4))
            for p in supported
        ):
            return None
        supported.append(v)
    return process


def build(block, process, index):
    """Keep stock at the back, tools to one side and the front edge free."""
    side = 1 if index % 2 == 0 else -1

    def part(name, color, x, y, z, w, d, h):
        block(name, color, side * x, y, 0.95 + z, w, d, h)

    if process == "draft":
        part("workpiece", "paper", -0.22, -0.01, 0, 1.26, 0.80, 0.015)
        part("ruler", "brass", -0.22, -0.335, 0.015, 1.16, 0.05, 0.014)
        for j in range(4):
            height = 0.085 + 0.053 * ((index + j) % 4)
            x = -0.59 + j * 0.25
            part(
                "linework", "night", x, -0.17 + height / 2, 0.015, 0.018, height, 0.006
            )
            part(
                "linework", "night", x + 0.09, -0.16 + height, 0.015, 0.18, 0.02, 0.006
            )
        for j in range(2):
            part(
                "pencil",
                "ochre" if j else "wine",
                0.50 + j * 0.066,
                0,
                0,
                0.032,
                0.38,
                0.032,
            )
        for j, mat in enumerate(("burr", "slate", "maple")):
            part("swatch", mat, 0.82, 0.27 - j * 0.27, 0, 0.26, 0.23, 0.035)
    elif process == "plane":
        part("workpiece", "maple", -0.15, -0.10, 0, 1.6, 0.44, 0.083)
        part(
            "planeBody",
            "iron",
            -0.1 + index % 2 * 0.25,
            -0.10,
            0.083,
            0.51,
            0.16,
            0.079,
        )
        shift = -0.1 + index % 2 * 0.25
        part("planeIron", "zinc", shift, -0.10, 0.162, 0.045, 0.12, 0.125)
        for s in (-1, 1):
            part(
                "planeGrip",
                "walnut",
                shift + 0.165 * s,
                -0.10,
                0.162,
                0.094,
                0.092,
                0.084 if s > 0 else 0.126,
            )
        for j in range(4):
            part(
                "offcut",
                ("oak", "maple")[j % 2],
                -0.52 + 0.026 * j,
                0.23 + 0.059 * j,
                0,
                0.52 + 0.058 * j,
                0.048,
                0.043,
            )
        for y in (-0.26, 0.06):
            part("offcut", "walnut", 0.79, y, 0, 0.18, 0.17, 0.12)
    elif process == "cut":
        for i, color in enumerate(("mahogany", "cherry", "linen")[: 3 - index % 2]):
            part(
                "stockSheet",
                color,
                -0.55 + i * 0.04,
                0.32,
                i * 0.028,
                0.79,
                0.25,
                0.028,
            )
        part("workpiece", "burr", -0.12, -0.08, 0, 1.02, 0.48, 0.025)
        part("workpiece", "cherry", -0.24, -0.07, 0.025, 0.56, 0.32, 0.02)
        part("ruler", "brass", 0.24, -0.08, 0.025, 0.08, 0.46, 0.02)
        for i in range(6):
            part("graduation", "ink", 0.22, -0.27 + 0.07 * i, 0.045, 0.04, 0.012, 0.006)
        part("knifeBlade", "zinc", 0.62, 0.09, 0, 0.066, 0.22, 0.015)
        part("toolGrip", "ink", 0.62, -0.16, 0, 0.09, 0.28, 0.06)
    elif process == "join":
        for i in range(3):
            part(
                "stockBar", "walnut", -0.34 + i * 0.05, 0.36, i * 0.06, 1.1, 0.14, 0.06
            )
        for y in (-0.28, 0.16):
            part("workpiece", "maple", -0.2, y, 0, 0.98, 0.10, 0.07)
        for x in (-0.62, 0.22)[: 1 + index % 2]:
            part("workpiece", "oak", x, -0.06, 0, 0.10, 0.34, 0.07)
        part("malletHead", "walnut", 0.56, 0.22, 0, 0.33, 0.15, 0.14)
        part("toolGrip", "maple", 0.56, -0.095, 0, 0.07, 0.48, 0.07)
        part("chisel", "zinc", 0.87, 0.11, 0, 0.06, 0.28, 0.025)
        part("toolGrip", "walnut", 0.87, -0.15, 0, 0.08, 0.24, 0.08)
    elif process == "paint":
        part("workpiece", "walnut", -0.34, 0.04, 0, 1.14, 0.72, 0.05)
        part("workpiece", "paper", -0.34, 0.04, 0.05, 1.02, 0.60, 0.018)
        for i, color in enumerate(("cobalt", "ochre", "wine", "jade")):
            part("paintWell", "ivory", 0.45, -0.215 + i * 0.17, 0, 0.16, 0.16, 0.07)
            part("pigment", color, 0.45, -0.215 + i * 0.17, 0.07, 0.12, 0.12, 0.01)
            if i <= index % 3:
                part(
                    "pigment",
                    color,
                    -0.63 + 0.17 * i,
                    0.08,
                    0.068,
                    0.14,
                    0.29 - 0.05 * i,
                    0.006,
                )
        for x in (0.71, 0.84):
            part("toolGrip", "walnut", x, -0.08, 0, 0.04, 0.46, 0.04)
            part("brushTip", "ochre", x, 0.225, 0, 0.06, 0.15, 0.04)
