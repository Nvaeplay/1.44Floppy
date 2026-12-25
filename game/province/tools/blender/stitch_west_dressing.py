"""Join the nine Cycles CPU views. Remove only the input panels after a good save."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2] / "assets" / "models" / "previews"
NAMES = ("fern_clump", "bog_reeds", "shroom_cluster", "gnarled_root", "ruin_wall",
         "outpost_shack", "timber_fence", "roadside_shrine", "loot_chest")
panels = [OUT / f"_west_{name}.png" for name in NAMES]
font = ImageFont.truetype("segoeuib.ttf", 23)
small = ImageFont.truetype("segoeui.ttf", 17)
sheet = Image.new("RGB", (1560, 1716), "#100C21")
draw = ImageDraw.Draw(sheet)
for i, path in enumerate(panels):
    x, y = (i % 3)*518+6, (i // 3)*570+6
    with Image.open(path) as panel:
        assert panel.size == (512, 512)
        sheet.paste(panel.convert("RGB"), (x, y))
    draw.rectangle((x, y+512, x+511, y+563), fill="#211933")
    draw.text((x+16, y+537), f"{i+1:02}", font=small, fill="#E5AC5F", anchor="lm")
    draw.text((x+55, y+537), NAMES[i].replace("_"," ").title(), font=font,
              fill="#FFF1D6", anchor="lm")
    draw.text((x+494, y+537), "WEST BANK", font=small, fill="#AF9AC7", anchor="rm")
destination = OUT / "west_dressing_turnaround.png"
sheet.save(destination)
with Image.open(destination) as check:
    check.verify()
for path in panels:
    path.unlink()
print(destination)

