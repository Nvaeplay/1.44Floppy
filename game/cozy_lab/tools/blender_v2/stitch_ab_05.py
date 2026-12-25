"""Lay out the ten Cycles frames from build_world_landmarks_v2.py."""
import sys,struct,io
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
output=Path(__file__).resolve().parents[4]/'docs/phase6_ab/ab_05_world_landmarks.png'
canvas=Image.new('RGB',(3096,1845),'#10101e')
draw=ImageDraw.Draw(canvas)
gold,mint,white,gray='#efc385','#8adbd8','#f3efeb','#b3b5cc'
def label(x,y,words,size,color=white,font='segoeui',anchor='lm'):
    draw.text((x,y),words,font=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',size),fill=color,anchor=anchor)
def star(x,y,r):
    a=r*.25
    draw.polygon([(x-r,y),(x-a,y-a),(x,y-r*1.3),(x+a,y-a),(x+r,y),(x+a,y+a),(x,y+r*1.3),(x-a,y+a)],fill=gold)
star(77,80,27)
label(134,78,'World landmarks',70,white,'georgia')
label(3054,57,'1.44 FLOPPY    /    ENVIRONMENT STUDIES     05',30,gold,'consolab','rm')
label(3054,106,'Cycles     ·     Twilight     ·     Orthographic     ·     Matched scale within each column',27,gray,'segoeui','rm')
names=['Twilight tree','Waystone','Camp lantern','Outpost','Ruin wall','Ruin arch']
for i in range(10):
    size,count,scale=struct.unpack('<III',sys.stdin.buffer.read(12))
    photo=Image.open(io.BytesIO(sys.stdin.buffer.read(size))).convert('RGB')
    x=40+i//2*614
    y=157+(i%2)*807
    canvas.paste(photo,(x,y))
    y+=700
    color=gold if i%2==0 else mint
    draw.rectangle((x,y,x+599,y+83),fill='#1e1d30')
    draw.rectangle((x,y,x+599,y+2),fill=color)
    draw.rounded_rectangle((x+21,y+21,x+66,y+65),radius=6,fill=color)
    label(x+44,y+42,'AB'[i%2],30,'#10101e','consolab','mm')
    label(x+86,y+41,names[5 if i==9 else i//2],35,white,'georgia')
    label(x+578,y+42,f'{count:,} tris',25,gray,'consola','rm')
label(43,1797,'A   ORIGINAL',26,gold,'consolab')
label(309,1797,'B   REFINED',26,mint,'consolab')
label(3053,1797,'Ground plane at Y = 0     /     Embedded materials',26,gray,'segoeui','rm')
canvas.save(output)
