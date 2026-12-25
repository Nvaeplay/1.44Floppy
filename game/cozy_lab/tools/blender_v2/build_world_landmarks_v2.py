"""World landmark kit. Invoke with run_blender.ps1. A5_MODE: build, proof, or both.
Metres, Z up, fronts face -Y. Pack two indexed 512px PNGs directly into each
GLB, then import those exact GLBs into Cycles for the paired contact sheet.
"""
import bpy, random, os, struct, json, zlib, subprocess
import numpy as np
from math import pi, tau, sin, cos, sqrt
from mathutils import Vector as V
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
GAME=HERE.parents[2]
OUT=GAME/'cozy_lab/assets/models_v2'
PLATE=GAME.parent/'docs/phase6_ab/ab_05_world_landmarks.png'
X,Y,Z=map(V,[(1,0,0),(0,1,0),(0,0,1)])
def ray(a): return X*cos(a)+Y*sin(a)
def angles(n,start=0): return [start+tau*i/n for i in range(n)]
R=random.Random(5)
rand=R.uniform
pick=R.choice

# Pigment ramps. Each swatch has a six-pixel bleed for mip filtering.
colors={
'bark':'25172e bd7054','heart':'34192e e99a53','wood':'3d1e2c ca834c',
'leaf':'151248 8266ed','lilac':'291752 cb69f8','blue':'100f36 5e4ace',
'moss':'142f36 95be55','fern':'145351 c3da65','ivy':'112736 4b9771',
'iron':'101027 686682','gold':'6a321e ffcd64','copper':'481f30 dc7945',
'stone':'34304b b8a89c','old':'252039 8a8285','rim':'49384a e3c294',
'jade':'003438 14f1bb','light':'269b97 8dffec','amber':'fa5412 fff9a0',
'flame':'ffb448 ffffe0','glass':'cf3814 ffe577','tint':'1c1939 9f7461',
'plaster':'794845 ffda93','slate':'191934 777ca5','tile':'221932 937a9c',
'roof':'121529 426481','berry':'912648 f69557','shadow':'0e1022 433042'}
def png(a,pal):
    def block(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    rows=b''.join(b'\0'+line.tobytes() for line in a)
    return (b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>IIBBBBB',512,512,8,3,0,0,0))
            +block(b'PLTE',bytes(pal))+block(b'IDAT',zlib.compress(rows,9))+block(b'IEND',b''))
def paint(tiles):
    assert len(tiles)<=16,tiles
    base,orm=np.zeros((2,512,512),dtype='u1')
    pigment,finish=[],[]
    v,u=np.clip((np.mgrid[:128,:128]-6)/115,0,1)
    v=1-v
    for i,t in enumerate(tiles):
        low,high=[np.array(list(bytes.fromhex(h))) for h in colors[t].split()]
        rng=random.Random(i*331)
        s,c=np.sin,np.cos
        w=u+.04*s(9*v+10*u)+.02*c(v*23+u*6)
        d=v+.05*s(6*u+4*v)+.02*s(20*u-v*8)
        grain=.06*s(w*49+d*13)+.035*c(d*83-w*28)+.025*s(w*160)
        f=.26+.47*v+grain
        metal,rough=0,.82
        if t in ('wood','heart','bark'):
            f+=.13*s(57*w)+.06*s(151*w)+.10*c(22*w)-.22*(s(w*57)>.91)
            if t=='bark':
                f+=.12*s(25*w+3*d)
        elif t in ('leaf','lilac','blue'):
            f=.11+.8*v+grain+.07*c(d*19+w*4)
            for _ in range(370):
                x,y=rng.random(),rng.random()
                a=u-x+rng.uniform(-.55,.55)*(v-y)
                b=v-y
                mask=(np.abs(a)/.017+np.abs(b)/.061)<1
                f=np.where(mask,.09+.77*y+rng.uniform(-.23,.14)+.21*(a>0)-b*1.9,f)
        elif t in ('stone','old','rim','slate','tile','roof','tint','plaster'):
            f+=.09*s(13*d+8*w)+.08*(d+.32*w>.76)+.13*(v>.955)
            for _ in range(46):
                x,y=rng.random(),rng.random()
                f+=((np.abs(u-x)+np.abs(d-y)*2)<rng.uniform(.01,.055))*rng.uniform(-.2,.16)
            if t in ('roof','slate','tile'): f+=.21*(v<.06)
        elif t in ('ivy','moss','fern'):
            f+=.10*s(w*47+d*58)+.08*c(w*64-d*56)+.2*(np.abs(u-.5)<.04)
        elif t in ('iron','gold','copper'):
            metal,rough=.74,.39
            f+=.12*s(w*12)+.18*(u<.09)+.13*(v>.91)
        elif t in ('glass','flame','amber','jade','light'):
            rough=.23
            f=.93-.57*np.abs(u-.5)-.5*np.abs(v-.49)+.08*s(w*17)+grain
        y,x=i//4*128,i%4*128
        base[y:y+128,x:x+128]=i*16+np.clip(15*f,0,15).astype('u1')
        orm[y:y+128,x:x+128]=i*16+np.clip(6+grain*25+v*5,0,15).astype('u1')
        for k in range(16):
            pigment.extend(np.round(low+(high-low)*k/15).astype('u1'))
            finish.extend([255,round(255*(rough+.09-.012*k)),round(metal*255)])
    return png(base,pigment),png(orm,finish)

def part(name):
    global active
    active=name
def face(t,pts,uv=None,smooth=None):
    pts=list(map(V,pts))
    if uv is None:
        uv=[(0,0),(1,0),(1,1),(0,1)] if len(pts)==4 else [(.5+.49*cos(a),.5+.49*sin(a)) for a in angles(len(pts))]
    for i in range(1,len(pts)-1):
        ids=(0,i,i+1)
        p=[pts[k] for k in ids]
        if (p[1]-p[0]).cross(p[2]-p[0]).length_squared>1e-16:
            groups[active][t].append((p,[uv[k] for k in ids],smooth))
def loft(t,rings,caps=True,smooth=False,wrap=False):
    n=len(rings[0])
    key=object() if smooth else None
    if caps: face(t,rings[0][::-1])
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        v0,v1=j/(len(rings)-1),(j+1)/(len(rings)-1)
        for i in range(n):
            k=(i+1)%n
            l,r=(i/n,(i+1)/n) if wrap else (0,1)
            face(t,[a[i],a[k],b[k],b[i]],[(l,v0),(r,v0),(r,v1),(l,v1)],key)
    if caps: face(t,rings[-1])
def box(t,p,size,b=0,axes=(X,Y,Z),wear=0,flat_ends=False):
    p=V(p)
    x,y,z=[v/2 for v in size]
    u,v,w=axes
    b=min(x*.6,y*.6,z*.6,b)
    pts=[(-x,-y),(x,-y),(x,y),(-x,y)]
    levels=[(-z,1),(z,1)]
    if b:
        pts=[(-x+b,-y),(x-b,-y),(x,-y+b),(x,y-b),(x-b,y),(-x+b,y),(-x,y-b),(-x,-y+b)]
        levels=[(-z,0),(-z+b,1),(z-b,1),(z,0)]
    chips=[rand(-wear,wear) for _ in pts]
    if b and flat_ends:
        levels=[(-z,1),(z,1)]
    loft(t,[[p+u*(a*(1-(1-k)*b/x))+v*(c*(1-(1-k)*b/y))+w*(h+q) for (a,c),q in zip(pts,chips)] for h,k in levels])
def spin(t,p,levels,n=8,a=0,smooth=False):
    loft(t,[[V(p)+ray(q)*r+Z*h for q in angles(n,a)] for h,r in levels],smooth=smooth)
def pipe(t,path,r,n=6,smooth=False,caps=True):
    path=list(map(V,path))
    rings=[]
    if isinstance(r,(int,float)): r=[r]*len(path)
    for i,p in enumerate(path):
        w=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        if not i: u=Y if abs(w.y)<.85 else X
        v=w.cross(u).normalized()
        u=v.cross(w).normalized()
        rings.append([p+(cos(a)*u+sin(a)*v)*r[i] for a in angles(n)])
    loft(t,rings,caps,smooth)
def beam(t,p,q,width,depth=None,b=0):
    p,q=V(p),V(q)
    w=(q-p).normalized()
    u=(Y if abs(w.y)<.95 else X).cross(w).normalized()
    box(t,(p+q)*.5,(width,depth or width,(q-p).length),b,(u,w.cross(u),w))
def gem(t,p,w,h,d):
    p=V(p)
    rim=[p+X*w,p+Z*h,p-X*w,p-Z*h]
    for i in range(4):
        face(t,[rim[i-1],rim[i],p-Y*d])
        face(t,[rim[i],rim[i-1],p+Y*d])
def tendril(p,h,count,scale=1):
    p=V(p)
    phase=rand(0,tau)
    def at(t): return p+X*(.082*scale*sin(phase+t*6))+Y*(.04*scale*sin(phase+t*8))-Z*h*t
    pipe('ivy',[at(k/5) for k in range(6)],[scale*x for x in (.027,.023,.02,.016,.012,.004)],4,caps=False)
    for k in range(count):
        t=(k+.28)/count
        o=at(t)
        a=scale*rand(.13,.22)*(1.2-t*.55)
        tip=o+X*((-1)**k*a*.82)-Z*a-Y*.045
        c=o.lerp(tip,.45)
        w=V((a*.44,0,(-1)**k*a*.32))
        for sign in [-1,1]:
            face(pick(['fern','moss','ivy']),[o,c+w*sign,tip,c-Y*.05],[(.5,1),(.5+.5*sign,.6),(.5,0),(.5,.5)])


def tree():
    part('TreeTrunk')
    rings=[]
    for j,(x,y,h,r) in enumerate([(0,0,0,1.04),(0,0,.4,.85),(.19,.05,1.24,.6),(.1,.17,1.96,.52),(-.24,.08,2.9,.55),(-.26,.04,3.62,.47),(.18,0,4.32,.33),(.36,.08,5.25,.25),(.05,0,6.3,.08)]):
        rings.append([V((x,y,h))+ray(a+.155*j)*r*(1+.16*(-1)**k+rand(-.055,.055)) for k,a in enumerate(angles(18))])
    loft('bark',rings,smooth=True)
    for i,a in enumerate(angles(9)):
        d,e=ray(a),ray(a+.38)
        end=rand(1.32,2.1)*d
        path=[end+Z*.045,d*1.16+Z*.19,e*.73+Z*.58,e*.56+Z*1.2+X*.14,ray(a+.74)*.4+Z*rand(1.72,2.25)+Y*.14]
        path[0].z=.08
        pipe('bark',path,[.065,.21,.31,.235,.09],7,True)
        pipe('moss',[path[j]+d*r+Z*h for j,r,h in [(0,0,.05),(1,.04,.18),(2,.19,.18),(3,.196,.06),(4,.078,0)]],[.018,.114,.08,.057,.007],4)
    # Raised sap ridges spiral up the bole.
    for k in range(1,18,2):
        pipe('heart' if k%3 else 'ivy',[r[k] for r in rings[1:7]],[.04,.063,.04,.052,.044,.01],3,True)
    for i,a in enumerate(angles(8,.14)):
        d=ray(a)
        level=3.85+.38*(i%3)
        if i==4: level=3.42
        path=[V((-.13,0,level-1.22)),d*.74+Z*(level-.57),ray(a+.2)*1.46+Z*(level-.46),d*2.05+Z*(level+.05),d*2.34+Z*(level+.83)]
        pipe('bark',path,[.38,.285,.19,.12,.045],6,True)
        pipe('wood',[path[1],ray(a+.38)*1.42+Z*(level+.13),ray(a+.48)*1.8+Z*(level+1.1)],[.17,.09,.025],4)
        pipe('moss',[path[j]+Z*h for j,h in [(1,.245),(2,.168),(3,.09)]],[.07,.088,.015],5)
    # Heartwood knot.
    for r,t,y in [(.255,'heart',-.501),(.182,'shadow',-.51)]:
        pipe(t,[(-.19+r*cos(a),y,2.63+r*1.46*sin(a)) for a in angles(12)+[tau]],.052,5,caps=False)
    part('TreeCanopy')
    def crown(p,w,h,t,n):
        phase=rand(0,tau)
        rings=[]
        for j,(level,r) in enumerate([(-.63,.32),(-.32,.82),(.02,1),(.63,.84),(1,.28)]):
            ring=[]
            for i,a in enumerate(angles(n,phase+.09*j)):
                q=a+phase
                lobe=cos(q*4)*.086+.05*(-1)**i
                v=ray(a)*r*w*(1+lobe+rand(-.06,.06))
                v.y*=.92
                ring.append(p+v+Z*(level+.09*sin(3*q)+rand(-.06,.06))*h+X*level*.16)
            rings.append(ring)
        loft(t,rings,smooth=True,wrap=True)
        # Folded leaf sprays break the silhouette around the low skirt.
        for k,q in enumerate(rings[2]):
            if k%3==1: continue
            d=(q-p).normalized()
            side=d.cross(Z)*.143*w
            base=q-d*.18+Z*.19
            tip=q+d*(.14+.09*(k%2))-Z*.256
            ridge=q+d*.124
            for sign in [-1,1]:
                face(t if sign==1 else 'blue',[base,q+sign*side,tip,ridge],[(.5,.95),(.32,.58),(.5,.23),(.5,.7)])
    for i,a in enumerate(angles(8,.14)):
        h=4.55+.38*(i%3) if i!=4 else 4.22
        p=ray(a)*2.08+Z*h
        crown(p,rand(1.23,1.52),.86,['blue','leaf','lilac','leaf'][i%4],12)
        crown(p+ray(a+.76)*.79+Z*.08,.72,.58,pick(['leaf','blue']),8)
        if i in (0,3,4,5,6,7):
            tendril(p+ray(a)*.81-Z*.09,rand(1.05,1.75),8,.75)
    for i,a in enumerate(angles(5,.63)):
        crown(ray(a)*1.23+Z*(5.62+.34*(i%2)),1.58,1.06,['leaf','lilac','blue','leaf','lilac'][i],12)
    crown(V((-.34,0,6.4)),1.7,1.17,'lilac',14)

def arch_block(t,points,depth,b=.06):
    # Extruded radial voussoir with a chiseled front and rear arris.
    p=[V((x,0,z)) for x,z in points]
    c=sum(p,V())/len(p)
    loft(t,[[c+(q-c)*k-Y*y for q in p] for y,k in [(-depth,.84),(-depth+b,1),(depth-b,1),(depth,.84)]])
def arc(t,p,r,a,b,n,w,depth=0):
    pipe(t,[V(p)+V((cos(q)*r,depth,sin(q)*r)) for q in [a+(b-a)*k/n for k in range(n+1)]],w,5,caps=(b-a<tau-.01))

def gateway():
    part('WaystoneBody')
    for s in [-1,1]:
        x=1.77*s
        for z,w,d,h,t in [(.105,.86,1.32,.21,'old'),(.29,.84,1.18,.16,'stone'),(.42,.76,1,.13,'moss'),(.55,.8,1.07,.15,'rim'),(1.51,.68,.86,1.79,'old'),(2.46,.74,.97,.15,'rim'),(2.6,.85,1.05,.16,'stone'),(2.74,.76,.95,.12,'moss')]:
            box(t,(x,0,z),(w,d,h),.046,wear=.009 if z>.3 else 0)
        for sign in [-1,1]:
            box('stone',(x,sign*.426,1.51),(.53,.12,1.68),.048)
            box('shadow',(x,sign*.488,1.51),(.355,.052,1.51),.023)
            for edge in [-1,1]:
                box('gold',(x+edge*.227,sign*.495,1.51),(.034,.044,1.53))
                gem('gold',(x+edge*.224,sign*.51,1.52),.061,.117,.052)
            gem('rim',(x,sign*.555,2.57),.2,.224,.077)
            gem('jade',(x,sign*.625,2.57),.105,.14,.04)
        for j in range(4):
            spin('old',(s*2.034,0,0),[(.514+j*.473,.154),(.92+j*.473,.144),(.98+j*.473,.105)],7)
        # Etched < + / > sequence in the inset faces.
        for side in (-1,1):
            for k,strokes in enumerate([[[(-1,1),(0,0),(-1,-1)]],[[(-1,0),(1,0)],[(0,1),(0,-1)]],[[(-1,-1),(1,1)]],[[(1,1),(0,0),(1,-1)]]]):
                for stroke in strokes:
                    pipe('jade',[(x+.105*s*u,side*.524,.98+.35*k+.105*v) for u,v in stroke],.022,5)
    def pt(a,r): return r*cos(a),2.79+r*sin(a)
    for i in range(13):
        a,b=i*pi/13+.004,(i+1)*pi/13-.004
        radius=rand(1.96,2.01)
        inner=1.26 if i==6 else 1.415
        depth=.56 if i==6 else rand(.402,.453)
        arch_block('rim' if i==6 else pick(['stone','stone','old']),[pt(a,inner),pt(a,radius),pt(b,radius),pt(b,inner)],depth)
        for y in [-1,1]:
            q=(a+b)/2
            arc('gold',(0,y*depth,2.79),1.52,a+.012,b-.012,3,.031)
            x,z=pt(q,1.735)
            gem('shadow',(x,y*depth,z),.118,.17,.045)
            gem('jade',(x,y*(depth+.04),z),.067,.106,.03)
        if i in [0,1,2,9,11,12]:
            arch_block('moss',[pt(a,radius-.08),pt(a,radius+.058),pt(b,radius+.08),pt(b,radius-.04)],depth+.012,.023)
    for s in [-1,1]:
        gem('gold',(0,s*.636,4.444),.26,.332,.12)
        gem('light',(0,s*.758,4.444),.116,.212,.063)
        tendril((s*1.989,-.59,2.84),.79,6,.66)
    part('PortalGlow')
    hub=V((0,0,1.96))
    arc('jade',hub,1.49,0,tau,80,.029)
    for i,a in enumerate(angles(12)):
        arc('light',hub,1.415,a+.045,a+pi/6-.045,6,.012)
        p=hub+V((cos(a),0,sin(a)))*1.45
        gem('light',p,.064,.12 if i%3==0 else .071,.032)
        for j in [-1,1]:
            q=a+.078*j
            d=V((cos(q),0,sin(q)))
            pipe('jade',[hub+d*1.53,hub+d*1.605],.014,4)


def lantern():
    part('LanternBody')
    spin('old',(0,0,0),[(0,.29),(.18,.29),(.246,.227),(.34,.211),(.395,.149)],8,.39)
    spin('gold',(0,0,0),[(.35,.186),(.405,.195),(.45,.126)],8)
    spin('iron',(0,0,0),[(.41,.135),(.58,.102),(.63,.074),(1.18,.057),(1.27,.048),(2.26,.048),(2.36,.058)],8,smooth=True)
    for h in [.6,1.18,2.24]:
        spin('gold',(0,0,h),[(0,.066),(.047,.078),(.072,.058)],7)
    path=[(0,0,2.33),(-.024,0,2.52),(.046,0,2.68),(.201,0,2.75),(.397,0,2.72),(.545,0,2.62),(.59,0,2.52),(.564,0,2.46),(.502,0,2.45),(.47,0,2.495)]
    pipe('iron',path,[.059,.05,.047,.043,.043,.042,.04,.037,.03,.018],7,True)
    pipe('gold',[(0,0,2.22),(.16,0,2.52),(.27,0,2.63),(.392,0,2.7)],.023,5)
    gem('gold',(-.024,0,2.541),.103,.157,.086)
    x=.535
    arc('iron',(x,0,2.376),.103,0,tau,12,.017)
    spin('iron',(x,0,0),[(2.109,.294),(2.164,.298),(2.203,.188),(2.301,.079),(2.356,.039)],6)
    spin('gold',(x,0,0),[(2.097,.28),(2.126,.303)],6)
    spin('iron',(x,0,0),[(1.385,.012),(1.524,.104),(1.605,.234),(1.668,.235)],6)
    spin('gold',(x,0,0),[(1.61,.244),(1.644,.247)],6)
    for a in angles(6):
        pipe('iron',[X*x+Z*h+ray(a)*r for h,r in [(1.65,.213),(1.95,.253),(2.135,.226)]],.021,4)
    part('LanternGlow')
    spin('glass',(x,0,0),[(1.654,.196),(1.705,.219),(1.957,.248),(2.087,.223),(2.121,.19)],6)
    spin('flame',(x,0,0),[(1.64,.071),(1.794,.073),(1.88,.099),(2.039,.009)],6)

def cottage():
    part('ShackBody')
    box('plaster',(0,0,1.42),(3.15,2.65,2.34))
    for j in range(2):
        for sign in [-1,1]:
            for i in range(6):
                box(pick(['old','stone']),(i*.54-1.35,sign*1.284,.112+j*.22),(.533,.3,.217),.03,wear=.01,flat_ends=True)
            if j==0:
                for i in range(4):
                    box('old',(sign*1.485,i*.625-.938,.219),(.294,.613,.431),0,wear=.02)
    # Eaves flare up at the tips, pitch breaks into a shallow bell curve.
    ridge=-.23
    arch_block('plaster',[(-1.575,2.48),(1.575,2.48),(ridge,4.33)],1.325,.015)
    for sign in [-1,1]:
        for z in [.46,2.48]:
            box('wood',(0,sign*1.346,z),(3.38,.15,.157))
            box('wood',(sign*1.575,0,z),(.15,2.76,.157))
        for x in [-1.535,-.34,.52,1.535]:
            box('bark',(x,sign*1.34,1.47),(.145,.174,2.14))
        for y in [-.79,.79]:
            box('wood',(sign*1.59,y,1.466),(.13,.135,2.12))
        for s in [-1,1]:
            beam('wood',(s*1.51,sign*1.355,1.94),(s*1.03,sign*1.355,2.48),.108,.135)
            beam('wood',(s*1.604,sign*1.24,1.94),(s*1.604,sign*.82,2.46),.093,.146)
            beam('wood',(s*1.25,sign*1.345,2.51),(ridge,sign*1.345,3.55),.094,.124)
        beam('bark',(ridge,sign*1.347,2.52),(ridge,sign*1.347,4.24),.109,.149)
        def roof(u,y=0):
            return V((ridge+(sign*1.89-ridge)*u,y,4.41-2.28*u+.27*u*u+.102*(y/1.65)**2+.12*sin(u*5.6)))
        for i in range(6):
            p,q=roof(i/6),roof((i+1)/6)
            axis=(q-p).normalized()*sign
            up=axis.cross(Y)
            box('roof',(p+q)*.5-up*.059,((q-p).length+.091,3.19,.13),0,(axis,Y,up))
            for j in range(6):
                y=-1.365+j*.546
                a,b=roof(i/6,y),roof((i+1)/6,y)
                v=(a+b)*.5+up*rand(.006,.036)
                box(pick(['slate','tile','roof','slate']),v,((b-a).length+rand(.052,.109),.538,.103),0,(axis,Y,up))
            for s in [-1,1]:
                edge=s*(1.643+.004*(i%2)+sign*.002)
                a,b=roof(i/6,edge),roof((i+1)/6,edge)
                beam('wood',a-axis*sign*.039,b+axis*sign*.039,.159,.146)
                beam('heart',a+up*.079,b+up*.079,.05,.16)
    for i in range(7):
        y=(i-3)*.468
        box('heart',(ridge,y,4.46+.098*(y/1.65)**2),(.24,.47,.145))
    # Tapered flue, cap and mortar.
    for j in range(6):
        box('stone' if j%2 else 'old',(1.032+.017*j,.615,3.085+j*.231),(.57-.017*j,.52,.226),.032 if j%2 else 0,wear=.013)
    box('stone',(1.12,.615,4.371),(.662,.642,.169),.035)
    box('shadow',(1.12,.615,4.457),(.43,.402,.012))
    # Recessed plank door framed in heartwood.
    box('shadow',(.087,-1.365,1.175),(.853,.089,1.97))
    for j in range(5):
        box('wood' if j%2 else 'heart',(-.203+.147*j,-1.426,1.147),(.141,.067,1.899))
    for z in [.5,1.833]:
        box('shadow',(.071,-1.479,z),(.708,.056,.085))
        for x in [-.19,.33]: gem('gold',(x,-1.515,z),.037,.037,.022)
    gem('gold',(.324,-1.522,1.14),.075,.104,.063)
    box('heart',(.091,-1.409,2.153),(1.06,.196,.167))
    box('stone',(.091,-1.548,.102),(1.05,.422,.204),.035)
    for x,y,side in [(-.942,-1.372,False),(1.03,-1.372,False),(1.609,0,True),(-1.609,0,True),(.09,1.372,False)]:
        p=V((x,y,1.535))
        w=1.214 if side else .704
        u=Y if side else X
        n=(X if side else Y)*(1 if (x if side else y)>0 else -1)
        def pane(t,dx,dz,sx,sz,dep,off):
            box(t,p+dx*u+dz*Z+n*off,(dep,sx,sz) if side else (sx,dep,sz))
        part('WindowGlow')
        pane('amber',0,0,w,.898,.035,.012)
        part('ShackBody')
        for k in [-1,0,1]:
            pane('wood',k*w/2,0,.065,.98,.096,.059)
            pane('wood',0,k*.451,w+.106,.062,.106,.063)
        pane('heart',0,-.529,w+.185,.088,.21,.077)
    part('WindowGlow')
    gem('amber',(ridge,-1.403,3.22),.335,.402,.055)
    part('ShackBody')
    for s in [-1,1]:
        for k in [-1,1]:
            beam('heart',(ridge+s*.357,-1.46-.003*s,3.22),(ridge,-1.46-.003*s,3.22+k*.417),.088,.089)
        x=-.942 if s<0 else 1.03
        box('wood',(x,-1.506,.893),(.88,.253,.204))
        for j in range(7):
            c=V((x+(j-3)*.112,-1.528,1.01))
            gem(pick(['moss','fern']),c,.106,rand(.104,.198),.118)
            if j%2: gem('berry',c+V((0,-.086,.089)),.081,.089,.093)


def ruin():
    part('RuinArch')
    for s in [-1,1]:
        x=1.478*s
        for j in range(5):
            w=rand(.593,.663)
            box(pick(['old','stone']),(x+rand(-.035,.035),0,.204+j*.405),(w,rand(.68,.776),.396),rand(.04,.089),wear=.032)
        for j in range(4 if s<0 else 2):
            box('old',(s*1.904,.04,.229+j*.448),(.361,.95-j*.119,.44),.072 if j else 0,wear=.034)
        for z,h,w,d,t in [(.137,.274,.977,1.072,'old'),(.336,.133,.842,.944,'stone'),(1.964,.166,.835,.89,'rim'),(2.087,.118,.905,1,'moss')]:
            box(t,(x,0,z),(w,d,h),.04,wear=.018)
        # Two intersecting arcs, with independent fractured outer stones.
        def curve(a,r): return (s*(-1.38+(r+.88)*cos(a)),2.099+(r+.88)*sin(a))
        for j in range(6):
            a,b=.1688*j+.004,.1688*(j+1)-.005
            r=rand(2.167,2.342) if j<5 else 2.229
            inner=1.685+rand(-.017,.037)
            corners=[curve(a,inner),curve(a,r),curve(b,r),curve(b,inner)]
            if j==5: corners[2]=(0,4.913)
            if j==5: corners[3]=(s*.003,4.26)
            arch_block(pick(['stone','old','stone']),corners[::s],rand(.33,.401))
            if j in ([0,1,2,4] if s<0 else [0,4]):
                crown=[curve(a,r-.044),curve(a,r+.098),curve(b,r+.06),curve(b,r-.034)]
                arch_block('moss',crown[::s],.405,.035)
            if j<5:
                p,q=curve(a,inner+.09),curve(b,inner+.09)
                beam('rim',(p[0],-.379,p[1]),(q[0],-.379,q[1]),.078,.077)
        for h in [.395,1.83]:
            spin('stone',(x,-.408,h),[(0,.158),(.106,.13)],7)
        spin('old',(x,-.408,.495),[(0,.105),(1.337,.098)],7)
    gem('rim',(0,-.399,4.555),.217,.337,.128)
    gem('ivy',(0,-.521,4.56),.097,.169,.067)
    for x,h,length in [(-1.804,2.55,1.39),(-1.445,2.149,1),(-1.113,2.167,.726),(-1.559,3.249,1.48),(-.875,4.089,.968),(.28,4.581,.65),(1.376,2.162,.774),(1.761,2.586,1.2)]:
        tendril((x,-.504,h),length,10,.934)

ASSETS=[
 ('tree_hero',tree,(6.8,6.22,7.5),'diorama/assets/models/tree_hero.glb'),
 ('waystone_gateway',gateway,(4.4,1.516,4.8),'diorama/assets/lookdev_v2/waystone_gateway.glb'),
 ('camp_lantern',lantern,(1.128,.58,2.8),'province/assets/models/camp_lantern.glb'),
 ('outpost_shack',cottage,(3.8,3.4,4.6),'province/assets/models/outpost_shack.glb'),
 ('ruin_arch',ruin,(4.2,1.18,3.8),'province/assets/models/ruin_wall.glb')]
def build(name,draw,size,_):
    global groups
    groups=defaultdict(lambda:defaultdict(list))
    R.seed(511)
    draw()
    tiles=list(dict.fromkeys(t for g in groups.values() for t in g))
    coords=np.array([p for g in groups.values() for fs in g.values() for pts,uv,k in fs for p in pts])
    low,high=coords.min(0),coords.max(0)
    center=(low+high)*.5
    center[2]=low[2]
    scale=np.array(size)/(high-low)
    # Draw in the wide side branches at their distal tips. Preserve the full
    # front elevation and re-center the resulting depth on the ground pivot.
    if draw==tree:
        x,y,z=((coords-center)*scale).T
        depth=y*np.sqrt(1-.80*(x/3.4)**2)
        mid=(depth.max()+depth.min())*.5
        stretch=size[1]/np.ptp(depth)
    def world(p):
        x,y,z=(p-center)*scale
        if draw==tree: y=(y*sqrt(1-.80*(x/3.4)**2)-mid)*stretch
        return (float(x),float(z),float(-y))
    print(name,len(coords)//3,'tris',len(tiles),'tiles',dict((key,sum(map(len,g.values()))) for key,g in groups.items()),flush=True)
    binary=bytearray()
    doc=dict(asset=dict(version='2.0',generator='A5 / Blender '+bpy.app.version_string),scene=0,scenes=[{'nodes':[]}],
             nodes=[],meshes=[],materials=[],accessors=[],bufferViews=[],images=[],textures=[])
    def add(table,**data):
        doc[table].append(data)
        return len(doc[table])-1
    def view(raw):
        index=add('bufferViews',buffer=0,byteOffset=len(binary),byteLength=len(raw))
        binary.extend(raw)
        binary.extend(bytes(-len(binary)%4))
        return index
    def accessor(data,kind='VEC3',bounds=False):
        ix=kind=='SCALAR'
        arr=np.asarray(data,dtype='<u2' if ix else '<f4')
        extra=dict(min=arr.min(0).tolist(),max=arr.max(0).tolist()) if bounds else {}
        return add('accessors',bufferView=view(arr.tobytes()),type=kind,componentType=5123 if ix else 5126,count=len(data),**extra)
    for label,img in zip(['Pigment','Finish'],paint(tiles)):
        add('textures',source=add('images',name=name+label,mimeType='image/png',bufferView=view(img)))
    for label,g in groups.items():
        surfaces=defaultdict(list)
        for t,fs in g.items():
            style={'jade':'Circuit','light':'Circuit','flame':'Candle','amber':'Honey','glass':'Glass'}.get(t,'Patina')
            if label=='PortalGlow': style='Halo'
            surfaces[style].extend((t,*f) for f in fs)
        prim=[]
        for style,faces in surfaces.items():
            mat=dict(name=label+style,doubleSided=True,pbrMetallicRoughness=dict(baseColorTexture={'index':0},metallicRoughnessTexture={'index':1}))
            if style!='Patina':
                mat.update(emissiveTexture={'index':0},emissiveFactor=[1,1,1])
                energy={'Halo':2.5,'Circuit':1.7,'Candle':5.,'Honey':2.3,'Glass':.52}[style]
                mat['extensions']={'KHR_materials_emissive_strength':{'emissiveStrength':energy}}
                doc['extensionsUsed']=['KHR_materials_emissive_strength']
                if style=='Glass':
                    mat['alphaMode']='BLEND'
                    mat['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,.39]
            vertices={}
            normals=defaultdict(V)
            indices=[]
            for t,pts,uvs,smooth in faces:
                if label=='PortalGlow':
                    hub=Z*1.96
                    pts=[hub+(p-hub)*.815 for p in pts]
                pts=[world(np.array(p)) for p in pts]
                n=(V(pts[1])-V(pts[0])).cross(V(pts[2])-V(pts[0])).normalized()
                i=tiles.index(t)
                for p,(u,v) in zip(pts,uvs):
                    uv=((128*(i%4)+6.5+115*u)/512,(128*(i//4)+121.5-115*v)/512)
                    key=(p,smooth or tuple(round(f,5) for f in n))
                    normals[key]+=n
                    indices.append(vertices.setdefault((key,uv),len(vertices)))
            attributes=dict(POSITION=accessor([k[0] for k,u in vertices],bounds=True),
                            NORMAL=accessor([tuple(normals[k].normalized()) for k,u in vertices]),
                            TEXCOORD_0=accessor([u for k,u in vertices],'VEC2'))
            prim.append(dict(attributes=attributes,indices=accessor(indices,'SCALAR'),material=add('materials',**mat)))
        idx=add('meshes',name=label,primitives=prim)
        doc['scenes'][0]['nodes'].append(add('nodes',name=label,mesh=idx))
    doc['buffers']=[dict(byteLength=len(binary))]
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    data=struct.pack('<I4s',len(header),b'JSON')+header+struct.pack('<I4s',len(binary),b'BIN\0')+binary
    (OUT/(name+'_v2.glb')).write_bytes(struct.pack('<4sII',b'glTF',2,len(data)+12)+data)

if os.getenv('A5_MODE')!='proof':
    OUT.mkdir(exist_ok=True,parents=True)
    for spec in ASSETS: build(*spec)


def proof():
    PLATE.parent.mkdir(parents=True,exist_ok=True)
    frames=bytearray()
    for i,(name,draw,size,original) in enumerate(ASSETS):
        height,focus,angle,pitch=[(9.2,3.67,.23,.24),(6.71,2.26,.236,.214),(3.45,1.39,.29,.205),(7.52,2.14,.53,.29),(5.85,1.82,.31,.24)][i]
        for path in [GAME/original,OUT/(name+'_v2.glb')]:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene=bpy.context.scene
            bpy.ops.import_scene.gltf(filepath=str(path))
            scene.render.engine='CYCLES'
            scene.cycles.samples=int(os.getenv('A5_SAMPLES','16'))
            scene.cycles.max_bounces=5
            scene.cycles.use_denoising=True
            scene.render.resolution_x=600
            scene.render.resolution_y=700
            scene.render.resolution_percentage=100
            scene.view_settings.view_transform='AgX'
            scene.view_settings.look='AgX - Medium High Contrast'
            scene.view_settings.exposure=.35
            scene.world=bpy.data.worlds.new('Dusk')
            scene.world.color=(.214,.219,.396)
            bpy.ops.mesh.primitive_plane_add(size=170,location=(0,0,-.0005))
            floor=bpy.context.object
            mat=bpy.data.materials.new('Ink')
            mat.diffuse_color=(.052,.047,.092,1)
            mat.roughness=.93
            floor.data.materials.append(mat)
            def place(obj,a,e,d):
                a+=angle
                v=V((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
                obj.location=Z*focus+v*d
                obj.rotation_euler=v.to_track_quat('Z','Y').to_euler()
            bpy.ops.object.camera_add()
            cam=scene.camera=bpy.context.object
            cam.data.type='ORTHO'
            cam.data.ortho_scale=height
            place(cam,0,pitch,height*3)
            for a,e,power,color,width in [(-.86,.82,28,(1,.72,.51),.78),(2.24,.75,36,(.38,.68,1),.57),(.74,.39,11,(.72,.61,1),.8)]:
                bpy.ops.object.light_add(type='AREA')
                light=bpy.context.object
                light.data.energy=power*height*height
                light.data.color=color
                light.data.size=width*height
                place(light,a,e,height*1.27)
            scene.render.image_settings.file_format='PNG'
            scene.render.image_settings.color_mode='RGB'
            bpy.ops.render.render()
            bpy.data.images['Render Result'].save_render(filepath=str(PLATE),scene=scene)
            photo=PLATE.read_bytes()
            buf=path.read_bytes()
            doc=json.loads(buf[20:20+struct.unpack_from('<I',buf,12)[0]])
            count=sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
            frames.extend(struct.pack('<III',len(photo),count,round(700/height))+photo)
    subprocess.run(['py','-B',str(HERE/'stitch_ab_05.py')],input=frames,check=True)

if os.getenv('A5_MODE')!='build':
    proof()

