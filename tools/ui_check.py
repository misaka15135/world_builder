"""Exercise the actual JS bundle and Python adapter using temporary project copies."""

import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from wb.app import Workbench, html


def check(page, app):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console", lambda m: print(m.type, m.text[:250]) if m.type == "error" else None
    )
    page.expose_function("dispatch", app.dispatch)
    page.set_content(html())
    page.evaluate(
        "window.pywebview={api:{dispatch:window.dispatch}}; window.dispatchEvent(new Event('pywebviewready'))"
    )
    try:
        page.wait_for_selector("#viewport canvas", timeout=6500)
        page.wait_for_timeout(500)
        Path(".lab").mkdir(exist_ok=True)
        page.screenshot(path=".lab/desktop.png")
        page.locator('[data-id="lamp_02"]').click()
        assert "lamp_02" in page.locator("#props").inner_text()
        page.click("#assets")
        page.click("#extract")
        page.wait_for_selector("#sample canvas", timeout=5000)
        page.fill("#assetName", "环灯")
        page.click("#register")
        page.get_by_text("环灯　2 次引用").wait_for(timeout=3000)
        page.click("#close")
        page.click("#knowledge")
        page.fill("#query", "书架")
        page.click("#lookup")
        page.get_by_text("书架由侧板", exact=False).wait_for(timeout=3000)
        page.click("#close")
        page.click("#power")
        page.wait_for_selector("#viewport canvas", state="detached")
        page.click("#power")
        page.wait_for_selector("#viewport canvas")
        from tests.test_c2 import Replay

        app._model = Replay()
        app._cfg["send"] = True
        page.click("#formal")
        page.get_by_text("DeepSeek 已连接", exact=True).wait_for(timeout=5000)
        page.locator('[data-id="lamp_02"]').click()
        page.fill("#text", "半径改为0.4米")
        page.click("#submit")
        page.click("#okPlan", timeout=6000)
        page.wait_for_selector("#accept", timeout=9000)
        page.click("#formal")
        page.locator("#props").get_by_text("0.68 m").wait_for(timeout=4000)
        page.click("#candidate")
        page.locator("#props").get_by_text("0.88 m").wait_for(timeout=4000)
        page.click("#accept")
        page.get_by_text("正式版本 3", exact=True).wait_for(timeout=10000)
        assert not errors, errors
    except Exception:
        print(errors, page.locator("body").inner_text()[:650])
        raise


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        check(browser.new_page(viewport=dict(width=1440, height=900)), Workbench(temp))
        browser.close()
