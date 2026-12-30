"""UC01 / HTTP v2 desktop Chrome and temporary studio. No model traffic.

Run after npm run build. Use --blender for the real 1 m gauge (WIR-C2, ENU).
The default builder only simulates the detection result, not geometry.
"""

import argparse
import json
import secrets
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from tests.test_c2 import Replay
from wb import VERSION
from wb.app import ROOT
from wb.application.identity import Accounts
from wb.application.studio import Studio
from wb.geometry import BlenderBuilder, detect
from wb.http.server import serve
from wb.model import ModelClient


def synthetic_reply(self, role, action, guide, context, receipt):
    assert role == "连接检测"
    if action == "inspect_space":
        return {"object_id": "gauge"}
    assert action == "propose"
    return context


class WaitingModel(Replay):
    def __init__(self):
        self.started = Event()
        self.release = Event()

    def request(self, *args):
        self.started.set()
        assert self.release.wait(timeout=20)
        return super().request(*args)


def exercise(page, url, studio, password):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(12000)
    page.goto(url)
    page.fill("#studioUser", "Lin")
    page.fill("#studioPassword", password)
    page.click("#studioLogin button")
    page.click("#personalSettings")
    expect(page.locator("#web")).to_have_count(0)
    expect(page.locator("#key")).to_have_value("")
    expect(page.locator("#settingsStatus")).to_contain_text("Blender 已配置，待检测")
    page.click("#testModel")
    expect(page.locator("#settingsStatus")).to_contain_text("已连接 · 外发已关闭")
    page.click("#cube")
    expect(page.locator("#settingsStatus")).to_contain_text("Blender 已验证")
    expect(page.locator("#cubeResult")).to_contain_text("sizeM")
    expect(page.locator("#testResult")).to_contain_text("measured_mm")
    page.click("#backToProjects")
    expect(page.locator("#content")).to_contain_text("Blender 已验证")
    page.click("#content summary")
    page.click("#demo")
    expect(page.locator("#connection")).to_contain_text("已连接 · 外发已关闭")
    expect(page.locator("#build")).to_contain_text("Blender 已验证")
    member = next(iter(studio.sessions.tickets.values())).member
    workspace = member.workspace
    assert workspace.settings.data["cube"]["sizeM"] == [1, 1, 1]
    for during_request in (False, True):
        page.click("#config")
        page.check("#send")
        page.check("#vision")
        page.click("#testModel")
        expect(page.locator("#connection")).to_contain_text("文字与图像已授权")
        page.click("#close")
        replay = WaitingModel() if during_request else Replay()
        replay.vision = True
        workspace.settings.model = replay
        page.locator('[data-id="lamp_02"]').click()
        page.fill("#text", "半径改为0.4米")
        page.click("#submit")
        if during_request:
            try:
                assert replay.started.wait(timeout=5)
                with page.expect_response(url + "api/v2/settings") as response:
                    page.click("#revokeRunning")
                assert response.value.ok
            finally:
                replay.release.set()
        else:
            page.click("#revokePlan")
        expect(page.locator("#busy")).to_be_hidden()
        expect(page.locator("#connection")).to_contain_text("已连接 · 外发已关闭")
        expect(page.locator("#version")).to_have_text("正式版本 2")
        assert not workspace.jobs.running and not replay.vision
        assert (
            not workspace.settings.data["send"]
            and not workspace.settings.data["vision"]
        )
        assert workspace.projects.current.candidate is None
    with patch.object(BlenderBuilder, "build", side_effect=OSError("local path")):
        page.click("#config")
        page.click("#cube")
        expect(page.locator("#cubeResult")).to_contain_text("请联系管理员")
        expect(page.locator("#build")).to_contain_text("待检测")
        page.click("#close")
        expect(page.locator("#export")).to_be_enabled()
    assert not errors, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", action="store_true")
    args = parser.parse_args()
    engine = detect() if args.blender else "mock-blender"
    if not engine:
        raise RuntimeError("未检测到 Blender")
    gauge = (
        nullcontext()
        if args.blender
        else patch.object(
            BlenderBuilder, "build", return_value=(None, {"sizeM": [1, 1, 1]})
        )
    )
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        root = Path(temp)
        password = secrets.token_urlsafe(20)
        Accounts(root).provision("Lin", password)
        studio = Studio(root, ROOT / "examples", blender=engine)
        with serve(None, ROOT / "ui", studio=studio) as url:
            browser = pw.chromium.launch(
                channel="chrome", args=["--enable-unsafe-swiftshader"]
            )
            try:
                with patch.object(ModelClient, "request", synthetic_reply), gauge:
                    exercise(browser.new_page(), url, studio, password)
            finally:
                browser.close()
    print(
        json.dumps(
            dict(
                version=VERSION,
                modelCalls=0,
                realBlender=args.blender,
                sizeM=[1, 1, 1],
                revoked=["confirmation", "inFlight"],
            )
        )
    )


if __name__ == "__main__":
    main()
