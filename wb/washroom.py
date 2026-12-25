"""Washroom-1. Static fittings inside a 2.44 by 1.08 m reservation. Front faces -Y."""


def build(block, col, modern):
    # The washstand faces the access aisle. Bottom elevations are above finished floor.
    x = -0.72
    block("plinth", "walnut", x, 0.083, 0, 0.79, 0.55, 0.105)
    block("case", col, x, 0.083, 0.105, 0.848, 0.60, 0.685)
    for i in (-1, 1):
        block("panel", "oak", x + i * 0.205, -0.237, 0.14, 0.391, 0.04, 0.6)
        block("handle", "brass", x + i * 0.061, -0.282, 0.52, 0.034, 0.05, 0.166)
    block("top", "ivory", x, 0.083, 0.79, 0.91, 0.695, 0.072)
    block("basin", "ivory", x, 0, 0.862, 0.54, 0.393, 0.056)
    for i in (-1, 1):
        block("rim", "ivory", x + i * 0.252, 0, 0.918, 0.036, 0.393, 0.086)
        block("rim", "ivory", x, 0.18 * i, 0.918, 0.468, 0.033, 0.086)
    block("drain", "steel" if modern else "clay", x, 0, 0.918, 0.064, 0.064, 0.009)
    for i in range(2):
        block(
            "linen",
            ("linen", "sage")[i],
            -1.084,
            0.06,
            0.862 + i * 0.06,
            0.154,
            0.372,
            0.06,
        )
    if modern:
        block("tap", "silver", x, 0.264, 0.862, 0.043, 0.043, 0.313)
        block("tap", "silver", x, 0.144, 1.175, 0.043, 0.283, 0.038)
        block("frame", "walnut", x, 0.38, 0.862, 0.84, 0.065, 1.113)
        block("mirrorGlass", "sky", x, 0.338, 1.12, 0.757, 0.019, 0.814)
        block("pedestal", "ivory", 0.063, 0, 0, 0.351, 0.43, 0.244)
        block("bowl", "ivory", 0.063, -0.064, 0.244, 0.424, 0.572, 0.163)
        block("seatLid", "white", 0.063, -0.064, 0.407, 0.44, 0.58, 0.044)
        block("cistern", "ivory", 0.063, 0.354, 0, 0.422, 0.242, 0.809)
        block("button", "silver", 0.063, 0.35, 0.809, 0.084, 0.066, 0.018)
        block("showerTray", "ivory", 0.756, 0, 0, 0.86, 0.946, 0.088)
        block("backboard", "sage", 0.756, 0.439, 0.088, 0.86, 0.068, 2.012)
        block("divider", "sky", 0.347, -0.024, 0.088, 0.042, 0.858, 1.97)
        block("riser", "silver", 0.76, 0.385, 0.865, 0.04, 0.04, 1.165)
        block("arm", "silver", 0.76, 0.231, 2.03, 0.04, 0.348, 0.04)
        block("showerHead", "steel", 0.76, 0.119, 1.982, 0.188, 0.175, 0.048)
        block("mixer", "silver", 0.76, 0.34, 0.81, 0.26, 0.13, 0.055)
        block("drain", "silver", 0.75, -0.18, 0.088, 0.131, 0.131, 0.008)
    else:
        block("ewer", "clay", -0.361, 0.135, 0.862, 0.154, 0.165, 0.227)
        block("neck", "clay", -0.361, 0.135, 1.089, 0.091, 0.093, 0.064)
        block("lip", "ochre", -0.361, 0.135, 1.153, 0.122, 0.119, 0.027)
        block("stool", "oak", 0.066, 0.116, 0, 0.403, 0.43, 0.409)
        block("linen", "linen", 0.066, 0.116, 0.409, 0.37, 0.305, 0.103)
        block("washTub", "oak", 0.76, 0, 0, 0.816, 0.884, 0.09)
        for i in (-1, 1):
            block("stave", "oak", 0.76 + i * 0.378, 0, 0.09, 0.06, 0.884, 0.488)
            block("stave", "maple", 0.76, i * 0.412, 0.09, 0.696, 0.06, 0.488)
            for h in (0.153, 0.471):
                block("binding", "iron", 0.76 + i * 0.418, 0, h, 0.02, 0.884, 0.046)
                block("binding", "iron", 0.76, i * 0.452, h, 0.856, 0.02, 0.046)
