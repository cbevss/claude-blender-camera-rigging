#!/usr/bin/env python3
"""Lay rendered stills out as a labelled frame strip, or join frames into an animated GIF.

    python contact_sheet.py --dir renders --out sheet.jpg
    python contact_sheet.py --dir renders --out sheet.jpg --guides --crop 9:16
    python contact_sheet.py --dir frames --out shot.gif --gif --fps 12 --step 2 --width 480

Sheet mode expects <rig>_<frame>.png files, one row per rig. --guides draws the EBU R 95 action
(3.5 %) and graphics (5 %) rectangles; --crop draws centred delivery crops. Needs Pillow.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402

NAME_RE = re.compile(r"^(?P<rig>.+)_(?P<frame>\d+)\.png$")


def group(names: list[str]) -> dict[str, list[tuple[int, str]]]:
    rows: dict[str, list[tuple[int, str]]] = {}
    for name in names:
        found = NAME_RE.match(name)
        if found:
            rows.setdefault(found["rig"], []).append((int(found["frame"]), name))
    return {rig: sorted(items) for rig, items in sorted(rows.items())}


def overlay(draw, box, guides: bool, crops: list[float]) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if guides:
        for margin, colour in ((0.035, (230, 90, 70)), (0.05, (90, 200, 120))):
            draw.rectangle([x0 + w * margin, y0 + h * margin, x1 - w * margin, y1 - h * margin], outline=colour)
    for aspect in crops:
        cx0, cy0, cx1, cy1 = rigmath.crop_window(w / h, aspect)
        draw.rectangle([x0 + cx0 * w, y0 + cy0 * h, x0 + cx1 * w - 1, y0 + cy1 * h - 1], outline=(250, 210, 80))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", required=True, type=Path, help="folder of rendered PNG files")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--width", type=int, default=320, help="width of each tile or of the GIF")
    p.add_argument("--guides", action="store_true")
    p.add_argument("--crop", action="append", default=[], help="e.g. 9:16; repeatable")
    p.add_argument("--labels", nargs="*", default=[], help="rig=Label pairs for row titles")
    p.add_argument("--gif", action="store_true", help="make an animation from every PNG in --dir, by name")
    p.add_argument("--fps", type=float, default=12.0, help="GIF playback rate")
    p.add_argument("--step", type=int, default=1, help="use every Nth frame in the GIF")
    p.add_argument("--colors", type=int, default=128, help="GIF palette size")
    args = p.parse_args(argv)
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("contact_sheet: install Pillow (python -m pip install pillow)", file=sys.stderr)
        return 1
    if not args.dir.is_dir():
        print(f"contact_sheet: {args.dir} is not a folder", file=sys.stderr)
        return 1
    names = sorted(f.name for f in args.dir.glob("*.png"))
    if not names:
        print(f"contact_sheet: no PNG files in {args.dir}", file=sys.stderr)
        return 1
    crops = []
    for text in args.crop:
        w, _, h = text.partition(":")
        crops.append(float(w) / float(h or 1))

    def tile(name):
        with Image.open(args.dir / name) as im:
            im = im.convert("RGB")
            return im.resize((args.width, round(im.height * args.width / im.width)), Image.LANCZOS)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.gif:
        frames = [tile(n).quantize(args.colors, dither=Image.Dither.NONE) for n in names[::args.step]]
        frames[0].save(args.out, save_all=True, append_images=frames[1:], loop=0,
                       duration=round(1000 / args.fps), optimize=True)
        print(f"contact_sheet: {len(frames)} frames -> {args.out.name}")
        return 0

    rows = group(names)
    if not rows:
        print("contact_sheet: files must be named <rig>_<frame>.png", file=sys.stderr)
        return 1
    labels = dict(item.split("=", 1) for item in args.labels if "=" in item)
    first = tile(next(iter(rows.values()))[0][1])
    columns = max(len(v) for v in rows.values())
    pad, head = 6, 18
    row_h = first.height + head + pad
    sheet = Image.new("RGB", (pad + columns * (args.width + pad), pad + len(rows) * row_h), (22, 23, 26))
    draw = ImageDraw.Draw(sheet)
    for r, (rig, items) in enumerate(rows.items()):
        y = pad + r * row_h
        draw.text((pad, y + 3), labels.get(rig, rig), fill=(235, 235, 235))
        for c, (frame, name) in enumerate(items):
            x = pad + c * (args.width + pad)
            sheet.paste(tile(name), (x, y + head))
            overlay(draw, (x, y + head, x + args.width, y + head + first.height), args.guides, crops)
            draw.text((x + args.width - 52, y + 3), f"f {frame}", fill=(160, 165, 175))
    options = {"quality": 88} if args.out.suffix.lower() in (".jpg", ".jpeg", ".webp") else {}
    sheet.save(args.out, **options)
    print(f"contact_sheet: {sum(map(len, rows.values()))} stills, {len(rows)} row(s) -> {args.out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
