"""Joins the panels from build_nature_kit.py into one labelled sheet, then removes the
panels."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2] / "assets" / "models" / "previews"
LABELS = ["Violet Jungle Trees (Hero & Medium)", "Blightmire Bog Cypress", "Amethyst Boulder & Crystal Node",
          "Trail Lantern & Standing Brazier"]

font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 18)
sheet = Image.new("RGB", (1024, 1024), "#120A2E")
draw = ImageDraw.Draw(sheet)
for i, label in enumerate(LABELS):
    x, y = i % 2 * 512, i // 2 * 512
    panel = OUT / f"_nature_{i + 1}.png"
    sheet.paste(Image.open(panel).convert("RGB"), (x, y))
    panel.unlink()
    wide = draw.textlength(label, font=font)
    draw.rounded_rectangle([x + 12, y + 470, x + 36 + wide, y + 500], 6, fill="#0E0724", outline="#FFB82A")
    draw.text((x + 24, y + 472), label, fill="#FFE082", font=font)
draw.line([(512, 0), (512, 1024)], fill="#4E308C", width=2)
draw.line([(0, 512), (1024, 512)], fill="#4E308C", width=2)
sheet.save(OUT / "nature_kit_turnaround.png")
print("saved", OUT / "nature_kit_turnaround.png")
