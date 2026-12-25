"""A4 • Run via run_blender.ps1, then stitch_ab_04.py with system Python/Pillow.
A4_MODE=build skips proof; A4_MODE=proof uses existing GLBs.
All geometry is drawn in metres, Blender Z up. Each model has one small
hand-patterned, palette-quantised pigment sheet and a matching PBR sheet.
"""
import bpy, json, os, random, struct, subprocess, zlib
from pathlib import Path
from collections import defaultdict
from math import pi, tau, sin, cos, sqrt
from mathutils import Vector as V, Matrix
import numpy as np

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME / 'cozy_lab/assets/models_v2'
SHEET = GAME.parent / 'docs/phase6_ab/ab_04_env_forage_burrow.png'
OUT.mkdir(exist_ok=True, parents=True)
SHEET.parent.mkdir(exist_ok=True, parents=True)
X,Y,Z = (V(a) for a in ((1,0,0),(0,1,0),(0,0,1)))
O = V((0,0,0))
def ray(a): return V((cos(a),sin(a),0))
def angles(n,off=0): return [off+i*tau/n for i in range(n)]
def rgb(h): return np.array(list(bytes.fromhex(h)))
def chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
def png(a,colors):
    rows = b''.join(b'\0'+row.tobytes() for row in a)
    header = struct.pack('>IIBBBBB',512,512,8,3,0,0,0)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'PLTE',bytes(colors))
            +chunk(b'IDAT',zlib.compress(rows,9))+chunk(b'IEND',b''))

def paint(keys):
    """Tile borders duplicate edge texels. V grows from root to tip."""
    base,orm = [np.zeros((512,512),np.uint8) for _ in range(2)]
    palette,finish = [],[]
    v,u = np.mgrid[0:128,0:128]
    u = np.clip((u-5)/117,0,1)
    v = 1-np.clip((v-5)/117,0,1)
    for i,key in enumerate(keys):
        dark,light,kind = inks[key]
        rng = random.Random(800+i)
        r = rng.random
        warp = u+.023*np.sin(10*v+8*u)+.014*np.cos(20*v+17*u)
        brush = .05*np.sin(38*warp+v*6)+.035*np.cos(94*warp-v*9)+.03*np.sin(30*v+10*u)
        f = .20+.61*v+brush+.06*np.sin(12*u-4*v)
        rough,metal=.8,0
        if kind == 'leaf':
            x = np.abs(u-.5)
            f += .22*(u>.5)-.38*x+.32*(x<.021)
            f += .13*(np.abs((v-x*.41+u*.025)*6%1-.5)<.06)
            f += .26*(x>.465)
        if kind == 'cap':
            f = .24+.6*v+.12*np.sin(18*u+2*v)+brush+.14*(v<.085)
            for x,y,w in [(.16,.27,.063),(.47,.57,.094),(.81,.38,.054),(.70,.19,.022),
                          (.26,.32,.025),(.70,.72,.061),(.28,.77,.041),(.53,.29,.03),
                          (.36,.47,.026),(.10,.59,.024),(.91,.64,.022)]:
                d = np.hypot((u-x)*(1.34-.59*y),(v-y))
                f = np.where(d<w, .94, np.where(d<w+.01, f-.14, f))
        if kind == 'grain':
            d = v+.04*np.sin(7*u+11*v)+.033*np.sin(19*v+3*u)
            f = .35+.36*v+.11*np.sin(66*d)+.07*np.cos(126*d)+brush
        if kind == 'hide':
            f += .08*np.sin(warp*172+np.sin(v*63)*3)+.05*np.cos(180*v+u*31)
            f += .2*((v>.965)|(v<.03))
            rough=.59
        if kind == 'stars':
            f = .25+.35*v+brush+.43*((u<.035)|(u>.965))
            for j in range(30):
                x,y,w=r(),r(),.014+r()*.036
                d = (np.abs(u-x)**.55+np.abs(v-y)**.55)
                f = np.where(d<w**.55,1,f)
        if kind in ('gem','metal'):
            f += .15*np.sin(11*u+4*v)+.11*(v>u*.5+.23)+.23*(u<.06)
            rough,metal=(.22,.04) if kind=='gem' else (.38,.78)
            if key in ('ice','sea','glint'):
                f=.07+.78*v+.16*u+.045*np.cos(31*u+v*3)+.09*(u<.058)
                f+=.10*(v>.59*u+.23)+.073*(v>.78-.38*u)
        if kind=='moss':
            f += .09*np.sin(warp*53+v*54)+.10*np.cos(37*v+18*u)
        a,b=i%4*128,i//4*128
        window = np.s_[b:b+128,a:a+128]
        base[window] = 16*i+np.clip(f*15,0,15).astype('u1')
        orm[window] = 16*i+np.clip(7+brush*28+v*3,0,15).astype('u1')
        for q in range(16):
            t=q/15
            if kind=='cap' and q>=14: c=rgb('ffe5ae')
            elif kind=='stars' and q>=14: c=rgb('ffdb9d')
            else: c=rgb(dark)*(1-t)+rgb(light)*t
            palette.extend(c.astype('u1'))
            finish.extend((255,round((rough+.11-.2*t)*255),round(metal*255)))
    return png(base,palette),png(orm,finish)

inks = {}
def ink(key,low,high,style='wash'):
    inks[key]=(low,high,style)
ink('soil','28172b','956445','moss')
ink('moss','173933','aed152','moss')
ink('deep','0b2930','518250','moss')
ink('fern','104043','a6d36c','leaf')
ink('jade','13565a','c8ffcc','leaf')
ink('bark','281728','ba6940','grain')
ink('timber','49202a','f4a353','grain')
ink('gold','77381d','ffdd7b','metal')
ink('rope','83462a','ffdc94')
ink('iron','191a30','877d73','metal')
ink('stone','232239','83767b','moss')
ink('slate','1a2033','555e66','moss')
ink('amber','c04518','fffba1','gem')
ink('aqua','008598','b5fff9','gem')
ink('void','070511','241229')
ink('gill','af5850','ffdf9a','grain')
ink('ivory','79404a','ffedc7')
ink('velvet','461234','fa6974','cap')
ink('blush','692142','ffac67','cap')
ink('mint','2d8471','efffc6','leaf')
ink('lily','227cb9','c2fff7','leaf')
ink('pearl','78ccdf','fff6ef','leaf')
ink('plum','23152e','765481','leaf')
ink('pine','082239','249575','leaf')
ink('berry','670d54','ff5997','gem')
ink('ripe','780d3f','ff9569','gem')
ink('ice','29227c','9affff','gem')
ink('sea','17224f','44e8fa','gem')
ink('glint','5fb5e9','eaffff','gem')
ink('hide','45202a','bc6130','hide')
ink('flap','6e2924','ee9650','hide')
ink('belt','261729','884430','hide')
ink('roll','311935','bb71a8','stars')
ink('plush','3a1d45','794a86')
ink('paper','be7037','fff5b2','grain')
ink('wine','731932','dc3b3b')

def part(name):
    global active
    active=name
def face(points,key,uv=None,smooth=None):
    if uv is None: uv=((0,0),(1,0),(1,1),(0,1))[:len(points)]
    for i in range(1,len(points)-1):
        ids=(0,i,i+1)
        p=[tuple(points[k]) for k in ids]
        if (V(p[1])-V(p[0])).cross(V(p[2])-V(p[0])).length_squared<1e-17: continue
        groups[active].append((key,p,[uv[k] for k in ids],smooth))
def wall(lo,hi,key,v0=0,v1=1,smooth=None,wrap=True,repeat=False):
    n=len(lo) if wrap else len(lo)-1
    for i in range(n):
        j=(i+1)%len(lo)
        s,t=(0,1) if repeat else (i/n,(i+1)/n)
        face([lo[i],lo[j],hi[j],hi[i]],key[i%len(key)] if type(key)==list else key,
             [(s,v0),(t,v0),(t,v1),(s,v1)],smooth)
def lid(ring,key,flip=False):
    n=len(ring)
    uv=[(.5+.45*cos(a),.5+.45*sin(a)) for a in angles(n)]
    step=-1 if flip else 1
    face(ring[::step],key,uv[::step])
def lathe(at,rings,key,n=8,axis=Z,smooth=True,caps=True,off=0,noise=0,stretch=1):
    axis=axis.normalized()
    u=(Y if abs(axis.z)>.9 else Z).cross(axis).normalized()
    w=axis.cross(u)*stretch
    curve=[]
    for level,r,*drift in rings:
        p=V(at)+axis*level+(V(drift[0]) if drift else O)
        curve.append([p+(u*cos(a)+w*sin(a))*r*(1+noise*sin(a*3+level*6)) for a in angles(n,off)])
    g=object() if smooth else None
    for k in range(len(curve)-1):
        v0,v1=k/(len(curve)-1),(k+1)/(len(curve)-1)
        if key in ('velvet','blush'):
            loop=curve[k]+curve[k][:1]
            above=curve[k+1]+curve[k+1][:1]
            for segment in range(4):
                sl=slice(segment*n//4,(segment+1)*n//4+1)
                wall(loop[sl],above[sl],key,v0,v1,g,wrap=False)
        else:
            wall(curve[k],curve[k+1],key if type(key)==str else key[k],v0,v1,g)
    if caps:
        lid(curve[0],key if type(key)==str else key[0],True)
        lid(curve[-1],key if type(key)==str else key[-1])
    return curve
def tube(a,b,r,key,n=6,r2=None,caps=True,smooth=False):
    d=V(b)-V(a)
    return lathe(a,[(0,r),(d.length,r if r2 is None else r2)],key,n,d,smooth,caps)
def ball(p,r,key,n=7,sz=1,sy=1,smooth=True):
    lathe(p,[(-r*sz,0),(-.44*r*sz,.92*r),(.36*r*sz,r),(r*sz,0)],key,n,
          smooth=smooth,caps=False,stretch=sy)
def box(p,half,key,rot=0):
    rot=Matrix.Rotation(rot,3,'Y') if isinstance(rot,(int,float)) else rot
    x,y,z=half
    rings=[[V(p)+rot@V((i*x,j*y,k*z)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]] for k in [-1,1]]
    wall(*rings,key,repeat=True)
    lid(rings[0],key,True)
    lid(rings[1],key)
def branch(path,radii,key,n=6,caps=True):
    pts=list(map(V,path))
    g=object()
    old=None
    for i,(p,r) in enumerate(zip(pts,radii)):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if i==0:
            u=tangent.cross(Y if abs(tangent.y)<.93 else X).normalized()
        v=tangent.cross(u).normalized()
        u=v.cross(tangent)
        ring=[p+(u*cos(a)+v*sin(a))*r for a in angles(n)]
        if i: wall(old,ring,key,(i-1)/(len(pts)-1),i/(len(pts)-1),g)
        elif caps: lid(ring,key,True)
        old=ring
    if caps: lid(old,key)

def blade(base,a,length,width,rise,bow,key,steps=4,tilt=0,bend=0,bank=0):
    """Folded leaf with a pronounced midrib, narrowed tip and swept spine."""
    transform=Matrix.Rotation(tilt,3,'X')
    d=transform@ray(a)
    across=transform@ray(a+pi/2)
    up=transform@Z
    g=object()
    for k in range(steps+1):
        t=k/steps
        p=V(base)+d*length*t+up*(rise*t+bow*sin(t*pi))+across*(bend*t*t)
        w=width*sin(pi*t)**.7*(.78+.42*t) if 0<k<steps else 0
        row=[p+up*(.24*w)+s*w*(across+bank*up) if s else p for s in [-1,0,1]]
        if k:
            wall(row,old,key,t,(k-1)/steps,g,wrap=False)
        old=row
def ground(r,n=11):
    lathe(O,[(0,r*.83),(.035,r),(.075,r*.78),(.092,0)],['soil','deep','moss'],n,
          smooth=False,noise=.065,stretch=.82)
def tuft(p,a,l):
    for i in [-1,0,1]:
        blade(p,a+i*.85,l*.65,l*.14,l*(1-abs(i)*.32),l*.12,'fern',3)


def mushroom():
    part('Mycelium')
    ground(.377)
    for j,a in enumerate(angles(8,.16)):
        ball(ray(a)*.268+Z*.055,.057+.017*sin(j*2),'moss' if j%3 else 'deep',5,.68,1.25,False)
    for a in [.3,2.96,4.3,5.5]: tuft(ray(a)*.249+Z*.066,a,.096)
    for i,(x,y,h,r,n,lean) in enumerate([(0,.034,.429,.243,16,-.15),(-.192,-.089,.249,.152,11,-.36),(.203,-.11,.197,.123,10,.39)]):
        c=V((x,y,h))
        normal=V((lean,.278 if i==0 else .02,1)).normalized()
        part('VelvetCaps')
        branch([(x*.68,y*.6,.045),(x*.76+.023,y,h*.37),(x+.013,y,h*.72),c-normal*.024,c+normal*.05],
               [r*.43,r*.376,r*.24,r*.26,r*.47],'ivory',9 if not i else 6,False)
        lathe(c,[(-.07*r,.23*r),(-.02*r,.71*r),(.112*r,.982*r)],'gill',n,normal,caps=False)
        # Teeth stand proud of the shadowed underside.
        u=Y.cross(normal).normalized()
        w=normal.cross(u)
        for a in angles(n*2):
            d=u*cos(a)+w*sin(a)
            side=(u*sin(a)-w*cos(a))*.032*r
            p=c+d*.27*r-normal*.063*r
            q=c+d*.94*r+normal*.099*r
            m=c+d*.67*r-normal*.089*r
            face([p-side,q,m],'ivory')
            face([p+side,m,q],'ivory')
        part('CapGlow')
        lathe(c,[(.052*r,.914*r),(.095*r,1.012*r),(.17*r,.996*r)],'amber',n,normal,caps=False,noise=.027)
        part('VelvetCaps')
        lathe(c,[(.146*r,.999*r),(.272*r,.96*r),(.546*r,.787*r),(.778*r,.521*r,-u*.046*r),
                 (.874*r,.248*r,-u*.119*r),(.9*r,0,-u*.13*r)],
              'velvet' if i!=2 else 'blush',n,normal,caps=False,noise=.035)

def herb():
    part('Rosette')
    ground(.197,9)
    for j,(count,l,h,w) in enumerate([(10,.339,.098,.082),(8,.246,.215,.062),(5,.135,.293,.056)]):
        for i,a in enumerate(angles(count,j*.65)):
            blade((0,0,.05),a,l*(1+.08*sin(i*7)),w,h+.046*cos(3*a),.076,
                  ['fern','jade','mint'][j],6,bend=.052*sin(i+1),bank=.31*sin(i*5))
    for j,(p,s,tilt) in enumerate([((.02,.032,.459),1,.83),((-.194,-.035,.326),.55,.66),((.204,.01,.353),.39,1.04)]):
        center=V(p)
        part('Stalks')
        branch([(0,0,.053),(-.042+p[0]*.28,.02,.208),(p[0]-.017,p[1]+.032,p[2]-.05),p],[.019*s,.014*s,.012*s,.023*s],'jade',6,False)
        up=Matrix.Rotation(tilt,3,'X')@Z
        part('PetalGlow')
        for i,a in enumerate(angles(6,.27)):
            blade(center,a,.189*s,.058*s,.034*s,-.024*s,'lily',5,tilt,.019*s)
            if j==0: blade(center,a+.53,.118,.033,.058,-.008,'pearl',4,tilt,-.014)
        part('Stalks')
        ball(center+up*.021*s,.033*s,'gold',7)
        if j==0:
            for a in angles(6):
                pt=center+up*.045+Matrix.Rotation(tilt,3,'X')@ray(a)*.033
                tube(center,pt,.003,'rope',4,caps=False)
                ball(pt,.007,'amber',4)

def berry():
    part('Bramble')
    ground(.32)
    for a in angles(5):
        d=ray(a)
        branch([O+Z*.04,d*.171+Z*.207,d*.258+Z*.403],[.046,.034,.01],'bark',5,False)
    ball((0,0,.399),.334,'deep',9,1.04)
    for j,(n,r,z,length) in enumerate([(11,.154,.34,.34),(12,.13,.48,.36),(10,.097,.611,.33),(8,.049,.69,.276),(6,0,.72,.185)]):
        for i,a in enumerate(angles(n,j*1.79)):
            key=['plum','pine','pine','fern','pine'][((i*3+j)%5)]
            blade(ray(a)*r+Z*(z+.027*sin(i*5)),a,length,.132 if j<3 else .105,
                  -.18+.046*j+.047*sin(i*8),.079+.014*j,key,4,bend=.055*cos(i),bank=.34*sin(i))
    for i,a in enumerate([-1.37,-2.36,-.49,.52,2.38,-1.93]):
        d=ray(a)
        u=ray(a+pi/2)
        p=d*(.431 if i!=5 else .317)+Z*[.462,.368,.388,.438,.452,.65][i]
        part('Bramble')
        tube(p-d*.132+Z*.107,p,.014,'timber',5,caps=False)
        for k in [-1,1]:
            blade(p+Z*.049-d*.022,a+k*1.16,.132,.051,.017,.038,'fern',3)
        part('BerryGlow')
        for j,(x,y,z) in enumerate([(-.059,0,0),(.057,-.001,.005),(0,.038,-.081),(0,.088,.016)]):
            q=p+u*x+d*y+Z*z
            ball(q,.059 if j!=2 else .052,'berry' if (i+j)%4 else 'ripe',5,1.13)
            if j>1:
                part('Bramble')
                lathe(q+d*.053-Z*.022,[(0,.017),(.005,0)],'plum',5,d,caps=False)
                part('BerryGlow')

def crystal():
    part('StoneBase')
    lathe(O,[(0,.48),(.042,.565),(.094,.58),(.159,.494),(.22,.448)],['slate','stone','slate','stone'],12,smooth=False)
    # Radially split rune blocks around a dark well.
    for i,a in enumerate(angles(12,pi/12)):
        d=ray(a)
        u=ray(a+pi/2)
        top=.282+.039*sin(7*i)
        rings=[]
        for z,inner,outer,w in [(.055,.336,.568,.24),(top-.044,.343,.598,.244),(top,.38,.561,.217)]:
            rings.append([d*r+u*s*w*r+Z*z for r,s in [(inner,-1),(outer,-1),(outer,1),(inner,1)]])
        wall(rings[0],rings[1],'stone',repeat=True)
        wall(rings[1],rings[2],'slate' if i%3==0 else 'stone')
        lid(rings[2],'stone')
        if i%2:
            c=d*.591+Z*(top*.51)
            for s in [-1,1]:
                face([c-u*.051,c+Z*.053*s,c+u*.051,c+Z*.026*s],'gold')
        if i%3:
            ball(d*.534+Z*.092,.129,'moss' if i%3==1 else 'deep',6,.78,1,False)
            if i%3==1: tuft(d*.50+Z*.244,a,.18)
    part('CrystalShards')
    for i,(x,y,dx,dy,h,r) in enumerate([(0,.025,-.092,.023,1.8,.209),(-.226,.09,-.292,.073,1.07,.15),
          (.202,.081,.226,.19,1.39,.168),(.207,-.114,.32,-.124,.779,.136),
          (-.155,-.137,-.22,-.198,.651,.116),(.014,-.226,.061,-.178,.972,.14),(.016,.239,-.149,.231,.874,.126)]):
        p=V((x,y,.191))
        way=V((dx,dy,h-.191))
        axis=way.normalized()
        u=Y.cross(axis).normalized()
        v=axis.cross(u)
        rings=[]
        for k,(t,w) in enumerate([(0,.74),(.26,.988),(.508,1),(.78,.921)]):
            ring=[]
            for j,a in enumerate(angles(6,i*.44+.21)):
                delta=(.073 if k==2 else .031)*sin(j*7.7+i) if k else 0
                ring.append(p+way*(t+delta)+(u*cos(a)+v*sin(a))*r*w)
            rings.append(ring)
        for k in range(3):
            wall(rings[k],rings[k+1],['sea','ice','sea','ice','ice','sea'],k*.29,(k+1)*.29,repeat=True)
        for j,b in enumerate(rings[-1]):
            c=rings[-1][(j+1)%6]
            face([b,c,p+way+u*(.21*r)],['glint','ice','aqua'][j%3],[(0,.38),(1,.38),(.64,1)])
            # Fractures follow the actual split ring, with a short fork.
            if j%3!=1:
                m,n=rings[2][j],rings[2][(j+1)%6]
                bias=((n-m).cross(axis)).normalized()*.0018
                tip=m.lerp(n,.64)
                face([m+bias,n+bias,tip+axis*.014+bias],'glint')
                face([tip+bias,tip+axis*.011+bias,tip.lerp(rings[3][j],.44)+bias],'glint')


def den():
    part('Hollow')
    # A recessed throat, continuous outer turf shell and closed back.
    def arch(w,y,h,n=18):
        return [V((w*cos(a),y,h*sin(a)**.72)) for a in [pi*i/n for i in range(n+1)]]
    profiles=[(.285,-.237,.498),(.372,-.48,.659),(.434,-.717,.75),(.57,-.708,.89),
              (.822,-.568,1.03),(1.012,-.259,1.191),(1.06,.089,1.195),(.945,.459,1.04),(.751,.726,.864),(.38,.899,.458)]
    rings=[arch(*p) for p in profiles]
    for k,ring in enumerate(rings):
        if k>=3:
            for i,p in enumerate(ring):
                p.x+=.037*sin(3*i+k)
                p.z*=1+.044*sin(i*17+k*2)
        if k==0: face(ring,'void',[(.5+p.x,p.z) for p in ring])
        else:
            key=['void','void','soil','bark','soil','deep','moss','deep','soil'][k-1]
            wall(ring,rings[k-1],key,wrap=False)
    face(rings[-1][::-1],'soil',[(.5+p.x,p.z) for p in rings[-1][::-1]])
    face([(-.36,-.244,.001),(-.465,-.74,.001),(.465,-.74,.001),(.36,-.244,.001)],'void')
    for i,(w,y,h,r) in enumerate([(.461,-.757,.778,.095),(.575,-.683,.899,.082),(.38,-.547,.658,.045)]):
        path=arch(w,y,h,12)
        for j,p in enumerate(path): p.y+=.029*sin(j*2.1)
        branch(path,[r*(1+.17*sin(k*4)) for k in range(13)],'bark' if i!=2 else 'soil',6)
    for s in [-1,1]:
        def root(points,widths,key='bark',sides=7):
            branch([(x*s,y,z) for x,y,z in points],widths,key,sides)
        root([(.15,.25,1.14),(.31,-.22,1.162),(.56,-.45,.924),(.645,-.616,.67),(.586,-.696,.42),(.687,-.76,.182),(.885,-.82,.031)],
             [.132,.148,.14,.106,.108,.076,.018])
        root([(.535,-.459,.925),(.804,-.382,.775),(.897,-.384,.475),(1.036,-.282,.265),(1.125,-.396,.032)],
             [.119,.116,.082,.072,.019])
        root([(.65,-.62,.595),(.668,-.698,.403),(.761,-.684,.27),(.985,-.622,.032)],
             [.044,.051,.037,.012],'timber',5)
        root([(.21,.189,1.17),(.61,.29,1.02),(.794,.474,.707),(.811,.626,.39),(.76,.777,.029)],
             [.146,.13,.081,.065,.02])
        for i in range(5):
            ball((s*(.78+.161*sin(i*2)),-.585+i*.252,.099),.188,'slate' if i%2 else 'stone',5,.83,1.1,False)
    for i in range(18):
        a=pi*(.087+.819*((i*7)%18)/17)
        y=[-.32,.01,.354][i%3]+.033*sin(i)
        ball((.937*cos(a),y,1.142*sin(a)**.74-.087*abs(y*3)),.17+.069*sin(i*4),
             'moss' if i%3 else 'deep',5,.697,1.24,False)
    for i in range(6):
        a=.45+.411*i
        tuft((.931*cos(a),-.27,1.162*sin(a)**.76),a*2,.155)
    # Scarred lintel, cord, bone and hammered coin pendants.
    part('Lintel')
    box((0,-.794,.9),(.576,.069,.088),'timber',-.073)
    box((.037,-.787,1.022),(.468,.053,.044),'bark',.045)
    for s in [-1,1]:
        for y in [.84,.941]:
            tube((s*.427,-.862,y+s*.031),(s*.427,-.884,y+s*.031),.023,'iron',5)
    cord=[(-.472,-.893,.942),(-.364,-.907,.809),(-.201,-.91,.752),(-.036,-.91,.731),(.196,-.91,.771),(.451,-.877,.93)]
    branch(cord,[.012]*6,'rope',5)
    for i,(x,y,z) in enumerate(cord[1:-1]):
        q=V((x,y,z-[.079,.05,.103,.048][i]))
        tube((x,y,z),q,.009,'rope',4,caps=False)
        ball(q,.033,'gold' if i!=1 else 'aqua',5,.89)
        lathe(q,[(-.127,0),(-.054,.032),(0,.014)],'ivory' if i%2 else 'gold',5,smooth=False)
    part('LootCrate')
    c=V((.632,-.811,.199))
    for i in range(4):
        box(c+X*(i-1.5)*.098,(.046,.147,.156),'timber' if i%2 else 'bark')
    for s in [-1,1]:
        box(c+Z*.147*s,(.228,.176,.033),'bark')
        box(c+X*.194*s,(.032,.181,.174),'timber')
        for t in [-1,1]:
            p=c+X*.194*s+Z*.128*t-Y*.18
            tube(p,p-Y*.015,.016,'iron',5)
    box(c-Y*.169,(.21,.018,.034),'timber',-.635)
    box(c+Z*.214+Y*.053,(.231,.166,.027),'timber',Matrix.Rotation(.32,3,'X'))
    part('StashGlow')
    for i in range(5):
        ball(c+X*(i-2)*.066-Y*.117+Z*.187,.046,'amber' if i!=3 else 'aqua',5,1.24 if i==3 else .66)
    part('Hollow')
    for i in [-1,1]:
        ball((.053*i-.053,-.322,.259),.027,'amber',5,.55)

def backpack():
    # Work in a local front view, then turn the whole bag to face Godot -Z.
    part('Bag')
    def gusset(rows,key):
        prev=None
        for k,(z,w,y1,y2) in enumerate(rows):
            c=min(.026,(y2-y1)*.31)
            points=[(-w+c,y1),(w-c,y1),(w,y1+c),(w,y2-c),(w-c,y2),(-w+c,y2),(-w,y2-c),(-w,y1+c)]
            now=[V((x,y,z)) for x,y in points]
            if prev is None: lid(now,key,True)
            else: wall(prev,now,key,(k-1)/(len(rows)-1),k/(len(rows)-1),repeat=True)
            prev=now
        lid(prev,key)
    gusset([(-.214,.127,-.185,-.032),(-.185,.15,-.211,-.01),(-.114,.155,-.22,0),
            (.074,.149,-.199,0),(.131,.129,-.175,-.02)],'hide')
    gusset([(-.211,.133,-.194,-.028),(-.182,.154,-.217,-.008),(-.163,.156,-.219,-.006)],'belt')
    part('Kit')
    gusset([(-.025,.092,-.245,-.189),(-.004,.149,-.243,-.17),(.098,.151,-.221,-.152),(.14,.136,-.184,-.046)],'flap')
    gusset([(-.037,.091,-.245,-.213),(-.009,.15,-.247,-.206),(.001,.149,-.242,-.209)],'belt')
    # Waxed saddle stitches around the gussets and curved flap.
    def stitch(p,q,n):
        for i in range(n):
            a=V(p).lerp(V(q),(i+.09)/n)
            b=V(p).lerp(V(q),(i+.71)/n)
            w=(b-a).normalized().cross(Y)*.00166
            face([a+w,b+w,b-w,a-w],'rope')
    stitch((-.116,-.221,-.173),(.116,-.221,-.173),17)
    for s in [-1,1]:
        stitch((s*.126,-.219,-.152),(s*.121,-.213,-.028),9)
        stitch((s*.129,-.246,.004),(s*.129,-.225,.095),7)
        stitch((s*.01,-.249,-.023),(s*.135,-.249,-.008),10)
        # Continuous dark belt with brass open frame and tongue.
        x=s*.083
        path=[(-.194,-.218),(-.162,-.229),(-.093,-.231),(-.049,-.244),(-.029,-.254),(.008,-.252),(.104,-.229),(.138,-.19)]
        for i,(z,y) in enumerate(path):
            rect=[(x+dx,y+dy,z) for dx,dy in [(-.021,-.006),(.021,-.006),(.021,.006),(-.021,.006)]]
            if i: wall(last,rect,'belt',repeat=True)
            else: lid(rect,'belt',True)
            last=rect
        for t in [-1,1]:
            box((x+t*.027,-.26,-.044),(.004,.007,.024),'gold')
            box((x,-.26,-.044+t*.024),(.03,.007,.004),'gold')
        box((x,-.268,-.054),(.003,.003,.015),'gold')
        for z,y in [(-.126,-.239),(-.085,-.24),(.046,-.252)]:
            tube((x,y+.008,z),(x,y-.005,z),.006,'gold',6)
    # Brass compass rose on a stamped leather diamond.
    box((0,-.241,.047),(.035,.006,.035),'belt',pi/4)
    for i,a in enumerate(angles(8)):
        center=V((0,-.249,.047))
        d=V((cos(a),0,sin(a)))
        w=V((-sin(a),0,cos(a)))*.006
        face([center-w,center+d*(.024 if i%2 else .041),center+w],'gold',[(.25,.85),(.48,1),(.7,.66)])
    tube((0,-.247,.047),(0,-.26,.047),.012,'aqua',8)
    # Star blanket with coiled cut ends and two leather bindings.
    c=V((0,-.105,.202))
    lathe(c,[(-.211,.056),(-.202,.069),(-.169,.074),(-.086,.068),(0,.076),(.086,.068),(.169,.074),(.202,.069),(.211,.056)],'roll',14,X)
    for s in [-1,1]:
        tube(c+X*(s*.083-.016),c+X*(s*.083+.016),.073,'belt',14,caps=False)
        box((s*.083,-.18,.196),(.019,.004,.009),'gold')
        # Ties drop down to the satchel lid.
        box((s*.083,-.187,.152),(.016,.007,.042),'belt',Matrix.Rotation(-.39,3,'X'))
        for i in range(31):
            a=i*.429
            b=a+.429
            def spiral(t,w):
                return c+X*s*.212+(Y*cos(t)+Z*sin(t))*(.007+.00351*t+w)
            face([spiral(a,0),spiral(b,0),spiral(b,.007),spiral(a,.007)],'plush')
    # Parchment in a wax-sealed tube.
    c=V((-.181,-.141,0))
    lathe(c,[(-.171,.027),(-.153,.035),(.071,.035),(.087,.031)],'belt',9)
    tube(c+Z*.079,c+Z*.139,.024,'paper',9)
    tube(c+Z*.138,c+Z*.143,.012,'bark',7)
    for z in [-.142,.061,.085]:
        tube(c+Z*z,c+Z*(z+.013),.038,'gold',9,caps=False)
    ball(c-Y*.034+Z*.013,.018,'wine',7,1.35,.6)
    # Faceted amber-brass cage around the clipped blue phial.
    c=V((.182,-.158,-.051))
    part('VialGlow')
    lathe(c,[(-.089,.008),(-.063,.033),(.029,.04),(.065,.021),(.095,.018)],'aqua',8,smooth=False)
    part('Kit')
    for z,r in [(-.075,.031),(-.058,.037),(.034,.041),(.079,.026)]:
        tube(c+Z*z,c+Z*(z+.012),r,'gold',8)
    for s in [-1,1]:
        tube(c+X*.032*s-Z*.05,c+X*.036*s+Z*.038,.004,'gold',4,caps=False)
    tube(c+Z*.091,c+Z*.109,.017,'timber',7)
    box(c+V((-.035,.018,.04)),(.028,.024,.017),'belt')

ASSETS=[(mushroom,'forage_mushroom',(.75,0,.65),'CapGlow',.55),
        (herb,'forage_herb_flower',(.7,0,.6),'PetalGlow',.43),
        (berry,'forage_berry_bush',(1,0,.85),'BerryGlow',.35),
        (crystal,'crystal_formation',(1.3,0,1.8),'CrystalShards',.37),
        (den,'goblin_burrow',(2.2,1.8,1.35),'StashGlow',1.0),
        (backpack,'backpack',(.44,.28,.52),'VialGlow',.98)]


def export(draw,name,size,glow,power):
    """Write indexed glTF directly to preserve tile palette and exact pivot."""
    global groups
    groups=defaultdict(list)
    draw()
    total=sum(map(len,groups.values()))
    tiles=list(dict.fromkeys(f[0] for fs in groups.values() for f in fs))
    print(name,total,len(tiles),flush=True)
    assert len(tiles)<=16,(name,tiles)
    points=np.array([p for fs in groups.values() for f in fs for p in f[1]])
    low,high=points.min(0),points.max(0)
    origin=(low+high)*.5
    scale=np.where(size,np.array(size)/(high-low),1)
    if name=='backpack':
        origin[1]=high[1]
        scale[:2]*=-1
    else: origin[2]=low[2]
    def point(p):
        x,y,z=(np.array(p)-origin)*scale
        return (x,z,-y)
    data=bytearray()
    doc=dict(asset=dict(version='2.0',generator='A4 / Woodland'),scene=0,scenes=[dict(nodes=[])],
             nodes=[],meshes=[],materials=[],accessors=[],bufferViews=[],images=[],textures=[])
    def append(kind,item):
        doc[kind].append(item)
        return len(doc[kind])-1
    def view(blob):
        index=append('bufferViews',dict(buffer=0,byteOffset=len(data),byteLength=len(blob)))
        data.extend(blob)
        data.extend(bytes(-len(data)%4))
        return index
    def accessor(items,fmt='VEC3',bound=False):
        ix=fmt=='SCALAR'
        a=np.asarray(items,dtype='<u2' if ix else '<f4')
        entry=dict(bufferView=view(a.tobytes()),componentType=5123 if ix else 5126,count=len(a),type=fmt)
        if bound: entry.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        return append('accessors',entry)
    for i,pixels in enumerate(paint(tiles)):
        append('images',dict(name=name+['_pigment','_orm'][i],bufferView=view(pixels),mimeType='image/png'))
        append('textures',dict(source=i))
    for label,faces in groups.items():
        vertices={}
        indices=[]
        normals=defaultdict(lambda:V((0,0,0)))
        for num,(tile,pts,uvs,g) in enumerate(faces):
            pts=list(map(point,pts))
            norm=(V(pts[1])-V(pts[0])).cross(V(pts[2])-V(pts[0])).normalized()
            i=tiles.index(tile)
            for p,(u,v) in zip(pts,uvs):
                uv=((i%4*128+5.5+u*117)/512,(i//4*128+122.5-v*117)/512)
                key=(p,g if g else num)
                normals[key]+=norm
                indices.append(vertices.setdefault((key,uv),len(vertices)))
        attributes=dict(POSITION=accessor([key[0] for key,uv in vertices],bound=True),
                        NORMAL=accessor([tuple(normals[key].normalized()) for key,uv in vertices]),
                        TEXCOORD_0=accessor([uv for key,uv in vertices],'VEC2'))
        mat=dict(name=label+'Finish',doubleSided=True,pbrMetallicRoughness=dict(
            baseColorTexture=dict(index=0),metallicRoughnessTexture=dict(index=1)))
        if label==glow:
            mat.update(emissiveTexture=dict(index=0),emissiveFactor=[power]*3)
        primitive=dict(attributes=attributes,indices=accessor(indices,'SCALAR'),material=append('materials',mat))
        mesh=append('meshes',dict(name=label,primitives=[primitive]))
        doc['scenes'][0]['nodes'].append(append('nodes',dict(name=label,mesh=mesh)))
    doc['buffers']=[dict(byteLength=len(data))]
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    payload=struct.pack('<I4s',len(header),b'JSON')+header+struct.pack('<I4s',len(data),b'BIN\0')+data
    (OUT/(name+'_v2.glb')).write_bytes(struct.pack('<4sII',b'glTF',2,12+len(payload))+payload)

MODE=os.environ.get('A4_MODE','both')
if MODE!='proof':
    for item in ASSETS: export(*item)


def proof():
    log=HERE/'a4reference.log'
    try:
        res=subprocess.run(['godot.cmd','--headless','--path',str(GAME),'--log-file',str(log),
                            '--script','res://cozy_lab/tools/blender_v2/check_ab_04.gd','--','--reference'],
                           capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        ref=json.loads(next(line[5:] for line in res.stdout.splitlines() if line.startswith(b'REF04')))
    finally: log.unlink(missing_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    def material(name,color,em=0):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        b=m.node_tree.nodes.get('Principled BSDF')
        col=tuple((rgb(color)/255)**2.2)+(1,)
        b.inputs['Base Color'].default_value=col
        b.inputs['Roughness'].default_value=.82
        b.inputs['Emission Color'].default_value=col
        b.inputs['Emission Strength'].default_value=em
        return m
    def reference_meshes(j):
        entries=defaultdict(list)
        for ink,glow,*verts in ref[j]:
            entries[(ink,glow)].extend(verts)
        result=[]
        for (ink,glow),verts in entries.items():
            mesh=bpy.data.meshes.new('A')
            mesh.from_pydata(verts,[],[(i,i+1,i+2) for i in range(0,len(verts),3)])
            ob=bpy.data.objects.new('A',mesh)
            scene.collection.objects.link(ob)
            ob.data.materials.append(material(ink,ink,.32 if glow else 0))
            result.append(ob)
        return result
    pitch=.345
    camtoward=V((0,-cos(pitch),sin(pitch)))
    up=V((0,sin(pitch),cos(pitch)))
    for j,(_,name,*_) in enumerate(ASSETS):
        for version in [0,1]:
            if version:
                old=set(scene.objects)
                bpy.ops.import_scene.gltf(filepath=str(OUT/(name+'_v2.glb')))
                obs=[ob for ob in scene.objects if ob not in old and ob.type=='MESH']
            else: obs=reference_meshes(j)
            if not obs: continue
            angle=[-.18,.18,-.09,.18,-.236,pi-.385][j]
            rot=Matrix.Rotation(angle,3,'Z')
            points=[rot@v.co for ob in obs for v in ob.data.vertices]
            # Sink the procedural soil's buried part to its actual gameplay plane.
            floor=min(p.z for p in points) if j==5 else 0.
            visible=[p for p in points if p.z>=floor-.0001]
            x0,x1=min(p.x for p in visible),max(p.x for p in visible)
            top=max(up.dot(p) for p in visible)
            bottom=min(up.dot(p) for p in visible)
            scale=min(2.16/(x1-x0),1.935/(top-bottom))
            col=2*(j%2)+version
            row=1-j//2
            z=-floor*scale
            offset=V(((col-1.5)*2.6-(x0+x1)*scale/2,
                       (row*2.37-.035-(top+bottom)*scale/2-z*up.z)/up.y,z))
            for ob in obs:
                ob.matrix_world=Matrix.Translation(offset)@rot.to_4x4()@Matrix.Scale(scale,4)
    bpy.ops.mesh.primitive_plane_add(size=160)
    bpy.context.object.data.materials.append(material('Slate','323344'))
    scene.world=bpy.data.worlds.new('Evening')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.32,.39,.56,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.49
    # Distant broad light sources maintain the same light across the contact sheet.
    def sun(pos,energy,color,diameter):
        bpy.ops.object.light_add(type='SUN',location=pos)
        obj=bpy.context.object
        obj.rotation_euler=(-V(pos)).to_track_quat('-Z','Y').to_euler()
        obj.data.energy=energy
        obj.data.color=color
        obj.data.angle=diameter
    sun((-4,-4,7),3.45,(1,.76,.52),.60)
    sun((3,4,4),3.1,(.57,.81,1),.52)
    sun((4,-5,3),1.1,(1,.78,.62),.8)
    bpy.ops.object.camera_add(location=camtoward*26)
    cam=scene.camera=bpy.context.object
    cam.rotation_euler=(-camtoward).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'
    cam.data.ortho_scale=10.4
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.max_bounces=4
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.resolution_x=2496
    scene.render.resolution_y=1704
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath=str(SHEET)
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    bpy.ops.render.render(write_still=True)

if MODE!='build':
    try: proof()
    except Exception:
        import traceback
        (HERE/'a4proof.log').write_text(traceback.format_exc())
        raise

