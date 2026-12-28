"""Verify the rendered books with Poppler and package only reviewed artifacts."""

import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZIP_DEFLATED, ZipFile

from .models import OUT, SRC, VERSION, matrix, read
from .publish import DOCS, index

# Reference audit: first four student volumes, plus the largest alternate outline.
BASELINES = {
    "req": (31, 23769, 12, 27),
    "analysis": (86, 36757, 71, 53),
    "arch": (56, 51443, 33, 59),
    "detail": (191, 131778, 92, 237),
}


def verify(key):
    _, title, _ = DOCS[key]
    base = "World Builder " + title
    path = OUT / (base + ".pdf")
    layout = json.loads(read(OUT / "audit" / (key + ".json")))
    raw = subprocess.check_output(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"]
    ).decode()
    pages = raw.rstrip().split("\f")
    counts = [len(re.sub(r"\s", "", s)) for s in pages]
    blank = [i + 1 for i, n in enumerate(counts) if n < 55]
    assert not blank, (title, blank)
    assert len(counts) == layout["n"], (title, len(counts), layout["n"])
    assert not layout["bad"] and layout["worst"] > 0.81, (
        title,
        layout["bad"],
        layout["worst"],
    )
    assert VERSION in raw and "WIR-C2" in raw, title
    assert "\ufffd" not in raw and "undefined　/　续" not in raw, title
    reader = read(OUT / (base + ".html"))
    assert reader.count('class="sheet') == len(counts)
    assert all(f'id="{x}"' in reader for x in re.findall('href="#([^"]+)"', reader))
    values = (len(counts), sum(counts), layout["figures"], layout["tables"])
    if key in BASELINES:
        assert all(a >= b for a, b in zip(values, BASELINES[key])), (
            title,
            values,
            BASELINES[key],
        )
    return dict(
        title=title,
        pages=len(counts),
        nonWhitespace=sum(counts),
        figures=values[2],
        tables=values[3],
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        minText=min(counts),
    )


def main():
    assert matrix() == read(SRC / "trace.md")
    index()
    with ThreadPoolExecutor(max_workers=3) as workers:
        rows = list(workers.map(verify, DOCS))
    report = [
        "# World Builder 交付规模与排版核对",
        "",
        f"{VERSION} · WB-Course 1.0 · WIR-C2 · 米、弧度、右手 ENU。此表只核对工作产品的结构与规模，不能据此评定设计质量。",
        "",
        "| 文档 | 页 | 非空白字符 | 插图 | 排版表格 | 参考最低页数 | 参考最低非空白字符 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, row in zip(DOCS, rows):
        print(
            row["title"],
            row["pages"],
            row["nonWhitespace"],
            row["figures"],
            row["tables"],
        )
        p, n, *_ = BASELINES.get(key, ("—", "—"))
        report.append(
            f"| {row['title']} | {row['pages']} | {row['nonWhitespace']:,} | {row['figures']} | {row['tables']} | {p} | {n} |"
        )
    total = sum(r["pages"] for r in rows[:4])
    report += [
        "",
        f"四份规约合计 {total} 页。详细设计中 228 页为由当前实现生成的构件审查页，另有分组索引、算法、对象设计和失败回滚说明。",
        "",
        "参考为所给 World Builder 规约文档 2 的 PDF 以及 PPT 目录下的四份旅途印济文档，逐项取较大规模。非空白字符采用 pdftotext -layout -enc UTF-8，去掉全部空白，包括目录、页眉页脚和可提取的图中文字，不对图片做 OCR。图表按网页中实际排版的 figure 与 table 计，跨页分表分开统计，未计封面图。",
        "",
        "自动核对 PDF 实际页数、每页文本下限、网页目录锚点、页框溢出、版本标识及逐册规模。PDF 校验和见 audit/books.json。",
    ]
    (OUT / "核对记录.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "audit/books.json").write_text(
        json.dumps(dict(version=VERSION, books=rows), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    files = [OUT / "index.html", OUT / "核对记录.md", OUT / "audit/books.json"]
    for key, (_, title, _) in DOCS.items():
        files.extend(
            [OUT / ("World Builder " + title + ext) for ext in (".pdf", ".html")]
        )
    zip_path = OUT.parent / (OUT.name + ".zip")
    temp = zip_path.with_suffix(".zip.tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED, compresslevel=6) as z:
        for path in files:
            z.write(path, (OUT.name + "/" + path.relative_to(OUT).as_posix()))
        for name in (
            "tests.json",
            "https-check.json",
            "course-sources.json",
            "trace.md",
            "openapi.json",
        ):
            z.write(SRC / name, OUT.name + "/evidence/" + name)
    with ZipFile(temp) as z:
        assert z.testzip() is None
    temp.replace(zip_path)
    with zip_path.open("rb") as f:
        checksum = hashlib.file_digest(f, "sha256").hexdigest()
    zip_path.with_suffix(".zip.sha256").write_text(
        checksum + "  " + zip_path.name + "\n", encoding="ascii"
    )
    print(
        total,
        "specification pages /",
        sum(r["pages"] for r in rows),
        "all pages / CRC OK",
    )


if __name__ == "__main__":
    main()
