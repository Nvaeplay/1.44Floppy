"""Typeset the single Cycles contact sheet in place. Run once after Blender."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math, os, struct, json

root = Path(__file__).resolve().parents[4]
path = root / "docs/phase6_ab/ab_04_env_forage_burrow.png"
raw = Image.open(path).convert("RGB")
assert raw.size == (2496,1704), "Run Blender proof first"
paper = Image.new("RGB",(2624,2330),"#12151f")
pen = ImageDraw.Draw(paper)
gold, cream, sage, grey = "#efbf77", "#f7ecd7", "#89ddc7", "#adbbcc"

def write(x,y,t,size,c=cream,typ="segoeui",align="lm"):
    font = ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts"/(typ+".ttf")),size)
    pen.text((x,y),t,font=font,fill=c,anchor=align)
def star(x,y,r,c):
    pts=[]
    for i in range(8):
        t=i*math.pi/4
        a=r if i%2==0 else .246*r
        pts.append((x+math.cos(t)*a,y+math.sin(t)*a))
    pen.polygon(pts,fill=c)
def tris(name):
    data=(root/"game/cozy_lab/assets/models_v2"/(name+"_v2.glb")).read_bytes()
    doc=json.loads(data[20:20+struct.unpack_from("<I",data,12)[0]])
    return sum(doc["accessors"][p["indices"]]["count"]//3 for m in doc["meshes"] for p in m["primitives"])

star(71,51,20,gold)
write(111,50,"F L O P P Y   Q U E S T     /     A R T   S T U D I E S",23,gold,"segoeuib")
write(48,119,"Forage, relics & field gear",68,cream,"constan")
write(2576,54,"04     /     ENVIRONMENT",25,gold,"segoeuib","rm")
write(2576,121,"A   Procedural     ·     B   Painted",33,cream,"constan","rm")
pen.line((48,180,2576,180),fill="#6b5441",width=2)
data=[
    ("Twilight cap","forage_mushroom","CapGlow"),
    ("Starbloom lily","forage_herb_flower","PetalGlow"),
    ("Duskberry bush","forage_berry_bush","BerryGlow"),
    ("Miststone","crystal_formation","CrystalShards"),
    ("Goblin burrow","goblin_burrow","StashGlow"),
    ("Explorer’s pack","backpack","VialGlow")]
for i,(title,name,part) in enumerate(data):
    col,row=i%2,i//2
    x=48+1280*col
    y=255+677*row
    write(x,y-36,f"0{i+1}",24,gold,"segoeuib")
    write(x+58,y-36,title,38,cream,"constan")
    write(x+1246,y-36,f"{part}     /     {tris(name):,} tris",24,sage,"segoeui","rm")
    sx,sy=col*1248,row*568
    paper.paste(raw.crop((sx,sy,sx+1248,sy+568)),(x,y))
    if i==4:
        pen.rectangle((x,y,x+623,y+567),fill="#232836")
        for sign in [-1,1]:
            pen.line((x+312+sign*48,y+225,x+312+sign*137,y+225),fill="#816e59",width=2)
        star(x+312,y+225,29,gold)
        write(x+312,y+291,"No den mesh",37,cream,"constan","mm")
        write(x+312,y+342,"Goblins burrow at a nest point.",24,grey,"segoeui","mm")
    pen.line((x+623,y,x+623,y+567),fill="#242938",width=3)
    for j,l in enumerate("AB"):
        a=x+624*j+18
        pen.rounded_rectangle((a,y+16,a+48,y+64),radius=9,fill="#191e29")
        write(a+24,y+39,l,28,grey if j==0 else gold,"segoeuib","mm")
write(48,2267,"Original meshes and painted variants shown under the same studio lights. Each is framed to fit.",26,grey)
write(2576,2267,"CYCLES     /     512 PX PBR",24,gold,"segoeuib","rm")
paper.save(path,optimize=True)
