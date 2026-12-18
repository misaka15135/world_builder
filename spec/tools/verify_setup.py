"""World Builder 1.0 environment check using the archived 0.1.0 prototype.

Uses a fresh directory, synthetic model replies and no API credentials.
A successful run checks file production, not loading in a target application.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "previous/03-prototype/source-0.1.0.zip"
ARCHIVE_SHA256 = "e87336c88bc38cc271c88e30f7df8bb9b91ee5c59bcbaf04f8df725a68bf1be4"
BASE = "ac06cf906440def92b06e395d3f01923d2e36160"
FIXTURES = (
    "artifacts/benchmark-city-v1/city-first.worldpkg",
    "artifacts/benchmark-city-v2/city-first.worldpkg",
    "artifacts/scene-arcane-open-space-current/wir.json",
)
QUICK = (
    "tests/test_wir_contract.py", "tests/test_agent_pipeline.py",
    "tests/test_unity_sample.py", "tests/test_minecraft_sample.py",
)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="new, non-existing output directory")
    cli.add_argument("--full", action="store_true", help="read three Git blobs and run all tests")
    args = cli.parse_args()
    work = args.directory.resolve()
    if work.exists():
        cli.error(f"Refusing to overwrite {work}. Choose a new directory.")
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        cli.error("Unexpected archive content. Check the source-0.1.0.zip version.")
    print(f"Python {sys.version.split()[0]}, {sys.platform}, SQLite {sqlite3.sqlite_version}", flush=True)
    fixtures = {}
    if args.full:
        for name in FIXTURES:
            fixtures[name] = subprocess.check_output(
                ["git", "cat-file", "blob", f"{BASE}:{name}"], cwd=ROOT,
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
            )
    work.mkdir(parents=True, exist_ok=False)
    project = work / "prototype"
    with ZipFile(ARCHIVE) as source:
        source.extractall(project)
    for name, data in fixtures.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    env = {**os.environ, "PYTHONPATH": str(project / "src"), "PYTHONUTF8": "1",
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    for key in ("WORLD_BUILDER_API_KEY", "DEEPSEEK_API_KEY", "PYTEST_ADDOPTS"):
        env.pop(key, None)

    def run(*command: str | Path) -> None:
        subprocess.run([sys.executable, *command], cwd=project, env=env, check=True)

    run("-m", "pytest", "-q", *(() if args.full else QUICK))
    fixture = project / "examples/agent_scene.responses.json"
    prompt = json.loads(fixture.read_text(encoding="utf-8"))["prompt"]
    output = work / "scene"
    run("tools/generate_agent_world.py", "--fixtures", fixture, "--prompt", prompt,
        "--region-m", "32", "--unity", "--minecraft", "--output", output)
    result = json.loads((output / "result.json").read_text(encoding="utf-8"))
    files = ["scene.worldpkg", "unity/scene.glb", "minecraft/agent_0_-1.schem"]
    if (result.get("mode") != "synthetic_fixture" or result.get("network_calls") != 0
            or result.get("source_geometry_validation") != "pass"
            or not all((output / name).stat().st_size for name in files)):
        raise SystemExit("Unexpected offline export. Inspect scene/result.json.")
    run("tools/run_desktop.py", "--self-test", "--data-dir", work / "desktop-test")
    report = json.loads((work / "desktop-test/self-test.json").read_text(encoding="utf-8"))
    if report.get("status") != "pass":
        raise SystemExit("Desktop service self-test failed.")
    print(f"PASS: prototype tests, offline exports and service replay. Output: {work}")
    print("Not tested: GUI, Windows packaging, API, Blender, Unity, Minecraft.")


if __name__ == "__main__":
    main()
