"""Stitches the four views rendered by a build script into its labelled turnaround sheet,
then deletes the views. Needs Pillow. `python stitch_previews.py wizard` or `castle`."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PREVIEWS = Path(__file__).resolve().parents[2] / "assets" / "models" / "previews"
SHEETS = {
    "wizard": [("back", "Back 3/4 Iso"), ("front", "Front 3/4 Iso"), ("walk", "Walk Head Reach"), ("cast", "Cast Thrust")],
    "castle": [("front", "Front 3/4 Iso"), ("back", "Back 3/4 Iso"), ("side", "Side Profile"), ("gate", "Gatehouse Close-up")],
}

for asset in sys.argv[1:] or SHEETS:
    sheet = Image.new("RGB", (1024, 1024), "#120A2E")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(16)
    views = [(PREVIEWS / f"{asset}_{name}.png", label) for name, label in SHEETS[asset]]
    for i, (path, label) in enumerate(views):
        x, y = i % 2 * 512, i // 2 * 512
        sheet.paste(Image.open(path).convert("RGB"), (x, y))
        draw.text((x + 14, y + 12), label, fill="#FFD648", font=font)
    draw.line([(512, 0), (512, 1024)], fill="#3D236B", width=2)
    draw.line([(0, 512), (1024, 512)], fill="#3D236B", width=2)
    sheet.save(PREVIEWS / f"{asset}_turnaround.png")
    for path, _ in views:
        path.unlink()
    print(f"{asset}_turnaround.png", sheet.size)
