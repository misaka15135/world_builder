"""C2.121 course specifications. Fill the four Word working templates, retaining page setup."""

import re
import sys
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "spec" / "edition"
LAB = ROOT / ".lab" / "format"
TITLES = dict(
    req="需求规约", analysis="需求分析规约", arch="概要设计规约", detail="详细设计规约"
)
TARGET = ROOT / "dist" / "WorldBuilder-C2.121-specs"
NOTES = {
    "req": "按成员目标合并为八个用例，补充验收条件",
    "analysis": "统一业务对象、用例分支和动态模型",
    "arch": "调整四个子系统和工作室接口，补充界面及数据设计",
    "detail": "细化类职责、调用顺序、并发控制和故障处理",
}


def node(key, **attrs):
    element = OxmlElement("w:" + key)
    for attr, val in attrs.items():
        element.set(qn("w:" + attr), str(val))
    return element


def style_run(run, face, size, bold=False, latin="Times New Roman"):
    run.font.name = latin
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme"):
        fonts.attrib.pop(qn("w:" + attr), None)
    fonts.set(qn("w:eastAsia"), face)
    return run


def layout(p, align=3, before=0, after=4, spacing=1.3, indent=0, keep=False):
    p.alignment = align
    f = p.paragraph_format
    f.first_line_indent = Pt(indent)
    f.left_indent = Pt(0)
    f.right_indent = Pt(0)
    f.space_before = Pt(before)
    f.space_after = Pt(after)
    f.line_spacing = spacing
    f.keep_with_next = keep
    f.widow_control = True
    p._p.get_or_add_pPr().append(node("snapToGrid", val=0))
    return p


class Book:
    def __init__(self, k):
        self.k = k
        self.face = "楷体" if k == "detail" else "华文楷体"
        self.fig = 0
        d = self.doc = Document(LAB / (k + ".docx"))
        b = d._element.body
        title = deepcopy(d.paragraphs[0]._p)
        rev = deepcopy(d.paragraphs[5 if k == "detail" else 1]._p)
        for item in list(b):
            if item.tag != qn("w:sectPr"):
                b.remove(item)
        for rel in list(d.part.rels.values()):
            if rel.reltype.split("/")[-1] in (
                "image",
                "oleObject",
                "hyperlink",
                "package",
                "comments",
                "customXml",
            ):
                d.part.drop_rel(rel.rId)
        b.insert(0, title)
        b.insert(1, rev)
        name = "World Builder " + (
            "软件需求(分析)说明书(规约)"
            if k == "analysis"
            else TITLES[k] + "（说明书）"
        )
        for i, run in enumerate(d.paragraphs[0].runs):
            run.text = "" if i else name
        d.paragraphs[0].alignment = 1
        d.paragraphs[0].paragraph_format.keep_with_next = True
        layout(d.paragraphs[1], 0, 7, 5, 1.2, keep=True)
        for run in d.paragraphs[1].runs:
            style_run(run, self.face, 12, True)
        props = d.core_properties
        props.title = "World Builder " + TITLES[k]
        props.subject = "C2.121"
        props.author = props.last_modified_by = props.comments = props.keywords = ""
        for key in ["evenAndOddHeaders", "trackRevisions"]:
            for old in d.settings.element.findall(qn("w:" + key)):
                d.settings.element.remove(old)
        section = d.sections[0]
        section.different_first_page_header_footer = False
        self.width = (
            section.page_width - section.left_margin - section.right_margin
        ) / 360000
        for kind in (section.header, section.footer):
            for item in list(kind._element):
                kind._element.remove(item)
            kind.add_paragraph()
        foot = layout(section.footer.paragraphs[0], 1, 0, 0, 1)
        foot._p.append(node("fldSimple", instr="PAGE"))
        for level in range(1, 5):
            stname = "Heading " + str(level)
            st = (
                d.styles[stname]
                if stname in d.styles
                else d.styles.add_style(stname, WD_STYLE_TYPE.PARAGRAPH, builtin=True)
            )
            for e in list(st.element):
                if e.tag in [qn("w:pPr"), qn("w:rPr"), qn("w:numPr")]:
                    st.element.remove(e)
            st.base_style = d.styles["Normal"]
            st.next_paragraph_style = d.styles["Normal"]
            st.element.get_or_add_pPr().append(node("outlineLvl", val=level - 1))
            style_run(st, self.face, [15, 14, 12.5, 12][level - 1], True)
        headers = [
            "修改或初始\n编写日期",
            "SEPG",
            "版本",
            "说明",
            "作者",
            "评审\n时间",
            "评审\n参与\n人员",
            "评审后修改\n批准日期",
            "确认\n签字\n人员",
        ]
        widths = [2.08, 1.17, 1.42, 3.25, 1.06, 1.1, 1.16, 2.2, 1.17]
        if k in ("arch", "detail"):
            headers[0] = "修改或初始\n编写日期"
            headers.pop(1)
            widths.pop(1)
        row = (
            ["2026-12-28"] + [""] * (len(headers) - 8) + ["C2.121", NOTES[k]] + [""] * 5
        )
        self.table([headers, row], widths, revision=True)
        if k in ("arch", "analysis"):
            p = layout(d.add_paragraph(), 1, 10, 6, 1.2, keep=True)
            style_run(p.add_run("目　录"), self.face, 15, True)
            d.add_paragraph("WBTocHere")

    def spans(self, p, s, size=12, bold=False):
        for part in re.split(r"(\*\*.+?\*\*|`[^`]+`)", s):
            if not part:
                continue
            strong = part.startswith("**")
            code = part.startswith("`")
            content = part[2:-2] if strong else part[1:-1] if code else part
            style_run(
                p.add_run(content),
                self.face,
                size if not code else size * 0.9,
                bold or strong,
                "Consolas" if code else "Times New Roman",
            )

    def table(self, rows, widths=None, revision=False):
        n = len(rows[0])
        assert all(len(row) == n for row in rows), rows[:2]
        if not widths:
            widths = [
                max(4, (sum(min(50, len(r[j])) for r in rows) / len(rows)) ** 0.6 * 2)
                for j in range(n)
            ]
            if rows[0][0].startswith("方法与路径"):
                widths = [3.1, 2.5, 4.4, 4.6]
        cols = [Cm(self.width * v / sum(widths)) for v in widths]
        t = self.doc.add_table(rows=len(rows), cols=n)
        t.alignment = 1
        t.autofit = False
        props = t._tbl.tblPr
        borders = node("tblBorders")
        for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
            borders.append(
                node(
                    side,
                    val="single",
                    sz=5 if revision else 4,
                    color="000000" if revision else "444444",
                )
            )
        props.append(borders)
        margins = node("tblCellMar")
        for side in ("top", "bottom", "left", "right"):
            margins.append(node(side, w=42 if revision else 62, type="dxa"))
        props.append(margins)
        for col, width in zip(t.columns, cols):
            col.width = width
        for i, (row, values) in enumerate(zip(t.rows, rows)):
            trpr = row._tr.get_or_add_trPr()
            trpr.append(node("cantSplit"))
            if i == 0:
                trpr.append(node("tblHeader"))
            for value, cell, width in zip(values, row.cells, cols):
                cell.width = width
                cell.vertical_alignment = 1
                p = layout(
                    cell.paragraphs[0],
                    1 if not i or revision else 0,
                    0,
                    0,
                    1.12 if revision else 1.23,
                    keep=not i,
                )
                if (
                    rows[0][0].startswith("方法与路径")
                    and i
                    and cell._tc is row.cells[0]._tc
                ):
                    value = value.replace(" /api/", "\n/api/")
                    p.alignment = 0
                p._p.get_or_add_pPr().append(node("wordWrap", val=1))
                self.spans(p, value, 9.0 if revision else 10.5 if n > 4 else 11, not i)
        layout(self.doc.add_paragraph(), 0, 0, 0, Pt(4))

    def figure(self, key, title):
        self.fig += 1
        path = LAB / "uml" / (key + ".png")
        shot = not path.is_file()
        if shot:
            path = SOURCE / "screens" / (key + ".png")
        with Image.open(path) as im:
            aspect = im.height / im.width
        height = 16
        for prefix, limit in [
            ("req_", 8.8),
            ("req_uc", 17.4),
            ("act", 16.3),
            ("swim", 17.5),
            ("seq", 14),
            ("state", 8.5),
            ("calls", 13),
            ("design", 17.6),
            ("ana_", 16.6),
            ("software", 16.7),
        ]:
            if key.startswith(prefix):
                height = limit
        width = min(self.width - 0.08, height / aspect)
        if key.startswith("state") and key != "state_system":
            width = min(width, 12.7)
        p = layout(self.doc.add_paragraph(), 1, 4, 0, 1.03, keep=True)
        shape = p.add_run().add_picture(str(path), width=Cm(width))
        shape._inline.docPr.set("descr", title)
        cap = layout(self.doc.add_paragraph(), 1, 2, 7, 1.1)
        style_run(cap.add_run(f"图 {self.fig}　{title}"), self.face, 10.5, True)

    def write(self):
        text = (SOURCE / (self.k + ".md")).read_text(encoding="utf8")
        for extra in ("interfaces", "data"):
            if "[[" + extra + "]]" in text:
                text = text.replace(
                    "[[" + extra + "]]",
                    (SOURCE / (extra + ".md")).read_text(encoding="utf8"),
                )
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            i += 1
            if not line:
                continue
            if line.startswith("#"):
                heading, s = line.split(" ", 1)
                level = len(heading)
                p = layout(
                    self.doc.add_paragraph(style="Heading " + str(level)),
                    0,
                    10 if level < 3 else 7,
                    5,
                    1.23,
                    keep=True,
                )
                if i < len(lines) and lines[i].lstrip().startswith("[["):
                    p.paragraph_format.keep_together = True
                self.spans(p, s, [15, 14, 12.5, 12][level - 1], True)
            elif line.startswith("[["):
                self.figure(*line[2:-2].split(" ", 1))
            elif line.startswith("|"):
                rows = [line]
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(lines[i].strip())
                    i += 1
                self.table(
                    [
                        [v.strip() for v in row.strip("|").split("|")]
                        for row in rows
                        if not re.fullmatch(r"[| :\-]+", row)
                    ]
                )
            elif line.startswith("```"):
                while i < len(lines) and not lines[i].startswith("```"):
                    p = layout(
                        self.doc.add_paragraph(),
                        0,
                        0,
                        1,
                        1.12,
                        keep=i + 1 < len(lines) and not lines[i + 1].startswith("```"),
                    )
                    style_run(p.add_run(lines[i]), self.face, 10, False, "Consolas")
                    i += 1
                i += 1
            else:
                listing = re.match(r"(\d+\.|[-*] |\*\*|[（(]\d+[）)])", line)
                short = line.endswith("**") and line.startswith("**") and len(line) < 54
                p = layout(
                    self.doc.add_paragraph(),
                    0 if listing else 3,
                    3 if short else 0,
                    5 if listing else 6,
                    1.38 if self.k == "analysis" else 1.55,
                    0 if listing else 24,
                    short,
                )
                if self.k == "req" and line.startswith("**用例名称"):
                    p.paragraph_format.keep_with_next = True
                if line.startswith("- "):
                    line = "•　" + line[2:]
                self.spans(p, line)
        TARGET.mkdir(exist_ok=True, parents=True)
        self.doc.save(TARGET / ("World Builder " + TITLES[self.k] + ".docx"))
        print(self.k, self.fig, len(self.doc.tables), flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:] or TITLES:
        Book(k).write()
