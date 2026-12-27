import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import orjson

from .common import (
    AXES,
    UNITS,
    Invalid,
    canonical,
    decode,
    digest,
    fields,
    number,
    require,
    vector,
)

DEFAULT_RING = dict(ring_radius_m=0.3, tube_radius_m=0.04, drop_m=1.8, rib_count=6)
RANGES = dict(
    ring_radius_m=[0.12, 1.5],
    tube_radius_m=[0.01, 0.09],
    drop_m=[0.25, 10],
    rib_count=[3, 24],
)
PALETTE = {
    "brass": ([0.88, 0.52, 0.15], 0.78, 0.24),
    "bronze": ([0.27, 0.132, 0.048], 0.65, 0.32),
    "oak": ([0.56, 0.30, 0.14], 0, 0.57),
    "walnut": ([0.23, 0.095, 0.047], 0, 0.48),
    "linen": ([0.84, 0.81, 0.72], 0, 0.8),
    "stone": ([0.48, 0.53, 0.56], 0, 0.72),
    "teal": ([0.035, 0.24, 0.23], 0.08, 0.45),
    "ink": ([0.032, 0.048, 0.06], 0.2, 0.39),
    "clay": ([0.72, 0.20, 0.084], 0, 0.48),
    "sage": ([0.25, 0.44, 0.33], 0, 0.55),
    "blue": ([0.07, 0.2, 0.4], 0.1, 0.4),
    "white": ([0.95, 0.96, 0.96], 0, 0.58),
}


def material(name):
    rgb, metal, rough = PALETTE[name]
    return dict(id=name, baseColor=[*rgb, 1], metallic=metal, roughness=rough)


def check_input(tool, p):
    if tool == "hanging_ring":
        fields(p, "ring_radius_m tube_radius_m drop_m rib_count")
        for k, limits in RANGES.items():
            require(number(p[k], *limits), f"{k} 超出 {limits}")
        require(type(p["rib_count"]) is int, "肋数必须是整数")
    elif tool in ("box", "cylinder", "shelf", "desk", "chair"):
        fields(p, "size")
        require(
            vector(p["size"], 3, 0.02 if tool in ("box", "cylinder") else 0.3, 120),
            "构件尺寸越界",
        )
        if tool == "shelf":
            require(p["size"][0] * p["size"][2] <= 55, "单个书架细节超限，建议分段")
    else:
        require(tool == "cube" and p == {}, "未登记工具")


def basic(tool, p):
    check_input(tool, p)
    w, d, h = p["size"]
    mesh = dict(positions=[], indices=[], normals=[], parts=[])

    def block(name, x, y, z, a, b, c, slot=0):
        first = len(mesh["indices"])
        for i in range(3):
            for sign in [-1, 1]:
                j, k = (i + 1) % 3, (i + 2) % 3
                normal = [0] * 3
                normal[i] = sign
                start = len(mesh["positions"]) // 3
                for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                    q = normal.copy()
                    q[j], q[k] = u * sign, v
                    mesh["positions"].extend(
                        [
                            round(t + s * l * 0.5, 9)
                            for t, s, l in zip([x, y, z], q, [a, b, c])
                        ]
                    )
                    mesh["normals"].extend(normal)
                mesh["indices"].extend(start + v for v in (0, 1, 2, 0, 2, 3))
        mesh["parts"].append(dict(name=name, slot=slot, first=first, count=36))

    if tool == "cylinder":
        # Elliptical cylinder, origin at base centre. Split normals at the cap seams.
        segments = 64
        for z in (0, h):
            for cap in (False, True):
                for j in range(segments):
                    angle = math.tau * j / segments
                    x, y = math.cos(angle), math.sin(angle)
                    mesh["positions"].extend([x * w / 2, y * d / 2, z])
                    length = math.hypot(x / w, y / d)
                    mesh["normals"].extend(
                        [0, 0, 1 if z else -1]
                        if cap
                        else [x / w / length, y / d / length, 0]
                    )
        for j in range(segments):
            k = (j + 1) % segments
            top = 2 * segments
            mesh["indices"].extend([j, k, top + k, j, top + k, top + j])
            if 0 < j < segments - 1:
                mesh["indices"].extend(
                    [
                        segments,
                        segments + k,
                        segments + j,
                        3 * segments,
                        3 * segments + j,
                        3 * segments + k,
                    ]
                )
        mesh["parts"].append(
            dict(first=0, count=len(mesh["indices"]), slot=0, name="body")
        )
    elif tool == "shelf":
        for s in [-1, 1]:
            block("side", s * (w - 0.04) / 2, 0, h / 2, 0.04, d, h)
        block("back", 0, d / 2 - 0.01, h / 2, w - 0.08, 0.02, h, 1)
        levels = max(1, round(h / 0.4))
        for i in range(levels + 1):
            z = 0.02 + (h - 0.04) * i / levels
            block("shelf", 0, -0.01, z, w - 0.08, d - 0.02, 0.04)
            if i == levels:
                break
            for j in range(int((w - 0.15) / 0.078)):
                if (j + i * 4) % 13 >= 9:
                    continue
                height = (h - 0.04) / levels * (0.45 + 0.05 * ((i * 9 + j * 7) % 6))
                height = min(height, (h - 0.04) / levels - 0.05)
                block(
                    "book",
                    -w * 0.5 + 0.1 + 0.078 * j,
                    -0.03,
                    z + 0.02 + height * 0.5,
                    0.068,
                    d * 0.65,
                    height,
                    2 + (i + j * 7) % 4,
                )
    elif tool in ("desk", "chair"):
        top = h if tool == "desk" else h * 0.51
        block("top", 0, 0, top - 0.032, w, d, 0.064)
        for s in [-1, 1]:
            for t in [-1, 1]:
                block(
                    "leg",
                    s * (w / 2 - 0.06),
                    t * (d / 2 - 0.06),
                    (top - 0.064) / 2,
                    0.055,
                    0.055,
                    top - 0.064,
                    1,
                )
        if tool == "chair":
            block("back", 0, d * 0.5 - 0.03, (top + h) / 2, w, 0.06, h - top)
    else:
        block("body", 0, 0, h / 2, w, d, h)
    return mesh


def _numbers(values):
    """Keep the scalar contract, including rejection of booleans and non-finite values."""
    require(
        type(values) is list and set(map(type, values)) <= {int, float}, "非法网格数值"
    )
    try:
        result = np.asarray(values, dtype=np.float64)
    except OverflowError as exc:
        raise Invalid("非法网格数值") from exc
    require(
        result.size and result.min() >= -1e6 and result.max() <= 1e6, "非法网格数值"
    )
    return result


def validate_mesh(m, slots):
    pos, idx, norm = m["positions"], m["indices"], m["normals"]
    require(
        len(pos) > 0
        and len(pos) % 3 == len(idx) % 3 == 0
        and len(idx) > 0
        and len(pos) == len(norm),
        "顶点或法线缺失",
    )
    require(
        set(map(type, idx)) == {int} and min(idx) >= 0 and max(idx) < len(pos) // 3,
        "索引越界",
    )
    xyz = _numbers(pos).reshape(-1, 3)
    normals = _numbers(norm).reshape(-1, 3)
    if "uv0" in m:
        require(len(m["uv0"]) == len(pos) // 3 * 2, "纹理坐标错误")
        _numbers(m["uv0"])
    require(
        np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-5),
        "法线非单位",
    )
    a, b, c = xyz[np.reshape(idx, (-1, 3))].transpose(1, 0, 2)
    require(
        (np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-13).all(), "零面积三角面"
    )
    end = 0
    for part in m["parts"]:
        count, slot = part["count"], part["slot"]
        require(
            type(count) is int
            and count > 0
            and count % 3 == 0
            and part["first"] == end
            and type(slot) is int
            and 0 <= slot < slots,
            "网格分区或材质槽错误",
        )
        end += count
    require(end == len(idx), "网格分区不完整")
    if "components" in m:
        from .components import validate

        validate(m["components"], end)
    return xyz


def mesh_bytes(mesh):
    """Mesh-1 JCS bytes. Batch the long, flat numeric buffers only.

    Use shortest round-trip decimals for finite numeric buffers.
    Delegate exponent spelling and exceptional values to the reference code.
    Metadata, including component names, is always encoded by rfc8785.
    """
    if not isinstance(mesh, dict) or not all(type(k) is str for k in mesh):
        return canonical(mesh)

    def encode(key, values):
        if (
            key not in ("positions", "indices", "normals", "uv0")
            or type(values) is not list
            or len(values) < 1024
        ):
            return canonical(values)
        types = set(map(type, values))
        if not types <= {float, int} or not (
            -(2**53) < min(values) and max(values) < 2**53
        ):
            return canonical(values)
        raw = orjson.dumps(values)
        if types == {int}:
            return raw
        if b"null" in raw:
            raise ValueError("Non-finite mesh coordinate")
        if b"e" in raw:
            raw = re.sub(
                rb"(?<=[,\[])-?\d(?:\.\d+)?e[+-]?\d+",
                lambda match: canonical(float(match[0])),
                raw,
            )
        for end in (b",", b"]"):
            raw = raw.replace(b"-0.0" + end, b"0" + end).replace(b".0" + end, end)
        return raw

    return (
        b"{"
        + b",".join(
            canonical(k) + b":" + encode(k, mesh[k])
            for k in sorted(mesh, key=lambda key: key.encode("utf-16be"))
        )
        + b"}"
    )


@dataclass
class Asset:
    mesh: dict
    tool: str
    parameters: dict
    version: str = "1.0"

    def __post_init__(self):
        self.data = mesh_bytes(self.mesh)
        self.id = digest(self.data)

    @classmethod
    def _reopen(cls, key, data, verified, tool, parameters, version="1.0"):
        """Parse fresh Mesh-1 data after verifying its content digest.

        On first read, require exact JCS bytes. This rejects duplicate fields,
        non-finite numbers, BOMs and noncanonical forms without a Python
        callback per coordinate. A previously checked payload is still parsed
        afresh to isolate mutable geometry between readers.
        """
        try:
            mesh = orjson.loads(data)
            require(
                isinstance(mesh, dict) and "externalRef" not in mesh,
                "外部网格不可作为自产配方重开",
            )
            if not verified:
                require(
                    mesh_bytes(mesh) == data, "资源缺失或损坏 assets/" + key + ".json"
                )
        except Invalid:
            raise
        except (ValueError, OverflowError) as exc:
            raise Invalid("非法 Mesh-1 数据 " + key) from exc
        asset = cls.__new__(cls)
        asset.id = key
        asset.data = data
        asset.mesh = mesh
        asset.tool, asset.parameters, asset.version = tool, parameters, version
        return asset

    def record(self):
        return dict(
            id=self.id,
            path="assets/" + self.id + ".json",
            mediaType="application/vnd.wb.mesh+json",
            version="Mesh-1",
            bytes=len(self.data),
            units=UNITS,
            axes=AXES,
            conversion="identity",
            source=dict(
                tool=self.tool, parameters=self.parameters, version=self.version
            ),
            license="project-generated",
        )


def measurements(mesh, tool, p):
    xyz = validate_mesh(mesh, 2 if tool == "hanging_ring" else 1)
    size = np.ptp(xyz, axis=0)
    if tool == "cube":
        require(np.allclose(size, 1, rtol=0, atol=1e-5), "标尺异常")
    else:
        r, t = p["ring_radius_m"], p["tube_radius_m"]
        z = p["drop_m"]
        names = [a["name"] for a in mesh["parts"]]
        require(
            sorted(names)
            == sorted(
                ["ring", "cap", "hub"]
                + ["rib" + str(i) for i in range(p["rib_count"])]
                + ["cable" + str(i) for i in range(3)]
            ),
            "构件数量不符",
        )
        require(
            np.allclose(size, [2 * (r + t)] * 2 + [z], atol=2e-6)
            and abs(xyz[:, 2].max()) < 2e-6,
            "灯具包络或挂点异常",
        )
        for part in mesh["parts"]:
            label = part["name"]
            require(
                part["slot"] == int(label.startswith(("rib", "cable"))),
                "材质分区与配方不符",
            )
            if label == "ring":
                v = xyz[mesh["indices"][part["first"] : part["first"] + part["count"]]]
                require(
                    np.allclose(
                        np.hypot(np.linalg.norm(v[:, :2], axis=1) - r, v[:, 2] + z - t),
                        t,
                        atol=2e-6,
                    ),
                    "环截面异常",
                )
    return dict(
        sizeM=size.round(6).tolist(),
        parts=len(mesh["parts"]),
        triangles=len(mesh["indices"]) // 3,
    )


def detect():
    paths = [
        shutil.which("blender"),
        "D:/WB-Lab/tools/blender-4.5.18-windows-x64/blender.exe",
        "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe",
    ]
    return next((p for p in paths if p and Path(p).is_file()), "")


class BlenderBuilder:
    def __init__(self, path):
        self.path = path

    def build(self, tool, p, active=lambda: True):
        check_input(tool, p)
        require(tool in ("cube", "hanging_ring"), "Blender 工具未登记")
        result = self._invoke(dict(tool=tool, parameters=p), active)
        info = measurements(result["mesh"], tool, p)
        return Asset(result["mesh"], tool, p), dict(
            blender=result["version"], toolVersion="1.0", **info
        )

    def architecture(self, construction, active):
        return self._invoke(
            dict(tool="architecture", cells=construction.cells, rays=construction.rays),
            active,
        )

    def _invoke(self, job, active):
        exe = Path(self.path).resolve()
        require(
            exe.is_file() and exe.name.lower() in ("blender.exe", "blender"),
            "请配置 Blender",
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "job.json").write_bytes(canonical(job))
            args = [
                str(exe),
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).with_name("blender_job.py").resolve()),
            ]
            require(active(), "任务取消")
            env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {
                    "SYSTEMROOT",
                    "PATH",
                    "APPDATA",
                    "LOCALAPPDATA",
                    "TEMP",
                    "TMP",
                    "USERPROFILE",
                    "WINDIR",
                    "PROGRAMFILES",
                }
            }
            start = time.monotonic()
            with subprocess.Popen(
                args,
                cwd=folder,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as proc:
                while proc.poll() is None:
                    if not active() or time.monotonic() - start > 90:
                        proc.kill()
                        proc.wait()
                        raise ValueError("建模中止或超时")
                    time.sleep(0.08)
            out = path / "result.json"
            require(
                active()
                and proc.returncode == 0
                and out.exists()
                and out.stat().st_size < 48000000,
                "Blender 未生成有效结果",
            )
            result = decode(out.read_bytes())
            return result
