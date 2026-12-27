"""LightingTrial-1. Isolated building ENU metres, horizontal FOV degrees."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np

from .common import canonical, decode, require
from .parametric.kit import surface
from .projection import raster

WIDTH = 420


def conditions(camera):
    return dict(
        engine="Cycles CPU",
        samples=12,
        bounces=4,
        widthPx=WIDTH,
        viewTransform="AgX",
        sunVector=[-0.42, -0.55, 0.72],
        sunStrength=3.5,
        skyLinear=[0.61, 0.78, 1],
        skyStrength=0.82,
        views=[dict(name="probe", only="building", exposureEV=1.5, **camera)],
    )


def render(builder, pair, camera, run):
    """Use the read-only diagnostic renderer. No scene lights or camera edits."""
    exe = Path(builder.path).resolve()
    script = Path(__file__).resolve().parents[1] / "tools" / "lit_job.py"
    pixels = Path(__file__).with_name("lighting_pixels.py").resolve()
    require(
        exe.is_file()
        and exe.name.lower() in ("blender", "blender.exe")
        and script.is_file()
        and pixels.is_file(),
        "缺少 Blender 或诊断脚本",
    )
    asset, slots = pair
    mesh = asset.mesh
    settings = conditions(camera)
    job = dict(
        settings=settings,
        materials=[surface(k) for k in slots],
        objects=[
            dict(
                id="building",
                xyz=np.reshape(mesh["positions"], (-1, 3)).tolist(),
                faces=np.reshape(mesh["indices"], (-1, 3)).tolist(),
                parts=[
                    [p["first"] // 3, p["count"] // 3, slots[p["slot"]]]
                    for p in mesh["parts"]
                ],
            )
        ],
    )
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
    with TemporaryDirectory() as folder:
        home = Path(folder)
        (home / "job.json").write_bytes(canonical(job))
        run.check()
        start = monotonic()
        with subprocess.Popen(
            [
                str(exe),
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--threads",
                "4",
                "--python-exit-code",
                "1",
                "--python",
                str(script),
                "--python",
                str(pixels),
            ],
            cwd=folder,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            while proc.poll() is None:
                if run.stopped.wait(0.1) or monotonic() - start > 90:
                    proc.kill()
                    proc.wait()
                    run.check()
                    raise TimeoutError("光材诊断超时")
        require(proc.returncode == 0, "光材诊断失败")
        actual = decode((home / "views.json").read_bytes())
        require(actual == dict(settings, blender=actual["blender"]), "诊断条件已变")
        rgb = np.frombuffer((home / "probe.rgb").read_bytes(), np.uint8)
        return (
            actual,
            (home / "probe.png").read_bytes(),
            rgb.reshape(round(WIDTH * 0.6), WIDTH, 3),
        )


def opening(tri, spans, path, camera, width):
    """Project the gap between the actual lower and upper wall spans of a plain bay."""
    bounds = []
    for suffix in ("/wall1", "/wall2"):
        span = spans.get(path + suffix)
        if not span:
            return None
        start, count = span
        xyz = tri[start // 3 : (start + count) // 3].reshape(-1, 3)
        bounds.append((xyz.min(axis=0), xyz.max(axis=0)))
    (lo, hi), (top, end) = bounds
    if hi[2] >= top[2] or not np.allclose([lo[:2], hi[:2]], [top[:2], end[:2]]):
        return None
    axis = 0 if "/north/" in path or "/south/" in path else 1
    corners = np.tile((lo + hi) / 2, (4, 1))
    corners[:, axis] = [lo[axis], hi[axis], hi[axis], lo[axis]]
    corners[:, 2] = [hi[2], hi[2], top[2], top[2]]
    faces = corners[[[0, 1, 2], [0, 2, 3], [2, 1, 0], [3, 2, 0]]]
    _, hit = raster(
        [(path, faces, np.zeros((4, 3), np.uint8))],
        camera["eyeM"],
        camera["aimM"],
        width,
        camera["hfovDeg"],
    )
    return hit > 0


def masks(mesh, paths, camera, width=WIDTH, *, watch=()):
    """Attribute pixels to leaf spans, retaining every other face as an occluder."""
    spans = mesh["components"]["spans"]
    tri = np.reshape(mesh["positions"], (-1, 3))[np.reshape(mesh["indices"], (-1, 3))]
    others = np.ones(len(tri), dtype=bool)
    pieces = []
    keys = list(paths) + [k for k in spans if k.rpartition("/")[0] in watch]
    for key in keys:
        start, count = spans[key]
        subset = slice(start // 3, (start + count) // 3)
        others[subset] = False
        pieces.append((key, tri[subset], np.zeros((count // 3, 3), np.uint8)))
    pieces.append((None, tri[others], np.zeros((others.sum(), 3), np.uint8)))
    _, ids = raster(pieces, camera["eyeM"], camera["aimM"], width, camera["hfovDeg"])
    # Exclude silhouette pixels. Raster sampling and Cycles antialiasing differ.
    core = np.lib.stride_tricks.sliding_window_view(ids, (3, 3))
    inside = np.pad(core.min(axis=(2, 3)) == core.max(axis=(2, 3)), 1)
    regions = {
        k: ((ids == i) & inside, surround(ids == i)) for i, k in enumerate(paths, 1)
    }
    for group in watch:
        members = [i for i, k in enumerate(keys, 1) if k.rpartition("/")[0] == group]
        raw = np.isin(ids, members)
        regions[group] = region(raw)
        if group.startswith("structure/facade/"):
            gap = opening(tri, spans, group, camera, width)
            if gap is not None:
                regions[group + "#opening"] = region(gap & (ids == 0))
    return regions


def upper_face(mesh, path, camera, core):
    """Visible horizontal cap at the selected leaf's highest Z, in local metres."""
    span = mesh.get("components", {}).get("spans", {}).get(path)
    if not span or not core.any():
        return None
    tri = np.reshape(mesh["positions"], (-1, 3))[np.reshape(mesh["indices"], (-1, 3))]
    start, count = span
    section = slice(start // 3, (start + count) // 3)
    leaf = tri[section]
    z = float(leaf[:, :, 2].max())
    if camera["eyeM"][2] <= z:
        return None
    cap = np.zeros(len(tri), dtype=bool)
    cap[section] = (leaf[:, :, 2] == z).all(axis=1)
    if not cap.any():
        return None
    # Keep every other triangle as an occluder, including the leaf's bevel and sides.
    pieces = [
        (label, tri[area], np.zeros((int(area.sum()), 3), np.uint8))
        for label, area in (("cap", cap), ("other", ~cap))
    ]
    _, ids = raster(
        pieces, camera["eyeM"], camera["aimM"], core.shape[1], camera["hfovDeg"]
    )
    return z, region(ids == 1)[0] & core


def region(raw):
    core = np.lib.stride_tricks.sliding_window_view(raw, (3, 3)).all(axis=(2, 3))
    return np.pad(core, 1), surround(raw)


def surround(mask):
    """Exterior band at Chebyshev distance 2..4 px. Never wrap around the frame."""

    def expand(radius):
        a = mask
        for axis in (0, 1):
            window = np.lib.stride_tricks.sliding_window_view(
                np.pad(a, [(radius, radius) if i == axis else (0, 0) for i in (0, 1)]),
                2 * radius + 1,
                axis=axis,
            )
            a = window.any(axis=-1)
        return a

    return expand(4) & ~expand(1)


def luma(rgb):
    return rgb @ [0.2126, 0.7152, 0.0722]


def measure(rgb, regions):
    """Display luma in code values, neither physical illuminance nor linear RGB."""
    y = luma(rgb)
    result = {}
    for path, (mask, ring) in regions.items():
        values = y[mask]
        row = result[path] = dict(px=int(values.size))
        if values.size >= 12:
            row.update(
                y10_50_90=np.round(np.percentile(values, [10, 50, 90]), 2).tolist(),
                darkPx=int((values <= 24).sum()),
                brightPx=int((values >= 231).sum()),
                medianRGB=np.median(rgb[mask], axis=0).tolist(),
            )
            background = y[ring]
            row["surroundPx"] = int(background.size)
            if background.size >= 12:
                row["surroundY50"] = round(float(np.median(background)), 2)
                row["surroundGap"] = round(row["y10_50_90"][1] - row["surroundY50"], 2)
    return result


def delta(before, after, region):
    """Exposure and geometry must be frozen before computing paired residuals."""
    diff = luma(after) - luma(before)

    def stats(values):
        absolute = np.abs(values)
        return dict(
            px=int(values.size),
            meanDelta=round(float(values.mean()), 3),
            meanAbs=round(float(absolute.mean()), 3),
            over5Px=int((absolute > 5).sum()),
        )

    focus, ring = region
    result = dict(frame=stats(diff), focus=stats(diff[focus]))
    if ring.sum() >= 12:
        result["surround"] = stats(diff[ring])
    return result
