"""Compose the six piped Cycles plates and existing Phase 5 frames. Requires Pillow and NumPy."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
from pathlib import Path
import numpy as np
import struct, io, sys
here=Path(__file__).resolve().parent
captures=here.parent/'captures/phase5'
sheet=here.parents[3]/'docs/phase6_ab/ab_03_castle_interiors.png'
fonts=Path('C:/Windows/Fonts')
def frame():
    size=struct.unpack('<I',sys.stdin.buffer.read(4))[0]
    return Image.open(io.BytesIO(sys.stdin.buffer.read(size))).convert('RGBA')
wheel,case,orb,flag,chest,open_box=[frame() for _ in range(6)]
W,H=2752,1648
paper=Image.new('RGB',(W,H),'#0b101c')
ink=ImageDraw.Draw(paper)
gold='#ecc284'
white='#f6eee0'
cyan='#89d4d9'
def title(x,y,text,size,col=white,font='constan',anchor='lm'):
    ink.text((x,y),text,fill=col,font=ImageFont.truetype(str(fonts/(font+'.ttf')),size),anchor=anchor)
def label(x,y,text,size=21,col=gold,anchor='lm'):
    title(x,y,text,size,col,'segoeuib',anchor)
def rule(y,x=40,x1=W-40):
    ink.line((x,y,x1,y),fill='#826950',width=2)
def compass(x,y,r):
    ink.ellipse((x-r*.64,y-r*.64,x+r*.64,y+r*.64),outline=gold,width=2)
    ink.polygon([(x+np.cos(i*np.pi/8)*r*(.23 if i%2 else .68 if i%4 else 1),
                  y+np.sin(i*np.pi/8)*r*(.23 if i%2 else .68 if i%4 else 1)) for i in range(16)],fill=gold)
    ink.ellipse((x-4,y-4,x+4,y+4),fill='#223548')
compass(79,66,42)
title(148,70,'Oracle’s Bastion',72)
title(699,70,'Furnishings of the three floors',40,gold,'constani')
label(W-40,48,'1.44  FLOPPY    /    ART DEVELOPMENT',22,cyan,'rm')
title(W-40,87,'Castle interiors     •     Plate 03',30,white,'constan','rm')
rule(128)
label(40,166,'A     /     PHASE 5',24)
title(276,169,'In-game views',26,white,'constani')
label(W-40,167,'I     GREAT HALL                         II     GRAND LIBRARY                         III     ORACLE SANCTUM',20,gold,'rm')
for i,(pattern,crop) in enumerate([('02_*',(491,90,1320,333)),('03_*',(505,221,1816,603)),('04_*',(389,357,1610,713))]):
    im=Image.open(next(captures.glob(pattern))).convert('RGB').crop(crop)
    im=ImageOps.fit(im,(878,256),Image.Resampling.LANCZOS)
    paper.paste(im,(40+897*i,200))
label(40,498,'B     /     PHASE 6',24,cyan)
title(276,501,'Sculpted studies',26,white,'constani')
label(W-40,498,'CYCLES      /      TORCHLIGHT + SANCTUM RIM',20,cyan,'rm')
def panel(x,y,w,h,source,num,name,foot=False,lit=False):
    py,px=np.mgrid[:h,:w]
    a=px/w
    b=py/h
    spot=np.maximum(0,1-((a-.61)**2+(b-.43)**2)*2.35)**2
    glow=np.maximum(0,1-((a-.84)**2+(b-.19)**2)*1.7)**3
    shade=np.maximum(0,1-((a-.15)**2+(b-.55)**2)*2.65)**2
    rgb=np.array([15,21,33])+spot[...,None]*[16,23,32]+glow[...,None]*[3,18,22]+shade[...,None]*[30,10,3]
    if foot:
        floor=np.maximum(0,1-((a-.5)**2*3.4+(b-.9)**2*18))**2
        shadow=np.exp(-((a-.49)**2*18+(b-.888)**2*270))
        rgb+=floor[...,None]*[21,19,18]-shadow[...,None]*[30,33,35]
    rgb+=np.random.default_rng(887).normal(0,.75,(h,w,1))
    bg=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
    if source is chest:
        obj=Image.new('RGBA',(w,h))
        obj.paste(source.resize((523,465),Image.Resampling.LANCZOS),(0,0))
    else:
        obj=source.resize((w,h),Image.Resampling.LANCZOS)
    if lit:
        aa=np.array(obj)
        r,g,b,alpha=[aa[:,:,i].astype(float) for i in range(4)]
        mask=Image.fromarray(np.clip((r-230)*5,0,115).astype('uint8'))
        mask=Image.fromarray((np.asarray(mask)*(alpha/255)*np.clip((g-111)/100,0,1)).astype('uint8'))
        bg.paste('#ff9c41',(0,0,w,h),mask.filter(ImageFilter.GaussianBlur(23)))
    bg.paste(obj,(0,0),obj)
    if lit:
        blur=mask.filter(ImageFilter.GaussianBlur(12))
        bg.paste('#ffbf54',(0,0,w,h),blur.point(lambda t:t*.4))
    paper.paste(bg,(x,y))
    ink.line((x,y,x+w-1,y),fill='#556977',width=2)
    label(x+12,y+h+31,num,19,cyan)
    title(x+57,y+h+34,name,29)
panel(40,535,365,1012,flag,'01','Vigil standard')
panel(433,535,701,1012,case,'02','Grand Library  /  oak and brass',True)
panel(1162,535,816,1012,orb,'03','Golden scrying orb  /  three moving rings',True,True)
panel(2006,535,706,465,wheel,'04','Crown of twelve',False,True)
panel(2006,1082,706,465,chest,'05','Vault reliquary  /  hinged lid',True,True)
# A small cutaway shows the treasure beneath the closed lid.
inset=open_box.resize((177,177),Image.Resampling.LANCZOS)
paper.paste(inset,(2535,1220),inset)
label(2624,1422,'OPEN   /   68°',17,cyan,'mm')
rule(1621)
paper.save(sheet,compress_level=6)



