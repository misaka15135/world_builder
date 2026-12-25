"""StationViews-1. WIR-C2 from door and workstation height, ENU metres."""

import argparse
from pathlib import Path

import numpy as np

from tools.street_views import surfaces, view
from wb import VERSION, components, interior_design
from wb.common import canonical, require
from wb.project import ProjectFile
from wb.room_relations import FORWARD
from wb.scene import points, table, world
from wb.urban.observer import png


def capture(source, destination, target, room, bench=()):
    doc, scene = ProjectFile(source).read()
    require(scene is not None, "需要已提交场景")
    obj = table(scene.data["objects"])[target]
    arch = obj["geometry"]["architecture"]
    floor = room.split("/")[0]
    group = next(r for r in arch["subdivision"][floor] if r["id"] == room)
    con = components.restore(arch)
    z = (int(floor[5:]) - 1) * con.pitch + 0.16
    matrix = world(scene.data)[target]
    meshes = list(surfaces(scene))
    record = dict(
        tool="StationViews-1",
        sourceHash=doc["contentHash"],
        version=VERSION,
        room=room,
        target=target,
        units=doc["units"],
        axes=doc["axes"],
        widthPx=900,
        lighting="StreetViews-1",
        views={},
    )
    destination.mkdir(parents=True, exist_ok=False)

    def save(key, eye, aim, angle):
        eye, aim = points(matrix, np.array([eye, aim], dtype=float))
        rgb, pixels = view(meshes, eye, aim, width=900, hfov=angle)
        record["views"][key] = dict(
            eyeM=list(eye), aimM=list(aim), hfovDeg=angle, pixels=pixels
        )
        (destination / (key + ".png")).write_bytes(png(rgb))

    a, b, d, e = group["boundsM"]
    sign = -1 if group["northDoor"] else 1
    y = e if sign < 0 else b
    x = (a + d) / 2
    save(
        "entry",
        [x, y + 0.55 * sign, z + 1.60],
        [x, y + sign * (e - b) * 0.70, z + 1.02],
        86,
    )
    save("cross", [a + 0.54, y + sign * 0.83, z + 1.60], [x, (b + e) / 2, z + 1.05], 82)
    if group.get("placement") == "Interior-2":
        counts = {}
        for kit, x, y, t in interior_design.placements(
            group, con.repeat_limits.get(floor, 16)
        ):
            counts[kit] = counts.get(kit, 0) + 1
            if kit not in ("workbench", "desk", "lab", "reading") or (
                counts[kit] > 2 and not (kit == "workbench" and counts[kit] in bench)
            ):
                continue
            dx, dy = FORWARD[t]
            dx, dy = dx, dy * sign
            save(
                kit + str(counts[kit]),
                [x + 1.35 * dx - 0.32 * dy, y + 1.35 * dy + 0.32 * dx, z + 1.60],
                [x, y, z + 1.00],
                85,
            )
    (destination / "views.json").write_bytes(canonical(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "destination"):
        parser.add_argument(key, type=Path)
    parser.add_argument("target")
    parser.add_argument("room")
    parser.add_argument(
        "--bench",
        type=int,
        action="append",
        default=[],
        help="Additional workbench number, starting at 1",
    )
    capture(**vars(parser.parse_args()))
