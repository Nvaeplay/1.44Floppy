"""Joins the four skeleton views into a labelled 1024x1024 sheet and removes them.

Run after build_skeleton_stylized.py: python stitch_skeleton_v2.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "lookdev_v2"))
VIEWS = [("back", "Back 3/4 Iso (Reference)"), ("front", "Front 3/4 Iso"),
         ("close", "FPS Close-Up (Skull & Gear)"), ("attack", "Attack Slash Pose")]

sheet = Image.new("RGB", (1024, 1024), "#120a2e")
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default(17)
for i, (name, label) in enumerate(VIEWS):
    x, y = i % 2 * 512, i // 2 * 512
    path = os.path.join(ASSETS, f"_skel_view_{name}.png")
    with Image.open(path) as view:
        sheet.paste(view.convert("RGB"), (x, y))
    draw.text((x + 14, y + 12), label, fill="#ffd648", font=font, stroke_width=2, stroke_fill="#120a2e")
    os.remove(path)
draw.line((512, 0, 512, 1024), fill="#3b1e6b", width=2)
draw.line((0, 512, 1024, 512), fill="#3b1e6b", width=2)
sheet.save(os.path.join(ASSETS, "skeleton_stylized_turnaround.png"), optimize=True)

log = os.path.join(OUT, "build_skeleton_stylized.py.blender.log")
if os.path.exists(log) and os.path.getsize(log) == 0:
    os.remove(log)
