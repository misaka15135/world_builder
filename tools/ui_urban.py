"""Real urban demos and WebGL street views. Does not call any model."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from wb.app import Workbench, html


def check(page, app):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.expose_function("dispatch", app.dispatch)
    page.set_content(html())
    page.evaluate(
        "window.pywebview={api:{dispatch:window.dispatch}};window.dispatchEvent(new Event('pywebviewready'))"
    )
    page.set_default_timeout(150000)
    page.wait_for_selector("#viewport canvas")
    Path(".lab").mkdir(exist_ok=True)
    for example, buildings in (
        ("cityDemo", 80),
        ("villageDemo", 56),
        ("valleyDemo", 130),
        ("ridgeDemo", 131),
    ):
        page.click("#projects")
        page.click("#" + example)
        page.locator("#props").get_by_text(f"{buildings} 栋", exact=True).wait_for()
        if example in ("valleyDemo", "ridgeDemo"):
            props = page.locator("#props").inner_text()
            assert "空间合理性" in props and "画面美感" in props and "跨河线路" in props
        page.get_by_text("街道视角", exact=True).wait_for()
        page.wait_for_function("document.getElementById('empty').hidden")
        page.click("#urban")
        assert "街区" in page.input_value("#text")
        page.fill("#text", "")
        canvas = page.locator("#viewport canvas")
        before = canvas.screenshot()
        page.click("#street")
        page.wait_for_selector('#fly[aria-pressed="true"]')
        after = canvas.screenshot(path=f".lab/{example}-street.png")
        assert len(after) > 40000 and before != after
        page.click("#reset")
        page.wait_for_selector('#fly[aria-pressed="false"]')
        assert not errors, errors
        print(example, "OK", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as root, sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        workbench = Workbench(root)
        try:
            check(browser.new_page(viewport=dict(width=1440, height=900)), workbench)
        finally:
            workbench._stop()
            browser.close()
