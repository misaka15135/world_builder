"""Hidden native WebView2 smoke test; never touches the user's project."""

import tempfile
import time

import webview

from wb.app import ROOT, Workbench, serve

ok = []


def verify(w):
    try:
        for _ in range(100):
            if w.run_js("!!document.querySelector('#viewport canvas')"):
                w.run_js("document.querySelector('[data-id=lamp_02]').click()")
                text = w.run_js("document.getElementById('props').innerText")
                if __name__ == "__main__":
                    print(text[:100])
                ok.append("lamp_02" in text)
                for demo, selection in (
                    ("hallDemo", "seat_0001"),
                    ("townDemo", "house_0001"),
                    ("insideDemo", "item_gear_clock_0001"),
                    ("outsideDemo", "item_rover_0001"),
                    ("shellDemo", "item_keep_0001"),
                    ("castleDemo", "item_keep_0001"),
                    ("landscapeDemo", "item_library_0001"),
                    ("partsDemo", "item_library_0001"),
                ):
                    w.run_js("document.getElementById('projects').click()")
                    w.run_js(f"document.getElementById('{demo}').click()")
                    wanted = {
                        "partsDemo": "构件编辑示例",
                        "castleDemo": "城堡群示例",
                        "shellDemo": "城堡外观示例",
                    }.get(demo)
                    for _ in range(420):
                        if (
                            not wanted
                            or w.run_js(
                                "document.getElementById('name').textContent"
                            )
                            == wanted
                        ) and w.run_js(
                            f"!!document.querySelector('[data-id={selection}]') && !document.getElementById('modal').open"
                        ):
                            break
                        time.sleep(0.15)
                    w.run_js(
                        f"document.querySelector('[data-id={selection}]').click()"
                    )
                    if demo == "castleDemo":
                        # Reconstructed levels are now editable nodes. Verify
                        # the actual selected scope and navigation back to its owner.
                        w.run_js(
                            "document.querySelector('[data-floor=\"2\"]').click()"
                        )
                        ok.append(
                            w.run_js(
                                """document.querySelector('#tree button.active')?.dataset.id === 'item_keep_0001::level2'
                                && document.querySelector('#props .partPath')?.innerText === 'level2'
                                && document.getElementById('mode').value === 'edit'"""
                            )
                        )
                        w.run_js("document.getElementById('wholePart').click()")
                    ok.append(
                        selection
                        in w.run_js("document.getElementById('props').innerText")
                        and w.run_js(
                            "document.getElementById('empty').hidden && !!document.querySelector('#viewport canvas')"
                        )
                    )
                return
            time.sleep(0.15)
        print(w.run_js("document.body.innerText.slice(0,500)"))
    finally:
        w.destroy()


with tempfile.TemporaryDirectory() as d:
    app = Workbench(d)
    with serve(app, ROOT / "ui") as url:
        w = webview.create_window(
            "WB C2 Test", url=url, width=1280, height=800, hidden=True
        )
        app.projects.picker.window = w
        webview.start(verify, w, gui="edgechromium")
    assert ok == [True] * 10, "Native view failed " + str(ok)
