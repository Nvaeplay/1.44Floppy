"""Root-Goblin, Blender 4.5 LTS. Run via game/diorama/tools/run_blender.ps1.
Sculpt in mm, looking along -Y. Each carved piece has longitudinal UVs on
a common trim sheet. Animation targets are specified in armature space.
"""
from pathlib import Path
import json, struct, zlib, random
from math import sin, cos, pi, radians, tau
import bpy, bmesh
import numpy as np
from mathutils import Vector as V, Matrix as M, Euler

OUT = Path(__file__).resolve().parent
ASSETS = OUT.parents[1] / 'assets'
GLB = ASSETS / 'models/root_goblin.glb'
REPORT = OUT / 'root_goblin_report.txt'
scene = bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 24
rng = random.Random(44)
REPORT.write_text('Root-Goblin | Blender '+bpy.app.version_string+'\n', encoding='utf8')


def log(*parts):
    with REPORT.open('a', encoding='utf8') as report:
        print(*parts, file=report)


def rot(x=0,y=0,z=0):
    return Euler(tuple(map(radians,(x,y,z)))).to_matrix()


def rgb(code):
    return np.array(list(bytes.fromhex(code)))/255.


# Dark cut, local colour, exposed ridge. Rows run from bottom to top.
inks = [
    ('301927','855248','daa270'), ('371e2a','a66c50','f1bc82'),
    ('170f20','482737','986049'), ('0a0712','1c101f','381c2a'),
    ('1b1731','663267','c46abd'), ('292238','763b79','d372b5'),
    ('20202a','526439','b3b954'), ('322636','79843d','d4c75f'),
    ('291627','714131','bf7546'), ('51242a','c88839','ffe291'),
    ('2d173c','9340dc','ff9bff'), ('cc510a','ffc828','fff6ab'),
    ('231528','583052','aa557b'), ('190f21','3c2127','834b37'),
    ('146893','42ddff','baffff'), ('70311a','e6af69','ffe5ae')]
BARK, SAP, SHADE, VOID, PLUM, VIOLET, MOSS, LIME, HIDE, GOLD, GEM, EYE, CLOTH, BELT, ICE, THREAD = range(16)


def png(path,a):
    pix = (np.clip(a[::-1],0,1)*255+.5).astype('uint8')
    rows = np.concatenate((pix[:1],pix[1:]-pix[:-1]))
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',512,512,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(b''.join(b'\2'+r.tobytes() for r in rows),9))+chunk(b'IEND',b''))


def paint():
    """Bowed strokes, cut grain, knots, veins, rubbed hide and hammered gold."""
    maps = {k:np.zeros((512,512,3)) for k in ('albedo','orm','normal','emissive')}
    v,u = (np.indices((128,128))-6)/115
    rand = np.random.default_rng(41)
    def bell(d,w):
        return np.exp(-(d/w)**2)
    def flecks(s,t,n):
        grid = rand.random((n+2,n+2))-.5
        return grid[(s*n).astype(int)%n,(t*n).astype(int)%n]
    for i,swatches in enumerate(inks):
        low,mid,high = map(rgb,swatches)
        x = u+.016*np.sin(8*v+u*14)+.008*np.cos(14*v-21*u)
        grain = .055*flecks(x,v*.37,24)+.04*flecks(x,v*.33,55)+.018*flecks(x,v,112)
        q = .48+.12*np.sin(x*22+2*v)+grain
        rough,metal,light = .77,0,mid*0
        if i<=SHADE:
            # Flow around two knots, with a hairline on the lit edge of each cut.
            q = .49+.13*v+grain
            for a,b in ((.32,.39),(.77,.74)):
                r = np.hypot(x-a,(v-b)*.45)
                x = x+.057*np.sign(x-a)*bell(r,.074)
                q += .23*bell(r-.034,.007)-.37*bell(r-.023,.011)
            for j in range(10):
                d=x-(j+.15)/10-.021*np.sin(v*5+j)-.006*np.abs(np.sin(24*v+j))
                w=.003+.015*(.5+.5*np.sin(6*v+j*5))**2
                q += .15*bell(d-.026,.03)+.23*bell(d-w-.006,.006)-.44*bell(d,w)-.15*bell(d+.014,.032)
            q += .05*np.cos(211*x+v*6)+.085*np.sin(114*x+v*8)
        elif i in (PLUM,VIOLET,MOSS,LIME):
            d=np.abs(u-.5)
            t=(v-d*.68+.06*np.cos(12*d)) * 4.7
            q=.38+.26*v+.065*np.sin(t*6.28)+grain-.15*d+.085*(u>.5)
            q+=.31*bell(d,.022)+.18*bell(t-np.round(t),.06)+.27*bell(d-.49,.028)
        elif i in (HIDE,BELT,CLOTH):
            q+=.13*np.sin(43*x)+.06*np.sin(81*x) if i==CLOTH else .1*flecks(x,v,45)
            q+=.26*bell(v-.97,.022)+.18*bell(v-.025,.017)-.17*bell(v-.09,.027)
        elif i in (GOLD,THREAD):
            q+=.33*np.cos(12*v+3*x)+.14*np.sin(33*x-7*v)
            rough,metal = ((.34,.78) if i==GOLD else (.65,0))
        elif i in (GEM,ICE,EYE):
            q=.24+.2*v if i==EYE else .28+.5*v+.25*np.cos(25*u+v*2)
            q=np.broadcast_to(q,u.shape)
            light=mid*(.47+.53*bell(v-.52,.31))[...,None] if i==EYE else mid*(.25+.65*q[...,None])
            rough=.28
        else:
            q=q*.57
            rough=.97
        zone=np.s_[i//4*128:i//4*128+128,i%4*128:i%4*128+128]
        h=np.clip(q,0,1)[...,None]*2
        maps['albedo'][zone]=low+(mid-low)*np.minimum(h,1)+(high-mid)*np.maximum(h-1,0)
        maps['emissive'][zone]=light
        maps['orm'][zone]=np.stack((.75+.35*q,rough+.13*(.5-q),q*0+metal),-1)
        dy,dx=np.gradient(q)
        n=np.stack((-dx,-dy,np.ones_like(dx)*.62),-1)
        maps['normal'][zone]=.5+.5*n/np.linalg.norm(n,axis=-1,keepdims=True)
    files={}
    for name,data in maps.items():
        path=ASSETS/'textures'/('goblin_'+name+'.png')
        png(path,data)
        files[name]=str(path)
        log(path.name,'512 x 512 RGB',path.stat().st_size,'bytes')
    return files


def material(name,files,strength):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.use_backface_culling=True
    tree=mat.node_tree
    shader=tree.nodes['Principled BSDF']
    link=tree.links.new
    def tex(k):
        t=tree.nodes.new('ShaderNodeTexImage')
        t.image=bpy.data.images.load(files[k],check_existing=True)
        t.image.colorspace_settings.name='Non-Color' if k in ('orm','normal') else 'sRGB'
        t.interpolation='Linear'
        return t.outputs[0]
    link(tex('albedo'),shader.inputs['Base Color'])
    split=tree.nodes.new('ShaderNodeSeparateColor')
    link(tex('orm'),split.inputs[0])
    link(split.outputs[1],shader.inputs['Roughness'])
    link(split.outputs[2],shader.inputs['Metallic'])
    g=bpy.data.node_groups.get('glTF Material Output')
    if not g:
        g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    out=tree.nodes.new('ShaderNodeGroup')
    out.node_tree=g
    link(split.outputs[0],out.inputs[0])
    n=tree.nodes.new('ShaderNodeNormalMap')
    n.uv_map='UVMap'
    link(tex('normal'),n.inputs['Color'])
    link(n.outputs[0],shader.inputs['Normal'])
    if strength:
        link(tex('emissive'),shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=strength
    return mat


class Mesh:
    def __init__(self,name):
        self.name=name
        self.verts,self.faces,self.uv,self.weights=[],[],[],[]

    def loft(self,rings,ink,bone,offset=0,span=1,caps=True):
        """Sweep a closed cross section along a bent stem. Duplicate seam UVs only."""
        n,m=len(rings[0]),len(rings)
        start=len(self.verts)
        def face(indices,coords,colour):
            self.faces.append([start+j for j in indices])
            self.uv.extend([((128*(colour%4)+6+115*u)/512,(128*(colour//4)+6+115*v)/512) for u,v in coords])
        for k,row in enumerate(rings):
            self.verts.extend([V(p) for p in row])
            w=bone[k] if isinstance(bone,list) else bone
            self.weights.extend([w if isinstance(w,dict) else {w:1.}]*n)
            if not k:
                continue
            for j in range(n):
                a=(k-1)*n+j
                b=(k-1)*n+(j+1)%n
                u=offset+span*j/n
                v=(k-1)/(m-1)
                t=u+span/n
                if span==0: # mirror each side of the central leaf vein
                    u,t=(0,.5,1,.5,0)[j:j+2]
                r=k/(m-1)
                face([a,b,b+n,a+n],[(u,v),(t,v),(t,r),(u,r)],ink(k,j) if callable(ink) else ink)
        if caps:
            for k in (0,m-1):
                face([k*n+j for j in range(n)],[(.5+.4*cos(tau*j/n),.5+.4*sin(tau*j/n)) for j in range(n)],ink(k,0) if callable(ink) else ink)

    def finish(self,rig,mat):
        data=bpy.data.meshes.new(self.name)
        data.from_pydata([p*.001 for p in self.verts],[],self.faces)
        uv=data.uv_layers.new(name='UVMap')
        for l,t in zip(uv.data,self.uv):
            l.uv=t
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        scene.collection.objects.link(ob)
        data.materials.append(mat)
        for i,w in enumerate(self.weights):
            for title,value in w.items():
                group=ob.vertex_groups.get(title) or ob.vertex_groups.new(name=title)
                group.add([i],value,'REPLACE')
        ob.parent=rig
        ob.modifiers.new('Skin','ARMATURE').object=rig
        log(self.name,len(data.polygons),'triangles,',len(data.vertices),'vertices before UV/normal splits')
        return ob


body,glow,relic=map(Mesh,('GoblinBody','GoblinGlow','GoblinRelic'))


def sweep(ink,bone,points,widths,n=7,axis=(1,0,0),flat=1,grain=0,mesh=body,span=1):
    path=list(map(V,points))
    rows=[]
    a=V(axis)
    for k,(p,w) in enumerate(zip(path,widths)):
        d=(path[min(len(path)-1,k+1)]-path[max(k-1,0)]).normalized()
        if abs(d.dot(a))>.98:
            a=d.orthogonal()
        b=d.cross(a).normalized()
        a=b.cross(d).normalized()
        rows.append([p+(a*cos(tau*j/n)+b*flat*sin(tau*j/n))*w*(1+grain*rng.uniform(-1,1)) for j in range(n)])
    mesh.loft(rows,ink,bone,offset=rng.random()*(1-span),span=span)


def oval(ink,bone,c,r,n=8,m=5,R=None,mesh=body):
    R=R or M.Identity(3)
    rows=[]
    for k in range(m):
        t=1.45*(2*k/(m-1)-1)
        rows.append([V(c)+R@V((r[0]*cos(t)*cos(tau*j/n),r[1]*cos(t)*sin(tau*j/n),r[2]*sin(t))) for j in range(n)])
    mesh.loft(rows,ink,bone)


def twig(ink,bone,points,widths,n=5,mesh=body):
    sweep(ink,bone,points,widths,n,axis=(0,1,0),grain=.09,mesh=mesh,span=.46)


def blend(a,b,t):
    return {a:1-t,b:t}


def hood():
    h='Head'
    # Peaked hollow cowl. Loft the fluted outer shell back from a heart-shaped
    # opening, folding the lip inwards to form an actual shadow well.
    rim=[]
    for j in range(20):
        a=tau*j/20
        x=178*sin(a)*(1-.13*cos(a))
        z=654+136*cos(a)-38*abs(sin(2*a))+13*cos(3*a)
        y=-258-57*cos(a)+20*abs(sin(a))
        rim.append(V((x,y,z)))
    rings=[]
    for y,z,w,t in [(-178,650,.54,.57),(-232,653,.83,.80),(-275,654,.95,.93),(-266,654,1.04,1.04),
                    (-187,684,1.06,1.12),(-105,714,.98,1.04),(-27,737,.8,.84),(18,759,.44,.54),(26,770,.12,.13)]:
        row=[]
        for j,p in enumerate(rim):
            f=(1+.041*(-1)**j) if len(rings)>3 else 1
            row.append((p.x*w*f,y+(p.y+266)*max(0,1-abs(y+266)/150),z+t*f*(p.z-654)))
        rings.append(row)
    body.loft(rings,lambda k,j: VOID if k<3 else SAP if k==3 else BARK,h)
    oval(VOID,h,(0,-214,659),(139,66,119),14,7)
    for s in (-1,1):
        # Split, ridged bark lintel, then the smaller peel on each temple.
        twig(SAP,h,[(p.x*s,p.y-11,p.z+3) for p in rim[:7]],[12,22,21,18,21,16,3],7)
        twig(BARK,h,[(s*x,y,z) for x,y,z in [(5,-296,821),(64,-240,809),(118,-184,799),(141,-124,779),(151,-69,729)]],[3,16,20,15,2])
        twig(SHADE,h,[(s*119,-228,656),(s*120,-240,592),(s*98,-253,547),(s*74,-266,493)],[17,21,16,1])
        # Sharply folded concave ear with a russet inner plane.
        ear=[(152,-115,711),(174,-152,694),(224,-134,705),(277,-100,754),
             (336,-62,827),(260,-99,800),(192,-126,794),(148,-148,767)]
        centre=V((210,-110,748))
        ring=[V(p) for p in ear]
        rows=[[V((p.x*s,p.y,p.z)) for p in [centre+(e-centre)*f+V((0,y,0)) for e in ring]]
              for f,y in ((.13,21),(1,8),(1,-9),(.73,-15),(.24,-1))]
        body.loft(rows,lambda k,j: SHADE if k>=4 else SAP if k==3 else BARK,h)
        twig(SHADE,h,[(s*177,-148,726),(s*195,-164,733),(s*226,-145,757),(s*265,-115,775)],[7,15,8,1])
        twig(BARK,h,[(s*x,y,z) for x,y,z in [(162,-226,667),(182,-181,689),(190,-131,668),(154,-60,658),(104,-12,686)]],[3,15,21,17,1],6)
        twig(SAP,h,[(s*x,y,z) for x,y,z in [(145,-239,709),(169,-192,724),(171,-153,718)]],[1,12,2])
        # Cheeks, scowl, recessed luminous almond eyes.
        twig(SHADE,h,[(s*15,-277,628),(s*64,-276,611),(s*110,-259,635),(s*127,-247,666)],[9,15,16,2])
        oval(VOID,h,(s*56,-271,676),(47,19,39),9,5,rot(0,-s*16,s*11))
        oval(EYE,h,(s*56,-286,674),(24,11,21),9,5,rot(0,-s*24,s*12),glow)
        twig(SHADE,h,[(s*5,-283,694),(s*37,-296,688),(s*77,-286,704),(s*115,-260,718)],[6,15,18,4],6)
    sweep(SHADE,h,[(0,-269,702),(-3,-293,667),(0,-317,645),(8,-338,612),(5,-344,578)],[14,30,32,19,2],8,grain=.1)
    twig(BARK,h,[(-4,-315,677),(-3,-339,645),(4,-356,612),(5,-345,580)],[1,8,6,1])
    # Split sapling peak curling over the back.
    sweep(BARK,h,[(0,-190,773),(-13,-132,816),(-36,-47,879),(-59,38,889),(-78,108,871),(-90,155,831)],
          [101,100,71,48,25,2],10,flat=.78,grain=.12)
    twig(SAP,h,[(-75,-159,837),(-94,-66,887),(-102,23,915),(-103,100,886),(-90,153,832)],[4,19,16,11,2])
    # Shingles flowing down the back of the hood over the crown seam.
    for s in (-1,1):
        twig(BARK,h,[(s*33,-4,854),(s*44,25,806),(s*31,44,757),(s*55,18,706),(s*82,-6,668)],
             [1,21,35,24,1],7)
        twig(SAP,h,[(s*82,-16,822),(s*71,22,769),(s*100,6,720),(s*124,-39,689)],[1,16,13,2],5)
    tip='HoodTip'
    sweep(BARK,[h,blend(h,tip,.65)]+[tip]*8,
          [(29,-216,753),(38,-195,843),(30,-153,917),(13,-89,968),(-6,0,1000),(-31,92,1012),
           (-65,169,991),(-96,219,947),(-114,228,908),(-117,214,891)],
          [67,54,44,34,29,24,20,15,9,2],9,grain=.14)
    twig(SAP,tip,[(9,-240,828),(-5,-184,918),(-11,-112,968),(-30,-12,1015),(-65,150,1004)],[3,12,14,11,1])
    twig(BARK,tip,[(18,-119,933),(12,-68,953),(-4,26,960),(-19,65,951)],[21,17,9,1])
    twig(SAP,tip,[(-117,219,898),(-118,207,896),(-116,198,908)],[6,5,1])



def leaf(ink,bone,base,end,width,up,rag=True):
    a,b=V(base),V(end)
    d=b-a
    side=d.cross(V(up)).normalized()
    normal=side.cross(d.normalized())
    rows=[]
    for k,(f,w) in enumerate(((0,.19),(.31,.89),(.55,1),(.70,.55),(1,.018))):
        c=a+d*f+normal*(sin(pi*f)*d.length*.115)+side*(sin(pi*f)*width*.26)
        hook=d*.135 if k==2 and rag else V()
        rows.append([c-side*w*width+hook,c+normal*w*width*.32,c+side*w*width+hook*.5,c-normal*width*.10*w])
    body.loft(rows,ink,bone,span=0)


def mantle():
    # Cascade of serrated leaves, longer at the back. Alternate the seams.
    for layer,(count,radius,z) in enumerate(((11,339,405),(10,308,487),(9,263,534),(8,209,562))):
        for j in range(count):
            a=(j/(count-1)-.5)*(4.42+.19*layer)+rng.uniform(-.066,.066)
            x,y=sin(a),cos(a)
            r=radius+rng.uniform(-17,14)+55*y
            back=y>.06
            ink=rng.choice((PLUM,VIOLET,PLUM) if not layer else (MOSS,LIME,MOSS))
            w=rng.uniform(46,66) if layer<3 else rng.uniform(35,48)
            start=(x*61,y*59-34,583+layer*26)
            end=(x*r,r*y-17,z+rng.uniform(-36,25)-36*y)
            bone='Spine'
            if back:
                bone=['Spine',blend('Spine','MantleTail',.44)]+['MantleTail']*3
            leaf(ink,bone,start,end,w,(x*.6,y*.6,1))
    for s in (-1,1):
        leaf(MOSS,'Spine',(s*76,-95,634),(s*174,-201,469),49,(s,-1,.5))
        leaf(PLUM,'Spine',(s*51,-76,600),(s*120,-184,427),43,(s,-1,.2))


def costume():
    p,b='Pelvis','Spine'
    sweep(CLOTH,[p,p,blend(p,b,.48),b,b,b],[(0,5,287),(0,5,340),(0,0,406),(0,-8,490),
          (0,-34,552),(0,-83,618)],[107,135,102,137,172,75],12,flat=.83,grain=.05)
    for j in range(11):
        a=tau*j/11
        x,y=sin(a),-cos(a)
        leaf(CLOTH if j%3 else PLUM,p,(x*92,y*88,370),
             (x*182,y*161,167 if not j else rng.uniform(182,269)),64,(x,y,.2))
    sweep(BELT,p,[(0,0,z) for z in (329,334,373,379)],[136,144,142,128],14,flat=.91)
    for s in (-1,1):
        twig(GOLD,p,[(s*28,-137,328),(s*28,-137,378)],[6,6],4)
        twig(GOLD,p,[(-29,-137,353+s*23),(29,-137,353+s*23)],[6,6],4)
    twig(GOLD,p,[(-5,-143,353),(30,-144,353)],[3,5],4)

    # Pouch on anatomical right. Convex gusset, folded flap and waxed saddle stitch.
    c=V((-153,-107,302))
    R=rot(-8,12,-39)
    def local(x,y,z):
        return c+R@V((x,y,z))
    for z,y,w,h,depth,ink in ((0,0,65,65,36,HIDE),(36,-22,67,35,33,HIDE),(-9,-44,11,28,6,BELT)):
        rows=[]
        for t,f in ((-1,.77),(-.84,1),(.79,1),(1,.8)):
            rows.append([local(w*a*f,y+depth*b*f,z+t*h) for a,b in
                         ((-1,-.66),(-.82,-1),(.82,-1),(1,-.66),(1,.66),(.82,1),(-.82,1),(-1,.66))])
        body.loft(rows,ink,p)
    oval(GOLD,p,local(0,-59,2),(10,6,10),6,4,R)
    for s in (-1,1):
        for j in range(3):
            x=s*(19+13*j)
            twig(THREAD,p,[local(x,-57,10),local(x+8*s,-57,14)],[2,2],4)
        twig(THREAD,p,[local(0,-54,-16),local(s*13,-46,-40)],[3,1],4)


def limbs():
    for s,suffix in ((-1,'_R'),(1,'_L')):
        leg,arm,hand=[a+suffix for a in ('Leg','Shoulder','Hand')]
        def side(*ps):
            return [(s*x,y,z) for x,y,z in ps]
        def mix(t):
            return blend('Pelvis',leg,t)
        sweep(BARK,['Pelvis',mix(.18),mix(.53),mix(.85)]+[leg]*7,
              side((68,4,316),(97,-11,298),(135,-46,265),(171,-76,231),(179,-84,212),(177,-67,192),
                   (168,-27,159),(168,11,128),(182,34,82),(187,34,51),(187,27,26)),
              [45,54,44,38,42,36,32,38,27,34,26],8,grain=.11)
        twig(SAP,leg,side((178,-109,235),(195,-103,209),(195,-68,177),(187,-35,155)),[4,15,8,1])
        twig(BARK,leg,side((179,-19,163),(198,13,131),(210,59,94),(201,42,63)),[16,19,9,1])
        # Broad flattened root sole.
        sweep(BARK,leg,side((187,69,30),(190,35,34),(195,-24,35),(199,-62,27)),
              [18,48,62,46],9,flat=.64,grain=.08)
        for j in range(4):
            dx=(j-1.5)*31
            y=-138+abs(j-1)*15
            sweep(SAP if j==0 else BARK,leg,side((196+dx*.71,-39,30),(197+dx,-79,25),
                  (202+dx*1.18,y+15,21),(202+dx*1.2,y,15)),
                  [20,23,19,12],6,grain=.06,span=.6)
        # Shoulder moves the elbow, hand moves the wrist. Blend between along ulna.
        sweep(BARK,['Spine',blend('Spine',arm,.56),arm,arm,arm,arm,blend(arm,hand,.35),blend(arm,hand,.74),hand,hand],
              side((123,-20,558),(173,-15,536),(203,4,484),(234,23,431),(245,22,404),
                   (261,4,395),(292,-38,397),(327,-91,388),(344,-123,371),(348,-147,360)),
              [44,49,36,32,36,29,34,31,25,31],7,grain=.11)
        twig(SAP,arm,side((181,-37,524),(211,-24,477),(235,-7,430),(258,4,409)),[3,13,9,2])
        twig(BARK,arm,side((214,38,451),(235,68,416),(244,75,393)),[14,12,1])
        sweep(SAP,hand,side((341,-111,383),(348,-143,359),(353,-174,334),(351,-192,313)),
              [28,42,64,49],8,flat=.63,grain=.07)
        for j in range(4):
            dx=(j-1.5)*32
            drop=[0,16,9,-12][j]
            sweep(BARK if j%2 else SAP,hand,
                  side((350+dx*.78,-164,336),(351+dx,-195,315),(350+dx*1.29,-220,289),
                       (349+dx*1.35,-235,248-drop),(343+dx*1.33,-230,219-drop),(333+dx*1.27,-210,205-drop)),
                  [17,21,15,17,12,6],5,grain=.11,span=.47)
        sweep(SAP,hand,side((321,-143,357),(290,-167,338),(264,-182,320),(248,-203,291),(253,-220,269)),
              [24,23,17,15,6],6,grain=.1,span=.56)
    for p,w in zip(body.verts,body.weights):
        if any(k.startswith('Leg') for k in w) and p.z<13:
            p.z=0


def treasure():
    b='Relic'
    c=V((0,-278,411))
    # Gem has a table, two offset courses of facets, and a cyan heart.
    rings=[]
    for t,r,turn in ((14,54,0),(-17,72,.5),(-54,44,0),(-63,21,.5)):
        rings.append([c+V((r*cos((j+turn)*pi/4),t,r*sin((j+turn)*pi/4))) for j in range(8)])
    relic.loft(rings,GEM,b)
    oval(ICE,b,c+V((0,-65,0)),(11,6,15),5,3,mesh=relic)
    for j in range(8):
        a=pi*j/4
        d=V((cos(a),0,sin(a)))
        if not j%2:
            twig(GOLD,b,[c+d*99,c+d*82+V((0,-26,0)),c+d*50+V((0,-53,0))],[4,16,2],5,relic)
        else:
            oval(GOLD,b,c+d*80+V((0,-15,0)),(10,11,10),5,3,mesh=relic)
    rows=[]
    for j in range(21):
        d=V((cos(j*pi/10),0,sin(j*pi/10)))
        rows.append([c+d*(79+14*cos(k*pi/3))+V((0,-4+19*sin(k*pi/3),0)) for k in range(6)])
    relic.loft(rows,GOLD,b,caps=False)


joints={
    'Root':(None,(0,0,0)), 'Pelvis':('Root',(0,0,310)), 'Spine':('Pelvis',(0,0,390)),
    'Head':('Spine',(0,-110,641)), 'HoodTip':('Head',(38,-195,843)),
    'Shoulder_L':('Spine',(158,-15,545)), 'Hand_L':('Shoulder_L',(344,-123,371)),
    'Shoulder_R':('Spine',(-158,-15,545)), 'Hand_R':('Shoulder_R',(-344,-123,371)),
    'MantleTail':('Spine',(0,44,579)), 'Relic':('Spine',(0,-278,411)),
    'Leg_L':('Pelvis',(84,0,308)), 'Leg_R':('Pelvis',(-84,0,308))}
clips={'Idle':16,'StumpCrouch':16,'Rummage':16,'ScurryFlee':12}


def skeleton():
    rig=bpy.data.objects.new('Briar',bpy.data.armatures.new('Briar'))
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(parent,p) in joints.items():
        b=rig.data.edit_bones.new(name)
        b.head=V(p)*.001
        b.tail=b.head+V((0,0,.06))
        if parent:
            b.parent=rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.animation_data_create()
    return rig



def tr(p):
    return M.Translation(V(p)*.001)


def pose(clip,t):
    w={}
    u,v=sin(t),cos(t)
    def put(b,R=None,shift=(0,0,0),target=None,source=None,base=None):
        p=V(source or joints[b][1])
        w[b]=(w[base] if base else M.Identity(4))@tr(V(target or p)+V(shift))@(R or rot()).to_4x4()@tr(-p)

    put('Root',rot(0,0,.45*u),shift=(1.5*u,0,0))
    crouch=clip in ('StumpCrouch','Rummage')
    flee=clip=='ScurryFlee'
    pry=(1-v)*.5 if clip=='Rummage' else 0
    if crouch:
        put('Pelvis',shift=(0,58,-161))
        put('Spine',rot(47+u,-5*pry,0),shift=(0,58,-160+u*2))
        put('Head',rot(32-17*pry+u,5*pry,-13*pry),target=(-21*pry,-199,338+3*u+40*pry))
        put('HoodTip',rot(-39+2*v),base='Head')
        put('MantleTail',rot(9+u),target=(0,22,381+u*2))
    elif flee:
        bounce=14*cos(t*2)
        put('Pelvis',rot(0,4*u,10*v),shift=(0,0,-23+bounce))
        put('Spine',rot(26,5*v,-6*v),shift=(0,0,-26+bounce))
        put('Head',rot(4+4*u,7*v,26*u-13*v),target=(0,-240,566+bounce))
        put('HoodTip',rot(-4+5*sin(2*t-.8)),base='Head')
        put('MantleTail',rot(34+8*sin(2*t-.7),0,7*u),target=(0,-42,565+bounce))
    else:
        put('Pelvis',shift=(0,0,3*u))
        put('Spine',rot(2*u,0,2*v),shift=(0,0,6*u))
        put('Head',rot(2*v,3*u,6*u),shift=(0,-5*u,8*u))
        put('HoodTip',rot(5*sin(t-.6),4*v),base='Head')
        put('MantleTail',rot(3*v),base='Spine')
    if flee:
        put('Relic',rot(-11,5*v,-23),target=(0,-369,371+12*cos(2*t)))
    elif crouch:
        put('Relic',target=(0,-147,154+u*2))
    else:
        put('Relic',rot(0,2*u),base='Spine')
    for s,end in ((1,'_L'),(-1,'_R')):
        leg,arm,hand=[k+end for k in ('Leg','Shoulder','Hand')]
        if crouch:
            put(leg,rot(0,0,s*32),source=(s*187,34,51),target=(s*171,100,51))
            put(arm,rot(9,-s*6,0),source=(s*245,22,404),target=(s*220,18,169))
            if clip=='Rummage' and s<0:
                put(hand,rot(-35+83*pry,-12,22),target=(-224,-352-87*pry,224+151*pry))
            else:
                put(hand,rot(-27,0,-s*25),target=(s*276,-134,145))
        elif flee:
            # Two alternating contact arcs. The trailing ankle kicks back.
            stride=s*v
            put(leg,rot(23-41*stride,0,-s*18),source=(s*179,-84,212),
                target=(s*112,-55-235*stride,198+24*stride))
            put(arm,rot(6,0,-s*6),source=(s*245,22,404),target=(s*194,-160,327+bounce))
            put(hand,rot(-75,0,-s*68),target=(s*142,-363,288+bounce))
        else:
            put(leg,rot(0,0,s*.6*u),source=(s*187,34,51))
            put(arm,rot(3*v,5*s*u,2*u),shift=(0,0,6*u))
            put(hand,rot(9*sin(t+s),s*8*v,-s*6*u),base=arm)
        if crouch or flee:
            for b in (hand,leg):
                low=min((w[b]@(p*.001)).z for p in anchors[b])
                lift=(.065*max(0,s*u)+.105*max(0,-s*v)) if flee and b==leg else 0
                if b==leg or low<.002 or (crouch and (s>0 or clip=='StumpCrouch')):
                    w[b].translation.z+=lift-low
    for name in w:
        if name!="Root":
            w[name]=w["Root"]@w[name]
    return w


def animate(rig):
    actions={}
    for name,frames in clips.items():
        a=bpy.data.actions.new(name)
        actions[name]=a
        a.use_fake_user=a.use_cyclic=a.use_frame_range=True
        a.frame_start,a.frame_end=0,frames
        rig.animation_data.action=a
        for f in range(0,frames+1,2):
            w=pose(name,tau*(f%frames)/frames)
            for b,(parent,_) in joints.items():
                rest=rig.data.bones[b].matrix_local
                delta=w[parent].inverted()@w[b] if parent else w[b]
                basis=rest.inverted()@delta@rest
                # Keep rest channels on import, as in skeleton_v2. Give the
                # second key a sub-millimetre shift and a trace of local yaw.
                if f==2:
                    basis=tr((0,.45 if b=='Root' else 0,.11))@basis@rot(0,.04,0).to_4x4()
                bone=rig.pose.bones[b]
                q=basis.to_quaternion()
                if f and q.dot(bone.rotation_quaternion)<0:
                    q.negate()
                bone.rotation_quaternion=q
                bone.location=basis.translation
                for field in ('location','rotation_quaternion'):
                    bone.keyframe_insert(field,frame=f,group=b)
        for curve in a.fcurves:
            for k in curve.keyframe_points:
                k.interpolation='CONSTANT'
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=M.Identity(4)
    bpy.context.view_layer.update()
    return actions


def export(rig,obs):
    for o in [rig]+obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',use_selection=True,export_yup=True,
        export_skins=True,export_tangents=True,export_animations=True,export_animation_mode='ACTIONS',
        export_force_sampling=False,export_optimize_animation_size=False,export_image_format='AUTO')
    buf=GLB.read_bytes()
    doc=json.loads(buf[20:20+struct.unpack_from('<I',buf,12)[0]])
    log('GLB',len(buf),'bytes,',len(doc['images']),'images',doc['samplers'])
    log('13 named joints (the specified hierarchy enumerates 13, exceeding the stated 11-12).')
    for a in doc['animations']:
        log(a['name'],len(a['channels']),'channels',sorted(set(s.get('interpolation','LINEAR') for s in a['samplers'])),
            max(doc['accessors'][s['input']]['max'][0] for s in a['samplers']),'s')


def studio(rig,obs,actions):
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=36
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.render.resolution_x=scene.render.resolution_y=640
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Standard'
    scene.world=bpy.data.worlds.new('Dusk')
    scene.world.color=(.16,.125,.24)
    bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.001))
    floor=bpy.context.object
    mat=bpy.data.materials.new('Slate')
    mat.diffuse_color=(.048,.032,.085,1)
    mat.roughness=1
    floor.data.materials.append(mat)
    camera=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'))
    camera.data.type='ORTHO'
    scene.collection.objects.link(camera)
    scene.camera=camera
    obs[1].visible_shadow=False
    lights=[]
    for color,energy,size in [('ffcf94',73,1.6),('76c5ff',98,1.1),('c8a3ff',28,1.8)]:
        l=bpy.data.objects.new('Studio',bpy.data.lights.new('Studio','AREA'))
        l.data.energy,l.data.size=energy,size
        l.data.color=rgb(color)**2
        scene.collection.objects.link(l)
        lights.append(l)
    def place(o,angle,elev,distance):
        toward=rot(elev,0,angle)@V((0,-1,0))
        # camera elevation clockwise around the right axis
        toward.z*=-1
        o.location=focus+toward*distance
        o.rotation_euler=toward.to_track_quat('Z','Y').to_euler()
    for k,(clip,f,angle,elev,scale,centre) in enumerate([
            ('Idle',0,-31,10,1.27,(0,-.06,.48)),('Idle',0,-146,17,1.31,(0,0,.48)),
            ('Rummage',6,39,14,1.14,(0,-.08,.33)),('ScurryFlee',0,-54,9,1.32,(0,-.09,.45)),
            ('StumpCrouch',0,-44,15,1.08,(0,-.06,.32))]):
        rig.animation_data.action=actions[clip]
        rig.animation_data.action_slot=actions[clip].slots[0]
        scene.frame_set(f)
        obs[2].hide_render=clip!='ScurryFlee'
        focus=V(centre)
        camera.data.ortho_scale=scale
        place(camera,angle,elev,5)
        for l,off,h,d in zip(lights,(-45,133,30),(49,32,10),(2.2,2,2.1)):
            place(l,angle+off,h,d)
        scene.render.filepath=str(GLB.parent/'previews'/('_goblin_%d.png'%k))
        bpy.ops.render.render(write_still=True)
        log('Rendered',clip,f,angle,'Cycles CPU')


hood()
costume()
mantle()
limbs()
treasure()
anchors={b:[p for p,w in zip(body.verts,body.weights) if w=={b:1}] for b in joints}
rig=skeleton()
files=paint()
obs=[m.finish(rig,material(m.name+'Paint',files,strength)) for m,strength in zip((body,glow,relic),(0,1.08,1.16))]
log('Total',sum(len(o.data.polygons) for o in obs),'triangles')
actions=animate(rig)
export(rig,obs)
studio(rig,obs,actions)




