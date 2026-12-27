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
.toc-print{display:none}
@media print{
 html,body{margin:0;padding:0;background:white;scroll-padding-top:0}
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
 aside,#menu,dialog,.screen,.source,.flag{display:none!important}
 main,article{padding:0;margin:0;width:auto;max-width:none}
 article{font:11.5pt/1.72 'Microsoft YaHei',sans-serif;color:#213445}
 .sheet{display:flow-root;--figure-height:149mm}
 .sheet+.sheet{break-before:page}
 .sheet:has(figure~figure){--figure-height:94mm}
 article :is(h1,h2,h3,h4,h5,h6){font-family:'Microsoft YaHei',sans-serif;line-height:1.42;color:#144468;text-align:left;break-after:avoid}
 article h1{font-size:25pt;border-top:4pt solid #154d71;padding-top:14pt;margin:0 0 6pt}
 article h1+p{font-size:14pt;margin:0 0 12pt;color:#476783}
 article h2{font-size:18pt;border-bottom:1.2pt solid #297595;padding:0 0 6pt;margin:14pt 0 12pt}
 article h3{font-size:14pt;margin:14pt 0 7pt}
 article h4,article h5{font-size:12pt;margin:11pt 0 5pt;color:#0c6870}
 article h6{font-size:11pt;margin:7pt 0 3pt}
 .sheet>:first-child{margin-top:0}
 .sheet>:last-child{margin-bottom:0}
 article p{margin:5pt 0;text-align:left;text-indent:0}
 article p.lead{font-size:10.3pt;color:#0e607a;letter-spacing:.35pt;margin-bottom:13pt}
 article :is(ul,ol){margin:6pt 0;padding-left:1.6em}
 article li{margin:2pt 0}
 article strong{color:#144468}
 article code{font-size:95%;font-family:Consolas,'Microsoft YaHei',sans-serif;color:#195570;overflow-wrap:anywhere}
 article pre{font-size:10pt;padding:7pt 10pt;background:#f2f7f9;white-space:pre-wrap}
 article .table{margin:8pt 0 11pt;overflow:visible}
 article table{font:10.4pt/1.52 'Microsoft YaHei',sans-serif;width:100%;border-collapse:collapse}
 article :is(th,td){border:0.55pt solid #adc2d0;padding:5pt 6pt;overflow-wrap:anywhere;word-break:normal;color:#203747}
 article th{background:#e2eef5;color:#17476a;font-weight:bold}
 article :is(td,th):first-child{min-width:5.2em}
 article tr:nth-child(even) td{background:#f5f9fb}
 article tr,figure{break-inside:avoid}
 figure{margin:7pt 0 12pt;text-align:center}
 figure .plate{display:block;border:0;padding:0}
 figure img{display:block;width:100%;height:auto;object-fit:contain;max-width:100%;max-height:min(var(--custom-height,200mm),var(--figure-height))}
 figcaption{font:10pt/1.54 'Microsoft YaHei',sans-serif;color:#456377;text-align:center;margin-top:6pt}
 .toc-print{display:block;margin-top:16pt}
 .toc-print a{display:flex;align-items:baseline;gap:9pt;margin:3pt 0;color:#254862;font-size:11pt}
 .toc-print a:after{content:"";flex:1;border-bottom:1px dotted #aac1ca}
 .toc-print b{order:1;font-size:10pt;color:#1b6780}
 .sheet.compact :is(h2,h3,h4,h5){margin-top:6pt;margin-bottom:3pt}
 .sheet.compact>:first-child{margin-top:0}
 .sheet.compact .table{margin:5pt 0}
 .sheet.compact :is(th,td){padding:3.6pt 5pt}
 .sheet.compact{font-size:11pt;line-height:1.62}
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
    chapters = []
    for number, section in enumerate(body, 1):
        for anchor, title_text in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>',section):
            chapters.append(f'<a href="#{anchor}">{title_text}<b>{number:02}</b></a>')
    contents = '<div class="toc-print"><h3>目录</h3>' + ''.join(chapters) + '</div>'
    body[0] = body[0].replace('</section>', contents + '</section>')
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
    args = parser.parse_args().paths
    paths=[normalize(v) for v in args] or [Path(n+'.md') for n in FILES.values()]
    for p in paths:publish(p)
    if not args:
        from process import publish_process
        publish_process()
