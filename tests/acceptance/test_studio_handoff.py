"""HTTP v2 author-to-reviewer handoff. Only the model reply is simulated."""

from time import monotonic, sleep

import pytest

from tests.system.test_studio_http import members as members
from tests.test_c2 import Replay
from wb.common import digest


def wait_for(browser, key):
    end = monotonic() + 30
    while monotonic() < end:
        status = browser.call("/api/v2/jobs")
        if status.get(key):
            return status[key]
        if not status.get("running"):
            break
        sleep(0.05)
    pytest.fail(f"未到达预期状态 {key}")


def test_two_accounts_from_model_plan_to_delivery(members):
    author, reviewer, service, _ = members
    author.call("/api/v2/projects", dict(action="example", id="demo"))
    session = service.sessions.lookup(author.token).workspace
    session.settings.model = Replay()
    session.settings.data["send"] = True
    version = author.call("/api/v2/scene")["base"]
    project = reviewer.call("/api/v2/projects")[0]
    reviewer.call(
        "/api/v2/projects", dict(action="open", id=project["id"], write=False)
    )
    job = author.call(
        "/api/v2/jobs",
        dict(action="edit", text="只把第二盏环灯半径改为 0.40 米", target="lamp_02"),
    )
    plan = wait_for(author, "plan")
    confirm = dict(action="confirm", id=job, choiceId=plan["choiceId"])
    assert reviewer.send("/api/v2/jobs", confirm)[0] == 409
    assert (
        author.send("/api/v2/jobs", dict(action="confirm", id=job, choiceId="stale"))[0]
        == 409
    )
    assert author.send("/api/v2/projects", dict(action="lease", write=False))[0] == 409
    author.call("/api/v2/jobs", confirm)
    assert author.send("/api/v2/jobs", confirm)[0] == 409
    assert wait_for(author, "result")
    offer = author.call("/api/v2/scene")["candidate"]
    assert offer["changes"] == ["lamp_02"]
    assert reviewer.call("/api/v2/scene")["base"] == version
    decision = dict(action="accept", id=offer["id"], base=version)
    result = author.call("/api/v2/scene", decision)
    assert author.call("/api/v2/scene", decision) == result
    assert result["revision"] == version["revision"] + 1
    author.call("/api/v2/projects", dict(action="lease", write=False))
    reviewer.call("/api/v2/projects", dict(action="lease", write=True))
    assert reviewer.call("/api/v2/scene")["base"] == result
    assert (
        author.send("/api/v2/jobs", dict(action="generate", text="继续修改"))[0] == 409
    )
    report = reviewer.call("/api/v2/delivery", dict(format="glb"))
    assert report["verified"] and report["source"] == result
    assert digest(reviewer.call(report["download"])) == report["sha256"]
    assert author.send(report["download"])[0] == 409
