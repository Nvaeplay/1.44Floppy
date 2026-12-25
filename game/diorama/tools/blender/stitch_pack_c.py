"""Joins the panels build_nature.py rendered into two labelled 2x2 sheets.

Run with the system Python (needs Pillow): python stitch_pack_c.py
"""
import os
import tempfile

from PIL import Image, ImageDraw, ImageFont

PANELS = os.path.join(tempfile.gettempdir(), "floppy_pack_c")
OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "models", "previews"))
SHEETS = {
    "trees": ["Hero Tree Front 3/4", "Hero Tree Back 3/4", "Small Tree 3/4", "Trunk & Canopy Detail"],
    "crystals": ["Cluster A 3/4", "Cluster A Opposite", "Cluster B 3/4", "Cluster B Opposite"],
}

font = ImageFont.load_default(20)
for name, labels in SHEETS.items():
    sheet = Image.new("RGB", (1024, 1024), "#120A2E")
    draw = ImageDraw.Draw(sheet)
    for i, label in enumerate(labels):
        x, y = i % 2 * 512, i // 2 * 512
        sheet.paste(Image.open(os.path.join(PANELS, f"{name}_{i}.png")).convert("RGB"), (x, y))
        draw.text((x + 14, y + 10), label, "#E0FCFF", font=font, stroke_width=2, stroke_fill="#120A2E")
    draw.line([(512, 0), (512, 1024)], "#3D236B", 2)
    draw.line([(0, 512), (1024, 512)], "#3D236B", 2)
    path = os.path.join(OUT, f"{name}_turnaround.png")
    sheet.save(path)
    print(path, sheet.size)
