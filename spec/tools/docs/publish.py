"""Render the four course documents to fully local, navigable readers."""
import argparse
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote
import re
from xml.etree import ElementTree as ET

from markdown_it import MarkdownIt
from PIL import Image

FILES = dict(req='spec/requirement_spec',analysis='spec/requirement_analysis_spec',outline='spec/design/outline_design_spec',detailed='spec/design/detailed_design_spec')
LABELS = dict(req='需求规约',analysis='需求分析规约',outline='概要设计规约',detailed='详细设计规约')
md = MarkdownIt("commonmark", {"html": True}).enable("table")
styles = r"""
:root{--ink:#17344a;--a:#006b64;--muted:#526b7c;--h:#123449;--r:#d6e1e6;--p:#f1f6f7;--side:304px;color-scheme:light}
*{box-sizing:border-box}
html{scroll-padding-top:24px}
body{margin:0;background:white;color:var(--ink);font:16px/1.84 "PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif;overflow-wrap:anywhere}
body:has(dialog[open]){overflow:hidden}
a{color:var(--a);text-decoration:none}
a:is(:hover,:focus-visible){text-decoration:underline;text-underline-offset:3px}
aside{position:fixed;inset:0 auto 0 0;width:var(--side);background:var(--p);border-right:1px solid var(--r);display:flex;flex-direction:column;z-index:3}
header{padding:25px 21px 14px}
header a{font:700 19px/1.4 system-ui;color:var(--h)}
header small{margin-left:12px;color:var(--a)}
input{display:block;width:100%;padding:10px 12px;margin:16px 0 0;border:1px solid #cbdce3;border-radius:6px;background:white;color:#13364a;font:14px system-ui}
nav{overflow:auto;padding:0 14px 44px}
nav a{display:block;font-size:14px;padding:6px 9px;color:#355369;line-height:1.5;border-radius:4px}
nav a[hidden]{display:none}
.l2{font-weight:700;margin-top:10px;color:#113754;font-size:16px}.l3{padding-left:19px}.l4{padding-left:26px;color:#0c665e}.l5,.l6{padding-left:35px;color:var(--muted);font-size:13px}
nav a:is(:hover,.current){background:#d8ecea;text-decoration:none;color:#064d48}
main{margin-left:var(--side)}
article{max-width:1130px;margin:auto;padding:53px 6% 100px}
.flag{font:700 13px/1.4 system-ui;letter-spacing:2px;color:var(--a)}
h1,h2,h3,h4,h5,h6{line-height:1.4;color:var(--h);margin:1.8em 0 .68em}
h1{font-size:clamp(24px,3vw,38px);margin:.4em 0 .4em;letter-spacing:-.03em}
h2{border-top:2.5px solid #15344e;padding-top:17px;font-size:28px}
h3{font-size:23px}
h4{font-size:20px;color:var(--a)}
h5,h6{font-size:17px;border-left:3px solid var(--a);padding-left:.65em}
h1+p,.byline{color:var(--muted);font-size:14px;line-height:1.6}
h1+p strong{color:var(--a)}
p{margin:.75em 0}
p:has(>a:only-child[id]){margin:0}
td:target,tr:has(:target){background:#fff2d4}
ul,ol{padding-left:1.54em;margin:1em 0}
li{margin:.24em 0}
blockquote{border-left:3px solid #18867e;margin:1em 0;padding:7px 16px;background:#f1f8f8}
blockquote>p{margin:.3em 0}
pre{margin:1em 0;padding:15px;background:var(--p);white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid var(--r)}
code{font:13px/1.55 ui-monospace,monospace;color:#124c68}
.table{overflow:auto;margin:1rem 0}
table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.7}
th,td{border:1px solid var(--r);padding:9px 12px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{color:#163e55;background:#eaf2f6}td:first-child{min-width:6em}
tr:nth-child(even){background:#f8fafb}
table:has(img){table-layout:fixed}
img{display:block;margin:0 auto;max-width:100%;height:auto;object-fit:contain}
article img{cursor:zoom-in}
figure{margin:1.3rem 0;text-align:center}
figure .plate{display:block}
figure img{width:100%;max-width:970px;max-height:79vh}
figcaption{font-size:14px;color:var(--muted);line-height:1.6;margin:.5em 0 0}
button{border:1px solid #bdd1d2;border-radius:5px;background:white;color:#0a5554;cursor:pointer;padding:7px 13px;font-size:14px}
dialog{border:0;padding:0;max-width:96vw;max-height:96vh;overflow:auto;position:fixed}
dialog::backdrop{background:#132d40d4}
dialog button{position:sticky;top:8px;left:8px;float:left;z-index:2}
dialog img{clear:left;width:min(1350px,91vw);max-width:none;height:auto;cursor:zoom-in;display:block;padding:14px 22px 28px}
dialog img.large{width:max(1650px,130vw);cursor:zoom-out}
#menu{display:none}
@media screen{
figure.uml .plate,dialog:has(img[src*=".svg"]){background-color:white;background-image:linear-gradient(to right,#ecedef 1px,transparent 1px),linear-gradient(to bottom,#ecedef 1px,transparent 1px);background-size:18px 18px}
figure.uml .plate{border:1px solid var(--r);padding:14px}
img[src*=".svg"]{mix-blend-mode:multiply}
}
@media screen and (max-width:850px){
aside{transform:translateX(-105%);max-width:83vw;box-shadow:5px 0 14px #15344e24}
body.open aside{transform:none}
main{margin:0}
article{padding:64px 5% 90px}
#menu{display:block;position:fixed;right:10px;top:12px;z-index:4}
body{font-size:15px}
h2{font-size:25px}h3{font-size:22px}
table{min-width:480px}th,td{padding:7px}
}
:root{
 --paper:#101010;
 --song:"SimSun","宋体","Songti SC","STSong","Noto Serif SC",serif;
 --hei:"SimHei","黑体","Heiti SC","STHeiti","Noto Sans SC",sans-serif;
 --kai:"KaiTi","楷体","Kaiti SC","STKaiti",var(--song);
 --latin:"Times New Roman",var(--song);
 --chapter:"Cambria","Times New Roman",var(--song);
 --sub:"Calibri","Arial",var(--song);
 --history:"Arial","DengXian","等线","PingFang SC",var(--hei);
}
article{font:18px/1.72 var(--latin);color:var(--paper);max-width:1010px}
article :is(h1,h2,h3,h4,h5,h6){color:var(--paper);font-weight:700;line-height:1.42}
h1{font:700 clamp(23px,2.65vw,34px)/1.4 var(--chapter);text-align:center;letter-spacing:0;margin:0 0 1.2em}
h2{font-family:var(--chapter);font-size:26px;border:0;padding:0;margin:1.2em 0 .85em}
h3{font-family:var(--sub);font-size:22px;margin:1.1em 0 .7em}
h4,h5,h6{font-family:var(--sub);font-size:18px;border:0;padding:0;margin:1em 0 .6em}
h5,h6{font-family:var(--latin)}
h1+p,.byline{font-size:inherit;color:inherit}
.byline{text-align:center;font-size:16px;text-indent:0}
p{margin:.35em 0;text-align:justify;text-indent:2em}
p.noindent,p.screen,figure p{ text-indent:0}
p.history{font:700 23px/1.7 var(--kai);margin:.8em 0 .65em;text-indent:0}
p.history strong{color:var(--paper)}
[data-doc="req"] p.history{font:400 18px/1.72 var(--song)}
[data-doc="req"] p.history strong{font-weight:400}
[data-doc="detailed"] h1{font-family:var(--kai)}
[data-doc="detailed"] h3{font-family:"Times New Roman",var(--kai)}
:is([data-doc="detailed"],[data-doc="outline"]) :is(h4,h5,h6){font-family:var(--latin)}
.sheet>p:has(>a[id]:only-child){line-height:0}
p.lead{break-after:avoid}
hr{border:0;border-top:1px solid #555}
ol,ul{padding-left:3em}
li p,li li p{margin:0;text-indent:0}
pre,code{font:inherit;color:inherit}
pre{font-size:.96em;line-height:1.43;padding:0 0 0 2em;margin:.5em 0;border:0;background:none;word-break:normal;overflow-wrap:anywhere}
figure{break-inside:avoid}
figcaption{font-family:var(--latin);font-size:16px;color:#202020}
article table{font:16px/1.5 var(--latin);width:100%;min-width:0}
article :is(th,td){padding:5px 8px;border:1px solid #555;color:#101010;text-align:left;vertical-align:top}
article td:first-child{min-width:0}
article th,article tr:nth-child(even){background:white}
article .revision table{table-layout:fixed;font:15px/1.41 var(--history)}
[data-doc="req"] .revision table{font:16px/1.36 var(--song)}
article .revision :is(th,td){padding:2px 6px;word-break:normal;text-align:left}
article .revision th{font:400 17px/1.7 var(--kai)}
[data-doc="req"] .revision th{font:400 16px/1.36 var(--song)}
.revision td.date{overflow-wrap:normal;white-space:normal}
@media screen and (max-width:850px){
 article{font-size:17px}article table{min-width:510px}article .revision table{min-width:680px}h2{font-size:22px}h3{font-size:20px}
}
@media print{
 html,body{margin:0;padding:0;scroll-padding-top:0;background:white}
 body{font:12pt/19.45pt var(--latin);color:#000}
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
 aside,dialog,#menu,.flag,.screen,.source{display:none!important}
 main,article{max-width:none;width:auto;padding:0;margin:0}
 article{font:inherit;color:inherit;padding:0 6pt}
 .sheet{display:flow-root;--figure-height:158mm}
 .sheet+.sheet{break-before:page}
 .sheet>:first-child,.sheet>:is(a[id],.screen):first-child+*{margin-top:0}
 .sheet>:last-child{margin-bottom:0}
 h1,h2,h3,h4,h5,h6,.history,figcaption,.flag{break-after:avoid}
 article h1{font-size:18pt;line-height:30pt;text-align:center;margin:0 0 14pt}
 [data-doc="outline"] article h1{display:none}
 [data-doc="detailed"] article h1{font-size:16pt;line-height:29pt;margin-bottom:8pt}
 article :is(h2,h3,h4,h5,h6){text-indent:0;border:0;color:#000}
 article h2{font-size:16pt;line-height:29pt;margin:14pt 0 10pt}
 article h3{font-size:14pt;line-height:28pt;margin:13pt 0 10pt}
 article h4{font-size:12pt;line-height:24pt;margin:12pt 0 10pt}
 article :is(h5,h6){font-size:12pt;line-height:19.45pt;margin:7pt 0 2pt}
 article h6{text-indent:2em}
 :is([data-doc="detailed"],[data-doc="outline"]) article h3{font-size:14pt;line-height:21pt;margin:2pt 0 0}
 :is([data-doc="detailed"],[data-doc="outline"]) article h4{line-height:19.45pt;margin:4pt 0 0}
 :is([data-doc="detailed"],[data-doc="outline"]) article :is(h5,h6){margin:3pt 0 0}
 [data-doc="outline"] article h1+p.history{margin-top:0}
 article p{font-size:12pt;line-height:19.45pt;margin:0;text-align:justify;widows:2;orphans:2}
 article p.byline{font-size:11pt;line-height:18pt;text-align:center;margin-bottom:4pt}
 article p.history{font-size:16pt;line-height:28pt;margin:0 0 18pt}
 [data-doc="req"] article p.history{font-size:12pt;line-height:20pt;margin-bottom:11pt}
 [data-doc="detailed"] article p.history{line-height:25pt;margin-bottom:11pt}
 article ol,article ul{margin:0;padding:0 0 0 36pt}
 article li{margin:0;line-height:19.45pt;orphans:2;widows:2}
 article li::marker{font-family:var(--latin)}
 article li :is(ol,ul){padding-left:23pt}
 article :is(ol,ul) li :is(ol,ul){margin-top:0}
 blockquote{margin:2pt 0 2pt 24pt;padding:0;background:none;border:0}
 article pre{font-size:12pt;line-height:17.25pt;margin:0 0 0 24pt;padding:0;widows:2;orphans:2;white-space:pre-wrap;overflow-wrap:anywhere;break-inside:auto}
 article pre,article code{font-family:var(--latin);color:#000}
 article .table{overflow:visible;margin:6pt -5.4pt;width:calc(100% + 10.8pt)}
 article .table.revision{margin-top:0;margin-bottom:19pt;break-inside:avoid}
 [data-doc="req"] article .table.revision{margin-bottom:40pt}
 [data-doc="detailed"] article .table.revision{margin-bottom:29pt}
 article table{font:11pt/15.6pt var(--latin);min-width:0}
 article :is(th,td){padding:1.45pt 4pt;border:.5pt solid #000;color:#000;white-space:normal}
 article .revision table{font:11pt/15.6pt var(--history)}
 article .revision :is(td,th){padding:0 4.8pt;vertical-align:top}
 article .revision th{font:400 11pt/18pt var(--kai)}
 article .revision td{font:inherit}
 [data-doc="outline"] article .revision td{font-size:10pt;line-height:12.6pt;padding:0 3pt}
 [data-doc="req"] article .revision :is(th,td){font:400 12pt/15.6pt var(--song)}
 [data-doc="detailed"] article .revision th{font:400 12pt/17.6pt var(--kai);padding:4pt 4.8pt}
 [data-doc="detailed"] article .revision td{padding:1pt 3pt;line-height:13pt}
 [data-doc="detailed"] article .revision .date{line-height:12.6pt}
 [data-doc="analysis"] article .revision td,[data-doc="detailed"] article .revision td{font-size:10pt;line-height:12pt;padding:0 3pt}
 [data-doc="detailed"] article .table.revision{margin-bottom:14pt}
 [data-doc="req"] article .revision td{font-size:10.5pt;line-height:13pt}
 [data-doc="outline"] article .revision td{font-size:9.8pt;line-height:11.6pt}
 article .sheet:has(.revision) :is(p:not(.history),li){font-size:10.5pt;line-height:14pt;margin-top:1pt;margin-bottom:1pt}
 article .sheet:has(.revision) .table.revision{margin-bottom:8pt}
 article .sheet:has(.revision) .table.revision td{font-size:8.8pt;line-height:9.4pt;padding:0 1pt}
 article .sheet:has(.revision) .revision td.date{font-size:8.5pt;white-space:nowrap}
 [data-doc="analysis"] article .revision td,[data-doc="detailed"] article .revision td{line-height:11.2pt}
 article .sheet:has(.revision) .table.revision td:first-child{font-size:7.8pt;white-space:nowrap;letter-spacing:-.3pt}
 article .sheet:has(.revision) :is(h2,h3,h4){margin-top:5pt;margin-bottom:2pt}
 tr,img,figure{break-inside:avoid}
 thead{display:table-header-group}
 figure{margin:4pt 0;text-align:center}
 figure img{display:block;width:100%;max-width:none;max-height:min(var(--custom-height,210mm),var(--figure-height,158mm));height:auto;object-fit:contain}
 figure[style]{--figure-height:210mm}
 figure.sidebyside{display:flex;align-items:center;justify-content:center;gap:2mm}
 figure.sidebyside .plate{flex:1 1 0;min-width:0}
 figcaption{font-size:10.5pt;line-height:15.6pt;margin-top:2pt;color:#000;break-after:auto}
 a{color:#000!important}
 .sheet.compact :is(h2,h3,h4,h5){margin-top:6pt;margin-bottom:2pt}
 .sheet.compact :is(h2,h3,h4,h5):first-child{margin-top:0}
 .sheet.compact .table:not(.revision){margin-top:3pt;margin-bottom:3pt}
}
"""
script = r"""
const q=s=>document.querySelector(s), nav=[...document.querySelectorAll('nav a')], search=q('input'), dialog=q('dialog'), big=q('dialog img')
const openMenu=open=>{document.body.classList.toggle('open',open);q('#menu').setAttribute('aria-expanded',String(open))}
search.oninput=e=>nav.forEach(a=>a.hidden=!a.textContent.toLowerCase().includes(search.value.trim().toLowerCase()))
search.onkeydown=e=>{if(e.key==='Enter')nav.find(a=>!a.hidden)?.click()}
q('#menu').onclick=()=>openMenu(!document.body.classList.contains('open'))
q('nav').onclick=e=>{if(e.target.tagName==='A')openMenu(false)}
const showCurrent=()=>nav.forEach(a=>a.classList.toggle('current',a.hash===location.hash))
window.addEventListener('hashchange',showCurrent);showCurrent()
q('article').onclick=e=>{if(e.target.tagName==='IMG'){e.preventDefault();big.src=e.target.src;big.alt=e.target.alt;big.className='';dialog.showModal();dialog.scrollTo(0,0)}}
dialog.onclick=e=>{if(e.target===big)big.classList.toggle('large');else dialog.close()}
document.addEventListener('keydown',e=>{if(e.key==='Escape')openMenu(false)})
"""

def plain(s):
    return unescape(re.sub(r'<[^>]+>', '', s)).strip()

def normalize(path):
    name=str(path)
    if name in FILES: return Path(FILES[name]+'.md')
    for stem in FILES.values():
        if name in (Path(stem).name,Path(stem).name+'.md',Path(stem).name+'.html'):
            return Path(stem+'.md')
    return Path(path).with_suffix('.md')

def publish(path):
    text=path.read_text('utf-8')
    chunks=re.split(r'(?im)^[ \t]*<!--\s*page\s*-->[ \t]*$',text)
    body=[]
    toc=[]
    title=text.splitlines()[0].lstrip('# ').strip()
    key=next((k for k,v in FILES.items() if Path(v).name==path.stem),'req')
    doc=LABELS[key]
    def heading(m):
        level,content=m.groups()
        id_=f'wbh{len(toc)+1}'
        toc.append(f'<a class="l{level}" href="#{id_}">{escape(plain(content))}</a>')
        return f'<h{level} id="{id_}">{content}</h{level}>'
    def fig(m):
        size,src,alt,caption=m.groups()
        src,alt=unescape(src),unescape(alt)
        file=path.parent/unquote(src)
        vector=file.suffix.lower()=='.svg'
        if vector:
            svg=ET.parse(file).getroot()
            if svg.get('viewBox'):
                vb=svg.get('viewBox').replace(',',' ').split()
                w,h=[round(float(n)) for n in vb[-2:]]
            else:
                w,h=[round(float(re.match(r'[0-9.]+',svg.get(n)).group(0))) for n in ('width','height')]
        else:
            with Image.open(file) as im:w,h=im.size
        style=f' style="--custom-height:{float(size):g}mm"' if size else ''
        cls=' class="uml"' if vector else ''
        if not caption:
            caption=escape(alt)
        elif not re.match(r'^图\s*',plain(caption)) and ('源码' in plain(caption) or '源文件' in plain(caption)):
            caption=escape(alt)+'　·　'+caption
        caption=re.sub(r'([　 ·/｜]*<a href="[^"]+\.puml">.*?</a>)',r'<span class="source">\1</span>',caption)
        if vector:
            srcfile=file.parent/'plantuml'/(file.stem+'.puml')
            if srcfile.is_file():
                url=src.rsplit('/',1)[0]+'/plantuml/'+file.stem+'.puml'
                caption+=f'<span class="source">　<a href="{escape(url)}">图源</a></span>'
        cap=f'<figcaption>{caption}</figcaption>' if caption.strip() else ''
        return f'<figure{cls}{style}><a class="plate" href="{escape(src)}"><img src="{escape(src)}" alt="{escape(alt)}" width="{w}" height="{h}" loading="lazy"></a>{cap}</figure>'
    def table(m):
        h=m[2]
        rev=bool(m[1])
        columns=len(re.findall(r'<th(?: |>)',h))
        cls='table revision' if rev else 'table'
        if rev:
            h=re.sub(r'<td>(\d{4})[-./](\d{1,2})[-./](\d{1,2})</td>',r'<td class="date">\1-<wbr>\2-\3</td>',h)
        return (m[1] or '')+f'<div class="{cls}" data-cols="{columns}"><table>'+h+'</table></div>'
    for chunk in chunks:
        h=md.render(chunk.strip())
        if not h.strip():continue
        h=re.sub(r'<h([2-6])>(.*?)</h\1>',heading,h)
        h=re.sub(r'<p>(项目成员[^<]+)</p>',r'<p class="byline">\1</p>',h)
        h=re.sub(r'<p>\s*(<a [^>]*id="[^"]+"[^>]*></a>)\s*</p>',r'\1',h)
        h=re.sub(r'<p>((?:<a href="[^"]+">[^<]+</a>[·｜| /　]*){2,})</p>',r'<p class="screen">\1</p>',h)
        h=re.sub(r'<p>\s*(?:<strong>)?修订历史[：:]?(?:</strong>)?[：:]?\s*</p>',r'<p class="history"><strong>修订历史:</strong></p>',h)
        h=re.sub(r'(?:(?:<!--\s*fig\s*:\s*(\d+(?:\.\d+)?)\s*-->)\s*)?<p>\s*(?:<a [^>]+>)?<img src="([^"]+)" alt="([^"]*)"[^>]*>(?:</a>)?\s*</p>(?:\s*<p>((?:(?:<strong>|<em>)?图(?:\s|[A-Za-z0-9０-９])|<a href="[^"]+\.puml">|<a href="[^"]+\.svg">)[^\n]*?)</p>)?',fig,h)
        h=re.sub(r'(<p class="history">.*?</p>\s*)?<table>(.*?)</table>',table,h,flags=re.S)
        h=re.sub(r'<p>(<strong>[^<>]+</strong>)</p>',r'<p class="lead">\1</p>',h)
        if key=='req':
            h=re.sub(r'<p>((?:<strong>)?(?:用例名称|用例编号|用例描述|参与者|主参与者|前置条件|前提条件|后置条件|基本事件流|主事件流|基本流程|主流程|备选流程|正常流程|异常流程|其他事件流|备选事件流|扩展事件流|异常事件流|分支事件流|扩展流程|替代流程|业务规则|特殊需求|优先级|输入|输出|触发条件|结束条件)(?:</strong>)?[：:　][^\n]*?)</p>',r'<p class="noindent">\1</p>',h)
        h=re.sub(r'href="((?:[^"]*/)?(?:requirement_spec|requirement_analysis_spec|outline_design_spec|detailed_design_spec))\.md(?=["#])',r'href="\1.html',h)
        if body and not (plain(h) or '<img ' in h):
            body[-1]=body[-1].replace('</section>',h+'</section>')
        else:
            body.append('<section class="sheet">'+h+'</section>')
    html=f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><style>{styles}</style></head>
<body data-doc="{key}"><button id="menu" aria-controls="sidebar" aria-expanded="false">目录</button>
<aside id="sidebar"><header><a href="#">World Builder</a><small>{doc}</small>
<input type="search" placeholder="筛选目录或用例号" aria-label="筛选目录"></header><nav>{''.join(toc)}</nav></aside>
<main><article>{''.join(body)}</article></main>
<dialog aria-label="图形预览"><button>关闭</button><img alt="大图"></dialog>
<script>{script}</script></body></html>'''
    path.with_suffix('.html').write_text(html.rstrip()+'\n',encoding='utf-8')
    print(f'{path.name}   {len(toc)} headings   {len(body)} print sections   {html.count("<figure")} figures')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths',nargs='*',help='req, analysis, outline, detailed or explicit paths')
    paths=[normalize(v) for v in parser.parse_args().paths] or [Path(n+'.md') for n in FILES.values()]
    for p in paths:publish(p)
