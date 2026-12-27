"""Windows entry point for the portable build."""

import sys


def check_credentials():
    """Exercise the packaged Windows backend without using any provider account."""
    import uuid

    import win32cred

    from wb.model import credential

    ref = "WorldBuilder.C2.Smoke." + uuid.uuid4().hex
    value = "local-smoke-test"
    try:
        if credential(ref, value) != value or credential(ref) != value:
            raise RuntimeError("Windows credential round trip failed")
    finally:
        win32cred.CredDelete(ref, 1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke"]:
        import traceback
        from pathlib import Path

        log = Path.cwd() / "smoke.log"
        try:
            check_credentials()
            from tools import window_check
            from wb.fixture_stock import mount, select
            from wb.urban.relief import sh

            if mount().info()["originals"] != 27 or not select("archive"):
                raise RuntimeError("FixtureStock-1 missing or incomplete")

            if len(sh.constrained_delaunay_triangles(sh.box(0, 0, 3, 4)).geoms) != 2:
                raise RuntimeError("Relief-1 geometry unavailable")

            if window_check.ok != [True] * 10:
                raise RuntimeError("Window check failed")
            log.write_text(
                "Windows credentials OK / WebView2 / WIR-C2 / lamp_02 / seat_0001 / house_0001 / item_gear_clock_0001 / item_rover_0001 / item_keep_0001 / level2 / item_library_0001 / Components-1 OK / Relief-1 GEOS OK / FixtureStock-1 OK",
                encoding="utf-8",
            )
        except Exception:
            log.write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
    else:
        from wb.app import main

        main()
