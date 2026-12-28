"""Rasterize the unmodified Graphviz SVG with Chrome for compatibility with Word."""

from pathlib import Path

from playwright.sync_api import sync_playwright


def render(svg):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(
                viewport={"width": 1600, "height": 1800}, device_scale_factor=2
            )
            page.goto(svg.resolve().as_uri())
            page.locator("svg").screenshot(path=svg.with_suffix(".png"))
        finally:
            browser.close()


if __name__ == "__main__":
    render(Path(".lab/format/uml/software.svg"))
