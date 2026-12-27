"""Showcase-1, metre scale, right-handed +Z up. Local closed mesh prototypes."""

import math
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import manifold3d as mf
import numpy as np

from wb.common import canonical, require
from wb.export import GlbExporter
from wb.geometry import Asset
from wb.project import Project
from wb.scene import Scene, empty_object, trs

PI = math.pi
TAU = math.tau
sin, cos = math.sin, math.cos
Z = (0, 0, 1)
Y = (0, 1, 0)
X = (1, 0, 0)

# Display swatches in sRGB. WIR stores linear reflectance.
COLORS = {
    "walnut": "573121",
    "burr": "8c4b2b",
    "cherry": "a35c32",
    "mahogany": "421e19",
    "oak": "b87d49",
    "maple": "d29b60",
    "ash": "d8bd94",
    "birch": "e4cda8",
    "ebony": "251c1b",
    "ink": "182832",
    "bronze": "956039",
    "brass": "e1af59",
    "gold": "edc77b",
    "iron": "303939",
    "zinc": "71878b",
    "limestone": "ead6b7",
    "marble": "e6e5df",
    "black_marble": "27282b",
    "ivory": "fff1d1",
    "opal": "fff3ce",
    "work_light": "fff2da",
    "teal": "165855",
    "jade": "288065",
    "green_glass": "159563",
    "olive": "64773c",
    "leaf": "425e36",
    "lime": "9ca64b",
    "pine": "27503e",
    "cypress": "203e32",
    "needle": "37614b",
    "willow": "8da650",
    "moss": "587c3b",
    "blush": "ebcabc",
    "hay": "bfaa67",
    "bark": "463328",
    "grove_floor": "475938",
    "fern_floor": "526838",
    "umber_leaf": "894c24",
    "russet_leaf": "b7652c",
    "sward": "82954b",
    "turf": "708846",
    "trail_edge": "b69865",
    "loam": "74583d",
    "wine": "7f2231",
    "red": "b34731",
    "cobalt": "25465b",
    "steel": "41667c",
    "ochre": "d89a43",
    "plum": "653949",
    "linen": "eedbb4",
    "paper": "fff0c8",
    "rug": "812634",
    "indigo": "18334b",
    "night": "16292c",
    "cream": "f5dfba",
    "rose": "df9272",
    "honey": "f2bb69",
    "sage": "97b1a3",
    "sky": "81a5ad",
    "clay": "ae5238",
    "tile": "c76945",
    "rust": "973e29",
    "slate": "485865",
    "patina": "3e8980",
    "glass": "385464",
    "water": "2e8c97",
    "foam": "92c6bb",
    "stone": "b8ae98",
    "paving": "d8cbaf",
    "road": "92877b",
    "sand": "d7b185",
    "snow": "fcf5df",
    "grass": "7b924e",
    "navy": "233c54",
    "sun": "ffcf78",
    "orange": "ed671e",
    "white": "f1eee4",
    "black": "16171b",
    "gray": "828792",
    "mist": "c7c8c5",
    "blue": "284c99",
    "copper": "b1663c",
    "silver": "bdc6ce",
    "brick": "904836",
    "asphalt": "242c40",
    "obsidian": "12172b",
    "midglass": "26395e",
    "neon_cyan": "13dfff",
    "neon_rose": "ff1878",
    "neon_violet": "995bff",
    "neon_gold": "ff9622",
    "neon_mint": "2dffba",
    "neon_red": "ff3225",
    "neon_white": "c9ebff",
    "warm_window": "ffc887",
}


FINISH_NAMES = dict(
    walnut="胡桃木",
    oak="橡木",
    ebony="乌木",
    maple="枫木",
    ash="白蜡木",
    birch="桦木",
    cherry="樱桃木",
    mahogany="桃花心木",
    bronze="青铜",
    brass="黄铜",
    copper="紫铜",
    iron="铁",
    steel="钢",
    zinc="锌",
    gold="黄金",
    silver="银",
    limestone="石灰岩",
    marble="大理石",
    black_marble="黑色大理石",
    stone="石材",
    slate="板岩",
    brick="砖",
    clay="陶土",
    linen="亚麻",
    pine="墨绿",
    navy="深蓝",
    ivory="米白",
    mist="浅灰",
)
EDIT_COLORS = set(COLORS) | {
    shade + "_" + name for name in FINISH_NAMES for shade in ("light", "dark")
}


def surface(key):
    if key.startswith("boards_"):
        return dict(surface(key.removeprefix("boards_")), id=key)
    if key == "display_glass":
        # Reserved for actual panes. Do not offer as an opaque body material.
        return dict(
            id=key, baseColor=[0.29, 0.58, 0.71, 0.24], metallic=0.06, roughness=0.15
        )
    if key == "daylight_glass":
        return dict(
            id=key,
            baseColor=[0.45, 0.69, 0.78, 0.36],
            emissive=[0.33, 0.52, 0.64],
            metallic=0.03,
            roughness=0.20,
        )
    shade, _, family = key.partition("_")
    toned = key in EDIT_COLORS and key not in COLORS
    base = family if toned else key
    a = np.array(list(bytes.fromhex(COLORS[base]))) / 255
    if toned:
        a = a * 0.68 if shade == "dark" else a + (1 - a) * 0.30
    rgb = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    metal = base in {
        "brass",
        "bronze",
        "gold",
        "iron",
        "zinc",
        "patina",
        "silver",
        "copper",
    }
    shine = base in {"water", "glass", "green_glass", "opal", "marble", "black_marble"}
    return dict(
        id=key,
        baseColor=[*np.round(rgb, 6).tolist(), 1],
        **(
            {"emissive": np.round(rgb, 6).tolist()}
            if key.startswith("neon_") or key in ("warm_window", "work_light")
            else {}
        ),
        metallic=0.72 if metal else 0.08 if shine else 0,
        roughness=0.28 if metal else 0.16 if shine else 0.68,
    )


def unit(v):
    return np.asarray(v) / np.linalg.norm(v)


def basis(axis=Z):
    z = unit(axis)
    x = unit(np.cross(Y if abs(z[1]) < 0.99 else Z, z))
    return np.column_stack((x, np.cross(z, x), z))


def rot(angle, axis=Z):
    x, y, z = unit(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + sin(angle) * k + (1 - cos(angle)) * (k @ k)


@lru_cache(None)
def sphere(n):
    m = mf.Manifold.sphere(1, n).to_mesh()
    return m.vert_properties[:, :3].astype(float), m.tri_verts.astype(int)


@lru_cache(None)
def circle(n):
    angles = np.arange(n) * TAU / n
    return np.column_stack((np.cos(angles), np.sin(angles), np.zeros(n)))


class Mesh:
    def __init__(self):
        self.blocks = defaultdict(list)

    def add(self, color, v, f, normals=None):
        v = np.round(np.asarray(v, dtype=float), 6)
        f = np.asarray(f, dtype=int)
        if normals is None:
            tris = v[f]
            normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
            normals = np.repeat(normals, 3, axis=0)
            v = tris.reshape(-1, 3)
            f = np.arange(len(v)).reshape(-1, 3)
            # Weld only equal corners with the same shading normal.
            a = np.round(normals / np.linalg.norm(normals, axis=1)[:, None], 6)
            unique, index = np.unique(
                np.column_stack((v, a)), axis=0, return_inverse=True
            )
            v, normals = unique[:, :3], unique[:, 3:]
            f = index.reshape(-1, 3)
        normals = normals / np.linalg.norm(normals, axis=1)[:, None]
        self.blocks[color].append((v, f, normals))

    def box(self, c, p, size, r=0):
        x, y, z = np.array(size) / 2
        v = np.array(
            [
                [-x, -y, -z],
                [x, -y, -z],
                [x, y, -z],
                [-x, y, -z],
                [-x, -y, z],
                [x, -y, z],
                [x, y, z],
                [-x, y, z],
            ]
        )
        if isinstance(r, np.ndarray):
            v = v @ r.T
        elif r:
            v = v @ rot(r).T
        self.add(
            c,
            v + p,
            [
                [0, 2, 1],
                [0, 3, 2],
                [4, 5, 6],
                [4, 6, 7],
                [0, 1, 5],
                [0, 5, 4],
                [1, 2, 6],
                [1, 6, 5],
                [2, 3, 7],
                [2, 7, 6],
                [3, 0, 4],
                [3, 4, 7],
            ],
        )

    def ball(self, c, p, r, n=12, angle=None, flat=False):
        v, f = sphere(n)
        xyz, norm = v * r, v / r
        if angle is not None:
            xyz, norm = xyz @ angle.T, norm @ angle.T
        self.add(c, xyz + p, f, None if flat else norm)

    def beam(self, c, a, b, w, d=None):
        a, b = np.array(a), np.array(b)
        self.box(c, (a + b) / 2, (w, d or w, np.linalg.norm(b - a)), basis(b - a))

    def rod(self, c, a, b, r, n=12, top=None):
        a, b = np.array(a), np.array(b)
        length = np.linalg.norm(b - a)
        self.turn(c, a, [(r, 0), (top if top is not None else r, length)], n, b - a)

    def turn(self, c, p, profile, n=24, axis=Z):
        # A radial profile with independent cap normals, closed at both ends.
        B = basis(axis)
        rings = circle(n)
        vs = []
        ns = []
        faces = []
        for j, ((a, z), (b, h)) in enumerate(zip(profile, profile[1:])):
            norm = rings * (h - z) + [0, 0, a - b]
            vs.extend([rings * a + [0, 0, z], rings * b + [0, 0, h]])
            ns.extend([norm, norm])
            for k in range(n):
                u = j * n * 2 + k
                v = j * n * 2 + (k + 1) % n
                faces.extend([[u, v, v + n], [u, v + n, u + n]])
        for q, (radius, h) in enumerate((profile[0], profile[-1])):
            start = len(vs) * n
            vs.append(rings * radius + [0, 0, h])
            ns.append(np.tile([0, 0, 2 * q - 1], (n, 1)))
            for k in range(1, n - 1):
                faces.append([start, start + k + 1 - q, start + k + q])
        self.add(c, np.vstack(vs) @ B.T + p, faces, np.vstack(ns) @ B.T)

    def arc(self, c, p, r, w, d, angle=PI, n=36, axis=(0, -1, 0), start=0):
        # Rectangular section arch or annulus.
        closed = abs(angle - TAU) < 1e-7
        verts = []
        f = []
        for j in range(n + int(not closed)):
            a = start + angle * j / n
            for dr, h in [
                (-w / 2, -d / 2),
                (w / 2, -d / 2),
                (w / 2, d / 2),
                (-w / 2, d / 2),
            ]:
                verts.append([(r + dr) * cos(a), (r + dr) * sin(a), h])
        for j in range(n):
            nxt = (j + 1) * 4 % len(verts)
            for k in range(4):
                a = j * 4 + k
                b = j * 4 + (k + 1) % 4
                e = nxt + k
                g = nxt + (k + 1) % 4
                f.extend([[a, b, g], [a, g, e]])
        if not closed:
            i = n * 4
            f.extend([[0, 2, 1], [0, 3, 2], [i, i + 1, i + 2], [i, i + 2, i + 3]])
        self.add(c, np.array(verts) @ basis(axis).T + p, np.asarray(f)[:, ::-1])

    def profile(self, c, path, y, depth, axis=Y):
        # Convex counter-clockwise x/z section, extruded north.
        n = len(path)
        f = []
        verts = [[x, y + h, z] for h in (-depth / 2, depth / 2) for x, z in path]
        for i in range(1, n - 1):
            f.extend([[0, i, i + 1], [n, n + i + 1, n + i]])
        for i in range(n):
            j = (i + 1) % n
            f.extend([[i, i + n, j + n], [i, j + n, j]])
        if axis is X:
            verts = [(b, -a, z) for a, b, z in verts]
        self.add(c, verts, f)

    def buffers(self):
        data = dict(positions=[], normals=[], indices=[], parts=[])
        slots = list(self.blocks)
        for slot, (color, blocks) in enumerate(self.blocks.items()):
            # Keep coincident seams in distinct solids for WIR manifold checks.
            groups = []
            for v, f, n in blocks:
                coords = set(map(tuple, v))
                for used, items in groups:
                    if used.isdisjoint(coords):
                        break
                else:
                    used = set()
                    items = []
                    groups.append((used, items))
                used.update(coords)
                items.append((v, f, n))
            for _, items in groups:
                first = len(data["indices"])
                for v, f, n in items:
                    data["indices"].extend(
                        (f + len(data["positions"]) // 3).ravel().tolist()
                    )
                    data["positions"].extend(v.ravel().tolist())
                    data["normals"].extend(np.round(n, 7).ravel().tolist())
                data["parts"].append(
                    dict(
                        first=first,
                        count=len(data["indices"]) - first,
                        slot=slot,
                        name=color,
                    )
                )
        return data, slots

    def pack(self, tag, namespace="showcase"):
        data, slots = self.buffers()
        if namespace == "game" or namespace == "compose" and (
            tag.startswith("shape_")
            or tag in ("walls", "roof", "ground", "walkway", "plaza", "bank", "water")
        ):
            from wb.composition.surfaces import project_uv

            data["uv0"] = project_uv(data)
        xyz = np.reshape(data["positions"], (-1, 3))
        asset = Asset(
            data,
            namespace + "." + tag,
            dict(size=np.ptp(xyz, axis=0).round(6).tolist()),
            "1.0",
        )
        return asset, slots


class World:
    def __init__(self, name, size, description):
        self.namespace = "showcase"
        self.objects = []
        self.catalog = {}
        self.assets = {}
        self.specs = {}
        self.ready = {}
        self.size = size
        self.name = name
        self.description = description
        self.count = Counter()
        self.group("world", name, None)
        self.constraints = []

    def group(self, key, name, parent="world"):
        self.objects.append(empty_object(key, name, "group", parent, [0, 0, 0]))
        return key

    def define(self, key, m):
        require(key not in self.catalog, "重复的原型编号")
        self.catalog[key] = m

    def construct(self, ids, check=lambda: None):
        """Realize each prototype once. All its instances belong to one task."""
        assets = {}
        for i in sorted(ids):
            check()
            if i not in self.specs:
                continue
            obj, key, colors = self.specs[i]
            if key not in self.ready:
                m = self.catalog[key]
                self.ready[key] = (m() if callable(m) else m).pack(key, self.namespace)
            a, slots = self.ready[key]
            assets[a.id] = a
            obj.update(
                geometry=dict(type="instance"),
                assetRef=a.id,
                materialSlots=[colors.get(c, c) for c in slots],
            )
        return assets

    def put(self, key, p, parent, yaw=0, scale=1, colors=None, name=None, kind=None):
        require(key in self.catalog, "未注册的原型")
        kind = kind or key
        self.count[kind] += 1
        ident = f"{kind}_{self.count[kind]:04}"
        o = empty_object(ident, name or key, kind, parent, list(p))
        o["transform"] = trs(list(p), yaw)
        o["transform"]["scale"] = (
            list(scale) if isinstance(scale, (list, tuple)) else [scale] * 3
        )
        self.specs[ident] = (o, key, colors or {})
        self.objects.append(o)
        return ident

    def scene(self):
        if not self.assets:
            self.assets.update(self.construct(self.specs))
        require(all(o["assetRef"] for o, _, _ in self.specs.values()), "原型未完整交付")
        colors = sorted({k for o in self.objects for k in o["materialSlots"]})
        settings = dict(
            sizeM=self.size,
            counts=dict(self.count),
            aisleM=[0, 0, 0],
            shell=self.description,
            layoutRef="Showcase-1",
            generator="Showcase-1",
            limits="静态几何，不包含交互、照明、物理模拟",
        )
        data = dict(
            rootId="world",
            objects=self.objects,
            settings=settings,
            constraints=self.constraints,
            relations=[],
            styles=[dict(id="interior", parentId=None)],
            recipes=[],
            materials=[surface(c) for c in colors],
        )
        return Scene(data, self.assets)

    def build(self, folder):
        folder = Path(folder)
        p = Project(folder / "WIR", not (folder / "WIR" / "scene.wir.json").exists())
        require(p.doc["revision"] == 0, "输出已有正式场景，请选择新目录")
        v = self.scene()
        print(
            "Checking",
            len(self.objects),
            "nodes",
            len(self.assets),
            "meshes",
            flush=True,
        )
        p.accept(p.offer(p.base, v), p.base)
        p = Project(folder / "WIR")
        report = GlbExporter().write(p, folder / (folder.name + ".glb"))
        report["path"] = Path(report["path"]).name
        report["nodes"] = len(report["nodes"])
        report.update(
            title=self.name,
            sizeM=self.size,
            version="Showcase-1",
            counts=dict(self.count),
            assets=len(p.value.assets),
            coordinate="WIR-C2 RH east/north/up m rad; GLB RH Y-up m",
            collision="pass",
            triangles=sum(
                len(p.value.assets[o["assetRef"]].mesh["indices"]) // 3
                for o in self.objects
                if o["assetRef"]
            ),
        )
        (folder / "report.json").write_bytes(canonical(report))
        print(report, flush=True)
