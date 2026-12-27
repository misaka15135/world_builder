"""Create local Windows and engineering archives from an explicit release manifest."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from wb import VERSION
from wb.application.projects import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "ui",
    "wb",
    "tools",
    "tests",
    "spec",
    "launcher.py",
    "Start.cmd",
    "requirements.txt",
    "requirements-dev.txt",
    "constraints-windows.txt",
    "pyproject.toml",
    "eslint.config.mjs",
    "package.json",
    "package-lock.json",
    "README.md",
    "AGENTS.md",
    "HISTORY.md",
    "ACCEPTANCE.md",
    ".gitignore",
)
EXCLUDE = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".lab",
    ".git",
    "node_modules",
}


def files(folder):
    for path in sorted(folder.rglob("*")) if folder.is_dir() else [folder]:
        if EXCLUDE.intersection(path.parts) or path.suffix in {".pyc", ".pyo", ".lock"}:
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Release input outside workspace: {path}")
        if path.is_file() and not path.name.startswith(".env"):
            yield path


def engineering_files():
    for name in SOURCES:
        path = ROOT / name
        if not path.exists():
            raise FileNotFoundError(name)
        yield from files(path)
    for name in sorted(ROOT.glob("MAS_*.md")):
        yield name
    for _, path in EXAMPLES.values():
        sample = ROOT / "examples" / path
        if not (sample / "scene.wir.json").is_file():
            raise FileNotFoundError(sample)
        yield from files(sample)
    yield from files(ROOT / "examples/evidence/guide")


def archive(directory, paths, target, title):
    with ZipFile(target, "x", compression=ZIP_DEFLATED, compresslevel=3) as output:
        for path in paths:
            output.write(path, title + "/" + path.relative_to(directory).as_posix())
    with ZipFile(target) as source:
        broken = source.testzip()
        if broken:
            raise ValueError(f"CRC verification failed: {broken}")
    with target.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    with target.with_suffix(".zip.sha256").open("x", encoding="ascii") as sidecar:
        sidecar.write(f"{digest}  {target.name}\n")
    print(target.name, target.stat().st_size, digest, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve(strict=True)
    if folder.parent != ROOT / "dist" or not folder.name.startswith(
        "WorldBuilder-" + VERSION
    ):
        raise ValueError("Use a current build under dist")
    smoke = (folder / "smoke.log").read_text("utf-8")
    if not (folder / (folder.name + ".exe")).is_file() or not all(
        check in smoke
        for check in ("GEOS OK", "Windows credentials OK", "FixtureStock-1 OK")
    ):
        raise ValueError("Missing executable or successful native test")
    for file in files(ROOT / "spec"):
        if file.read_bytes() != (folder / file.relative_to(ROOT)).read_bytes():
            raise ValueError(f"Stale packaged document: {file.name}")
    application = folder.with_name(folder.name + "-win64.zip")
    engineering = folder.with_name(folder.name + "-engineering.zip")
    for path in (application, engineering):
        if path.exists() or path.with_suffix(".zip.sha256").exists():
            raise FileExistsError(path)
    inputs = list(engineering_files())
    archive(folder, files(folder), application, folder.name)
    archive(ROOT, inputs, engineering, folder.name + "-engineering")


if __name__ == "__main__":
    main()
