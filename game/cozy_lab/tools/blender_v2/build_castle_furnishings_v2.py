"""Oracle's Bastion. Run with the project's headless Blender 4.5 launcher.
Blender coordinates are metres, Z up, -Y toward the viewer. No external textures.
Set A3_RENDER=0 to generate models only, or A3_DRAFT=1 for a small proof."""
import os, math, random, shutil, subprocess, struct
from math import sin, cos, pi, tau, sqrt
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Euler

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB / "assets/models_v2"
SHEET = LAB.parents[1] / "docs/phase6_ab/ab_03_castle_interiors.png"
for folder in [OUT, SHEET.parent]:
    folder.mkdir(parents=True, exist_ok=True)
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
O = V((0,0,0))
def ray(a):
    return V((cos(a),sin(a),0))

# Pigment, roughness, metal, emission. Only used swatches enter an asset's maps.
paint = {
    'iron': ('383444', .39, .78, 0), 'edge': ('88644a', .35, .78, 0),
    'gold': ('e6a64d', .32, .82, 0), 'gilt': ('ffdb79', .26, .74, 0),
    'bronze': ('8a4a25', .41, .74, 0), 'oak': ('613122', .57, .02, 0),
    'burl': ('9c522a', .49, .04, 0), 'ebony': ('311b22', .64, .01, 0),
    'slate': ('343245', .59, .12, 0), 'wax': ('ffe5ab', .55, 0, 0),
    'fire': ('ff7e0c', .26, .02, 6), 'sun': ('ffad21', .24, .16, 1.54),
    'ice': ('27deff', .21, .18, .94), 'violet': ('9720ff', .19, .24, .78),
    'silk': ('ac1534', .65, 0, 0), 'night': ('302473', .61, 0, 0),
    'paper': ('e7bb80', .72, 0, 0), 'scale': ('db9641', .33, .77, 0),
    'ruby': ('b62b3a', .24, .35, 0), 'trim': ('ab5e28', .45, .52, 0),
}
for i, c in enumerate(['912439','235448','353f7d','b85d1c','d0a468','602046']):
    paint['book'+str(i)] = (c,.52,.04,0)

def make_atlas(keys):
    # Layer broad, dry, angled strokes with material-specific details and relief.
    rng = np.random.default_rng(7183)
    dim = math.ceil(sqrt(len(keys)))
    step = 512//dim
    pad = 5
    size = step-2*pad
    yy,xx = np.mgrid[:size,:size]/(size-1)
    arrays = [np.ones((512,512,4),np.float32) for _ in range(4)]
    for m in arrays:
        m[:,:,:3]=0
    arrays[2][:,:,:3]=(.5,.5,1)
    tiles={}
    for k,key in enumerate(keys):
        col, rough, metal, glow = paint[key]
        rgb = np.array(bytes_to_rgb(col))
        x,y = xx,yy
        def wash(nx,ny):
            values=rng.normal(0,1,(ny+1,nx+1))
            u,v=x*nx*.999,y*ny*.999
            i,j=u.astype(int),v.astype(int)
            a,b=u-i,v-j
            return ((1-a)*values[j,i]+a*values[j,i+1])*(1-b)+((1-a)*values[j+1,i]+a*values[j+1,i+1])*b
        broad=wash(5,5)
        strokes=wash(17,41)
        streak=wash(5,65)
        grain = broad*.065+strokes*.032+streak*.042
        h = grain*.48
        rim=np.minimum.reduce([x,1-x,y,1-y])
        if key in ['oak','burl','ebony']:
            grainline=y*18+sin(1.7)*np.sin(x*7+y*10)*.24+broad*.14+np.hypot(x-.38,(y-.58)*3)*.9
            lines=np.sin(tau*grainline)
            grain+=.13*lines-.19*(lines<-.91)+.08*wash(6,90)+.11*np.exp(-rim*28)
            h+=.035*lines
        elif key.startswith('book'):
            seam=np.minimum(x,1-x)
            gilt=(np.abs(y-.5)>.31)&(np.abs(y-.5)<.352) | (abs(abs(y-.5)-.429)<.009)
            lozenge=abs(x-.5)*.44+abs(y-.52)
            gilt |= (abs(lozenge-.115)<.009)|(lozenge<.035)|((abs(y-.74)<.009)&(seam>.19))
            gilt |= (abs(seam-.106)<.014)&(abs(y-.5)<.312)
            grain+=.24*np.sin(pi*x)-.26*(seam<.065)+.058*wash(42,6)
            h+=.16*gilt+.05*np.sin(pi*x)
            rgb=np.where(gilt[:,:,None], (1,.775,.35),rgb)
            metal=np.where(gilt,.76,metal)
        elif key in ['silk','night']:
            weave=(np.cos((x*4+y*7)*tau)+np.cos((x*4-y*7)*tau))
            grain+=.055*weave+.07*(weave>1.31)+.03*np.sin(y*72*pi)
            h+=.02*weave
        elif key=='scale':
            etch=(abs((x*8)%1-.5)<.066)&(abs(y-.5)>.29)
            etch|=abs(abs(x-.5)*1.28+abs(y-.5)-.29)<.035
            grain+=.41*(abs(y-.5)>.429)-.68*etch
            h-=.17*etch
        elif key=='fire':
            rgb=np.stack([x*0+1,.40+.49*np.sin(y*pi),.045+.23*np.sin(y*pi)],axis=2)
        elif key=='sun':
            swirl=np.sin(44*y+4*np.sin(x*13+y*7)+2.3*broad)
            grain+=.17*swirl+.1*wash(8,21)
            rgb=np.stack([x*0+1, .40+.44*y+.19*swirl, .012+.18*y**3+.13*(swirl>.75)],axis=2)
            rgb[rng.random(x.shape)>.994]=(1,.99,.75)
        elif key=='slate':
            grain+=.13*wash(13,10)+.22*(abs(np.sin(14*x+4*y+broad*1.7))<.065)
        elif key in ('gold','gilt','iron','bronze','edge','trim'):
            grain+=.13*streak+.17*np.exp(-rim*20)-.145*(broad<-.84)
            h+=.035*streak
        tone=np.clip(rgb*(1+grain[...,None]),.005,1)
        gy,gx=np.gradient(h)
        cells=[tone, np.stack((x*0+1,np.clip(rough-grain*.25,.12,.88),x*0+metal),axis=-1),
               np.stack((.5-gx,.5-gy,1-gx*gx-gy*gy),axis=-1),tone*(glow/6)**(1/2.2)]
        u,v=k%dim*step,k//dim*step
        for m,cell in zip(arrays,cells):
            m[v:v+step,u:u+step,:3]=np.pad(np.clip(cell,0,1),((pad,pad),(pad,pad),(0,0)),mode='edge')
        tiles[key]=((u+pad+.5)/512,(v+pad+.5)/512,(size-1)/512)
    mat=bpy.data.materials.new('Bastion_Painted')
    mat.use_nodes=True
    mat.use_backface_culling=False
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    link=tree.links.new
    for i,label in enumerate(['Pigment','ORM','Relief','Radiance']):
        img=bpy.data.images.new(label,512,512,alpha=False)
        if i in (1,2):
            img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(arrays[i].ravel())
        img.pack()
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=img
        color=tex.outputs['Color']
        if i==0:
            link(color,bs.inputs['Base Color'])
        elif i==1:
            sep=tree.nodes.new('ShaderNodeSeparateColor')
            link(color,sep.inputs[0])
            link(sep.outputs[1],bs.inputs['Roughness'])
            link(sep.outputs[2],bs.inputs['Metallic'])
        elif i==2:
            nm=tree.nodes.new('ShaderNodeNormalMap')
            link(color,nm.inputs['Color'])
            link(nm.outputs[0],bs.inputs['Normal'])
        elif np.max(arrays[i][:,:,:3])>0:
            link(color,bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value=6
    return mat,tiles

def bytes_to_rgb(code):
    return [c/255 for c in bytes.fromhex(code)]

class Part:
    def __init__(self,name,pivot=O):
        self.name,self.pivot=name,V(pivot)
        self.vertices,self.indices,self.faces=[],{},[]
        parts.append(self)
    def face(self,pts,key,uv=None,smooth=False):
        pts=[V(p)-self.pivot for p in pts]
        ids=[]
        for p in pts:
            t=tuple(round(c,6) for c in p)
            if t not in self.indices:
                self.indices[t]=len(self.vertices)
                self.vertices.append(t)
            ids.append(self.indices[t])
        if len(set(ids))!=len(ids):
            return
        if uv is None:
            uv=[(0,0),(1,0),(1,1),(0,1)] if len(pts)==4 else [(.5+.49*cos(i*tau/len(ids)),.5+.49*sin(i*tau/len(ids))) for i in range(len(ids))]
        self.faces.append((ids,key,uv,smooth))
    def build(self,mat,tiles):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices,[],[f[0] for f in self.faces])
        mesh.materials.append(mat)
        uv=mesh.uv_layers.new()
        for poly,(_,key,coords,smooth) in zip(mesh.polygons,self.faces):
            u,v,d=tiles[key]
            poly.use_smooth=smooth
            for j,(a,b) in zip(poly.loop_indices,coords):
                uv.data[j].uv=(u+d*a,v+d*b)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.location=self.pivot
        return ob
    def box(self,p,sz,key,R=None):
        x,y,z=[ax*s*.5 for ax,s in zip((X,Y,Z),sz)]
        if R is not None:
            x,y,z=R@x,R@y,R@z
        p=V(p)
        for u,v,w in [(x,z,-y),(-x,z,y),(y,z,x),(-y,z,-x),(x,y,z),(x,-y,-z)]:
            self.face([p+w-u-v,p+w+u-v,p+w+u+v,p+w-u+v],key)
    def bar(self,a,b,w,key,d=None):
        a,b=V(a),V(b)
        self.box((a+b)/2,(w,d or w,(b-a).length),key,(b-a).to_track_quat('Z','Y').to_matrix())
    def lathe(self,p,profile,n,key,axis=Z,phase=0,smooth=False,scallop=0):
        p=V(p)
        R=Z.rotation_difference(V(axis).normalized())
        loops=[]
        for j,(r,z) in enumerate(profile):
            loops.append([p+R@(ray(phase+i*tau/n)*r*(1-scallop*(i%2) if j==len(profile)-1 else 1)+Z*z) for i in range(n)])
        for j,(a,b) in enumerate(zip(loops,loops[1:])):
            paintkey=key[j] if isinstance(key,list) else key
            v=j/(len(loops)-1)
            w=(j+1)/(len(loops)-1)
            for i in range(n):
                l=(i+1)%n
                pts=[a[i],a[l],b[l],b[i]]
                uv=[(i/n,v),((i+1)/n,v),((i+1)/n,w),(i/n,w)]
                if profile[j][0]==0:
                    pts.pop(0); uv.pop(0)
                elif profile[j+1][0]==0:
                    pts.pop(); uv.pop()
                self.face(pts,paintkey,uv,smooth)
    def rod(self,a,b,r,key,n=8):
        a,b=V(a),V(b)
        self.lathe(a,[(0,0),(r,0),(r,(b-a).length),(0,(b-a).length)],n,key,b-a)
    def band(self,p,r,w,h,n,key,R=None,trim=None):
        R=R or Matrix.Identity(3)
        loops=[[V(p)+R@(ray(i*tau/n)*(r+dr*w/2)+Z*(dz*h/2)) for dr,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]] for i in range(n)]
        for i,a in enumerate(loops):
            b=loops[(i+1)%n]
            for j in range(4):
                self.face([a[j],b[j],b[(j+1)%4],a[(j+1)%4]],trim if trim and j%2==0 else key)
    def jewel(self,p,r,h,key,axis=Z,n=5):
        self.lathe(p,[(0,-.38*h),(r,0),(r*.7,h*.55),(0,h)],n,key,axis)
    def star(self,p,r,axis,key,points=4,depth=.013,angle=0,ratio=.31):
        R=Z.rotation_difference(V(axis))
        p=V(p)
        for i in range(points*2):
            def pt(k):
                return p+R@ray(angle+k*pi/points)*r*(ratio if k%2 else 1)
            self.face([pt(i),pt(i+1),p+V(axis)*depth],key)
    def ribbon(self,path,width,normal,key):
        path=list(map(V,path))
        edges=[]
        for i,p in enumerate(path):
            delta=path[min(len(path)-1,i+1)]-path[max(0,i-1)]
            side=V(normal).cross(delta).normalized()*width/2
            edges.append((p-side,p+side))
        for a,b in zip(edges,edges[1:]):
            self.face([a[0],b[0],b[1],a[1]],key)


def chandelier():
    m=Part('CrownOfTwelve')
    # A double rim, pierced trefoils, drop finials and four chains of oval links.
    m.band((0,0,-1.24),1.143,.071,.13,24,'iron',trim='edge')
    for z in [-1.306,-1.175]:
        m.band((0,0,z),1.144,.085,.022,24,'gold')
    m.lathe(O,[(0,-1.60),(.115,-1.437),(.087,-1.39),(.192,-1.30),(.146,-1.18),(.065,-1.12),(.035,-.28),(.13,-.204),(.035,-.135),(0,-.125)],9,
            ['gilt','bronze','gold','iron','gold','iron','edge','gold','iron'])
    m.band((0,0,-.084),.068,.032,.045,12,'edge',Matrix.Rotation(pi/2,3,'X'))
    for k in range(4):
        d=ray(k*pi/2+pi/4)
        a=d*.082-Z*.19
        b=d*1.144-Z*1.204
        long=(b-a).normalized()
        m.bar(a,b,.012,'iron')
        for i in range(11):
            side=long.cross(Z).normalized()
            if i%2:
                side=long.cross(side)
            center=a.lerp(b,(i+.5)/11)
            m.ribbon([center+long*.087*cos(j*tau/8)+side*.038*sin(j*tau/8) for j in range(9)],.024,long.cross(side),'edge' if i%2 else 'iron')
    for i in range(12):
        a=i*tau/12
        d=ray(a)
        t=Z.cross(d)
        p=d*1.145-Z*1.16
        if i%2==0:
            m.bar(-Z*1.26,d*1.15-Z*1.26,.051,'iron')
            for sign in [-1,1]:
                scroll=[(.13,.02),(.29,.13),(.54,.15),(.77,.098),(.97,.12),(1.02,.213),(.978,.261),(.889,.254),(.873,.204),(.92,.185)]
                m.ribbon([d*r+Z*(-1.26+sign*z) for r,z in scroll],.035,t,'edge')
        # Curved cusps below each bay.
        def wheel(u,z):
            return ray(a+u*pi/6)*1.145-Z*z
        m.ribbon([wheel(u,z) for u,z in [(0,1.30),(.18,1.314),(.31,1.418),(.43,1.397),(.5,1.49),(.57,1.397),(.69,1.418),(.82,1.314),(1,1.30)]],.034,ray(a+pi/12),'gold')
        m.star(d*1.183-Z*1.24,.069,d,'gilt')
        m.lathe(p,[(.045,-.04),(.09,.017),(.155,.063)],12,['bronze','gold'],phase=a,scallop=.21)
        h=.254+.039*sin(i*5)
        m.lathe(p,[(.066,.018),(.068,h),(.046,h+.013),(0,h-.006)],7,'wax')
        for j in range(2):
            f=ray(a+j*2.47)
            m.jewel(p+f*.063+Z*(h-.023),.016,.046+.036*j,'wax',-Z,3)
        m.lathe(p,[(0,h),(.047,h+.047),(.041,h+.087),(0,h+.20)],6,'fire')

def library():
    m=Part('ArchivistsCase')
    rng=random.Random(230)
    m.box((0,.279,1.79),(2.21,.062,3.4),'ebony')
    for z,w,depth,height,mat in [(0.052,2.40,.437,.104,'oak'),(.127,2.34,.411,.055,'burl'),(.168,2.28,.387,.043,'gold'),
                                 (3.39,2.27,.398,.074,'burl'),(3.46,2.35,.42,.076,'oak'),(3.51,2.4,.44,.033,'gold')]:
        m.box((0,.31-depth/2,z),(w,depth,height),mat)
    for s in [-1,1]:
        m.box((s*1.101,.11,1.8),(.143,.382,3.23),'oak')
        p=V((1.09*s,-.087,0))
        m.lathe(p,[(.102,.12),(.107,.27),(.072,.326),(.084,.382),(.062,.419),(.063,3.01),(.087,3.075),(.079,3.13),(.11,3.19),(.11,3.41)],8,
                ['burl','gold','oak','gold','burl','gold','oak','gold','burl'])
        for off in [-.041,0,.041]:
            m.box(p+V((off,-.056,1.72)),(.012,.017,2.61),'trim')
        m.lathe((s*1.104,-.071,3.52),[(.077,0),(.052,.047),(.066,.086),(0,.23)],7,['bronze','gold','burl'])
    for row in range(6):
        z=.209+.477*row
        m.box((0,.096,z),(2.09,.338,.055),'oak')
        m.box((0,-.078,z), (2.088,.028,.023),'trim')
        left,right=-1.015,1.015
        if row in [1,4]:
            sign=1 if row==1 else -1
            for j in range(5):
                px=sign*(.69+.125*(j%3)+.062*(j//3))
                p=V((px,-.083,z+.09+.108*(j//3)))
                m.lathe(p,[(.057,-.006),(.057,.25)],8,'paper',Y)
                m.lathe(p,[(.057,-.006),(.042,-.011),(.021,0),(0,0)],7,['wax','paper','oak'],Y)
            x=.592*sign
            m.box((x,-.005,z+.162),(.027,.165,.27),'gold')
            m.star((x,-.089,z+.296),.076,-Y,'gilt')
            if sign==1: right=.571
            else: left=-.571
        if row in [2,5]:
            for k in range(4):
                m.box((-.80,rng.uniform(.056,.088),z+.075+k*.088),(.39-.02*k,.268,.081),'book'+str((k+row)%6))
            left=-.573
        widths=[rng.uniform(.063,.166) for _ in range(round((right-left)*8.6))]
        x=left
        for j,width in enumerate(widths):
            w=width*(right-left)/sum(widths)
            cap= .25+.15*(1-abs(x)) if row==5 else .392
            h=rng.uniform(.65,1)*cap
            front=rng.uniform(-.068,-.015)
            m.box((x+w*.5,(front+.204)*.5,z+.028+h/2),(w-.006,.204-front,h),'book'+str(rng.randrange(6)))
            x+=w
    # Pointed arch with inset gilding and quatrefoil tracery.
    for s in [-1,1]:
        arch=[(1.024,2.741),(.997,2.915),(.928,3.051),(.79,3.177),(.532,3.28),(.257,3.351),(0,3.484)]
        for (x,z),(xx,zz) in zip(arch,arch[1:]):
            m.face([(s*x,-.102,z),(s*xx,-.102,zz),(s*xx,-.102,3.495),(s*x,-.102,3.495)],'oak')
            m.bar((s*x,-.108,z),(s*xx,-.108,zz),.061,'burl')
        m.ribbon([(s*x,-.144,z+.009) for x,z in arch],.016,-Y,'gilt')
        for x,z,r in [(.935,3.239,.092),(.718,3.318,.052)]:
            for a in range(4):
                m.ribbon([(s*x+r*(.53*cos(a*pi/2)+.45*cos(j*pi/4)),-.151,z+r*(.53*sin(a*pi/2)+.45*sin(j*pi/4))) for j in range(9)],.014,-Y,'gold')
        m.bar((s*1.06,-.108,3.53),(0,-.108,3.71),.078,'burl')
        m.face([(0,-.094,3.71),(s*1.06,-.094,3.52),(0,-.094,3.52)],'oak')
        for j in range(6):
            m.star((s*(.17+j*.132),-.145,3.558),.038-j*.005,-Y,'gold')
    # Celestial inlay on the recessed tympanum, above the sixth book row.
    for j in range(-3,4):
        m.star((j*.137,.24,3.167-j*j*.008),.091 if j==0 else .046,-Y,'gold',8 if j==0 else 4)
    m.star((0,-.153,3.612),.119,-Y,'gold',8)
    m.jewel((0,-.163,3.612),.049,.031,'violet',-Y,7)
    m.rod((-1.097,-.162,2.596),(1.097,-.162,2.596),.027,'gold')
    for s in (-1,1):
        m.rod((s*1.028,-.107,2.596),(s*1.028,-.218,2.596),.04,'bronze')
        x=.405+.219*s
        foot=V((x,-.276,.04))
        head=V((x,-.165,2.603))
        m.bar(foot,head,.066,'burl')
        m.box((x,-.275,.046),(.078,.070,.092),'bronze')
        for z in [.104,.147,1.26,1.302,2.473,2.514]:
            m.box((x,-.276+.111*z/2.603,z),(.073,.069,.023),'gold')
        hook=[(x,-.162+.053*cos(a*pi/8),2.596+.054*sin(a*pi/8)) for a in range(-1,10)]
        m.ribbon(hook,.024,X,'gold')
        m.bar((x,-.215,2.586),(x,-.169,2.51),.028,'gold')
    for j in range(10):
        z=.192+.239*j
        y=-.276+.111*z/2.603
        m.box((.405,y,z),(.436,.064,.047),'burl')
        m.box((.405,y-.032,z+.016),(.372,.004,.009),'trim')
        for s in (-1,1):
            m.jewel((.405+s*.219,y-.031,z),.016,.008,'gilt',-Y,4)


def sanctum():
    m=Part('EclipticDais')
    m.lathe(O,[(0,0),(1.5,0),(1.5,.098),(1.436,.149),(1.412,.182),(1.24,.182),(1.231,.267),(1.17,.316),(1.147,.34),(0,.34)],32,
            ['slate','slate','bronze','gold','slate','slate','edge','gold','slate'])
    m.band(Z*.342,.959,.025,.009,32,'gold')
    m.band(Z*.342,.729,.018,.009,24,'bronze')
    for i in range(16):
        d=ray(i*tau/16)
        m.star(d*.846+Z*.345,.095,Z,'gilt',4,.005,i*tau/16)
        facet=ray(i*tau/16+pi/32)
        m.star(facet*1.493+Z*.053,.044,facet,'gold',4,.005)
    m.lathe(O,[(.688,.34),(.688,.416),(.58,.506),(.485,.53),(.48,.594),(.336,.73),(.237,1.044),(.342,1.18),(.333,1.26),(.446,1.32),(.613,1.491),(.62,1.546),(.50,1.521),(0,1.42)],16,
            ['bronze','iron','gold','bronze','gold','bronze','edge','gold','bronze','bronze','gilt','gold','iron'])
    for i in range(8):
        d=ray((i+.5)*pi/4)
        for j,(u,v) in enumerate([((.516,.543),(.334,.81)),((.334,.81),(.354,1.176)),((.354,1.176),(.596,1.516))]):
            m.bar(d*u[0]+Z*u[1],d*v[0]+Z*v[1],.064,'gold')
        p=d*.58+Z*1.499
        m.jewel(p,.109,.28,'gold',(Z+d*.207).normalized(),5)
        m.jewel(p+d*.099,.062,.046,'ice',d,4)
    # Clear the outer ring's entire swept radius, including crown jewels.
    m.vertices=[(x,y,z if z<=.34 else .34+(z-.34)*.594) for x,y,z in m.vertices]
    m.indices={v:i for i,v in enumerate(m.vertices)}
    for i in range(4):
        p=ray((i+.5)*pi/2)*1.24
        m.lathe(p,[(.247,.176),(.227,.296),(.162,.339),(.125,.624),(.204,.706),(.187,.764),(0,.764)],10,
                ['slate','gold','slate','bronze','gold','iron'])
        m.lathe(p,[(.068,.748),(.095,.96),(0,1.187)],6,'ice')
        for j in range(4):
            d=ray(j*pi/2)
            m.jewel(p+d*.123+Z*.793,.054,.174,'gilt',(d*.36+Z).normalized(),4)
    c=Z*2.42
    core=Part('OrbCore',c)
    core.lathe(c,[(0 if j==14 else .56*sin(pi*j/14),-.56*cos(pi*j/14)) for j in range(15)],28,'sun',smooth=True)
    for i,(r,rx,ry,rz) in enumerate([(.709,27,25,-26),(.899,67,-51,-33),(1.1,84,3,11)]):
        ring=Part('AstrolabeRing'+str(i+1),c)
        R=Euler(tuple(math.radians(a) for a in [rx,ry,rz])).to_matrix()
        ring.band(c,r,.055,.091,36,'scale',R,'gilt')
        for j in range(12):
            a=j*tau/12
            d=R@ray(a)
            q=c+d*r
            if j%3==0:
                ring.jewel(q,.079,.085,'gold',d,6)
                ring.jewel(q+d*.063,.045,.058,'ice',d,5)
            else:
                ring.star(q+d*.028,.045,d,'gilt')
            # Engraved markers on both flat faces of the astrolabe.
            for s in [-1,1]:
                v=R@Z*s*.0459
                t=R@ray(a+pi/2)*.053
                ring.face([q+v-t,q+v+d*.024,q+v+t,q+v-d*.024],'iron')
        if i==2:
            scale=(3.60-c.z)/max(v[2] for v in ring.vertices)
            ring.vertices=[tuple(V(v)*scale) for v in ring.vertices]

def banner():
    m=Part('VigilStandard')
    m.rod((-.456,0,0),(.456,0,0),.027,'iron',10)
    for s in [-1,1]:
        m.lathe((s*.422,0,0),[(.047,0),(.047,.032),(.022,.048),(.063,.068),(0,.128)],6,['gold','bronze','iron','gold'],X*s)
    # Cloth and its stitched borders all lie on the same pleated surface.
    def cloth(x,d,raise_by=0):
        return V((x,-.026-.035*cos(x*pi*10+.29*d)-.015*cos(x*pi*16-.9*d)-.01*d-raise_by,-d))
    def hem(x):
        return 2.222+abs(x)*1.059524
    def panel(x0,x1,n,upper,lower,offset,key,steps=1):
        def point(i,j):
            x=x0+(x1-x0)*i/n
            return cloth(x,upper(x)+(lower(x)-upper(x))*j/steps,offset)
        for i in range(n):
            for j in range(steps):
                m.face([point(i,j+1),point(i+1,j+1),point(i+1,j),point(i,j)],key,
                       [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)])
    panel(-.42,.42,24,lambda x:.115,hem,0,'silk',7)
    panel(-.315,.315,18,lambda x:.116,lambda x:2.155-abs(x)*1.04,.014,'night',5)
    panel(-.315,.315,18,lambda x:2.136-abs(x)*1.04,lambda x:2.166-abs(x)*1.04,.023,'gold')
    panel(-.42,.42,24,lambda x:hem(x)-.076,lambda x:hem(x)-.04,.011,'gold')
    panel(-.42,.42,24,lambda x:hem(x)-.023,hem,.009,'gilt')
    for s in [-1,1]:
        for a,b in [(.30,.313),(.371,.392)]:
            panel(s*a,s*b,1,lambda x:.117,lambda x:hem(x)-.043 if a>.35 else 1.847,.024,'gold',7)
        for j in range(8):
            x=.346*s
            m.star(cloth(x,.31+j*.266,.031),.028,-Y,'gilt')
    for i in range(25):
        x=(i-12)*.035
        p=cloth(x,hem(x))
        m.face([p-X*.012,p-Z*.07,p+X*.012],'gold')
    for j in range(-2,3):
        x=.174*j
        m.ribbon([(x,0,.024), (x,-.039,.015),cloth(x,.17,.016)],.079,Y+Z,'silk')
        m.star(cloth(x,.146,.033),.032,-Y,'gilt')
    # Raised orbital device and pendant compass.
    for r,aspect,tilt,w in [(.259,1,0,.026),(.217,1,0,.01),(.285,.34,.71,.017),(.283,.34,-.71,.017)]:
        path=[]
        for j in range(33):
            a=j*tau/32
            x,y=r*cos(a),r*aspect*sin(a)
            path.append(cloth(x*cos(tilt)-y*sin(tilt),1.07+x*sin(tilt)+y*cos(tilt),.061))
        m.ribbon(path,w,-Y,'gold')
    for s in (-1,1):
        for j in range(2):
            d=1.07+s*(.425+j*.209)
            m.star(cloth(0,d,.07),.112-j*.049,-Y,'gilt',4,.02)
        m.ribbon([cloth(0,1.07+s*v,.06) for v in [.18,.34,.58]],.014,-Y,'gold')
        for j in range(3):
            m.star(cloth(s*.181,.32+j*.16,.05),.044-j*.007,-Y,'gold')
            m.star(cloth(s*.181,1.56+j*.124,.05),.042-j*.007,-Y,'gold')
    m.star(cloth(0,1.07,.095),.188,-Y,'gilt',8,.032)
    m.jewel(cloth(0,1.07,.125),.067,.033,'violet',-Y,8)

def vault():
    m=Part('ReliquaryHull')
    m.box((0,0,.081),(1.12,.688,.098),'oak')
    for z,w,d,h,mat in [(.037,1.15,.72,.074,'bronze'),(.093,1.134,.71,.038,'gold'),(.119,1.10,.68,.022,'iron')]:
        m.box((0,0,z),(w,d,h),mat)
    for s in [-1,1]:
        for j in range(3):
            z=.188+j*.112
            m.box((0,s*.306,z),(1.057,.052,.107),'oak')
            m.box((s*.509,0,z),(.064,.586,.107),'burl')
        m.box((0,s*.31,.478),(1.12,.079,.042),'gold')
        m.box((s*.525,0,.478),(.072,.561,.042),'gold')
        m.box((s*.539,0,.278),(.027,.6,.043),'bronze')
        m.jewel((s*.555,0,.281),.089,.020,'gold',s*X,8)
        m.band((s*.555,0,.228),.082,.018,.022,12,'gold',Matrix.Rotation(pi/2,3,'Y'))
        for side in [-1,1]:
            x=side*.448
            m.box((x,s*.332,.288),(.109,.035,.35),'iron')
            for off in [-.047,.047]:
                m.box((x+off,s*.351,.284),(.015,.012,.369),'gold')
            m.star((x,s*.351,.279),.095,Y*s,'gold',4,.009)
            m.jewel((x,s*.353,.279),.046,.007,'violet',Y*s,6)
            m.box((side*.536,s*.289,.279),(.057,.115,.355),'bronze')
            m.box((side*.545,s*.235,.279),(.044,.024,.355),'gold')
            for up in [-1,1]:
                path=[(.405,.152),(.32,.152),(.264,.118),(.25,.072),(.276,.046),(.314,.056),(.316,.089),(.289,.094)]
                m.ribbon([(side*x,s*.337,.288+up*z) for x,z in path],.018,s*Y,'gold')
            m.star((side*.191,s*.337,.288),.088,Y*s,'gold')
    m.box((0,0,.35),(.964,.555,.04),'sun')
    for j in range(15):
        x,y=(j%5-2)*.173,(j//5-1)*.139
        m.jewel((x,y,.376),.096,.078+.038*sin(j*4),'fire' if j%3 else 'sun',Z,5)
    # True hinge axis runs along X, under the back of the lid skirt.
    hinge=V((0,.34,.50))
    lid=Part('ChestLid',hinge)
    for s in [-1,1]:
        lid.rod((s*.21,.34,.5),(s*.41,.34,.5),.02,'bronze')
    def arc(a,r=.319):
        return V((0,-r*cos(a),.502+r*sin(a)))
    for j in range(10):
        a=(j+.5)*pi/10
        lid.box(arc(a,.303),(1.068,.037,.097),'burl' if j%3==2 else 'oak',Matrix.Rotation(-a,3,'X'))
    for s in [-1,1]:
        path=[arc(j*pi/10,.32)+X*.533*s for j in range(11)]
        lid.face(path if s==1 else path[::-1],'oak',[(.5+.47*cos(j*pi/10),.07+.9*sin(j*pi/10)) for j in range(11)])
        lid.star((.535*s,0,.637),.12,X*s,'gold',8,.014)
        lid.jewel((.549*s,0,.637),.044,.019,'violet',s*X,6)
        lid.box((0,s*.318,.527),(1.134,.071,.053),'iron')
        lid.box((0,s*.345,.558),(1.142,.023,.021),'gold')
        lid.box((s*.538,0,.534),(.057,.66,.068),'gold')
    lid.box((0,0,.833),(.123,.104,.034),'gold')
    for x in [-.448,0,.448]:
        for j in range(10):
            a=(j+.5)*pi/10
            R=Matrix.Rotation(-a,3,'X')
            lid.box(arc(a,.3257)+X*x,(.111,.019,.105),'scale',R)
            for offset in [-.052,.052]:
                lid.face([arc(t*pi/10,.343)+X*(x+offset+dx) for t,dx in
                          [(j,-.009),(j,.009),(j+1,.009),(j+1,-.009)]],'gilt')
            if j%2==0:
                lid.jewel(arc(a,.3377)+X*x,.018,.01,'gold',V((0,-cos(a),sin(a))),4)
    m.star((0,-.337,.338),.158,-Y,'gold',8,.016)
    m.jewel((0,-.35,.338),.082,.01,'iron',-Y,8)
    m.jewel((0,-.357,.338),.031,.003,'gilt',-Y,6)
    m.face([(-.02,-.36,.268),(.02,-.36,.268),(.009,-.36,.33),(-.009,-.36,.33)],'gilt')
    lid.star((0,-.352,.548),.108,-Y,'gold',4,.008)
    lid.jewel((0,-.354,.548),.05,.006,'violet',-Y,6)


MODELS={'chandelier':chandelier,'bookshelf':library,'scrying_orb':sanctum,'banner':banner,'reliquary_chest':vault}
parts=[]
def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.clear()
    MODELS[name]()
    mat,tiles=make_atlas(sorted({key for part in parts for _,key,_,_ in part.faces}))
    objects=[part.build(mat,tiles) for part in parts]
    path=OUT/f'castle_{name}_v2.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
        export_lights=False,export_cameras=False,export_animations=False,export_tangents=True,
        export_image_format='AUTO',export_materials='EXPORT')
    print(name,sum(len(o.data.loop_triangles) for o in objects),path.stat().st_size)
    return objects


# Orthographic studio. The render-only rig is built after export, reset between models.
# Dimensions, view from subject, and fraction of frame filled.
SHOTS={
    'chandelier':(706,465,(.33,-1,.32),.92),
    'bookshelf':(701,1012,(-.39,-1,.225),.93),
    'scrying_orb':(816,1012,(.41,-1,.335),.92),
    'banner':(365,1012,(.235,-1,.035),.928),
    'reliquary_chest':(523,465,(.61,-1,.43),.945),
}
def render(name,objects,opened=False):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    draft=os.environ.get('A3_DRAFT')=='1'
    scene.cycles.samples=4 if draft else 10
    scene.cycles.max_bounces=4
    scene.cycles.use_denoising=True
    scene.cycles.sample_clamp_indirect=4
    scene.render.threads_mode='FIXED'
    scene.render.threads=min(10,os.cpu_count() or 4)
    scene.render.film_transparent=True
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.world=bpy.data.worlds.new('Midnight')
    scene.world.color=(.16,.18,.28)
    w,h,eye,fill=SHOTS[name]
    if opened:
        objects[1].rotation_euler.x=-math.radians(68)
        eye=(-.29,-1,.61)
        w=h=325
    scene.render.resolution_x=w*(1 if draft else 2)
    scene.render.resolution_y=h*(1 if draft else 2)
    scene.render.resolution_percentage=100 if draft else 71
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA'
    scene.render.filepath=str(SHEET)
    scene.render.use_file_extension=True
    bpy.context.view_layer.update()
    coords=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    direction=V(eye).normalized()
    rot=(-direction).to_track_quat('-Z','Y')
    local=np.array([rot.inverted()@p for p in coords])
    target=rot@V((local.min(0)+local.max(0))*.5)
    dx,dy,dz=np.ptp(local,axis=0)
    width=max(dx/w,dy/h)*max(w,h)/fill
    bpy.ops.object.camera_add(location=target+direction*10,rotation=rot.to_euler())
    scene.camera=bpy.context.object
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=width
    def light(pos,power,color,size):
        pos=V(pos)*width+target
        bpy.ops.object.light_add(type='AREA',location=pos,rotation=(target-pos).to_track_quat('-Z','Y').to_euler())
        l=bpy.context.object.data
        l.energy=power*.135*width**2
        l.color=color
        l.shape='DISK'
        l.size=size*width
    light((-.69,-.72,.93),63,(1,.58,.28),.62)
    light((.64,.47,.63),97,(.18,.8,1),.55)
    light((.45,-.96,.18),19,(.87,.79,1),.75)
    light((-.64,.25,.13),40,(1,.28,.075),.35)
    bpy.ops.render.render(write_still=True)
    return SHEET.read_bytes()

def main():
    with open(__file__+'.blender.log','a') as log:
        print('A3',bpy.app.version_string,file=log)
    frames=[]
    for name in MODELS:
        objects=build(name)
        with open(__file__+'.blender.log','a') as log:
            print(name,sum(len(o.data.loop_triangles) for o in objects),file=log)
        if os.environ.get('A3_RENDER')!='0':
            frames.append(render(name,objects))
            if name=='reliquary_chest':
                frames.append(render(name,objects,True))
    if frames:
        python=os.environ.get('A3_PYTHON') or shutil.which('python')
        stream=b''.join(struct.pack('<I',len(frame))+frame for frame in frames)
        subprocess.run([python,'-B',str(HERE/'stitch_ab_03.py')],input=stream,check=True)

if __name__=='__main__':
    try:
        main()
    except Exception:
        import traceback
        with open(__file__+'.blender.log','a') as f:
            traceback.print_exc(file=f)
        raise

