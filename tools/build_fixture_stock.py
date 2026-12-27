"""Publish FixtureStock-1. Input ENU metres, right-handed Y-up glTF 2.0 output."""

import argparse
import itertools
import shutil
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np

from tools.fixture_designs import DESIGNS, design
from wb.assetlib_catalog import Catalog
from wb.assetlib_mount import ReadOnlyLibrary
from wb.common import canonical, digest
from wb.parametric.kit import COLORS
from wb.urban.observer import png

VERSION = "FixtureStock-1"
FAMILIES = {
    "timber": ("oak walnut maple mahogany ash cherry birch ebony", 0, 0.57),
    "metal": ("steel iron brass silver zinc gold copper bronze", 0.84, 0.43),
    "weave": ("linen navy teal sage indigo rust wine rose ochre jade", 0, 0.91),
    "enamel": ("", 0, 0.47),
}


@lru_cache
def maps(style):
    """Seamless grain, brush marks, woven twill and fine glaze. No external inputs."""
    y, x = np.indices((1024, 1024))
    if style == "timber":
        phase = y + np.rint(
            8 * np.sin(x * np.pi / 256 + y * np.pi / 128) + 3 * np.cos(x * np.pi / 32)
        ).astype(int)
        relief = (phase % 32) // 4 + ((phase + 6) % 64) // 8 + (phase % 4)
    elif style == "metal":
        relief = (y * 17 % 32) // 4 + ((y * 5 + x // 128) % 8)
    elif style == "weave":
        relief = np.where(
            ((x // 4 - y // 4) % 4) < 2, abs(x % 4 - 2) * 5, abs(y % 4 - 2) * 5
        )
    else:
        relief = ((x % 16) ** 2 + 3 * (y % 16) ** 2 + (x % 32) * (y % 32)) % 9
    shade = 255 - relief * 2
    normal = [128 + np.roll(relief, 1, a) - np.roll(relief, -1, a) for a in (1, 0)]
    full = np.full_like(x, 255)
    return [
        png(np.stack(channels, axis=-1).astype(np.uint8))
        for channels in (
            (shade, shade, shade),
            (full, full - 2 * relief, full),
            (normal[0], normal[1], full),
        )
    ]


@lru_cache
def bevel():
    """Closed 26-panel chamfered unit solid. Split edges for hard face normals."""
    points, normals, uv, faces = [], [], [], []

    def panel(verts):
        xyz = np.array(verts, dtype=float)
        n = np.cross(xyz[1] - xyz[0], xyz[2] - xyz[0])
        if n @ xyz[0] < 0:
            xyz = xyz[::-1]
            n = -n
        start = len(points)
        points.extend(xyz.tolist())
        normals.extend([(n / np.linalg.norm(n)).tolist()] * len(xyz))
        uv.extend([(0, 0), (1, 0), (1, 1), (0, 1)][: len(xyz)])
        faces.extend([start, start + 1, start + 2])
        if len(xyz) == 4:
            faces.extend([start, start + 2, start + 3])

    def tip(signs, axis):
        return [s * (0.5 if j == axis else 0.483) for j, s in enumerate(signs)]

    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for sign in (-1, 1):
            row = []
            for u, v in [(-1, -1), (-1, 1), (1, 1), (1, -1)]:
                p = [0] * 3
                p[i], p[j], p[k] = sign, u, v
                row.append(tip(p, i))
            panel(row)
        for a, b in itertools.product((-1, 1), repeat=2):
            row = []
            for axis, sign in ((j, -1), (j, 1), (k, 1), (k, -1)):
                p = [0] * 3
                p[i], p[j], p[k] = sign, a, b
                row.append(tip(p, axis))
            panel(row)
    for signs in itertools.product((-1, 1), repeat=3):
        panel([tip(signs, i) for i in range(3)])
    raw = bytearray()
    accessors, views = [], []
    for row, kind in (
        (points, "VEC3"),
        (normals, "VEC3"),
        (uv, "VEC2"),
        (faces, "SCALAR"),
    ):
        indices = kind == "SCALAR"
        payload = np.array(row, dtype="<u2" if indices else "<f4").tobytes()
        accessors.append(
            dict(
                bufferView=len(views),
                componentType=5123 if indices else 5126,
                count=len(row),
                type=kind,
            )
        )
        views.append(dict(buffer=0, byteOffset=len(raw), byteLength=len(payload)))
        raw.extend(payload)
    accessors[0].update(min=[-0.5] * 3, max=[0.5] * 3)
    return bytes(raw), views, accessors


def gltf(cells):
    raw, views, accessors = bevel()
    files = {"body.bin": raw}
    doc = dict(
        asset=dict(version="2.0", generator=VERSION),
        scene=0,
        scenes=[dict(nodes=list(range(len(cells))))],
        nodes=[],
        materials=[],
        meshes=[],
        buffers=[dict(uri="body.bin", byteLength=len(raw))],
        bufferViews=views,
        accessors=accessors,
        images=[],
        textures=[],
    )
    palette = {}
    families = {}
    for index, (part, color, x, y, z, w, d, h) in enumerate(cells):
        if color not in palette:
            slot = palette[color] = len(palette)
            style = next(
                (k for k, (names, _, _) in FAMILIES.items() if color in names.split()),
                "enamel",
            )
            if style not in families:
                families[style] = len(doc["textures"])
                for label, image in zip(
                    ("base", "mr", "normal"), maps(style), strict=True
                ):
                    name = style + "-" + label + ".png"
                    files[name] = image
                    doc["textures"].append(dict(source=len(doc["images"])))
                    doc["images"].append(dict(uri=name))
            base = families[style]
            _, metal, rough = FAMILIES[style]
            rgb = [
                round(
                    ((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / (255 * 12.92),
                    6,
                )
                for v in bytes.fromhex(COLORS[color])
            ]
            glass = color == "glass"
            pbr = dict(
                baseColorFactor=[*rgb, 0.26 if glass else 1],
                roughnessFactor=0.15 if glass else rough,
                metallicFactor=metal,
                baseColorTexture=dict(index=base),
                metallicRoughnessTexture=dict(index=base + 1),
            )
            doc["materials"].append(
                dict(
                    name=color,
                    pbrMetallicRoughness=pbr,
                    normalTexture=dict(index=base + 2),
                    alphaMode="BLEND" if glass else "OPAQUE",
                )
            )
            doc["meshes"].append(
                dict(
                    primitives=[
                        dict(
                            attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2),
                            indices=3,
                            material=slot,
                        )
                    ]
                )
            )
        doc["nodes"].append(
            dict(
                name=part + str(index + 1),
                mesh=palette[color],
                scale=[w, h, d],
                translation=[x, round(z + h / 2, 7), -y],
            )
        )
    files["model.gltf"] = canonical(doc)
    return files


def sources(root):
    index = {}
    entries = []
    for kit in sorted(DESIGNS):
        row = design(kit)
        files = gltf(row["cells"])
        directory = root / kit
        directory.mkdir()
        for name, data in files.items():
            (directory / name).write_bytes(data)
        model = "model.gltf"
        hashes = {name: digest(data) for name, data in files.items()}
        ref = digest(canonical([model, hashes]))
        meta = dict(
            schema="AssetSource-1",
            id="fixture1-" + kit,
            name=row["name"],
            source="https://world-builder.invalid/fixture-stock-v1/" + kit,
            author="World Builder FixtureStock",
            license="CC0-1.0",
            licenseUrl="https://creativecommons.org/publicdomain/zero/1.0/",
            units="m",
            up="Y",
            category=row["category"],
            tags=row["tags"],
            model=model,
            files=[
                dict(path=k, bytes=len(files[k]), sha256=h) for k, h in hashes.items()
            ],
            fixture=dict(
                version=VERSION,
                kit=kit,
                axes="ENU",
                front="-Y",
                sizeM=row["sizeM"],
                cells=row["cells"],
            ),
        )
        record = canonical(meta)
        (directory / "record.json").write_bytes(record)
        entries.append(
            dict(assetRef=ref, path=kit + "/record.json", sha256=digest(record))
        )
        index[kit] = ref
    selection = canonical(
        dict(schema="AssetLibrarySelection-1", units="m", axes="ENU", entries=entries)
    )
    (root / "selection.json").write_bytes(selection)
    return index, digest(selection)


def publish(output):
    """Publish one new read-only root. Never merge into, replace or open a user's WIR."""
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        index, key = sources(root)
        dest = root / "bundle"
        dest.mkdir()
        # A stable publication identity, independent of random scene IDs and time.
        catalog = Catalog(
            SimpleNamespace(
                doc={"projectId": "world-builder-fixture-stock-v1"},
                file=SimpleNamespace(root=dest),
            )
        )
        catalog.import_selection(root, "selection.json", key)
        sha = digest((catalog.root / "catalog.json").read_bytes())
        mounted = ReadOnlyLibrary(dest, sha)
        for ref in index.values():
            mounted._read(ref)
        manifest = canonical(
            dict(
                version=VERSION,
                units="m",
                axes="ENU",
                front="-Y",
                limits="Static furniture only. No motion, operation, traffic or clearance verification.",
                indexSHA256=sha,
                kits=index,
            )
        )
        (dest / "fixtures.json").write_bytes(manifest)
        (dest / ".gitattributes").write_text(
            "* -text\nlibrary/** -text\n", encoding="ascii", newline="\n"
        )
        shutil.copytree(dest, output, ignore=shutil.ignore_patterns(".lock"))
    return digest(manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, help="New directory for the published bundle"
    )
    print(publish(parser.parse_args().output.resolve()))
