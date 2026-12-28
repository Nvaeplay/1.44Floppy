"""Typeset the eight Cycles frames passed on stdin. Run via build_chars_goblins_v2."""
import io
import json
from pathlib import Path
import struct
import sys
from PIL import Image, ImageDraw, ImageFont

root=Path(__file__).resolve().parents[4]
output=root/'docs/phase6_ab/ab_01_wizard_and_goblins.png'
models=root/'game/cozy_lab/assets/models_v2'
a=root/'game/diorama/assets/models/wizard.glb'
b=models/'wizard_v2.glb'
assets=[a,b,a,b,root/'game/province/assets/models/root_goblin.glb',
        *[models/f'goblin_{kind}_v2.glb' for kind in ('scavenger','thief','aggressive')]]
names=['Wizard','Wizard','Cloak','Cloak','Root goblin','Scavenger','Thief','Raider']
gold='#efc385'
cool='#8adbd8'
paper='#f3efeb'
soft='#b3b5cc'
navy='#10101e'
im=Image.new('RGB',(2814,1880),navy)
d=ImageDraw.Draw(im)

def text(x,y,s,size,style='segoeui',color=paper,anchor='lm'):
    font=ImageFont.truetype('C:/Windows/Fonts/'+style+'.ttf',size)
    d.text((x,y),s,font=font,fill=color,anchor=anchor)

def star(x,y,r):
    k=r*.24
    d.polygon([(x-r,y),(x-k,y-k),(x,y-r*1.22),(x+k,y-k),(x+r,y),(x+k,y+k),
               (x,y+r*1.22),(x-k,y+k)],fill=gold)

star(79,83,27)
text(135,82,'Wizard & goblins',69,'georgia')
text(2760,62,'1.44 FLOPPY    /    CHARACTER STUDIES     01',29,'consolab',gold,'rm')
text(2760,109,'Cycles     ·     Twilight     ·     Orthographic     ·     471 px / m',26,'segoeui',soft,'rm')
for i,(path,name) in enumerate(zip(assets,names)):
    size=struct.unpack('<I',sys.stdin.buffer.read(4))[0]
    photo=Image.open(io.BytesIO(sys.stdin.buffer.read(size))).convert('RGB')
    buf=path.read_bytes()
    doc=json.loads(buf[20:20+struct.unpack_from('<I',buf,12)[0]])
    count=sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    x=45+(i%4)*684
    y=162 if i<4 else 1053
    original=i in (0,2,4)
    color=gold if original else cool
    im.paste(photo,(x,y))
    y+=photo.height
    d.rectangle((x,y,x+671,y+82),fill='#1e1d30')
    d.rectangle((x,y,x+671,y+2),fill=color)
    d.rounded_rectangle((x+21,y+21,x+66,y+65),radius=6,fill=color)
    text(x+44,y+42,'A' if original else 'B',30,'consolab',navy,'mm')
    text(x+88,y+41,name,36,'georgia')
    text(x+647,y+43,f'{count:,} tris',24,'consola',soft,'rm')
text(46,1830,'A   ORIGINAL',26,'consolab',gold)
text(323,1830,'B   REFINED',26,'consolab',cool)
text(2760,1830,'Bind pose    /    Thief shown carrying loot',26,'segoeui',soft,'rm')
im.save(output)

