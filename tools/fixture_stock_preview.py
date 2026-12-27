"""Render an offline visual index of FixtureStock-1 glTF meshes on Windows."""

import argparse
import os
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from wb.assetlib_preview import render
from wb.fixture_stock import mount, select

ORDER = (
    "garmentRail boutiqueDisplay "
    "merchandiseRack retailAisle checkout foodCounter coffeeBar "
    "dining boothDining waitingBench ticketBooth displayCase "
    "audienceRow audienceBank cinemaScreen proscenium billiardTable "
    "archive reading meeting chalkboard divider "
    "storageRack workbench locker examBed floorLamp"
).split()


def sheet(path):
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 64)
    regular = ImageFont.truetype(str(fonts / "msyh.ttc"), 23)
    small = ImageFont.truetype(str(fonts / "msyh.ttc"), 19)
    body = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 22)
    width, height = 348, 385
    canvas = Image.new("RGB", (5 * width, 6 * height), (242, 242, 242))
    ink = "#162B32"
    accent = "#2B756A"
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 3 * width - 1, height - 1), fill=ink)
    draw.text(
        (53, 52), "WORLD BUILDER    /    FixtureStock-1", font=regular, fill="#97CEBB"
    )
    draw.text((49, 118), "地标建筑设施库", font=title, fill="#FFFFFF")
    draw.text(
        (52, 251),
        "27 件原创静态资产    ·    ENU 坐标    ·    宽 × 深 × 高（米）",
        font=regular,
        fill="#FFFFFF",
    )
    draw.text(
        (52, 308),
        "逐件按外廓缩放展示。使用模型基础色和固定照明，未模拟反射和透射。",
        font=small,
        fill="#BED1D5",
    )
    stock = mount()
    selected = select(ORDER)
    for number, kit in enumerate(ORDER):
        row = selected[kit]
        _, model, _ = stock._read(row["id"])
        x = ((number + 3) % 5) * width
        y = ((number + 3) // 5) * height
        with Image.open(BytesIO(render(model, size=352))) as tile:
            canvas.paste(
                tile.resize((288, 288), Image.Resampling.LANCZOS), (x + 30, y + 4)
            )
        draw.line(
            (x + 19, y + height - 1, x + width - 20, y + height - 1),
            fill="#BBCACA",
            width=2,
        )
        draw.text(
            (x + width / 2, y + 299), row["name"], font=body, anchor="mt", fill=ink
        )
        dims = " × ".join(f"{v:.4f}".rstrip("0").rstrip(".") for v in row["sizeM"])
        draw.text(
            (x + width / 2, y + 339), dims + " m", font=small, anchor="mt", fill=accent
        )
    with path.open("xb") as target:
        canvas.save(target, "PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    sheet(parser.parse_args().output)
