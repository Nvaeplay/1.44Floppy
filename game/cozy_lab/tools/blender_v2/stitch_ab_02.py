"""Compose A2's seven transparent Cycles renders received on stdin."""
import sys, json, base64
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import numpy as np

target = Path(__file__).resolve().parents[4]/'docs/phase6_ab/ab_02_guards_oracles_sanctuary.png'
renders = list(json.load(sys.stdin).values())
frames = [Image.open(BytesIO(base64.b64decode(row[0]))).convert('RGBA') for row in renders]
W,H=2400,1920
bg='#10101f'
gold='#edbe79'
ice='#80e4e1'
cream='#fff1d4'
muted='#bebed3'
line='#514459'
canvas=Image.new('RGB',(W,H),bg)
draw=ImageDraw.Draw(canvas)
def label(x,y,s,size,color=cream,face='segoeui',anchor='lm'):
    font=ImageFont.truetype('C:/Windows/Fonts/'+face+'.ttf',size)
    draw.text((x,y),s,font=font,anchor=anchor,fill=color)
def rule(x,y,w,color=line):
    draw.line((x,y,x+w,y),color,2)
def star(x,y,r,color):
    draw.polygon([(x,y-r),(x+r*.22,y-r*.21),(x+r*.78,y),(x+r*.22,y+r*.21),
                  (x,y+r),(x-r*.22,y+r*.21),(x-r*.78,y),(x-r*.22,y-r*.21)],fill=color)
def field(x,y,w,h,shade):
    v,u=np.mgrid[:h,:w]
    a=np.exp(-((u/w-.5)**2*6+(v/h-.44)**2*4))
    a+=.14*np.exp(-((v/h-.91)**2*300))
    rgb=np.array([20,20,37])+a[:,:,None]*shade
    canvas.paste(Image.fromarray(rgb.astype('uint8')),(x,y))
def show(index,cx,bottom,pixels):
    im=frames[index]
    box=im.getchannel('A').point(lambda x: 255 if x>36 else 0).getbbox()
    if index < 4:
        span,center = renders[index][1:]
        factor = pixels*span/im.height
        bottom += round((box[3]-im.height*.5)*factor-center*pixels)
        pixels = (box[3]-box[1])*factor
    im=im.crop(box)
    w,h=round(pixels*im.width/im.height),round(pixels)
    im=im.resize((w,h),Image.Resampling.LANCZOS)
    shadow=Image.new('L',(w+180,180))
    ImageDraw.Draw(shadow).ellipse((95,61,w+85,109),fill=210)
    canvas.paste((5,5,19),(cx-w//2-90,bottom-91,cx-w//2+w+90,bottom+89),shadow.filter(ImageFilter.GaussianBlur(21)))
    left,top=cx-w//2,bottom-h
    canvas.paste(im,(left,top),im)
    # Only pixels close to the emissive range contribute to the soft halo.
    arr=np.array(im).astype(float)
    r,g,b,a=arr.transpose(2,0,1)
    mask=np.maximum((g>211)*(b>214)*(r<190),(r>242)*(g>163)*(b<99))
    halo=np.pad((arr[:,:,:3]*((a/255)*mask*.48)[:,:,None]).astype('uint8'),((48,48),(48,48),(0,0)))
    src=Image.fromarray(halo)
    area=(left-48,top-48,left+w+48,top+h+48)
    patch=canvas.crop(area)
    for blur in [8,24]:
        patch=ImageChops.screen(patch,src.filter(ImageFilter.GaussianBlur(blur)))
    canvas.paste(patch,area[:2])

star(83,79,38,gold)
draw.ellipse((56,52,110,106),outline=gold,width=2)
label(150,50,'F L O P P Y   Q U E S T      /      A R T   S T U D I E S',23,gold,'segoeuib')
label(146,116,'Oracles of the Bastion',72,cream,'georgia')
label(2334,60,'02   /   SANCTUARY',29,ice,'segoeuib','rm')
label(2334,119,'A   Procedural     /     B   Textured models',31,muted,'segoeui','rm')
rule(62,175,2276)
for n,(title,caption) in enumerate([
    ('Vigilant Warden','B lowers the blade to crest height and frames the cyan visor.'),
    ('Astral Oracle','B pairs a pointed cowl with a star crown and embroidered robes.')]):
    x=62+1152*n
    label(x,226,title,43,cream,'georgia')
    label(x+1090,228,'01   /   GATE' if not n else '02   /   FLOOR III',22,gold,'segoeuib','rm')
    field(x,268,1124,672,[27,33,43] if not n else [37,28,52])
    for j in range(2):
        cx=x+281+562*j
        label(x+100+j*562,309,['A','B'][j],35,[muted,ice][j],'georgiab')
        scale=[216,288][n]
        y0=885
        xx=x+510*j+49+(503 if j else 0)
        for step in range(5):
            yy=y0-int(step*scale/2)
            rule(xx,yy,12 if step%2 else 22,'#827689')
            if not step%2:
                label(xx+11,yy-19,str(step//2)+' m',17,muted,'segoeui','mm')
        show(n*2+j,cx,y0,scale)
    label(x,980,caption,29,muted)
rule(62,1033,2276)
label(62,1091,'Sanctuary workshops',47,cream,'georgia')
label(2335,1096,'VERSION B     /     STATION HEIGHTS IN METRES',22,gold,'segoeuib','rm')
for i,(title,cap,h) in enumerate([('Satchel tailor','Three packs  /  balance scales','2.70'),('Herbalist','Drying rack  /  elixir kettle','2.10'),('Spell lectern','Star atlas  /  floating focus','2.30')]):
    x=62+768*i
    field(x,1149,740,569,[[45,26,34],[17,47,49],[34,30,55]][i])
    show(4+i,x+370,1679,[496,495,507][i])
    label(x,1776,title,42,cream,'georgia')
    label(x+710,1778,h+' m',26,ice,'segoeuib','rm')
    label(x,1830,cap,29,muted)
rule(62,1882,2276)
star(1200,1882,13,gold)
canvas.save(target,optimize=True)

