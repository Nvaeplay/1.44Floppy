"""Cycles plates from round-tripped GLBs. Set V3_SHOTS to comma-separated shot names."""
import sys,os,traceback,math,bpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from build_v3 import *
from mathutils import Matrix
TMP=HERE/'proof'
TMP.mkdir(exist_ok=True)
SHOTS=os.getenv('V3_SHOTS','hero,plaza,eye,cave,section,hall,library,oracle').split(',')
H=45*math.sqrt(2)
def place(stem,point=(0,0,0),yaw=0,size=1,v2=False):
    path=(LAB/'assets/models_v2' if v2 else OUT)/(stem+'.glb')
    bpy.ops.import_scene.gltf(filepath=str(path),import_shading='NORMALS')
    parts=list(bpy.context.selected_objects)
    mat=Matrix.Translation(bc(point)) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Scale(size,4)
    for o in parts:
        if not o.parent: o.matrix_world=mat@o.matrix_world
    return parts
def setup():
    global sc
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=int(os.getenv('V3_SAMPLES','16'))
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4
    sc.cycles.sample_clamp_indirect=4
    prefs=bpy.context.preferences.addons['cycles'].preferences
    if 'OPTIX' in [v[0] for v in prefs.get_device_types(bpy.context)]:
        prefs.compute_device_type='OPTIX';prefs.refresh_devices()
        for d in prefs.devices: d.use=d.type=='OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device='GPU'
    sc.render.image_settings.file_format='PNG'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Evening')
    sc.world.use_nodes=True
    nt=sc.world.node_tree
    nt.nodes.get('Background').inputs[0].default_value=(.31,.31,.62,1)
    nt.nodes.get('Background').inputs[1].default_value=.7
    ray=nt.nodes.new('ShaderNodeLightPath')
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.31,.31,.62,1)
    mix.inputs[2].default_value=(.016,.011,.068,1)
    nt.links.new(ray.outputs[0],mix.inputs[0])
    nt.links.new(mix.outputs[0],nt.nodes.get('Background').inputs[0])
    sc.use_nodes=True
    nt=sc.node_tree
    nt.nodes.clear()
    render=nt.nodes.new('CompositorNodeRLayers')
    glow=nt.nodes.new('CompositorNodeGlare')
    glow.glare_type='FOG_GLOW';glow.quality='HIGH'
    if glow.inputs.get('Threshold'): glow.inputs['Threshold'].default_value=1.65
    if glow.inputs.get('Strength'): glow.inputs['Strength'].default_value=.28
    nt.links.new(render.outputs[0],glow.inputs[0])
    nt.links.new(glow.outputs[0],nt.nodes.new('CompositorNodeComposite').inputs[0])
    paint()
def light(pos,power,col,r=1,target=None,sun=False):
    kind='SUN' if sun else 'AREA' if target else 'POINT'
    data=bpy.data.lights.new('Proof only',kind)
    data.energy=power
    data.color=col
    if sun: data.angle=.27
    elif target: data.shape='DISK';data.size=r
    else: data.shadow_soft_size=r
    o=bpy.data.objects.new('Studio',data)
    bpy.context.collection.objects.link(o)
    o.location=bc(pos)
    if target: o.rotation_euler=(bc(target)-o.location).to_track_quat('-Z','Y').to_euler()
def shoot(name,eye,target,lens,w=1500,h=1000,ortho=False,exposure=0):
    if name not in SHOTS: return
    log(name+' started '+sc.cycles.device)
    data=bpy.data.cameras.new(name)
    cam=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(cam)
    sc.camera=cam
    cam.location=bc(eye)
    cam.rotation_euler=(bc(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    if ortho: data.type='ORTHO';data.ortho_scale=lens
    else: data.lens=lens
    data.clip_end=600
    sc.view_settings.exposure=exposure
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(TMP/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    log(name+' done')
WARM=(1,.39,.095)
ICE=(.16,.66,1)
def outside():
    setup()
    light((45,75,50),4.2,(.82,.78,1),target=(0,0,0),sun=True)
    light((-35,35,-40),4.3,(.31,.45,1),target=(0,0,0),sun=True)
    light((-30,16,32),16500,(.67,.29,1),23,(0,12,-5))
    for key in ['exterior_facade','cavern_vestibule','interior_shell','mountain_massif']:
        place('citadel_v3_'+key)
    group('Landscape')
    # A presentation slice of the basin. All dimensions use the same gate axes.
    box(R,0,-8.2,-28,101,7.96,72)
    box(LEAF,0,-8,59,180,1.94,100)
    box(R,0,-7,23.1,79,3.15,30.2)
    box(LEAF,0,-7,73.8,70,2.86,40.2)
    for j in range(85):
        s=rng.choice((-1,1))
        x=s*rng.uniform(32,100)
        rock(x,-7,rng.uniform(-69,24),rng.uniform(4,14),rng.uniform(11,30),mat=R)
    for s in [-1,1]:
        for j in range(22):
            x=s*rng.uniform(7,38)
            rock(x,-5.7,rng.uniform(6,29),rng.uniform(1.8,5),rng.uniform(3,8.2))
    # Bridge and stone stair from deck to gate.
    for i in range(24):
        z1=3+i*35.18/24
        box(T,0,-5,z1+35.18/48,9.5,5-3.65*i/24,35.18/24+.003)
        for s in (-1,1):
            box(B,s*4.54,-4,z1+35.18/48,.62,4.64-3.65*i/24,35.18/24+.01)
            if i%5==0:
                lantern(s*4.54,.64-3.65*i/24,z1+.5,1.45)
                light((s*4.23,1.4-3.65*i/24,z1+.5),125,WARM,.65)
    box(T,0,-1,1.5,15,1,3)
    for i in range(40):
        t=(i+.5)/40
        z=38.18+15.56*t
        h=-3.65-.35*t+.54*sin(pi*t)
        box(T,0,h-1,z,5,1,.393)
        for s in (-1,1):
            box(B,2.28*s,h-.74,z,.44,1.47,.39)
            box(T,2.28*s,h+.73,z,.53,.15,.39)
    for s in (-1,1):
        for z in (38.18,45.96,53.74):
            box(B,s*2.28,-5.8,z,.87,3,.9)
            lantern(s*2.28,-2.8,z,1.31)
            light((s*2,-2.18,z),130,WARM,.47)
        for i in [3,8,13,17]: light((s*4,2.93+i/9,-i),240,WARM,.64)
    # Falling water and distant stars for the bridge study.
    for j in range(15):
        x=-32+j*.55
        rod(C,(x,6+rng.random(),12),(x,-6,13+rng.random()),.29,5)
    for i in range(740):
        x,y,z=rng.uniform(-130,130),rng.uniform(6,171),-149
        r=rng.uniform(.025,.153)
        face(C if i%4 else A,[(x-r,y,z),(x,y-r,z),(x+r,y,z),(x,y+r,z)])
    group('Court')
    lathe(B,0,H,[(-5.7,10.35),(-4.06,10.26)],64)
    for i in range(13):
        n=max(8,i*8)
        a=ring(0,-4.003,H,(i+1)*.78,n,i*.11)
        b=ring(0,-4.003,H,i*.78+.012,n,i*.11)
        for j in range(n):
            lerp=lambda u,v: Vector(u).lerp(Vector(v),.013)
            face(T,[lerp(a[j-1],a[j]),a[j],b[j],lerp(b[j-1],b[j])])
    for r in (2.8,3.04,5.9,9.54,9.85): band(G,0,-3.993,H,r,.061,96)
    for j in range(8):
        t=j*pi/4
        box(G,4.45*sin(t),-3.99,H+4.45*cos(t),.048,.01,2.83,t)
    finish()
    place('sanctuary_compass_hearth_v3',(0,-4,H))
    light((0,-2.3,H),240,WARM,1)
    for kind,x,z in [('tailor_stall',7.24,1.94),('alchemy_cauldron',-7.24,1.94),('spell_lectern',0,7.5)]:
        place('sanctuary_'+kind,(x,-4,z+H),math.atan2(-x,-z),1,True)
        light((x*.83,-2.4,z*.83+H),125,WARM,.8)
    for x,z in [(-11.8,3),(10.8,6.9),(-7,10.1),(7.5,11),(-10,-7.5),(15,-5)]:
        place('tree_hero_v2',(x,-4.2,H+z),x,.88,True)
    for x,z in [(-4,-10.4),(4,-10.4),(-11.2,-1),(11.2,1),(-3,11),(3,11)]:
        place('camp_lantern_v2',(x,-4,H+z),0,.9,True)
        light((x,-2,H+z),120,WARM,.58)
    for x,z in [(-8.2,-7.7),(9.7,-5.7),(-9,7)]:
        place('crystal_formation_v2',(x,-4,H+z),x,1,True)
    shoot('hero',(13,-.5,68),(0,19,-6),28,1560,1040)
    shoot('plaza',(0,49,H+19),(0,-4,H-1),33,1500,1170,True)
    shoot('eye',(-3.5,-2.33,H+5.2),(0,.12,H-8),17,1760,1050)
def inside():
    setup()
    pieces=place('citadel_v3_interior_shell')
    cave=place('citadel_v3_cavern_vestibule')
    exterior=place('citadel_v3_exterior_facade')
    for s in [-1,1]:
        for i in [3,8,13,17]:
            light((s*(4.45+i*.08),2.92+i/9,-i),350,WARM,.58)
            light((s*(4.6+i*.13),1.3+i/9,-i+1),110,ICE if i%2 else (.47,.1,1),.95)
        for z in [-28,-38,-48]:
            for y in (0,7,14):
                light((s*7.65,y+2.97,z+1.67),245,WARM,.67)
                light((s*13,y+4,z),300,(.41,.37,1),1.8)
    for y in (0,7,14):
        light((0,y+5.9,-33),890,(.67,.56,1),6,(0,y,-36))
        light((0,y+4.1,-46),580,WARM,2)
    light((0,3,-50),950,WARM,1.2)
    light((0,5.7,-21),560,(.5,.55,1),3,(0,2,-24))
    light((0,10,-5),575,(.43,.34,1),5,(0,1,-12))
    light((0,20,-38),450,ICE,1)
    for x,z in [(-16,-31),(17,-23)]: light((x,10,z),380,WARM,1.2)
    props=place('castle_scrying_orb_v2',(0,14.025,-38),0,1,True)
    shoot('cave',(.5,2.05,-.43),(0,3.72,-19),19,1600,940,False,1.1)
    shoot('hall',(-3,2,-26),(1,3,-48),18,1100,660,False,.95)
    shoot('library',(-8,9,-39),(-11,10,-53),17,1100,660,False,1.1)
    shoot('oracle',(4.4,16,-26),(0,18,-39),18,1100,660,False,1.05)
    for o in exterior+cave: o.hide_render=True
    for o in pieces+props:
        if o.name.startswith(('Roof','F1_East','F2_Postern')) or '_Front' in o.name or '_Vaulting' in o.name:
            o.hide_render=True
        elif not o.parent:
            o.location.z+=0 if o.name.startswith('F1') else 15 if o.name.startswith('F2') else 30
    light((25,80,20),3,(.83,.77,1),target=(0,0,-35),sun=True)
    shoot('section',(34,80,47),(0,24,-34),70,1510,1770,True,.12)
if __name__=='__main__':
    try:
        if set(SHOTS)&{'hero','plaza','eye'}: outside()
        if set(SHOTS)&{'cave','section','hall','library','oracle'}: inside()
    except Exception:
        log(traceback.format_exc())
        raise

