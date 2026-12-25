import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\neon"
PANELS = [
    ("view_back34.png",  "Back 3/4 Iso",    (0, 0)),
    ("view_front34.png", "Front 3/4 Iso",   (512, 0)),
    ("view_side.png",    "Side Profile",    (0, 512)),
    ("view_walk.png",    "Walk Mid-Thrust", (512, 512)),
]

canvas = Image.new("RGB", (1024, 1024), (18, 10, 46))
draw = ImageDraw.Draw(canvas)

try:
    font = ImageFont.truetype("arial.ttf", 22)
except Exception:
    font = ImageFont.load_default()

for fname, label, (ox, oy) in PANELS:
    path = os.path.join(OUT_DIR, fname)
    img = Image.open(path).convert("RGB").resize((512, 512), Image.LANCZOS)
    canvas.paste(img, (ox, oy))
    # Subtle translucent-look label bar at bottom-left of panel
    pad_x, pad_y = 12, 10
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx0, by0 = ox + pad_x, oy + 512 - th - pad_y * 2 - 4
    bx1, by1 = bx0 + tw + 18, by0 + th + 12
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=6, fill=(14, 8, 36), outline=(255, 184, 42), width=2)
    draw.text((bx0 + 9, by0 + 5), label, fill=(255, 214, 74), font=font)

# Crisp divider lines
draw.line([(512, 0), (512, 1024)], fill=(56, 238, 255), width=2)
draw.line([(0, 512), (1024, 512)], fill=(56, 238, 255), width=2)

out_path = os.path.join(OUT_DIR, "turnaround.png")
canvas.save(out_path)
print("Saved", out_path)
