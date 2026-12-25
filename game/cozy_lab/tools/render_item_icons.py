"""Paint the Satchel B collection. Run with Python 3.10+, Pillow and numpy."""
from pathlib import Path
from math import sin, cos, pi, hypot
import re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

LAB = Path(__file__).resolve().parents[1]
OUT = LAB / 'assets/icons'
DOC = LAB.parents[1] / 'docs/phase6_ab'
S = 4
N = 128*S
INK = '#100e24'
LIGHT = '#fff7ca'
G, SIL, C, B, V, E, R, H, P, D = 'gscbverhpd'
paints = dict(g='542138 ac5721 ffb836 fff4ad', s='292340 606081 b1c7da fff8e1',
              c='142363 1a82ae 67eafa efffff', b='190f55 2428b0 387dff bbfaff',
              v='270a47 752097 dd54ff ffe5ff', e='072b38 0b765c 58dd89 eaff9b',
              r='410e35 a12549 ff6752 ffd488', h='31162a 66332d b86a39 ffcd77',
              p='613342 b67044 fbd28b fffbdc', d='09071c 201938 41375a 93839b')
Y, X = np.mgrid[:N,:N].astype('f')/S
rng = np.random.default_rng(47)
grain = rng.normal(0, 3, X.shape)
for size, power in [(36,7),(99,5),(180,4)]:
    noise = Image.fromarray(rng.normal(128,power,(size,size//2)).astype('uint8'))
    grain += np.asarray(noise.resize((N,N),Image.Resampling.BICUBIC)).astype(float)-128
pal = {}
for key, colors in paints.items():
    rgb = np.array([list(bytes.fromhex(i)) for i in colors.split()])
    pal[key] = np.stack([np.interp(np.arange(256),[0,99,192,255],a) for a in rgb.T],1)

def pt(x,y):
    return round(x*S),round(y*S)

def shape(points, col, edge=1.8, smooth=False, angle=0, exposure=0):
    """Closed contour with a curved light ramp, edge reflection and dry-brush grain."""
    if smooth:
        curve = []
        for i in range(len(points)):
            a,b,c,d = (np.array(points[j%len(points)]) for j in range(i-1,i+3))
            for t in np.arange(0,1,.08):
                curve.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
        points = curve
    pts = [pt(*p) for p in points]
    draw = ImageDraw.Draw(im)
    if edge:
        draw.line(pts+[pts[0]],INK,round(edge*S*2),joint='curve')
    if col not in pal:
        draw.polygon(pts,col)
        return
    mask = Image.new('L',im.size)
    ImageDraw.Draw(mask).polygon(pts,255)
    box = mask.getbbox()
    if not box:
        return
    l,t,r,b = box
    ix = np.s_[t:b,l:r]
    u = (X[ix]*S-l)/(r-l)
    v = (Y[ix]*S-t)/(b-t)
    q = u+angle*(v-.5)
    light = 165-83*v+86*np.cos((q-.28)*5)+exposure
    light += 72*np.exp(-((q-.19)*13)**2)+90*np.exp(-((u-.96)*15)**2)
    light += 44*np.exp(-((v-.07)*14)**2)
    rgb = pal[col][np.clip(light,0,255).astype(int)]+grain[ix][...,None]
    im.paste(Image.fromarray(np.clip(rgb,0,255).astype('uint8')),box,mask.crop(box))

def poly(col,*coords,**kw):
    shape(list(zip(coords[::2],coords[1::2])),col,**kw)

def oval(x,y,w,h,col,rot=0,edge=1.5,**kw):
    a = rot*pi/180
    shape([(x+w*cos(t)*cos(a)-h*sin(t)*sin(a),y+w*cos(t)*sin(a)+h*sin(t)*cos(a))
           for t in np.arange(0,6.28,.12)],col,edge,**kw)

def line(col,width,*coords):
    ImageDraw.Draw(im).line([pt(x,y) for x,y in zip(coords[::2],coords[1::2])],
                            col,round(width*S),joint='curve')

def star(x,y,r,c=LIGHT):
    shape([(x+sin(i*pi/4)*r*k*.8,y+cos(i*pi/4)*r*k)
           for i,k in enumerate([1,.23]*4)],c,0)

def gem(x,y,w,h,c):
    poly(c,x,y-h,x+w,y,x,y+h,x-w,y)
    poly(paints_color(c),x,y-h,x-1,y+1,x-w,y,edge=0)
    poly('#ffffff',x,y-h,x+2,y-3,x-4,y,edge=0)
    poly('#321949',x,y+h,x+1,y+2,x+w,y,edge=0)

def paints_color(c):
    return '#'+paints[c].split()[-1]

def ring(x,y,w,h,col,thick,rot=0):
    old = im.copy()
    oval(x,y,w,h,col,rot)
    oval(x,y,w-thick,h-thick,INK,rot,edge=1)

    before = im.copy()
    im.paste((0,0,0,0),(0,0,N,N))
    oval(x,y,w-thick,h-thick,'white',rot,edge=0)
    hole = im.getchannel('A')
    im.paste(before)
    im.paste(old,mask=hole)

def leaf(x,y,a,b,c):
    dx,dy = a-x,b-y
    u,v = -dy*.17,dx*.17
    shape([(x,y),(x+dx*.47+u,y+dy*.47+v),(a,b),(x+dx*.6-u,y+dy*.6-v)],c,1.15,True)
    line(paints_color(c),1.25,x,y,x+dx*.75,y+dy*.75)

def lily(x,y,r,c):
    for i in range(6):
        a = i*pi/3
        leaf(x,y,x+r*sin(a),y-r*cos(a),c)
    oval(x,y,r*.23,r*.23,G)
    star(x,y,r*.39)

def bolt(x,y,k,c):
    poly(c,*[v*k+(x if i%2==0 else y) for i,v in enumerate(
        [26,-43,-20,-2,-3,1,-32,44,22,-7,5,-9])],edge=1.2)

def crystal(i):
    c = [C,E,B,V,G][i]
    if i==4:
        poly(G,64,108,17,59,23,35,44,24,64,40,83,24,105,34,111,59)
        for a,b,d,e in [(17,59,44,24),(44,24,64,40),(64,40,83,24),(83,24,111,59),(111,59,64,108),(64,108,17,59)]:
            poly(G,a,b,d,e,64,61,edge=.55,exposure=a-52)
        star(63,60,25)
        return
    for x,y,w,h,sk in [[(45,98,21,61,-24),(67,107,29,91,14),(84,101,15,43,18)],
                         [(54,104,25,78,-26),(68,108,21,94,23),(82,102,13,50,24)],
                         [(63,110,39,94,0)],
                         [(42,106,14,60,-18),(58,107,19,93,-4),(76,100,15,75,27)]][i]:
        tip=(x+sk,y-h)
        l=(x-w+sk*.5,y-h*.62)
        r=(x+w+sk*.5,y-h*.69)
        m=(x+sk*.63-w*.22,y-h*.47)
        for pts,exp in [([tip,l,m],61),([tip,m,r],-12),([l,m,(x,y)],-21),([m,r,(x,y)],-64)]:
            shape(pts,c,.8,angle=sk/h,exposure=exp)
        line(paints_color(c),1.7,*tip,*l,*m,x,y-4)
    star(42,44,9)
    star(94,76,5)

def plant(i):
    if i<2:
        c = [R,C][i]
        for x,y,k in [(55,56,1),(91,80,.57)]:
            def cap(col,coords):
                shape([(x+a*k,y+b*k) for a,b in coords],col,1.8,True)
            cap(P,[(-7,0),(-10,23),(-17,44),(-4,53),(13,49),(8,22),(11,0)])
            cap(H if not i else B,[(-39,3),(-7,-9),(40,3),(10,17),(-23,14)])
            for a in range(-30,36,8):
                line('#ffd99d' if not i else '#adffff',1,x,y+3*k,x+a*k,y+(15-abs(a)*.27)*k)
            cap(c,[(-42,5),(-30,-19),(-6,-36-i*7),(11,-32),(31,-10),(43,6),(2,2)])
            for a,b,r in [(-17,-17,6),(3,-24,4),(19,-8,3),(-30,-6,2)]:
                oval(x+a*k,y+b*k,r*k,r*k*.72,LIGHT,-30,0)
        for a in (20,31,79):
            leaf(54,110,a,87+(a%12),E)
    elif i in (2,5):
        c = SIL if i==2 else V
        line(INK,6,32,110,61,78,76,36)
        line('#d6e69f',3,32,110,61,78,76,36)
        for j in range(4 if i==2 else 7):
            t=j/(4 if i==2 else 7)
            x,y=40+37*t,100-62*t
            leaf(x,y,x-26+12*t,y-33,c)
            leaf(x,y,x+43-9*t,y-7-13*t,c)
        if i==5:
            ring(84,30,17,16,V,7)
            oval(82,33,6,6,C)
        else:
            line('#dac28f',2,33,110,56,83,74,37,94,14)
            leaf(72,45,94,13,E)
    elif i==3:
        for a,b in [(14,51),(27,19),(103,24),(113,51)]:
            leaf(65,47,a,b,E)
        for x,y in [(65,35),(44,48),(87,51),(65,93),(45,76),(85,77),(65,59),(33,63)]:
            oval(x,y,15,16,V,exposure=-34)
            oval(x-4,y-7,5,3,'#ffe6fd',-30,0)
            star(x+3,y+9,4,INK)
    elif i==4:
        leaf(51,108,103,71,E)
        leaf(52,108,18,73,E)
        lily(63,57,50,B)
        lily(63,57,30,C)
    else:
        for a,b in [(27,21),(62,9),(103,25)]:
            leaf(65,52,a,b,E)
        poly(H,41,41,78,35,92,57,76,86,99,101,75,98,62,86,41,111,48,84,30,67,smooth=True)
        for y in (52,65,77):
            line('#ffab56',2,40,y,54,y+5,71,y-2)
        star(55,56,7)

def flask(i):
    c=[E,C,E,E,B,R][i]
    w=[38,24,41,40,33,36][i]
    neck=[14,10,31,11,17,13][i]
    y=[30,26,46,27,31,29][i]
    side=[[(14,49),(36,68),(35,94),(22,108)],
          [(10,46),(24,65),(19,90),(5,112)],
          [(31,59),(41,70),(37,101),(29,107)],
          [(11,50),(27,77),(40,99),(33,108)],
          [(17,47),(33,60),(33,93),(18,109)],
          [(13,44),(36,65),(31,89),(8,110)]][i]
    def sym(pts):
        return [(64+x,b) for x,b in pts]+[(64-x,b) for x,b in pts[::-1]]
    shape(sym([(neck,y)]+side),SIL,2.4,i in (0,1,5),exposure=-50)
    shape(sym([(x-4,b-4) for x,b in side[1:]]),c,1,i in (0,1,5))
    x,b=side[1]
    oval(64,b-3,x-5,5,c,edge=.8,exposure=52)
    for a,b in [(0,85),(7,75),(-5,91)]:
        oval(64+a,b,2,2,LIGHT,edge=0)
    shape(sym([(neck-1,y-14),(neck-3,y+3)]),H)
    oval(64,y-14,neck-1,4,P)
    for off in (0,8):
        oval(64,y+off,neck+6,6,G if off else SIL)
    line('#fffee5',3,64-x+10,side[1][1],64-x+9,side[1][1]+13)
    if i in (0,2):
        leaf(65,y+10,26,y-5,E)
        leaf(65,y+10,39,y+32,E)
    elif i==3:
        bolt(64,82,.46,LIGHT)
    elif i==4:
        gem(64,47,10,14,B)
        line('#8cffff',2,38,85,63,87,90,85)
    elif i==5:
        gem(64,72,14,19,R)
    star(64-x+9,side[1][1]+3,6)

def scroll(i):
    c=[H,B,V,B,V][i]
    if i<2:
        poly(P if i==0 else B,43,23,84,23,84,104,43,104)
        for y in [23,104]:
            poly(G if i else H,39,y-6,89,y-6,89,y+6,39,y+6)
            oval(64,y-6,25,5,P if not i else G)
            oval(64,y-6,14,2,D,edge=.6)
        line('#512139',8,42,56,84,69)
        line('#ffe190',3,42,55,84,68)
        oval(64,63,14,14,R if not i else G)
        gem(64,63,7,10,c)
    else:
        poly(P,30,26,98,26,92,54,98,100,28,100,35,67)
        for y in (24,102):
            poly(P,25,y-8,100,y-8,100,y+8,25,y+8)
            oval(100,y,6,8,H)
            oval(100,y,3,4,D,edge=.5)
            for x in (32,86):
                poly(c,x,y-9,x+7,y-9,x+7,y+9,x,y+9,edge=.9)
        oval(64,63,27,28,G)
        oval(64,63,23,24,c)
        if i==2:
            poly(LIGHT,51,47,77,47,67,63,77,79,51,79,61,63,edge=1)
            oval(64,74,7,3,G,edge=0)
        elif i==3:
            ring(64,64,16,16,G,4)
            star(64,63,18)
        else:
            bolt(64,63,.54,LIGHT)

def book(i):
    c=[E,V,B,D][i]
    metal=[H,SIL,G,G][i]
    if i==2:
        for j in range(3):
            x=21+j*6
            poly(P,x,29-j*7,x+67,36-j*7,x+62,113-j*7,x-4,104-j*7)
        poly(B,40,23,96,30,91,92,35,86)
        oval(65,57,24,13,P,-20)
        oval(65,57,10,11,B)
        star(65,55,7)
        return
    poly(c,25,24,96,15,104,97,34,111)
    poly(P,31,84,98,78,104,94,36,106)
    line('#9e542c',2,42,100,99,90)
    poly(c,24,23,94,12,101,84,31,97)
    poly(metal,24,23,38,21,45,95,31,97)
    for y in (35,77):
        line('#ffd882',4,25+(y-35)*.1,y,40+(y-35)*.1,y-3)
    poly(metal,73,16,94,12,96,34)
    poly(metal,80,88,101,84,99,65)
    if i==0:
        poly(H,40,53,104,45,104,58,40,67)
        oval(68,56,17,18,R)
        leaf(60,65,78,43,G)
    elif i==1:
        lily(68,53,28,V)
    else:
        line('#cf8935',6,40,32,91,74)
        line('#ffd68b',5,47,81,88,24)
        ring(67,53,22,23,G,5)
        gem(67,53,12,19,V)

def relic(name):
    if name=='pilgrim_bell':
        ring(64,31,14,18,G,6)
        poly(SIL,53,35,75,35,88,50,94,76,107,94,64,102,21,94,34,74,41,48,smooth=True)
        oval(64,95,44,14,G)
        oval(64,97,38,9,D)
        oval(64,38,18,5,G)
        line('#62353a',4,35,74,62,69,93,74)
        star(50,52,9)
    elif name in ('river_charm','ward_charm'):
        ring(63,31,15,22,G,5)
        if name=='river_charm':
            ring(63,72,39,41,H,9,21)
            ring(63,72,33,36,E,20,21)
            for x,y in [(35,89),(59,39),(88,91)]:
                oval(x,y,8,7,G)
        else:
            gem(64,71,41,45,V)
            lily(64,70,30,SIL)
    elif name=='cobalt_mirror':
        for a in (0,2*pi/3,4*pi/3):
            gem(64+42*sin(a),64-42*cos(a),11,16,SIL)
        oval(64,64,40,40,SIL)
        oval(64,64,33,33,B)
        line('#a3eaff',4,39,69,64,38)
        line('#ffffff',2,48,73,70,45)
        star(80,73,10)
    elif name=='aether_focus':
        gem(64,48,19,35,C)
        poly(B,17,30,42,50,49,68,64,76,80,67,87,47,111,30,99,78,73,95,55,95,28,76)
        gem(64,93,16,22,G)
        gem(64,91,9,14,B)
    elif name=='moonbone_idol':
        poly(P,40,17,63,33,87,17,83,48,76,62,89,93,63,107,41,91,51,61,42,50,smooth=True)
        oval(64,50,18,14,D)
        oval(64,50,6,10,V)
        star(64,48,6)
        for x,y in [(32,77),(96,77),(48,94),(80,94),(64,100)]:
            gem(x,y,12,18,V)
    elif name=='void_prism':
        for y,c in [(47,'#ff626c'),(67,'#59ffbc'),(87,'#629aff')]:
            line(c,5,66,64,115,y)
        line('white',4,12,62,56,64)
        poly(D,61,19,101,92,65,108,23,91)
        poly(V,61,19,65,108,23,91,exposure=-48)
        line('#ffafff',2,23,91,65,76,101,92)
        star(62,65,15)
    elif name=='fractured_crown':
        poly(G,14,33,43,61,62,19,69,40,60,50,72,49,83,62,114,31,100,93,64,105,27,93)
        poly(G,26,79,64,88,102,79,100,95,64,104,28,95)
        for x,y in [(17,35),(63,22),(111,34),(40,77),(88,77)]:
            gem(x,y,7,10,V)
        gem(64,80,14,20,R)
        star(60,74,8)
    elif name=='floppy_cipher':
        poly(G,19,17,96,17,110,31,110,110,19,110)
        poly(D,23,21,94,21,106,33,106,106,23,106)
        poly(G,36,18,91,18,91,53,36,53)
        poly(D,69,23,82,23,82,48,69,48)
        poly(H,33,107,33,61,96,61,96,107)
        poly(D,38,107,38,65,91,65,91,107)
        ring(64,85,17,16,G,3)
        for x,sign in [(41,1),(88,-1)]:
            line('#ffcb56',1.7,x,69,x+sign*6,69,x,77,x,91,x+sign*6,99,x,99)
        gem(64,85,9,14,G)
        star(64,85,10)
        for x in (26,102):
            oval(x,100,3,3,G,edge=.5)
        star(39,23,9)
    elif name=='sector_zero_astrolabe':
        ring(64,64,44,44,G,8)
        for a in (-46,46):
            ring(64,64,21,54,G,5,a)
        for x,y in [(64,20),(64,108),(20,64),(108,64)]:
            gem(x,y,8,10,B)
        star(35,33,9)
    else:
        raise KeyError(name)

def magic(i):
    if i==0:
        poly(B,113,14,87,66,95,61,59,102,26,96,20,72,60,36,55,49)
        poly(C,98,29,62,84,39,88,45,67,edge=0)
        oval(43,83,24,24,C)
        star(43,83,24,'white')
    elif i==1:
        ring(64,64,39,36,B,9,-34)
        bolt(64,64,1.18,C)
        bolt(64,64,.84,'white')
    elif i==2:
        poly(G,64,12,108,29,99,78,64,116,29,78,20,29)
        poly(B,64,21,100,35,91,75,64,104,37,75,28,35)
        poly(C,64,23,64,101,39,74,29,36,edge=0)
        star(64,58,32)
    elif i==3:
        for j,c in enumerate([B,V,C]):
            x=33+j*28
            poly(c,x-20,26,x+24,63,x-20,102,x+1,63)
        star(96,59,17)
    elif i==4:
        for a in (0,60,-60):
            ring(64,63,21,51,V,6,a)
        gem(64,64,13,20,C)
    elif i==5:
        ring(64,64,37,37,G,5)
        shape([(64+sin(i*pi/8)*k,64+cos(i*pi/8)*k)
               for i,k in enumerate([54,16,44,16]*4)],G)
        star(64,64,39,'white')
    else:
        poly(H,23,33,42,18,64,25,89,17,104,34,92,50,108,91,82,109,39,109,19,88,35,50,smooth=True)
        poly(H,22,34,104,34,92,70,64,84,35,70)
        line('#ffd487',2,28,41,40,66,64,77,88,66,99,41)
        ring(64,58,12,15,G,5)
        poly(G,47,58,81,58,81,84,47,84)
        oval(64,68,5,6,INK,edge=0)
        line(INK,5,64,68,64,78)

def catalog():
    gd = (LAB/'scripts/cozy_economy.gd').read_text(encoding='utf8')
    table = gd.split('const ITEMS := {')[1].split('\n}')[0]
    keys = re.findall(r'^\s*"([a-z_0-9]+)":\s*\{\s*$', table, re.M)
    assert keys and keys == re.findall(r'"id": "([^"]+)"',table)
    return keys

spells = ['spell_'+s for s in 'arcane_bolt aether_surge arcane_aegis phase_blink aether_snare starlight_nova'.split()]+['ui_safe_pocket']
groups = [
    (crystal,'frag_miststone frag_verdant_shard frag_aetherite frag_voidglass frag_astral_heart'),
    (plant,'twilight_cap moonveil_shroom silverleaf_herb duskberry_cluster starbloom_lily aether_fern gloomroot_tuber'),
    (flask,'moss_tonic mana_phial greater_salve trail_elixir aether_draught deep_restorative'),
    (scroll,'ash_scroll lapis_scroll scroll_time_ward scroll_astral_recall scroll_chain_surge'),
    (book,'wax_grimoire orchid_codex oracle_codex_folio astral_ward_grimoire'),
    (magic,' '.join(spells))]
artists = {key:(fn,i) for fn,keys in groups for i,key in enumerate(keys.split())}

def render(key):
    global im
    im = Image.new('RGBA',(N,N))
    fn,i = artists.get(key,(relic,key))
    fn(i)
    if fn in (book,scroll,flask) or key in ('pilgrim_bell','floppy_cipher'):
        angle = {book:-5,scroll:28 if i in (0,1) else -10,flask:9}.get(fn,-9)
        im = im.rotate(angle,Image.Resampling.BICUBIC,expand=True)
    crop = im.crop(im.getbbox())
    crop.thumbnail((98*S,98*S),Image.Resampling.LANCZOS)
    result = Image.new('RGBA',(N,N))
    result.paste(crop,((N-crop.width)//2,(N-crop.height)//2))
    # Bloom only from the brightest paint, retaining the ink edge.
    light = ImageChops.multiply(result.convert('L').point(lambda x:max(0,(x-180)*3)),result.getchannel('A'))
    halo = result.filter(ImageFilter.GaussianBlur(3*S))
    halo.putalpha(light.filter(ImageFilter.GaussianBlur(3*S)).point(lambda x:x*.64))
    result = Image.alpha_composite(halo,result)
    return result.resize((128,128),Image.Resampling.LANCZOS)

def sheet(keys):
    tile = 176
    art = Image.new('RGB',(tile*5+24,154*((len(keys)+4)//5)+24),'#101022')
    draw = ImageDraw.Draw(art)
    try:
        font = ImageFont.truetype('consola.ttf',13)
    except OSError:
        font = ImageFont.load_default(size=12)
    for j,key in enumerate(keys):
        x,y = 12+j%5*tile,12+j//5*154
        draw.rounded_rectangle((x+3,y+3,x+tile-3,y+150),10,'#22233f','#444460',1)
        icon = Image.open(OUT/(key+'.png'))
        art.paste(icon,(x+1,y),icon)
        small = icon.resize((48,48),Image.Resampling.LANCZOS)
        art.paste(small,(x+120,y+70),small)
        draw.text((x+88,y+135),key,'#e8d9c5',font,anchor='mm')
    art.save(DOC/'ab_07_item_icons.png')

if __name__ == '__main__':
    keys = catalog()+spells
    assert len(set(keys))==len(keys) and set(artists)<=set(keys)
    OUT.mkdir(exist_ok=True,parents=True)
    DOC.mkdir(exist_ok=True,parents=True)
    for key in keys:
        icon=render(key)
        icon.save(OUT/(key+'.png'))
    sheet(keys)
    print(len(keys),'icons')


