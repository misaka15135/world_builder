"""Browser regression with an intentionally broken E, live local meshes, and real UI."""

import time
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from tests.test_composition import Synthetic
from wb.app import ROOT, Workbench, serve


class Fault(Synthetic):
    def request(self, role, action, guide, ctx, rec):
        if role == "E" and action == "build" and "kiln" in ctx["specs"]:
            time.sleep(0.55)
            return {"parts": ["unknown white 50 50 50 90 90 90"]}
        if role == "E" and action == "propose":
            return {"advice": "更换立柱组合"}
        if role == "F":
            return {"pass": False, "issues": ["尚未确认细节"]}
        return super().request(role, action, guide, ctx, rec)


def check(page, app):
    with serve(app, ROOT / "ui") as url:
        exercise(page, app, url)


def exercise(page, app, url):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    app._cfg["send"] = True
    app._model = Fault()
    page.goto(url)
    page.wait_for_selector("#viewport canvas")
    page.select_option("#mode", "generate")
    page.fill("#text", "创建有六个拉坯台和一座电窑的陶艺工坊")
    page.click("#submit")
    page.click("#okPlan")
    page.wait_for_selector("#liveStatus", timeout=15000)
    page.wait_for_timeout(520)
    assert any(
        label in page.inner_text("#liveStatus") for label in ("布局示意", "构建预览")
    )
    page.screenshot(path=".lab/progress26.png")
    page.wait_for_selector("[data-fix=mass]")
    page.screenshot(path=".lab/repair26.png")
    page.click("[data-fix=mass]")
    page.click("[data-fix=draft]")
    page.wait_for_selector("#accept")
    assert "待确认" in page.inner_text("#changes")
    assert not errors, errors
    page.click("#reject")
    assert app._project.candidate
    page.click("#confirmReject")
    page.wait_for_selector("#decision", state="hidden")
    assert not app._project.candidate
    print("stage, E alternative and F decision OK")


if __name__ == "__main__":
    Path(".lab").mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        app = Workbench(tmp)
        try:
            check(browser.new_page(viewport=dict(width=1440, height=900)), app)
        finally:
            app.close()
        browser.close()
