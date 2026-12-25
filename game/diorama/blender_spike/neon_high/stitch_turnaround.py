import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\neon_high"

PANELS = [
    ("view_back_iso.png", "BACK 3/4 ISO", (0, 0)),
    ("view_front_iso.png", "FRONT 3/4 ISO", (512, 0)),
    ("view_side.png", "SIDE PROFILE", (0, 512)),
    ("view_walk.png", "WALK MID-THRUST (F4)", (512, 512)),
]


def load_font(size: int):
    for candidate in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ):
        if os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    sheet = Image.new("RGB", (1024, 1024), (18, 10, 46))
    draw = ImageDraw.Draw(sheet, "RGBA")
    font = load_font(18)

    for fname, label, (ox, oy) in PANELS:
        p = os.path.join(OUT_DIR, fname)
        img = Image.open(p).convert("RGB")
        if img.size != (512, 512):
            img = img.resize((512, 512), Image.Resampling.LANCZOS)
        sheet.paste(img, (ox, oy))

        # Subtle dark label pill at bottom-left of each quadrant
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pad_x, pad_y = 12, 6
        x0 = ox + 12
        y0 = oy + 512 - th - pad_y * 2 - 12
        x1 = x0 + tw + pad_x * 2
        y1 = y0 + th + pad_y * 2
        draw.rounded_rectangle([x0, y0, x1, y1], radius=6, fill=(14, 7, 36, 210), outline=(255, 184, 42, 220), width=1)
        draw.text((x0 + pad_x, y0 + pad_y - 2), label, fill=(255, 224, 130, 255), font=font)

    # Subtle 2px gold-indigo divider lines between quadrants
    draw.line([(512, 0), (512, 1024)], fill=(78, 48, 140, 220), width=2)
    draw.line([(0, 512), (1024, 512)], fill=(78, 48, 140, 220), width=2)

    out_path = os.path.join(OUT_DIR, "turnaround.png")
    sheet.save(out_path)
    print(f"Saved {out_path} ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()
