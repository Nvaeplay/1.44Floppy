"""Phase 7. Run with Blender 4.5 LTS --background --factory-startup --python.
Coordinates below are Godot metres. Only the final mesh conversion changes axes.
"""
import bpy, math, random, json, struct, traceback, os
from mathutils import Vector
from pathlib import Path
from math import sin, cos, pi, tau
import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
PROV = LAB.parent/'province/assets'
OUT = LAB/'assets/models_v3'
DOC = LAB.parents[1]/'docs/phase7_redesign'
OLD = ['PM_CastleBrick','PM_TrimStone','PM_SlateRoof','PM_AmethystStone','PM_Iron',
       'PM_Gold','PM_AmberGlow','PM_ObsidianTech','PM_CircuitGlow']
B,T,S,R,I,G,A,D,C = range(9)
RED,WOOD,VIOLET,FLOOR,EMBER,BLUE,LEAF = range(9,16)
rng=random.Random(1447)
compact=False
mesh={}
mats=[]
def log(s):
    with open(HERE/'status.log','a') as f: print(s,file=f)
def bc(p):
    x,y,z=p
    return Vector((x,-z,y))
def paint():
    mats.clear()
    for i,(name,tex,color,metal,rough,emit) in enumerate([
        ('Ashlar','castle_brick','ffffff',0,.78,0),('Cornice','trim_stone','ffffff',0,.65,0),
        ('Fishscale','slate_roof','ffffff',.08,.51,0),('Porphyry','amethyst_stone','ffffff',0,.86,0),
        ('Wrought',None,'281839',.7,.39,0),('Orichalcum',None,'ffb335',.68,.33,.22),
        ('Honey',None,'ffb434',0,.32,5.2),('Onyx',None,'19132c',.15,.64,0),
        ('Runelight',None,'43e6ff',.12,.25,2.5),('Wine',None,'ac1637',0,.89,0),
        ('Walnut','plank_wood','ffffff',0,.67,0),('Iolite',None,'b05aff',.2,.33,1.7),
        ('Flags','trim_stone','ffffff',0,.78,0),('Coals',None,'ff4915',0,.52,3.1),
        ('Ultramarine',None,'243996',.06,.5,0),('Jade',None,'157574',.1,.52,0)]):
        m=bpy.data.materials.new(name)
        mats.append(m)
        m.use_nodes=True
        n=m.node_tree.nodes
        p=n.get('Principled BSDF')
        rgb=[(v/255)**2.2 for v in bytes.fromhex(color)]+[1]
        for k,v in [('Base Color',rgb),('Roughness',rough),('Metallic',metal),('Emission Color',rgb),('Emission Strength',emit)]:
            p.inputs[k].default_value=v
        if tex:
            albedo=bpy.data.images.load(str(PROV/'textures'/('p_'+tex+'.png')),check_existing=True)
            link=m.node_tree.links.new
            a=n.new('ShaderNodeTexImage')
            a.image=albedo
            link(a.outputs[0],p.inputs['Base Color'])
            normal=bpy.data.images.get(tex+'_relief')
            if not normal:
                pixels=np.array(albedo.pixels[:],dtype='f').reshape(512,512,4)
                h=pixels[:,:,:3].mean(2)**.55
                v=np.stack([*(1.8*(np.roll(h,1,k)-np.roll(h,-1,k)) for k in (1,0)),np.ones_like(h)],axis=2)
                pixels[:,:,:3]=.5+.5*v/np.linalg.norm(v,axis=2)[:,:,None]
                normal=bpy.data.images.new(tex+'_relief',width=512,height=512,alpha=False)
                normal.colorspace_settings.name='Non-Color'
                normal.pixels.foreach_set(pixels.ravel())
                normal.pack()
            t=n.new('ShaderNodeTexImage')
            t.image=normal
            nm=n.new('ShaderNodeNormalMap')
            link(t.outputs[0],nm.inputs['Color'])
            link(nm.outputs[0],p.inputs['Normal'])

def group(name):
    global batch
    batch=mesh.setdefault(name,[])
def face(m,pts,uv=None):
    pts=list(map(Vector,pts))
    n=(pts[1]-pts[0]).cross(pts[2]-pts[0])
    if n.length<1.e-7: return
    if uv is None:
        axis=max(range(3),key=lambda j:abs(n[j]))
        uv=[((p.z if axis==0 else p.x)/4,(-p.z if axis==1 else p.y)/4) for p in pts]
    batch.append((m,pts,uv))
def finish():
    objs=[]
    for key,faces in mesh.items():
        verts=[]; polys=[]; uv=[]; ids=[]; slots=[]
        for m,points,coords in faces:
            if m not in slots: slots.append(m)
            polys.append(tuple(range(len(verts),len(verts)+len(points))))
            verts.extend(map(bc,points))
            uv.extend(coords)
            ids.append(slots.index(m))
        me=bpy.data.meshes.new(key)
        me.from_pydata(verts,[],polys)
        for j in slots: me.materials.append(mats[j])
        me.polygons.foreach_set('material_index',ids)
        me.uv_layers.new().data.foreach_set('uv',[v for p in uv for v in p])
        me.update()
        o=bpy.data.objects.new(key,me)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    mesh.clear()
    return objs
def export(name,budget):
    objs=finish()
    count=sum(len(o.data.loop_triangles) for o in objs)
    log(f'{name}  {count} / {budget}')
    if count>budget: log(str([(o.name,len(o.data.loop_triangles)) for o in objs]))
    assert count<=budget
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',use_selection=True,
        export_lights=False,export_cameras=False,export_animations=False,export_yup=True,export_materials='EXPORT')
    for o in objs: bpy.data.objects.remove(o,do_unlink=True)

def join(m,a,b,closed=True):
    for j in range(0 if closed else 1,len(a)): face(m,[a[j-1],a[j],b[j],b[j-1]])
def box(m,x,y,z,w,h,d,angle=0):
    def layer(v):
        return [(x+a*cos(angle)+b*sin(angle),v,z-a*sin(angle)+b*cos(angle))
                for a,b in [(-w/2,d/2),(w/2,d/2),(w/2,-d/2),(-w/2,-d/2)]]
    a,b=layer(y),layer(y+h)
    join(m,a,b)
    face(m,a[::-1]);face(m,b)
def ring(x,y,z,r,n=8,turn=0):
    return [(x+r*sin(a*tau/n+turn),y,z+r*cos(a*tau/n+turn)) for a in range(n)]
def lathe(m,x,z,profile,n=8,turn=0):
    levels=[ring(x,y,z,r,n,turn) for y,r in profile]
    for a,b in zip(levels,levels[1:]): join(m,a,b)
    face(m,levels[0][::-1]);face(m,levels[-1])
def rod(m,p,q,r,n=5):
    if compact: n=3
    p,q=Vector(p),Vector(q)
    v=(q-p).normalized()
    u=v.orthogonal().normalized()*r
    w=v.cross(u)
    a=[u*cos(i*tau/n)+w*sin(i*tau/n) for i in range(n)]
    join(m,[p+t for t in a],[q+t for t in a])
def band(m,x,y,z,r,w,n=32):
    join(m,ring(x,y,z,r,n),ring(x,y,z,r-w,n))
def star(x,y,z,r,points=8):
    for i in range(points):
        a=tau*i/points
        def at(d,t): return (x+d*sin(t),y,z+d*cos(t))
        v=at(r*(.71 if i%2 else 1),a)
        for sign,m in [(1,G),(-1,C)]:
            face(m,[(x,y,z),v,at(.24*r,a+sign*pi/points)])
def moon(x,y,z,r):
    outer=[];inner=[]
    for j in range(17):
        a=(j/16-.5)*4.36
        outer.append((x+sin(a)*r,y+r*(1-cos(a)),z))
        inner.append((x+sin(a*.78)*.826*r,y+r*(1.44-.97*cos(.78*a)),z))
    for side in (-.13,.13):
        move=lambda path:[(u,v,w+side*r) for u,v,w in path]
        join(G,move(outer),move(inner),False)
    for path in [outer,inner]: join(G,[(u,v,w-.13*r) for u,v,w in path],[(u,v,w+.13*r) for u,v,w in path],False)

def old(part,transform,minimum=None):
    """Read original raw triangles and UVs. Clip the keep above the occupied storeys."""
    buf=(PROV/'models'/('citadel_'+part+'.glb')).read_bytes()
    end=20+struct.unpack_from('<I',buf,12)[0]
    gl=json.loads(buf[20:end])
    def stream(idx):
        a=gl['accessors'][idx]
        start=end+8+gl['bufferViews'][a['bufferView']].get('byteOffset',0)+a.get('byteOffset',0)
        k={'VEC3':'fff','VEC2':'ff','SCALAR':('H' if a['componentType']==5123 else 'I')}[a['type']]
        return list(struct.iter_unpack('<'+k,buf[start:start+a['count']*struct.calcsize('<'+k)]))
    for obj in gl['meshes']:
        for p in obj['primitives']:
            m=OLD.index(gl['materials'][p['material']]['name'])
            pos=stream(p['attributes']['POSITION'])
            uv=stream(p['attributes']['TEXCOORD_0'])
            idx=stream(p['indices'])
            for i in range(0,len(idx),3):
                tri=[(Vector(transform(*pos[j])),Vector((uv[j][0],1-uv[j][1]))) for j, in idx[i:i+3]]
                if part=='gatehouse' and m==T and all(abs(v.x)<10.46 and v.y<.16 for v,_ in tri): continue
                if minimum!=None:
                    clip=[]
                    for (a,u),(b,v) in zip(tri[-1:]+tri[:-1],tri):
                        if (a.y>=minimum)!=(b.y>=minimum):
                            t=(minimum-a.y)/(b.y-a.y)
                            clip.append((a.lerp(b,t),u.lerp(v,t)))
                        if b.y>=minimum: clip.append((b,v))
                    tri=clip
                if len(tri)>=3: face(m,*zip(*tri))


def lantern(x,y,z,s=1):
    if s<=.82:
        lathe(I,x,z,[(y,.05),(y+.17,.28),(y+.22,.28)],5)
        lathe(A,x,z,[(y+.22,.23),(y+.63,.26)],5)
        lathe(I,x,z,[(y+.63,.36),(y+.89,.06)],5)
        return
    def shell(m,prof):
        lathe(m,x,z,[(y+h*s,r*s) for h,r in prof],6)
    shell(I,[(0,.08),(.18,.36),(.28,.32)])
    shell(A,[(.28,.29),(.81,.36)])
    shell(I,[(.78,.44),(.84,.44),(1.15,.09),(1.31,.045)])
    for a,b in zip(ring(x,y+.27*s,z,.29*s,6),ring(x,y+.83*s,z,.37*s,6)): rod(I,a,b,.032*s,4)
    shell(G,[(.76,.39),(.8,.39)])
def rock(x,y,z,r,h,depth=None,mat=R):
    n=rng.randint(5,8)
    if compact: n=5
    a=rng.random()
    dx=rng.uniform(-.42,.42)
    prev=None
    for height,scale in ([(0,1),(.71,.74),(1,.17)] if compact else [(0,1),(.34,.97),(.79,.65),(1,.17)]):
        row=[]
        for k in range(n):
            t=k*tau/n+a
            q=scale*rng.uniform(.75,1.04)
            row.append((x+r*(sin(t)*q+dx*height),y+h*(height+rng.uniform(-.09,.05) if 0<height<1 else height),z+(depth or r)*cos(t)*q))
        if prev: join(mat,prev,row)
        prev=row
    face(mat,row)
def crystal(x,y,z,h,m):
    for j in range(3):
        l=h*(1-.22*j)
        rock(x+.2*h*(j-1),y,z+.08*h*j,l*.16,l,mat=m)
def facade():
    group('Ext_Front')
    old('gatehouse',lambda x,y,z:(3.5*x,2.6*y,(z-1.75)*2.8))
    for s in (-1,1):
        old('tower',lambda x,y,z:(s*27.7+2.75*x,2.55*y,-6.5+2.75*z))
        moon(s*27.7,31.8,-6.5,.94)
        moon(s*17.92,29.8,-2.324,.85)
        # Original cantilevered lamp detail, repeated lower for the walking scale.
        for x,z,y in [(11.9,0,5),(14.6,1.1,3.4)]:
            box(I,s*x,y+2,z+1.1,.24,.26,2.8)
            rod(I,(s*x,y+.7,z),(s*x,y+2,z+1.7),.12)
            rod(I,(s*x,y+1.45,z+2),(s*x,y+2,z+2),.065)
            lantern(s*x,y,z+2,1.18)
        for j in range(14):
            x=rng.uniform(18,33)
            rock(s*x,-2,1.5+(x-22)*.25,rng.uniform(1.3,3.8),rng.uniform(3,9))
        for j in (20,27,33): crystal(s*j,-.6,6,2.5,VIOLET)
    group('Ext_Rear')
    for s in (-1,1):
        old('wall',lambda x,y,z:(s*(27+z*2),3.3*y,-17+1.05*x))
        old('tower',lambda x,y,z:(s*30+1.86*x,y*3.43,-19+z*1.86))
        moon(s*30,42.8,-19,.88)
        for j in range(2):
            x,z=s*(25+j*4),-52+j*4
            box(B,x,0,z,4,25-j*4,4)
            box(T,x,24-j*4,z,4.6,1,4.6)
            lathe(S,x,z,[(25-4*j,3.5),(26-4*j,2.8),(33-4*j,.16)],4,pi/4)
            moon(x,33-4*j,z,.73)
        box(B,s*18.2,0,-14.8,11.5,22.5,6.4)
    group('Ext_Roof')
    old('keep',lambda x,y,z:(max(-37.9,min(37.9,3.5*x)),3.14*y if y<=11 else 34.54+(y-11)*1.69,-36+2.26*z),22.5)
    for s in (-1,1):
        moon(s*20.475,50.6,-21.649,1.03)
    # Leaded hip cap over aisles.
    for s in (-1,1):
        face(S,[(s*23.8,22.5,-54.4),(s*23.8,22.5,-17.6),(s*12,29,-17.6),(s*12,29,-54.4)])
    export('citadel_v3_exterior_facade',38000)
def massif():
    for s,gap in [(1,31),(-1,40)]:
        group('Massif_East' if s==1 else 'Massif_North')
        for start,end in [(9,gap-3),(gap+3,66)]:
            for i in range(start,end,4):
                z=min(end-2.1,i+2.1)
                for j in range(3):
                    x=29+j*5+rng.uniform(-1,1)
                    h=8+min(28,z*.59)+rng.uniform(-4,9)-6*j
                    rock(s*x,-6,-z,6.1,h+6, min(4.1,z-start,end-z)*.95)
            box(R,s*29,-5,-(start+end)/2,11,17,end-start)
        for j in range(5):
            rock(s*(26+j*3),12 if s==-1 else 5,-gap,3.2,rng.uniform(9,18),5)
    group('Massif_Crown')
    for j in range(24):
        x=-36+j*3
        rock(x,-6,-61+rng.uniform(-1,1),rng.uniform(4,8),rng.uniform(32,48)-abs(x)*.23,5.8)
        rock(x,-6,-66,6.5,rng.uniform(23,38),4)
    export('citadel_v3_mountain_massif',12000)
def arch(m,x,y,z,w,spring,top,thick=.27,depth=.42):
    def path(t,d):
        return [(x+v*(w+t),y+(top-spring+t)*cos(v*pi/2)**.64+spring,z+d) for v in [(j-8)/8 for j in range(17)]]
    a,b,c,d=[path(t,q) for t,q in [(0,0),(thick,0),(thick,depth),(0,depth)]]
    for p,q in [(a,b),(b,c),(c,d),(d,a)]: join(m,p,q,False)
    for sign in (-1,1): box(m,x+sign*(w+thick/2),y,z+depth/2,thick,spring,depth)
def ramp(z1,z2,y1,y2,w):
    for j in range(int(z1-z2)):
        z=z1-j
        y=lambda q:y1+(y2-y1)*(z1-q)/(z1-z2)
        for k in range(-w,w,2):
            face(FLOOR,[(k,y(z),z),(k+2,y(z),z),(k+2,y(z-1),z-1),(k,y(z-1),z-1)])
    for x in (-3.2,3.2): rod(G,(x,y1+.018,z1),(x,y2+.018,z2),.04)
def cave():
    group('Cavern_Floor')
    ramp(0,-18,0,2,10)
    group('Cavern_Walls')
    for s in (-1,1):
        for i in range(18):
            z=-i-.5
            x=8.1+i*.17
            rock(s*x,-1,z,2.25,rng.uniform(8.8,12.6),1.7)
            rock(s*(x-1.45),i/9-.45,z,1.26,rng.uniform(1,3),1.35)
            if i%3==1:
                crystal(s*(x-2.7),i/9,z,1.75+rng.random(),VIOLET if i%2 else C)
                p=(s*(x-2),i/9+1,z)
                for j in range(5):
                    q=(s*(x-2.17),p[1]+.72,z+rng.uniform(-.63,.63))
                    rod(C if i%2 else VIOLET,p,q,.056)
                    p=q
        for i in [3,8,13,17]:
            x=s*(4.95+i*.08)
            y=i/9+2.4
            box(I,x+s*1.65,y+1.58,-i,3.65,.14,.16)
            rod(I,(x,y+1.6,-i),(x,y+.93,-i),.056)
            lantern(x,y,-i,.82)
            lathe(I,x,-i,[(y-.18,.13),(y+.08,.53),(y+.15,.55)])
        for i in [12,15,17]:
            x=s*(7.3 if i==12 else 8)
            lathe(T,x,-i,[(i/9,.67),(i/9+.3,.53),(5.2,.39),(5.45,.56)],8)
    group('Cavern_Ceiling')
    for i in range(18):
        y=lambda t:11.8-min(1,max(0,(t-4)/10))*5.15
        face(R,[(-10,y(i),-i),(10,y(i),-i),(10,y(i+1),-i-1),(-10,y(i+1),-i-1)])
        if i<12:
            for k in range(-6,7,2):
                rock(k+rng.random(),y(i)+.38,-i,1.62,-rng.uniform(.48,1.48),1.54)
                if abs(k)>3: rock(k,y(i),-i,.48,-rng.uniform(1.1,2.6))
    for i in [11,14,17]:
        arch(T,0,i/9,-i,7 if i==11 else 7.75,3.45,6.55-i/9,.42,.48)
    export('citadel_v3_cavern_vestibule',14000)
def compass():
    group('Hearth_Compass')
    lathe(B,0,0,[(0,1.79),(.075,1.8),(.15,1.71)],8,0)
    band(G,0,.153,0,1.68,.056,8)
    band(G,0,.155,0,1.29,.037)
    band(C,0,.155,0,.92,.02)
    star(0,.161,0,1.57)
    for j in range(32):
        a=tau*j/32
        box(G if j%4 else C,1.4*sin(a),.153,1.4*cos(a),.045,.014,.12,a)
    group('Hearth_Lantern')
    lathe(T,0,0,[(.15,.59),(.24,.63),(.33,.5),(.38,.47),(.73,.33),(.8,.47),(.89,.46)],8,pi/8)
    for h,r in [(.31,.54),(.68,.38),(.86,.48)]: lathe(G,0,0,[(h,r),(h+.04,r)],8,pi/8)
    lantern(0,.87,0,1.19)
    moon(0,2.4,0,.246)
    for j in range(8):
        a=j*pi/4
        x,z=.51*sin(a),.51*cos(a)
        lathe(I,x,z,[(.31,.09),(.84,.054),(1,.09)],5)
        lathe(VIOLET,x,z,[(.94,.02),(1.12,.125),(1.36,.015)],5)
        rod(G,(x,1.75,z),(x*.26,2.2,z*.26),.028)
    export('sanctuary_compass_hearth_v3',3500)



def window(x,y,z,w,h,glass=A):
    pts=[(-.5,0),(.5,0),(.5,.66),(.43,.81),(0,1),(-.43,.81),(-.5,.66)]
    def path(delta,d):
        return [(x+u*(w+delta),y+v*(h+delta)-delta/2,z+d) for u,v in pts]
    face(glass,path(0,0))
    join(T,path(0,.04),path(.36,.04))
    join(D,path(0,0),path(0,.04))
    box(I,x,y,z+.07,.071,h,.1)
    box(G,x,y+.64*h,z+.07,w,.09,.09)
    if glass==VIOLET:
        face(C,[(x,y+h*.18,z+.07),(x+w*.32,y+h*.48,z+.07),(x,y+h*.8,z+.07),(x-w*.32,y+h*.48,z+.07)])
    box(T,x,y-.2,z,w+.6,.18,.54)

def stair(x,y,z):
    # Ascend 270 degrees from +X toward -Z, land on +Z. Open quadrant at SE.
    lathe(T,x,z,[(y,.94),(y+.3,.8),(y+7.3,.8),(y+7.5,.94),(y+7.7,.65)])
    for j in range(36):
        a,b=[i*pi/24 for i in (j,j+1)]
        h=y+7*(j+1)/36
        def pt(t,r,v): return (x+r*cos(t),v,z-r*sin(t))
        row=[pt(a,.8,h),pt(a,3.48,h),pt(b,3.48,h),pt(b,.8,h)]
        join(B,[(u,h-.28,w) for u,_,w in row],row)
        face(T,row)
        rod(G,pt(a,.81,h),pt(a,3.48,h),.031,4)
        if j%3==0: rod(I,pt(a,3.4,h),pt(a,3.4,h+1),.064)
        rod(G,pt(a,3.4,h+1),pt(b,3.4,h+1+7/36),.075)
    for i in range(1,12):
        a=i*pi/6
        if 0<a<1.5*pi:
            lathe(B,x+3.8*cos(a),z-3.8*sin(a),[(y,.22),(y+6.7,.22)],6)
    # Upper guard around the shaft except at the landing.
    for j in range(18):
        a,b=[pi*.49+k*1.48*pi/18 for k in (j,j+1)]
        def rail(t,h): return (x+3.62*sin(t),y+h,z+3.62*cos(t))
        rod(G,rail(a,8),rail(b,8),.08)
        rod(I,rail(a,7),rail(a,8),.055)
def slab(y,hole=None):
    if not hole:
        box(FLOOR,0,y-.3,-36,46,.3,36)
        return
    x,z=hole
    def rect(a,b,c,d):
        if a<b and c<d: box(FLOOR,(a+b)/2,y-.3,(c+d)/2,b-a,.3,d-c)
    rect(-23,x-3.5,-54,-18);rect(x+3.5,23,-54,-18)
    rect(x-3.5,x+3.5,-54,z-3.5);rect(x-3.5,x+3.5,z+3.5,-18)
    for j in range(48):
        a,b=j*pi/24,(j+1)*pi/24
        def at(t,r): return (x+sin(t)*r,y,z+cos(t)*r)
        def outer(t): return at(t,3.5/max(abs(sin(t)),abs(cos(t))))
        face(FLOOR,[at(a,3.5),outer(a),outer(b),at(b,3.5)])
def tunnel(s,y,z):
    group('F1_East' if s==1 else 'F2_Postern')
    box(FLOOR,s*33.5,y-.32,z,21,.32,6)
    for sign in (-1,1):
        box(R,s*33.5,y,z+sign*2.8,21,4.85,.6)
        for j in range(7):
            x=s*(24.5+3*j)
            rock(x,y-.4,z+sign*3,1.9,5.6,.76)
            if j%2: lantern(x,y+1.95,z+sign*2.22,.72)
    group('Roof_East' if s==1 else 'Roof_Postern')
    box(R,s*33.5,y+4.5,z,21,.5,6)
    for j in range(6):
        box(T,s*(23.5+j*4),y+4.12,z,.45,.39,5.2)
def books(x,z):
    box(WOOD,x,7,z,4.3,5.84,.5)
    for j in (-1,1): box(G,x+j*2.09,7,z+.25,.09,5.86,.12)
    for k in range(7):
        y=7.07+.81*k
        box(WOOD,x,y,z+.43,4.37,.12,.55)
        for j in range(10):
            m=rng.choice([RED,BLUE,LEAF,G,D])
            u=x-1.99+j*.4
            h=rng.uniform(.46,.69)
            face(m,[(u,y+.12,z+.58),(u+.38,y+.12,z+.58),(u+.38,y+h+.12,z+.58),(u,y+h+.12,z+.58)])
    for s in (-1,1):
        rod(WOOD,(x+s*.46,7,z+2.1),(x+s*.46,12.8,z+.71),.084)
    for i in range(12):
        box(G,x,7.23+.46*i,z+2.04-.11*i,.94,.075,.12)
def chandelier(x,y,z):
    rod(I,(x,y,z),(x,y-1.84,z),.07)
    row=ring(x,y-2,z,1.48)
    for j,p in enumerate(row):
        rod(G,p,row[j-1],.075)
        if j%2==0: rod(I,p,(x,y-.52,z),.045)
        u,v,w=p
        lathe(A,u,w,[(v,.095),(v+.24,.078),(v+.4,.01)],5)
def interior():
    global compact
    compact=True
    for f,y,ht,hole in [(1,0,7,None),(2,7,7,(-16,-27)),(3,14,8.5,(16,-47))]:
        prefix='F%d_'%f
        group(prefix+'Floor')
        slab(y,hole)
        if f==1:
            ramp(-18,-26,2,0,8)
            for s in (-1,1):
                face(B,[(8*s,0,-18),(8*s,2,-18),(8*s,0,-26)])
        group(prefix+'Shell')
        box(B,0,y,-54.3,47.2,ht,.6)
        for s in (-1,1):
            gaps={ (1,1):-31,(2,-1):-40 }
            g=gaps.get((f,s))
            for a,b in ([(-54,g-2.5),(g+2.5,-18)] if g else [(-54,-18)]):
                box(B,s*23.3,y,(a+b)/2,.6,ht,b-a)
            if g: box(B,s*23.3,y+4.5,g,.6,ht-4.5,5)
            for j in range(7):
                z=-21-5*j
                if not g or abs(z-g)>3:
                    rock(22.9*s,y-.3,z,1.08,rng.uniform(2.8,ht),2.7)
        for i in range(-4,5):
            window(i*4.92,y+.86,-53.93,2.2,ht-1.75,VIOLET if f==3 and i%2 else A)
        group(prefix+'Front')
        for s in (-1,1):
            w={1:8,2:9,3:5}[f]
            box(B,s*(23+w)/2,y,-17.7,23-w,ht,.6)
        if f==2:
            for j in range(-3,4):
                x=3*j
                lathe(T,x,-17.95,[(7,.34),(7.4,.25),(12.5,.25),(12.8,.41)])
                if j<3: arch(T,x+1.5,7,-18.2,1.25,4.5,6.38,.22,.4)
            box(T,0,7,-18,18,1,.38)
        if f==3: box(T,0,20,-17.7,10,2.5,.6)
        group(prefix+'Columns')
        for z in [-28,-38,-48]:
            for s in [-1,1]:
                x=8.6*s
                lathe(T,x,z,[(y,.93),(y+.24,.93),(y+.52,.68),(y+ht-1.68,.59),(y+ht-1.4,.84),(y+ht-.3,.84)])
                for a in range(4):
                    lathe(B,x+.61*sin(a*pi/2),z+.61*cos(a*pi/2),[(y+.32,.18),(y+ht-1.55,.18)],5)
                lathe(G,x,z,[(y+ht-1.62,.83),(y+ht-1.51,.83)])
                lantern(x,y+2.3,z+.92,.8)
                if f==1:
                    box(RED,x,y+1.44,z+.85,1.23,4.3,.06)
                    box(G,x,y+1.49,z+.91,1.19,.12,.045)
                    moon(x,y+3.92,z+.94,.42)
        group(prefix+'Vaulting')
        for z in [-28,-38,-48]:
            if f<3 or z!=-38: arch(T,0,y,z-.32,8.26,ht-2.45,ht-.7,.38,.64)
            if f==2: chandelier(0,13.7,z)
        if f<3:
            group(prefix+'Stair')
            stair(-16,y,-27) if f==1 else stair(16,y,-47)
            tunnel(1,0,-31) if f==1 else tunnel(-1,7,-40)
    group('F1_Hall')
    box(RED,0,.005,-38,5.6,.016,24)
    for s in [-1,1]:
        for u in [2.42,2.66]: box(G,s*u,.023,-38,.06,.01,24)
        for z in [-28,-38,-48]:
            lathe(T,s*5,z,[(0,.64),(.2,.66),(.45,.35),(1.25,.24),(1.58,.61)])
            lathe(I,s*5,z,[(1.35,.28),(1.78,.76),(1.91,.78)])
            crystal(s*5,1.82,z,1.05,A)
    lathe(B,0,-51,[(0,3.2),(.21,3.2),(.23,2.86),(.46,2.86)],12)
    lathe(G,0,-51,[(.45,2.87),(.52,2.87)],12)
    lathe(I,0,-51,[(.52,1.12),(1.36,2.34),(1.59,2.39)],12)
    for i in range(15): rock(rng.uniform(-1.4,1.4),1.56,-51+rng.uniform(-.8,.8),.44,rng.uniform(.7,2.8),mat=EMBER if i%3 else A)
    group('F1_Barracks')
    for z in [-37,-44,-51]:
        box(B,-12,0,z,.44,6.7,5.5)
        for s in (-1,1):
            x=-17+3*s
            box(WOOD,x,0,z,2,.57,3.4)
            box(RED,x,.57,z,2,.12,2.96)
            box(T,x,.7,z-1.19,1.66,.24,.64)
    for z in [-40,-46,-51]:
        box(WOOD,20,0,z,4,.86,1.2)
        for i in range(6):
            x=18.5+i*.59
            box(I,x,.86,z,.14,2.62,.13)
            box(G,x,2.65,z,.48,.13,.17)
    group('F2_Stacks')
    for x in [-18,-12,-6,0,6,12,18]: books(x,-53.5)
    for x in [-17,16]: books(x,-36)
    group('F2_Secret')
    box(B,13,7,-24,.5,6.7,12)
    box(B,14.5,7,-30,3,6.7,.5)
    box(B,21,7,-30,4,6.7,.5)
    box(B,17.5,11.5,-30,3,2.2,.5)
    group('F3_Chambers')
    for s in (-1,1):
        box(B,s*12,14,-27,.5,8.2,12)
        box(B,s*15,14,-33,6,8.2,.5)
        box(WOOD,s*18,14,-26,4,1,1.5)
        lantern(s*19,15,-26,.66)
    group('F3_Vault')
    box(B,-11,14,-48,.5,8.2,12)
    for x in [-21,-13]: box(B,x,14,-42,4,8.2,.5)
    for x in [-19,-15]: lathe(G,x,-42,[(14,.22),(14.2,.1),(15.26,.1),(15.46,.18)])
    for i in range(8):
        def point(j): return (-19+.5*j,15.27-.42*sin(pi*j/8),-42)
        rod(RED,point(i),point(i+1),.086)
    group('F3_Dais')
    band(G,0,14.017,-38,4,.12)
    band(C,0,14.018,-38,3.67,.052)
    star(0,14.02,-38,3.58)
    group('F3_Balcony')
    box(T,0,13.6,-11.5,10,.4,13)
    for s in [-1,1]:
        box(B,s*4.8,14,-11.5,.4,1,13)
        box(G,s*4.8,15,-11.5,.46,.09,13)
        for z in [-5.3,-10,-15]: lantern(s*4.8,15.1,z,.81)
    for j in range(-8,9): box(I,j*.56,14,-5.16,.1,1.12,.13)
    box(G,0,15.12,-5.16,9.5,.12,.22)
    group('Roof_Dome')
    box(B,0,22.5,-36,47,.35,37)
    prev=None
    for j in range(9):
        a=j*1.53/8
        row=ring(0,19.7+2.73*sin(a),-38,10*cos(a),16)
        if prev:
            join(BLUE,prev,row)
            for k,p in enumerate(row): rod(G,prev[k],p,.075,4)
        prev=row
    lathe(A,0,-38,[(22.2,.52),(22.43,.64)],12)
    chandelier(0,22.18,-38)
    export('citadel_v3_interior_shell',28000)
if __name__=='__main__':
    (HERE/'status.log').write_text(bpy.app.version_string+'\n')
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        paint()
        facade()
        massif()
        cave()
        compass()
        interior()
        log('DONE')
    except Exception:
        log(traceback.format_exc())
        raise
