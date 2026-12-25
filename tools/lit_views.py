"""LightViews-1. Re-light street, lot, valley or arrival perspective cameras.

Diagnostic only. WIR-C2 world ENU metres, camera angles in degrees.
"""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from wb.common import canonical, require
from wb.geometry import detect
from wb.project import ProjectFile
from wb.scene import points, world


def prepare(doc, scene, manifest, names):
    require(doc["contentHash"] == manifest["sourceHash"], "相机记录与源 WIR 版本不符")
    require(
        manifest["tool"]
        in ("StreetViews-1", "LotViews-1", "ValleyViews-1", "ArrivalViews-1"),
        "选择街道、逐户、山谷或门厅透视相机",
    )
    data = scene.data
    mats = data["materials"]
    require(
        not any(m.get("baseColorTextureId") for m in mats), "当前光照对照仅支持纯色材质"
    )
    matrices = world(data)
    views = []
    for name in names:
        require(
            re.fullmatch(r"[A-Za-z0-9_-]{1,150}", name) and name in manifest["views"],
            "无效机位",
        )
        v = manifest["views"][name]
        require(v.get("hfovDeg") and 1 < v["hfovDeg"] < 170, "仅支持透视相机")
        target = None
        if v.get("isolated"):
            target = (
                manifest["target"]
                if manifest["tool"] == "ArrivalViews-1"
                else name.rsplit("-", 1)[0]
            )
            require(target in matrices, "无法匹配室内目标")
        views.append(
            dict(
                name=name,
                eyeM=v["eyeM"],
                aimM=v["aimM"],
                hfovDeg=v["hfovDeg"],
                only=target,
                exposureEV=1.5 if target else 0,
            )
        )
    settings = dict(
        tool="LightViews-1",
        sourceHash=doc["contentHash"],
        sourceTool=manifest["tool"],
        units=doc["units"],
        axes=doc["axes"],
        views=views,
        widthPx=720 if manifest["tool"] == "StreetViews-1" else 840,
        engine="Cycles CPU",
        samples=12,
        bounces=4,
        viewTransform="AgX",
        sunVector=[-0.42, -0.55, 0.72],
        sunStrength=3.5,
        skyLinear=[0.61, 0.78, 1.0],
        skyStrength=0.82,
    )
    entries = []
    for o in data["objects"]:
        if not o["assetRef"] or all(v["only"] and v["only"] != o["id"] for v in views):
            continue
        m = scene.assets[o["assetRef"]].mesh
        xyz = points(matrices[o["id"]], np.asarray(m["positions"]).reshape(-1, 3))
        overrides = o["geometry"].get("partColors", {})
        parts = [
            [
                p["first"] // 3,
                p["count"] // 3,
                overrides.get(str(p["first"]), o["materialSlots"][p["slot"]]),
            ]
            for p in m["parts"]
        ]
        entries.append(
            dict(
                id=o["id"],
                xyz=xyz.tolist(),
                faces=np.asarray(m["indices"]).reshape(-1, 3).tolist(),
                parts=parts,
            )
        )
    require(entries and views, "需要有效场景和相机")
    return dict(settings=settings, materials=mats, objects=entries)


def capture(source, manifest, destination, names):
    doc, scene = ProjectFile(source).read()
    job = prepare(doc, scene, json.loads(manifest.read_text(encoding="utf8")), names)
    exe = detect()
    require(exe and not destination.exists(), "需要可用的 Blender 和新输出目录")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "job.json").write_bytes(canonical(job))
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
        subprocess.run(
            [
                exe,
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "--threads",
                "4",
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).with_name("lit_job.py").resolve()),
            ],
            cwd=work,
            env=env,
            timeout=300,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        destination.mkdir(parents=True)
        for v in job["settings"]["views"]:
            filename = v["name"] + ".png"
            (destination / filename).write_bytes((work / filename).read_bytes())
        (destination / "views.json").write_bytes((work / "views.json").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("names", nargs="+")
    capture(**vars(parser.parse_args()))
