"""Print-safe vector models. Coordinates below are layout pixels, not WIR geometry."""

import base64
import re
from html import escape

from markdown_it import MarkdownIt

from .models import SRC, read, split

MD = MarkdownIt("commonmark", {"html": True}).enable("table")


def e(s):
    return escape(str(s))


def table(head, rows, kind=""):
    def row(cells, tag="td"):
        return "<tr>" + "".join(f"<{tag}>{e(x)}</{tag}>" for x in cells) + "</tr>"

    return (
        f'<table class="{kind}"><thead>{row(head, "th")}</thead><tbody>'
        + "".join(row(x) for x in rows)
        + "</tbody></table>"
    )


def note(label, value, warning=False):
    return f'<div class="note {"warn" if warning else ""}"><strong>{e(label)}　</strong>{e(value)}</div>'


def cards(rows):
    return (
        '<div class="row">'
        + "".join(
            f'<div class="card"><b>{e(name)}</b>{e(info)}</div>' for name, info in rows
        )
        + "</div>"
    )


def figure(caption, content):
    return f"<figure>{content}<figcaption>{e(caption)}</figcaption></figure>"


def lane(caption, steps):
    return figure(
        caption,
        '<div class="lane">'
        + "<b>→</b>".join(f"<span>{e(x)}</span>" for x in steps)
        + "</div>",
    )


def bodypage(title, content, toc=None, tag="", fixed=False):
    top = f'<div class="eyebrow">{e(tag)}</div>' if tag else ""
    return (
        f'<article class="{"fixed" if fixed else ""}" data-toc="{e(title if toc is None else toc)}"><div class="block small">{top}<h2>{e(title)}</h2>{content}</div></article>'
        if fixed
        else f'<article data-toc="{e(title if toc is None else toc)}">{top}<h2>{e(title)}</h2>{content}</article>'
    )


def md(src):
    s = MD.render(src.strip())

    def screenshot(m):
        data = base64.b64encode((SRC / m[1]).read_bytes()).decode()
        return figure(m[2], f'<img alt="{e(m[2])}" src="data:image/png;base64,{data}">')

    s = re.sub(r'<p><img src="(screens/[^"]+)" alt="([^"]*)" /?></p>', screenshot, s)
    s = re.sub(r'<a href="(?!https?:|#)[^"]+">(.*?)</a>', r"<span>\1</span>", s)
    return s


def chapters(file, tag="", prefix="", extra=None):
    text = read(SRC / file)
    sections = split(text)
    intro = re.sub(r"(?m)^# .+\n", "", text.split("\n## ")[0]).strip()
    for i, (title, src) in enumerate(sections):
        content = md((intro + "\n\n" if i == 0 else "") + src)
        if extra:
            content = extra(i, title, content)
        yield bodypage(prefix + title, content, tag=tag)


def svg(h, shapes, w=660):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" style="height:auto" font-family="Microsoft YaHei, sans-serif">{shapes}</svg>'


def rect(x, y, w, h, fill="#eef6f5", r=4, line="#a6c8c6"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{line}"/>'


def line(x, y, x2, y2, dash=False, arrow=True):
    style = 'stroke-dasharray="5 4"' if dash else ""
    sign = 1 if x2 > x else -1
    head = f'<path d="M{x2} {y2}l{-8 * sign} -4v8z" fill="#387672"/>' if arrow else ""
    return (
        f'<path d="M{x} {y}L{x2} {y2}" fill="none" stroke="#5d8d8a" stroke-width="1.4" {style}/>'
        + head
    )


def text(x, y, txt, size=13, fill="#183747", bold=False, limit=0):
    length = sum(1 if ord(c) > 255 else 0.57 for c in str(txt))
    if limit and length * size > limit:
        size = round(limit / length, 2)
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{600 if bold else 400}" text-anchor="middle">{e(txt)}</text>'


def sequence(c):
    shapes = ""
    xs = [80, 246, 414, 580]
    for x, who in zip(xs, [c.actor, c.view, c.control, c.entity]):
        shapes += rect(x - 76, 2, 152, 36) + text(x, 25, who, bold=True, limit=144)
        shapes += line(x, 38, x, 293, True, False)
    for i, (a, b) in enumerate([(0, 1), (1, 2), (2, 3), (3, 2), (2, 0)]):
        x, y = xs[a], xs[b]
        top = 80 + i * 49
        shapes += line(x, top, y, top, i >= 3)
        mid = (x + y) / 2
        shapes += rect(mid - 105, top - 27, 210, 21, "white", 0, "none")
        shapes += text(mid, top - 10, f"{i + 1}  {c.messages[i]}", size=13, limit=207)
    return figure(
        f"图 {c.number}.3　协作顺序。实线表示请求，虚线表示返回或通知。",
        svg(302, shapes),
    )


def goals(cases):
    shape = rect(151, 3, 502, 565, "#f5f8fa", 8, "#8babbb") + text(
        402, 32, "World Builder　/　工作室与桌面", 15, bold=True
    )
    actors = [
        "创作者",
        "编辑者",
        "资源维护者",
        "交付与审查人员",
        "协作成员",
        "主机管理员",
    ]
    nums = [
        (1, 7),
        (4, 8, 12, 18),
        (5, 6, 9, 20),
        (3, 10, 16, 19),
        (2, 13, 14, 15),
        (11, 17),
    ]
    for i, (who, ids) in enumerate(zip(actors, nums)):
        y = 86 + i * 89
        shape += f'<g stroke="#126a66" fill="none" stroke-width="1.7"><circle cx="72" cy="{y - 21}" r="7"/><path d="M72 {y - 14}v20m-14 -12h28m-14 12l-11 11m11 -11l11 11"/></g>'
        shape += text(72, y + 34, who, 12, bold=True)
        shape += line(91, y - 6, 172, y - 6, False, False)
        for j, k in enumerate(ids):
            x = 288 + 238 * (j % 2)
            yy = y - (6 if len(ids) == 2 else 24) + 39 * (j // 2)
            c = cases[k - 1]
            shape += f'<ellipse cx="{x}" cy="{yy}" rx="114" ry="17" stroke="#5b9895" fill="white"/>'
            shape += text(x, yy + 4, c.code + " " + c.name, 12, limit=204)
    return figure(
        "图 5.1　按主要工作分组的目标索引。角色与每行相关，多角色可共用同一用例。账号与部署管理仅由主机管理员执行。",
        svg(576, shape),
    )


def cover_art():
    # Axonometric building groups, drawn from a common oblique grid.
    def p(x, y, h=0):
        return (330 + 33 * (x - y), 54 + 15 * (x + y) - h)

    def path(ps, fill="none", stroke="#336477"):
        d = " ".join(f"{x},{y}" for x, y in ps)
        return f'<polygon points="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1.1"/>'

    shapes = ""
    for x in range(10):
        for y in range(10):
            shapes += path([p(x, y), p(x + 1, y), p(x + 1, y + 1), p(x, y + 1)])
    for x, y, w, l, h in [
        (1, 2, 2, 1, 49),
        (4, 1, 1, 2, 107),
        (6, 2, 2, 2, 42),
        (1, 5, 2, 3, 30),
        (4, 4, 1.6, 2, 128),
        (6, 5, 1, 1, 78),
        (4, 7, 2, 1, 46),
        (7, 7, 2, 1, 27),
    ]:
        a, b, c, d = [
            p(u, v) for u, v in ((x, y), (x + w, y), (x + w, y + l), (x, y + l))
        ]
        lift = lambda q, z: (q[0], q[1] - z)
        for left, right, color in [(d, c, "#194655"), (c, b, "#126364")]:
            shapes += path(
                [left, right, lift(right, h), lift(left, h)], color, "#80d7cf"
            )
            for z in range(10, h - 4, 10):
                shapes += path([lift(left, z), lift(right, z)], stroke="#519795")
        shapes += path([lift(q, h) for q in [a, b, c, d]], "#61c9bd", "#94e2d8")
    return svg(360, shapes)
