"""OBJ-1: static, triangulated Wavefront geometry in WIR world space (m, RH ENU)."""

import numpy as np

from .common import digest, require
from .export import write_verified
from .scene import points, world

SCOPE = "OBJ-1，静态三角网格，米，右手 X 东 Y 北 Z 上。展开实例，不含材质、纹理、层级和行为。"


def geometry(value):
    transforms = world(value.data)
    for obj in value.data["objects"]:
        if obj["assetRef"]:
            mesh = value.assets[obj["assetRef"]].mesh
            xyz = np.reshape(mesh["positions"], (-1, 3))
            yield (
                points(transforms[obj["id"]], xyz),
                np.reshape(mesh["indices"], (-1, 3)),
            )


def encode(header, value):
    lines = [
        f"# World Builder OBJ-1 WIR-C2 {header['contentHash']} m RH ENU static geometry only"
    ]
    offset = 1
    for index, (vertices, faces) in enumerate(geometry(value)):
        lines.append(f"o mesh_{index}")
        lines.extend(f"v {x:.17g} {y:.17g} {z:.17g}" for x, y, z in vertices)
        lines.extend(f"f {a} {b} {c}" for a, b, c in faces + offset)
        offset += len(vertices)
    return ("\n".join(lines) + "\n").encode("ascii")


def verify(path, header, value):
    count = 0
    offset = 1
    faces_total = 0
    with path.open(encoding="ascii") as stream:
        require(header["contentHash"] in stream.readline(), "OBJ 源版本不符")
        for vertices, faces in geometry(value):
            require(stream.readline().strip() == f"o mesh_{count}", "OBJ 分组错误")
            for expected in vertices:
                kind, *xyz = stream.readline().split()
                require(
                    kind == "v" and list(map(float, xyz)) == expected.tolist(),
                    "OBJ 坐标错误",
                )
            for face in faces:
                kind, *indices = stream.readline().split()
                require(
                    kind == "f" and list(map(int, indices)) == (face + offset).tolist(),
                    "OBJ 索引错误",
                )
            offset += len(vertices)
            count += 1
            faces_total += len(faces)
        require(count and not stream.read(), "OBJ 缺失网格或含多余记录")
    return dict(
        nodes=count,
        triangles=faces_total,
        vertices=offset - 1,
        sha256=digest(path.read_bytes()),
        verified=True,
    )


class ObjExporter:
    suffix = ".obj"

    def write(self, project, path, expected=None):
        return write_verified(
            project, path, expected, self.suffix, SCOPE, encode, verify
        )
