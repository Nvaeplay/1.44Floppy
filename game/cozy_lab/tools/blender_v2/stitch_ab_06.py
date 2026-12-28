"""Compose the six Cycles frames streamed from build_mountainside_castle_v2.py."""
import io, struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

dest=Path(__file__).resolve().parents[4]/"docs/phase6_ab/ab_06_mountainside_castle.png"
gold,pearl,mint,muted="#eabc85","#fff3e0","#89dfcb","#bcb6d3"
sheet=Image.new('RGB',(3160,2288),'#12101e')
pen=ImageDraw.Draw(sheet)
def text(x,y,s,size,c=pearl,font='georgia',anchor='lm'):
    pen.text((x,y),s,c,font=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',size),anchor=anchor)
def spark(x,y,r,c):
    s=r*.27
    pen.polygon([(x-r,y),(x-s,y-s),(x,y-r*1.25),(x+s,y-s),(x+r,y),(x+s,y+s),(x,y+r*1.25),(x-s,y+s)],fill=c)
spark(88,83,36,gold)
text(162,74,"Oracle’s Bastion",81)
text(3108,60,"1.44 FLOPPY     /     ARCHITECTURE     06",31,gold,'consolab','rm')
text(3108,109,"Cycles    ·    Orthographic    ·    Matched camera and light within each pair",27,muted,'segoeui','rm')
for j,(title,note) in enumerate([("Southwest court","Grand entrance"),("Spur and postern","North cliff"),("Ground floor","Cutaway")]):
    x=52+1028*j
    pen.line((x,164,x+1000,164),'#484058',2)
    text(x,213,title,43)
    text(x+1000,214,note.upper(),25,muted,'consolab','rm')
    for k in [0,1]:
        size=struct.unpack('<I',sys.stdin.buffer.read(4))[0]
        frame=Image.open(io.BytesIO(sys.stdin.buffer.read(size))).convert('RGB').resize((1000,910),Image.Resampling.LANCZOS)
        # A slight optical bloom on highlights only, identical for both variants.
        glow=frame.point(lambda c:max(0,c-211)).filter(ImageFilter.GaussianBlur(7))
        frame=ImageChops.add(frame,glow)
        y=258+937*k
        sheet.paste(frame,(x,y))
        accent=(gold,mint)[k]
        pen.rectangle((x,y,x+999,y+3),accent)
        pen.rectangle((x+20,y+23,x+78,y+81),accent)
        text(x+49,y+51,'AB'[k],40,'#191425','consolab','mm')
text(54,2161,"A    /    PHASE 5",31,gold,'consolab')
text(54,2215,"Rectangular keep with a hipped roof and hanging corner turrets",34)
text(1584,2161,"B    /    MOUNTAINSIDE",31,mint,'consolab')
text(1584,2215,"Stepped spires, amethyst cliffs and carved recesses in the hall",34)
sheet.save(dest)

