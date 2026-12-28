"""C2.121 | Produce editable specifications, rendered models and PDFs on Windows."""

import argparse
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from wb import VERSION

from .check import ROOT, SRC, manuscripts, require
from .graph import render
from .word import LAB, TARGET, TITLES

MODELS = SRC / "models"
UML = LAB / "uml"
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def build():
    templates = os.environ.get("WB_TEMPLATES")
    jar = os.environ.get("PLANTUML_JAR")
    if not templates or not jar:
        raise SystemExit(
            "请设置 WB_TEMPLATES 和 PLANTUML_JAR，见 spec/edition/README.md"
        )
    run(sys.executable, "-X", "utf8", "tools/edition/word.py", "--templates", templates)
    UML.mkdir(exist_ok=True, parents=True)
    java = [
        "java",
        "-Djava.awt.headless=true",
        "-jar",
        str(Path(jar).resolve()),
        "-charset",
        "UTF-8",
        "-nthreads",
        "4",
        "-failfast2",
        "-o",
        str(UML),
    ]
    diagrams = sorted(MODELS.glob("*.puml"))
    dot = MODELS / "software.puml"
    run(*java, "-tpng", *[f for f in diagrams if f != dot])
    run(*java, "-tsvg", dot)
    render(UML / "software.svg")
    doc_python = os.environ.get("WB_DOC_PYTHON") or sys.executable
    run(doc_python, "-X", "utf8", "tools/edition/book.py")
    run(sys.executable, "-X", "utf8", "tools/edition/word.py")


def verify():
    docs = manuscripts()
    for key, label in TITLES.items():
        name = TARGET / ("World Builder " + label)
        with ZipFile(name.with_suffix(".docx")) as doc:
            require(doc.testzip() is None, f"{label} Word 文件损坏")
            root = ET.fromstring(doc.read("word/document.xml"))
            body = "".join(root.itertext())
            require(
                "WBTocHere" not in body and "[[" not in body and "*****" not in body,
                f"{label} 仍有未替换的占位",
            )
            require(VERSION in body and "修订历史" in body, f"{label} 修订栏不完整")
            images = root.findall(".//a:blip", NS)
            require(len(images) == docs[key].count("[["), f"{label} 图数不符")
            fields = [x.text or "" for x in root.findall(".//w:instrText", NS)]
            require(
                any("TOC " in s for s in fields) == (key in ("analysis", "arch")),
                f"{label} 目录域不符",
            )
            rels = ET.fromstring(doc.read("word/_rels/document.xml.rels"))
            for rel in rels:
                if rel.get("Type", "").endswith("/image"):
                    require(
                        "word/" + rel.get("Target") in doc.namelist(),
                        f"{label} 图片缺失",
                    )
        pdf = name.with_suffix(".pdf").read_bytes()
        require(
            pdf.startswith(b"%PDF") and b"%%EOF" in pdf[-1024:], f"{label} PDF 不完整"
        )
        pages = (
            subprocess.check_output(
                ["pdfinfo", str(name.with_suffix(".pdf"))],
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if shutil.which("pdfinfo")
            else ""
        )
        count = next(
            (
                line.split()[-1]
                for line in pages.splitlines()
                if line.startswith("Pages:")
            ),
            "",
        )
        print(label, f"{count} 页" if count else "PDF", f"{len(images)} 幅图")


def collect():
    for model in MODELS.iterdir():
        if model.suffix not in {".puml", ".iuml"}:
            continue
        target = TARGET / "模型源文件"
        target.mkdir(exist_ok=True)
        shutil.copyfile(model, target / model.name)
        if model.suffix == ".puml":
            diagram = UML / (model.stem + ".png")
            require(diagram.read_bytes().startswith(b"\x89PNG"), f"图像无效 {diagram}")
            folder = TARGET / "建模图"
            folder.mkdir(exist_ok=True)
            shutil.copyfile(diagram, folder / diagram.name)
    shutil.copyfile(UML / "software.svg", TARGET / "建模图" / "software.svg")
    for name in ("plan.md",):
        shutil.copyfile(SRC / name, TARGET / "迭代计划与跟踪表.md")
    for name, src in (
        ("工作室接口.json", "spec/studio/openapi.json"),
        ("桌面接口.json", "spec/openapi.json"),
    ):
        shutil.copyfile(ROOT / src, TARGET / name)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--verify-only", action="store_true")
    options = args.parse_args()
    run(sys.executable, "-X", "utf8", "-m", "tools.edition.check", "--check")
    if not options.verify_only:
        build()
    verify()
    if not options.verify_only:
        collect()


if __name__ == "__main__":
    main()
