"""Deterministic boundary and substitution checks for the application layer."""

import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from tools.api_contract import documents
from wb import model
from wb.app import ROOT, Workbench
from wb.application.settings import Settings
from wb.common import Invalid
from wb.http.contracts import Draft, Start
from wb.model import ModelClient


def test_layer_dependencies():
    forbidden = {"fastapi", "uvicorn", "webview", "tkinter", "wb.http", "wb.app"}
    for file in (ROOT / "wb/application").glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text("utf8"))):
            if isinstance(node, ast.Import):
                assert not forbidden.intersection(alias.name for alias in node.names), (
                    file
                )
            if isinstance(node, ast.ImportFrom):
                assert node.module not in forbidden | {"http.api", "app"}, file
    for file in (ROOT / "ui").rglob("*.js"):
        if file.name != "app.bundle.js":
            assert "pywebview" not in file.read_text("utf8"), file


def test_published_contract():
    for name, data in documents().items():
        assert json.loads((ROOT / name).read_text("utf8")) == data


@pytest.mark.parametrize(
    "args",
    [
        {"text": ""},
        {"text": "x" * 4001},
        {"text": "x", "source": "stale"},
        {"study": {}, "text": "x"},
        {"target": "x", "text": "x", "path": "y"},
    ],
)
def test_invalid_start(args):
    with pytest.raises(ValidationError):
        Start(**args)


def test_source_exclusive():
    assert Start(text="画" * 4000).text.endswith("画")
    assert Draft(skill="x", trial="candidate").trial
    with pytest.raises(ValidationError):
        Draft(target="x", asset="y")


def test_confirmation_is_single_use(tmp_path):
    app = Workbench(tmp_path)
    controller = app.jobs
    controller.flow = SimpleNamespace(run=SimpleNamespace(id="running"))
    controller.plan = dict(kind="recovery", options={"keep": "保留"}, choiceId="round")
    payload = dict(id="running", choiceId="round", choice="keep")
    for invalid in [
        dict(choice="other"),
        dict(choiceId="old"),
        dict(id="other"),
        dict(revision={}),
    ]:
        with pytest.raises(Invalid):
            controller.confirm(**{**payload, **invalid})
        assert not controller.gate.is_set()
    controller.confirm(**payload)
    assert controller.gate.is_set() and controller.answer == "keep"
    with pytest.raises(Invalid):
        controller.confirm(**payload)


@pytest.mark.parametrize(
    "bad",
    [
        "https://host.example",
        "user@host.example",
        "localhost",
        "a.com/abc",
        "a.com:122",
    ],
)
def test_hostname_only(bad):
    with pytest.raises(Invalid):
        ModelClient(host=bad)


def test_provider_credential_isolation(monkeypatch, tmp_path):
    seen = []

    class LocalReply:
        status = 200

        def __init__(self, host, timeout):
            self.host = host

        def request(self, method, path, body, headers):
            seen.append((self.host, path, json.loads(body), headers["Authorization"]))

        def getresponse(self):
            return self

        def close(self):
            pass

        def read(self, n):
            return b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}'

    monkeypatch.setattr(model.http.client, "HTTPSConnection", LocalReply)
    monkeypatch.setattr(model, "credential", lambda ref: "fixture-" + ref)
    for client in (ModelClient(), ModelClient("family/model", host="CUSTOM.example")):
        with pytest.raises(Invalid):
            client.request("A", "build", "", {}, {})
    first, second = seen
    assert (
        first[0:2] == ("api.deepseek.com", "/chat/completions")
        and "thinking" in first[2]
    )
    assert (
        second[0:2] == ("custom.example", "/v1/chat/completions")
        and "thinking" not in second[2]
    )
    assert first[3] != second[3]
    settings = Settings(tmp_path)
    settings.data.update(send=True, vision=True)
    settings.revoke()
    assert not Settings(tmp_path).data["vision"] and not settings.data["send"]
    assert "fixture-" not in settings.path.read_text("utf8")


def test_dialog_cancel_and_missing_library(tmp_path, monkeypatch):
    picker = SimpleNamespace(folder=lambda: None, document=lambda **_: None)
    app = Workbench(tmp_path, picker)
    assert app.create("new") is None and app.open() is None
    with pytest.raises(Invalid):
        app.create("../outside")

    def fail(_):
        raise Invalid("库损坏")

    monkeypatch.setattr("wb.application.projects.Library", fail)
    assert "项目库停用" in app.projects.open(Path(tmp_path) / "new", True)
    assert not app.state()["objects"]
    with pytest.raises(Invalid):
        app.knowledge.list_items()
