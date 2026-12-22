"""Street layout for Porto. All placement is deterministic and in WIR space."""

from functools import partial
from random import Random

from .kit import PI, Mesh, World
from .reading import clock
from .town import (
    basilica,
    boat,
    bridge,
    fountain,
    house,
    market,
    steeple,
    streetlight,
    tree,
)


def make(
    *,
    columns=6,
    houses=208,
    bridges=3,
    boats=24,
    markets=24,
    tower=True,
    domes=2,
    seed=8254,
    levels=0,
):
    width = 8 + 52 * columns
    available = list(range(56, width - 8, 104))
    links = (
        [available[len(available) // 2]]
        if bridges == 1
        else [
            available[round(i * (len(available) - 1) / (bridges - 1))]
            for i in range(bridges)
        ]
    )
    blocks = 6 * columns - 10
    residential = 0
    w = World("晴湾 · 运河城", [width, 240, 48], "双岸街区，静态建筑外观，运河宽 28 m")
    rng = Random(seed)
    w.group("land", "地面与河道")
    w.group("docks", "滨河大道与船只")
    w.group("core", "钟塔与广场")
    w.group("parks", "公园与集市")
    for key, fn in dict(
        bell=steeple,
        church=basilica,
        tree=tree,
        streetlamp=streetlight,
        market=market,
        bridge=bridge,
        fountain=fountain,
        clock=clock,
    ).items():
        w.define(key, fn)
    for k in [2, 3, 4]:
        for flag in [0, 1]:
            w.define(f"villa{k}{flag}", partial(house, k, flag))
    for i in [0, 1]:
        w.define("boat" + str(i), partial(boat, i))

    def slab(key, color, size):
        m = Mesh()
        m.box(color, (0, 0, size[2] / 2), size)
        w.define(key, m)

    slab("island", "road", (width, 106, 2.2))
    slab("block", "paving", (44, 26, 0.19))
    slab("plaza", "limestone", (44, 22, 0.19))
    slab("water", "water", (width, 28, 0.8))
    m = Mesh()
    m.box("stone", (0, 0, 0.068), (width, 8, 0.136))
    for i in range(width // 2):
        m.box(
            "limestone", (i * 2 - width // 2 + 1, 3.593, 0.189), (1.982, 0.814, 0.106)
        )
    w.define("quay", m)
    m = Mesh()
    for j in range(8):
        m.box("linen", (-3.5 + j, 0, 0.006), (0.48, 1.84, 0.012))
    w.define("crossing", m)
    m = Mesh()
    for y in [-0.42, 0, 0.42]:
        m.box("burr", (0, y, 0.51), (2.54, 0.319, 0.095))
    for x in [-1, 1]:
        for y in [-0.42, 0.42]:
            m.box("iron", (x, y, 0.236), (0.116, 0.105, 0.472))
        m.box("iron", (x, 0.42, 0.68), (0.074, 0.074, 0.88))
    m.box("burr", (0, 0.44, 0.912), (2.54, 0.095, 0.359))
    w.define("bench", m)
    m = Mesh()
    for i in range(9):
        m.box("burr", (0, (i - 4) * 0.53, 0.91), (1.86, 0.509, 0.17))
    for x in (-0.84, 0.84):
        for y in (-2.09, 2.09):
            m.rod("walnut", (x, y, 0), (x, y, 1.46), 0.114)
    w.define("pier", m)

    w.put("water", (width / 2, 120, 0), "land", name="潮水", kind="floor")
    for x in links:
        w.put("bridge", (x, 120, 2.2), "docks", name="石拱桥")
    for side in range(2):

        def yy(y, side=side):
            return 240 - y if side else y

        w.put("island", (width / 2, yy(53), 0), "land", name="街道基面", kind="floor")
        w.put("quay", (width / 2, yy(102), 2.2), "land", PI * side, name="滨水步道")
        for j in range(width // 8):
            x = 4 + 8 * j
            if all(abs(x - bridge_x) > 5.9 for bridge_x in links):
                w.put(
                    "tree",
                    (x, yy(101.52), 2.336),
                    "docks",
                    rng.random() * 6,
                    0.72 + rng.random() * 0.27,
                    name="行道树",
                )
            w.put("streetlamp", (x, yy(104.51), 2.336), "docks", name="河岸灯")
            if j % 2 == 0 and x + 3.24 + 1.27 <= width:
                w.put(
                    "bench",
                    (x + 3.24, yy(103.65), 2.336),
                    "docks",
                    PI * (1 - side),
                    name="河畔长椅",
                )
        for j in range(columns):
            cx = 30 + j * 52
            for dx in (-10, 10):
                x = cx + dx
                w.put("pier", (x, yy(108.42), 0.8), "docks", name="木栈桥")
                if (2 * j + int(dx > 0)) * 2 + side >= boats:
                    continue
                sail = int((j + side + (dx > 0)) % 3 == 0)
                w.put(
                    "boat" + str(sail),
                    (x + 5.85, yy(109.14), 1.301),
                    "docks",
                    PI * side,
                    name="白帆" if sail else "小渡船",
                    kind="vessel",
                )
            for k, (cy, height) in enumerate([(21, 26), (55, 26), (87, 22)]):
                y = yy(cy)
                street = w.group(
                    f"ward{side}{j}{k}",
                    f"{'北' if side else '南'}岸街坊 {j + 1}–{k + 1}",
                )
                w.put(
                    "block" if height == 26 else "plaza",
                    (cx, y, 2.2),
                    street,
                    name="铺石街区",
                    kind="floor",
                )
                base = 2.39
                site = (side, j, k)
                if site == (1, 2, 2):
                    if not tower:
                        w.put("fountain", (cx, y, base), "parks", name="广场喷泉")
                        continue
                    w.put("bell", (cx, y, base), "core", name="报时钟楼")
                    for i, (dx, dy) in enumerate(
                        [(0, -3.88), (3.88, 0), (0, 3.88), (-3.88, 0)]
                    ):
                        w.put(
                            "clock",
                            (cx + dx, y + dy, base + 19.5),
                            "core",
                            i * PI / 2,
                            1.46,
                            name="钟面",
                        )
                    for x in (-14, 14):
                        w.put("fountain", (cx + x, y, base), "core", name="塔前喷泉")
                elif site in [(0, 4, 1), (1, 1, 1)]:
                    if w.count["church"] >= domes:
                        w.put("fountain", (cx, y, base), "parks", name="广场喷泉")
                        continue
                    w.put(
                        "church",
                        (cx, y, base),
                        "core",
                        PI * int(side == 0),
                        name="穹顶礼堂",
                    )
                    for x in (-16, 16):
                        for d in (-8, 0, 8):
                            w.put(
                                "tree",
                                (cx + x, y + d, base),
                                "core",
                                0.3,
                                1.13,
                                name="广场树",
                            )
                elif site in [(1, 3, 2), (0, 1, 2)]:
                    w.put("fountain", (cx, y, base), "parks", name="市集喷泉")
                    for i in (-16, -9, 9, 16):
                        for t in (-6, 0, 6):
                            if w.count["market"] >= markets:
                                break
                            w.put(
                                "market",
                                (cx + i, y + t, base),
                                "parks",
                                colors=dict(
                                    red=rng.choice(["red", "ochre", "teal", "navy"])
                                ),
                                name="遮篷摊位",
                            )
                elif site in [(1, 4, 1), (0, 2, 2), (0, 0, 0), (1, 5, 0), (0, 3, 0)]:
                    w.put("fountain", (cx, y, base), "parks", name="公园喷泉")
                    for i in [-17, -10, 10, 17]:
                        for j2 in range(3):
                            w.put(
                                "tree",
                                (cx + i, y - 7 + 7 * j2, base),
                                "parks",
                                rng.random() * 6,
                                rng.uniform(0.86, 1.18),
                                name="乔木",
                            )
                    for dx in (-6, 6):
                        for dy in (-5, 5):
                            w.put(
                                "bench",
                                (cx + dx, y + dy, base),
                                "parks",
                                PI * int(dy < 0),
                                name="长椅",
                            )
                else:
                    units = houses // blocks + int(residential < houses % blocks)
                    residential += 1
                    for i in range(4):
                        for row in (-1, 1):
                            if units <= 0:
                                break
                            units -= 1
                            x = cx + (i - 1.5) * 10.5
                            floors = levels or (
                                rng.choice([2, 2, 3, 3, 3, 4])
                                if k != 2
                                else rng.choice([2, 3, 3, 4])
                            )
                            key = f"villa{floors}{rng.randrange(2)}"
                            walls = rng.choice(
                                [
                                    "cream",
                                    "rose",
                                    "honey",
                                    "limestone",
                                    "sage",
                                    "sky",
                                    "sand",
                                    "ivory",
                                ]
                            )
                            roof = rng.choice(["tile", "rust", "tile", "clay", "slate"])
                            shutters = rng.choice(
                                ["teal", "wine", "cobalt", "olive", "pine"]
                            )
                            colors = dict(
                                cream=walls,
                                tile=roof,
                                clay="rust" if roof != "slate" else "navy",
                                teal=shutters,
                                red=rng.choice(["red", "ochre", "teal", "navy"]),
                            )
                            w.put(
                                key,
                                (x, y + row * 5.06, base),
                                street,
                                PI * int(row > 0),
                                [rng.uniform(0.94, 1.03), 1, rng.uniform(0.92, 1.06)],
                                colors,
                                f"{floors} 层沿街商住楼",
                                "house",
                            )
        for i in range(1, columns):
            for y in (28, 48, 62, 82):
                w.put(
                    "crossing",
                    (4 + 52 * i, yy(y), 2.2),
                    "land",
                    kind="floor",
                    name="人行横道",
                )
    for x in links:
        w.constraints.append(
            dict(
                id=f"route{x}",
                type="keep_clear",
                frame="world",
                minM=[x - 2.84, 0, 3.51],
                maxM=[x + 2.84, 240, 7.31],
                required=True,
                requirementId="route",
            )
        )
    return w
