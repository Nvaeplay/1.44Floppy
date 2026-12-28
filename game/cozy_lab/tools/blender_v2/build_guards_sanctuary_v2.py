"""A2 | Astral household. Run via game/diorama/tools/run_blender.ps1.
AB02_MODE=mesh exports only, plate reopens the existing files, default does both.
All construction coordinates are (right, toward viewer, up), in metres.
"""
import bpy, os, subprocess, json, base64
import numpy as np
from math import sin, cos, pi, tau
from mathutils import Vector as V, Matrix
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME / 'cozy_lab/assets/models_v2'
PLATE = GAME.parent / 'docs/phase6_ab/ab_02_guards_oracles_sanctuary.png'
if bpy.app.version != (4, 5, 18):
    raise RuntimeError('Expected Blender 4.5.18 LTS, found '+bpy.app.version_string)
MODE = os.getenv('AB02_MODE', 'both')
# Eight columns of swatches. Each has a painted shadow, a chipped light edge,
# broad brush marks and finer streaks. Wood has its own undulating grain.
colors = dict(zip('void iron steel silver gold brass oak wood bark hide rust tan wine rose plum lilac navy blue iris sky white jade moss lime stone amethyst slate ink violet wax ice peach'.split(),
'100e24 323048 8097ad d3e3ee ffc669 b97639 b66a41 81402e 452338 713530 ac5031 df8b47 791537 e93948 662862 b75086 1c184a 362b87 6052bf 3b9dba fce7b0 156064 488050 adb942 887887 51416e 504963 25182c 9060af ffc486 9bffff b77358'.split()))
glows = dict(aqua=(.025,.94,1,3), honey=(1,.274,.012,3.4), coal=(1,.065,.006,2),
             moon=(.31,.93,1,3.6), brew=(.001,.66,.323,1.35), rune=(.12,.64,1,1.6),
             spores=(1,.19,.07,2.1))
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
def xyz(p):
    return (p[0], -p[1], p[2])

def texture(name, buf, data):
    img = bpy.data.images.new(name, width=512, height=512, alpha=False, is_data=data)
    img.pixels.foreach_set(np.ascontiguousarray(buf, dtype=np.float32).ravel())
    img.pack()
    return img

def paint():
    rgb = np.ones((512,512,4))
    mr = rgb.copy()
    y,x = np.mgrid[:128,:64] / np.array([127,63])[:,None,None]
    for i,(k,col) in enumerate(colors.items()):
        base = np.array(list(bytes.fromhex(col)))/255.
        metal = k in ('steel','brass','gold','silver','iron')
        grain = k in ('wood','bark','oak')
        t = x + .035*np.sin(8*y+i+4*x) + .018*np.cos(12*x+9*y)
        p = y + .1*x + .025*np.cos(6*x+7*y+i)
        brush = np.floor(4*(np.sin(p*44+t*8)+np.sin(t*18+p*11)+np.cos(p*81-t*21)))/4
        light = .77+.28*y+.033*brush+.068*np.sin(5*t+2*p)
        if grain:
            light += .09*np.sin(t*64)+.055*np.sin(t*109)+.09*np.sin(t*21)
        if metal:
            light += .095*np.cos(t*10+p*7)
        rim = (np.minimum(np.minimum(x,1-x)*.63,np.minimum(y,1-y)) < .045+.007*brush)
        light = np.round(light*23)/23
        patch = np.s_[i//8*128:i//8*128+128,i%8*64:i%8*64+64]
        rgb[patch][:,:,:3] = np.clip(base * light[:,:,None] + (rim*(.05+.075*y))[:,:,None],0,1)
        mr[patch][:,:,1] = np.clip((.32 if metal else .73) + .038*np.round(brush),.15,.9)
        mr[patch][:,:,2] = .74 if metal else 0.
    mat = bpy.data.materials.new('Gilt • brushwork')
    mat.use_nodes = True
    tree = mat.node_tree
    inputs = tree.nodes.get('Principled BSDF').inputs
    def tex(name,buf,data):
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = texture(name,buf,data)
        return node.outputs[0]
    tree.links.new(tex('A2 pigment',rgb,False),inputs['Base Color'])
    split = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(tex('A2 roughness metal',mr,True),split.inputs[0])
    for i,key in enumerate(['Roughness','Metallic']):
        tree.links.new(split.outputs[i+1],inputs[key])
    mats = {'atlas':mat}
    for name,rgba in glows.items():
        light = bpy.data.materials.new(name)
        light.use_nodes = True
        inp = light.node_tree.nodes.get('Principled BSDF').inputs
        inp['Base Color'].default_value = (*rgba[:3],1)
        inp['Emission Color'].default_value = (*rgba[:3],1)
        inp['Emission Strength'].default_value = rgba[3]
        mats[name] = light
    glass = bpy.data.materials.new('Sea glass')
    glass.use_nodes = True
    glass.surface_render_method = 'BLENDED'
    inp = glass.node_tree.nodes.get('Principled BSDF').inputs
    inp['Base Color'].default_value = (.42,.93,1,1)
    inp['Alpha'].default_value = .17
    inp['Roughness'].default_value = .12
    mats['glass'] = glass
    return mats

def group(name,origin=(0,0,0)):
    global batch
    batch = groups.setdefault(name, [V(origin),[],[],[]])

def face(points,key):
    # Right-handed construction order. Conversion to Blender reflects depth.
    origin,verts,faces,keys = batch
    ps = [V(p)-origin for p in reversed(points)]
    faces.append(tuple(range(len(verts),len(verts)+len(ps))))
    verts.extend(xyz(p) for p in ps)
    keys.append(key)

def realize():
    for name,(origin,verts,faces,keys) in groups.items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        ob = bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.location = xyz(origin)
        slots = {}
        uv = mesh.uv_layers.new(name='Pigment')
        for poly,k in zip(mesh.polygons,keys):
            m = k if k in MATS else 'atlas'
            if m not in slots:
                slots[m] = len(slots)
                mesh.materials.append(MATS[m])
            poly.material_index = slots[m]
            idx = list(colors).index(k) if k in colors else 0
            # Orient grain along the longer face dimension.
            ps = [mesh.vertices[i].co for i in poly.vertices]
            edges = [(ps[j]-ps[j-1]) for j in range(len(ps))]
            axis = max(edges,key=lambda a:a.length_squared).normalized()
            if axis.z < 0: axis = -axis
            perp = poly.normal.cross(axis)
            us = [p.dot(perp) for p in ps]
            vs = [p.dot(axis) for p in ps]
            def fit(v,arr):
                return (v-min(arr))/max(1e-8,max(arr)-min(arr))
            for j,u,v in zip(poly.loop_indices,us,vs):
                uv.data[j].uv = ((idx%8*64+2+60*fit(u,us))/512,(idx//8*128+4+120*fit(v,vs))/512)
        # Weld matching positions while retaining discontinuous per-loop pigment.
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
        bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000002)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        print(name,sum(len(f.vertices)-2 for f in mesh.polygons))

def join_rows(rows,k,cap=True):
    n = len(rows[0])
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for i in range(n):
            c = k(j,i) if callable(k) else k
            face([a[i-1],a[i],b[i],b[i-1]],c)
    if cap:
        face(rows[0][::-1], k(0,0) if callable(k) else k)
        face(rows[-1],k(len(rows)-2,0) if callable(k) else k)

def lat(p,profile,k,n=12,ratio=1,phase=0,fold=0):
    rows=[]
    for row in profile:
        h,r,*offset = row
        center = V(p)+Z*h+(V((*offset,0)) if offset else V())
        rows.append([center + V((cos(a),ratio*sin(a),0))*r*(1+fold*(-1)**i)
                     for i in range(n) for a in [tau*i/n+phase]])
    join_rows(rows,k)

def ball(p,r,k,n=8,l=4,scale=(1,1,1)):
    lat(p,[(r*scale[2]*sin(a),max(.0002,r*scale[0]*cos(a))) for i in range(l+1)
           for a in [pi*(i/l-.5)]],k,n,scale[1]/scale[0])

def rod(a,b,r,k,n=7,r2=None):
    a,b = V(a),V(b)
    w = (b-a).normalized()
    u = w.cross(Y if abs(w.y)<.92 else X).normalized()
    v = w.cross(u)
    join_rows([[p+(u*cos(i*tau/n)+v*sin(i*tau/n))*s for i in range(n)]
               for p,s in [(a,r),(b,r if r2 is None else r2)]],k)

def box(p,size,k,rot=0,axis='X',bevel=0):
    w,d,h = [i*.5 for i in size]
    b = min(bevel,w*.95,d*.95)
    corners = [(-w,-d),(w,-d),(w,d),(-w,d)] if not b else [
        (-w+b,-d),(w-b,-d),(w,-d+b),(w,d-b),(w-b,d),(-w+b,d),(-w,d-b),(-w,-d+b)]
    mat = Matrix.Rotation(rot,3,axis)
    join_rows([[V(p)+mat@V((x,y,z)) for x,y in corners] for z in [-h,h]],k)

def loop(p,r,t,k,n=18,u=X,v=Z,ratio=1):
    # Square-section jewellery, bevel presented toward the viewer.
    norm = u.cross(v).normalized()
    rows = []
    for i in range(n+1):
        a = i*tau/n
        radial = u*cos(a)+v*(sin(a)*ratio)
        rows.append([V(p)+radial*(r+x)+norm*y for x,y in [(t,0),(0,-t),(-t,0),(0,t)]])
    join_rows(rows,k,False)

def gem(p,w,h,k,depth=.014,u=X,v=Z,star=False):
    n = 8 if star else 4
    ps = [V(p)+(u*(cos(a)*w)+v*(sin(a)*h))*(.36 if star and i%2 else 1)
          for i in range(n) for a in [i*tau/n]]
    for i in range(n):
        for side in [-1,1]:
            face([ps[i-1],ps[i],V(p)+u.cross(v)*(depth*side)][::side],k)

def band(p,r,h,k,n=12,ratio=1):
    lat(p,[(-h*.5,r),(h*.5,r)],k,n,ratio)

def chain(points,r,k,n=5):
    for a,b in zip(points,points[1:]): rod(a,b,r,k,n)

def wipe():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups.clear()

groups = {}


def warden():
    for s in [-1,1]:
        x = s*.139
        group('LegL' if s>0 else 'LegR',(x,0,.775))
        lat((x,0,0),[(0,.099,0,.052),(.04,.106,0,.052),(.091,.102,0,.052),(.142,.08)],'iron',8,1.45,pi/8)
        lat((x,0,0),[(.102,.079),(.18,.081),(.31,.099),(.39,.084)],'steel',9,1.02)
        band((x,0,.15),.086,.026,'brass',9)
        gem((x,.095,.254),.033,.11,'silver')
        lat((x,0,0),[(.36,.079),(.56,.111),(.77,.108)],'iron',9)
        ball((x,.052,.399),.107,'silver',8,4,(1,.75,1.06))
        gem((x,.131,.399),.044,.065,'gold')
    group('Cuirass')
    lat((0,0,0),[(.63,.272),(.82,.23),(.895,.218),(1.105,.313),(1.206,.303),(1.303,.152)],
        lambda j,i:'iron' if j==0 else 'steel' if j<3 or i%3 else 'silver',20,.765,0,.035)
    for s in [-1,1]:
        for i in range(3):
            x = s*(.205-i*.013)
            z = .543+i*.083
            lat((x,0,z),[(0,.137),(.016,.137),(.129,.107,-s*.02,0)],
                lambda j,i:'brass' if j==0 else 'steel',8,1.37,pi/8)
        for x in [.157,.212]:
            chain([(s*x*.8,.111,.865),(s*x,.182 if x<.19 else .143,1.098),
                   (s*(x+.023),.154 if x<.19 else .115,1.206)],.014,'silver')
        # Split tabard, stepped drape with a low central point.
        def cloth(u,j,add=0):
            z,w,d = [(.333,.151,.247),(.36,.15,.246),(.56,.14,.229),(.826,.11,.209),
                    (1.047,.133,.251),(1.191,.145,.244),(1.259,.115,.182)][j]
            return V((w*u,s*(d-.027*u*u+add),z+(.082*abs(u) if j<2 else 0)))
        for j in range(6):
            for a,b in zip([-1,-.87,-.42,0,.42,.87],[-.87,-.42,0,.42,.87,1]):
                face([cloth(a,j),cloth(a,j+1),cloth(b,j+1),cloth(b,j)][::s],
                     'gold' if j==0 or abs(a+b)>1.8 else 'blue' if a*b<=0 else 'navy')
        loop((0,s*.259,1.077),.082,.009,'gold',16)
        gem((0,s*.265,1.077),.068,.116,'gold',.009,star=True)
        gem((0,s*.278,1.077),.02,.032,'jade')
        gem((0,s*.252,.533),.061,.125,'gold',.01,star=True)
        gem((0,s*.253,.692),.014,.023,'white',.005)
    band((0,0,.833),.26,.085,'hide',12,.89)
    box((0,.239,.833),(.148,.031,.096),'gold',bevel=.012)
    box((0,.258,.833),(.096,.013,.055),'bark')
    gem((0,.268,.833),.029,.034,'sky')
    lat((0,0,0),[(1.214,.204),(1.253,.225),(1.278,.219),(1.34,.169)],
        lambda j,i:['iron','gold','steel'][j],14,.91)
    for s in [-1,1]:
        group('ArmL' if s>0 else 'ArmR',(s*.305,0,1.18))
        elbow = (s*.383,.06,.949)
        hand = (.32,.243,.801) if s>0 else (-.495,.255,1.045)
        rod((s*.309,0,1.196),elbow,.095,'iron',9)
        rod(elbow,hand,.107,'steel',9,.071)
        rod(V(hand).lerp(V(elbow),.23),V(hand).lerp(V(elbow),.34),.091,'gold',9)
        ball(hand,.09,'iron',8,4,(1,.97,1.1))
        for i in range(3):
            box(V(hand)+V((0,.078,.038*(i-1))),(.107,.039,.03),'steel',bevel=.014)
        for i in range(2):
            lat((s*(.354-i*.03),0,1.024+i*.092),[(0,.143),(.022,.145),(.091,.126,-s*.015,0),(.153,.045,-s*.036,0)],
                lambda j,i:['gold','steel','silver'][j],10,1.13)
        gem((s*.341,.168,1.184),.042,.061,'gold')
    group('Head',(0,0,1.31))
    lat((0,0,0),[(1.286,.125),(1.336,.18),(1.461,.188),(1.533,.198),(1.626,.167),(1.693,.093),(1.708,.025)],
        lambda j,i:['iron','steel','void','steel','silver','steel'][j],16,1.13)
    for s in [-1,1]:
        # Cheek plates flare around a recessed T-shaped visor.
        pts = [(s*x,d,z) for x,d,z in [(.018,.228,1.307),(.156,.124,1.357),(.182,.103,1.475),(.018,.233,1.444)]]
        for i in range(4): face([pts[i-1],pts[i],(s*.092,.21,1.394)][::-s],'silver' if i==1 else 'steel')
        rod((0,.246,1.507),(s*.171,.132,1.553),.019,'gold',6)
        rod((s*.173,.132,1.55),(s*.197,-.084,1.557),.014,'brass',6)
        for i in range(3):
            x = .049+.022*i
            rod((s*x,.229-.21*(x-.047),1.359+i*.005),(s*x,.232-.21*(x-.047),1.404+i*.004),.006,'iron',4)
        ball((s*.188,.026,1.48),.045,'brass',7,3,(.66,1,1))
    gem((0,.245,1.563),.035,.081,'gold')
    gem((0,.262,1.555),.019,.032,'jade')
    band((0,0,1.704),.067,.063,'gold',9)
    for i in range(3):
        x = .043*(i-1)
        lat((x,0,0),[(1.54,.002,x,-.364),(1.69,.046,x,-.284),(1.795,.065,x,-.142),
                     (1.852-abs(x)*.85,.059,0,-.048),(1.79,.051,0,.051),(1.716,.028,0,0)],
            'rose' if i==1 else 'wine',7,1.28)
    group('VisorGlow',(0,.21,1.478))
    for s in [-1,1]:
        rod((0,.229,1.472),(s*.151,.148,1.509),.014,'aqua',6,.009)
    x,d = -.495,.255
    group('Halberd',(x,d,1.045))
    rod((x,d,.024),(x,d,1.725),.026,'wood',9)
    for z,r,h in [(.063,.04,.098),(.202,.032,.024),(.904,.034,.054),(1.163,.034,.039),(1.431,.043,.045),(1.602,.047,.2),(1.713,.059,.04)]:
        band((x,d,z),r,h,'gold' if z!=1.602 else 'brass',8)
    gem((x,d,1.755),.064,.142,'silver',.04)
    gem((x,d+.039,1.737),.027,.097,'gold')
    # Crescent axe with a convex cutting edge and a separate back hook.
    blade=[(-.018,1.53),(-.117,1.49),(-.19,1.381),(-.249,1.489),(-.264,1.606),(-.233,1.725),(-.178,1.802),(-.123,1.681),(-.018,1.657)]
    for side in [-1,1]:
        for i in range(len(blade)):
            a,b = blade[i-1],blade[i]
            face([(x+a[0],d,a[1]),(x+b[0],d,b[1]),(x-.153,d+.042*side,1.59)][::side],
                 'silver' if 3<=i<=6 else 'gold')
        rod((x,d+.04*side,1.585),(x-.15,d+.043*side,1.59),.018,'brass')
    rod((x+.011,d,1.628),(x+.142,d,1.532),.072,'gold',5,.002)
    gem((x,d+.057,1.607),.043,.071,'aqua')


def scholar():
    group('Vestments')
    # Pleated train, storm-blue underdress, and paired pointed over-panels.
    lat((0,0,0),[(0,.447),(.041,.449),(.17,.389),(.73,.263),(.94,.221),(1.215,.276),(1.37,.13)],
        lambda j,i:'gold' if j==0 else ['navy','blue','blue','navy'][i%4],32,.86,0,.057)
    def skirt(a,j):
        z,r = [(.094,.47),(.131,.464),(.377,.41),(.796,.327),(.978,.232)][j]
        lift = ((1-abs(a)/pi)**3)*.32
        r += .014*cos(12*a)
        return V((sin(a)*r,-cos(a)*r*.89-.044*(1-j/4),z+(.037*cos(a*6)+lift if j<2 else 0)))
    for i in range(-12,12):
        for j in range(4):
            a,b = i*.211,(i+1)*.211
            face([skirt(a,j),skirt(b,j),skirt(b,j+1),skirt(a,j+1)],
                 'gold' if j==0 or i in (-12,11) else 'iris' if i%3==1 else 'blue')
    for s in [-1,1]:
        def stole(j,side):
            z,x,d = [(.078,.124,.411),(.138,.126,.402),(.482,.092,.345),(.924,.057,.235),(1.22,.135,.25)][j]
            return (s*(x+side*(.069 if j<2 else .055)),d-side*.016,z+(.049*side if j==0 else 0))
        for j in range(4):
            face([stole(j,-1),stole(j+1,-1),stole(j+1,1),stole(j,1)][::s],'gold' if j==0 else 'navy')
            for side in [-1,1]: rod(stole(j,side),stole(j+1,side),.009,'brass',4)
        pts=[]
        for i in range(6):
            z = .206+.109*i
            x = .126-.09*(z-.16)+.021*sin(i*4)
            p = (s*x,.413-.212*(z-.16),z)
            pts.append(p)
            gem(p,.035 if i%2==0 else .017,.049 if i%2==0 else .021,'gold',.007,star=i%2==0)
        chain(pts,.004,'gold',4)
        for i in range(7):
            a = s*(2+i*1.4)*.211
            j = int(a//.211)
            t = a/.211-j
            def on_edge(k):
                return skirt(j*.211,k).lerp(skirt((j+1)*.211,k),t)
            p = on_edge(2).lerp(on_edge(3),.15+.13*(i%3))
            p += V((sin(a)*.006,-cos(a)*.006,0))
            gem(p,.045,.069,'gold',.009,V((cos(a),sin(a),0)),Z,True)
    band((0,0,.963),.259,.083,'brass',18,.93)
    band((0,0,.978),.265,.029,'gold',18,.93)
    for s in [-1,1]:
        shoulder = V((s*.236,0,1.275))
        elbow = V((s*.34,.119,1.015))
        wrist = V((s*.145,.366,1.016))
        rod(shoulder,elbow,.114,'blue',10,.134)
        rod(elbow,wrist,.128,'iris',12,.163)
        rod(elbow.lerp(wrist,.52),wrist,.149,'navy',12,.169)
        for f in [.68,.93]:
            rod(elbow.lerp(wrist,f),elbow.lerp(wrist,f+.07),.16 if f<.8 else .174,'gold',12)
        ball((s*.079,.423,1.023),.074,'peach',8,4,(1.27,.8,.62))
        rod((s*.119,.42,1.028),(s*.067,.456,1.077),.023,'tan',7,.019)
        for i in range(3):
            rod((s*.067,.447,1.007+.018*i),(s*.004,.468,1.029+.018*i),.014,'peach',6)
    for tier in range(2):
        rows = []
        for j,(r,h) in enumerate([(.401,1.193),(.404,1.217),(.317,1.352),(.163,1.432)]):
            rows.append([V(((r-.044*tier)*cos(a),(.78*r-.023*tier)*sin(a),
                    h+.065*tier-.104*abs(sin(a))**4*(1-j/3))) for i in range(24) for a in [i*tau/24]])
        join_rows(rows,lambda j,i:'gold' if j==0 else ('iris' if tier else 'navy'))
    gem((0,.302,1.239),.062,.093,'gold',.024,star=True)
    gem((0,.329,1.236),.024,.04,'rune')
    group('Hood',(0,0,1.363))
    lat((0,0,0),[(1.342,.166),(1.438,.255),(1.605,.234,0,-.024),(1.735,.165,0,-.058),
                 (1.817,.092,0,-.116),(1.844,.009,0,-.212)],'blue',16,1)
    # Deep pointed cowl, black inset face and little suspended gold mask.
    rows=[]
    for r,d,h in [(.24,.074,.226),(.208,.18,.21),(.183,.233,.198),(.17,.235,.181),(.144,.213,.155)]:
        rows.append([V((r*cos(a)*(.88-.21*sin(a)),d-.033*abs(cos(a)),1.539+h*sin(a)+.046*max(0,sin(a))**10))
                     for i in range(20) for a in [i*tau/20]])
    join_rows([row[::-1] for row in rows],lambda j,i:['blue','iris','gold','navy'][j],False)
    ball((0,.176,1.536),.162,'void',16,8,(.93,.451,1.077))
    for s in [-1,1]:
        rod((s*.032,.251,1.554),(s*.092,.239,1.553),.01,'moon',6,.005)
        rod((s*.146,.22,1.509),(s*.173,.224,1.357),.006,'gold',5)
        gem((s*.173,.224,1.348),.022,.041,'gold')
    gem((0,.244,1.675),.024,.048,'gold')
    # Hammered double aureole, graduated rays.
    c = V((0,-.192,1.569))
    loop(c,.306,.018,'gold',32)
    loop(c,.265,.008,'brass',24)
    for i in range(16):
        a = i*tau/16
        ray = X*cos(a)+Z*sin(a)
        gem(c+ray*.319,.03,.078 if i%2==0 else .046,'gold',.019,
            X*sin(a)-Z*cos(a),ray,i%4==0)
        gem(c+ray*.304+Y*.024,.012,.014,'rune',.007)
    c = V((0,.492,1.216))
    group('OrbGlow',c)
    ball(c,.094,'moon',16,9)
    loop(c,.133,.006,'gold',24,V((.925,0,.38)).normalized(),Y,.9)
    for a in [.3,2.31,4.4]:
        gem(c+V((.137*cos(a),.02,.137*sin(a))),.014,.029,'white',.007,star=True)


def export(name,build):
    global MATS
    wipe()
    MATS = paint()
    build()
    realize()
    flicker = name == 'sanctuary_spell_lectern'
    if flicker:
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = 0, 48
        sc.render.fps = 24
        for i in range(4):
            flame = bpy.data.objects['Flame'+str(i)]
            for frame in range(0,49,3):
                a = tau*frame/48
                tip = .14*sin(3*a+i)+.09*sin(5*a-2*i)
                if frame in (0,48): tip = 0
                flame.scale = (1-.4*tip,1-.4*tip,1+tip)
                flame.rotation_euler.y = .113*sin(4*a+i*pi)
                flame.keyframe_insert(data_path='scale',frame=frame)
                flame.keyframe_insert(data_path='rotation_euler',frame=frame)
        sc.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
        export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_lights=False,export_cameras=False,export_animations=flicker,
        export_animation_mode='ACTIVE_ACTIONS',export_frame_range=True)
    print('SAVED',name,flush=True)



def lantern(x,d,z):
    lat((x,d,z),[(-.238,.019),(-.178,.106),(-.146,.123),(.113,.143),(.139,.157),(.236,.038)],
        lambda j,i:['brass','gold','honey','gold','iron'][j],6)
    for i in range(6):
        a = i*tau/6
        rod((x+.12*cos(a),d+.12*sin(a),z-.156),(x+.144*cos(a),d+.144*sin(a),z+.122),.013,'brass',5)
    loop((x,d,z+.254),.058,.012,'gold',10)

def tailor():
    group('Joinery')
    for s in [-1,1]:
        for q in [-1,1]:
            x,d = 1.177*s,.646*q
            top = 2.203 if q>0 else 2.526
            box((x,d,top/2),(.146,.145,top),'wood',bevel=.024)
            for z in [.119,.871,top-.147]:
                box((x,d,z),(.187,.184,.114),'brass' if z>.5 else 'bark',bevel=.027)
            box((x-.178*s,d,top-.254),(.093,.091,.574),'oak',-.793*s,'Y')
        box((s*1.179,0,2.298),(.136,1.69,.138),'bark',-.215)
        for i in range(3):
            box((s*1.172,0,.193+.237*i),(.111,1.34,.217),'wood' if i%2 else 'oak')
    for z in [.153,1.835,2.413]:
        box((0,-.639,z),(2.51,.137,.161),'oak',bevel=.025)
    for i in range(10):
        box((-.978+.217*i,-.652,1.041),(.211,.081,1.723),'wood' if i%3 else 'bark',bevel=.016)
    for i in range(11):
        x = (i-5)*.21
        box((x,.615,.423),(.202,.152,.81),['oak','wood','wood'][i%3],bevel=.017)
        for z in [.17,.703]:
            rod((x,.683,z),(x,.71,z),.022,'brass',5)
    for z in [.087,.77]:
        box((0,.696,z),(2.46,.108,.099),'bark',bevel=.016)
    for i in range(3):
        box((0,.377+i*.207,.866),(2.576,.2,.107),'oak' if i!=1 else 'wood',bevel=.029)
    # Quartermaster badge, crossed needles over a violet cloth.
    box((0,.764,.464),(.575,.035,.695),'plum')
    for s in [-1,1]:
        box((s*.264,.785,.464),(.028,.017,.695),'gold')
        rod((s*.122,.814,.266),(-s*.117,.814,.559),.006,'gold',6,.019)
        loop((-s*.13,.814,.58),.027,.009,'gold',8)
    loop((0,.797,.446),.204,.013,'brass',16)
    gem((0,.831,.439),.048,.085,'gold',star=True)
    group('Valance')
    # Nine stretched canvas gores with a wind ripple and scalloped drops.
    for i in range(9):
        start = -1.4+i*2.8/9
        def panel(t,j):
            y,z = [(-.9,2.676),(-.554,2.617),(.146,2.426),(.622,2.331),(.889,2.311),
                   (.9,2.183-.092*sin(pi*t)),(.899,2.153-.092*sin(pi*t))][j]
            return V((start+t*2.8/9,y,z-.047*sin(pi*t)-.027*cos((start+t*2.8/9)*1.9)))
        for a,b in zip([0,.25,.5,.75],[.25,.5,.75,1]):
            for j in range(6):
                face([panel(a,j),panel(b,j),panel(b,j+1),panel(a,j+1)],
                     'gold' if j==5 else ('plum' if i%2 else 'lilac'))
        if i%2==0:
            gem(panel(.5,5)+V((0,.009,.098)),.043,.071,'gold',.006,star=True)
    group('Satchels')
    for i,x in enumerate([-.714,-.099,.516]):
        k = ['rust','hide','tan'][i]
        z = [1.414,1.483,1.393][i]
        loop((x,-.366,z+.292),.085,.023,'hide',10,ratio=1.39)
        rod((x,-.62,z+.37),(x,-.281,z+.37),.032,'gold')
        box((x,-.365,z),(.504,.304,.481),k,bevel=.093)
        for s in [-1,1]:
            box((x+.217*s,-.317,z-.063),(.124,.254,.244),'hide',bevel=.047)
            box((x+.217*s,-.317,z+.047),(.132,.272,.057),'brass',bevel=.051)
        box((x,-.357,z+.158),(.521,.357,.193),'tan' if i!=2 else 'rust',bevel=.078)
        box((x,-.192,z-.061),(.319,.111,.215),'rust' if i!=0 else 'tan',bevel=.044)
        for s in [-1,1]:
            box((x+s*.117,-.142,z+.011),(.047,.038,.396),'bark',bevel=.009)
            box((x+s*.117,-.119,z+.019),(.081,.018,.079),'gold')
            box((x+s*.117,-.104,z+.013),(.042,.016,.039),'hide')
        gem((x,-.165,z+.154),.046,.056,'gold')
    group('Trades')
    for i,(x,z) in enumerate([(-.937,1.017),(-.711,1.017),(-.834,1.177),(-.419,1.003)]):
        a,b=V((x,.281,z)),V((x+.053,.803,z))
        rod(a,b,.107,['rust','tan','hide','jade'][i],10)
        rod(b,b+Y*.014,.083,'bark',10)
        loop(b+Y*.017,.056,.014,'oak',10)
        for f in [.253,.767]:
            rod(a.lerp(b,f),a.lerp(b,f+.077),.111,'brass',10)
    x,d=.487,.555
    lat((x,d,.92),[(0,.156),(.056,.136),(.094,.047),(.523,.03),(.579,.057),(.665,.003)],'gold',9)
    rod((x-.317,d,1.436),(x+.317,d,1.524),.022,'gold')
    for s in [-1,1]:
        p = V((x+s*.293,d,1.48+s*.04))
        lat(p, [(-.312,.061),(-.24,.154),(-.211,.154)],lambda j,i:'brass' if not j else 'gold',10)
        for j in range(3):
            a = j*tau/3
            rod(p,p+V((.143*cos(a),.143*sin(a),-.217)),.007,'gold',4)
    rod((1.17,.74,2.19),(1.037,.767,1.998),.022,'iron')
    lantern(1.037,.767,1.71)


def alchemy():
    group('Hearth')
    c = V((-.199,.215,0))
    for i in range(13):
        a = tau*i/13
        p = c+V((cos(a)*.615,sin(a)*.615,.1035))
        box(p,(.242,.28,.207),['slate','stone','amethyst','stone'][i%4],a,'Z',.048)
    band(c+Z*.086,.521,.135,'coal',14)
    for i in range(11):
        a = i*2.4
        p = c+V((cos(a)*.382,sin(a)*.382,.19))
        gem(p,.06,.083+(i%3)*.051,'honey' if i%2 else 'coal',.071)
        box(p-Z*.026,(.164,.11,.077),'bark',a,'Z')
    group('Kettle')
    for i in range(3):
        a=i*tau/3-.36
        v = V((cos(a),sin(a),0))
        rod(c+v*.458+Z*.171,c+v*.268+Z*.497,.059,'iron',7,.068)
    lat(c,[(.274,.212),(.349,.392),(.532,.517),(.714,.522),(.821,.443),(.861,.496),
           (.924,.507),(.945,.434),(.868,.405)],lambda j,i:['iron','iron','iron','iron','brass','iron','steel','iron'][j],16)
    band(c+Z*.885,.436,.042,'brew',20)
    loop(c+Z*.768,.489,.018,'brass',20,X,Y)
    for s in [-1,1]:
        loop(c+V((s*.491,0,.713)),.131,.033,'brass',12)
        rod(c+V((s*.427,0,.748)),c+V((s*.548,0,.748)),.062,'gold')
    gem(c+V((0,.525,.561)),.132,.147,'brass',.027,star=True)
    gem(c+V((0,.558,.561)),.044,.065,'brew')
    for i in range(10):
        a = tau*i/10
        ball(c+V((.515*cos(a),.515*sin(a),.667)),.023,'gold',5,3)
    group('Elixir')
    for i in range(12):
        a = i*2.399
        r = .097+.119*(i%3)
        p = c+V((r*cos(a),r*sin(a),.901+(.071*(i-5) if i>5 else 0)))
        ball(p,[.052,.069,.037,.031][i%4],'brew' if i%3 else 'aqua',6,3)
    group('Bough')
    for s in [-1,1]:
        for q in [-1,1]:
            a,b = V((s*.89,-.549+.365*q,.016)),V((s*.782,-.55,1.969))
            rod(a,b,.076,'wood',7,.052)
            for t in [.081,.819,.86]:
                rod(a.lerp(b,t),a.lerp(b,t+.034),.082,'tan',7)
    chain([(-.985,-.55,1.816),(-.72,-.55,1.969),(-.22,-.55,2.026),(.222,-.55,1.978),
           (.743,-.55,1.932),(.972,-.55,2.01)],.076,'oak',8)
    # Tied stems and pointed leaves hung in uneven bunches.
    for i,x in enumerate([-.606,-.305,.042,.354,.617]):
        low = [1.64,1.512,1.693,1.475,1.658][i]
        rod((x,-.54,1.984),(x,-.498,low-.168),.012,'tan',5)
        band((x,-.498,low),.053,.055,'gold',7)
        if i in (0,2,4):
            for j in range(9):
                a = j*2.4
                v = V((cos(a),sin(a),0))
                p = V((x,-.498,low))
                tip = p+v*(.117+.021*(j%3))-Z*(.221+.077*(j%4))
                cross = V((-sin(a),cos(a),0))*.048
                mid = p.lerp(tip,.56)+v*.046
                for side in [-1,1]:
                    face([p,mid+cross*side,tip,mid+v*.023][::side],['moss','lime','jade'][j%3])
        else:
            for j in range(3):
                p = V((x+.079*(j-1),-.435-.064*(j%2),low-.119-.095*(j%2)))
                rod((x,-.489,low),p,.026,'wax',6)
                lat(p,[(-.102,.007),(-.073,.077),(-.024,.102),(0,.044)],
                    lambda f,t:'spores' if f!=2 else 'white',8)
    group('Tisanes')
    c = V((.71,.406,0))
    for i in range(3):
        a = tau*i/3
        v = V((cos(a),sin(a),0))
        rod(c+v*.224+Z*.012,c+v*.145+Z*.496,.042,'wood',6)
    band(c+Z*.499,.293,.103,'oak',12)
    band(c+Z*.46,.296,.033,'brass',12)
    for i,(x,d,h) in enumerate([(-.116,-.067,.296),(.093,-.082,.342),(.053,.104,.216)]):
        p = c+V((x,d,.551))
        lat(p,[(0,.063),(.043,.088),(h*.57,.081),(h*.73,.037),(h*.87,.043),(h,.029)],
            lambda j,t: (['jade','violet','sky'][i] if j<2 else ['brew','spores','rune'][i] if j==2 else 'silver' if j==3 else 'oak'),8)
        lat(p,[(.001,.071),(.041,.096),(h*.59,.089),(h*.76,.046),(h*.856,.046)],'glass',8)
        rod(p+V((-.026,.091,.049)),p+V((-.026,.086,.137)),.009,'ice',4)


def ink(points,width,k):
    for a,b in zip(points,points[1:]):
        offset = Z.cross(b-a).normalized()*width
        face([a-offset,b-offset,b+offset,a+offset],k)

def lectern():
    group('RuneDais')
    lat((0,0,0),[(0,.729),(.038,.798),(.137,.798),(.175,.759),(.201,.727)],
        lambda j,i:['ink','amethyst','brass','slate'][j],24)
    for r in [.557,.723]: loop((0,0,.203),r,.009,'gold',24,X,Y)
    for i in range(20):
        a = tau*i/20
        u,v = V((cos(a),sin(a),0)),V((-sin(a),cos(a),0))
        p = u*.642+Z*.207
        if i%2:
            gem(p,.058,.043,'rune',.006,u,v,True)
        else:
            for s in [-1,1]:
                ink([p-v*.028,p+u*.044*s,p+v*.028],.009,'gold')
    lat((0,0,.198),[(0,.449),(.084,.427),(.119,.371),(.162,.367),(.233,.245),(.531,.201),(.655,.296),(.706,.329),(.776,.309)],
        lambda j,i:['amethyst','violet','gold','slate','amethyst','amethyst','gold','ink'][j],8,1,pi/8)
    for i in range(8):
        a = tau*i/8
        u,v=V((cos(a),sin(a),0)),V((-sin(a),cos(a),0))
        gem(u*.214+Z*.586,.072,.191,'violet',.033,v,Z)
        gem(u*.25+Z*.586,.029,.1,'rune',.018,v,Z)
    group('Atlas')
    # Local frame for tilted reading surface. Each leaf has a raised gutter.
    a = -.428
    t = Matrix.Rotation(a,3,'X')
    def page(x,d,z):
        return V((0,.034,1.035))+t@V((x,d,z))
    box(page(0,0,0),(1.102,.809,.127),'wood',a,bevel=.052)
    box(page(0,0,.069),(1.046,.757,.043),'gold',a,bevel=.045)
    box(page(0,0,.104),(1.008,.735,.052),'wine',a,bevel=.039)
    box(page(0,.389,.112),(1.115,.053,.145),'brass',a,bevel=.018)
    for s in [-1,1]:
        for d in [-.365,.365]:
            box(page(s*.476,d,.056),(.159,.093,.176),'gold',a,bevel=.021)
        def leaf(x,d,h=0):
            return page(s*x,d,.191+.046*sin(x*6.4)+h)
        for i in range(6):
            x1,x2 = i*.078,(i+1)*.078
            face([leaf(x1,-.335),leaf(x2,-.335),leaf(x2,.335),leaf(x1,.335)][::s],'white')
            for q in [-1,1]:
                face([page(x1*s,q*.335,.126),leaf(x1,q*.335),leaf(x2,q*.335),page(x2*s,q*.335,.126)][::s*q],'wax')
        face([page(s*.468,-.335,.126),page(s*.468,.335,.126),leaf(.468,.335),leaf(.468,-.335)][::s],'wax')
        for x in [.033,.441]:
            rod(leaf(x,-.298,.008),leaf(x,.298,.008),.006,'brass',4)
        for d in [-.289,.283]:
            ink([leaf(.033+.067*i,d,.009) for i in range(7)],.006,'brass')
        for j in range(5):
            ink([leaf(.081+.059*i,.112+j*.03,.011) for i in range(5+j%2)],.006,'hide')
        if s>0:
            ink([leaf(.24+.146*cos(i*tau/16),-.093+.15*sin(i*tau/16),.012) for i in range(17)],.009,'blue')
            gem(leaf(.24,-.093,.019),.103,.134,'blue',.008,X,t@Y,True)
            gem(leaf(.24,-.093,.03),.032,.051,'gold',.006,X,t@Y)
        else:
            pts=[leaf(x,d,.012) for x,d in [(.095,-.184),(.244,-.21),(.203,-.109),(.389,-.057),(.285,.035),(.112,.006)]]
            ink(pts,.007,'blue')
            for p in pts: gem(p,.025,.032,'plum',.01,X,t@Y,True)
    box(page(-.088,.389,.206),(.049,.257,.012),'rose',a)
    for s in [-1,1]:
        for j in range(2):
            group('Candles')
            p = V((s*(.604+j*.046),-.238+j*.351,.206))
            h = (1.217 if s<0 else 1.058)-j*.401
            lat(p,[(0,.107),(.046,.113),(.095,.087),(h-.021,.085),(h+.021,.073),(h+.007,.054)],
                lambda f,i:['gold','brass','wax','white','wax'][f],8)
            for a in [.66,1.52,2.17,2.81]:
                v = V((cos(a),sin(a),0))*.081
                rod(p+v+Z*h,p+v+Z*(h-.063-.088*cos(3*a)**2),.018,'white',4,.012)
            rod(p+Z*h,p+Z*(h+.068),.009,'bark',5)
            group('Flame'+str(j+(2 if s>0 else 0)),p+Z*(h+.046))
            lat(p+Z*(h+.046),[(0,.017),(.043,.045),(.097,.027,.012,0),(.159,.002,-.016,0)],'honey',8)
    c = V((0,-.238,1.882))
    group('FocusRing',c)
    loop(c,.343,.024,'gold',32)
    loop(c,.296,.009,'rune',24)
    for i in range(8):
        a = tau*i/8
        v = X*cos(a)+Z*sin(a)
        gem(c+v*.341,.049,.077,'brass',.035,X*sin(a)-Z*cos(a),v,True)
        gem(c+v*.341+Y*.038,.017,.024,'moon')
    lat(c,[(-.238,.001),(-.035,.119),(.079,.099),(.231,.002)],
        lambda j,i: ['aqua','sky','moon','rune','aqua','ice'][i],6)
    loop(c,.192,.009,'gold',16,V((.951,0,.31)).normalized(),Y)

KIT = dict(oracle_warden_v2=warden, oracle_scholar_v2=scholar,
           sanctuary_tailor_stall=tailor, sanctuary_alchemy_cauldron=alchemy,
           sanctuary_spell_lectern=lectern)
if MODE in ('mesh','both') or MODE in KIT:
    OUT.mkdir(exist_ok=True,parents=True)
    for name,build in KIT.items():
        if MODE not in KIT or MODE == name:
            export(name,build)


def baselines():
    cmd = ['Godot_v4.7.2-stable_win64_console.exe','--headless','--path',str(GAME),
           '--script','res://cozy_lab/tools/blender_v2/check_ab_02_reference.gd']
    run = subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=45)
    records = [json.loads(line[5:]) for line in run.stdout.splitlines() if line.startswith('AB02 ')]
    assert records and 'ERROR:' not in run.stderr, run.stderr
    return records

def baseline(records,label):
    palette = {}
    for owner,paint,ps,cs,idx in records:
        if owner!=label: continue
        mesh = bpy.data.meshes.new(paint)
        mesh.from_pydata([xyz(p) for p in ps],[],[idx[i:i+3] for i in range(0,len(idx),3)])
        ob = bpy.data.objects.new(paint,mesh)
        bpy.context.collection.objects.link(ob)
        slots = {}
        for f in mesh.polygons:
            code = cs[f.vertices[0]]
            if paint=='gold': code='edb756'
            if paint=='visor': code='48fbff'
            key=(paint,code)
            if key not in palette:
                m=bpy.data.materials.new(code)
                m.use_nodes=True
                inp=m.node_tree.nodes.get('Principled BSDF').inputs
                rgba=tuple((c/255)**2.2 for c in bytes.fromhex(code))+(1,)
                inp['Base Color'].default_value=rgba
                if paint in ('visor','glow'):
                    inp['Emission Color'].default_value=rgba
                    inp['Emission Strength'].default_value=2.2
                if paint in ('steel','gold'): inp['Metallic'].default_value=.42
                palette[key]=m
            if key not in slots:
                slots[key]=len(slots)
                mesh.materials.append(palette[key])
            f.material_index=slots[key]

def studio(name,records,yaw,pitch,height,span,width,px):
    wipe()
    if name in ('guard','oracle'):
        baseline(records,name)
    else:
        bpy.ops.import_scene.gltf(filepath=str(OUT/(name+'.glb')))
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=14
    sc.cycles.max_bounces=5
    sc.cycles.use_denoising=True
    sc.render.film_transparent=True
    sc.render.resolution_x=width
    sc.render.resolution_y=px
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGBA'
    sc.render.filepath=str(PLATE)
    sc.view_settings.exposure=-.47
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Blue hour')
    sc.world.color=(.37,.43,.63)
    center=V((0,0,height))
    def aim(o,p):
        o.location=p
        o.rotation_euler=(center-p).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    cam=sc.camera=bpy.context.object
    aim(cam,center+V((sin(yaw)*cos(pitch),-cos(yaw)*cos(pitch),sin(pitch)))*8)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=span*max(width/px,1)
    for pos,energy,size,tint in [
        ((-3,-3.7,4.3),535,3.2,(1,.71,.457)),
        ((3,-2.4,1.7),262,3.5,(.61,.76,1)),
        ((1.6,2.2,2.7),667,2.1,(.23,.92,1)),
        ((-2,1,1.3),228,1.6,(1,.4,.155))]:
        bpy.ops.object.light_add(type='AREA')
        light=bpy.context.object
        aim(light,center+V(pos))
        light.data.energy,light.data.shape,light.data.size,light.data.color=energy,'DISK',size,tint
    bpy.ops.render.render(write_still=True)
    return [base64.b64encode(PLATE.read_bytes()).decode('ascii'),span,height*cos(pitch)]

def plate():
    refs=baselines()
    panels={}
    for i,name in enumerate(['guard',*list(KIT)[:1],'oracle',*list(KIT)[1:]]):
        view=[(.39,.10,1.25,2.97,882,1200),(.39,.10,1.,2.23,882,1200),
              (.27,.105,1,.1+2.13,882,1200),(.27,.105,1,2.23,882,1200),
              (.116,.195,1.361,3.36,1344,1240),(.47,.368,1.0,2.83,1344,1240),
              (.39,.355,1.086,2.781,1344,1240)][i]
        panels[name]=studio(name,refs,*view)
    python = Path(os.environ['LOCALAPPDATA'])/'Programs/Python/Python314/python.exe'
    env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON')}
    subprocess.run([str(python) if python.exists() else 'python',str(HERE/'stitch_ab_02.py')],
                   input=json.dumps(panels),env=env,text=True,check=True)

if MODE in ('plate','both'):
    plate()

