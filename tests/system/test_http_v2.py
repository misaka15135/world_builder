"""HTTP v2, real loopback, synthetic members, temporary files and no model traffic."""

import io
from collections import Counter
from types import SimpleNamespace
from urllib.parse import urlsplit
from zipfile import ZipFile

from tests.system.test_studio_http import Browser
from tests.system.test_studio_http import members as members
from wb.app import ROOT, Workbench, serve
from wb.common import decode

API = "/api/v2/"
SESSION = API + "session"
PROJECTS = API + "projects"
MEDIA = {"Content-Type": "application/zip"}


def published(client, count):
    code, contract = client.send(API + "openapi.json")
    assert code == 200
    paths = contract["paths"]
    assert len(paths) == 10 and all(p.startswith(API) for p in paths)
    operations = [op for verbs in paths.values() for op in verbs.values()]
    assert len({op["operationId"] for op in operations}) == len(operations) == count
    if count == 16:
        assert sorted(Counter(op["tags"][0] for op in operations).values()) == [4] * 4
    for op in operations:
        if op["operationId"] in {
            "project",
            "settings",
            "job",
            "decision",
            "skills",
            "assets",
            "sources",
        }:
            schema = op["requestBody"]["content"]["application/json"]["schema"]
            assert schema["discriminator"]["propertyName"] == "action"
            for variant in schema["oneOf"]:
                dto = variant["$ref"].rsplit("/", 1)[-1]
                assert (
                    contract["components"]["schemas"][dto]["additionalProperties"]
                    is False
                )
    return contract


def test_v2_session_and_legacy_projection(members):
    first, other, _, password = members
    client = Browser("http://" + first.host)
    info = client.call(SESSION)
    assert set(info) == {"studio", "hosts"}
    assert client.send(PROJECTS)[0] == 401
    assert client.send(SESSION, method="DELETE")[0] == 401
    assert (
        client.send(
            SESSION,
            dict(username="设计甲", password=password),
            Origin="https://wrong.example",
        )[0]
        == 403
    )
    client.token = client.call(SESSION, dict(username="设计甲", password=password))[
        "token"
    ]
    assert client.call(SESSION + "?info=true") == info
    assert client.context is None and client.send(PROJECTS)[0] == 409
    assert client.call(SESSION)["studio"]["username"] == "设计甲"
    assert client.context and first.send("/api/v1/session")[0] == 401
    contract = published(client, 16)
    content = contract["paths"][PROJECTS]["post"]["requestBody"]["content"]
    assert set(content) == {"application/zip", "application/json"}
    assert (
        "application/zip"
        in contract["paths"][API + "delivery"]["get"]["responses"]["200"]["content"]
    )
    assert client.send(SESSION, {}, method="DELETE")[0] == 400
    assert client.call(SESSION, method="DELETE") == {}
    assert client.send(SESSION)[0] == 401
    assert other.call(PROJECTS) == []


def test_v2_separate_commands_and_host_paths(members):
    client, _, _, _ = members
    client.call(PROJECTS, dict(action="new", name="current"))
    for path, payload in (
        ("projects", dict(action="new", name="other", write=True)),
        ("projects", dict(action="lease", write=1)),
        ("projects", dict(action="open", path="D:/foreign")),
        ("settings", dict(action="blender", path="foreign.exe")),
        ("settings", dict(action="attach")),
        ("settings", dict(action="model", model=[], key="fake-test-only")),
        ("sources", dict(action="import", share=False)),
        ("sources", dict(action="upload", title="empty.md", share=False)),
        ("skills", dict(action="verify", study={"unbounded": True})),
        (
            "assets",
            dict(
                action="make",
                tool="hanging_ring",
                parameters={"size": [1, 1, 1]},
                color="oak",
            ),
        ),
        ("jobs", dict(action="generate", text="test", target="x")),
        ("jobs", dict(action="edit", text="test")),
        ("jobs", dict(action="locate", target="x", text="test")),
        ("jobs", dict(action="confirm", id="job")),
        ("jobs", dict(action="start", study={})),
        ("scene", dict(action="accept", id="candidate")),
        ("scene", dict(action="stop", id="job")),
        ("delivery", dict(format="glb", overwrite=True)),
    ):
        code, body = client.send(API + path, payload)
        assert code == 422 and "fake-test-only" not in str(body), (path, payload)
    assert (
        client.send(PROJECTS, b'{"action":"lease","write":false,"write":true}')[0]
        == 400
    )
    assert client.send(API + "settings", dict(action="blender"))[0] == 409
    assert client.call(SESSION)["studio"]["writable"]


def test_v2_handoff_and_transfers(members):
    writer, reader, _, _ = members
    writer.call(PROJECTS, dict(action="example", id="demo"))
    stale = writer.context
    row = reader.call(PROJECTS)[0]
    reader.call(PROJECTS, dict(action="open", id=row["id"], write=False))
    assert reader.send(PROJECTS, dict(action="lease", write=True))[0] == 409
    body = dict(
        action="upload", title="sample.md", text="教学楼北侧设玻璃幕墙", share=False
    )
    assert reader.send(API + "sources", body)[0] == 409
    writer.call(API + "sources", body)
    assert reader.call(API + "sources", dict(action="search", query="玻璃幕墙"))["hits"]
    assert reader.call(API + "resources")["sources"] == ["sample.md"]
    writer.call(PROJECTS, dict(action="lease", write=False))
    assert stale != writer.context
    assert (
        writer.send(
            PROJECTS, dict(action="lease", write=True), **{"X-WB-Context": stale}
        )[0]
        == 409
    )
    assert (
        writer.send(PROJECTS, b"invalid", **{**MEDIA, "X-WB-Context": stale})[0] == 409
    )
    reader.call(PROJECTS, dict(action="lease", write=True))
    reader.call(API + "sources", dict(action="remove", title="sample.md"))
    assert not writer.call(API + "resources")["sources"]
    binary = writer.call(API + "delivery")
    with ZipFile(io.BytesIO(binary)) as z:
        base = decode(z.read("scene.wir.json"))["contentHash"]
    report = reader.call(API + "delivery", dict(format="glb"))
    assert report["download"].startswith(API + "delivery?key=")
    assert "downloadKey" not in report and "path" not in report
    assert reader.call(report["download"])[:4] == b"glTF"
    assert writer.send(report["download"])[0] == 409
    assert writer.send(PROJECTS, b"bad", **MEDIA)[0] == 409
    assert len(writer.call(PROJECTS)) == 1
    writer.call(PROJECTS, binary, **MEDIA)
    imported = writer.call(API + "scene")
    assert imported["base"]["contentHash"] == base
    assert (
        imported["studio"]["writable"] and imported["studio"]["projectId"] != row["id"]
    )


def test_v2_resources_and_three_distinct_creation_intents(members, monkeypatch):
    client, _, service, _ = members
    client.call(PROJECTS, dict(action="example", id="demo"))
    tools = API + "assets"
    client.call(
        tools,
        dict(action="make", tool="box", parameters={"size": [1, 2, 3]}, color="oak"),
    )
    entry = client.call(tools, dict(action="register", name="榉木柜体"))
    assert client.call(tools, dict(action="preview", asset=entry["id"]))["objects"]
    assert client.call(tools, dict(action="extract", target="lamp_02"))["objects"]
    jobs = service.sessions.lookup(client.token).workspace.jobs
    submitted = []

    def capture(projects, settings, args):
        submitted.append(args)
        return "demo"

    monkeypatch.setattr(jobs, "start", capture)
    for action, fields in (
        ("generate", {}),
        ("edit", {"target": "lamp_02", "component": "ring"}),
        ("locate", {"source": "previous"}),
    ):
        assert (
            client.call(API + "jobs", dict(action=action, text="change", **fields))
            == "demo"
        )
    ring = dict(ring_radius_m=0.3, tube_radius_m=0.04, drop_m=1.8, rib_count=6)
    assert client.call(API + "skills", dict(action="verify", study=ring)) == "demo"
    assert submitted == [
        {"text": "change"},
        {"text": "change", "target": "lamp_02", "component": "ring"},
        {"text": "change", "source": "previous", "locate": True},
        {"study": ring},
    ]


def test_desktop_uses_same_resources_without_studio_login_or_host_overrides(tmp_path):
    picker = SimpleNamespace(
        folder=lambda: tmp_path, document=lambda source: tmp_path / "doc.md"
    )
    app = Workbench(tmp_path / "home", picker)
    with serve(app, ROOT / "ui") as url:
        client = Browser(url)
        client.token = urlsplit(url).fragment
        contract = published(client, 12)
        assert contract["security"] == [{"LocalSession": []}]
        assert client.send(SESSION, dict(username="x", password="y"))[0] == 405
        assert client.call(SESSION)["open"] is False
        client.call(PROJECTS, dict(action="new", name="一号"))
        assert client.send(PROJECTS, dict(action="lease", write=True))[0] == 422
        assert client.send(PROJECTS, b"not accepted", **MEDIA)[0] == 415
        (tmp_path / "doc.md").write_text("desk", encoding="utf8")
        client.call(API + "sources", dict(action="import", share=False))
        assert client.call(API + "resources")["sources"] == ["doc.md"]
        # A C2.120 client and this client observe exactly the same workspace.
        assert (
            client.call("/api/v1/scene")["base"] == client.call(API + "scene")["base"]
        )
        assert client.context is None
