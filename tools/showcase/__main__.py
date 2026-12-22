"""Generate both Showcase-1 WIR projects and verified GLB exports."""

import argparse
from pathlib import Path

from wb.parametric import layout, reading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New output directory")
    target = parser.parse_args().destination
    target.mkdir(parents=True, exist_ok=False)
    reading.make().build(target / "Aster")
    layout.make().build(target / "Porto")


if __name__ == "__main__":
    main()
