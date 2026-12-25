import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\helium"
PANELS = [
    ("view_back_34.png", "Back 3/4 Iso", (0, 0)),
    ("view_front_34.png", "Front 3/4 Iso", (512, 0)),
    ("view_side.png", "Side Profile", (0, 512)),
    ("view_walk_thrust.png", "Walk Mid-Thrust (f4)", (512, 512)),
]


def load_font(size):
    for cand in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ):
        if os.path.exists(cand):
            return ImageFont.truetype(cand, size)
    return ImageFont.load_default()


def main():
    sheet = Image.new("RGB", (1024, 1024), (18, 10, 46))
    draw = ImageDraw.Draw(sheet)
    font = load_font(20)
    subfont = load_font(14)

    for fname, label, (x, y) in PANELS:
        p = os.path.join(OUT_DIR, fname)
        im = Image.open(p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))

        # Subtle crisp pill badge at top-left of each tile
        tw = draw.textlength(label, font=font)
        bx0, by0 = x + 12, y + 12
        bx1, by1 = bx0 + tw + 18, by0 + 32
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=6, fill=(14, 8, 34), outline=(126, 44, 240), width=1)
        draw.text((bx0 + 9, by0 + 4), label, fill=(255, 214, 74), font=font)

    # Crisp divider lines
    draw.line((512, 0, 512, 1024), fill=(92, 42, 178), width=2)
    draw.line((0, 512, 1024, 512), fill=(92, 42, 178), width=2)

    # Subtle bottom-right model badge
    badge = "Contender C — Gemini Helium High (Blender 4.5.18 LTS)"
    bw = draw.textlength(badge, font=subfont)
    draw.rectangle((1024 - bw - 18, 1000, 1024 - 4, 1020), fill=(14, 8, 34))
    draw.text((1024 - bw - 11, 1002), badge, fill=(156, 248, 255), font=subfont)

    out_path = os.path.join(OUT_DIR, "turnaround.png")
    sheet.save(out_path, "PNG")
    print(f"Saved {out_path} ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()
