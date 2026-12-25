"""West Bank kit. Run through run_blender.ps1, then stitch_west_dressing.py.
Geometry in Godot metres (+Y up, +Z front). Each loft is a closed shell.
Preview paint is attached only after all nine texture-free exports.
"""
import math
from math import sin, cos, pi, tau, radians
import os
from pathlib import Path
import random
import traceback

import bpy
import bmesh
from mathutils import Vector as V, Matrix

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[1] / "assets"
MODELS = ASSETS / "models"
PANELS = MODELS / "previews"
TEXTURES = ASSETS / "textures"
REPORT = HERE / "west_dressing_report.txt"
WOOD, PLANK, BOG, LEAF = "PM_DarkWood", "PM_PlankWood", "PM_BogFoliage", "PM_JungleFoliage"
STONE, TRIM, SLATE = "PM_AmethystStone", "PM_TrimStone", "PM_SlateRoof"
IRON, GOLD, AMBER, CRYSTAL = "PM_Iron", "PM_Gold", "PM_AmberGlow", "PM_Crystal"
MATERIALS = {
    WOOD: ("#4D2442", 0, .92, 0, "p_bark_wood"),
    PLANK: ("#5C3E4A", 0, .86, 0, "p_plank_wood"),
    BOG: ("#49347A", 0, .86, 0, "p_bog_foliage"),
    LEAF: ("#9E29E8", 0, .82, 0, "p_violet_foliage"),
    STONE: ("#543987", 0, .92, 0, "p_amethyst_stone"),
    TRIM: ("#7560A6", 0, .80, 0, "p_trim_stone"),
    SLATE: ("#4A2C84", 0, .68, 0, "p_slate_roof"),
    IRON: ("#221638", .55, .55, 0, None),
    GOLD: ("#E8A828", .65, .42, 0, None),
    AMBER: ("#FFC828", 0, .60, 2, None),
    CRYSTAL: ("#24C8FF", 0, .20, 1.6, None),
}
X, UP, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
lines = []
shells = []


def log(line):
    lines.append(str(line))
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def to_blender(p):
    return p[0], -p[2], p[1]


def radial(a):
    return cos(a)*X + sin(a)*Z


def loft(mat, rings):
    """Join sections with consistent winding. Either end can terminate in a tip."""
    verts, faces, prev = [], [], []
    for ring in rings:
        row = list(range(len(verts), len(verts)+len(ring)))
        verts.extend(V(v) for v in ring)
        if prev:
            n = max(len(prev), len(row))
            for i in range(n):
                face = [prev[i % len(prev)], prev[(i+1) % len(prev)],
                        row[(i+1) % len(row)], row[i % len(row)]]
                faces.append(list(dict.fromkeys(face)))
        elif len(row) > 1:
            faces.append(row[::-1])
        prev = row
    if len(prev) > 1:
        faces.append(prev)
    shells.append((mat, verts, faces))


def lathe(mat, center, profile, n=8, aspect=1, angle=pi/8, rot=None):
    rings = []
    for h, r in profile:
        pts = [V((r*cos(a), h, r*aspect*sin(a))) for a in
               [angle + tau*i/n for i in range(n if r else 1)]]
        rings.append([V(center) + (rot @ v if rot else v) for v in pts])
    loft(mat, rings)


def box(mat, c, size, bevel=0, rot=None):
    x, y, z = V(size)*.5
    b = bevel
    corners = [(-x+b,-z),(x-b,-z),(x,-z+b),(x,z-b),(x-b,z),(-x+b,z),(-x,z-b),(-x,-z+b)] if b else [
        (-x,-z),(x,-z),(x,z),(-x,z)]
    def at(u, h, v):
        p = V((u,h,v))
        return V(c) + (rot @ p if rot else p)
    loft(mat, [[at(u,h,v) for u,v in corners] for h in (-y,y)])


def rot(axis, deg):
    return Matrix.Rotation(radians(deg), 3, axis)


def beam(mat, a, b, w, d=None, bevel=0):
    a, b = V(a), V(b)
    box(mat, (a+b)/2, (w,(b-a).length,d or w), bevel, UP.rotation_difference(b-a).to_matrix())


def limb(mat, points, radii, n=6, twist=0):
    path = list(map(V, points))
    rings = []
    u = None
    for j, (p,r) in enumerate(zip(path,radii)):
        t = (path[min(j+1,len(path)-1)] - path[max(0,j-1)]).normalized()
        u = (u - t*t.dot(u)).normalized() if u is not None else t.orthogonal().normalized()
        v = t.cross(u)
        angles = [tau*i/n + twist*j for i in range(n)]
        rings.append([p + r*(cos(a)*u + sin(a)*v) for a in angles] if r else [p])
    loft(mat, rings)


def leaf(mat, start, mid, tip, side, width, depth):
    """Solid four-ridged lance with a swept tip."""
    normal = (V(tip)-V(start)).cross(side).normalized()
    m = V(mid)
    loft(mat, [[start], [m+side*width, m+normal*depth, m-side*width, m-normal*depth], [tip]])


def tuft(c, radius, h, mat=BOG, n=6):
    lathe(mat, c, [(-h*.55,radius*.7), (0,radius), (h*.70,radius*.59)], n, .79)


def fern():
    tuft((0,.016,0), .24, .17, LEAF, 7)
    # Five combs of paired pinnae, interleaved with a crown of broader blades.
    for j in range(5):
        a = j*tau/5+.14
        u, v = radial(a), radial(a+pi/2)
        length = [.71,.63,.72,.66,.62][j]
        def spine(t):
            return u*(length*t) + UP*(.04 + (.43+.045*(j%3))*sin(t*2.63)) + v*(.09*t*t)
        steps = (0,.32,.62,.86,1)
        midrib = [spine(t) for t in steps]
        limb(LEAF,midrib,[.028,.023,.019,.012,0],3)
        def attach(t):
            k = next(i for i in range(4) if t <= steps[i+1])
            return midrib[k].lerp(midrib[k+1],(t-steps[k])/(steps[k+1]-steps[k]))
        for i,t in enumerate((.31,.49,.66,.8)):
            for sign in (-1,1):
                p = attach(t)
                direction = (u*.74 + v*sign*.78).normalized()
                tip = spine(t+.22) + v*sign*(.19-.026*i) - UP*.053
                leaf(LEAF,p,(p+tip)/2+UP*.048,tip,direction.cross(UP),.063-.009*i,.024)
        leaf(LEAF,attach(.79),spine(.96),spine(1.09),v,.058,.022)
    for j in range(11):
        a = j*2.4
        u,v = radial(a),radial(a+pi/2)
        h = .68-.044*j
        leaf(LEAF, UP*.035, u*(.09+.02*j)+UP*h*.75, u*(.16+.04*j)+UP*h, v,.09,.038)


def reeds():
    tuft((0,-.01,0),.41,.22,BOG,9)
    for j in range(5):
        a = j*2.4
        u = radial(a)
        h = [1.4,1.12,1.29,1.04,1.22][j]
        head = u*(.11+.055*j)+UP*(h-.26)
        limb(WOOD,[u*.09, head*.53-u*.05, head, head+UP*.26+u*.034], [.022,.017,.016,.007],3)
        limb(WOOD,[head,head+UP*.033+u*.004,head+UP*.189+u*.024,head+UP*.213+u*.028],
             [.027,.047,.042,.019],5)
    rng = random.Random(143)
    for j in range(18):
        a = j*2.4
        u,v = radial(a),radial(a+pi/2)
        r = rng.uniform(.27,.607)
        h = 1.47-1.38*r+rng.uniform(-.16,.14)
        p = u*r*.42
        q = p+UP*h*.52+u*.018
        s = u*r*.79+UP*h*.90+v*.04
        tip = u*r+UP*h+v*rng.uniform(-.14,.14)
        loft(BOG,[[p-v*.032,p+u*.03,p+v*.032],[q-v*.057,q+u*.033,q+v*.057],
                  [s-v*.031,s+u*.024,s+v*.031],[tip]])


    for a,h in [(.22,.71),(-.39,.55),(.74,.44)]:
        u,v = radial(a),radial(a+pi/2)
        leaf(BOG,u*.19,u*.34+UP*h*.66,u*.57+UP*h,v,.062,.027)


def mushrooms():
    tuft((0,.005,0),.34,.15,WOOD,8)
    for j,(x,z,h,r,tilt) in enumerate([(-.045,-.075,.46,.226,-10),(.255,.035,.28,.147,-18),
                                      (-.267,.085,.226,.144,17),(.04,.21,.156,.101,9),
                                      (-.156,.24,.101,.072,18),(.19,-.19,.18,.105,-19)]):
        n = 9 if not j else 7
        top = V((x,h,z))
        turn = rot('Z',tilt) @ rot('X',-14+j*3)
        limb(WOOD, [(x*.68,.018,z*.61),(x*.74+.046,h*.4,z*.86),top],
             [r*.39,r*.31,r*.225],5)
        lathe(STONE,top, [(-.085*r,r),(.51*r,r*.65),(.68*r,r*.24)],n,rot=turn)
        lathe(CRYSTAL,top, [(-.314*r,0),(-.21*r,r*.914),(-.077*r,r*.99)],n,rot=turn)
        for i in range([6,3,3,1,1,1][j]):
            a = i*2.4+.98
            dist = .30+.23*(i%2)
            p = top+turn @ ((radial(a)*dist + UP*(.761-.415*dist))*r)
            spot = turn @ UP.rotation_difference(UP+radial(a)*.48).to_matrix()
            lathe(CRYSTAL,p,[(-r*.069,r*.134),(r*.062,0)],4,rot=spot)


def root():
    path = [(-1.55,-.13,.02),(-1.12,.06,.13),(-.89,.28,.10),(-.60,.46,-.03),
            (-.34,.51,-.18),(-.02,.46,-.16),(.35,.22,.03),(.74,.115,.11),
            (1.08,.12,.03),(1.5,-.12,-.12)]
    limb(WOOD,path,[.07,.17,.223,.245,.225,.21,.185,.14,.104,.045],8,.19)
    for i in range(6):
        side = (-1)**i
        x,y,z = path[i+2]
        d = -1 if i < 3 else 1
        limb(WOOD,[(x,y,z),(x+.10*d,y*.82,z+side*.19),(x+d*.25,y*.43,side*.41),
                   (x+d*.49,.036,side*.515),(x+d*.70,-.12,side*.62)],
             [.138,.11,.073,.048,0],5,.12)
    # A woody runner winds around the arch into a snapped fork.
    limb(WOOD,[(-1,.11,.22),(-.79,.35,.27),(-.6,.54,.15),(-.45,.69,-.05),
               (-.24,.65,-.27),(-.1,.47,-.33),(.21,.22,-.29),(.43,-.1,-.37)],
         [.076,.088,.078,.065,.06,.058,.043,0],5,.18)
    limb(WOOD,[(.07,.35,-.11),(.23,.51,-.14),(.27,.67,-.18),(.43,.78,-.18)],
         [.155,.115,.085,.054],7,.21)
    limb(WOOD,[(.25,.58,-.16),(.15,.69,-.14),(.118,.79,-.09)],[.08,.055,.019],5)
    for x,y,z,r in [(-.82,.493,.045,.17),(-.66,.575,.01,.18),(-.53,.68,-.12,.155),
                    (-.32,.683,-.18,.175),(-.11,.61,-.105,.14),(.54,.293,.07,.15),
                    (.71,.24,.107,.112),(1.01,.194,.045,.098),(-1.13,.156,.153,.14)]:
        tuft((x,y,z),r,r*.66,n=5)
        leaf(BOG,(x,y,z),(x+.04,y-.025,z+r*.76),(x+.092,y-.135,z+r*.96),X,r*.47,.033)


def wall():
    rng = random.Random(728)
    # Staggered courses taper into a left abutment. Broken lancet spans to the east.
    for i, ends in enumerate([[-1.97,-1.01,.015],[-1.94,-1.32,-.57,.01],
                              [-1.92,-.98,.02],[-1.71,-1.15,-.51,.01],
                              [-1.31,-.65,-.02],[-1.03,-.54,-.025],[-.77,-.06]]):
        for a,b in zip(ends,ends[1:]):
            box(STONE,((a+b)/2,-.147+i*.392,rng.uniform(-.048,.04)),
                (b-a-.014,.401,rng.uniform(.54,.66)),.066 if i>=2 else 0,rot('Z',rng.uniform(-1.4,1.4)))
    for x in (-.27,1.53):
        box(TRIM,(x,-.05,0),(.87,.58,.899),.085)
        box(TRIM,(x,.266,0),(.76,.12,.78),.045)
        if x > 0:
            for i in range(2):
                box(STONE,(x,.51+i*.385,0),(.62,.391,.61),0,rot('Y',i*7))
            box(STONE,(x+.05,1.14,-.022),(.49,.153,.49),0,rot('Z',-9))
        else:
            box(STONE,(x,1.012,0),(.56,1.39,.78),.09)
            for z in (-.392,.392):
                box(TRIM,(x,1.03,z),(.16,1.19,.085))
                box(TRIM,(x,1.24,z*1.1),(.25,.25,.08),rot=rot('Z',45))
            box(TRIM,(x,1.67,0),(.72,.209,.88))
            box(TRIM,(x,1.82,0),(.83,.12,.935),.049)
    # Radial wedge stones and raised archivolt.
    for i in range(5):
        a,b = radians(i*13-.12),radians(i*13+13.12)
        for m,inner,outer,d in [(STONE,1.02,1.53,.68+.022*(i%2)),(TRIM,.976,1.114,.763+.019*(i%2))]:
            if i == 4 and m == STONE:
                outer -= .145
            loft(m,[[ (1.015-r*cos(t),1.825+r*sin(t)*.65,z)
                      for t,r in [(a,inner),(a,outer),(b,outer),(b,inner)] ] for z in (-d/2,d/2)])
    for x,z,s in [(-1.76,.424,.193),(-1.38,.45,.141),(.187,.37,.124),(.72,-.16,.19),
                  (1.095,.245,.17),(1.83,.34,.137),(.575,.225,.093),(-1.55,-.35,.214)]:
        tuft((x,.032,z),s,s*1.11,STONE,4)
    for x,y,z,r in [(-1.619,1.201,.139,.211),(-1.53,1.223,.23,.145),(-1.19,1.59,.13,.19),
                    (-.84,1.981,.153,.162),(-.83,.047,.315,.237),(.16,.06,.33,.17),
                    (1.42,1.215,.108,.165),(1.41,1.136,.22,.127),(-.49,1.853,.337,.144)]:
        tuft((x,y,z),r,r*.60,n=4)


    # Little hanging lobes extend the crevice moss down onto the dressed stone.
    for x,y,z in [(-1.566,1.224,.313),(-1.13,1.598,.277),(-.503,1.86,.426),(1.42,1.18,.26)]:
        for s in (-1,1):
            leaf(BOG,(x,y,z-.093),(x+.043*s,y-.073,z+.024),
                 (x+.07*s,y-.217+.061*s,z+.043),X,.068,.051)


def shack():
    rng = random.Random(350)
    box(STONE,(0,-.09,-.18),(3.94,.82,2.98),.14)
    box(STONE,(0,.34,-.18),(4.02,.18,3.1),.075)
    box(PLANK,(0,1.50,-.18),(3.58,2.22,2.78))
    loft(PLANK,[ [(-1.81,2.53,z),(1.81,2.53,z),(-.16,4.48,z)] for z in (-1.56,1.20)])
    for side in (-1,1):
        x = side*1.8
        for z in (-1.56,1.21):
            beam(WOOD,(x*.968,.364,z),(x*1.03,2.76,z),.248,.266,.036)
            box(IRON,(x*.98,.672,z),(.278,.20,.301))
        for y in (.536,2.47):
            box(WOOD,(x,y,-.19),(.159,.195,3.12))
        beam(WOOD,(x,.59,-1.53),(x,2.4,-.39),.151)
        beam(WOOD,(x,.56,1.15),(x,2.44,.34),.151)
        box(WOOD,(x,1.57,-.16),(.16,1.96,1.025))
        box(AMBER,(x*1.049,1.58,-.16),(.027,1.045,.732))
        box(WOOD,(x*1.065,1.57,-.16),(.105,1.225,.083))
        for h in (1.028,1.61,2.136):
            box(WOOD,(x*1.062,h,-.16),(.166,.085,1.05))
    for z in (1.26,-1.62):
        box(WOOD,(0,2.54,z),(3.93,.21,.21))
        beam(WOOD,(-.04,2.54,z),(-.16,4.53,z),.202)
        for side in (-1,1):
            beam(WOOD,(side*1.44,2.58,z),(-.1,3.72,z),.143)
            beam(WOOD,(side*1.95,2.38,z),(-.16,4.53,z),.181)
    # Overlapping staggered slate courses, with a gently lifted ridge at both verges.
    for side in (-1,1):
        ridge = V((-.16,4.54,0))
        end = V((side*2.26,2.27,0))
        down = (end-ridge).normalized()
        normal = V((-down.y*side,abs(down.x),0))
        tilt = rot('Z',math.degrees(math.atan2(down.y*side,abs(down.x))))
        box(SLATE,(ridge+end)/2-Z*.15,((end-ridge).length,.132,3.57),rot=tilt)
        for row in range(6):
            for k in range(6):
                t = (row+.5)/6
                z = -1.66+k*.61+(.052 if row%2 else -.016)
                at = ridge.lerp(end,t)+normal*(.139-.008*row+.013*abs(z)**2)+Z*z
                box(SLATE,at,(.62+rng.random()*.039,.088,.595),rot=tilt @ rot('X',rng.uniform(-3,3)))
        for z in (1.68,-2):
            beam(WOOD,end+Z*z+down*.117,ridge+Z*z+normal*.129,.166,.209)
    beam(SLATE,(-.16,4.68,-2.08),(-.16,4.68,1.79),.235,.262,.04)
    for i in range(4):
        box(STONE,(1.24+.022*i,3.45+i*.332,-.789),(.555,.341,.588),.054)
    box(IRON,(1.3,4.598,-.789),(.614,.115,.653))
    box(STONE,(1.3,4.725,-.789),(.721,.195,.729),.047)
    # Recessed-looking boarded door, strap hinges, front sash and stepped stoop.
    box(WOOD,(-.77,1.42,1.249),(1.295,2.11,.215),.038)
    for i in range(5):
        box(PLANK,(-1.157+i*.195,1.36,1.376),(.186,1.865,.084))
    for y in (.785,1.919):
        box(IRON,(-.927,y,1.431),(.702,.112,.057))
    box(IRON,(-.443,1.293,1.446),(.103,.16,.117))
    box(STONE,(-.766,.115,1.533),(1.5,.36,.52),.066)
    box(STONE,(-.768,.031,1.862),(1.69,.194,.352),.048)
    box(WOOD,(.876,1.519,1.226),(1.351,1.421,.159))
    box(AMBER,(.876,1.519,1.32),(1.08,1.108,.069))
    for x in (.686,1.066):
        box(WOOD,(x,1.52,1.368),(.079,1.26,.107))
    for y in (.93,1.615,2.102):
        box(WOOD,(.876,y,1.354),(1.465,.112,.18))
    for i in range(7):
        box(PLANK,(-1.61+i*.277,2.36,1.682),(.269,.117,.923+.043*(i%3)),rot=rot('X',15))
    for x in (-1.563,-.018):
        beam(WOOD,(x,1.806,1.26),(x,2.192,2.032),.118)
    box(WOOD,(-.789,2.184,2.043),(2.018,.126,.154))
    lathe(IRON,(-.024,0,2.029),[(1.861,.027),(2.187,.027)],5)
    lathe(AMBER,(-.024,0,2.029),[(1.534,.117),(1.807,.158)],6)
    lathe(IRON,(-.024,0,2.029),[(1.791,.197),(1.919,.068)],6)
    lathe(IRON,(-.024,0,2.029),[(1.461,.04),(1.54,.159)],6)
    for a in range(4):
        beam(IRON,V((-.024,1.519,2.029))+radial(a*pi/2)*.115,
             V((-.024,1.816,2.029))+radial(a*pi/2)*.155,.024)


def fence():
    for x,tilt,h in [(-1.418,-.084,1.17),(.029,.065,1.03),(1.382,.133,1.11)]:
        beam(WOOD,(x,-.253,-.039),(x+tilt,h,-.063),.224,.237,.037)
        for y in (.23,h-.164):
            box(IRON,(x+tilt*(y+.253)/(h+.253),y,-.057),(.253,.099,.266),.027,rot('Z',-tilt*40))
    for y,delta in [(.356,.046),(.829,-.088)]:
        beam(PLANK,(-1.6,y,.074),(1.59,y+delta,.092),.165,.105,.021)
        for x in (-1.455,.047,1.47):
            box(IRON,(x,y+delta*(x+1.6)/3.19,.155),(.063,.061,.058),rot=rot('Z',45))
    beam(WOOD,(.035,.261,-.163),(1.407,.845,-.162),.118,.088)
    box(PLANK,(-.811,.251,.089),(.597,.526,.397),.035)
    for y in (.054,.477):
        box(WOOD,(-.811,y,.293),(.641,.096,.076))
    for x in (-1.063,-.559):
        box(WOOD,(x,.26,.301),(.087,.427,.063))
    beam(WOOD,(-1.011,.089,.315),(-.608,.424,.315),.081,.052)
    for i in range(3):
        box(PLANK,(-.793+.041*i,.561+.077*i,.091),(.876,.071,.354),rot=rot('Y',(-1)**i*5))


def shrine():
    for mat,profile in [
        (STONE,[(-.35,.707),(.105,.732),(.183,.637)]),
        (TRIM,[(.181,.648),(.244,.65),(.29,.543)]),
        (STONE,[(.28,.493),(.393,.451),(.48,.34),(1.222,.296),(1.367,.414)]),
        (TRIM,[(.379,.45),(.448,.45),(.514,.374)]),
        (TRIM,[(1.215,.351),(1.294,.432),(1.351,.433)]),
        (STONE,[(1.331,.419),(1.425,.555),(1.516,.555)]),
        (IRON,[(1.49,.492),(1.587,.424)]),
        (AMBER,[(1.554,.241),(1.914,.319),(2.081,.184)]),
        (IRON,[(2.026,.398),(2.101,.555)]),
        (SLATE,[(2.09,.632),(2.165,.632),(2.229,.453),(2.447,.157)]),
        (IRON,[(2.417,.179),(2.505,.104),(2.65,0)])]:
        lathe(mat,(0,0,0),profile)
    for j in range(4):
        v = radial(j*pi/2)
        for sign in (-1,1):
            a = v+radial(j*pi/2+pi/2)*sign
            beam(TRIM,a*.178+UP*.433,a*.162+UP*1.244,.073)
        # Inset spearhead on the pier, crowned by a lancet lantern frame.
        lathe(IRON,v*.298+UP*.838,[(-.309,0),(.057,.115),(.232,0)],4,angle=0)
        lathe(TRIM,v*.355+UP*.872,[(-.151,0),(.011,.083),(.164,0)],4,angle=0)
        corner = radial(j*pi/2+pi/4)
        beam(IRON,corner*.327+UP*1.529,corner*.436+UP*2.109,.065,.065,.01)
        beam(IRON,corner*.397+UP*1.828,v*.313+UP*2.05,.043)
        beam(IRON,corner*.397+UP*1.828,radial((j+1)*pi/2)*.313+UP*2.05,.043)
        beam(IRON,corner*.607+UP*2.149,corner*.098+UP*2.481,.042)
        lathe(IRON,corner*.59,[(2.114,.052),(2.198,.057),(2.311,0)],5)
    lathe(IRON,(0,0,0),[(1.512,.175),(1.624,.212),(1.669,.125)],6)


def chest():
    # Open box, inset bed of treasure and riveted corner shoes.
    box(WOOD,(0,.055,0),(.997,.148,.657))
    for s in (-1,1):
        for y in (.174,.292):
            box(WOOD,(0,y,s*.284),(.971,.113,.076))
            box(WOOD,(s*.455,y,0),(.075,.112,.518))
        box(WOOD,(0,.383,s*.291),(1.006,.075,.085))
        box(WOOD,(s*.457,.383,0),(.087,.074,.535))
        for t in (-1,1):
            x,z = s*.431,t*.267
            box(IRON,(x,.204,z),(.139,.39,.135))
            for y in (.033,.369):
                box(IRON,(x,y,z),(.191,.131,.176),.026)
                lathe(GOLD,(x,y,t*.354),[(0,.019),(.012,.013)],4,rot=rot('X',90*t))
    hinge = V((0,.417,-.316))
    lid = rot('X',-18)
    def on_lid(x,h,z):
        return hinge + lid @ V((x,h,z))
    # Barrel top extruded along X. The two metal ribs follow its actual curved section.
    for x,w,r,mat in [(0,.976,.318,WOOD),(-.416,.092,.341,IRON),(.416,.092,.341,IRON)]:
        loft(mat,[[on_lid(x+side*w/2,.025+.60*r*sin(i*pi/8),.318-r*cos(i*pi/8))
                   for i in range(9)] for side in (-1,1)])
    box(IRON,on_lid(0,.028,.318),(1.015,.066,.68),.024,lid)
    box(GOLD,on_lid(0,.037,.662),(.965,.016,.009),rot=lid)
    for s in (-1,1):
        box(IRON,on_lid(s*.419,.069,.618),(.154,.119,.11),.018,lid)
        lathe(GOLD,on_lid(s*.418,.071,.671),[(0,.021),(.01,.015)],5,rot=lid @ rot('X',90))
    box(GOLD,on_lid(0,.028,.669),(.142,.059,.044),0,lid)
    # Pointed hasp, keyhole, warm rim and inset faceted stone.
    box(GOLD,(0,.335,.343),(.164,.183,.047))
    box(GOLD,(0,.264,.342),(.114,.114,.046),rot=rot('Z',45))
    lathe(IRON,(0,.336,.364),[(0,.041),(.012,.036)],7,rot=rot('X',90))
    box(IRON,(0,.297,.374),(.028,.061,.013))
    center = V((-.077,0,.147))
    lathe(AMBER,(0,0,0),[(.266,.398),(.368,.398)],8,.593)
    lathe(GOLD,center,[(.345,.132),(.418,.187),(.441,.172)],10,.824)
    lathe(AMBER,center,[(.435,.158),(.45,.16)],10,.82)
    lathe(CRYSTAL,center,[(.44,.126),(.48,.151),(.551,.079)],7,.807,angle=.14)
    for i in range(3):
        x = .24+i*.059
        tuft((x,.42,.308),.059,.042,n=5)
        leaf(BOG,(x,.437,.326),(x,.397,.359),(x-.023,.301+.045*i,.352),
             X,.039,.019)
    tuft((-.362,.046,.333),.077,.04,n=5)



# Studio and paint adapted from build_nature_kit.py.
Vector = V
def srgb(code):
    c = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def make_materials():
    mats = {}
    for name, (colour, metal, rough, strength, _) in MATERIALS.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if strength:
            bsdf.inputs["Emission Color"].default_value = (*srgb(colour), 1)
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[name] = mat
    return mats


def dress(mats):
    """Puts the province's painted textures on. Runs after the export, so none of it ships."""
    for name, (colour, _, _, _, tex) in MATERIALS.items():
        nodes, links = mats[name].node_tree.nodes, mats[name].node_tree.links
        bsdf = nodes["Principled BSDF"]
        if tex:
            img = nodes.new("ShaderNodeTexImage")
            img.image = bpy.data.images.load(os.path.join(TEXTURES, tex + ".png"))
            links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
            dent = nodes.new("ShaderNodeBump")
            dent.inputs["Strength"].default_value = 0.18
            dent.inputs["Distance"].default_value = 0.018
            links.new(img.outputs["Color"], dent.inputs["Height"])
            links.new(dent.outputs[0], bsdf.inputs["Normal"])
        if name == CRYSTAL:               # facets by the way they face, as crystal_glow.gdshader does
            geo, dot, ramp = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeVectorMath"), nodes.new("ShaderNodeValToRGB")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = (-0.55, -0.45, 0.70)
            links.new(geo.outputs["Normal"], dot.inputs[0])
            links.new(dot.outputs["Value"], ramp.inputs["Fac"])
            ramp.color_ramp.interpolation = "CONSTANT"
            stops = ramp.color_ramp.elements
            stops[0].color, stops[1].color, stops[1].position = (*srgb("#0E6ED6"), 1), (*srgb("#24C8FF"), 1), 0.12
            stops.new(0.58).color = (*srgb("#8CF0FF"), 1)
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Base Color"].default_value = (*srgb("#0A3C8C"), 1)
            bsdf.inputs["Emission Strength"].default_value = 0.62
        if name == AMBER:                 # at full strength it clips to flat yellow; the game tone-maps it
            look, ramp = nodes.new("ShaderNodeLayerWeight"), nodes.new("ShaderNodeValToRGB")
            look.inputs["Blend"].default_value = 0.4
            links.new(look.outputs["Facing"], ramp.inputs["Fac"])
            stops = ramp.color_ramp.elements
            stops[0].color, stops[1].color = (*srgb("#FFD860"), 1), (*srgb("#E8600C"), 1)
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Base Color"].default_value = (*srgb("#7A3408"), 1)
            bsdf.inputs["Emission Strength"].default_value = 0.95


class Studio:
    def __init__(self):
        self.scene = scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 14
        scene.cycles.use_denoising = True
        scene.render.resolution_x = scene.render.resolution_y = 512
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.view_settings.view_transform = "Standard"
        world = bpy.data.worlds.new("Studio")
        scene.world = world
        world.use_nodes = True
        nodes, links = world.node_tree.nodes, world.node_tree.links
        seen, fill = nodes["Background"], nodes.new("ShaderNodeBackground")
        seen.inputs["Color"].default_value = (*srgb("#120A2E"), 1)
        fill.inputs["Color"].default_value = (*srgb("#8E84E8"), 1)
        fill.inputs["Strength"].default_value = 1.0
        ray, blend = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
        links.new(ray.outputs["Is Camera Ray"], blend.inputs[0])
        links.new(fill.outputs[0], blend.inputs[1])
        links.new(seen.outputs[0], blend.inputs[2])
        links.new(blend.outputs[0], nodes["World Output"].inputs["Surface"])
        self.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        self.camera.data.clip_end = 500
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera
        self.extra = []
        # Emission alone does not bloom in Cycles; the game's glow pass is stood in for here.
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        layers, glare, out = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
        glare.glare_type = "BLOOM"
        glare.inputs["Threshold"].default_value = 1.0
        glare.inputs["Strength"].default_value = 0.25
        glare.inputs["Size"].default_value = 0.35
        tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], out.inputs["Image"])

    def keep(self, obj):
        self.scene.collection.objects.link(obj)
        self.extra.append(obj)
        return obj

    def clear(self):
        for o in self.extra:
            bpy.data.objects.remove(o)
        self.extra = []

    def stand(self, objs, x=0.0, y=0.0, z=0.0, turn=0.0, size=1.0):
        for o in objs:
            c = self.keep(bpy.data.objects.new(o.name + "Shown", o.data))
            c.location = to_blender((x, y, z))
            c.rotation_euler = (0, 0, turn)
            c.scale = (size,) * 3

    def floor(self, colour, rough, size):
        mesh = bpy.data.meshes.new("Floor")
        n = 64
        mesh.from_pydata([to_blender((math.cos(-i * math.tau / n) * size, 0, math.sin(-i * math.tau / n) * size)) for i in range(n)], [], [range(n)])
        mat = bpy.data.materials.new("Floor")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1)
        bsdf.inputs["Roughness"].default_value = rough
        mesh.materials.append(mat)
        self.keep(bpy.data.objects.new("Floor", mesh))

    def sun(self, colour, power, towards, size=0.06):
        data = bpy.data.lights.new("Sun", "SUN")
        data.color, data.energy, data.angle = srgb(colour), power, size
        o = self.keep(bpy.data.objects.new("Sun", data))
        o.rotation_euler = (-Vector(to_blender(towards))).to_track_quat("-Z", "Y").to_euler()

    def shoot(self, name, eye, target, lens):
        """Warm key from the camera's left, cyan rim from behind on its right."""
        look = (Vector(target) - Vector(eye))
        look.y = 0
        look.normalize()
        right = Vector((-look.z, 0, look.x))
        self.sun("#FFC07A", 7.0, -right * 0.95 - look * 0.75 + UP * 0.85)
        self.sun("#4FD0FF", 5.5, right * 1.0 + look * 0.65 + UP * 0.55, 0.12)
        self.camera.location = to_blender(eye)
        self.camera.rotation_euler = (Vector(to_blender(target)) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.lens = lens
        self.scene.render.filepath = os.path.join(PANELS, f"_west_{name}.png")
        bpy.ops.render.render(write_still=True)
        log(f"rendered _west_{name}")
        self.clear()


# file, mesh names, sculptor, X/Z footprint, sunk Y, peak Y, preview yaw/elevation
KIT = [
    ("fern_clump", ("FernClump",), fern, 1.4,1.29,-.08,.68, 23,30),
    ("bog_reeds", ("BogReeds",), reeds, 1.25,1.16,-.15,1.4, 18,13),
    ("shroom_cluster", ("ShroomBody","ShroomGlow"), mushrooms, .85,.704,-.08,.6, 15,11),
    ("gnarled_root", ("GnarledRoot",), root, 2.8,1.3,-.2,.8, -16,22),
    ("ruin_wall", ("RuinWall",), wall, 4,1.1,-.35,2.7, 24,15),
    ("outpost_shack", ("ShackBody","ShackGlow"), shack, 4.6,3.8,-.5,4.8, 32,17),
    ("timber_fence", ("TimberFence",), fence, 3.2,.55,-.25,1.18, -21,18),
    ("roadside_shrine", ("ShrineBody","ShrineGlow"), shrine, 1.35,1.35,-.35,2.65, 22,12),
    ("loot_chest", ("ChestBody","ChestGlow"), chest, 1.05,.72,-.05,.76, 28,11),
]


def build(spec, materials):
    name, names, sculpt, w, d, base, top, _, _ = spec
    shells.clear()
    sculpt()
    coords = list(zip(*(p for _,verts,_ in shells for p in verts)))
    low, high = V(map(min,coords)), V(map(max,coords))
    center = (low+high)/2

    def fit(p):
        return to_blender(((p.x-center.x)*w/(high.x-low.x),
                           p.y*(base/low.y if p.y < 0 else top/high.y),
                           (p.z-center.z)*d/(high.z-low.z)))

    objects = []
    for title in names:
        bm = bmesh.new()
        mesh = bpy.data.meshes.new(title)
        slots = {}
        horizontal = set()
        for mat, verts, faces in shells:
            if (mat in (AMBER,CRYSTAL)) != title.endswith("Glow"):
                continue
            if mat not in slots:
                slots[mat] = len(slots)
                mesh.materials.append(materials[mat])
            vs = [bm.verts.new(fit(p)) for p in verts]
            if mat in (PLANK,WOOD):
                dx,dy,dz = [max(axis)-min(axis) for axis in zip(*verts)]
                if max(dx,dz) > dy*1.45 and (name in ('timber_fence','loot_chest','outpost_shack')):
                    horizontal.update(vs)
            for face in faces:
                f = bm.faces.new([vs[i] for i in face])
                f.material_index = slots[mat]
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        assert all(e.is_manifold and e.is_contiguous for e in bm.edges), title
        # Keep upright grain on vertical walls. Project each facet at true metric scale.
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            assert f.calc_area() > 1e-9, title
            n = f.normal
            right = (Z.cross(n) if abs(n.z)<.96 else X-n*n.x).normalized()
            up = n.cross(right)
            scale = .67 if name in ("fern_clump","bog_reeds","shroom_cluster","loot_chest") else .48
            for loop in f.loops:
                p = loop.vert.co
                u, v = p.dot(right)*scale, p.dot(up)*scale
                loop[uv].uv = (-v,u) if loop.vert in horizontal else (u,v)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(title, mesh)
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    file = MODELS / (name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(file), export_format="GLB", use_selection=True,
                              export_yup=True, export_texcoords=True, export_normals=True,
                              export_materials="EXPORT", export_animations=False)
    counts = [len(o.data.polygons) for o in objects]
    log(f"{name}: {sum(counts)} tris {counts} | {file.stat().st_size} bytes")
    return objects


def main():
    log(f"Blender {bpy.app.version_string} | West Bank | Cycles CPU")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = make_materials()
    models = [build(spec,materials) for spec in KIT]
    for objects in models:
        for obj in objects:
            obj.hide_render = True
    dress(materials)
    studio = Studio()
    studio.camera.data.type = 'ORTHO'
    for spec,objects in zip(KIT,models):
        name, _, _, w, d, base, h, yaw, elevation = spec
        studio.stand(objects)
        studio.floor("#312249", .89, 30)
        a, b = radians(yaw), radians(elevation)
        eye = V((sin(a)*cos(b),sin(b),cos(a)*cos(b)))
        right = UP.cross(eye).normalized()
        up = eye.cross(right)
        points = [V((v.co.x,max(0,v.co.z),-v.co.y)) for o in objects for v in o.data.vertices]
        def extent(axis):
            vals = [p.dot(axis) for p in points]
            return max(vals)-min(vals), (max(vals)+min(vals))/2
        dx,cx = extent(right)
        dy,cy = extent(up)
        target = right*cx+up*cy
        studio.camera.data.ortho_scale = max(dx,dy)*1.17
        studio.shoot(name, target+eye*12, target, 55)
    log("Completed nine exports and preview panels.")


try:
    main()
except Exception:
    log(traceback.format_exc())
    raise




