import math
import os
import sys
import traceback
from datetime import datetime

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\helium"
TEX_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\assets\textures"
REPORT_PATH = os.path.join(OUT_DIR, "build_report.txt")
GLB_PATH = os.path.join(OUT_DIR, "wizard.glb")
BLEND_PATH = os.path.join(OUT_DIR, "wizard.blend")

CLOAK_TEX = os.path.join(TEX_DIR, "wizard_cloak.png")
CRYSTAL_TEX = os.path.join(TEX_DIR, "crystal_facet.png")
BARK_TEX = os.path.join(TEX_DIR, "bark.png")

os.makedirs(OUT_DIR, exist_ok=True)
REPORT_LINES = []


def log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    REPORT_LINES.append(line)
    try:
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(REPORT_LINES) + "\n")
    except Exception:
        pass


def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str, a=1.0):
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, a)


def iter_action_fcurves(action):
    """Works with both legacy Blender action.fcurves and 4.4+ slotted actions."""
    if hasattr(action, "fcurves") and len(action.fcurves) > 0:
        for fc in action.fcurves:
            yield fc
        return
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            yield fc


def load_packed_image(filepath, name):
    img = bpy.data.images.load(filepath, check_existing=True)
    img.name = name
    img.colorspace_settings.name = "sRGB"
    try:
        img.pack()
    except Exception as e:
        log(f"Warning: could not pack {name}: {e}")
    return img


def make_image_material(name, img, roughness=0.82, specular=0.25, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (450, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-260, 40)
    tex.image = img
    tex.interpolation = "Closest"
    tex.extension = "REPEAT"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if emission_strength > 0.0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def make_solid_material(name, hex_color, roughness=0.75, metallic=0.0, specular=0.28, emission_hex=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (350, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (50, 0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if emission_hex and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_to_linear_rgba(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_smooth(obj, smooth=True):
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()


def finish_bmesh_object(bm, name, material, smooth=True, collection=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if collection is None:
        bpy.context.scene.collection.objects.link(obj)
    else:
        collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)
    assign_smooth(obj, smooth)
    return obj


def analyze_cloak_texture(img):
    w, h = img.size
    pixels = list(img.pixels[:])
    moon_xs, moon_ys = [], []
    hem_ys = []
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            r, g, b = pixels[i], pixels[i + 1], pixels[i + 2]
            if r > 0.78 and g > 0.58 and b < 0.45:
                if y < 14:
                    hem_ys.append(y)
                elif 0.36 * w < x < 0.64 * w and 0.22 * h < y < 0.68 * h:
                    moon_xs.append(x)
                    moon_ys.append(y)
    # Center of crescent bounding box (Blender bottom-up UV)
    if moon_xs and moon_ys:
        u_min, u_max = min(moon_xs) / w, max(moon_xs) / w
        v_min, v_max = min(moon_ys) / h, max(moon_ys) / h
        log(f"Cloak tex {w}x{h}: moon U=[{u_min:.3f}, {u_max:.3f}] (center={(u_min+u_max)*0.5:.3f}), "
            f"V=[{v_min:.3f}, {v_max:.3f}] (center={(v_min+v_max)*0.5:.3f})")
    if hem_ys:
        log(f"Cloak tex gold hem V=[{min(hem_ys)/h:.3f}, {max(hem_ys)/h:.3f}]")


def cloak_u_from_angle(theta):
    """
    Map polar angle around +Z (x=cos t, y=sin t) to texture U in [0, 1].
    Seam at front (-Y, theta = -pi/2).
    Back center (+Y, theta = +pi/2) maps to U = 0.50.
    Looking at the back from +Y toward -Y:
      viewer's LEFT is +X (theta=0 -> U=0.25)
      viewer's RIGHT is -X (theta=pi -> U=0.75)
    So the golden crescent moon is upright and unmirrored (opening faces left).
    """
    # Normalize offset from back center (+pi/2) into [-pi, pi]
    rel = ((theta - math.pi * 0.5) + math.pi) % (2.0 * math.pi) - math.pi
    # Wait: rel < 0 is toward +X (viewer's left), rel > 0 is toward -X (viewer's right)
    # Because +X is theta=0 => 0 - pi/2 = -pi/2.
    # -X is theta=pi => pi - pi/2 = +pi/2.
    # Apply gentle monotonic compression on the back arc so the 2:1 pixel art moon
    # renders near 1:1 square proportions on the flared bell cloak.
    # Linear base: u_lin = 0.5 + rel / (2*pi)
    t = rel / math.pi  # in [-1, 1], 0 at back
    # Smoothly map back region slightly wider in angle so pixels aren't stretched horizontally:
    # At t=0: d(u)/dt = 0.5 * (1 - 0.14) = 0.43 -> slightly narrower horizontally on back!
    warped = t + 0.14 * math.sin(math.pi * t) / math.pi
    return 0.5 + 0.5 * warped


def build_cloak(mat_cloak, mat_gold):
    """Sculpted sweeping fluted bell cloak with folded thick inner hem and clean UV."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_seg = 24
    # Raised slightly to Z=0.095 so tiny stubby boots peek adorably beneath the gold hem!
    # (z, rx, ry, flute_amp, v_uv, y_offset)
    rings = [
        (0.095, 0.296, 0.262, 0.018, 0.005, 0.016),  # bottom flare hem
        (0.120, 0.289, 0.256, 0.016, 0.065, 0.014),  # gold rope trim band
        (0.185, 0.258, 0.232, 0.013, 0.200, 0.011),
        (0.265, 0.228, 0.206, 0.010, 0.365, 0.008),
        (0.350, 0.202, 0.184, 0.007, 0.540, 0.004),
        (0.435, 0.180, 0.164, 0.004, 0.715, 0.000),
        (0.515, 0.166, 0.150, 0.002, 0.880, -0.004),  # rounded shoulders
        (0.568, 0.148, 0.136, 0.000, 0.968, -0.006),  # snug collar base
        (0.590, 0.122, 0.114, 0.000, 0.992, -0.008),  # inner collar lip
    ]

    # Build grid with seam duplicated (n_seg + 1 columns) so UV wraps cleanly from 0 to 1!
    outer_verts = []
    for r_idx, (z, rx, ry, famp, v_uv, y_off) in enumerate(rings):
        row = []
        for s in range(n_seg + 1):
            frac = s / n_seg
            theta = -math.pi * 0.5 + frac * 2.0 * math.pi  # seam at -Y
            # 7 organic pleats (shifted slightly so moon center at back sits in a gentle crest!)
            pleat = math.cos(7.0 * (theta - math.pi * 0.5))
            # Soft secondary ripple near hem
            pleat2 = 0.25 * math.sin(14.0 * (theta - math.pi * 0.5))
            dr = famp * (pleat + pleat2)
            # Slight cloak sweep backward near hem
            x = (rx + dr) * math.cos(theta)
            y = (ry + dr) * math.sin(theta) + y_off
            # Subtle wavy hem edge on lower rings
            dz = 0.0
            if r_idx == 0:
                dz = 0.008 * math.cos(7.0 * (theta - math.pi * 0.5))
            elif r_idx == 1:
                dz = 0.006 * math.cos(7.0 * (theta - math.pi * 0.5))
            v = bm.verts.new((x, y, z + dz))
            row.append((v, frac, v_uv, theta))
        outer_verts.append(row)

    # Outer faces (CCW around +Z gives outward normals!)
    for r_idx in range(len(rings) - 1):
        for s in range(n_seg):
            v00, _, vuv0, th0 = outer_verts[r_idx][s]
            v01, _, _, th1 = outer_verts[r_idx][s + 1]
            v11, _, vuv1, _ = outer_verts[r_idx + 1][s + 1]
            v10, _, _, _ = outer_verts[r_idx + 1][s]
            u0 = 0.0 if s == 0 else cloak_u_from_angle(th0)
            u1 = 1.0 if s + 1 == n_seg else cloak_u_from_angle(th1)
            # Ensure monotonic across seam
            if u1 < u0:
                u1 += 1.0
            f = bm.faces.new((v00, v01, v11, v10))
            for loop, uv in zip(f.loops, ((u0, vuv0), (u1, vuv0), (u1, vuv1), (u0, vuv1))):
                loop[uv_layer].uv = uv

    # Folded dark inner hem lip + underside closure (watertight!)
    inner_lip = []
    inner_up = []
    for s in range(n_seg):
        frac = s / n_seg
        theta = -math.pi * 0.5 + frac * 2.0 * math.pi
        pleat = math.cos(7.0 * (theta - math.pi * 0.5))
        dz = 0.008 * pleat
        rx0, ry0 = 0.272 + 0.012 * pleat, 0.238 + 0.012 * pleat
        inner_lip.append(bm.verts.new((rx0 * math.cos(theta), ry0 * math.sin(theta) + 0.016, 0.095 + dz)))
        rx1, ry1 = 0.220, 0.195
        inner_up.append(bm.verts.new((rx1 * math.cos(theta), ry1 * math.sin(theta) + 0.012, 0.175)))

    center_bot = bm.verts.new((0.0, 0.012, 0.185))
    center_top = bm.verts.new((0.0, -0.008, 0.590))

    for s in range(n_seg):
        sn = (s + 1) % n_seg
        # Outer bottom ring -> inner lip
        v_out0 = outer_verts[0][s][0]
        v_out1 = outer_verts[0][sn][0]
        f_lip = bm.faces.new((v_out1, v_out0, inner_lip[s], inner_lip[sn]))
        for lp in f_lip.loops:
            lp[uv_layer].uv = (0.04, 0.015)  # deep violet edge pixel
        # Inner lip -> inner skirt up
        f_in = bm.faces.new((inner_lip[sn], inner_lip[s], inner_up[s], inner_up[sn]))
        for lp in f_in.loops:
            lp[uv_layer].uv = (0.04, 0.015)
        # Inner skirt cap
        f_cap = bm.faces.new((inner_up[sn], inner_up[s], center_bot))
        for lp in f_cap.loops:
            lp[uv_layer].uv = (0.04, 0.015)
        # Top collar cap
        vt0 = outer_verts[-1][s][0]
        vt1 = outer_verts[-1][sn][0]
        f_top = bm.faces.new((vt0, vt1, center_top))
        for lp in f_top.loops:
            lp[uv_layer].uv = (0.05, 0.985)

    # Weld seam vertices at s==0 and s==n_seg in geometry? Keep separate for UV seam integrity,
    # normals stay crisp. Actually remove duplicate top/bottom edge only? No, glTF splits UV seams anyway.
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cloak_obj = finish_bmesh_object(bm, "Wizard_Cloak", mat_cloak, smooth=True)

    # Add sculpted violet-over-gold shoulder mantle/shawl collar rim? Keep cloak moon completely clear!
    # Just a crisp subtle gold collar clasp button at the front neck for storybook charm.
    bm_clasp = bmesh.new()
    bmesh.ops.create_icosphere(bm_clasp, subdivisions=1, radius=0.024)
    for v in bm_clasp.verts:
        v.co.y *= 0.55
        v.co += Vector((0.0, -0.154, 0.505))
    clasp_obj = finish_bmesh_object(bm_clasp, "Cloak_Clasp", mat_gold, smooth=False)

    return cloak_obj, clasp_obj


def build_lofted_tube(name, stations, n_seg, material, close_start=True, close_end=True, smooth=True, uv_mode="length"):
    """
    Build a watertight lofted mesh from stations: list of (center_vec, rx, ry, twist_angle, flare_fn).
    Computes parallel-transport frames so tubes never flip or pinch.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rings = []
    centers = [st[0] for st in stations]
    n_st = len(stations)

    # Build smooth tangent frames
    prev_n = None
    lengths = [0.0]
    for i in range(1, n_st):
        lengths.append(lengths[-1] + (centers[i] - centers[i - 1]).length)
    total_len = max(lengths[-1], 1e-5)

    for i, st in enumerate(stations):
        c, rx, ry, twist = st[0], st[1], st[2], st[3]
        if i == 0:
            tangent = (centers[1] - centers[0]).normalized()
        elif i == n_st - 1:
            tangent = (centers[-1] - centers[-2]).normalized()
        else:
            tangent = (centers[i + 1] - centers[i - 1]).normalized()

        if prev_n is None:
            ref = Vector((0.0, -1.0, 0.0)) if abs(tangent.y) < 0.85 else Vector((1.0, 0.0, 0.0))
            norm = (ref - tangent * ref.dot(tangent)).normalized()
        else:
            norm = (prev_n - tangent * prev_n.dot(tangent)).normalized()
        binorm = tangent.cross(norm).normalized()
        prev_n = norm

        ct, stw = math.cos(twist), math.sin(twist)
        n_rot = norm * ct + binorm * stw
        b_rot = -norm * stw + binorm * ct

        ring = []
        v_coord = lengths[i] / total_len
        for s in range(n_seg + 1):
            frac = s / n_seg
            ang = frac * 2.0 * math.pi
            p = c + n_rot * (rx * math.cos(ang)) + b_rot * (ry * math.sin(ang))
            ring.append((bm.verts.new(p), frac, v_coord))
        rings.append(ring)

    for i in range(n_st - 1):
        for s in range(n_seg):
            v00, u0, vv0 = rings[i][s]
            v01, u1, _ = rings[i][s + 1]
            v11, _, vv1 = rings[i + 1][s + 1]
            v10, _, _ = rings[i + 1][s]
            f = bm.faces.new((v00, v01, v11, v10))
            v_scale = 3.2 if uv_mode == "bark" else 1.0
            for lp, uv in zip(f.loops, ((u0, vv0 * v_scale), (u1, vv0 * v_scale), (u1, vv1 * v_scale), (u0, vv1 * v_scale))):
                lp[uv_layer].uv = uv

    if close_start:
        c0 = bm.verts.new(centers[0])
        for s in range(n_seg):
            f = bm.faces.new((rings[0][s + 1][0], rings[0][s][0], c0))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.02)

    if close_end:
        c1 = bm.verts.new(centers[-1])
        for s in range(n_seg):
            f = bm.faces.new((rings[-1][s][0], rings[-1][s + 1][0], c1))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.98)

    return finish_bmesh_object(bm, name, material, smooth=smooth)


def build_sleeves_and_hands(mat_violet, mat_gold, mat_shadow, mat_hand):
    objs = []

    # Right sleeve (-X side, reaching forward toward staff grip at (-0.275, -0.085, 0.365))
    r_stations = [
        (Vector((-0.125, -0.015, 0.490)), 0.072, 0.078, 0.0),
        (Vector((-0.180, -0.036, 0.448)), 0.080, 0.086, 0.0),
        (Vector((-0.235, -0.064, 0.400)), 0.094, 0.100, 0.0),
        (Vector((-0.258, -0.078, 0.382)), 0.100, 0.106, 0.0),  # flared bell cuff
        (Vector((-0.232, -0.062, 0.412)), 0.056, 0.060, 0.0),  # recessed dark cuff cavity
    ]
    objs.append(("Arm_R", build_lofted_tube("Sleeve_R", r_stations, 10, mat_violet, close_start=True, close_end=True)))

    # Right gold cuff trim band hugging the flared cuff
    r_cuff = [
        (Vector((-0.244, -0.070, 0.397)), 0.097, 0.103, 0.0),
        (Vector((-0.258, -0.079, 0.382)), 0.104, 0.110, 0.0),
        (Vector((-0.262, -0.081, 0.379)), 0.095, 0.100, 0.0),
    ]
    objs.append(("Arm_R", build_lofted_tube("Sleeve_R_Trim", r_cuff, 10, mat_gold, close_start=False, close_end=False)))

    # Right compact chibi hand gripping staff at (-0.275, -0.085, 0.365)
    bm_hr = bmesh.new()
    bmesh.ops.create_icosphere(bm_hr, subdivisions=1, radius=0.043)
    for v in bm_hr.verts:
        v.co.x *= 0.96
        v.co.y *= 1.08
        v.co.z *= 0.88
        v.co += Vector((-0.275, -0.085, 0.365))
    objs.append(("Arm_R", finish_bmesh_object(bm_hr, "Hand_R", mat_hand, smooth=True)))

    # Left sleeve (+X side, gently flared balancing pose)
    l_stations = [
        (Vector((0.125, -0.010, 0.490)), 0.072, 0.078, 0.0),
        (Vector((0.184, -0.004, 0.442)), 0.082, 0.088, 0.0),
        (Vector((0.240, 0.012, 0.384)), 0.094, 0.100, 0.0),
        (Vector((0.272, 0.022, 0.342)), 0.104, 0.110, 0.0),
        (Vector((0.242, 0.012, 0.382)), 0.056, 0.060, 0.0),
    ]
    objs.append(("Pelvis_Cloak", build_lofted_tube("Sleeve_L", l_stations, 10, mat_violet, close_start=True, close_end=True)))

    l_cuff = [
        (Vector((0.258, 0.017, 0.360)), 0.101, 0.107, 0.0),
        (Vector((0.272, 0.022, 0.342)), 0.108, 0.114, 0.0),
        (Vector((0.276, 0.024, 0.338)), 0.098, 0.104, 0.0),
    ]
    objs.append(("Pelvis_Cloak", build_lofted_tube("Sleeve_L_Trim", l_cuff, 10, mat_gold, close_start=False, close_end=False)))

    # Subtle peeking left hand tucked inside flared bell cuff
    bm_hl = bmesh.new()
    bmesh.ops.create_icosphere(bm_hl, subdivisions=1, radius=0.036)
    for v in bm_hl.verts:
        v.co += Vector((0.268, 0.020, 0.338))
    objs.append(("Pelvis_Cloak", finish_bmesh_object(bm_hl, "Hand_L", mat_hand, smooth=True)))

    return objs


def build_boots(mat_boots):
    """Tiny stubby chibi dark-leather boots grounded cleanly at Z=0.000."""
    boots = []
    for side, x_pos, yaw_deg in (("L", 0.090, -14.0), ("R", -0.090, 14.0)):
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")

        n_seg = 10
        # Lofted along Z from sole (0.000) to tucked ankle (0.140) — cute stubby toes peek past cloak hem!
        # (z, rx, ry_back, ry_front, y_shift)
        levels = [
            (0.000, 0.058, 0.055, 0.125, -0.028),
            (0.028, 0.062, 0.058, 0.132, -0.032),
            (0.062, 0.058, 0.054, 0.112, -0.020),
            (0.096, 0.052, 0.048, 0.068, -0.002),
            (0.140, 0.048, 0.045, 0.048, 0.008),
        ]
        rings = []
        yaw = math.radians(yaw_deg)
        cy, sy = math.cos(yaw), math.sin(yaw)

        for z, rx, ry_back, ry_front, y_shift in levels:
            row = []
            for s in range(n_seg):
                ang = s / n_seg * 2.0 * math.pi
                lx = rx * math.cos(ang)
                s_ang = math.sin(ang)
                # -Y is front toe!
                ly = (ry_front if s_ang < 0.0 else ry_back) * s_ang + y_shift
                # Subtle upturned storybook toe tip
                dz = 0.0
                if z < 0.03 and s_ang < -0.65:
                    dz = 0.006 * ((-s_ang - 0.65) / 0.35) if z > 0.001 else 0.0
                # Rotate around Z by yaw and offset X
                wx = x_pos + lx * cy - ly * sy
                wy = lx * sy + ly * cy
                row.append(bm.verts.new((wx, wy, z + dz)))
            rings.append(row)

        for i in range(len(rings) - 1):
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                for lp in f.loops:
                    lp[uv_layer].uv = (s / n_seg, i / (len(rings) - 1))

        # Flat grounded sole cap at Z=0.000
        c_bot = bm.verts.new((x_pos, -0.015, 0.000))
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((rings[0][sn], rings[0][s], c_bot))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.0)

        # Top ankle cap tucked safely inside cloak hem
        c_top = bm.verts.new((x_pos, 0.008, 0.140))
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((rings[-1][s], rings[-1][sn], c_top))
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 1.0)

        obj = finish_bmesh_object(bm, f"Boot_{side}", mat_boots, smooth=True)
        boots.append((f"Foot_{side}", obj))
    return boots


def build_head_and_eyes(mat_shadow, mat_violet, mat_eyes):
    objs = []

    # Compact shadowed chibi head nestled snugly RIGHT under the low brim
    bm_head = bmesh.new()
    bmesh.ops.create_uvsphere(bm_head, u_segments=12, v_segments=8, radius=1.0)
    for v in bm_head.verts:
        v.co.x *= 0.156
        v.co.y *= 0.148
        v.co.z *= 0.128
        v.co += Vector((0.0, -0.012, 0.642))
    objs.append(finish_bmesh_object(bm_head, "Wizard_Head_Shadow", mat_shadow, smooth=True))

    # Rounded snug violet cowl drape wrapping back & sides (no tall stovepipe look!)
    bm_cowl = bmesh.new()
    n_arc = 10
    z_rings = [
        (0.540, 0.160, 0.150, 0.000),
        (0.600, 0.168, 0.158, 0.004),
        (0.665, 0.166, 0.156, 0.002),
        (0.725, 0.156, 0.148, -0.004),
    ]
    start_a = math.radians(-48.0)
    end_a = math.radians(228.0)
    rows = []
    for z, rx, ry, yoff in z_rings:
        row = []
        for s in range(n_arc + 1):
            t = s / n_arc
            a = start_a + t * (end_a - start_a)
            x = rx * math.cos(a)
            y = ry * math.sin(a) + yoff
            row.append(bm_cowl.verts.new((x, y, z)))
        rows.append(row)

    for i in range(len(rows) - 1):
        for s in range(n_arc):
            bm_cowl.faces.new((rows[i][s], rows[i][s + 1], rows[i + 1][s + 1], rows[i + 1][s]))
    solid_faces = list(bm_cowl.faces)
    bmesh.ops.solidify(bm_cowl, geom=solid_faces, thickness=0.018)
    objs.append(finish_bmesh_object(bm_cowl, "Wizard_Cowl", mat_violet, smooth=True))

    # Expressive glowing amber-gold eyes peering out from under the low brim!
    for side, x_sign in (("L", 1.0), ("R", -1.0)):
        bm_eye = bmesh.new()
        bmesh.ops.create_icosphere(bm_eye, subdivisions=1, radius=1.0)
        for v in bm_eye.verts:
            v.co.x *= 0.027
            v.co.y *= 0.012
            v.co.z *= 0.036
            tilt = math.radians(10.0) * x_sign
            nx = v.co.x * math.cos(tilt) - v.co.z * math.sin(tilt)
            nz = v.co.x * math.sin(tilt) + v.co.z * math.cos(tilt)
            v.co.x, v.co.z = nx, nz
        rot = Matrix.Rotation(math.radians(-18.0 * x_sign), 4, "Z")
        bmesh.ops.transform(bm_eye, matrix=rot, verts=bm_eye.verts)
        bmesh.ops.translate(bm_eye, vec=Vector((x_sign * 0.058, -0.152, 0.642)), verts=bm_eye.verts)
        objs.append(finish_bmesh_object(bm_eye, f"Wizard_Eye_{side}", mat_eyes, smooth=True))

    return objs


def build_hat(mat_violet, mat_gold):
    """Oversized crooked pointed wizard hat (~42% of total height, nestled snug at Z=0.73, tip at Z=1.295 m)."""
    bm = bmesh.new()
    n_seg = 20

    # 1) Undulating wavy brim nestled snugly over the rounded head/cowl
    brim_profiles = [
        (0.162, 0.728, -0.008),  # inner underside
        (0.258, 0.720, -0.012),  # mid underside
        (0.352, 0.706, -0.008),  # outer lower rim
        (0.366, 0.719, 0.002),   # outer rounded edge peak
        (0.348, 0.736, 0.010),   # outer upper rim
        (0.172, 0.762, 0.006),   # crown root
    ]

    brim_rows = []
    for r, z_base, _ in brim_profiles:
        row = []
        edge_weight = max(0.0, min(1.0, (r - 0.165) / 0.20))
        for s in range(n_seg):
            ang = s / n_seg * 2.0 * math.pi
            wave = (
                0.026 * math.sin(2.0 * ang + 0.5)
                + 0.016 * math.cos(3.0 * ang - 0.4)
                + 0.009 * math.sin(5.0 * ang)
            )
            front_dip = -0.022 * max(0.0, -math.sin(ang))
            rx = r * (1.0 + 0.04 * math.cos(2.0 * ang))
            ry = r * (0.96 - 0.03 * math.sin(ang))
            x = rx * math.cos(ang) + 0.005 * edge_weight
            y = ry * math.sin(ang) + 0.008
            z = z_base + (wave + front_dip) * edge_weight
            row.append(bm.verts.new((x, y, z)))
        brim_rows.append(row)

    for i in range(len(brim_rows) - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((brim_rows[i][s], brim_rows[i][sn], brim_rows[i + 1][sn], brim_rows[i + 1][s]))

    # 2) Crooked sculpted pointed crown with bold side+back slouch so silhouette pops from ALL 4 views!
    # (center_vec, rx, ry, fold_amp, tilt_x, tilt_y)
    crown_rings = [
        (Vector((0.000, 0.008, 0.758)), 0.180, 0.172, 0.003, 0.00, 0.00),
        (Vector((0.010, 0.016, 0.835)), 0.158, 0.152, 0.006, 0.08, 0.06),
        (Vector((0.034, 0.030, 0.915)), 0.132, 0.126, 0.007, 0.18, 0.12),
        (Vector((0.072, 0.056, 0.995)), 0.102, 0.098, 0.007, 0.30, 0.22),
        (Vector((0.118, 0.090, 1.072)), 0.076, 0.074, 0.005, 0.44, 0.30),  # playful signature crook!
        (Vector((0.168, 0.126, 1.148)), 0.052, 0.050, 0.004, 0.46, 0.28),
        (Vector((0.204, 0.154, 1.224)), 0.028, 0.028, 0.002, 0.32, 0.18),
        (Vector((0.222, 0.170, 1.292)), 0.007, 0.007, 0.000, 0.14, 0.10),  # charming curled tip
    ]

    crown_rows = []
    for r_i, (c, rx, ry, famp, tx, ty) in enumerate(crown_rings):
        rot = Euler((ty, tx, 0.0), "XYZ").to_matrix()
        row = []
        for s in range(n_seg):
            ang = s / n_seg * 2.0 * math.pi
            crease = famp * math.sin(4.0 * ang + r_i * 0.4)
            p_local = Vector(((rx + crease) * math.cos(ang), (ry + crease) * math.sin(ang), 0.0))
            row.append(bm.verts.new(c + rot @ p_local))
        crown_rows.append(row)

    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((brim_rows[-1][s], brim_rows[-1][sn], crown_rows[0][sn], crown_rows[0][s]))
    c_in = bm.verts.new((0.0, 0.008, 0.728))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((brim_rows[0][sn], brim_rows[0][s], c_in))

    for i in range(len(crown_rows) - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((crown_rows[i][s], crown_rows[i][sn], crown_rows[i + 1][sn], crown_rows[i + 1][s]))

    tip_apex = bm.verts.new((0.226, 0.174, 1.298))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((crown_rows[-1][s], crown_rows[-1][sn], tip_apex))

    hat_obj = finish_bmesh_object(bm, "Wizard_Hat", mat_violet, smooth=True)

    # 3) Crisp warm-gold hatband hugging crown base (Z=0.758..0.812)
    bm_band = bmesh.new()
    band_levels = [
        (0.756, 0.184, 0.176),
        (0.764, 0.188, 0.180),
        (0.806, 0.175, 0.168),
        (0.812, 0.168, 0.161),
    ]
    b_rows = []
    for z, rx, ry in band_levels:
        row = []
        for s in range(n_seg):
            ang = s / n_seg * 2.0 * math.pi
            t_shift = (z - 0.758) / 0.077
            x = rx * math.cos(ang) + 0.010 * t_shift
            y = ry * math.sin(ang) + 0.008 + 0.008 * t_shift
            row.append(bm_band.verts.new((x, y, z)))
        b_rows.append(row)
    for i in range(len(b_rows) - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm_band.faces.new((b_rows[i][s], b_rows[i][sn], b_rows[i + 1][sn], b_rows[i + 1][s]))
    band_obj = finish_bmesh_object(bm_band, "Wizard_Hatband", mat_gold, smooth=True)

    # 4) Beveled gold buckle nestled snugly flush against the front of the hatband (-Y)
    bm_buck = bmesh.new()
    bars = [
        (Vector((0.0, -0.168, 0.808)), (0.044, 0.011, 0.010)),
        (Vector((0.0, -0.168, 0.764)), (0.044, 0.011, 0.010)),
        (Vector((-0.034, -0.168, 0.786)), (0.010, 0.011, 0.025)),
        (Vector((0.034, -0.168, 0.786)), (0.010, 0.011, 0.025)),
        (Vector((0.0, -0.171, 0.786)), (0.006, 0.008, 0.017)),
    ]
    for pos, scale in bars:
        m = Matrix.Translation(pos) @ Matrix.Diagonal((scale[0] * 2.0, scale[1] * 2.0, scale[2] * 2.0, 1.0))
        bmesh.ops.create_cube(bm_buck, size=1.0, matrix=m)
    bmesh.ops.bevel(bm_buck, geom=bm_buck.edges[:], offset=0.002, segments=1, affect="EDGES", clamp_overlap=True)
    tilt_m = Matrix.Translation((0.0, -0.168, 0.786)) @ Matrix.Rotation(math.radians(-14.0), 4, "X") @ Matrix.Translation((0.0, 0.168, -0.786))
    bmesh.ops.transform(bm_buck, matrix=tilt_m, verts=bm_buck.verts)
    buckle_obj = finish_bmesh_object(bm_buck, "Wizard_Hat_Buckle", mat_gold, smooth=False)

    return hat_obj, band_obj, buckle_obj


def build_staff(mat_bark, mat_crystal, mat_gold):
    """Slender gnarled wooden staff (~1.37 m tall) on -X side with 3 prongs cradling glowing diamond crystal."""
    objs = []

    # Main gnarled shaft with subtle organic S-bend and wood knots
    shaft_stations = [
        (Vector((-0.285, -0.068, 0.022)), 0.021, 0.021, 0.0),   # bottom foot safely above Z=0
        (Vector((-0.283, -0.072, 0.150)), 0.022, 0.020, 0.4),
        (Vector((-0.278, -0.079, 0.270)), 0.025, 0.023, 0.9),   # slight lower knot
        (Vector((-0.275, -0.085, 0.365)), 0.020, 0.020, 1.4),   # right hand grip
        (Vector((-0.272, -0.091, 0.560)), 0.020, 0.019, 2.0),
        (Vector((-0.282, -0.099, 0.760)), 0.024, 0.022, 2.7),   # slight upper knot
        (Vector((-0.276, -0.108, 0.950)), 0.021, 0.020, 3.4),
        (Vector((-0.280, -0.118, 1.115)), 0.032, 0.030, 4.6),   # crown fork hub
    ]
    objs.append(build_lofted_tube("Staff_Shaft", shaft_stations, 8, mat_bark, close_start=True, close_end=True, uv_mode="bark"))

    # Gold/brass binding collar right below the fork
    ring_stations = [
        (Vector((-0.280, -0.115, 1.062)), 0.029, 0.028, 0.0),
        (Vector((-0.280, -0.116, 1.078)), 0.031, 0.030, 0.0),
        (Vector((-0.280, -0.117, 1.094)), 0.029, 0.028, 0.0),
    ]
    objs.append(build_lofted_tube("Staff_Binding", ring_stations, 8, mat_gold, close_start=False, close_end=False))

    # 3 organic curved wooden prongs cradling the faceted glowing crystal
    hub = Vector((-0.280, -0.118, 1.110))
    crystal_c = Vector((-0.280, -0.118, 1.258))
    prong_angles = [math.radians(35.0), math.radians(155.0), math.radians(275.0)]
    for idx, ang in enumerate(prong_angles):
        ca, sa = math.cos(ang), math.sin(ang)
        r_dir = Vector((ca, sa, 0.0))
        t_dir = Vector((-sa, ca, 0.0))
        p_stations = [
            (hub + r_dir * 0.014, 0.018, 0.016, 0.0),
            (hub + r_dir * 0.062 + t_dir * 0.014 + Vector((0.0, 0.0, 0.055)), 0.016, 0.014, 0.4),
            (hub + r_dir * 0.092 + t_dir * 0.020 + Vector((0.0, 0.0, 0.130)), 0.012, 0.011, 0.9),
            (hub + r_dir * 0.068 + t_dir * 0.008 + Vector((0.0, 0.0, 0.215)), 0.005, 0.005, 1.5),
        ]
        objs.append(build_lofted_tube(f"Staff_Prong_{idx+1}", p_stations, 6, mat_bark, close_start=True, close_end=True, uv_mode="bark"))

    # Faceted glowing ice-cyan diamond crystal (6-sided asymmetric bipyramid, flat-shaded!)
    bm_cry = bmesh.new()
    uv_layer = bm_cry.loops.layers.uv.new("UVMap")
    n_sides = 6
    mid_ring_hi = []
    mid_ring_lo = []
    for s in range(n_sides):
        ang = s / n_sides * 2.0 * math.pi + 0.25
        rad = 0.082 if s % 2 == 0 else 0.068  # crisp faceted diamond asymmetry!
        mid_ring_hi.append(bm_cry.verts.new(crystal_c + Vector((rad * math.cos(ang), rad * math.sin(ang), 0.022))))
        rad_lo = rad * 0.90
        mid_ring_lo.append(bm_cry.verts.new(crystal_c + Vector((rad_lo * math.cos(ang), rad_lo * math.sin(ang), -0.022))))

    apex_top = bm_cry.verts.new(crystal_c + Vector((0.0, 0.0, 0.122)))  # reaches Z=1.380 m!
    apex_bot = bm_cry.verts.new(crystal_c + Vector((0.0, 0.0, -0.106))) # nestled cleanly in fork hub

    for s in range(n_sides):
        sn = (s + 1) % n_sides
        u0, u1 = s / n_sides, (s + 1) / n_sides
        # Upper pyramid facet
        f_top = bm_cry.faces.new((mid_ring_hi[s], mid_ring_hi[sn], apex_top))
        for lp, uv in zip(f_top.loops, ((u0, 0.56), (u1, 0.56), ((u0 + u1) * 0.5, 0.98))):
            lp[uv_layer].uv = uv
        # Equatorial bevel band
        f_mid = bm_cry.faces.new((mid_ring_lo[s], mid_ring_lo[sn], mid_ring_hi[sn], mid_ring_hi[s]))
        for lp, uv in zip(f_mid.loops, ((u0, 0.42), (u1, 0.42), (u1, 0.56), (u0, 0.56))):
            lp[uv_layer].uv = uv
        # Lower pyramid facet
        f_bot = bm_cry.faces.new((mid_ring_lo[sn], mid_ring_lo[s], apex_bot))
        for lp, uv in zip(f_bot.loops, ((u1, 0.42), (u0, 0.42), ((u0 + u1) * 0.5, 0.04))):
            lp[uv_layer].uv = uv

    cry_obj = finish_bmesh_object(bm_cry, "Staff_Crystal", mat_crystal, smooth=False)
    objs.append(cry_obj)

    return objs, crystal_c


def create_armature():
    arm_data = bpy.data.armatures.new("Wizard_Armature")
    arm_obj = bpy.data.objects.new("Wizard_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.use_connect = False
        if parent is not None:
            b.parent = eb[parent]
        return b

    add_bone("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.14))
    add_bone("Pelvis_Cloak", (0.0, 0.0, 0.14), (0.0, 0.0, 0.51), "Root")
    add_bone("Foot_L", (0.090, 0.000, 0.030), (0.090, -0.100, 0.030), "Root")
    add_bone("Foot_R", (-0.090, 0.000, 0.030), (-0.090, -0.100, 0.030), "Root")
    add_bone("Head", (0.0, -0.010, 0.530), (0.0, -0.012, 0.745), "Pelvis_Cloak")
    add_bone("Hat_Mid", (0.0, 0.008, 0.758), (0.080, 0.060, 1.005), "Head")
    add_bone("Hat_Tip", (0.080, 0.060, 1.005), (0.222, 0.170, 1.292), "Hat_Mid")
    add_bone("Arm_R", (-0.145, -0.018, 0.485), (-0.275, -0.085, 0.365), "Pelvis_Cloak")
    add_bone("Staff", (-0.275, -0.085, 0.365), (-0.280, -0.118, 1.258), "Arm_R")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def assign_weight(obj, bone_name, weight=1.0):
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    idxs = [v.index for v in obj.data.vertices]
    vg.add(idxs, weight, "REPLACE")


def skin_parts(arm_obj, cloak_obj, clasp_obj, sleeve_entries, boot_entries, head_objs, hat_obj, band_obj, buckle_obj, staff_objs):
    """Apply clean mathematical skin weights, join into one unified wizard mesh for efficient export."""
    all_objs = []

    # Cloak: Pelvis_Cloak up to Z=0.49, smoothly blends toward Head at upper collar Z=0.49..0.585
    vg_pc = cloak_obj.vertex_groups.new(name="Pelvis_Cloak")
    vg_hd = cloak_obj.vertex_groups.new(name="Head")
    for v in cloak_obj.data.vertices:
        z = v.co.z
        if z <= 0.490:
            vg_pc.add([v.index], 1.0, "REPLACE")
        elif z >= 0.585:
            vg_hd.add([v.index], 1.0, "REPLACE")
        else:
            t = (z - 0.490) / (0.585 - 0.490)
            t = t * t * (3.0 - 2.0 * t)
            vg_hd.add([v.index], t, "REPLACE")
            vg_pc.add([v.index], 1.0 - t, "REPLACE")
    all_objs.append(cloak_obj)

    assign_weight(clasp_obj, "Pelvis_Cloak", 0.65)
    assign_weight(clasp_obj, "Head", 0.35)
    all_objs.append(clasp_obj)

    # Sleeves & hands
    for bone_name, obj in sleeve_entries:
        if obj.name == "Sleeve_R":
            vg_p = obj.vertex_groups.new(name="Pelvis_Cloak")
            vg_a = obj.vertex_groups.new(name="Arm_R")
            for v in obj.data.vertices:
                # Blend shoulder (-0.12) to mid-arm (-0.21)
                t = max(0.0, min(1.0, (-v.co.x - 0.125) / 0.085))
                t = t * t * (3.0 - 2.0 * t)
                if t > 0.001:
                    vg_a.add([v.index], t, "REPLACE")
                if 1.0 - t > 0.001:
                    vg_p.add([v.index], 1.0 - t, "REPLACE")
        else:
            assign_weight(obj, bone_name, 1.0)
        all_objs.append(obj)

    # Boots
    for bone_name, obj in boot_entries:
        assign_weight(obj, bone_name, 1.0)
        all_objs.append(obj)

    # Head, cowl, eyes
    for obj in head_objs:
        assign_weight(obj, "Head", 1.0)
        all_objs.append(obj)

    # Hat: smooth blend from Head (brim/base) -> Hat_Mid -> Hat_Tip!
    vg_hh = hat_obj.vertex_groups.new(name="Head")
    vg_hm = hat_obj.vertex_groups.new(name="Hat_Mid")
    vg_ht = hat_obj.vertex_groups.new(name="Hat_Tip")
    for v in hat_obj.data.vertices:
        z = v.co.z
        if z <= 0.805:
            vg_hh.add([v.index], 1.0, "REPLACE")
        elif z < 0.915:
            t = (z - 0.805) / (0.915 - 0.805)
            vg_hh.add([v.index], 1.0 - t, "REPLACE")
            vg_hm.add([v.index], t, "REPLACE")
        elif z <= 0.985:
            vg_hm.add([v.index], 1.0, "REPLACE")
        elif z < 1.105:
            t = (z - 0.985) / (1.105 - 0.985)
            vg_hm.add([v.index], 1.0 - t, "REPLACE")
            vg_ht.add([v.index], t, "REPLACE")
        else:
            vg_ht.add([v.index], 1.0, "REPLACE")
    all_objs.append(hat_obj)

    assign_weight(band_obj, "Head", 1.0)
    all_objs.append(band_obj)
    assign_weight(buckle_obj, "Head", 1.0)
    all_objs.append(buckle_obj)

    # Staff & crystal
    for obj in staff_objs:
        assign_weight(obj, "Staff", 1.0)
        all_objs.append(obj)

    # Join all parts into one clean skinned mesh object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.join()
    wizard_mesh = bpy.context.view_layer.objects.active
    wizard_mesh.name = "Wizard_Mesh"
    wizard_mesh.data.name = "Wizard_Mesh"

    # Normalize weights cleanly & parent with Armature modifier
    bpy.ops.object.mode_set(mode="OBJECT")
    wizard_mesh.parent = arm_obj
    mod = wizard_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    # Verify every vertex has non-zero normalized weight
    unweighted = 0
    for v in wizard_mesh.data.vertices:
        tot = sum(g.weight for g in v.groups)
        if tot < 1e-4:
            unweighted += 1
        elif abs(tot - 1.0) > 1e-4:
            for g in v.groups:
                g.weight /= tot
    log(f"Joined Wizard_Mesh: {len(wizard_mesh.data.vertices)} verts, unweighted={unweighted}")
    return wizard_mesh


def pose_bone_world(arm_obj, bone_name, world_offset=(0.0, 0.0, 0.0), world_rot_deg=(0.0, 0.0, 0.0)):
    """Convert desired world-space offset and Euler XYZ degrees into pose bone local QUATERNION channels."""
    pb = arm_obj.pose.bones[bone_name]
    rest_mat3 = pb.bone.matrix_local.to_3x3()
    rest_inv = rest_mat3.inverted()

    loc_local = rest_inv @ Vector(world_offset)
    pb.location = loc_local

    rx, ry, rz = (math.radians(a) for a in world_rot_deg)
    rot_world = Euler((rx, ry, rz), "XYZ").to_matrix()
    rot_local = rest_inv @ rot_world @ rest_mat3
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = rot_local.to_quaternion()


def key_all_bones(arm_obj, frame):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def set_action_constant(action):
    count = 0
    for fc in iter_action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
            count += 1
    return count


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def build_animations(arm_obj):
    arm_obj.animation_data_create()
    bpy.context.scene.render.fps = 24
    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = 16

    # ---------------- 1) WALK (16 frames, 8 stepped poses on twos + frame 16 loop = frame 0) ----------------
    walk_action = bpy.data.actions.new(name="Walk")
    walk_action.use_fake_user = True
    arm_obj.animation_data.action = walk_action

    # 8 distinct poses at frames 0, 2, 4, 6, 8, 10, 12, 14 (and 16 == 0)
    # Forward in Blender is -Y!
    # Head travel (incl. pitch lever arm) tuned cleanly into 13-15.5 cm pigeon head-bob!
    # Stance foot stays flat (pitch=0, Z=0.000); lifted foot clears ground cleanly (never < 0.000).
    walk_poses = [
        # f0: Left foot planted flat, head tucked BACK
        {
            "Pelvis_Cloak": ((0.000, 0.000, 0.004), (1.5, -3.5, -5.0)),
            "Foot_L":       ((0.000, -0.072, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, 0.068, 0.028), (-10.0, 0.0, 0.0)),
            "Head":         ((0.000, 0.044, 0.000), (-5.5, 2.5, 3.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (5.0, -4.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (9.0, -7.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.016), (6.0, 0.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (-4.0, 2.5, 0.0)),
        },
        # f2: Weight load, head tucked MAX back (primed to snap!)
        {
            "Pelvis_Cloak": ((0.005, 0.000, 0.000), (0.0, -4.5, -3.5)),
            "Foot_L":       ((0.000, -0.040, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, 0.036, 0.056), (-14.0, 0.0, 0.0)),
            "Head":         ((0.000, 0.054, -0.004), (-7.0, 3.0, 2.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (8.0, -6.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (14.0, -10.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.022), (8.0, 1.5, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (-5.5, 3.0, 0.0)),
        },
        # f4: Passing stride — SIGNATURE PIGEON SNAP FORWARD THRUST! (~14.5 cm travel!)
        {
            "Pelvis_Cloak": ((0.000, 0.000, 0.030), (-3.0, 2.0, 3.0)),
            "Foot_L":       ((0.000, 0.004, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, -0.028, 0.058), (-6.0, 0.0, 0.0)),
            "Head":         ((0.000, -0.056, 0.010), (9.5, -2.0, -2.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (-11.0, 4.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (-16.0, 8.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.024), (-7.0, -2.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (4.5, -2.5, 0.0)),
        },
        # f6: Forward settle, right foot swinging forward
        {
            "Pelvis_Cloak": ((-0.004, 0.000, 0.016), (-1.5, 3.5, 4.5)),
            "Foot_L":       ((0.000, 0.044, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, -0.062, 0.034), (4.0, 0.0, 0.0)),
            "Head":         ((0.000, -0.030, 0.004), (4.0, -2.5, -3.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (8.0, 5.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (14.0, 9.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.020), (-9.0, -2.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (5.5, -3.5, 0.0)),
        },
        # f8: Right foot planted flat, head tucked BACK (mirror beat)
        {
            "Pelvis_Cloak": ((0.000, 0.000, 0.004), (1.5, 3.5, 5.0)),
            "Foot_L":       ((0.000, 0.068, 0.028), (-10.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, -0.072, 0.000), (0.0, 0.0, 0.0)),
            "Head":         ((0.000, 0.044, 0.000), (-5.5, -2.5, -3.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (5.0, 4.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (9.0, 7.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.016), (-5.0, 0.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (3.5, -2.0, 0.0)),
        },
        # f10: Weight load 2, head tucked MAX back
        {
            "Pelvis_Cloak": ((-0.005, 0.000, 0.000), (0.0, 4.5, 3.5)),
            "Foot_L":       ((0.000, 0.036, 0.056), (-14.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, -0.040, 0.000), (0.0, 0.0, 0.0)),
            "Head":         ((0.000, 0.054, -0.004), (-7.0, -3.0, -2.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (8.0, 6.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (14.0, 10.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.018), (-7.5, -1.5, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (5.0, -2.5, 0.0)),
        },
        # f12: Passing stride 2 — SIGNATURE PIGEON SNAP FORWARD THRUST!
        {
            "Pelvis_Cloak": ((0.000, 0.000, 0.030), (-3.0, -2.0, -3.0)),
            "Foot_L":       ((0.000, -0.028, 0.058), (-6.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, 0.004, 0.000), (0.0, 0.0, 0.0)),
            "Head":         ((0.000, -0.056, 0.010), (9.5, 2.0, 2.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (-11.0, -4.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (-16.0, -8.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.024), (7.0, 2.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (-4.5, 2.5, 0.0)),
        },
        # f14: Forward settle 2
        {
            "Pelvis_Cloak": ((0.004, 0.000, 0.016), (-1.5, -3.5, -4.5)),
            "Foot_L":       ((0.000, -0.062, 0.034), (4.0, 0.0, 0.0)),
            "Foot_R":       ((0.000, 0.044, 0.000), (0.0, 0.0, 0.0)),
            "Head":         ((0.000, -0.030, 0.004), (4.0, 2.5, 3.0)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (8.0, -5.0, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (14.0, -9.0, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.020), (8.5, 2.0, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (-5.5, 3.5, 0.0)),
        },
    ]

    for idx, pose in enumerate(walk_poses):
        clear_pose(arm_obj)
        for bname, (woff, wrot) in pose.items():
            pose_bone_world(arm_obj, bname, woff, wrot)
        key_all_bones(arm_obj, idx * 2)

    # Seamless loop frame 16 == frame 0
    clear_pose(arm_obj)
    for bname, (woff, wrot) in walk_poses[0].items():
        pose_bone_world(arm_obj, bname, woff, wrot)
    key_all_bones(arm_obj, 16)
    wk_count = set_action_constant(walk_action)
    log(f"Action 'Walk': {len(walk_poses)} stepped poses (+loop f16), {wk_count} CONSTANT keyframes")

    # ---------------- 2) IDLE (16 frames, 8 stepped poses on twos + frame 16 loop = frame 0) ----------------
    idle_action = bpy.data.actions.new(name="Idle")
    idle_action.use_fake_user = True
    arm_obj.animation_data.action = idle_action

    idle_poses = []
    for idx in range(8):
        ang = idx / 8.0 * 2.0 * math.pi
        breath = 0.5 - 0.5 * math.cos(ang)  # 0 -> 1 -> 0
        lag = math.sin(ang - 0.65)
        sway = math.sin(ang)
        idle_poses.append({
            "Pelvis_Cloak": ((0.0, 0.0, 0.016 * breath), (1.0 * sway, 1.2 * sway, 0.0)),
            "Foot_L":       ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            "Foot_R":       ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
            "Head":         ((0.0, -0.010 * breath, 0.008 * breath), (2.2 * breath - 1.0, 1.8 * sway, 1.0 * sway)),
            "Hat_Mid":      ((0.0, 0.0, 0.0), (2.6 * lag, 2.2 * lag, 0.0)),
            "Hat_Tip":      ((0.0, 0.0, 0.0), (4.5 * lag, 3.6 * lag, 0.0)),
            "Arm_R":        ((0.0, 0.0, 0.014 * breath), (2.2 * lag, 1.2 * sway, 0.0)),
            "Staff":        ((0.0, 0.0, 0.0), (-2.0 * lag, 1.8 * sway, 0.0)),
        })

    for idx, pose in enumerate(idle_poses):
        clear_pose(arm_obj)
        for bname, (woff, wrot) in pose.items():
            pose_bone_world(arm_obj, bname, woff, wrot)
        key_all_bones(arm_obj, idx * 2)

    clear_pose(arm_obj)
    for bname, (woff, wrot) in idle_poses[0].items():
        pose_bone_world(arm_obj, bname, woff, wrot)
    key_all_bones(arm_obj, 16)
    id_count = set_action_constant(idle_action)
    log(f"Action 'Idle': {len(idle_poses)} stepped poses (+loop f16), {id_count} CONSTANT keyframes")

    # Push both actions to NLA tracks so glTF exports both cleanly!
    arm_obj.animation_data.action = None
    for act in (walk_action, idle_action):
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = act.name
        strip = track.strips.new(act.name, 0, act)
        strip.name = act.name
        strip.action_frame_start = 0
        strip.action_frame_end = 16
        track.mute = False

    return walk_action, idle_action


def measure_character(wizard_mesh, arm_obj, walk_action, idle_action):
    deps = bpy.context.evaluated_depsgraph_get()
    # Rest pose bounds
    clear_pose(arm_obj)
    arm_obj.animation_data.action = None
    bpy.context.view_layer.update()
    ev = wizard_mesh.evaluated_get(deps)
    mesh_eval = ev.to_mesh()
    mesh_eval.calc_loop_triangles()
    tri_count = len(mesh_eval.loop_triangles)
    mat_count = len(wizard_mesh.data.materials)

    world_co = [wizard_mesh.matrix_world @ v.co for v in mesh_eval.vertices]
    zs = [p.z for p in world_co]
    body_h = max(zs) - min(zs)
    min_z_rest = min(zs)

    # Measure staff height specifically via Staff vertex group
    staff_vg_idx = wizard_mesh.vertex_groups["Staff"].index
    staff_zs = [
        (wizard_mesh.matrix_world @ v.co).z
        for v in mesh_eval.vertices
        if any(g.group == staff_vg_idx and g.weight > 0.5 for g in v.groups)
    ]
    staff_h = max(staff_zs) - min(staff_zs) if staff_zs else 0.0
    staff_min_z = min(staff_zs) if staff_zs else 0.0
    staff_max_z = max(staff_zs) if staff_zs else 0.0

    # Measure head/hat rest height excluding staff
    body_zs = [
        (wizard_mesh.matrix_world @ v.co).z
        for v in mesh_eval.vertices
        if not any(g.group == staff_vg_idx and g.weight > 0.5 for g in v.groups)
    ]
    wizard_body_h = max(body_zs) - min(body_zs)
    wizard_body_min = min(body_zs)
    wizard_body_max = max(body_zs)
    ev.to_mesh_clear()

    # Check Walk head travel & floor contact across all 16 frames
    arm_obj.animation_data.action = walk_action
    head_ys = []
    head_center_ys = []
    walk_min_z = 999.0
    walk_staff_min_z = 999.0
    for f in range(0, 17, 2):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        head_pb = arm_obj.pose.bones["Head"]
        head_world = arm_obj.matrix_world @ head_pb.tail
        head_mid = arm_obj.matrix_world @ ((head_pb.head + head_pb.tail) * 0.5)
        head_ys.append(head_world.y)
        head_center_ys.append(head_mid.y)

        ev = wizard_mesh.evaluated_get(deps)
        me = ev.to_mesh()
        f_zs = [(wizard_mesh.matrix_world @ v.co).z for v in me.vertices]
        s_zs = [
            (wizard_mesh.matrix_world @ v.co).z
            for v in me.vertices
            if any(g.group == staff_vg_idx and g.weight > 0.5 for g in v.groups)
        ]
        walk_min_z = min(walk_min_z, min(f_zs))
        if s_zs:
            walk_staff_min_z = min(walk_staff_min_z, min(s_zs))
        ev.to_mesh_clear()

    walk_head_travel_cm = (max(head_ys) - min(head_ys)) * 100.0
    walk_head_center_cm = (max(head_center_ys) - min(head_center_ys)) * 100.0

    # Check Idle floor contact
    arm_obj.animation_data.action = idle_action
    idle_min_z = 999.0
    for f in range(0, 17, 2):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = wizard_mesh.evaluated_get(deps)
        me = ev.to_mesh()
        f_zs = [(wizard_mesh.matrix_world @ v.co).z for v in me.vertices]
        idle_min_z = min(idle_min_z, min(f_zs))
        ev.to_mesh_clear()

    # Reset back to rest pose
    arm_obj.animation_data.action = None
    clear_pose(arm_obj)
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()

    # Also check triangle count per material
    log(f"--- MEASUREMENTS ---")
    log(f"Triangles: {tri_count}")
    log(f"Materials: {mat_count} -> {[m.name for m in wizard_mesh.data.materials]}")
    log(f"Bones: {len(arm_obj.data.bones)} -> {[b.name for b in arm_obj.data.bones]}")
    log(f"Wizard body height: {wizard_body_h:.3f} m (Z={wizard_body_min:.3f}..{wizard_body_max:.3f})")
    log(f"Overall height (incl staff): {body_h:.3f} m (rest min Z={min_z_rest:.4f})")
    log(f"Staff height: {staff_h:.3f} m (Z={staff_min_z:.4f}..{staff_max_z:.4f})")
    log(f"Walk head travel (Y forward/back): top={walk_head_travel_cm:.2f} cm, center={walk_head_center_cm:.2f} cm")
    log(f"Walk floor-contact min Z: overall={walk_min_z:.4f} m, staff={walk_staff_min_z:.4f} m")
    log(f"Idle floor-contact min Z: {idle_min_z:.4f} m")


def export_glb(arm_obj, wizard_mesh):
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    wizard_mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    # Keep NLA tracks active for dual-action export; inspect valid exporter kwargs safely
    valid_props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    # Log any animation-related exporter props for transparency
    anim_props = sorted([p for p in valid_props if "anim" in p or "sampl" in p or "interp" in p or "nla" in p])
    log(f"glTF anim props available: {anim_props}")

    kwargs = dict(
        filepath=GLB_PATH,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_skins=True,
        export_animations=True,
        export_frame_range=False,
        export_frame_step=2,
        export_force_sampling=False,
        export_nla_strips=False,
        export_optimize_animation_size=False,
        export_def_bones=False,
        export_anim_slide_to_zero=False,
    )
    if "export_animation_mode" in valid_props:
        kwargs["export_animation_mode"] = "ACTIONS"
    if "export_sampling_interpolation_fallback" in valid_props:
        kwargs["export_sampling_interpolation_fallback"] = "STEP"
    if "export_image_format" in valid_props:
        kwargs["export_image_format"] = "AUTO"

    # Drop any unsupported keys safely
    filtered = {k: v for k, v in kwargs.items() if k in valid_props}
    dropped = sorted(set(kwargs.keys()) - set(filtered.keys()))
    if dropped:
        log(f"glTF export dropped unsupported kwargs: {dropped}")

    # In ACTIONS mode with fake_user actions, Blender exports every action cleanly without NLA resampling
    arm_obj.animation_data.action = None
    for t in arm_obj.animation_data.nla_tracks:
        t.mute = True

    bpy.ops.export_scene.gltf(**filtered)
    glb_bytes = os.path.getsize(GLB_PATH)
    log(f"Exported GLB: {GLB_PATH} ({glb_bytes} bytes)")

    # Log actual glTF animation sampler interpolations & image sampler filters
    try:
        import json, struct
        with open(GLB_PATH, "rb") as f:
            magic, ver, total = struct.unpack("<III", f.read(12))
            clen, ctype = struct.unpack("<II", f.read(8))
            gltf = json.loads(f.read(clen).decode("utf-8"))
        interps = {}
        for a in gltf.get("animations", []):
            counts = {}
            for sp in a.get("samplers", []):
                m = sp.get("interpolation", "LINEAR")
                counts[m] = counts.get(m, 0) + 1
            interps[a.get("name", "?")] = counts
        log(f"glTF exported anim interpolations: {interps}")
    except Exception as e:
        log(f"Could not inspect GLB JSON: {e}")


def point_camera_at(cam_obj, target):
    direction = Vector(target) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def setup_studio_and_render(arm_obj, walk_action, crystal_center):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = False  # safe across minimal Blender builds
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.exposure = 0.25

    # World backdrop #120A2E
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_linear_rgba("#120A2E")
        bg.inputs["Strength"].default_value = 0.85

    # Studio floor disc catching grounded contact shadows
    studio_col = bpy.data.collections.new("Studio_Temp")
    scene.collection.children.link(studio_col)

    bm_floor = bmesh.new()
    bmesh.ops.create_circle(bm_floor, cap_ends=True, radius=2.6, segments=48)
    mat_floor = make_solid_material("Mat_Studio_Floor", "#1A103D", roughness=0.92, specular=0.12)
    floor_obj = finish_bmesh_object(bm_floor, "Studio_Floor", mat_floor, smooth=True, collection=studio_col)
    floor_obj.location = (0.0, 0.0, -0.001)

    def add_light(name, ltype, loc, color_hex, energy, size=1.0, target=None):
        ld = bpy.data.lights.new(name=name, type=ltype)
        ld.color = hex_to_linear_rgba(color_hex)[:3]
        ld.energy = energy
        if ltype == "AREA":
            ld.size = size
        elif ltype == "POINT":
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        lo.location = Vector(loc)
        studio_col.objects.link(lo)
        if target is not None:
            direction = Vector(target) - lo.location
            lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    # Warm amber key (left), cool cyan rim (right), soft violet fill, top bounce
    key_l = add_light("Key_Amber", "AREA", (-2.2, -1.6, 2.3), "#FFB82A", 145.0, size=1.5, target=(0.0, 0.0, 0.65))
    rim_l = add_light("Rim_Cyan", "AREA", (2.1, 1.5, 1.9), "#38EEFF", 130.0, size=1.3, target=(0.0, 0.0, 0.72))
    fill_l = add_light("Fill_Lavender", "AREA", (1.6, -2.2, 1.2), "#9E78FF", 78.0, size=2.4, target=(0.0, 0.0, 0.55))
    back_l = add_light("Back_Amber_Moon", "AREA", (-0.8, 2.5, 1.5), "#FFCF70", 78.0, size=1.6, target=(0.0, 0.0, 0.45))

    # Subtle glowing crystal accent light
    cry_l = add_light("Crystal_Glow", "POINT", crystal_center, "#4FF2FF", 10.5, size=0.14)

    cam_data = bpy.data.cameras.new("RenderCam")
    cam_data.lens = 52.0
    cam_obj = bpy.data.objects.new("RenderCam", cam_data)
    studio_col.objects.link(cam_obj)
    scene.camera = cam_obj

    target = Vector((-0.03, 0.00, 0.67))
    # Views: (filename, cam_loc, target, action_or_none, frame, back_key_energy)
    views = [
        ("view_back_34.png", Vector((1.88, 2.02, 1.32)), Vector((0.02, 0.0, 0.64)), None, 0, 120.0),
        ("view_front_34.png", Vector((-1.42, -2.25, 1.22)), Vector((-0.02, 0.0, 0.64)), None, 0, 62.0),
        ("view_side.png", Vector((2.72, -0.05, 0.74)), Vector((0.00, 0.0, 0.64)), None, 0, 82.0),
        ("view_walk_thrust.png", Vector((2.40, -0.92, 0.84)), Vector((-0.01, -0.05, 0.64)), walk_action, 4, 72.0),
    ]

    # Disable NLA while posing specific frames for render
    for t in arm_obj.animation_data.nla_tracks:
        t.mute = True

    for fname, cam_loc, tgt, act, frame, b_energy in views:
        arm_obj.animation_data.action = act
        if act is None:
            clear_pose(arm_obj)
        scene.frame_set(frame)
        bpy.context.view_layer.update()

        back_l.data.energy = b_energy
        cam_obj.location = cam_loc
        point_camera_at(cam_obj, tgt)

        # Track crystal light to posed staff crystal position
        staff_pb = arm_obj.pose.bones["Staff"]
        cry_l.location = arm_obj.matrix_world @ staff_pb.tail

        out_path = os.path.join(OUT_DIR, fname)
        scene.render.filepath = out_path
        log(f"Rendering {fname} (action={act.name if act else 'Rest'}, frame={frame})...")
        bpy.ops.render.render(write_still=True)

    # Restore NLA cleanly
    arm_obj.animation_data.action = None
    clear_pose(arm_obj)
    for t in arm_obj.animation_data.nla_tracks:
        t.mute = False


def main():
    log(f"Starting Contender C (Gemini Helium High) build on Blender {bpy.app.version_string}")
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Load and pack read-only textures
    img_cloak = load_packed_image(CLOAK_TEX, "wizard_cloak.png")
    img_crystal = load_packed_image(CRYSTAL_TEX, "crystal_facet.png")
    img_bark = load_packed_image(BARK_TEX, "bark.png")
    analyze_cloak_texture(img_cloak)

    # Materials
    mat_cloak = make_image_material("Mat_Cloak", img_cloak, roughness=0.84, specular=0.18)
    mat_hat_violet = make_solid_material("Mat_Hat_Violet", "#6D20D8", roughness=0.80, specular=0.20)
    mat_gold = make_solid_material("Mat_Gold_Trim", "#FFB82A", roughness=0.38, metallic=0.55, specular=0.50)
    mat_shadow = make_solid_material("Mat_Shadow_Face", "#0D071B", roughness=0.96, specular=0.04)
    mat_eyes = make_solid_material("Mat_Eyes", "#FFD64A", roughness=0.25, emission_hex="#FFD64A", emission_strength=4.5)
    mat_boots = make_solid_material("Mat_Boots", "#24162F", roughness=0.58, specular=0.30)
    mat_hand = make_solid_material("Mat_Hand", "#B47462", roughness=0.72, specular=0.18)
    mat_bark = make_image_material("Mat_Bark", img_bark, roughness=0.88, specular=0.15)
    mat_crystal = make_image_material("Mat_Crystal", img_crystal, roughness=0.16, specular=0.75, emission_strength=2.6)

    # Geometry
    cloak_obj, clasp_obj = build_cloak(mat_cloak, mat_gold)
    sleeve_entries = build_sleeves_and_hands(mat_hat_violet, mat_gold, mat_shadow, mat_hand)
    boot_entries = build_boots(mat_boots)
    head_objs = build_head_and_eyes(mat_shadow, mat_hat_violet, mat_eyes)
    hat_obj, band_obj, buckle_obj = build_hat(mat_hat_violet, mat_gold)
    staff_objs, crystal_center = build_staff(mat_bark, mat_crystal, mat_gold)

    # Rig & skin
    arm_obj = create_armature()
    wizard_mesh = skin_parts(
        arm_obj, cloak_obj, clasp_obj, sleeve_entries, boot_entries,
        head_objs, hat_obj, band_obj, buckle_obj, staff_objs,
    )

    # Animations
    walk_action, idle_action = build_animations(arm_obj)

    # Measure
    measure_character(wizard_mesh, arm_obj, walk_action, idle_action)

    # Export GLB BEFORE adding temporary studio lights/floor
    export_glb(arm_obj, wizard_mesh)

    # Render Cycles turnaround views
    setup_studio_and_render(arm_obj, walk_action, crystal_center)

    # Save .blend
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"Saved blend file: {BLEND_PATH}")
    log("BUILD COMPLETE SUCCESS")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FATAL ERROR:\n" + traceback.format_exc())
        sys.exit(1)
