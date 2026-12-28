"""Use a separate MS Word instance to convert supplied .doc templates and paginate C2.121."""

import shutil
import sys
from pathlib import Path

import win32com.client

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / ".lab" / "format"
TARGET = ROOT / "dist" / "WorldBuilder-C2.121-specs"
TITLES = dict(
    req="需求规约", analysis="需求分析规约", arch="概要设计规约", detail="详细设计规约"
)


def convert(app, folder):
    LAB.mkdir(exist_ok=True, parents=True)
    for book, name in TITLES.items():
        filename = "需求（分析）规约" if book == "analysis" else name
        path = folder / (filename + (".docx" if book == "req" else "（说明书）.doc"))
        dest = LAB / (book + ".docx")
        if book == "req":
            shutil.copyfile(path, dest)
            continue
        doc = app.Documents.Open(
            str(path.resolve()), ReadOnly=True, AddToRecentFiles=False
        )
        try:
            doc.SaveAs2(str(dest), 16, AddToRecentFiles=False)
        finally:
            doc.Close(0)


def paginate(app, key):
    base = TARGET / ("World Builder " + TITLES[key])
    doc = app.Documents.Open(
        str(base.with_suffix(".docx")),
        ConfirmConversions=False,
        ReadOnly=False,
        AddToRecentFiles=False,
    )
    try:
        print(key, "open", flush=True)
        if key in ("analysis", "arch"):
            rng = doc.Content
            if rng.Find.Execute(FindText="WBTocHere"):
                rng.Text = ""
                rng.Collapse(1)
                toc = doc.TablesOfContents.Add(
                    Range=rng,
                    UseHeadingStyles=True,
                    UpperHeadingLevel=1,
                    LowerHeadingLevel=3,
                    UseHyperlinks=True,
                    UseOutlineLevels=True,
                )
                for idx in range(3):
                    style = doc.Styles(-20 - idx)
                    style.Font.NameFarEast = "华文楷体"
                    style.Font.Name = "Times New Roman"
                    style.Font.Size = 11
                    style.Font.Color = 0
                    style.Font.Bold = idx == 0
                    style.ParagraphFormat.SpaceAfter = 3
                    style.ParagraphFormat.SpaceBefore = 0
                    style.ParagraphFormat.LineSpacingRule = 4
                    style.ParagraphFormat.LineSpacing = 17
                toc.Update()
        doc.Repaginate()
        doc.Fields.Update()
        doc.Repaginate()
        for toc in doc.TablesOfContents:
            toc.UpdatePageNumbers()
        doc.Save()
        doc.ExportAsFixedFormat(
            str(base.with_suffix(".pdf")), 17, CreateBookmarks=1, DocStructureTags=True
        )
        print(
            key,
            doc.ComputeStatistics(2),
            "pages",
            doc.InlineShapes.Count,
            "figures",
            flush=True,
        )
    finally:
        doc.Close(0)


def main(args):
    app = win32com.client.DispatchEx("Word.Application")
    app.Visible = False
    app.DisplayAlerts = 0
    app.AutomationSecurity = 3
    try:
        if args and args[0] == "--templates":
            convert(app, Path(args[1]))
        else:
            for name in args or TITLES:
                paginate(app, name)
    finally:
        app.Quit(0)


if __name__ == "__main__":
    main(sys.argv[1:])
