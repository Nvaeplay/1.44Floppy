"""Oracle's Bastion. Run via run_blender.ps1. A6_MODE=build or proof for one stage.
All modelling runs in (east, south, up) metres. Conversion happens once at export.
"""
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, atan2, hypot
import json, os, random, struct, subprocess, zlib
from collections import defaultdict
import numpy as np

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME / "cozy_lab/assets/models_v2"
PLATE = GAME.parent / "docs/phase6_ab/ab_06_mountainside_castle.png"
ASSETS = ["mountain_envelope", "rock_interior", "cliff_turret", "balcony_overhang"]
def target(i):
    return OUT / ("castle_" + ASSETS[i] + "_v2.glb")

# Seamless dry-brush grain with laid masonry, mineral inclusions and slate scales.
def png(rgb):
    def chunk(tag, data):
        return struct.pack(">I",len(data)) + tag + data + struct.pack(">I",zlib.crc32(tag+data))
    rows = b"".join(b"\0"+row.tobytes() for row in np.clip(rgb,0,255).astype("uint8"))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(rows,8))+chunk(b"IEND",b""))

def pigments():
    rng = np.random.default_rng(664)
    y,x = np.mgrid[0:512,0:512]/512
    def strokes(w,h,slope=0):
        u,v = x*w, y*h + slope*x
        a = rng.standard_normal((h,w))
        i,j = u.astype(int),np.floor(v).astype(int)
        return sum(a[(j+b)%h,(i+c)%w]*abs(1-b-(v-j))*abs(1-c-(u-i))
                   for b in (0,1) for c in (0,1))
    grain = 7*strokes(14,24,6)+4*strokes(42,118,22)+3*strokes(100,206,-16)+1.8*strokes(350,340)
    def tint(base,light):
        return np.array(base)+light[:,:,None]
    v = y*10 + .005*grain
    u = x*5 + .5*(np.floor(v)%2)+.003*grain
    edge = np.minimum(np.minimum(v%1,1-v%1),2*np.minimum(u%1,1-u%1))
    blocks = rng.normal(0,12,(10,5))[np.floor(v).astype(int)%10,np.floor(u).astype(int)%5]
    stone = tint([144,126,139],grain+blocks-38*(edge<.045)+17*((edge>.045)&(edge<.095)&(v%1<.7)))
    vein = strokes(11,4,4)+.15*strokes(30,19,4)+grain*.008
    rock = tint([72,58,93],grain+13*strokes(6,5,-3)+11*np.round(vein)+19*(abs(vein-.55)<.047))
    rock[:,:,2] += 14*(vein>0)
    v = y*13+.002*grain
    u = x*9+.5*(np.floor(v)%2)
    slate = tint([48,58,93],grain+25*(v%1>.89)-20*((v%1<.11)|(u%1<.05))+8*strokes(10,14))
    finish = tint([255,204,0],grain*.7)
    finish[:,:,2] = 0
    return [png(p) for p in [stone,rock,slate,finish]]

colors = dict(stone='ffffff',rock='ffffff',slate='ffffff',chalk='c7ac97',iron='302939',
              gilt='dc9550',lichen='718661',rim='908196',shade='393046',quartz='9774b6',
              amber='ff9130',iris='b062ff',sun='ffdf83',veil='564864')
luminous = dict(amber=3.8,iris=3.1,sun=3.4)
def linear(hexcolor):
    return [(b/255)**2.2 for b in bytes.fromhex(hexcolor)]
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,s): return tuple(x*s for x in a)
def cross(a,b):
    x,y,z = a
    u,v,w = b
    return (y*w-z*v,z*u-x*w,x*v-y*u)
def unit(a):
    return mul(a,1/sqrt(sum(i*i for i in a)))
def side(a): return (cos(a),sin(a),0)
UP = (0,0,1)
def frame(x,z,h,a):
    # Positive depth points out. Tangent cross outward is up.
    return lambda u,y,d=0:(x+u*sin(a)+d*cos(a),z-u*cos(a)+d*sin(a),h+y)
def group(name):
    global layer
    layer = groups[name]
def face(m,*points):
    for i in range(1,len(points)-1):
        a,b,c=points[0],points[i],points[i+1]
        if min(sum(v*v for v in sub(p,q)) for p,q in [(a,b),(a,c),(b,c)]) < .000001:
            continue
        if sum(v*v for v in cross(sub(b,a),sub(c,a)))>1e-11:
            layer[m].append((a,b,c))
def strip(m,lo,hi,closed=True):
    for i in range(len(lo) if closed else len(lo)-1):
        j=(i+1)%len(lo)
        face(m,lo[i],lo[j],hi[j],hi[i])
def solid(m,lo,hi):
    face(m,*lo[::-1])
    strip(m,lo,hi)
    face(m,*hi)
def beam(m,a,b,w,d=None):
    along=unit(sub(b,a))
    across=unit(cross(along, UP if abs(along[2])<.99 else (1,0,0)))
    rise=cross(along,across)
    def end(p):
        return [add(p,add(mul(across,s*w*.5),mul(rise,t*(d or w)*.5)))
                for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    solid(m,end(a),end(b))
def post(m,x,z,y,t,r,n=8,r2=None,shift=0):
    def ring(h,w,dx):
        return [(x+dx+w*cos(i*tau/n),z+w*sin(i*tau/n),h) for i in range(n)]
    lo,hi=ring(y,r,0),ring(t,r if r2 is None else r2,shift)
    if r>=.9 and n==10 and m in ('rim','chalk'):
        strip(m,lo,hi)
    else:
        solid(m,lo,hi)
def panel(m,f,poly,d):
    # Outline runs clockwise on the drawing plane.
    face(m,*(f(u,y,d) for u,y in poly))
def rib(m,f,path,w,d,depth=.12):
    low,high=[],[]
    for i,(u,y) in enumerate(path):
        a,b=path[max(0,i-1)],path[min(i+1,len(path)-1)]
        dx,dy=mul(sub(b,a),w*.5/hypot(*sub(b,a)))
        low.append(f(u-dy,y+dx,d))
        high.append(f(u+dy,y-dx,d))
    outer=mul(sub(f(0,0,1),f(0,0)),depth)
    # The three visible sides of a stone moulding.
    l,r=[[add(p,outer) for p in line] for line in (low,high)]
    if m not in ("chalk","gilt") or depth>.4:
        strip(m,high,low,False)
    strip(m,l,r,False)
    strip(m,low,l,False)
    strip(m,r,high,False)
def path(w,h,s):
    return [(-w,0),(-w,s),(-w*.8,s+(h-s)*.48),(0,h),(w*.8,s+(h-s)*.48),(w,s),(w,0)]
def light(f,w,h,c,rich=False):
    p=path(.5*w,h,h*.66)
    panel('iron',f,p,.028)
    panel(c,f,[(x*.77,y*.90+h*.042) for x,y in p],.048)
    if c=='amber':
        panel('sun',f,[(0,h*.32),(-.25*w,h*.60),(0,h*.85),(.25*w,h*.60)],.055)
    if rich:
        rib('chalk',f,p,.13,.01,.13)
        beam('rim',f(-.7*w,0,.05),f(.7*w,0,.05),.31,.14)
        beam('iron',f(0,0,.07),f(0,h*.68,.07),.057)
        beam('iron',f(-w*.46,h*.55,.071),f(w*.46,h*.55,.071),.055)
def rose(f,h,r,n=10):
    def ring(s,d,phase=0):
        return [f(r*s*cos(i*tau/n+phase),h+r*s*sin(i*tau/n+phase),d) for i in range(n)]
    face('iron',*ring(1,.09)[::-1])
    strip('chalk',ring(1,.06),ring(.88,.22))
    strip('gilt',ring(.88,.22),ring(.80,.11))
    for i in range(n):
        a=i*tau/n
        def p(s,t=0):
            return f(r*s*cos(a+t),h+r*s*sin(a+t),.115)
        face('amber' if i%2 else 'iris',p(.15),p(.56,2.65/n),p(.78),p(.56,-2.65/n))
    face('sun',*ring(.18,.15)[::-1])
def crag(x,z,y,t,rx,rz,dx=0,dz=0,n=7,moss=False):
    # Split, leaning basalt shafts. Lower rings splay towards the talus.
    phase=rng.random()*tau
    profile=[(phase+tau*(i+rng.uniform(-.21,.21))/n,rng.uniform(.74,1)) for i in range(n)]
    prev=None
    outside = y == -2
    rings=[(0,1),(.45,.97),(.85,.78),(1,.39)] if n>5 else [(0,1),(.64,.89),(1,.48)]
    for k,(s,q) in enumerate(rings):
        ring=[]
        for a,r in profile:
            b=a+.11*k
            h=s if k==0 else s-rng.uniform(0,.11 if s<1 else .036)
            ring.append((x+dx*h+rx*q*r*cos(b),z+dz*h+rz*q*r*sin(b),y+(t-y)*h))
        if prev is None:
            if not outside: face('rock',*ring[::-1])
        else:
            if outside:
                for cut in (4.2,8.4):
                    # Cut caps on the tall freestanding shafts, facing the overhead camera.
                    if max(p[2] for p in prev)<cut<min(p[2] for p in ring):
                        section=[add(a,mul(sub(b,a),(cut-a[2])/(b[2]-a[2]))) for a,b in zip(prev,ring)]
                        face('rock',*((u,v,cut) for u,v,_ in section))
            for i in range(n):
                j=(i+1)%n
                m='rock' if rng.random()>.105 else rng.choice(['shade','veil','rock','quartz'])
                face(m,prev[i],prev[j],ring[j],ring[i])
        prev=ring
    face('lichen' if moss else 'rock',*ring)
def export(i,imgs):
    doc=dict(asset=dict(version='2.0',generator="Bastion / A6"),scene=0,scenes=[dict(nodes=[])],
             extensionsUsed=['KHR_materials_emissive_strength'])
    data=bytearray()
    def push(k,**obj):
        array=doc.setdefault(k,[])
        array.append(obj)
        return len(array)-1
    def view(b):
        idx=push('bufferViews',buffer=0,byteLength=len(b),byteOffset=len(data))
        data.extend(b)
        data.extend(b'\0'*(-len(data)%4))
        return idx
    def acc(a,kind):
        a=np.asarray(a,dtype='<f4' if kind!='SCALAR' else '<u2')
        bounds=dict(min=a.min(0).tolist(),max=a.max(0).tolist()) if kind=='VEC3' else {}
        return push('accessors',bufferView=view(a.tobytes()),componentType=5123 if kind=='SCALAR' else 5126,
                    count=len(a),type=kind,**bounds)
    mats={}
    textures={}
    def tex(j):
        if j not in textures:
            textures[j]=push('textures',source=push('images',name=['Ashlar','Amethyst','Scale','Finish'][j],
                                     bufferView=view(imgs[j]),mimeType='image/png'))
        return dict(index=textures[j])
    for name,layer_data in groups.items():
        prim=[]
        for m,tris in layer_data.items():
            if m not in mats:
                metal=m in ('iron','gilt')
                pbr=dict(baseColorFactor=linear(colors[m])+[1],metallicFactor=.68 if metal else 0,
                         roughnessFactor=.34 if metal else .86)
                if m in ['stone','rock','slate']:
                    pbr.update(baseColorTexture=tex(['stone','rock','slate'].index(m)),
                               metallicRoughnessTexture=tex(3),roughnessFactor=1)
                mat=dict(name='Bastion_'+m,pbrMetallicRoughness=pbr,doubleSided=True)
                if m in luminous:
                    mat.update(emissiveFactor=linear(colors[m]),extensions={
                        'KHR_materials_emissive_strength':dict(emissiveStrength=luminous[m])})
                mats[m]=push('materials',**mat)
            verts={}
            idx=[]
            for tri in tris:
                a,b,c=tri
                n=unit(cross(sub(b,a),sub(c,a)))
                axis=max(range(3),key=lambda j:abs(n[j]))
                for x,z,h in (a,c,b):
                    uv=((z if axis==0 else x)/3.3,-(z if axis==2 else h)/3.3)
                    key=((x,h,z),(n[0],n[2],n[1]),uv)
                    idx.append(verts.setdefault(key,len(verts)))
            pos,nor,uv=zip(*verts)
            prim.append(dict(attributes=dict(POSITION=acc(pos,'VEC3'),NORMAL=acc(nor,'VEC3'),TEXCOORD_0=acc(uv,'VEC2')),
                             indices=acc(idx,'SCALAR'),material=mats[m]))
        doc['scenes'][0]['nodes'].append(push('nodes',name=name,mesh=push('meshes',name=name,primitives=prim)))
    doc['buffers']=[dict(byteLength=len(data))]
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    blob=struct.pack('<I4s',len(header),b'JSON')+header+struct.pack('<I4s',len(data),b'BIN\0')+data
    target(i).write_bytes(struct.pack('<4sII',b'glTF',2,len(blob)+12)+blob)
    print(target(i).name, {g:sum(map(len,v.values())) for g,v in groups.items()})


ENV=['EnvFloor1Rock','EnvFloor2Rock','EnvFloor3Spire']
def tower(x,z,y,t,r,solo=False,lean=.26):
    n=14 if solo else 10
    e=t-min(3.65 if t==20 else 5.3,3.3*r)
    def drum(lo,hi):
        post('stone',x,z,lo,hi,r,n)
        post('rim',x,z,lo,lo+.24,r*1.12,n,r)
    if solo:
        drum(y,e)
    else:
        for i,(low,high) in enumerate([(-2,4.2),(4.2,8.4),(8.4,e)]):
            if e>low and y<high:
                group(ENV[i])
                drum(max(low,y),min(e,high))
    for h in [e-2.56,e-5.85,e-9.2]:
        if h<y+.55: continue
        if not solo: group(ENV[2 if h>=8.4 else (1 if h>=4.2 else 0)])
        for j in range(0,n,2):
            a=(j+.5)*tau/n
            dx,dz,_=mul(side(a),r*cos(pi/n))
            light(frame(x+dx,z+dz,h,a),.43*r,1.65 if solo else 1.5,
                  'amber' if j%4==0 else 'iris',solo and h>e-3)
    if not solo: group(ENV[2])
    post('rim',x,z,e-.79,e-.42,r,n,1.13*r)
    post('chalk',x,z,e-.42,e-.26,r*1.14,n)
    post('stone',x,z,e-.26,e,r*1.09,n)
    for i in range(0,n,1 if solo else 2):
        a=(i+.5)*tau/n
        f=frame(x,z,e,a)
        beam('rim',f(0,-1.01,r*.91),f(0,-.43,r*1.12),.19,.24)
    # Bell-cast eaves with overlapping skirts, bent hip and gilt needle.
    prev=None
    for s,q,m in [(0,1.28,'slate'),(.042,1.28,'gilt'),(.27,.78,'slate'),(.268,.86,'iron'),
                  (.55,.43,'slate'),(.543,.50,'iron'),(.85,.10,'slate'),(.9,.13,'gilt'),(1,.012,'gilt')]:
        ring=[(x+lean*s*s+q*r*cos(a*tau/n),z+q*r*sin(a*tau/n),e+s*(t-e)) for a in range(n)]
        if prev: strip(m,prev,ring)
        else: face('iron',*ring[::-1])
        prev=ring
    face('gilt',*ring)
    if solo:
        for j in range(7):
            f=frame(x,z,e-.4,j*tau/7)
            u,v,_=f(0,0,r*1.08)
            post('chalk',u,v,e-.4,e+.56,.115,5)
            post('gilt',u,v,e+.56,e+1.24,.16,5,.012)

def gate(x,z,y,a,w=1.93,deep=.9):
    f=frame(x,z,y,a)
    # A flat-backed arch. Even the spring line clears the full requested rectangle.
    p=path(w,3.99,3.54)
    rib('chalk',f,p,.23,-.09,.37)
    rib('gilt',f,path(w+.19,4.14,3.66),.09,.04,.31)
    for s in (-1,1):
        u,v,_=f(s*(w+.32),0,.16)
        post('stone',u,v,y,y+3.52,.23,8)
        for h in (0,3.25): post('rim',u,v,y+h,y+h+.24,.32,8)
    for i in range(1,5):
        u,h=p[i]
        v,k=p[i+1]
        solid('stone',[f(u,h,-.31),f(v,k,-.31),f(v,k,deep*.18),f(u,h,deep*.18)],
              [f(u,4.2,-.31),f(v,4.2,-.31),f(v,4.2,deep*.18),f(u,4.2,deep*.18)])

def wall(f,l,r,lo,hi,taper=.0):
    if r<=l: return
    def span(m,h,y,s,d):
        def ring(h): return [f(l,h,-.30),f(r,h,-.30),f(r,h,d+taper),f(l,h,s)]
        solid(m,ring(h),ring(y))
    span('stone',lo,hi,.13,.13)
    span('rim',hi-.31,hi-.1,.235,.235)
    span('chalk',hi-.105,hi,.30,.30)

def flyer(x,z,a,y,d=2.15):
    # Through-light between pier and arch. Two flattened splines form the flying half arch.
    f=frame(x,z,y,a)
    u,v,_=f(0,0,d)
    post('stone',u,v,-.3,y+1.4,.44,6,.36)
    post('chalk',u,v,y+.94,y+1.24,.48,6)
    post('slate',u,v,y+1.36,y+2.84,.46,6,.034)
    post('gilt',u,v,y+2.74,y+3.2,.075,5,.014)
    for s in (0,2.15):
        arc=[(d,s),(d*.8,s+1.02),(d*.48,s+1.72),(0,s+2.11)]
        for j in range(3):
            b,h=arc[j]
            c,k=arc[j+1]
            beam('stone',f(0,h,b),f(0,k,c),.43,.38)
        beam('chalk',f(0,s+.4,d),f(0,s+2.42,0),.54,.14)

def gable(f,w,h,t,depth,window=True):
    # A steep nave, trimmed in paired rolled stone verges.
    for d in (0,-depth):
        panel('stone',f,[(-w,h),(0,t),(w,h)],d)
    for s in (-1,1):
        face('slate',f(0,t,.24),f(s*w,h-.12,.24),f(s*w,h-.12,-depth),f(0,t,-depth))
        beam('chalk',f(0,t,.26),f(s*w,h-.12,.26),.26)
        beam('gilt',f(0,t-.33,.29),f(s*(w-.39),h-.12,.29),.085)
        for i in (.4,.72):
            x,z,y=f(s*i*w,t-(t-h)*i,.24)
            post('chalk',x,z,y-.10,y+.49,.14,5,.018)
    beam('gilt',f(0,t,.26),f(0,t,-depth),.16)
    x,z,y=f(0,t,.26)
    post('gilt',x,z,y-.06,y+.9,.13,6,.02)
    if window: rose(f,h+(t-h)*.3,min(w*.47,(t-h)*.32),12)

def envelope():
    # Successive zigzags around the support rectangle. Outer faces rake back at each break.
    sides=[(0,8,pi/2,10,-3),(10,0,0,8,-2),(0,-8,-pi/2,10,0),(-10,0,pi,8,None)]
    for i in range(3):
        group(ENV[i])
        y=i*4.2
        hi=y+4.2 if i<2 else 12.8
        for j,(x,z,a,half,u) in enumerate(sides):
            f=frame(x,z,0,a)
            l=-half if i!=2 or j!=0 else -1.8
            end=half if i!=2 or j!=3 else 5.1
            if (i==0 and j<3) or (i==1 and j==2):
                wall(f,l,u-1.93,y if i else -2,hi,.32)
                wall(f,u+1.93,end,y if i else -2,hi,.61)
                gate(*f(u,y),a)
            else:
                mid=(l+end)*.5
                wall(f,l,mid,y if i else -2,hi,.8)
                wall(f,mid,end,y if i else -2,hi,.51)
            for p in [[-7,1.9,4.5,6.3],[-5,2.5,5.5],[-6,-3.6,3.1,5.7],[-5.4,-3.4,2.8,4.2]][j]:
                if p<l or p>end or (i==0 and j<3 and abs(p-u)<2.65): continue
                if i==1 and j==0 and p==-7: continue
                if i==2 and j==2 and abs(p)<3.5: continue
                base=l if ((i==0 and j<3 or i==1 and j==2) and p<u) else None
                if i==0 and j<3 or i==1 and j==2:
                    push=.13+(.32*(p-l)/(u-1.93-l) if base is not None else .61*(p-u-1.93)/(end-u-1.93))
                else:
                    push=.13+(.8*(p-l)/(mid-l) if p<mid else .51*(p-mid)/(end-mid))
                light(frame(*f(p,y+.76,push+.033),a),.88,2.52,'iris' if (p<0)==(i%2==1) else 'amber',i==2)
    # A high paired window in the eastern transept.
    for t in (-2.82,-1.26):
        light(frame(10.94+.1*t,-t,9.14,0),1.06,2.72,'amber' if t<-2 else 'iris')
    # Southwest loggia, set back to preserve a clear view across the open terrace.
    f=frame(0,5,0,pi/2)
    wall(f,-10,-7.73,8.4,12.8)
    wall(f,-3.87,-1.8,8.4,12.8)
    wall(frame(-1.8,0,0,pi),5,8,8.4,12.8)
    gate(-5.8,5,8.4,pi/2)
    beam("rim",(-7.73,5,12.70),(-3.87,5,12.70),.53,.2)
    for a,b in [((-10,8,8.63),(-1.8,8,8.63)),((-10,5,8.63),(-10,8,8.63))]:
        beam('stone',a,b,.38,.45)
        for j in range(0,round(2*hypot(*sub(a,b)[:2])),2):
            u=add(a,mul(unit(sub(b,a)),j*.5))
            beam('rim',u,add(u,(0,0,.58)),.46)
    # Faceted terraces wrap the rock rather than filling the room. Each shaft dies into a ledge.
    banks=[(-11.35,-6.9,1.62,3.30,12.9),(-11.32,-3.2,1.6,2.8,8.9),
           (-11.4,1.4,1.57,3.2,7.6),(-11.3,5.5,1.58,3.6,5.9),
           (-8.8,-9.25,3.62,1.68,10.5),(-4.65,-9.4,2.65,1.55,7.4),
           (5.85,-9.4,3.91,1.55,13.55),(10.77,-8.78,2.15,2.12,10.35),
           (11.33,-4.8,1.6,3.67,11.2),(11.3,-1.68,1.65,1.56,7.1),
           (11.4,6.75,1.56,2.65,8.5),(7.36,8.9,3.78,1.08,7.48),
           (2.05,8.89,2.71,1.1,4.1),(-7.85,8.83,2.74,1.13,5.9)]
    for x,z,rx,rz,t in banks:
        for k in range(4):
            a=tau*k/3
            u,v=(0,0) if not k else (.52*cos(a),.52*sin(a))
            size=1 if not k else rng.uniform(.37,.49)
            peak=t if not k else t*rng.uniform(.19,.92)
            # Split tall outcrops on floor planes so they cannot occlude the cutaway.
            group(ENV[0])
            crag(x+u*rx,z+v*rz,-2,peak,rx*size,rz*size,
                 -.57*u*rx,-.57*v*rz,6 if k==0 else 5,k%3==1)
    # Rise from the court on the SW diagonal to the high NE keep.
    for args in [(-11.05,.18,2.1,19,1.47),(10.82,-8.81,3.8,16,1.65),
                 (8.11,8.51,2.2,12,1.15),(-5.55,-9.16,3.1,14.6,1.38)]:
        tower(*args)
    group(ENV[1])
    for spec in [(-10,-3.15,pi,7.53,2.46),(10,-1.37,0,7.91,2.48),(10,5.12,0,7.64,2.47),
                 (4.4,-8,-pi/2,6.88),(-3.25,-8,-pi/2,5.4),(.13,8,pi/2,5.72,1.53),
                 (5.27,8,pi/2,5.99,1.52)]:
        flyer(*spec)
    # Gatehouse upper chamber with paired polychrome archivolts.
    f=frame(-3,8.76,0,pi/2)
    wall(f,-2.86,2.86,4.2,8.4)
    rose(frame(-3,8.91,0,pi/2),6.39,1.37,12)
    for s in (-1,1):
        light(frame(*f(2.02*s,4.91,.15),pi/2),.57,2.73,'amber',True)
    group(ENV[2])
    # Lower roofs are hipped and stepped away from the exposed southwest corner.
    for l,r,z0,z1,top in [(-10,-1.8,-8,5,14.53),(-1.8,10,-8,8,15.22)]:
        lo=[(l,z0,12.79),(r,z0,12.79),(r,z1,12.79),(l,z1,12.79)]
        hi=[(x+(1.87 if x==l else -1.87),z+(2.1 if z==z0 else -2.1),top) for x,z,y in lo]
        strip('slate',lo,hi)
        face('slate',*hi)
        face('shade',*lo[::-1])
        for a,b in zip(lo,hi): beam('rim',a,b,.17)
    f=frame(3.25,8.67,0,pi/2)
    gable(f,4.13,12.78,16.69,10.9)
    gable(frame(-6.02,5.31,0,pi/2),3.97,12.79,15.96,9.6)
    # Crossing lantern on the spur and two attendant pinnacles.
    tower(4.13,-4.47,12.74,20,1.98,lean=-.45)
    tower(-8.17,-4.42,12.68,17.66,1.37)
    tower(-.63,2.33,12.75,18.22,1.34)
    # Projected choir and a stone wheel above the stacked bridge openings.
    north=frame(0,-8.88,0,-pi/2)
    gable(north,3.31,12.68,16.84,5.85,False)
    rose(frame(0,-9.04,0,-pi/2),13.78,1.32,10)
    wall(north,-3.26,3.26,8.4,12.76)
    for u in (-1.61,0,1.61):
        light(frame(*north(u,8.93,.165),-pi/2),.94,3.14,'iris' if not u else 'amber',True)
    # Angled shoulders at the sides of the projecting choir.
    for s in (-1,1):
        beam('stone',north(3.13*s,10.47,0),north(4.33*s,10.47,-1.02),.51,4.13)
    # Raked courses break up the long eastern and western elevations.
    for s in (-1,1):
        x=10*s
        for a,b,y,t in [(-5.3,-2.6,12.63,14.56),(-2.6,.14,14.56,12.63)]:
            beam('rim',(x,a,y),(x,b,t),.27)
            face('slate',(x,a,y),(x,b,t),(x-s*3.3,b,t),(x-s*3.3,a,y))
        face('stone',(x,-5.3,12.63),(x,-2.6,14.56),(x,.14,12.63))
    # Narrow returns at the gatehouse keep the setback legible from the side.
    for s in (-1,1):
        beam('stone',(-3+s*2.72,8.81,6.30),(-3+s*3.14,8.04,6.30),.31,4.2)


    # Clip even oblique flyer ribs, spire skirts and glass at each storey seam.
    # Retain winding and UV continuity on both sides of a split.
    sources=list(groups.values())
    groups.clear()
    for source in sources:
        for mat,triangles in source.items():
            for tri in triangles:
                poly=list(tri)
                for j,h in enumerate((4.2,8.4,21.)):
                    if not poly: break
                    group(ENV[j])
                    lower,upper=[],[]
                    for a,b in zip(poly,poly[1:]+poly[:1]):
                        if a[2]<=h: lower.append(a)
                        if a[2]>=h: upper.append(a)
                        if min(a[2],b[2])<h<max(a[2],b[2]):
                            p=add(a,mul(sub(b,a),(h-a[2])/(b[2]-a[2])))
                            lower.append(p)
                            upper.append(p)
                    face(mat,*lower)
                    poly=upper if len(lower)<len(poly) or any(p[2]>h for p in poly) else []

def interior():
    # Tangent-aligned bays. The open bay between shoulders is an actual recess.
    bays=[(-9.82,-4.65,0,2.34),(-9.82,-.21,0,1.98),(-5.87,-7.85,pi/2,2.68),
          (9.82,-.035,pi,1.82),(9.82,5.9,pi,1.48),(4.54,7.83,-pi/2,2.43)]
    for i in range(3):
        group('IntRockF'+str(i+1))
        h=4.2*i
        for j,(x,z,a,b) in enumerate(bays):
            if j==3 and i==0: continue
            if j==4 and i==0: b=1.22
            f=frame(x,z,h,a)
            for s in (-1,1):
                for k in range(2):
                    u,v,_=f(s*(b-.25*k),0,.44+k*.28)
                    crag(u,v,h,h+(3.91 if k==0 else rng.uniform(1.4,3.35)),
                         .62 if k==0 else .44,.55,-.13*cos(a),-.13*sin(a),5,True)
                for k in range(2):
                    u,v,_=f(s*(b-.64),0,.75)
                    y=h+(.21 if k==0 else 2.18)
                    crag(u,v,y,y+.29,.58,.53,.06,.03,5,True)
            rib('veil',f,path(b,3.94,1.79),.48,.23,.76)
            rib('rim',f,path(b-.1,3.79,1.83),.18,1,.14)
            if i==2:
                rib('gilt',f,path(b-.31,3.63,1.88),.056,1,.14)
            # Split geode in the sealed library chamber.
            if i==1 and j==4:
                rib('iris',f,[(-.45,.29),(-.18,1.19),(.31,1.42),(-.14,2.31),(.42,3.48)],.073,.52,.07)
                for s in (-1,1):
                    u,v,_=f(s*.65,0,.26)
                    crag(u,v,h,h+3.72,.4,.55,.12,.06,5)
            elif j!=2 or i!=1:
                light(frame(*f(0,.69,.52),a),.72 if i<2 else 1.14,2.39,
                      'amber' if (j+i)%2==0 else 'iris',True)

def turret():
    group('CragFoot')
    crag(0,0,0,4.97,2.39,2.1,.22,.15,10)
    for j in range(16):
        a=j*tau/16
        crag(1.72*cos(a),1.55*sin(a),0,rng.uniform(1.25,5.68),.86,.82,-.42*cos(a),-.36*sin(a),7,j%3==0)
    group('WatchLantern')
    tower(.1,.03,2.52,13.5,1.61,True,-.42)
    for j in range(7):
        f=frame(.1,.03,3.4,tau*j/7)
        beam('stone',f(0,0,1.93),f(0,3.26,1.46),.43,.48)
        beam('chalk',f(0,3.24,1.47),f(0,3.25,1.85),.48,.17)

def balcony():
    group('CorbelDeck')
    poly=[(-2.42,0),(2.42,0),(2.42,1.46),(1.58,2.34),(-1.58,2.34),(-2.42,1.46)]
    for lo,hi,s,m in [(-.51,-.27,.94,'stone'),(-.27,-.19,1,'chalk'),(-.19,0,.987,'stone')]:
        solid(m,[(x*s,z*s,lo) for x,z in poly],[(x*s,z*s,hi) for x,z in poly])
    for x in [-1.78,0,1.78]:
        f=frame(x,0,0,0)
        p=[(.34,-1.86),(.41,-1.22),(.86,-.81),(1.55,-.49),(1.94,-.30)]
        rib('rim',f,[(-u,y) for u,y in p],.31,-.24,.48)
        rib('gilt',f,[(-u,y) for u,y in p],.066,-.25,.50)
        post('stone',x,.37,-1.96,-.42,.226,6,.36)
    group('TrefoilRail')
    # Repeated pierced three-lobe tracery, open at the wall.
    for i in range(1,6):
        a,b=poly[i],poly[(i+1)%6]
        a,b=mul(a,.933),mul(b,.933)
        dx,dz=sub(b,a)
        L=hypot(dx,dz)
        f=frame(*a,0,atan2(dz,dx)+pi/2)
        beam('chalk',f(0,.92),f(L,.92),.21,.15)
        beam('rim',f(0,.09),f(L,.09),.22,.18)
        count=4 if i==3 else 2
        for j in range(count):
            mid=(j+.5)*L/count
            # A pierced panel with a trefoil-shaped inner boundary.
            def loop(inner,d):
                pts=[]
                for k in range(12):
                    a=tau*k/12
                    s=.74+.18*cos(3*(a-pi/2)) if inner else 1/max(abs(cos(a)),abs(sin(a)))
                    pts.append(f(mid+cos(a)*s*L/(2*count),.504+sin(a)*s*.353,d))
                return pts
            back,front=loop(True,-.058),loop(True,.058)
            strip('stone',loop(False,.058),front)
            strip('rim',back,loop(False,-.058))
            strip('chalk',front,back)
        for u in ([0,L] if i==5 else [0]):
            x,z,_=f(u,0)
            z=max(.16,z)
            post('stone',x,z,0,1.08,.177,6)
            post('gilt',x,z,1.08,1.33,.155,6,.02)
    group('IronSconces')
    for s in (-1,1):
        x=2.23*s
        beam('iron',(x,.08,.99),(x,.08,1.93),.126)
        beam('iron',(x,.08,1.34),(x,.54,1.69),.08)
        beam('iron',(x,.08,1.73),(x,.61,1.73),.10)
        post('iron',x,.57,1.61,1.83,.09,6,.21)
        post('amber',x,.57,1.83,2.23,.154,6,.121)
        post('iron',x,.57,2.23,2.43,.22,6,.036)
        for j in range(4):
            u,v,_=side(j*pi/2)
            post('iron',x+u*.149,.57+v*.149,1.81,2.27,.028,4)

if os.getenv('A6_MODE')!='proof':
    paints=pigments()
    for i,build in enumerate((envelope,interior,turret,balcony)):
        groups=defaultdict(lambda:defaultdict(list))
        rng=random.Random(1446+i)
        build()
        export(i,paints)


def proof():
    import bpy, shutil
    from mathutils import Vector
    godot=os.environ.get("A6_GODOT") or shutil.which("Godot_v4.7.2-stable_win64_console.exe")
    python=os.environ.get("A6_PYTHON") or shutil.which("python")
    rows=subprocess.check_output([godot,"--headless","--path",str(GAME),"--script",
                                  "res://cozy_lab/tools/blender_v2/check_ab_06.gd","--","--reference"])
    ref=[json.loads(line[5:]) for line in rows.splitlines() if line.startswith(b'A6REF')]
    assert ref and any(row[0]=='roof' for row in ref)
    frames=bytearray()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=int(os.getenv('A6_SAMPLES','12'))
    scene.cycles.max_bounces=4
    scene.cycles.use_denoising=True
    scene.cycles.sample_clamp_indirect=4
    prefs=bpy.context.preferences.addons['cycles'].preferences
    if 'OPTIX' in [x[0] for x in prefs.get_device_types(bpy.context)]:
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        for device in prefs.devices: device.use=device.type=='OPTIX'
        if any(d.use for d in prefs.devices): scene.cycles.device='GPU'
    scene.render.resolution_x=1000
    scene.render.resolution_y=910
    scene.render.resolution_percentage=int(os.getenv('A6_PERCENT','100'))
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.16
    scene.world=bpy.data.worlds.new('Twilight')
    scene.world.color=(.224,.214,.386)
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    bpy.ops.mesh.primitive_plane_add(size=600,location=(0,0,-.012))
    floor=bpy.context.object
    ground=bpy.data.materials.new('Ground')
    ground.diffuse_color=(.056,.041,.103,1)
    ground.roughness=.91
    floor.data.materials.append(ground)
    # Matched lighting for both proofs. A uses shader-slot swatches.
    palette=dict(stone='93818c',trim='c2aea7',slate='40476b',marble='654e82',
                 iron='362f43',wood='674433',plank='8a6350',gold='d69b4a')
    mats={}
    def reference(section,key,paint,points,indices,colors):
        mesh=bpy.data.meshes.new(key+paint)
        faces=[indices[k:k+3][::-1] for k in range(0,len(indices),3)]
        mesh.from_pydata(points,[],faces)
        mesh.update()
        obj=bpy.data.objects.new(key+paint,mesh)
        scene.collection.objects.link(obj)
        slots={}
        for p,tri in zip(mesh.polygons,faces):
            col=colors[tri[0]] if colors else palette.get(paint,'928190')
            if col not in slots:
                if (paint,col) not in mats:
                    mat=bpy.data.materials.new(paint+col)
                    mat.diffuse_color=(*linear(col),1)
                    mat.roughness=.82
                    if paint in ('glow','flame'):
                        mat.use_nodes=True
                        bs=mat.node_tree.nodes.get('Principled BSDF')
                        bs.inputs['Emission Color'].default_value=(*linear(col),1)
                        bs.inputs['Emission Strength'].default_value=3.4
                    mats[paint,col]=mat
                slots[col]=len(slots)
                mesh.materials.append(mats[paint,col])
            p.material_index=slots[col]
        return obj
    original=[(row[0],row[1],reference(*row)) for row in ref]
    models=[]
    for i in [0,1,3,2]:
        before=set(scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(target(i)))
        for obj in set(scene.objects)-before:
            if obj.type!='MESH': continue
            if i==3: obj.location=(2.86,-8.61,8.4)
            if i==2: obj.location=(-11.12,8.46,-1)
            models.append((i,obj))
    bpy.ops.object.camera_add()
    cam=scene.camera=bpy.context.object
    cam.data.type='ORTHO'
    lights=[]
    for a,e,power,color,width in [(-.92,.78,28,(1,.73,.53),.7),(2.4,.64,45,(.46,.69,1),.46),
                                  (.81,.38,10,(.80,.57,1),.7)]:
        bpy.ops.object.light_add(type='AREA')
        lamp=bpy.context.object
        lamp.data.color=color
        lamp.data.size=width*35
        lamp.data.energy=power*35*35
        lights.append((lamp,a,e))
    for view,(angle,pitch,width,h) in enumerate([(-.58,.37,37.2,7.83),(2.23,.32,37.6,7.95),(.74,.84,31.5,1.42)]):
        def place(obj,a,e,d):
            v=Vector((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
            obj.location=Vector((0,0,h))+v*d
            obj.rotation_euler=v.to_track_quat('Z','Y').to_euler()
        cam.data.ortho_scale=width
        place(cam,angle,pitch,80)
        for lamp,a,e in lights: place(lamp,angle+a,e,44)
        for variant in (0,1):
            for section,key,obj in original:
                visible=not variant
                if view==2:
                    visible=key.startswith('1/') and key not in ['1/Ceiling','1/Tall']
                    if variant and section=='shell': visible=False
                elif section=='rooms': visible=False
                obj.hide_render=not visible
            for i,obj in models:
                obj.hide_render=not variant or (view==2 and obj.name not in ['EnvFloor1Rock','IntRockF1'])
            # The three slabs belong to the gameplay shell. Add simple neutral
            # stand-ins behind B's openings for the exterior views.
            for obj in scene.objects:
                if obj.name.startswith("Slab"): obj.hide_render=not variant or view==2
            if view==0 and variant:
                for level in (0,4.2,8.4):
                    bpy.ops.mesh.primitive_cube_add(location=(0,0,level-.15),scale=(10,8,.15))
                    bpy.context.object.name='Slab'
                    bpy.context.object.data.materials.append(mats['trim',palette['trim']])
            # A common ground sheet for the exposed floor. B deliberately has no gameplay slabs.
            if view==2 and variant:
                bpy.ops.mesh.primitive_cube_add(location=(0,0,-.14),scale=(10,8,.15))
                bpy.context.object.data.materials.append(mats['trim',palette['trim']])
            bpy.ops.render.render()
            bpy.data.images['Render Result'].save_render(filepath=str(PLATE),scene=scene)
            photo=PLATE.read_bytes()
            frames.extend(struct.pack('<I',len(photo))+photo)
    subprocess.run([python,'-B',str(HERE/'stitch_ab_06.py')],input=frames,check=True)

if os.getenv('A6_MODE')!='build':
    proof()

