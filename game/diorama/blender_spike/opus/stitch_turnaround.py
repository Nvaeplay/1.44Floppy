"""Stitches the four renders of build_wizard.py into turnaround.png. Needs Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
VIEWS = [("back", "BACK 3/4 ISO"), ("front", "FRONT 3/4 ISO"), ("side", "SIDE PROFILE"), ("walk", "WALK F00 - HEAD REACH")]

sheet = Image.new("RGB", (1024, 1024), "#120A2E")
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default(16)
for i, (name, label) in enumerate(VIEWS):
    x, y = i % 2 * 512, i // 2 * 512
    sheet.paste(Image.open(HERE / f"view_{name}.png").convert("RGB"), (x, y))
    draw.text((x + 14, y + 12), label, fill="#FFD648", font=font)
draw.line([(512, 0), (512, 1024)], fill="#3D236B", width=2)
draw.line([(0, 512), (1024, 512)], fill="#3D236B", width=2)
sheet.save(HERE / "turnaround.png")
print("turnaround.png", sheet.size)
