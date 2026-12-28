"""Build portable, searchable engineering volumes and a linked offline reader."""

import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

from .graphics import chapters, cover_art, e, goals, lane, table
from .models import OUT, VERSION, cases, read

HERE = Path(__file__).parent
DOCS = {
    "req": (
        "01",
        "需求规约",
        "面向场景作者与工作室管理者的 20 项创作与交接用例、16 项质量要求和可复现的接收条件。",
    ),
    "analysis": (
        "02",
        "需求分析规约",
        "从参与者目标追踪到分析类、协作消息、状态变化与反例，核对多人编辑过程中必须保持的约束。",
    ),
    "arch": (
        "03",
        "概要设计规约",
        "一个浏览器工作台与六个后端子系统的职责划分、运行环境、界面导航、对外契约和设计决定。",
    ),
    "detail": (
        "04",
        "详细设计规约",
        "从核心构造算法到实际类与函数的调用、前置条件、状态改变、失败恢复和验证入口。",
    ),
    "process": (
        "05",
        "开发过程与质量计划",
        "从需求获取到维护的阶段活动、课程依据、变更控制、测试安排与可填写的评审记录。",
    ),
    "ops": (
        "06",
        "部署与维护手册",
        "从服务端主机准备、账号与证书配置开始，在同一工作室内完成多人交接、独立迁移和备份恢复。",
    ),
    "test": (
        "07",
        "测试与验收报告",
        "区分已执行的回归、实机验证和待现场验收的工作，逐项给出复现入口、验收步骤与判定依据。",
    ),
}


def content(key):
    if key == "req":
        entries = cases()

        def enrich(i, title, html):
            if i == 4:
                return html.replace("<!-- diagram:usecases -->", goals(entries))
            if 5 <= i < 25:
                c = entries[i - 5]
                return html.replace(
                    "<h3>",
                    lane(f"图 {i + 1}.1　{c.name}的关键动作", c.messages) + "<h3>",
                    1,
                ) + table(
                    ("走查项", "AT" + c.number + "　" + c.name),
                    [("任务", c.acceptance), ("反例", c.negative)],
                    "short",
                )
            return html

        yield from chapters("requirements.md", extra=enrich)
    elif key == "analysis":
        from .behavior import analysis

        yield from analysis()
    elif key == "arch":
        from .contracts import architecture

        yield from architecture()
    elif key == "detail":
        from .design import design

        yield from design()
    elif key == "test":
        from .acceptance import fieldwork

        yield from chapters("verification.md")
        yield from fieldwork()
    else:
        yield from chapters("process.md" if key == "process" else "operations.md")


def build(browser, key):
    num, title, desc = DOCS[key]
    name = "World Builder " + title
    print("Preparing", name, flush=True)
    sections = "".join(content(key))
    src = f"""<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8">
    <title>{name} · {VERSION}</title><style>{read(HERE / "print.css")}</style></head>
    <body data-doc="WB / {num}" data-name="{title}" data-version="{VERSION}"><main>
    <div class="sheet cover"><div class="brand">WORLD BUILDER</div>
    <div><div class="label">软件工程工作产品　 /　 第 {num} 册</div>
    <h1>{title}</h1><div class="summary">{e(desc)}</div></div>
    <div class="art">{cover_art()}</div><div class="imprint">
    <strong style="color:white">WB-Course 1.0　 ·　 {VERSION}　 ·　 2026-12-28</strong>
    <p>工作室与桌面兼容模式　 /　 浏览器客户端与本机服务器</p>
    <div class="caption">WIR-C2　 /　 右手 ENU　 /　 米与弧度　 /　 静态平台交付</div>
    </div></div></main><div hidden>{sections}</div></body></html>"""
    page = browser.new_page()
    page.set_default_timeout(120000)
    page.emulate_media(media="print")
    page.set_content(src, wait_until="load")
    data = page.evaluate(read(HERE / "layout.js"))
    assert page.evaluate(
        "Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)"
    )
    data.update(
        page.evaluate(
            "() => ({figures:document.querySelectorAll('figure').length,tables:document.querySelectorAll('table').length})"
        )
    )
    print({k: v for k, v in data.items() if k != "stats"}, flush=True)
    (OUT / "audit").mkdir(exist_ok=True)
    (OUT / "audit" / (key + ".json")).write_text(
        json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    if data["bad"]:
        print("Review layout", data["bad"])
    (OUT / (name + ".html")).write_text(page.content(), encoding="utf-8")
    page.pdf(
        path=OUT / (name + ".pdf"),
        prefer_css_page_size=True,
        print_background=True,
        outline=True,
        tagged=True,
    )
    page.close()


def index():
    items = ""
    for key, (num, title, desc) in DOCS.items():
        base = "World Builder " + title
        if (OUT / (base + ".pdf")).is_file():
            meta = json.loads(read(OUT / "audit" / (key + ".json")))
            items += f'<div><span>{num}　·　{meta["n"]} 页</span><h2>{title}</h2><p>{desc}</p><a href="{base}.pdf">打开 PDF</a>　<a href="{base}.html">网页版</a></div>'
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>World Builder · 课程档案</title>
    <style>body{{background:#eff4f6;color:#18364a;font:16px/1.7 'Microsoft YaHei',sans-serif;max-width:1060px;margin:auto;padding:4vw}}main{{display:grid;gap:1em;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr))}}main div{{padding:24px;border-top:4px solid #137674;background:white}}span,a{{color:#08635f;font-weight:600}}h2{{margin:8px 0}}a{{text-underline-offset:4px}}</style>
    <span>WB-Course 1.0　 /　 {VERSION}　 /　 2026-12-28</span><h1>World Builder 软件工程档案</h1>
    <p>创作与协作需求、分析模型、设计、测试与运维。目录可跳转，推荐用 PDF 查阅固定页码。现场签收状态见第七册。</p>
    <main>{items}</main><p>WIR-C2 为源数据，右手 ENU，米、弧度。GLB 和 OBJ 为平台派生的静态成果。</p></html>"""
    (OUT / "index.html").write_text(re.sub(r"\n +", "\n", html), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("volumes", nargs="*")
    parser.add_argument("--index", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not args.index:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            for key in args.volumes or DOCS:
                build(browser, key)
            browser.close()
    index()


if __name__ == "__main__":
    main()
