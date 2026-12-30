"""Knowledge, evidence and immutable named assets in one managed directory."""

import http.client
import ipaddress
import re
import socket
import sqlite3
import threading
import weakref
from copy import deepcopy
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .common import (
    AXES,
    UNITS,
    Invalid,
    atomic,
    canonical,
    decode,
    digest,
    inside,
    require,
    uid,
    vector,
)
from .geometry import PALETTE, Asset, check_input, measurements, validate_mesh
from .model import safe_text


def now():
    return datetime.now(timezone.utc).isoformat()


FEATURES = {
    "黄铜": r"黄铜|\bbrass\b",
    "环形": r"环形|环灯|圆环|轮形|\b(?:circular|wheel|hoop|ring|annular)\b",
    "吊灯": r"吊灯|吊挂|悬挂|环灯|\b(?:chandeliers?|hanging lamps?|pendant)\b",
    "高度": r"高度|下垂|离地|距地|\b(?:height|drop)\b",
    "直径": r"直径|\bdiameter\b",
    "半径": r"半径|\bradius\b",
    "宽度": r"宽度|净宽|\bwidth\b",
    "长度": r"长度|\blength\b",
    "间距": r"间距|\bspacing\b",
}
# Search an allowlisted public subject index. Only fixed article slugs leave the process.
ARCHITECTURE = tuple(
    """Vernacular_architecture Gothic_architecture Romanesque_architecture Renaissance_architecture Baroque_architecture Art_Nouveau Art_Deco Brutalist_architecture Modern_architecture Islamic_architecture Moorish_architecture Ottoman_architecture Byzantine_architecture Ancient_Egyptian_architecture Ancient_Greek_architecture Ancient_Roman_architecture Japanese_architecture Chinese_architecture Architecture_of_India Architecture_of_Bhutan Tibetan_architecture Architecture_of_Indonesia Architecture_of_the_Inca_Empire Sudano-Sahelian_architecture Adobe Timber_framing Stilt_house Longhouse Hanok Pagoda Cathedral Castle City_wall Bazaar Market_square Urban_planning Garden_city_movement Canal Harbor""".split()
)
INDEX = {
    "Chandelier": ["吊灯", "黄铜", "环形"],
    "Wheel_chandelier": ["环形", "吊灯"],
    "Brass": ["黄铜"],
}
BUILTIN = "书架由侧板、背板及数层搁板组成。常用材质有橡木、胡桃木。\n\n桌与椅必须留出通行空间。"


def terms(query):
    hits = [k for k, v in FEATURES.items() if re.search(v, query, re.I)]
    # Keep qualifiers, quantities and units even if the subject was recognized.
    if not hits:
        return query.strip().split()
    rest = query
    for k in hits:
        rest = re.sub(FEATURES[k], " ", rest, flags=re.I)
    words = re.split(r"[的，、。？：,?：;；\s]+", rest)
    return list(dict.fromkeys(hits + [w for w in words if w]))


def matches(text, k):
    return bool(re.search(FEATURES.get(k, re.escape(k)), text, re.I))


def check_references(lib, references, web=None):
    """Validate the current source, including send rights on each model request."""
    with lib.lock:
        for ref in references:
            if ref.get("origin") == "builtin":
                continue
            if "url" in ref:
                require(web is None or web.allowed(), "网页许可已撤回，请重新检索")
                continue
            chunk = lib.chunks.get(ref["id"])
            require(
                chunk
                and chunk["text"] == ref["text"]
                and chunk["version"] == ref["version"],
                "资料依据失效，请恢复对应版本或重新核对依据",
            )
            if web is not None:
                require(
                    chunk["share"], "资料外发许可已撤回，已停止引用，请重新核对依据"
                )


def check_skill(lib, item):
    refs = item["sources"]
    require(
        item["toolVersion"] == "1.0"
        and item["rules"]["tool"] == "hanging_ring"
        and set(refs) == {"黄铜", "环形", "吊灯"}
        and item["rules"]["citations"] == {key: ref["id"] for key, ref in refs.items()}
        and all(matches(ref["text"], key) for key, ref in refs.items()),
        "技能依据或工具版本不符，请核对资料",
    )
    check_references(lib, refs.values())


def check_trial(lib, key, receipt):
    parameters = receipt["parameters"]
    check_input("hanging_ring", parameters)
    require(digest(canonical(parameters)) == key, "试样参数与回执不符")
    try:
        asset = lib.load_sample(receipt)
    except (OSError, ValueError) as exc:
        raise Invalid("试样证据缺失或损坏，请恢复对应样件") from exc
    actual = measurements(asset.mesh, "hanging_ring", parameters)
    require(
        all(receipt["measurements"].get(k) == v for k, v in actual.items()),
        "试样实测与回执不符，请重新核对样件",
    )
    return asset


class WebSearch:
    def __init__(self, allowed):
        self.allowed = allowed
        self.pages = 0
        self.started = False

    def read(self, url):
        for _ in range(3):
            parsed = urlsplit(url)
            host = parsed.netloc
            require(
                self.allowed()
                and parsed.scheme == "https"
                and host == "en.wikipedia.org"
                and parsed.path in {"/wiki/" + k for k in (*INDEX, *ARCHITECTURE)}
                and not parsed.query,
                "网页目标或授权无效",
            )
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            ips = [ipaddress.ip_address(a[4][0]) for a in addresses]
            # A synthetic benchmarking address is never a valid destination.
            # On a fake-IP resolver, obtain a separate public A record over TLS.
            if ips and any(
                addr in ipaddress.ip_network("198.18.0.0/15") for addr in ips
            ):
                require(self.allowed(), "网页授权已撤回")
                dns = http.client.HTTPSConnection("8.8.8.8", timeout=5)
                try:
                    dns.request(
                        "GET",
                        "/resolve?name=en.wikipedia.org&type=A",
                        headers={"Accept": "application/dns-json"},
                    )
                    reply = decode(dns.getresponse().read(16000))
                    ips = [
                        ipaddress.ip_address(a["data"])
                        for a in reply.get("Answer", [])
                        if a["type"] == 1
                    ]
                finally:
                    dns.close()
            require(ips and all(a.is_global for a in ips), "拒绝非公开地址")
            c = http.client.HTTPSConnection(host, timeout=10)
            # Pin the checked public address while retaining hostname certificate checks.
            ip = str(ips[0])
            c._create_connection = lambda addr, *a, ip=ip, **kw: (
                socket.create_connection((ip, 443), timeout=10)
            )
            try:
                require(self.allowed(), "网页授权已撤回")
                c.request(
                    "GET",
                    parsed.path,
                    headers={
                        "User-Agent": "WorldBuilderC2/1.0 (local educational workbench)"
                    },
                )
                response = c.getresponse()
                if response.status in (301, 302, 303, 307, 308):
                    url = urljoin(url, response.getheader("Location"))
                    continue
                require(
                    response.status == 200
                    and response.headers.get_content_type() == "text/html",
                    "无法读取公开正文",
                )
                raw = response.read(2500001)
                require(len(raw) <= 2500000 and self.allowed(), "网页过大或授权已撤回")
                dom = BeautifulSoup(raw, "html.parser")
                for e in dom.select("script,style,noscript,sup,nav,aside"):
                    e.decompose()
                return (
                    url,
                    dom.title.get_text(strip=True),
                    [p.get_text(" ", strip=True) for p in dom.select("p")],
                )
            finally:
                c.close()
        raise ValueError("重定向过多")

    def search(self, missing, topics=()):
        require(not self.started and self.allowed(), "本次检索未获授权或轮次已用完")
        self.started = True
        seen = set()
        for slug, tags in INDEX.items():
            if not missing.intersection(tags) and not set(topics).intersection(tags):
                continue
            if not self.allowed() or self.pages >= 3:
                continue
            self.pages += 1
            try:
                url, title, paras = self.read("https://en.wikipedia.org/wiki/" + slug)
            except (OSError, ValueError, http.client.HTTPException):
                continue
            if url in seen:
                continue
            seen.add(url)
            for n, para in enumerate(paras, 1):
                for sentence in re.split(r"(?<=[.!?])\s+", para):
                    hit = [t for t in missing if matches(sentence, t)]
                    if not hit:
                        continue
                    excerpt = sentence[:400]
                    hit = [t for t in hit if matches(excerpt, t)]
                    if hit:
                        yield dict(
                            title=title,
                            url=url,
                            paragraph=n,
                            text=excerpt,
                            features=hit,
                            at=now(),
                            license="Wikipedia CC BY-SA，限必要摘录",
                        )
                        missing.difference_update(hit)
                if not missing:
                    return


class Library:
    def __init__(self, project=None, *, directory=None):
        require((project is None) != (directory is None), "请指定一个资源目录")
        self.root = inside(
            project.file.root if directory is None else directory, "library"
        )
        self.root.mkdir(exist_ok=True)
        self.file = inside(self.root, "records.json")
        self.lock = threading.RLock()
        if self.file.exists():
            self.data = decode(self.file.read_bytes())
            require(self.data["version"] == "C2", "项目库版本不符")
        else:
            self.data = dict(
                version="C2",
                units=UNITS,
                axes=AXES,
                web=False,
                sources={},
                skills={},
                assets={},
            )
        self.index = sqlite3.connect(":memory:", check_same_thread=False)
        self._release = weakref.finalize(self, self.index.close)
        try:
            self.reindex()
        except Exception:
            self.close()
            raise

    def close(self):
        with self.lock:
            self._release()

    def save(self):
        with self.lock:
            atomic(self.file, canonical(self.data))

    def allow_web(self, value):
        with self.lock:
            previous = self.data["web"]
            self.data["web"] = value
            try:
                self.save()
            except Exception:
                self.data["web"] = previous
                raise

    def reindex(self):
        db = self.index
        db.execute("CREATE TABLE IF NOT EXISTS chunks (id TEXT, body TEXT)")
        db.execute("DELETE FROM chunks")
        self.chunks = {}
        docs = {
            "内置构件": dict(body=BUILTIN, share=True, version="C2"),
            **self.data["sources"],
        }
        for title, doc in docs.items():
            for n, paragraph in enumerate(re.split(r"\n\s*\n|\n(?=#)", doc["body"]), 1):
                for offset in range(0, len(paragraph), 450):
                    text = paragraph[offset : offset + 450].strip()
                    if not text:
                        continue
                    ref = digest(canonical([title, doc["version"], n, offset, text]))[
                        :18
                    ]
                    self.chunks[ref] = dict(
                        id=ref,
                        title=title,
                        paragraph=n,
                        offset=offset,
                        text=text,
                        share=doc["share"],
                        version=doc["version"],
                    )
                    db.execute("INSERT INTO chunks VALUES (?,?)", (ref, text))
        db.commit()

    def source(self, title, text=None, share=False):
        require(title and title != "内置构件", "资料名称不合法")
        with self.lock:
            before = self.data["sources"]
            sources = before.copy()
            if text is None:
                sources.pop(title)
            else:
                require(0 < len(text.strip()) <= 1000000, "资料为空或超过一百万字符")
                sources[safe_text(title)] = dict(
                    body=safe_text(text),
                    share=share,
                    version=digest(text.encode())[:12],
                    at=now(),
                )
            self.data["sources"] = sources
            try:
                self.reindex()
                self.save()
            except Exception:
                self.data["sources"] = before
                self.reindex()
                raise

    def search(self, query, web=None, shared=False):
        features = terms(query)
        missing = set(features)
        require(missing, "请输入特征")
        found = []
        seen = set()
        with self.lock:
            require(self._release.alive, "资源库已关闭")
            for ref, body in self.index.execute(
                "SELECT id,body FROM chunks ORDER BY rowid"
            ):
                c = self.chunks[ref]
                if body in seen or shared and not c["share"]:
                    continue
                tags = [k for k in features if matches(body, k)]
                if not tags:
                    continue
                seen.add(body)
                found.append(dict(c, features=tags))
                missing.difference_update(tags)
        if missing and web and web.allowed():
            for c in web.search(missing, features):
                found.append(dict(c, id=digest(canonical(c))[:18], share=True))
        return dict(hits=found, missing=sorted(missing))

    def record(self, key, item, asset=None, active=lambda: True, sample=None):
        with self.lock:
            require(active(), "任务取消")
            previous = self.data[key]
            old = previous.get(item["id"])
            item = deepcopy(item)
            if key == "skills" and old and sample:
                # A trial may finish after another workspace has verified a
                # different parameter set or disabled this skill. Never lose
                # the first receipt or silently reactivate the skill.
                require(old["enabled"], "技能已停用，未登记迟到的试样")
                require(
                    all(
                        old.get(k) == item.get(k)
                        for k in ("version", "toolVersion", "rules")
                    ),
                    "技能规则已更新，请按新版本重新试做",
                )
                verified = old["verified"].copy()
                for trial, receipt in item["verified"].items():
                    require(
                        trial not in verified or verified[trial] == receipt,
                        "该参数已验证，请复用已有试样",
                    )
                    verified[trial] = receipt
                item = dict(old, verified=verified)
            if sample:
                require(re.fullmatch("[0-9a-f]{64}", sample.id), "样件摘要无效")
                path = inside(self.root, "samples/" + sample.id + ".json")
                if not path.exists():
                    atomic(path, sample.data, replace=False)
                require(digest(path.read_bytes()) == sample.id, "样件证据损坏")
            if asset:
                from .parametric.kit import COLORS

                require(
                    re.fullmatch("[0-9a-f]{64}", asset.id)
                    and item["assetRef"] == asset.id,
                    "资产摘要无效",
                )
                palette = (
                    COLORS
                    if asset.tool.startswith(("showcase.", "compose.", "game."))
                    else PALETTE
                )
                if item.get("materials"):
                    require(
                        {m["id"] for m in item["materials"]} == set(item["slots"]),
                        "命名资产材质不完整",
                    )
                else:
                    require(all(k in palette for k in item["slots"]), "未知材质")
                validate_mesh(asset.mesh, len(item["slots"]))
                path = inside(self.root, asset.id + ".json")
                if not path.exists():
                    atomic(path, asset.data, replace=False)
                require(digest(path.read_bytes()) == asset.id, "库资产损坏")
            require(active(), "任务取消")
            # Iterators in an active creation flow retain the earlier catalog.
            self.data[key] = previous | {item["id"]: item}
            try:
                self.save()
            except Exception:
                self.data[key] = previous
                raise

    def register(self, name, a, slots, kind, *, materials=None, textures=None):
        require(name.strip() and len(name) < 100, "请填写资产名称")
        static = a.tool.startswith(("showcase.", "compose.", "game."))
        if static:
            require(
                vector(a.parameters.get("size"), 3, 0.000001, 120)
                and kind not in ("wall", "floor", "group", "hanging_lamp")
                and not a.mesh.get("thin"),
                "仅支持独立放置的实体，单轴不得超过 120 米",
            )
        item = dict(
            id=uid(),
            name=safe_text(name.strip()),
            assetRef=a.id,
            tool=a.tool,
            version=a.version,
            parameters=a.parameters,
            slots=slots,
            kind=kind,
            origin="挂点" if kind == "hanging_lamp" else "底面中心",
            placement="ceiling" if kind == "hanging_lamp" else "base",
            scope="局部固定网格",
        )
        with self.lock:
            if materials:
                item["materials"] = deepcopy(materials)
            if textures:
                item["textures"] = {}
                for key, texture in textures.items():
                    meta = texture.record()
                    require(
                        meta["id"] == key
                        and meta["version"] == "SurfaceMap-1"
                        and digest(texture.data) == key,
                        "样件贴图损坏或格式不支持",
                    )
                    path = inside(self.root, "textures/" + key)
                    if not path.exists():
                        atomic(path, texture.data, replace=False)
                    require(digest(path.read_bytes()) == key, "库贴图摘要不符")
                    item["textures"][key] = deepcopy(meta)
            self.record("assets", item, a)
        return item

    def load_textures(self, item):
        from .project import Texture

        textures = {}
        for ref, meta in item.get("textures", {}).items():
            require(
                re.fullmatch("[0-9a-f]{64}", ref)
                and meta["id"] == ref
                and meta["version"] == "SurfaceMap-1"
                and meta["path"]
                in ("assets/" + ref + ".png", "assets/" + ref + ".jpg"),
                "库贴图引用无效",
            )
            data = inside(self.root, "textures/" + ref).read_bytes()
            require(
                digest(data) == ref and len(data) == meta["bytes"], "库贴图摘要不符"
            )
            textures[ref] = Texture(data, deepcopy(meta))
        return textures

    def load_asset(self, item):
        k = item["assetRef"]
        require(re.fullmatch("[0-9a-f]{64}", k), "资产摘要无效")
        data = inside(self.root, k + ".json").read_bytes()
        require(digest(data) == k, "资产库摘要不符")
        return Asset(
            decode(data), item["tool"], deepcopy(item["parameters"]), item["version"]
        )

    def load_sample(self, evidence):
        ref = evidence["asset"]
        require(re.fullmatch("[0-9a-f]{64}", ref), "样件摘要无效")
        data = inside(self.root, "samples/" + ref + ".json").read_bytes()
        require(digest(data) == ref, "样件证据损坏")
        return Asset(decode(data), "hanging_ring", deepcopy(evidence["parameters"]))
