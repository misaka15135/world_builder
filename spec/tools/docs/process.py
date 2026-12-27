"""Build the offline engineering handbook next to its editable Markdown files."""

import re
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt

FILES = (
    "README", "milestone-c2-110", "experience-c2-109", "course", "management", "elicitation", "trace", "testing",
    "verification", "acceptance", "delivery", "maintenance",
)
HERE = Path("spec/process")
CSS = """
*{box-sizing:border-box}
body{margin:0;color:#203b50;background:#f0f5f7;font:16px/1.85 "Microsoft YaHei",sans-serif}
aside{position:fixed;inset:0 auto 0 0;width:260px;padding:30px 20px;background:#12354d;color:white;overflow:auto}
aside strong{font-size:20px;display:block;letter-spacing:.8px}
aside small{color:#abdae4;display:block;padding-bottom:20px;border-bottom:1px solid #52778d;margin-bottom:18px}
nav a{display:block;padding:9px 7px;line-height:1.65;font-size:14px;color:#deedf2}
nav a:hover,nav a.active{background:#23526c;color:white;border-radius:5px}
main{margin-left:260px;padding:25px 3%}
article{background:white;max-width:1180px;margin:0 auto 30px;padding:4% 5%;border:1px solid #dae6eb;border-radius:7px}
h1{color:#123f5e;font-size:29px;border-top:4px solid #1d7284;padding-top:18px;margin:0 0 20px}
h2{font-size:23px;color:#1c4e71;margin:36px 0 10px}
h3{font-size:18px;color:#13736c;margin:26px 0 8px}
p{margin:.75em 0}
img{display:block;max-width:100%;height:auto;margin:16px auto}
blockquote{margin:14px 0;padding:2px 16px;border-left:3px solid #13736c;background:#f3f8f8}
a{color:#006967;text-decoration:none}
a:hover{text-decoration:underline}
.scroll{overflow:auto}
table{width:100%;font-size:14px;line-height:1.65;border-collapse:collapse;margin:10px 0 16px}
th,td{padding:10px 12px;border:1px solid #c9dce4;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{color:#163c59;background:#e5eff4}
tr:nth-child(even){background:#f6fafb}
td:first-child{min-width:7em}
#trace table{min-width:840px;font-size:13px}
#trace :is(th,td){min-width:4.6em;padding:7px 6px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef5f7;padding:16px}
code{font:93%/1.6 Consolas,"Microsoft YaHei",monospace;color:#0b5465;overflow-wrap:anywhere}
@media(max-width:900px){aside{position:static;width:auto}nav a{display:inline-block;margin-right:10px}main{margin:0;padding:10px}h1{font-size:23px}table{min-width:650px}}
@media print{aside{display:none}body{background:white;font-size:10.5pt}main,article{padding:0;margin:0;border:none}article+article{break-before:page}
h1,h2,h3{break-after:avoid}tr{break-inside:avoid}table,#trace table{font-size:8pt;min-width:0}td,th,#trace :is(th,td){padding:3pt;min-width:0}.scroll{overflow:visible}}
"""


def link(match):
    path=match[1]
    if path in {name+".md" for name in FILES}:
        path="#"+path[:-3]
    elif path.endswith("_spec.md"):
        path=path[:-3]+".html"
    return f'href="{path}"'


def publish_process():
    reader = MarkdownIt("commonmark").enable("table")
    nav, chapters=[], []
    for index,name in enumerate(FILES):
        content=(HERE/(name+".md")).read_text("utf8")
        title=escape(content.splitlines()[0].lstrip("# "))
        nav.append(f'<a href="#{name}">{index:02}　{"档案首页" if not index else title}</a>')
        rendered=re.sub(r'href="([^"]+)"',link,reader.render(content))
        rendered=rendered.replace("<table>",'<div class="scroll"><table>').replace("</table>","</table></div>")
        chapters.append(f'<article id="{name}">{rendered}</article>')
    version=(HERE/"README.md").read_text("utf8").splitlines()[2].split("　")[0]
    doc=f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>World Builder · 工程档案</title><style>{CSS}</style></head>
<body><aside><strong>World Builder</strong><small>工程档案　/　{escape(version)}</small>
<nav>{''.join(nav)}</nav></aside><main>{''.join(chapters)}</main>
<script>const track=()=>{{let current='README';for(const part of document.querySelectorAll('article'))if(part.getBoundingClientRect().top<100)current=part.id;for(const a of document.querySelectorAll('nav a'))a.classList.toggle('active',a.hash==='#'+current)}};addEventListener('scroll',track,{{passive:true}});track()</script>
</body></html>"""
    (HERE/"index.html").write_text(doc+"\n","utf8")
    print(f"{len(chapters)} handbook sections")


if __name__=="__main__":
    publish_process()
