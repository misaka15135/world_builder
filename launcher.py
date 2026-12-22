"""Windows entry point for the portable build."""

import sys

if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke"]:
        import traceback
        from pathlib import Path

        log = Path.cwd() / "smoke.log"
        try:
            from tools import window_check
            from wb.urban.relief import sh

            if len(sh.constrained_delaunay_triangles(sh.box(0, 0, 3, 4)).geoms) != 2:
                raise RuntimeError("Relief-1 geometry unavailable")

            if window_check.ok != [True] * 10:
                raise RuntimeError("Window check failed")
            log.write_text(
                "WebView2 / WIR-C2 / lamp_02 / seat_0001 / house_0001 / item_gear_clock_0001 / item_rover_0001 / item_keep_0001 / level2 / item_library_0001 / Components-1 OK / Relief-1 GEOS OK",
                encoding="utf-8",
            )
        except Exception:
            log.write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
    else:
        from wb.app import main

        main()
