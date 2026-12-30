"""Creator workflow using the real HTTP contract with recorded-style model doubles."""

from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace

import pytest

from tests.system.test_http import Client
from tests.test_c2 import Replay
from wb.app import ROOT, Workbench, serve
from wb.common import digest
from wb.project import Project


@pytest.fixture
def creator(tmp_path):
    selections = iter([tmp_path / "home/研究室示例"])
    picker = SimpleNamespace(
        folder=lambda: next(selections, tmp_path),
    )
    app = Workbench(tmp_path / "home", picker)
    app.settings.model = Replay()
    app.settings.data["send"] = True
    with serve(app, ROOT / "ui") as url:
        client = Client(url)
        client.call("projects/examples", dict(id="demo"))
        yield client


def wait(client, *, plan=False):
    until = monotonic() + 30
    while monotonic() < until:
        status = client.call("jobs/current")
        if not status.get("running") or (plan and status["plan"]):
            return status
        sleep(0.05)
    pytest.fail("等待计划或终态超时")


def test_edit_accept_reopen_export(creator):
    user = creator
    before = user.call("scene")
    job = user.call(
        "jobs", dict(text="只把第二盏环灯半径改为 0.40 米", target="lamp_02")
    )
    current = wait(user, plan=True)
    assert current["id"] == job
    assert user.send("jobs/confirm", dict(id=job, choiceId="stale"))[0] == 409
    assert user.send("projects/open", {})[0] == 409
    assert user.send("settings/web", dict(value=True))[0] == 409
    assert user.send("jobs/stop", dict(id="other"))[0] == 409
    choice = dict(id=job, choiceId=current["plan"]["choiceId"])
    user.call("jobs/confirm", choice)
    assert user.send("jobs/confirm", choice)[0] == 409
    assert wait(user)["result"]
    after = user.call("scene")
    assert after["candidate"]["changes"] == ["lamp_02"]
    assert user.call("scene?candidate=false")["base"] == before["base"]
    assert user.send("projects/examples", dict(id="demo"))[0] == 409
    cmd = dict(id=after["candidate"]["id"], base=before["base"])
    assert (
        user.send("candidates/accept", dict(cmd, base=dict(cmd["base"], revision=999)))[
            0
        ]
        == 409
    )
    base = user.call("candidates/accept", cmd)
    assert user.call("candidates/accept", cmd) == base
    user.call("projects/open", {})
    assert user.call("scene")["base"] == base
    assert base["revision"] == before["base"]["revision"] + 1
    for fmt in ("glb", "obj"):
        report = user.call("exports", dict(format=fmt))
        path = Path(report["path"])
        assert (
            report["source"] == base
            and report["verified"]
            and report["sha256"] == digest(path.read_bytes())
            and report["bytes"] == path.stat().st_size
            and 0 <= report["conversionMs"] <= report["deliveryMs"]
            and report["sourceReadMs"] >= 0
            and report["writeAndVerifyMs"] >= 0
        )
        assert user.call("exports", dict(format=fmt))["existing"] == str(path)
        path.write_bytes(b"external update")
        assert user.send("exports", dict(format=fmt, overwrite=True))[0] == 409
        assert path.read_bytes() == b"external update"
        assert user.send("exports", dict(format=fmt, overwrite=True))[0] == 409
    assert Project(before["path"]).base == base


def test_revoke_waiting_job(creator):
    user = creator
    before = user.call("scene")
    user.call("jobs", dict(text="修改灯半径", target="lamp_02"))
    assert wait(user, plan=True)["plan"]
    user.call("settings/revoke", {})
    assert wait(user)["report"]["cancelled"]
    assert user.send("jobs", dict(text="重试"))[0] == 409
    after = user.call("scene")
    assert (
        after["base"] == before["base"]
        and not after["candidate"]
        and not after["cfg"]["send"]
    )
