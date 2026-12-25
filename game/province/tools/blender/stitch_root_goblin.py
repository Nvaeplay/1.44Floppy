"""After the Blender pass, run python stitch_root_goblin.py (Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

TOOLS = Path(__file__).resolve().parent
OUT = TOOLS.parents[1] / 'assets/models/previews'
paths = [OUT / f'_goblin_{i}.png' for i in range(5)]
views = []
for path in paths:
    with Image.open(path) as img:
        views.append(img.convert('RGB'))

canvas = Image.new('RGB', (1280, 1280), '#17102a')
draw = ImageDraw.Draw(canvas)
label = ImageFont.truetype(r'C:\Windows\Fonts\segoeuib.ttf', 23)
small = ImageFont.truetype(r'C:\Windows\Fonts\segoeuib.ttf', 14)
line = '#584569'
gold = '#ffc66f'
cream = '#f4dfcf'


def title(x,y,number,text):
    draw.text((x,y+5), number, fill=gold, font=small)
    draw.line((x+32,y+6,x+32,y+26), fill=gold, width=2)
    draw.text((x+46,y-1), text, fill=cream, font=label)


for k,x,y,name,number in [(0,0,0,'Front 3/4 Standing','01'), (1,640,0,'Back 3/4','02'),
                           (3,640,640,'ScurryFlee','04')]:
    canvas.paste(views[k], (x,y))
    title(x+25,y+582,number,name)

# The third quadrant compares both interactions at the same image scale.
for k,y,left,text,number in [(4,640,True,'StumpCrouch','03A'),(2,960,False,'Rummage','03B')]:
    view = views[k].crop((0,73,640,585)).resize((400,320),Image.Resampling.LANCZOS)
    edge = 399 if left else 0
    fade = view.crop((edge,0,edge+1,320)).resize((240,320)).filter(
        ImageFilter.GaussianBlur(8))
    canvas.paste(fade,(400 if left else 0,y))
    canvas.paste(view,(0 if left else 240,y))
    title(425 if left else 25,y+137,number,text)
draw.line((0,960,640,960),fill=line)
draw.line((640,0,640,1280),fill=line,width=2)
draw.line((0,640,1280,640),fill=line,width=2)
canvas.save(OUT / 'root_goblin_turnaround.png', optimize=True)
for path in paths:
    path.unlink()
(TOOLS / 'build_root_goblin.py.blender.log').unlink(missing_ok=True)

