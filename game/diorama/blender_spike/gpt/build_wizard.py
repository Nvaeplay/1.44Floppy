"""Run with Blender 4.5 in background. The contact sheet uses system Python + Pillow."""
import json
import os
from pathlib import Path
from math import sin, cos, tau, radians
import struct
import subprocess
import traceback
import bpy
import bmesh
from mathutils import Vector as V, Euler

OUT = Path(__file__).resolve().parent
TEX = OUT.parents[1] / 'assets' / 'textures'
REPORT = OUT / 'build_report.txt'
REPORT.write_text('', encoding='utf8')
scene = bpy.context.scene
P, H, M, T, A, S = 'Pelvis/Cloak', 'Head', 'Hat_Mid', 'Hat_Tip', 'Arm_R', 'Staff'
grip = (-.528, -.318, .505)
verts, weights, faces, attrs, materials = [], [], [], [], []


def log(*parts):
    with REPORT.open('a', encoding='utf8') as f:
        print(*parts, file=f)


def rgb(hexcode):
    c = [v/255 for v in bytes.fromhex(hexcode)]
    return tuple(x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c)


def paint(name, color, tex=None, emit=None, metal=0, rough=.68):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    shader = tree.nodes.get('Principled BSDF')
    inp = shader.inputs
    inp['Base Color'].default_value = (*rgb(color), 1)
    inp['Roughness'].default_value = rough
    inp['Metallic'].default_value = metal
    inp['Specular IOR Level'].default_value = .25
    if tex:
        pic = tree.nodes.new('ShaderNodeTexImage')
        pic.image = bpy.data.images.load(str(TEX / (tex+'.png')))
        pic.location = (-420, 280)
        pic.interpolation = 'Closest'
        tree.links.new(pic.outputs[0], inp['Base Color'])
    if emit:
        inp['Emission Color'].default_value = (*rgb(emit[0]), 1)
        inp['Emission Strength'].default_value = emit[1]
    materials.append(m)
    return len(materials)-1


def palette():
    global velvet, satin, plum, lining, gold, ochre, ink, boot, hide, cloak, wood, gem, eye, glint
    velvet = paint('Royal felt','5E22C4')
    satin = paint('Orchid piping','8B3CF2')
    plum = paint('Fold shadow','3B1285')
    lining = paint('Midnight lining','1E103B')
    gold = paint('Solstice gold','FFD648',emit=('FFD648',.22),metal=.27,rough=.37)
    ochre = paint('Burnished edge','E09818',metal=.24,rough=.42)
    ink = paint('Hood hollow','090518',rough=1)
    boot = paint('Aubergine leather','361833',rough=.47)
    hide = paint('Chestnut edging','7D4456')
    cloak = paint('Seven pleats','FFFFFF','wizard_cloak')
    wood = paint('Blackthorn','FFFFFF','bark')
    gem = paint('Winter shard','FFFFFF','crystal_facet',('24C8FF',.78),rough=.22)
    eye = paint('Candlelight','FFC828',emit=('FFC828',2))
    glint = paint('Pin light','FFF5A0',emit=('FFF5A0',2))


def face(index, mat, uv=None, smooth=False):
    faces.append(index)
    attrs.append((mat, uv or [(.5,.5)]*len(index), smooth))


def loft(rows, mats, bind, smooth=False, vs=None, us=None, caps=True):
    """Bridge custom cross sections, retaining an independent UV seam per loop."""
    n = len(rows[0])
    base = len(verts)
    for i, row in enumerate(rows):
        verts.extend(row)
        weights.extend([bind[i] if isinstance(bind,list) else bind]*n)
    us = us or [j/n for j in range(n+1)]
    vs = vs or [i/(len(rows)-1) for i in range(len(rows))]
    for i in range(len(rows)-1):
        for j in range(n):
            a = base+i*n+j
            b = base+i*n+(j+1)%n
            u,v = us[j:j+2]
            y,z = vs[i:i+2]
            face([a,b,b+n,a+n],mats[i] if isinstance(mats,list) else mats,
                 [(u,y),(v,y),(v,z),(u,z)],smooth)
    if caps:
        end = base+(len(rows)-1)*n
        face(list(reversed(range(base,base+n))),mats[0] if isinstance(mats,list) else mats)
        face(list(range(end,end+n)),mats[-1] if isinstance(mats,list) else mats)


def ring(n, fn):
    return [fn(j*tau/n) for j in range(n)]


def oval(center, x, y, n, wave=lambda a:0):
    return ring(n,lambda a:(center[0]+x*sin(a),center[1]-y*cos(a),center[2]+wave(a)))


def pebble(center, radii, mat, bone, n=8, rows=4, tilt=0):
    axis = Euler((0,tilt,0)).to_matrix()
    def point(a,b):
        x,y,z = radii
        return V(center)+axis@V((x*sin(a)*cos(b),-y*cos(a)*cos(b),z*sin(b)))
    loft([ring(n,lambda a:point(a,b)) for b in
          [-1.38+i*2.76/(rows-1) for i in range(rows)]],mat,bone,True)


def sweep(path, n, mat, bone, smooth=False, twist=.14):
    """Parallel transport a lobed section along a hand-shaped branch."""
    centers = [V(p[:3]) for p in path]
    side = V((1,0,0))
    rows = []
    for i, (c,p) in enumerate(zip(centers,path)):
        axis = (centers[min(i+1,len(path)-1)]-centers[max(i-1,0)]).normalized()
        across = axis.cross(side).normalized()
        side = across.cross(axis)
        def section(a):
            t = a+i*twist
            r = p[3]*(1+.105*sin(3*a+.8*i))
            return c+r*(cos(t)*side+sin(t)*across)
        rows.append(ring(n,section))
    loft(rows,mat,bone,smooth)


def robes():
    # Center-back at angle pi. Compress U near the sides so the moon reads round.
    n = 32
    rows = []
    for z,r,d,back,fold in [(.079,.332,.27,.047,.027),(.089,.361,.294,.048,.029),
            (.126,.352,.289,.045,.029),(.235,.307,.25,.037,.023),
            (.365,.265,.207,.022,.018),(.478,.244,.183,0,.013),
            (.544,.226,.17,-.009,.009),(.583,.147,.13,-.018,.003)]:
        def drape(a):
            t = a+(.58-z)*.13*sin(2*a)
            w = fold*(sin(7*t)+.31*cos(4*t+.5))*(1-.68*max(0,-cos(a))**6)
            lift = fold*(3.56*max(cos(a),0)**3+.37*sin(5*a)-.35*cos(2*a))
            return ((r+w)*sin(t),back-(d+w)*cos(t),z+lift)
        rows.append(ring(n,drape))
    loft(rows,cloak,P,True,[.004,.033,.111,.269,.46,.64,.825,.995],
         [j/n-.23*sin(tau*j/n)/tau for j in range(n+1)])
    # Wrap-around folded cowl and a tiny jewel clasp.
    collar = []
    for z,r,d in [(.49,.18,.174),(.525,.25,.215),(.556,.248,.211),(.57,.237,.203),
                  (.617,.224,.187),(.609,.173,.142)]:
        collar.append(oval((0,-.027,z),r,d,16,lambda a:.023*sin(a+.3)-.025*cos(2*a)))
    loft(collar,[plum,satin,velvet,velvet,plum],P,True)
    pebble((-.024,-.24,.528),(.048,.022,.051),gold,P,8,3)
    pebble((-.024,-.259,.529),(.029,.012,.034),gem,P,6,3)
    for side, bone in [(-1,'Foot_R'),(1,'Foot_L')]:
        foot = []
        for z,x,y,rx,ry in [(0,.111,-.108,.085,.136),(.024,.114,-.11,.098,.151),
               (.043,.114,-.116,.096,.154),(.092,.11,-.11,.09,.144),
               (.134,.103,-.047,.076,.086),(.189,.102,.014,.063,.053)]:
            foot.append(oval((x*side,y,z),rx,ry,10,lambda a:.017*max(0,cos(a))**3 if z else 0))
        loft(foot,[ink,hide,boot,boot,lining],bone,True)


def sleeves():
    for s in [-1,1]:
        right = s < 0
        bind = A if right else P
        # Bell opening rolls inside the deep cuff. Low points hang under gravity.
        profile = ([(.16,0,.495,.071),(.235,-.035,.485,.112),(.301,-.105,.467,.107),
                    (.37,-.18,.452,.132),(.408,-.226,.447,.149),(.422,-.24,.447,.151),
                    (.437,-.254,.448,.144),(.429,-.245,.45,.119),(.38,-.199,.465,.076)]
                   if right else
                   [(.157,0,.495,.071),(.228,-.022,.494,.103),(.265,-.076,.446,.106),
                    (.295,-.119,.38,.121),(.317,-.15,.337,.133),(.321,-.16,.323,.135),
                    (.325,-.17,.312,.128),(.32,-.159,.32,.106),(.288,-.128,.39,.069)])
        u = V((.68,-.733,0)) if right else V((.84,.543,0))
        v = V((0,0,-1)) if right else V((.36,-.56,.75))
        rows = []
        for x,y,z,r in profile:
            def cloth(a):
                p = V((s*x,y,z))+r*(1+.06*sin(5*a))*(u*cos(a)+v*sin(a)*1.13)
                p.z -= .024*max(0,-sin(a) if not right else sin(a))**4
                return p
            rows.append(ring(10,cloth))
        loft(rows,[velvet,velvet,velvet,plum,gold,satin,plum,lining],bind,True)
    pebble((.332,-.19,.298),(.073,.07,.079),boot,P)
    pebble((.29,-.234,.312),(.035,.032,.042),hide,P,6,3)
    pebble((-.473,-.287,.495),(.081,.07,.068),boot,A)
    pebble((-.538,-.34,.5),(.057,.046,.059),boot,A)
    pebble((-.493,-.362,.524),(.033,.03,.046),hide,A,7,3,-.44)


def hood():
    loft([oval((0,-.058,z),x,y,16) for z,x,y in
          [(.535,.103,.113),(.60,.182,.171),(.685,.219,.202),
           (.802,.221,.195),(.872,.171,.153)]],ink,H,True)
    for s in [-1,1]:
        pebble((s*.081,-.248,.698),(.022,.014,.044),eye,H,8,5,.07*s)
        pebble((s*.081-.004,-.26,.717),(.009,.005,.013),glint,H,5,3)


def hat():
    # Rolled asymmetric brim. Keep the underside dark above the face.
    brim = []
    for r,z in [(.177,.815),(.345,.806),(.461,.818),(.47,.831),(.455,.844),(.33,.853),(.221,.876)]:
        def shape(a):
            flounce = (r/.47)**2*(.043*sin(2*a+.5)+.027*sin(3*a-1)+.039*cos(a))
            return (r*sin(a)*(1+.035*sin(3*a)),-.047-r*.87*cos(a),z+flounce)
        brim.append(ring(24,shape))
    loft(brim,[lining,plum,ochre,satin,velvet,velvet],H,True)
    # Each crown section banks into the next, then dives down into a floppy point.
    crown = []
    for x,y,z,r,bank in [(0,-.042,.847,.284,0),(-.007,-.04,.877,.279,0),
        (-.01,-.038,.897,.266,0),(-.013,-.035,.951,.248,0),(-.014,-.03,.965,.244,0),
        (-.029,-.025,.981,.252,-3),(-.037,-.01,1.018,.218,-4),(-.035,.013,1.105,.184,6),
        (.005,.041,1.188,.14,27),(.084,.093,1.231,.104,56),(.199,.151,1.244,.069,94),
        (.298,.217,1.211,.048,127),(.342,.261,1.145,.027,154),(.338,.277,1.074,.006,191)]:
        def shape(a):
            q = radians(bank)
            radius = r*(1+.048*sin(3*a+z*8)+.026*sin(5*a))
            w = radius*sin(a)
            return (x+w*cos(q),y-radius*.93*cos(a),z-w*sin(q)+r*.069*sin(2*a-.1))
        crown.append(ring(14,shape))
    loft(crown,[plum,ochre,gold,ochre,plum,velvet,velvet,velvet,velvet,velvet,velvet,velvet,satin],
         [H]*6+[{H:.55,M:.45},M,M,{M:.53,T:.47},T,T,T,T],True)
    # Four-point star pin at the front of the band.
    center = V((.068,-.278,.925))
    def star(a):
        r = .071 if cos(a*4)>.5 else .028
        return center+V((.83*r*sin(a),.28*r*sin(a),r*cos(a)))
    loft([[center+(p-center)*scale+V((0,d,0)) for p in ring(8,star)]
          for scale,d in [(1,.012),(1,-.004),(.18,-.023)]],[ochre,gold],H)
    pebble((.068,-.305,.925),(.018,.01,.022),gem,H,6,3)
    pebble((.338,.277,1.069),(.024,.024,.03),gold,T,7,3)

def blackthorn():
    sweep([(-.485,-.258,.012,.018),(-.488,-.26,.041,.024),(-.5,-.276,.224,.019),
        (-.525,-.289,.297,.024),(-.515,-.298,.35,.026),(*grip,.025),
        (-.557,-.327,.69,.023),(-.546,-.31,.795,.03),(-.56,-.316,.833,.034),
        (-.593,-.328,.925,.024),(-.599,-.338,1.0,.031),(-.57,-.345,1.069,.044),
        (-.578,-.35,1.104,.049),(-.594,-.351,1.14,.032)],8,wood,S,twist=.46)
    sweep([(-.523,-.305,.791,.007),(-.512,-.321,.834,.023),
           (-.535,-.339,.856,.018),(-.56,-.326,.826,.024)],6,wood,S)
    for path in [
        [(-.565,-.349,1.054,.029),(-.642,-.342,1.099,.035),(-.704,-.34,1.17,.026),
         (-.718,-.327,1.244,.017),(-.691,-.33,1.302,.003)],
        [(-.603,-.35,1.10,.03),(-.528,-.348,1.137,.031),(-.493,-.36,1.201,.022),
         (-.495,-.364,1.255,.012),(-.513,-.365,1.28,.002)],
        [(-.584,-.365,1.084,.025),(-.611,-.418,1.125,.023),(-.596,-.442,1.174,.013),
         (-.562,-.444,1.21,.002)]]:
        sweep(path,7,wood,S)
    for x,y,z,r in [(-.488,-.26,.044,.025),(-.534,-.32,.58,.029),
                    (-.575,-.344,1.048,.042),(-.57,-.345,1.073,.048)]:
        loft([oval((x,y,z+h),w,w,8) for h,w in [(-.009,r),(.006,r+.001),(.011,r-.003)]],
             [gold,ochre],S)
    loft([oval((-.603,-.352,z),r,r,6) for z,r in
          [(1.11,.003),(1.219,.09),(1.266,.079),(1.387,.002)]],
         gem,S,vs=[0,.48,.61,1])


def armature():
    data = bpy.data.armatures.new('Wayfarer')
    rig = bpy.data.objects.new('Wayfarer',data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    # Parallel local Y axes point up, local Z points toward the face.
    for name, parent, origin, size in [
        ('Root',None,(0,0,0),.1),(P,'Root',(0,0,.31),.24),
        ('Foot_L','Root',(.11,0,.06),.13),('Foot_R','Root',(-.11,0,.06),.13),
        (H,P,(0,-.03,.56),.32),(M,H,(0,0,.96),.19),(T,M,(.063,.093,1.21),.095),
        (A,P,(-.18,0,.505),.14),(S,A,grip,.46)]:
        b = data.edit_bones.new(name)
        b.head = origin
        b.tail = V(origin)+V((0,0,size))
        if parent:
            b.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh = bpy.data.meshes.new('Moondrop')
    mesh.from_pydata(verts,[],faces)
    for m in materials:
        mesh.materials.append(m)
    layer = mesh.uv_layers.new(name='Wrap')
    for poly,(mat,uv,sm) in zip(mesh.polygons,attrs):
        poly.material_index = mat
        poly.use_smooth = sm
        for i,coord in zip(poly.loop_indices,uv):
            layer.data[i].uv = coord
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(e.is_manifold for e in bm.edges)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.calc_loop_triangles()
    log('Blender mesh:',len(mesh.loop_triangles),'triangles;',len(data.bones),'bones')
    obj = bpy.data.objects.new('Moondrop',mesh)
    scene.collection.objects.link(obj)
    obj.parent = rig
    for b in data.bones:
        obj.vertex_groups.new(name=b.name)
    for i,w in enumerate(weights):
        for name, val in (w if isinstance(w,dict) else {w:1}).items():
            obj.vertex_groups[name].add([i],val,'REPLACE')
    obj.modifiers.new('Tailoring','ARMATURE').object = rig
    obj.select_set(True)
    return rig


def animate(rig):
    scene.render.fps = 24
    scene.frame_start,scene.frame_end = 1,17
    ad = rig.animation_data_create()
    def pose(name,loc=(0,0,0),rot=(0,0,0)):
        b = rig.pose.bones[name]
        b.location = loc
        b.rotation_mode = 'QUATERNION'
        b.rotation_quaternion = Euler(tuple(map(radians,rot))).to_quaternion()
        for path in ['location','rotation_quaternion']:
            b.keyframe_insert(data_path=path, frame=frame,group=name)
    for action in ['Walk','Idle']:
        act = bpy.data.actions.new(action)
        act.use_fake_user = True
        ad.action = act
        # Keys at 1 and 17 match, giving 16 held intervals at 24 fps.
        for frame in range(1,18):
            t = (frame-1)%16*tau/16
            c,s = cos(t),sin(t)
            if action=='Walk':
                bob = [0,-.04,-.065,-.064,-.037,.038,.079,.059][(frame-1)%8]
                rise = .033*s*s
                pose(P,(.022*c,rise,0),(1,4*s,3*c))
                pose(H,(0,.008*sin(2*t),bob),(-2*sin(2*t),-3*s,-2*c))
                pose(M,rot=(4*sin(2*t-.9),0,-3*c))
                pose(T,rot=(11*sin(2*t-1.9),4*s,10*sin(t-.9)))
                for sign,name in [(-1,'Foot_R'),(1,'Foot_L')]:
                    lift = max(0,-sign*s)
                    pose(name,(0,.067*lift,sign*c*.131),(sign*12*c*lift,0,0))
                pose(A,(0,.032+.012*c,0),rot=(7*c,7*c,3*s))
                pose(S,(0,.018+.004*c,0),(-13*c,0,2*s))
            else:
                breath = (1-c)*.005
                pose(P,(0,breath,0))
                pose(H,(0,breath*.36,.004*s),(.85*s,0,0))
                pose(M,rot=(.6*sin(t-.45),0,0))
                pose(T,rot=(2*sin(t-1.1),0,1.6*s))
                pose(A,rot=(.4*s,0,0))
                pose(S,(0,-breath-.006,0),(-.4*s,0,0))
                pose('Foot_L')
                pose('Foot_R')
        for fc in act.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
        log(action,len(act.fcurves),'curves, constant keys')
    scene.frame_set(1)


def measure(rig):
    obj = rig.children[0]
    groups = [obj.vertex_groups[v.groups[0].group].name for v in obj.data.vertices]
    graph = bpy.context.evaluated_depsgraph_get()
    for name in ['Walk','Idle']:
        rig.animation_data.action = bpy.data.actions[name]
        floor, ferrule = [], []
        for frame in range(1,17):
            scene.frame_set(frame)
            mesh = obj.evaluated_get(graph).data
            feet = [v.co.z for v,g in zip(mesh.vertices,groups) if g.startswith('Foot_')]
            rod = [v.co.z for v,g in zip(mesh.vertices,groups) if g==S]
            floor.append(round(min(feet),5))
            ferrule.append(round(min(rod),5))
            if name=='Idle' and frame==1:
                height = max(v.co.z for v,g in zip(mesh.vertices,groups) if g!=S)
                log('Height %.4f m; staff %.4f m' % (height,max(rod)-min(rod)))
        log(name,'ground contact (m)',min(floor),max(floor),'staff base (m)',min(ferrule),max(ferrule))
        assert max(map(abs,floor))<.0001 and min(ferrule)>=0
    scene.frame_set(1)


def export():
    path = OUT / 'wizard.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,
        export_animations=True,export_animation_mode='ACTIONS',export_force_sampling=True,
        export_sampling_interpolation_fallback='STEP',export_optimize_animation_size=False,
        export_frame_range=False,export_anim_slide_to_zero=True,export_image_format='AUTO',
        export_extras=False,export_materials='EXPORT')
    # Check the exported samplers as well as the source F-curves.
    raw = path.read_bytes()
    length = struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:20+length])

    assert {a['name'] for a in doc['animations']} == {'Idle','Walk'}
    for act in doc['animations']:
        log('Export',act['name'],len(act['channels']),'channels, interpolation',
            {s['interpolation'] for s in act['samplers']})
        for sampler in act['samplers']:
            inp = doc['accessors'][sampler['input']]
            assert inp['count']==17 and abs(inp['max'][0]-16/24)<1e-5, inp
            assert sampler['interpolation']=='STEP'
    assert all('bufferView' in image for image in doc['images']) and len(doc['images'])==3
    count = sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    log('GLB',count,'triangles,',len(doc['skins'][0]['joints']),'joints,',len(doc['materials']),
        'materials,',len(doc['images']),'embedded images, samplers',doc['samplers'])

    log(path.name,path.stat().st_size,'bytes, all channels STEP')


def studio():
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'Standard'
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value = (*rgb('120A2E'),1)
    camera = bpy.data.cameras.new('Portrait')
    camera.type = 'ORTHO'
    cam = bpy.data.objects.new('Portrait',camera)
    scene.collection.objects.link(cam)
    scene.camera = cam
    def lamp(name,color,power,size):
        light = bpy.data.lights.new(name,'AREA')
        light.energy,light.size,light.color = power,size,rgb(color)
        obj = bpy.data.objects.new(name,light)
        scene.collection.objects.link(obj)
        return obj
    key = lamp('Honey','FF9E2C',122,1.45)
    rim = lamp('Glacier','24C8FF',155,1.05)
    fill = lamp('Skylight','DFDAFF',95,2.8)
    # A feathered pool of light anchors the feet, fading into the background.
    bpy.ops.mesh.primitive_plane_add(size=4,location=(0,0,-.001))
    floor = bpy.context.object
    mat = bpy.data.materials.new('Pool')
    floor.data.materials.append(mat)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes,link = tree.nodes,tree.links.new
    nodes.clear()
    def node(typ):
        return nodes.new('ShaderNode'+typ)
    dist = node('VectorMath')
    dist.operation='LENGTH'
    link(node('TexCoord').outputs['Object'],dist.inputs[0])
    fade = node('MapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.inputs[1].default_value = .23
    fade.inputs[2].default_value = .94
    link(dist.outputs['Value'],fade.inputs[0])
    diff = node('BsdfDiffuse')
    diff.inputs[0].default_value = (*rgb('372350'),1)
    mix = node('MixShader')
    link(fade.outputs[0],mix.inputs[0])
    link(diff.outputs[0],mix.inputs[1])
    link(node('BsdfTransparent').outputs[0],mix.inputs[2])
    link(mix.outputs[0],node('OutputMaterial').inputs[0])
    for label,yaw,pitch,action,frame,scale in [
        ('back',205,22,'Idle',1,1.82),('front',29,16,'Idle',1,1.76),
        ('profile',73,7,'Idle',1,1.73),('thrust',51,10,'Walk',15,1.79)]:
        log('Cycles CPU 32 spp:',label,action,frame)
        rig.animation_data.action = bpy.data.actions[action]
        scene.frame_set(frame)
        a,b = radians(yaw),radians(pitch)
        front,right,up = V((sin(a),-cos(a),0)),V((cos(a),sin(a),0)),V((0,0,1))
        focus = V((-.09,-.07,.709 if label=="back" else .68))
        camera.ortho_scale = scale
        cam.location = focus+4*(front*cos(b)+up*sin(b))
        cam.rotation_euler = (focus-cam.location).to_track_quat('-Z','Y').to_euler()
        for light,x,y,z in [(key,-1.65,1.4,1.85),(rim,1.32,-1.36,1.05),(fill,.34,1.68,1.37)]:
            light.location = focus+x*right+y*front+z*up
            light.rotation_euler = (focus-light.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(OUT / (label+'.png'))
        bpy.ops.render.render(write_still=True)


def sheet():
    from PIL import Image, ImageDraw, ImageFont
    output = Image.new('RGB',(1024,1024),'#120A2E')
    draw = ImageDraw.Draw(output)
    font = ImageFont.truetype('consolab.ttf',14)
    for i,(file,label) in enumerate([('back','BACK  3/4'),('front','FRONT  3/4'),
                                     ('profile','PROFILE'),('thrust','WALK  /  15')]):
        x,y = i%2*512,i//2*512
        output.paste(Image.open(OUT/(file+'.png')),(x,y))
        draw.text((x+19,y+16),f'0{i+1}',font=font,fill='#FFD648')
        draw.text((x+46,y+16),label,font=font,fill='#CBB3FF')
    draw.line((512,15,512,1009),'#362356')
    draw.line((15,512,1009,512),'#362356')
    output.save(OUT/'turnaround.png')


try:
    log(bpy.app.version_string)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    palette()
    robes()
    sleeves()
    hood()
    hat()
    blackthorn()
    rig = armature()
    animate(rig)
    measure(rig)
    export()
    studio()
    # Isolate Pillow from Blender's bundled Python ABI.
    import inspect
    py = Path(os.environ['LOCALAPPDATA'])/'Programs/Python/Python314/python.exe'
    job = subprocess.run([str(py),'-B','-c','from pathlib import Path\nOUT=Path.cwd()\n'+
                          inspect.getsource(sheet)+'\nsheet()'],cwd=OUT,capture_output=True,text=True,
                          env={k:v for k,v in os.environ.items() if not k.startswith('PYTHON')})
    log(job.stdout,job.stderr)
    job.check_returncode()
    log('Complete')
except Exception:
    log(traceback.format_exc())
    raise
