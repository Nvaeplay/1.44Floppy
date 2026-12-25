"""A1 • Blender 4.5 headless. Build and photograph the exported GLBs.
Only load definitions from the A scripts. Never invoke either script's entry point.
Set A1_MODE to build or plate to run a single stage. Default runs both.
"""
import ast
import json
import os
import struct
import subprocess
import traceback
from math import sin, cos, tau, pi, radians
from pathlib import Path
from types import ModuleType
import bpy
import numpy as np
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME/'cozy_lab/assets/models_v2'
PLATE = GAME.parent/'docs/phase6_ab/ab_01_wizard_and_goblins.png'
WA = GAME/'diorama/assets/models/wizard.glb'
GA = GAME/'province/assets/models/root_goblin.glb'
KINDS = ('scavenger', 'thief', 'aggressive')
WB = OUT/'wizard_v2.glb'
GB = [OUT/f'goblin_{k}_v2.glb' for k in KINDS]


def definitions(path):
    # The goblin source executes immediately on import. Take its declarations up
    # to the first top-level hood() call, excluding process setup and report IO.
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    keep = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and ast.unparse(node) == 'hood()':
            break
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.FunctionDef, ast.ClassDef)):
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Attribute):
                continue
            if isinstance(node, ast.FunctionDef) and node.name in ('log','main','studio','export','shoot'):
                continue
            if isinstance(node, ast.FunctionDef) and node.name == 'paint':
                # Keep the original stroke algorithm, stopping before file output.
                stop = next(i for i,n in enumerate(node.body) if ast.unparse(n)=='files = {}')
                node.body = node.body[:stop] + [ast.parse('return maps').body[0]]
            keep.append(node)
    tree.body = keep
    lib = ModuleType(path.stem)
    lib.__file__, lib.log = str(path), print
    exec(compile(tree,str(path),'exec'),lib.__dict__)
    return lib


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    return scene


def images(prefix, maps):
    result = {}
    for name, colors in maps.items():
        im = bpy.data.images.new(prefix+'_'+name,512,512,alpha=False)
        im.colorspace_settings.name = 'Non-Color' if name in ('normal','orm') else 'sRGB'
        pixels = np.ones((512,512,4),dtype=np.float32)
        c = np.clip(colors,0,1)
        if im.colorspace_settings.name == 'sRGB':
            c = c**1.12  # Blender byte images take encoded colour values.
        pixels[:,:,:3] = c
        im.pixels.foreach_set(pixels.ravel())
        im.update()
        im.pack()
        result[name] = im
    return result


def paint_material(title, maps, glow=0, bump=.42):
    mat = bpy.data.materials.new(title)
    mat.use_nodes = mat.use_backface_culling = True
    tree = mat.node_tree
    bs = tree.nodes['Principled BSDF'].inputs
    link = tree.links.new
    def tex(key):
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = maps[key]
        return node.outputs[0]
    link(tex('albedo'),bs['Base Color'])
    sep = tree.nodes.new('ShaderNodeSeparateColor')
    link(tex('orm'),sep.inputs[0])
    link(sep.outputs[1],bs['Roughness'])
    link(sep.outputs[2],bs['Metallic'])
    group = bpy.data.node_groups.get('glTF Material Output')
    if not group:
        group = bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        group.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    occ = tree.nodes.new('ShaderNodeGroup')
    occ.node_tree = group
    link(sep.outputs[0],occ.inputs[0])
    n = tree.nodes.new('ShaderNodeNormalMap')
    n.inputs['Strength'].default_value = bump
    n.uv_map = 'UVMap'
    link(tex('normal'),n.inputs['Color'])
    link(n.outputs[0],bs['Normal'])
    if glow:
        link(tex('emissive'),bs['Emission Color'])
        bs['Emission Strength'].default_value = glow
    return mat


def doc(path):
    buf = path.read_bytes()
    return json.loads(buf[20:20+struct.unpack_from('<I',buf,12)[0]])


def export(path,original,rig,objects,limits):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [rig]+objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,
        export_yup=True,export_skins=True,export_tangents=True,export_animations=True,
        export_animation_mode='ACTIONS',export_force_sampling=False,
        export_optimize_animation_size=False,export_image_format='AUTO',export_lights=False)
    a,b = doc(original),doc(path)
    def bones(data):
        return [data['nodes'][i] for i in data['skins'][0]['joints']]
    assert bones(a)==bones(b), 'joint order, names, hierarchy or rest transforms changed'
    assert a['nodes'][-1]==b['nodes'][-1], 'rig transform changed'
    assert sorted(c['name'] for c in a['animations'])==sorted(c['name'] for c in b['animations'])
    count = sum(b['accessors'][p['indices']]['count']//3 for m in b['meshes'] for p in m['primitives'])
    print('A1',path.name,count,'triangles',len(b['images']),'images',path.stat().st_size,'bytes')
    assert limits[0]<=count<=limits[1], (path.name,count,limits)


def brocade(g):
    # Dye pools under the ridges. Stitch the celestial chart in UV space, so
    # the moons follow every pleat and cannot float off during the walk cycle.
    v,u = np.indices((512,512))/512
    x = u+.005*np.sin(v*7+u*29)+.003*np.cos(v*15-u*44)
    q = .46+.20*v+.12*np.sin(13*tau*x)+.07*np.sin(27*tau*x+v*10)
    q += .026*np.sin(92*tau*x+v*26)+.02*np.cos(123*tau*x-v*8)
    q += np.random.default_rng(71).normal(0,.016,q.shape)
    def dye(q,c1,c2,c3):
        t = np.clip(q,0,1)[...,None]*2
        a,b,c = map(g.rgb,(c1,c2,c3))
        return a+(b-a)*np.minimum(t,1)+(c-b)*np.maximum(t-1,0)
    base = dye(q,'1c103d','563092','af71dc')
    ink = np.zeros_like(q)
    def fill(d):
        np.maximum(ink,np.clip(.5-d*420,0,1),out=ink)
    for at in (.165,.50,.835):
        xx,yy = (u-at)*2.05, v-(.39 if at==.5 else .355)
        r = .155 if at==.5 else .095
        fill(np.maximum(np.hypot(xx,yy)-r,r*.90-np.hypot(xx-.48*r,yy-.26*r)))
    for i in range(17):
        for row in range(3):
            at = (i+.48*(row%2))/17
            height = .14+row*.186+.039*sin(i*2.76+row)
            if row==1 and any(abs(at-k)<.075 for k in (.165,.5,.835)):
                continue
            if row==2 and abs(at-.5)<.069:
                continue
            size = .026+.017*(i%3==0)+.009*(row==0)
            dx,dy = abs(u-at)*2.28,abs(v-height)
            fill(((dx/size)**.64+(dy/size)**.64-1)*size)
    for h,width in ((.035,.006),(.084,.0035)):
        fill(abs(v-h)-width)
    fill(abs(v-.060-.015*np.cos(tau*u*32))-.003)
    metal = dye(.54+.18*np.cos(u*780+v*280)+.15*np.sin(v*22),'a3481b','ffbd45','fff3a7')
    col = base+(metal-base)*ink[...,None]
    dy,dx = np.gradient(q+.8*ink)
    n = np.stack((-dx,-dy,np.ones_like(q)*.55),-1)
    return images('AstralSilk',dict(albedo=col,normal=.5+.5*n/np.linalg.norm(n,axis=-1,keepdims=True),
        orm=np.stack((.86+.14*q,.81-.41*ink,.43*ink),-1)))


def wizard():
    clean()
    w = definitions(GAME/'diorama/tools/blender/build_wizard.py')
    g = definitions(GAME/'province/tools/blender/build_root_goblin.py')
    w.CLOAK_COLS = 60
    w.FOLDS = [(a,d,width*1.09,depth*1.39,top*1.07) for a,d,width,depth,top in w.FOLDS]
    w.cloth_uv = lambda s,t:(s,.62+.36*t)
    cape = w.build_cloak()
    hat = w.build_hat()
    # Broad band of oxblood velvet behind the raised braid.
    band=set()
    for f in hat.data.polygons:
        if f.material_index==w.GOLD:
            f.material_index=9
            band.update(f.vertices)
    for index in band:
        q=hat.data.vertices[index].co
        q.x*=.932
        q.y=q.y*.932+.009
        q.z+=.064
    part = w.Part('Filigree')
    def tube(path,radius,slot,bone,n=5,axis=(0,-1,0)):
        r = radius if isinstance(radius,list) else [radius]*len(path)
        part.loft(w.tube_rings(path,r,n,start=V(axis)),w.only(bone),slot,lambda s,t,k:(s,t))
    for phase in (0,pi):
        braid=[]
        for i in range(65):
            a=tau*i/64
            k=1.085+.165*sin(a*10+phase)
            braid.append(w.hat_ring(k,64,.018+.004*cos(10*a+phase))[i%64])
        tube(braid,.0085,w.GOLD,'Head',4)
    def buckle(x,z):
        return (x,-.166+.15*(z-.9)+x*x*2,z+.065)
    tube([buckle(x,z) for x,z in [(-.046,.879),(-.046,.935),(.046,.935),(.046,.879),(-.046,.879)]],
         .009,w.GOLD,'Head',6)
    tube([buckle(-.048,.907),(-.005,-.177,.972),buckle(.013,.907)],[.006,.007,.002],w.GOLD,'Head')
    for j,(r,z,slot) in enumerate(((.2,.633,10),(.186,.658,w.LINING),(.219,.621,w.GOLD))):
        loop = [w.around(a,r+.009*sin(3*a),z+.057*(1-cos(a))+.021*sin(2*a+(j%2))) for a in (pi+i*tau/24 for i in range(25))]
        # Transport a radial frame around the closed scarf wraps.
        rows=[]
        for i,centre in enumerate(loop):
            a=pi+i*tau/24
            radius=.006 if j==2 else .024
            rows.append([centre+w.around(a,radius*cos(angle),radius*sin(angle))
                         for angle in (-k*tau/6 for k in range(6))])
        part.loft(rows,w.only('Pelvis_Cloak'),slot,lambda s,t,k:(s,t))
    # Turn the cloth under a raised gilt hem, weighted to the exact boot blend.
    gap=w.cloak_gap(0)
    rows=[[w.cloak_point(t,gap+(tau-2*gap)*j/60,inset) for j in range(61)]
          for t,inset in ((0,.005),(.006,-.008),(.025,-.005),(.03,.003))]
    part.loft(rows,w.cloak_weights,w.GOLD,closed=False)
    foot=V((w.HAND.x,w.HAND.y,0))
    def shaft(k):
        return foot+w.spline(w.STAFF_SPINE,k)
    for j in range(9):
        k=3.07+j*.222
        tube([shaft(k-.076),shaft(k),shaft(k+.078)],[.03,.034,.031] if j in (3,4,5) else [.036,.044,.038],
             w.GOLD if j in (0,8) else 9,'Staff',10)
    for j in range(3):
        vine=[shaft(k)+w.around(k*1.02+j*tau/3,.031+.004*cos(k*5)) for k in (i*7/22 for i in range(23))]
        vine[0].z=.026
        tube(vine,[.002]+[.002 if .51<q.z<.69 else .007 for q in vine[1:-1]]+[.003],11,'Staff',4)
    for j in range(4):
        tube([foot+w.around(j*pi/2+.25+t*.64,r,z) for t,(r,z) in enumerate(
            ((.046,1.04),(.092,1.10),(.103,1.19),(.095,1.25),(.056,1.316),(.021,1.35)))],
            [.011,.009,.006,.007,.009,.003],w.GOLD,'Staff',5)
    at=foot+V((0,0,w.CRYSTAL_Z))
    rings=[[at+V((0,0,-.158))]]
    for k,(z,r) in enumerate(((-.058,.067),(-.016,.086),(.042,.076),(.105,.045))):
        rings.append([at+w.around(i*tau/8+k*.28,r,z) for i in range(8)])
    part.loft(rings+[[at+V((0,0,.158))]],w.only('Staff'),w.CRYSTAL,lambda s,t,i:(s,t),soft=False)
    clasp=w.build_clasp()
    for vertex in clasp.data.vertices:
        vertex.co.y-=.05
        vertex.co.z-=.013
    parts=[cape,w.build_cowl(),clasp,hat,w.build_face(),w.build_arms(),
           w.build_left_hand(),*w.build_boots(),w.build_staff(),part.finish()]
    g.inks[g.THREAD]=('7b3741','ca8070','ffd39e')
    g.inks[g.ICE]=('04439b','00cfe9','ceffff')
    g.inks[g.CLOTH]=('121236','147486','5ee3cb')
    g.inks[g.GOLD]=('813a19','f1aa34','fff6a4')
    maps=images('Solstice',g.paint())
    silk=paint_material('Cloak',brocade(g))
    trim=paint_material('Antique brass and leather',maps)
    light=paint_material('Crystal',maps,1.42)
    eyes=paint_material('Eye',maps,1.42)
    slots=[None,g.GOLD,g.PLUM,g.VOID,g.THREAD,g.EYE,g.BARK,g.ICE,g.BELT,g.HIDE,g.CLOTH,g.SAP]
    obj=w.assemble(parts,[silk,trim,light,eyes])
    uv=obj.data.uv_layers.active.data
    for f in obj.data.polygons:
        idx=f.material_index
        if idx==0:
            continue
        tile=slots[idx]
        coords=[uv[i].uv.copy() for i in f.loop_indices]
        for i,(s,t) in zip(f.loop_indices,coords):
            if idx in (w.EYE,w.FACE,w.SKIN):
                s,t=.5,.5
            elif idx==w.WOOD:
                t/=5
            uv[i].uv=((128*(tile%4)+6+115*s)/512,(128*(tile//4)+6+115*t)/512)
        f.material_index=3 if idx==w.EYE else 2 if idx==w.CRYSTAL else 1
    rig=w.build_rig(obj)
    w.animate(rig,obj)
    w.rest(rig)
    export(WB,WA,rig,[obj],(4000,7500))


def run():
    import contextlib
    with (HERE/'check_a1.log').open('w',encoding='utf8',buffering=1) as stream, contextlib.redirect_stdout(stream):
        try:
            print('Blender',bpy.app.version_string)
            mode=os.getenv('A1_MODE','both')
            if mode in ('wizard','build','both','wizard_plate'):
                wizard()
            if mode in ('goblins','build','both'):
                for kind,path in zip(KINDS,GB):
                    goblin(kind,path)
            if mode in ('plate','both','wizard_plate'):
                plate()
            print('A1 complete')
        except Exception:
            traceback.print_exc(file=stream)
            raise



def goblin(kind,path):
    clean()
    g=definitions(GAME/'province/tools/blender/build_root_goblin.py')
    scav,thief,raid=[kind==k for k in KINDS]
    B,S,D,V0,P,F,M,L,H,G,J,E,C,T,I,Y=range(16)
    h,p,b,t='Head','Pelvis','Spine','HoodTip'
    twig,oval,sweep,leaf=g.twig,g.oval,g.sweep,g.leaf
    def swatch(slot,colors):
        g.inks[slot]=tuple(colors.split())
    if scav:
        swatch(C,'1a2524 476b37 bacc68')
        swatch(P,'12272b 2f694b 8fb74d')
        swatch(F,'2a341b 789538 f5c04a')
        swatch(M,'10292a 377741 99bc40')
        swatch(L,'293422 8aa942 e8e977')
        swatch(E,'ee5307 ffb317 fff8af')
        swatch(H,'492021 ab5231 f1ac5c')
    elif thief:
        swatch(B,'101122 35223c 855563')
        swatch(S,'251328 704356 b87376')
        swatch(C,'0b0c26 2a1e5d 7154ba')
        swatch(P,'100d29 392077 7b51bd')
        swatch(F,'200f3f 7546aa cca4f2')
        swatch(Y,'30304d 91abc6 e8f9ff')
        swatch(E,'0062cd 08edff d0ffff')
        swatch(J,'3e1a8c 8535fa f8ceff')
    else:
        swatch(B,'220c18 693532 b36042')
        swatch(S,'3a1822 a85943 f3a467')
        swatch(C,'270c1c a21126 f2523a')
        swatch(P,'220b1d 780f20 dc4026')
        swatch(F,'3f111e c73322 ff8544')
        swatch(E,'aa0b04 ff3706 ffd348')
        swatch(Y,'4e3026 dbb27c fff0c0')
        swatch(M,'0e0b1a 43414c 858593')
        swatch(L,'393044 a8a9ad fcf9ee')
    # Retain the same plantar contact points and articulation along each finger.
    g.limbs()
    for co,weights in zip(g.body.verts,g.body.weights):
        if co.z>304:
            if raid:
                co.x*=1+.21*min(1,(co.z-304)/122)
                co.y=co.y*1.25+12
            elif thief:
                co.x*=.87
                co.y-=24
                co.z-=24
            elif scav and any('Hand' in name for name in weights):
                co.y-=14
        if raid and weights.get('Hand_R')==1 and co.z<331:
            # Curl the four fingers round the haft instead of leaving a splayed hand.
            turn=max(0,min(1,(329-co.z)/137))
            co.y+=73*turn**3-10*sin(pi*turn)
            co.z+=76*turn**2
            co.x+=(co.x+350)*(-.19*turn)
    limb_end=len(g.body.verts)
    g.costume()
    if thief:
        for i in range(limb_end,len(g.body.verts)):
            q=g.body.verts[i]
            if q.z>374:
                q.x*=.84
                q.y-=.28*(q.z-374)
    if not thief:
        g.treasure()
    else:
        # The entire sack, including its drawstring and coins, is one toggle.
        loot=g.relic
        def sack(ink,points,widths,n=10):
            sweep(ink,'Relic',points,widths,n,flat=.73,grain=.055,mesh=loot)
        sack(P,[(0,-287,301),(0,-287,310),(0,-288,350),(0,-286,405),
                (12,-285,462),(10,-281,485),(-3,-275,523)],[53,94,116,108,63,39,75],12)
        sack(G,[(9,-281,471),(10,-281,483),(10,-281,493)],[49,52,43])
        for x in (-26,16,41):
            oval(G,'Relic',(x,-292,516+8*cos(x)),(20,11,21),7,4,g.rot(10,x,x),loot)
        for s in (-1,1):
            twig(G,'Relic',[(8,-317,483),(s*36,-328,467),(s*38,-359,416)],[6,5,3],5,loot)
        sack(J,[(0,-368,342),(0,-371,394),(0,-368,438)],[2,48,3],5)
        oval(I,'Relic',(0,-404,394),(11,5,18),5,3,mesh=loot)

    # Cut the opening like a heart, then fold it back into the eye sockets.
    width=211 if raid else (160 if thief else 182)
    high=664 if scav else (625 if thief else 637)
    lip=H if scav else (F if thief else T)
    shell=B if scav else C
    border=[]
    for j in range(24):
        a=tau*j/24
        border.append(V((width*sin(a)*(1-.09*cos(a)),
                        -275-42*cos(a)+18*abs(sin(a)),
                        high+143*cos(a)-24*abs(sin(2*a))+14*cos(3*a))))
    rows=[]
    for y,z,w in [(-204,0,.62),(-278,0,.91),(-291,0,.99),(-266,0,1.09),(-203,25,1.15),
                  (-125,54,1.09),(-53,69,.96),(16,81,.74),(51,90,.35),(56,90,.04)]:
        rows.append([(q.x*w,y+(q.y+275)*max(0,1-abs(y+275)/156),high+z+(q.z-high)*w)
                     for q in border])
    g.body.loft(rows,lambda k,j: V0 if k<3 else lip if k==3 else shell,h)
    oval(V0,h,(0,-225,high),(width*.84,70,132),14,7)
    for s in (-1,1):
        def side(*points):
            return [(s*x,y,z) for x,y,z in points]
        # Fold the auricle inward around a warm inner cartilaginous ridge.
        reach=393 if scav else (298 if thief else 343)
        ear_tip=high+(235 if scav else (191 if thief else 99))
        ear=[(width*.72,-166,high+11),(width,-197,high-3),(reach*.75,-163,high+42),
             (reach*.93,-111,ear_tip-68),(reach,-86,ear_tip),(reach*.74,-141,high+134),
             (width,-170,high+102),(width*.74,-164,high+83)]
        centre=V(((width+reach)*.44,-143,high+77))
        rows=[]
        for f,dep in ((.14,26),(.96,16),(1,-5),(.75,-16),(.25,1)):
            pts=[centre+(V(x)-centre)*f+V((0,dep,0)) for x in ear]
            rows.append(side(*pts))
        g.body.loft(rows,lambda k,j: D if k==4 else S if k==3 else B,h)
        twig(S,h,side((width*.89,-195,high+26),(width*1.19,-199,high+42),
                      (reach*.8,-169,ear_tip-79)),[8,13,1])
        if s<0 or thief:
            x=width*1.19
            twig(G,h,side(*[(x+16*cos(a),-192,high+4+23*sin(a)) for a in (tau*j/9 for j in range(10))]),[5]*10,4)
        # Graphic eyes. The scavenger has open wide pupils, the other two squint.
        x=width*.34
        slant=5 if scav else (24 if thief else 32)
        oval(V0,h,(s*x,-285,high+12),(54,22,47),9,5,g.rot(0,-s*slant,s*10))
        oval(E,h,(s*x,-303,high+10),(30 if scav else 36,14,33 if scav else 16),
             9,5,g.rot(0,-s*slant,s*11),g.glow)
        if scav:
            oval(E,h,(s*x-6,-318,high+23),(7,4,8),5,3,mesh=g.glow)
        twig(D,h,side((8,-293,high+36),(x*.78,-312,high+(55 if scav else 29)),
             (x*1.42,-298,high+59),(width*.72,-278,high+58)),[6,14,14,3],6)
        twig(lip,h,[(q.x*s,q.y-26,q.z+4) for q in border[:7]],[13,17,19,14,18,12,3],6)
        if raid:
            # Vermilion slashes and ivory strokes across the outer brow.
            for j in range(3):
                x=79+j*19
                twig(Y if j==0 else F,h,side((x,-320+j*3,high+77-j*4),
                     (x-6,-323+j*2,high+61-j*5),(x-18,-318+j*2,high+36-j*6)),[4,8,1],4)
            twig(Y,h,side((79,-295,high-93),(86,-319,high-72),(81,-326,high-42)),[14,11,1],6)
        elif scav:
            twig(S,h,side((36,-280,high-38),(81,-281,high-47),(130,-268,high-17)),[6,13,4])
    if thief:
        for i in range(3):
            pts=[(width*.92*sin(a),-224-111*cos(a),
                  high-18-i*32-47*cos(a)+28*abs(sin(a))+.11*width*sin(a)) for a in np.linspace(-1.62,1.62,13)]
            sweep(P if i!=1 else C,h,pts,[19]+[32]*11+[19],6,axis=(0,0,1),flat=.52)
        twig(F,h,[(-115,-293,606),(-69,-334,595),(0,-354,578),(62,-336,601),(125,-293,627)],[2,6,7,5,2])
    else:
        sweep(S if scav else D,h,[(0,-279,high+24),(-3,-305,high-6),(0,-333,high-27),
              (8,-354,high-64),(4,-353,high-91)],[12,29,34,21,2],8,grain=.09)
    # Distinct profiles above the same animated hood joint.
    if scav:
        sweep(B,[h,h,g.blend(h,t,.7),t,t,t,t],[(0,-174,776),(0,-122,829),(-28,-63,881),
              (-47,7,912),(-60,63,939),(-43,99,980),(-26,118,1013)],[128,107,72,45,32,20,4],9,grain=.15)
        for s in (-1,1):
            twig(S,h,side((6,-341,823),(62,-286,834),(119,-222,829),(153,-158,814)),[4,19,16,2])
            leaf(L,t,(-51,55,937),(s*119,84,1026 if s>0 else 971),49,(s*.3,-1,1))
            for j in range(5):
                leaf((M,L,P)[j%3],h,(-9,-54,922),(s*(91+29*j),-325+71*j,803-17*j),54,(s*.5,-.7,1))
            leaf(M,h,(s*125,-233,782),(s*196,-283,593),38,(s,-1,.3))
            for j in range(3):
                oval(H,h,(s*(117+j*16),-266+j*16,high+142-j*7),(15,14,16),6,4)
    elif thief:
        sweep(C,[h,h,g.blend(h,t,.6),t,t,t,t,t],
              [(0,-167,718),(0,-146,771),(18,-109,825),(54,-49,880),(102,28,900),
               (145,96,875),(183,161,807),(187,185,739)],[131,124,102,70,52,37,23,3],12,flat=.82)
        twig(F,t,[(0,-183,849),(48,-89,906),(100,10,939),(164,123,881),(186,175,753)],[2,8,9,6,1])
        oval(G,t,(187,185,738),(16,16,25),6,4)
        for s in (-1,1):
            twig(P,h,side((20,-306,775),(114,-260,769),(167,-168,747),(155,-57,698)),[2,21,26,4],7)
    else:
        sweep(C,[h,h,g.blend(h,t,.6),t,t,t],[(0,-142,717),(0,-89,781),(0,-36,836),
              (0,46,861),(0,138,846),(0,210,790)],[173,157,107,74,45,4],11,flat=.77,grain=.08)
        for s in (-1,1):
            sweep(Y,h,side((141,-139,789),(192,-127,822),(222,-121,873),(233,-136,949)),[44,35,23,1],7)
            sweep(T,h,side((140,-139,786),(163,-134,803),(179,-130,815)),[51,52,44],8)
        for j in range(3):
            twig(F,t,[(0,-125+j*75,827),(0,-77+j*75,911),(0,1+j*75,937-j*12)],[29,30,3],6)
    for j in range(16 if scav else 10):
        a=(j/(15 if scav else 9)-.5)*4.58
        x,y=sin(a),cos(a)
        r=(343 if scav else (246 if thief else 331))+36*y
        weights=[b,g.blend(b,'MantleTail',.46)]+['MantleTail']*3 if y>.06 else b
        ink=(M,P,L,M,F)[j%5] if scav else (C,P,P)[j%3]
        leaf(ink,weights,(x*48,y*30-48,610),(x*r,r*y,409-56*y+31*sin(j*5)),62,(x*.6,y*.6,1),scav)
    for s in (-1,1):
        if scav:
            for j in range(5):
                leaf((M,P,L)[j%3],b,(s*95,-41,618),(s*(169+j*29),-197+j*65,471+31*sin(j*4)),49,(s,-.4,1))
        elif thief:
            leaf(P,b,(s*71,-49,577),(s*216,-162,412),54,(s,-1,.4))
            for j in range(2):
                twig(H if j==0 else G,p,side((24,-141,341+j*17),(82,-111,343+j*17),(148,-21,360+j*17)),[6,8,5])
        else:
            shoulder='Shoulder_L' if s>0 else 'Shoulder_R'
            for j in range(2):
                rows=[]
                for z,r in ((-58,.97),(-42,1.06),(-22,1.04),(32,.76),(54,.29)):
                    rows.append(side(*[(230+j*41+113*r*cos(a),-22+127*r*sin(a),
                          550-j*75+z-(24 if z<0 and k%3==0 else 0)-19*cos(a))
                          for k,a in enumerate(np.arange(12)*tau/12)]))
                g.body.loft(rows,lambda k,i:G if k==1 else T if k==2 else H,shoulder)
            for j in range(3):
                twig(Y,shoulder,side((217+j*37,-34,578),(241+j*45,-49,623-j*11),
                      (259+j*57,-56,680-j*23)),[25,18,1],6)
                oval(G,shoulder,(s*(190+39*j),-143,548-j*9),(10,9,10),5,3)
            oval(B,shoulder,(s*283,16,447),(67,65,95),9,5)
            sweep(T,shoulder,side((304,13,408),(341,-14,402),(372,-53,389)),[47,52,44],8)
    if scav:
        # Flax cord in a figure eight over the flap. Lantern hangs on the far hip.
        for s in (-1,1):
            twig(Y,p,[(-233,-92,320+s*25),(-194,-151,306),(-141,-186,320-s*25)],[4,6,4])
            twig(Y,p,[(-195,-154,316),(-184+s*21,-175,329),(-185+s*23,-175,310),
                      (-194,-159,315),(-191+s*14,-167,264)],[4,4,4,5,2],4)
        twig(T,p,[(91,-86,366),(161,-143,363),(189,-178,337),(200,-199,302)],[12,9,6,4])
        for z,r in ((297,43),(207,41)):
            sweep(G,p,[(200,-199,z-9),(200,-199,z),(200,-199,z+19)],[r,r+7,17],6)
        sweep(E,p,[(200,-199,209),(200,-199,241),(200,-199,286)],[28,37,30],6,mesh=g.glow)
        for j in range(4):
            x,y=200+39*cos(j*pi/2),-199+39*sin(j*pi/2)
            twig(T,p,[(x,y,208),(x,y,294)],[4,4],4)
    elif thief:
        oval(H,p,(132,-109,306),(65,49,67),9,6)
        for j in range(3):
            oval(G,p,(105+j*20,-139,363+5*sin(j)),(15,7,17),6,4)
            x=97+j*22
            twig(Y,p,[(x,-152,331),(x+15,-158,392),(x+27,-157,420+j*8),(x+16,-155,424+j*8)],[5,4,4,2],5)
        twig(T,p,[(76,-139,345),(134,-161,331),(184,-123,342)],[6,9,4])
        for s in (-1,1):
            for j in range(3):
                twig(H,'Shoulder_L' if s>0 else 'Shoulder_R',side((237+j*13,-48-j*18,375),
                     (247+j*13,-62-j*18,369)),[38,36],8)
    else:
        cleaver(g)
    rig=g.skeleton()
    maps=g.paint()
    if raid:
        maps['orm'][128:256,256:,1:]=(.36,.73)
    art=images(kind,maps)
    objs=[mesh.finish(rig,paint_material(mesh.name+'Paint',art,intensity))
          for mesh,intensity in zip((g.body,g.glow,g.relic),(0,2.15 if raid else 1.75,1.32))]
    g.anchors={bone:[q for q,w in zip(g.body.verts,g.body.weights) if w=={bone:1}] for bone in g.joints}
    g.animate(rig)
    export(path,GA,rig,objs,(5500,8500) if raid else (5000,8000))


def cleaver(g):
    # Riveted slab with a broken, bright bevel. A curved bone runs down the spine.
    hand='Hand_R'
    def at(u,v,d=0):
        return (-350-.71*u+.704*v,-224+d,.704*u+.71*v+301)
    def rod(ink,pts,r,n=6):
        g.twig(ink,hand,[at(*a) for a in pts],r,n)
    rod(g.BELT,[(-92,0),(-32,0),(105,0),(173,0)],[24,19,23,26],8)
    for u in (-85,92,124):
        rod(g.GOLD,[(u,0),(u+13,0)],[26,28],8)
    rod(g.THREAD,[(117,-66),(105,-22),(117,33),(156,76)],[3,21,18,2])
    outline=[(129,-26),(186,-57),(199,-42),(211,-68),(307,-88),(351,-120),
             (335,-48),(314,-37),(337,-29),(362,70),(303,44),(211,34),(144,41)]
    rings=[]
    for d,r in ((21,.79),(17,.91),(0,1),(-17,.91),(-21,.79)):
        rings.append([at(237+(u-237)*r,-14+(v+14)*r,d) for u,v in outline])
    g.body.loft(rings,lambda k,j:g.LIME if k in (2,3) and j<10 else g.MOSS,hand)
    rod(g.THREAD,[(122,30,-19),(208,27,-19),(303,41,-19),(357,69,-19)],[10,19,11,2])
    for u in (166,228,292):
        g.oval(g.GOLD,hand,at(u,6,-23),(10,8,10),6,4)
    for j in range(3):
        rod(g.SHADE,[(213+j*24,-8,-22),(206+j*24,-34,-23)],[5,1],4)




def plate():
    PLATE.parent.mkdir(parents=True,exist_ok=True)
    frames = bytearray()
    for i,path in enumerate([WA,WB,WA,WB,GA,*GB]):
        scene=clean()
        bpy.ops.import_scene.gltf(filepath=str(path))
        for obj in list(scene.objects):
            if obj.name=='GoblinRelic':
                obj.hide_render=path!=GB[1]
            if obj.name=='GoblinGlow':
                obj.visible_shadow=False
            if obj.type=='ARMATURE':
                obj.data.pose_position='REST'
        scene.render.engine='CYCLES'
        scene.cycles.device='CPU'
        scene.cycles.samples=int(os.getenv('A1_SAMPLES','16'))
        scene.cycles.use_denoising=True
        scene.cycles.max_bounces=4
        scene.render.resolution_x=672
        scene.render.resolution_y=784 if i<4 else 644
        scene.render.resolution_percentage=100
        scene.view_settings.view_transform='AgX'
        scene.view_settings.look='AgX - Medium High Contrast'
        scene.view_settings.exposure=.45
        scene.world=bpy.data.worlds.new('Dusk')
        scene.world.color=(.23,.22,.37)
        bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.0008))
        floor=bpy.context.object
        mat=bpy.data.materials.new('Indigo slate')
        mat.diffuse_color=(.061,.056,.108,1)
        mat.roughness=1
        floor.data.materials.append(mat)
        cam=bpy.data.objects.new('Ortho',bpy.data.cameras.new('Ortho'))
        cam.data.type='ORTHO'
        cam.data.ortho_scale=max(scene.render.resolution_x,scene.render.resolution_y)/471
        scene.collection.objects.link(cam)
        scene.camera=cam
        angle=15 if i not in (2,3) else 195
        focus=V((-.069 if i<4 else -.073,-.055,.681 if i<4 else .539))
        def place(o,a,e,d):
            a,e=radians(a+angle),radians(e)
            v=V((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
            o.location=focus+v*d
            o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
        place(cam,0,9,6)
        for a,e,d,energy,color,size in [(-49,44,2.55,109,(1,.725,.45),1.65),
                        (130,39,2.25,153,(.31,.65,1),1.21),(34,18,2.5,54,(.71,.62,1),2.1)]:
            l=bpy.data.objects.new('Softbox',bpy.data.lights.new('Studio','AREA'))
            scene.collection.objects.link(l)
            l.data.energy,l.data.size,l.data.color=energy,size,color
            place(l,a,e,d)
        scene.render.image_settings.file_format='PNG'
        scene.render.image_settings.color_mode='RGB'
        bpy.ops.render.render()
        # Reuse the designated sheet path as the single render buffer.
        bpy.data.images['Render Result'].save_render(filepath=str(PLATE),scene=scene)
        frame=PLATE.read_bytes()
        frames.extend(struct.pack('<I',len(frame))+frame)
        print('Frame',i,path.name)
    result=subprocess.run(['py',str(HERE/'stitch_ab_01.py')],input=frames,capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors='replace'))


run()
