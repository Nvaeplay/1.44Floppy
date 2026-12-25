import bpy
import bmesh
import math
import os
import traceback
from mathutils import Vector, Matrix, Euler

OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\neon"
TEX_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\assets\textures"
REPORT_PATH = os.path.join(OUT_DIR, "build_report.txt")
GLB_PATH = os.path.join(OUT_DIR, "wizard.glb")

CLOAK_TEX = os.path.join(TEX_DIR, "wizard_cloak.png")
CRYSTAL_TEX = os.path.join(TEX_DIR, "crystal_facet.png")
BARK_TEX = os.path.join(TEX_DIR, "bark.png")

os.makedirs(OUT_DIR, exist_ok=True)
log_lines = []


def log(msg):
    log_lines.append(str(msg))


def srgb_to_linear(hex_str):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

    def c(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return (c(r), c(g), c(b), 1.0)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load_packed_image(filepath):
    img = bpy.data.images.load(filepath, check_existing=True)
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_materials():
    mats = {}

    def new_principled(name):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (400, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (100, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat, nt, bsdf

    # 1. Cloak (wizard_cloak.png, Closest)
    mat, nt, bsdf = new_principled("Mat_Cloak")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-260, 100)
    tex.image = load_packed_image(CLOAK_TEX)
    tex.interpolation = "Closest"
    tex.extension = "REPEAT"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.84
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15
    mats["cloak"] = mat

    # 2. Hat Royal Violet
    mat, nt, bsdf = new_principled("Mat_Hat_Violet")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear("#6C22DB")
    bsdf.inputs["Roughness"].default_value = 0.80
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    mats["hat"] = mat

    # 3. Hatband & Trim Gold
    mat, nt, bsdf = new_principled("Mat_Gold_Trim")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear("#FFB82A")
    bsdf.inputs["Metallic"].default_value = 0.62
    bsdf.inputs["Roughness"].default_value = 0.30
    mats["gold"] = mat

    # 4. Shadowed Head / Cowl Interior / Hands
    mat, nt, bsdf = new_principled("Mat_Shadow_Cowl")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear("#090518")
    bsdf.inputs["Roughness"].default_value = 0.96
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.04
    mats["shadow"] = mat

    # 5. Glowing Amber Eyes
    mat, nt, bsdf = new_principled("Mat_Eyes_Amber")
    amber = srgb_to_linear("#FFD64A")
    bsdf.inputs["Base Color"].default_value = amber
    bsdf.inputs["Roughness"].default_value = 0.18
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = amber
        bsdf.inputs["Emission Strength"].default_value = 4.5
    mats["eyes"] = mat

    # 6. Stubby Dark Leather Boots
    mat, nt, bsdf = new_principled("Mat_Boots_Leather")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear("#351D3D")
    bsdf.inputs["Roughness"].default_value = 0.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.32
    mats["boots"] = mat

    # 7. Gnarled Staff Bark (bark.png, Closest)
    mat, nt, bsdf = new_principled("Mat_Staff_Bark")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-260, 100)
    tex.image = load_packed_image(BARK_TEX)
    tex.interpolation = "Closest"
    tex.extension = "REPEAT"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12
    mats["bark"] = mat

    # 8. Faceted Ice-Cyan Crystal (crystal_facet.png, Closest + Cyan Emission)
    mat, nt, bsdf = new_principled("Mat_Crystal_Cyan")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-320, 120)
    tex.image = load_packed_image(CRYSTAL_TEX)
    tex.interpolation = "Closest"
    tex.extension = "REPEAT"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.10
    bsdf.inputs["Metallic"].default_value = 0.05
    if "Emission Color" in bsdf.inputs:
        mix_em = nt.nodes.new("ShaderNodeMix")
        mix_em.data_type = "RGBA"
        mix_em.location = (-100, -80)
        mix_em.inputs["Factor"].default_value = 0.35
        mix_em.inputs["B"].default_value = srgb_to_linear("#38EEFF")
        nt.links.new(tex.outputs["Color"], mix_em.inputs["A"])
        nt.links.new(mix_em.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 2.6
    mats["crystal"] = mat

    return mats


def create_mesh_object(name, bm, material):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def set_smooth_shading(obj, smooth=True):
    mesh = obj.data
    vals = [smooth] * len(mesh.polygons)
    if vals:
        mesh.polygons.foreach_set("use_smooth", vals)


def add_loft_rings(bm, rings, closed_u=True, cap_start=False, cap_end=False,
                   uv_layer=None, u_vals=None, v_vals=None, mat_idx=0):
    """Build quad strips between rings of vertices (each ring is list of BMVert).
    When uv_layer is given and closed_u is True, seam U wrapping is handled cleanly."""
    n_rings = len(rings)
    n_seg = len(rings[0])
    faces = []
    for r in range(n_rings - 1):
        ring_a = rings[r]
        ring_b = rings[r + 1]
        seg_count = n_seg if closed_u else (n_seg - 1)
        for i in range(seg_count):
            ni = (i + 1) % n_seg
            v0 = ring_a[i]
            v1 = ring_a[ni]
            v2 = ring_b[ni]
            v3 = ring_b[i]
            if len({v0, v1, v2, v3}) < 3:
                continue
            try:
                f = bm.faces.new((v0, v1, v2, v3))
            except ValueError:
                continue
            f.material_index = mat_idx
            faces.append(f)
            if uv_layer is not None and u_vals is not None and v_vals is not None:
                u0 = u_vals[i]
                u1 = u_vals[i + 1] if (i + 1) < len(u_vals) else 1.0
                va = v_vals[r]
                vb = v_vals[r + 1]
                f.loops[0][uv_layer].uv = (u0, va)
                f.loops[1][uv_layer].uv = (u1, va)
                f.loops[2][uv_layer].uv = (u1, vb)
                f.loops[3][uv_layer].uv = (u0, vb)
    if cap_start:
        try:
            f = bm.faces.new(list(reversed(rings[0])))
            f.material_index = mat_idx
            faces.append(f)
        except ValueError:
            pass
    if cap_end:
        try:
            f = bm.faces.new(list(rings[-1]))
            f.material_index = mat_idx
            faces.append(f)
        except ValueError:
            pass
    return faces


def build_cloak(mat_cloak, mat_shadow):
    """Sweeping fluted bell cloak with clean cylindrical UV unwrap onto wizard_cloak.png.
    Front seam at -Y (u=0/1), back center at +Y (u=0.50 -> upright golden crescent moon)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_seg = 28
    # Vertical profile: (z, rx, ry, back_bias_y, flute_amp, v_coord)
    profile = [
        (0.115, 0.335, 0.320, 0.036, 0.070, 0.015),  # hem outer edge (gold trim sits at V~0.04-0.08)
        (0.170, 0.316, 0.304, 0.030, 0.064, 0.115),
        (0.240, 0.290, 0.278, 0.024, 0.054, 0.250),
        (0.320, 0.260, 0.250, 0.018, 0.044, 0.400),
        (0.405, 0.234, 0.224, 0.012, 0.034, 0.555),  # crescent moon middle
        (0.490, 0.212, 0.200, 0.008, 0.022, 0.715),
        (0.575, 0.196, 0.178, 0.002, 0.012, 0.865),  # rounded shoulders
        (0.635, 0.165, 0.152, 0.000, 0.006, 0.945),
        (0.668, 0.138, 0.132, -0.004, 0.002, 0.985),  # collar top
    ]

    outer_rings = []
    u_vals = [i / n_seg for i in range(n_seg + 1)]
    v_vals = [p[5] for p in profile]

    for (z, rx, ry, by, famp, _) in profile:
        ring = []
        for i in range(n_seg):
            u = i / n_seg
            theta = u * 2.0 * math.pi
            # u=0 -> (0, -ry) front; u=0.25 -> (+rx, 0) left; u=0.5 -> (0, +ry) back; u=0.75 -> (-rx, 0) right
            # 9 flutes with crest at theta=pi (back) so crescent moon sits on a smooth broad fold
            flute = 1.0 + famp * math.cos(9.0 * (theta - math.pi))
            # Slight hem wave + tiny front arch so stubby boots peek out cleanly
            z_off = 0.0
            if z < 0.18:
                hem_w = 1.0 - (z - 0.115) / 0.065
                z_off = (0.008 * math.cos(9.0 * (theta - math.pi)) + 0.014 * max(0.0, math.cos(theta))) * hem_w
            x = rx * flute * math.sin(theta)
            y = -ry * flute * math.cos(theta) + by
            ring.append(bm.verts.new((x, y, z + z_off)))
        outer_rings.append(ring)

    add_loft_rings(bm, outer_rings, closed_u=True, uv_layer=uv_layer, u_vals=u_vals, v_vals=v_vals, mat_idx=0)

    # Watertight tucked inner hem & dark interior skirt so cloak is solid from underneath
    inner_hem = []
    inner_mid = []
    for i in range(n_seg):
        u = i / n_seg
        theta = u * 2.0 * math.pi
        flute = 1.0 + 0.045 * math.cos(9.0 * (theta - math.pi))
        inner_hem.append(bm.verts.new((0.305 * flute * math.sin(theta), -0.292 * flute * math.cos(theta) + 0.032, 0.125)))
        inner_mid.append(bm.verts.new((0.18 * math.sin(theta), -0.18 * math.cos(theta) + 0.01, 0.25)))

    # Connect outer_rings[0] -> inner_hem -> inner_mid -> cap
    # Reverse order so normals face outward/downward properly
    add_loft_rings(bm, [inner_hem, outer_rings[0]], closed_u=True, mat_idx=1)
    add_loft_rings(bm, [inner_mid, inner_hem], closed_u=True, mat_idx=1)
    try:
        f_cap = bm.faces.new(list(inner_mid))
        f_cap.material_index = 1
    except ValueError:
        pass

    # Cap top collar cleanly inside neck
    try:
        f_top = bm.faces.new(list(outer_rings[-1]))
        f_top.material_index = 1
    except ValueError:
        pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("Wizard_Cloak", bm, mat_cloak)
    obj.data.materials.append(mat_shadow)
    set_smooth_shading(obj, True)
    return obj


def build_hat_and_head(mat_hat, mat_gold, mat_shadow, mat_eyes):
    """Craft oversized crooked pointed wizard hat (~37% height), gold hatband + buckle,
    tucked shadowed head/cowl, and glowing amber eyes."""
    bm = bmesh.new()
    # Material slots: 0=hat, 1=gold, 2=shadow, 3=eyes

    # --- 1. Shadowed Head / Cowl Core (Z = 0.62..0.87) ---
    n_seg_h = 16
    n_lat_h = 6
    head_center = Vector((0.0, -0.015, 0.748))
    head_rings = []
    for j in range(1, n_lat_h):
        phi = math.pi * j / n_lat_h  # 0 (bottom) to pi (top)
        z = head_center.z - 0.128 * math.cos(phi)
        r_xy = 0.145 * math.sin(phi)
        ring = []
        for i in range(n_seg_h):
            th = i * 2.0 * math.pi / n_seg_h
            # Slightly flatter face at -Y
            rx = r_xy * 1.02
            ry = r_xy * (0.94 if math.cos(th) > 0 else 1.02)
            ring.append(bm.verts.new((head_center.x + rx * math.sin(th),
                                      head_center.y - ry * math.cos(th),
                                      z)))
        head_rings.append(ring)

    v_bot = bm.verts.new((head_center.x, head_center.y, head_center.z - 0.128))
    v_top = bm.verts.new((head_center.x, head_center.y, head_center.z + 0.128))
    add_loft_rings(bm, head_rings, closed_u=True, mat_idx=2)
    for i in range(n_seg_h):
        ni = (i + 1) % n_seg_h
        bm.faces.new((v_bot, head_rings[0][ni], head_rings[0][i])).material_index = 2
        bm.faces.new((v_top, head_rings[-1][i], head_rings[-1][ni])).material_index = 2

    # --- 2. Rolled Cowl Collar (Z = 0.63..0.695) ---
    n_seg_c = 20
    cowl_profile = [
        (0.635, 0.175, 0.165),
        (0.655, 0.190, 0.178),
        (0.678, 0.182, 0.172),
        (0.692, 0.156, 0.150),
    ]
    cowl_rings = []
    for (zc, rx, ry) in cowl_profile:
        ring = []
        for i in range(n_seg_c):
            th = i * 2.0 * math.pi / n_seg_c
            # Slightly lower in front so face and eyes are open
            dz = -0.018 * max(0.0, math.cos(th))
            ring.append(bm.verts.new((rx * math.sin(th), -ry * math.cos(th) - 0.005, zc + dz)))
        cowl_rings.append(ring)
    add_loft_rings(bm, cowl_rings, closed_u=True, cap_start=True, cap_end=True, mat_idx=0)

    # --- 3. Glowing Amber Eyes (almond-shaped convex lenses, clearly peering out under brim) ---
    for side in (-1.0, 1.0):
        ex = side * 0.053
        ey = -0.145
        ez = 0.728
        n_e = 8
        eye_rim = []
        eye_mid = []
        for i in range(n_e):
            a = i * 2.0 * math.pi / n_e
            # Slight expressive almond tilt (outer corner slightly higher)
            lx = 0.025 * math.cos(a)
            lz = 0.017 * math.sin(a)
            tilt = side * 0.16
            rx = lx * math.cos(tilt) - lz * math.sin(tilt)
            rz = lx * math.sin(tilt) + lz * math.cos(tilt)
            # Curve around face cylinder
            yaw = side * 0.32
            px = ex + rx * math.cos(yaw)
            py = ey + rx * math.sin(yaw)
            eye_rim.append(bm.verts.new((px, py + 0.005, ez + rz)))
            eye_mid.append(bm.verts.new((ex + 0.55 * rx * math.cos(yaw),
                                         ey + 0.55 * rx * math.sin(yaw) - 0.009,
                                         ez + 0.55 * rz)))
        v_ec = bm.verts.new((ex, ey - 0.013, ez))
        add_loft_rings(bm, [eye_rim, eye_mid], closed_u=True, mat_idx=3)
        for i in range(n_e):
            ni = (i + 1) % n_e
            bm.faces.new((eye_mid[i], eye_mid[ni], v_ec)).material_index = 3
        bm.faces.new(list(reversed(eye_rim))).material_index = 3

    # --- 4. Oversized Wavy Hat Brim (double-sided watertight) ---
    n_seg_b = 26
    brim_stations = [
        (0.155, -0.012),
        (0.255, -0.013),
        (0.352, -0.008),
        (0.365,  0.002),  # softly rounded outer lip
        (0.255,  0.013),
        (0.162,  0.016),
    ]
    brim_rings = []
    for (rad, dz_thick) in brim_stations:
        ring = []
        edge_t = max(0.0, (rad - 0.155) / (0.365 - 0.155))
        for i in range(n_seg_b):
            th = i * 2.0 * math.pi / n_seg_b
            # Gentle storybook brim undulation + softer brow dip so amber eyes read clearly
            wave = (0.020 * math.sin(2.0 * th + 0.45)
                    + 0.011 * math.cos(3.0 * th - 0.35)
                    - 0.010 * math.cos(th)) * (edge_t ** 1.25)
            rx = rad * (1.0 + 0.04 * math.sin(2.0 * th))
            ry = rad * 1.04
            x = rx * math.sin(th)
            y = -ry * math.cos(th) + 0.010
            z = 0.828 + dz_thick + wave
            ring.append(bm.verts.new((x, y, z)))
        brim_rings.append(ring)

    brim_rings_closed = brim_rings + [brim_rings[0]]
    add_loft_rings(bm, brim_rings_closed, closed_u=True, mat_idx=0)

    # --- 5. Warm Gold Hatband + Chamfered Buckle ---
    n_seg_g = 24
    band_profile = [
        (0.832, 0.174, 0.000),
        (0.840, 0.180, 0.002),
        (0.878, 0.169, 0.008),
        (0.886, 0.161, 0.010),
    ]
    band_rings = []
    for (zb, rb, yb) in band_profile:
        ring = []
        for i in range(n_seg_g):
            th = i * 2.0 * math.pi / n_seg_g
            ring.append(bm.verts.new((rb * math.sin(th), -rb * 1.02 * math.cos(th) + yb, zb)))
        band_rings.append(ring)
    add_loft_rings(bm, band_rings, closed_u=True, mat_idx=1)

    # Subtle gold buckle on front-left of hatband (-Y, slightly +X)
    buckle_pos = Vector((0.055, -0.174, 0.860))
    buckle_mat = Matrix.Translation(buckle_pos) @ Euler((0.18, 0.0, 0.30)).to_matrix().to_4x4()
    res_b = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.052, 0.018, 0.048), verts=res_b["verts"])
    bmesh.ops.bevel(bm, geom=list({e for v in res_b["verts"] for e in v.link_edges}),
                    offset=0.004, segments=1, affect="EDGES")
    for v in bm.verts:
        if v.co.length < 0.08:
            v.co = buckle_mat @ v.co
            for f in v.link_faces:
                f.material_index = 1

    # --- 6. Crooked Pointed Hat Crown (spline loft Z=0.83 -> 1.30 with whimsical tip hook) ---
    n_seg_k = 20
    crown_spine = [
        (Vector((0.000, 0.004, 0.832)), 0.168,  0.00,  0.00, 1.00),
        (Vector((0.003, 0.014, 0.900)), 0.150,  0.06, -0.02, 0.96),
        (Vector((0.012, 0.032, 0.972)), 0.128,  0.16, -0.06, 1.02),  # soft cloth fold bulge
        (Vector((0.028, 0.062, 1.045)), 0.102,  0.28, -0.14, 0.93),  # cloth crease pinch
        (Vector((0.052, 0.102, 1.122)), 0.076,  0.44, -0.22, 1.01),
        (Vector((0.082, 0.148, 1.195)), 0.050,  0.62, -0.32, 0.96),
        (Vector((0.114, 0.194, 1.255)), 0.026,  0.80, -0.40, 1.00),
        (Vector((0.144, 0.232, 1.292)), 0.009,  0.98, -0.46, 1.00),
    ]
    crown_rings = []
    for idx, (ctr, rad, tx, ty, pinch) in enumerate(crown_spine):
        rot = Euler((tx, ty, 0.0), "XYZ").to_matrix()
        ring = []
        for i in range(n_seg_k):
            th = i * 2.0 * math.pi / n_seg_k
            w = 1.0 + 0.035 * math.sin(3.0 * th + idx * 0.7)
            local = Vector((rad * pinch * w * math.sin(th), -rad * pinch * w * math.cos(th), 0.0))
            world = ctr + (rot @ local)
            ring.append(bm.verts.new(world))
        crown_rings.append(ring)

    v_tip = bm.verts.new((0.160, 0.248, 1.300))
    add_loft_rings(bm, crown_rings, closed_u=True, cap_start=True, mat_idx=0)
    for i in range(n_seg_k):
        ni = (i + 1) % n_seg_k
        bm.faces.new((crown_rings[-1][i], crown_rings[-1][ni], v_tip)).material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("Wizard_Head_Hat", bm, mat_hat)
    obj.data.materials.append(mat_gold)
    obj.data.materials.append(mat_shadow)
    obj.data.materials.append(mat_eyes)
    set_smooth_shading(obj, True)
    return obj


def build_sleeves_and_hands(mat_hat, mat_gold, mat_shadow):
    """Wide flared bell sleeves with gold cuff trim and compact robed hands.
    Right arm (-X) reaches forward to grip staff; Left arm (+X) balances pose."""
    bm = bmesh.new()
    # Material slots: 0=hat(violet), 1=gold, 2=shadow

    def add_sleeve(spine_pts, hand_center, side_sign):
        n_seg = 14
        rings = []
        for idx, (pos, rad, tangent) in enumerate(spine_pts):
            t_vec = tangent.normalized()
            up = Vector((0, 0, 1))
            if abs(t_vec.dot(up)) > 0.95:
                up = Vector((0, 1, 0))
            side_v = t_vec.cross(up).normalized()
            up_v = side_v.cross(t_vec).normalized()
            ring = []
            for i in range(n_seg):
                a = i * 2.0 * math.pi / n_seg
                # Bell sleeve hangs slightly lower at the bottom edge (grav drape)
                drape = 1.0 + (0.14 * max(0.0, -math.sin(a)) if idx >= 3 else 0.0)
                offset = side_v * (rad * math.cos(a)) + up_v * (rad * drape * math.sin(a))
                ring.append(bm.verts.new(pos + offset))
            rings.append(ring)

        # Outer sleeve violet (rings 0..4), gold cuff trim (rings 4..5), inner dark recess (5..6)
        add_loft_rings(bm, rings[:5], closed_u=True, cap_start=True, mat_idx=0)
        add_loft_rings(bm, rings[4:6], closed_u=True, mat_idx=1)
        add_loft_rings(bm, rings[5:7], closed_u=True, cap_end=True, mat_idx=2)

        # Compact chibi mitten-hand emerging from sleeve cuff
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.044)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.95, v.co.y * 1.15, v.co.z * 0.88)) + hand_center
        for f in bm.faces:
            if all(v in res["verts"] for v in f.verts):
                f.material_index = 2

    # Right arm (-X, gripping staff around (-0.315, -0.125, 0.405))
    r_spine = [
        (Vector((-0.155,  0.005, 0.565)), 0.062, Vector((-0.6, -0.35, -0.7))),
        (Vector((-0.195, -0.025, 0.525)), 0.070, Vector((-0.6, -0.45, -0.65))),
        (Vector((-0.240, -0.062, 0.478)), 0.082, Vector((-0.6, -0.50, -0.60))),
        (Vector((-0.278, -0.095, 0.438)), 0.098, Vector((-0.55, -0.55, -0.55))),
        (Vector((-0.296, -0.112, 0.420)), 0.106, Vector((-0.55, -0.55, -0.55))),  # gold cuff start
        (Vector((-0.304, -0.120, 0.412)), 0.108, Vector((-0.55, -0.55, -0.55))),  # gold cuff edge
        (Vector((-0.275, -0.095, 0.440)), 0.072, Vector((-0.55, -0.55, -0.55))),  # inner dark sleeve
    ]
    add_sleeve(r_spine, Vector((-0.312, -0.125, 0.405)), -1.0)

    # Left arm (+X, balancing pose)
    l_spine = [
        (Vector((0.155,  0.005, 0.565)), 0.062, Vector((0.55, -0.22, -0.80))),
        (Vector((0.195, -0.012, 0.515)), 0.070, Vector((0.52, -0.25, -0.82))),
        (Vector((0.235, -0.032, 0.458)), 0.084, Vector((0.48, -0.28, -0.83))),
        (Vector((0.268, -0.050, 0.405)), 0.102, Vector((0.42, -0.30, -0.85))),
        (Vector((0.280, -0.058, 0.386)), 0.110, Vector((0.42, -0.30, -0.85))),
        (Vector((0.286, -0.062, 0.376)), 0.112, Vector((0.42, -0.30, -0.85))),
        (Vector((0.262, -0.048, 0.412)), 0.074, Vector((0.42, -0.30, -0.85))),
    ]
    add_sleeve(l_spine, Vector((0.288, -0.065, 0.365)), 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("Wizard_Sleeves", bm, mat_hat)
    obj.data.materials.append(mat_gold)
    obj.data.materials.append(mat_shadow)
    set_smooth_shading(obj, True)
    return obj


def build_boots(mat_boots):
    """Tiny stubby dark-leather boots peeking neatly below cloak hem, soles grounded at Z=0."""
    bm = bmesh.new()

    def add_boot(x_center, yaw):
        # Lofted along Y so stubby rounded toes peek cleanly out under the front cloak hem!
        n_seg = 12
        stations = [
            ( 0.040, 0.056, 0.052, 0.052),  # heel back
            ( 0.000, 0.062, 0.062, 0.062),  # ankle / heel
            (-0.070, 0.058, 0.068, 0.058),  # midfoot
            (-0.140, 0.052, 0.068, 0.052),  # chunky stubby toe box peeking out!
            (-0.188, 0.042, 0.052, 0.038),  # rounded upturned toe curve
            (-0.208, 0.030, 0.026, 0.022),  # front nose
        ]
        rot = Euler((0.0, 0.0, yaw)).to_matrix()
        rings = []
        for (yl, zc, rx, rz) in stations:
            ring = []
            for i in range(n_seg):
                a = i * 2.0 * math.pi / n_seg
                lx = rx * math.cos(a)
                lz = zc + rz * math.sin(a)
                if lz < 0.004:
                    lz = 0.000
                p = rot @ Vector((lx, yl, 0.0))
                ring.append(bm.verts.new((x_center + p.x, p.y - 0.075, lz)))
            rings.append(ring)

        add_loft_rings(bm, rings, closed_u=True, cap_start=True, cap_end=True, mat_idx=0)

        # Short ankle cuff extending up under the cloak hem
        cuff_rings = []
        for zc, r in ((0.092, 0.058), (0.145, 0.054)):
            ring = []
            for i in range(n_seg):
                a = i * 2.0 * math.pi / n_seg
                ring.append(bm.verts.new((x_center + r * math.cos(a), -0.075 + r * math.sin(a), zc)))
            cuff_rings.append(ring)
        add_loft_rings(bm, cuff_rings, closed_u=True, cap_end=True, mat_idx=0)

    add_boot(+0.115, -0.18)  # Foot_L slightly splayed outward
    add_boot(-0.115, +0.18)  # Foot_R slightly splayed outward

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("Wizard_Boots", bm, mat_boots)
    set_smooth_shading(obj, True)
    return obj


def build_staff(mat_bark, mat_crystal):
    """Slender gnarled wooden staff (~1.37 m tall) on -X side with organic twist/knots,
    3 forked wooden prongs cradling a faceted glowing ice-cyan diamond crystal."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Material slots: 0=bark, 1=crystal

    # --- 1. Main Gnarled Shaft (Z = 0.000 to Z = 1.115) ---
    n_seg = 10
    # Gentle sinuous curve passing right through right hand at (-0.312, -0.125, 0.405)
    shaft_pts = [
        (Vector((-0.332, -0.112, 0.000)), 0.023),  # grounded foot tip
        (Vector((-0.328, -0.116, 0.140)), 0.021),
        (Vector((-0.318, -0.122, 0.280)), 0.024),  # subtle knot bulge
        (Vector((-0.312, -0.125, 0.405)), 0.020),  # hand grip
        (Vector((-0.315, -0.128, 0.560)), 0.021),
        (Vector((-0.324, -0.132, 0.720)), 0.025),  # gnarled knot
        (Vector((-0.318, -0.136, 0.880)), 0.022),
        (Vector((-0.316, -0.138, 1.020)), 0.026),
        (Vector((-0.318, -0.140, 1.115)), 0.032),  # flared crown socket
    ]
    u_vals = [i / n_seg for i in range(n_seg + 1)]
    v_vals = [p[0].z * 1.4 for p in shaft_pts]

    shaft_rings = []
    for idx, (pos, rad) in enumerate(shaft_pts):
        ring = []
        twist = idx * 0.35
        for i in range(n_seg):
            a = i * 2.0 * math.pi / n_seg + twist
            gnarl = 1.0 + 0.09 * math.sin(3.0 * a + idx * 0.9)
            ring.append(bm.verts.new((pos.x + rad * gnarl * math.cos(a),
                                      pos.y + rad * gnarl * math.sin(a),
                                      pos.z)))
        shaft_rings.append(ring)

    add_loft_rings(bm, shaft_rings, closed_u=True, cap_start=True, cap_end=True,
                   uv_layer=uv_layer, u_vals=u_vals, v_vals=v_vals, mat_idx=0)

    # --- 2. Three Forked Wooden Prongs cradling the crystal ---
    crown_base = Vector((-0.318, -0.140, 1.105))
    prong_n = 6
    prong_u = [i / prong_n for i in range(prong_n + 1)]
    prong_v = [0.0, 0.35, 0.70, 1.0]
    for k in range(3):
        ang = k * (2.0 * math.pi / 3.0) + 0.45
        radial = Vector((math.cos(ang), math.sin(ang), 0.0))
        tang = Vector((-math.sin(ang), math.cos(ang), 0.0))
        p_stations = [
            (crown_base + radial * 0.018, 0.014),
            (crown_base + radial * 0.068 + tang * 0.010 + Vector((0, 0, 0.055)), 0.012),
            (crown_base + radial * 0.078 + tang * 0.018 + Vector((0, 0, 0.125)), 0.009),
            (crown_base + radial * 0.052 + tang * 0.012 + Vector((0, 0, 0.175)), 0.004),
        ]
        p_rings = []
        for (p_pos, p_rad) in p_stations:
            ring = []
            for i in range(prong_n):
                a = i * 2.0 * math.pi / prong_n
                ring.append(bm.verts.new(p_pos + radial * (p_rad * math.cos(a))
                                         + tang * (p_rad * math.sin(a))))
            p_rings.append(ring)
        add_loft_rings(bm, p_rings, closed_u=True, cap_end=True,
                       uv_layer=uv_layer, u_vals=prong_u, v_vals=prong_v, mat_idx=0)

    # --- 3. Faceted Glowing Ice-Cyan Diamond Crystal (Z = 1.150..1.370) ---
    c_center = Vector((-0.318, -0.140, 1.258))
    c_sides = 6
    c_u = [i / c_sides for i in range(c_sides + 1)]
    c_v = [0.05, 0.35, 0.65, 0.95]

    v_cbot = bm.verts.new(c_center + Vector((0.0, 0.0, -0.108)))
    v_ctop = bm.verts.new(c_center + Vector((0.0, 0.0, +0.112)))

    # Two faceted girdle rings for crisp gem-cut silhouette
    ring_lo = []
    ring_hi = []
    for i in range(c_sides):
        a = i * 2.0 * math.pi / c_sides + 0.25
        # Slight asymmetric diamond facet radii
        r_lo = 0.064 * (1.06 if i % 2 == 0 else 0.96)
        r_hi = 0.056 * (0.98 if i % 2 == 0 else 1.05)
        ring_lo.append(bm.verts.new(c_center + Vector((r_lo * math.cos(a), r_lo * math.sin(a), -0.022))))
        ring_hi.append(bm.verts.new(c_center + Vector((r_hi * math.cos(a), r_hi * math.sin(a), +0.028))))

    # Girdle band
    add_loft_rings(bm, [ring_lo, ring_hi], closed_u=True,
                   uv_layer=uv_layer, u_vals=c_u, v_vals=[0.35, 0.68], mat_idx=1)

    # Lower & upper crystal pyramid facets with clean UVs
    for i in range(c_sides):
        ni = (i + 1) % c_sides
        u0, u1 = c_u[i], c_u[i + 1]
        um = 0.5 * (u0 + u1)
        f_lo = bm.faces.new((v_cbot, ring_lo[ni], ring_lo[i]))
        f_lo.material_index = 1
        f_lo.loops[0][uv_layer].uv = (um, 0.05)
        f_lo.loops[1][uv_layer].uv = (u1, 0.35)
        f_lo.loops[2][uv_layer].uv = (u0, 0.35)

        f_hi = bm.faces.new((ring_hi[i], ring_hi[ni], v_ctop))
        f_hi.material_index = 1
        f_hi.loops[0][uv_layer].uv = (u0, 0.68)
        f_hi.loops[1][uv_layer].uv = (u1, 0.68)
        f_hi.loops[2][uv_layer].uv = (um, 0.98)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = create_mesh_object("Wizard_Staff", bm, mat_bark)
    obj.data.materials.append(mat_crystal)

    # Smooth bark, crisp flat shading on faceted crystal!
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = (poly.material_index == 0)
    return obj


def join_and_skin_wizard(parts, arm_obj):
    """Join all wizard parts into one clean mesh and assign smooth deterministic bone weights."""
    # Tag vertices by source part before joining using temporary vertex groups
    part_tags = {
        "Wizard_Cloak": "_TAG_CLOAK",
        "Wizard_Head_Hat": "_TAG_HEAD_HAT",
        "Wizard_Sleeves": "_TAG_SLEEVES",
        "Wizard_Boots": "_TAG_BOOTS",
        "Wizard_Staff": "_TAG_STAFF",
    }
    for p in parts:
        vg = p.vertex_groups.new(name=part_tags[p.name])
        vg.add(list(range(len(p.data.vertices))), 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    wiz = bpy.context.active_object
    wiz.name = "Wizard_Mesh"

    # Read tag memberships
    tag_sets = {}
    for tag in part_tags.values():
        idx = wiz.vertex_groups[tag].index
        s = set()
        for v in wiz.data.vertices:
            for g in v.groups:
                if g.group == idx and g.weight > 0.5:
                    s.add(v.index)
        tag_sets[tag] = s

    # Clear temporary tag groups
    wiz.vertex_groups.clear()

    bone_names = ["Root", "Pelvis_Cloak", "Foot_L", "Foot_R", "Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"]
    vgs = {bn: wiz.vertex_groups.new(name=bn) for bn in bone_names}

    def smoothstep(edge0, edge1, x):
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    for v in wiz.data.vertices:
        vi = v.index
        co = v.co
        if vi in tag_sets["_TAG_STAFF"]:
            vgs["Staff"].add([vi], 1.0, "REPLACE")
        elif vi in tag_sets["_TAG_BOOTS"]:
            if co.x >= 0.0:
                vgs["Foot_L"].add([vi], 1.0, "REPLACE")
            else:
                vgs["Foot_R"].add([vi], 1.0, "REPLACE")
        elif vi in tag_sets["_TAG_SLEEVES"]:
            if co.x < 0.0:
                # Right arm blends from Pelvis_Cloak at shoulder (-0.155) to Arm_R (-0.215)
                w_arm = smoothstep(-0.150, -0.215, co.x)
                if w_arm > 0.001:
                    vgs["Arm_R"].add([vi], w_arm, "REPLACE")
                if 1.0 - w_arm > 0.001:
                    vgs["Pelvis_Cloak"].add([vi], 1.0 - w_arm, "REPLACE")
            else:
                vgs["Pelvis_Cloak"].add([vi], 1.0, "REPLACE")
        elif vi in tag_sets["_TAG_CLOAK"]:
            # Cloak follows Pelvis_Cloak, with tiny neck blend at very top
            w_head = smoothstep(0.635, 0.670, co.z) * 0.45
            vgs["Pelvis_Cloak"].add([vi], 1.0 - w_head, "REPLACE")
            if w_head > 0.001:
                vgs["Head"].add([vi], w_head, "REPLACE")
        elif vi in tag_sets["_TAG_HEAD_HAT"]:
            # Cowl collar bottom blends softly into Pelvis_Cloak
            if co.z < 0.670 and co.xy.length > 0.140:
                w_pelv = smoothstep(0.670, 0.635, co.z) * 0.55
                vgs["Pelvis_Cloak"].add([vi], w_pelv, "REPLACE")
                vgs["Head"].add([vi], 1.0 - w_pelv, "REPLACE")
            elif co.z <= 0.875:
                vgs["Head"].add([vi], 1.0, "REPLACE")
            elif co.z <= 1.110:
                w_mid = smoothstep(0.875, 1.020, co.z)
                if 1.0 - w_mid > 0.001:
                    vgs["Head"].add([vi], 1.0 - w_mid, "REPLACE")
                if w_mid > 0.001:
                    vgs["Hat_Mid"].add([vi], w_mid, "REPLACE")
            else:
                w_tip = smoothstep(1.110, 1.225, co.z)
                if 1.0 - w_tip > 0.001:
                    vgs["Hat_Mid"].add([vi], 1.0 - w_tip, "REPLACE")
                if w_tip > 0.001:
                    vgs["Hat_Tip"].add([vi], w_tip, "REPLACE")

    # Parent mesh to armature with Armature modifier
    wiz.parent = arm_obj
    mod = wiz.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    return wiz


def build_armature():
    """Create the 9-bone armature."""
    arm_data = bpy.data.armatures.new("Wizard_Armature")
    arm_obj = bpy.data.objects.new("Wizard_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, roll=0.0):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = roll
        if parent is not None:
            b.parent = eb[parent]
        return b

    add_bone("Root",         (0.0,    0.0,    0.000), (0.0,    0.0,    0.150), None)
    add_bone("Pelvis_Cloak", (0.0,    0.0,    0.150), (0.0,    0.0,    0.620), "Root")
    add_bone("Foot_L",       (0.105, -0.025,  0.070), (0.105, -0.145,  0.030), "Root")
    add_bone("Foot_R",       (-0.105, -0.025, 0.070), (-0.105, -0.145, 0.030), "Root")
    add_bone("Head",         (0.0,   -0.010,  0.620), (0.0,   -0.010,  0.860), "Pelvis_Cloak")
    add_bone("Hat_Mid",      (0.0,    0.010,  0.860), (0.045,  0.090,  1.135), "Head")
    add_bone("Hat_Tip",      (0.045,  0.090,  1.135), (0.145,  0.226,  1.300), "Hat_Mid")
    add_bone("Arm_R",        (-0.165, 0.000,  0.560), (-0.312, -0.125, 0.405), "Pelvis_Cloak")
    add_bone("Staff",        (-0.312, -0.125, 0.405), (-0.318, -0.140, 1.300), "Arm_R")

    bpy.ops.object.mode_set(mode="OBJECT")

    # Use QUATERNION rotation mode so glTF 2.0 exports native CONSTANT -> STEP without Euler resampling
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    return arm_obj


def set_action_stepped(action):
    """Force CONSTANT interpolation on all keyframes in action (Blender 4.5 compatible)."""
    if hasattr(action, "fcurves"):
        for fc in action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    # Blender 4.4+ layered actions channelbags
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "CONSTANT"


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def key_pose_world_offset(arm_obj, bone_name, world_delta=(0, 0, 0), rot_deg=(0, 0, 0), frame=0):
    """Apply a world-space translation delta and local rotation (deg) as quaternion to a pose bone and keyframe."""
    pb = arm_obj.pose.bones[bone_name]
    bone_mat = pb.bone.matrix_local.to_3x3()
    local_delta = bone_mat.inverted() @ Vector(world_delta)
    pb.location = local_delta
    q = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_quaternion()
    pb.rotation_quaternion = q
    pb.keyframe_insert(data_path="location", frame=frame)
    pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def build_animations(arm_obj):
    """Author Walk and Idle: 16-frame loops @ 24fps (0.667s), 8 poses held 2 frames each (CONSTANT/STEP)."""
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 0
    scene.frame_end = 16

    arm_obj.animation_data_create()

    # ==========================================================
    # 1. WALK ANIMATION (frames 0, 2, 4, 6, 8, 10, 12, 14, 16)
    # ==========================================================
    # Signature pigeon head-bob: ~14 cm forward/back travel along -Y (forward) with held-back -> snap-thrust rhythm!
    # 8 poses (k=0..7) + loop closure (k=8 == k=0)
    walk_action = bpy.data.actions.new(name="Walk")
    arm_obj.animation_data.action = walk_action
    clear_pose(arm_obj)

    # Pigeon head-bob tuned to ~14.5 cm total world-space head travel (12-16 cm target)
    # Eyes stay level/slightly lifted on forward thrust so glowing amber eyes read clearly!
    walk_poses = [
        # f, pelvis_z, pelvis_rx/ry/rz, footL(y,z,rx), footR(y,z,rx), head_y, head_z, head_rx, hatM_rx/rz, hatT_rx/rz, armR_rx/ry/rz, staff_z, staff_rx
        (0,  0.004, ( 1.5,  0.0,  3.5), (-0.065, 0.000,  0.0), ( 0.045, 0.000,  0.0),  0.046, -0.005, -2.5, ( -7.0,  3.0), (-11.0,  4.0), ( 5.0,  0.0,  2.0), 0.016, -4.0),
        (2,  0.022, ( 3.0, -2.0,  1.0), (-0.020, 0.000,  0.0), ( 0.005, 0.040,  8.0), -0.068,  0.008,  1.5, (-13.0, -2.0), (-18.0, -3.5), (-4.0,  2.0, -2.0), 0.030,  3.0),  # THRUST 1
        (4,  0.030, ( 2.2, -1.5, -1.5), ( 0.025, 0.000,  0.0), (-0.048, 0.030,  5.0), -0.042,  0.004,  0.8, (  9.0, -3.0), ( 15.0, -5.0), (-7.5,  1.5, -4.0), 0.026,  5.5),
        (6,  0.010, ( 1.0,  0.5, -3.0), ( 0.045, 0.000,  0.0), (-0.065, 0.000,  0.0),  0.015, -0.003, -1.0, (  5.5, -1.0), ( 11.0, -2.0), (-2.0,  0.0, -1.0), 0.014,  1.5),
        (8,  0.004, ( 1.5,  0.0, -3.5), ( 0.045, 0.000,  0.0), (-0.065, 0.000,  0.0),  0.048, -0.005, -2.8, ( -7.0, -3.0), (-11.0, -4.0), ( 4.0, -1.0,  2.0), 0.016, -3.5),
        (10, 0.022, ( 3.0,  2.0, -1.0), ( 0.005, 0.040,  8.0), (-0.020, 0.000,  0.0), -0.070,  0.008,  1.8, (-13.0,  2.0), (-18.0,  3.5), ( 7.5, -2.0,  4.0), 0.030, -6.0),  # THRUST 2
        (12, 0.030, ( 2.2,  1.5,  1.5), (-0.048, 0.030,  5.0), ( 0.025, 0.000,  0.0), -0.040,  0.004,  0.8, (  9.0,  3.0), ( 15.0,  5.0), ( 6.0, -1.0,  3.0), 0.024, -4.5),
        (14, 0.010, ( 1.0, -0.5,  3.0), (-0.065, 0.000,  0.0), ( 0.045, 0.000,  0.0),  0.018, -0.003, -1.2, (  5.5,  1.0), ( 11.0,  2.0), ( 2.0,  0.0,  1.0), 0.014, -1.5),
    ]
    # Append frame 16 identical to frame 0
    walk_poses.append((16,) + walk_poses[0][1:])

    for p in walk_poses:
        (f, pz, prot, fl, fr, hy, hz, hrx, hm, ht, ar, sz, srx) = p
        key_pose_world_offset(arm_obj, "Root", (0, 0, 0), (0, 0, 0), f)
        key_pose_world_offset(arm_obj, "Pelvis_Cloak", (0, 0, pz), prot, f)
        key_pose_world_offset(arm_obj, "Foot_L", (0, fl[0], fl[1]), (fl[2], 0, 0), f)
        key_pose_world_offset(arm_obj, "Foot_R", (0, fr[0], fr[1]), (fr[2], 0, 0), f)
        key_pose_world_offset(arm_obj, "Head", (0, hy, hz), (hrx, 0, 0), f)
        key_pose_world_offset(arm_obj, "Hat_Mid", (0, 0, 0), (hm[0], 0, hm[1]), f)
        key_pose_world_offset(arm_obj, "Hat_Tip", (0, 0, 0), (ht[0], 0, ht[1]), f)
        key_pose_world_offset(arm_obj, "Arm_R", (0, 0, 0), ar, f)
        key_pose_world_offset(arm_obj, "Staff", (0, 0, sz), (srx, 0, 0), f)

    set_action_stepped(walk_action)

    # ==========================================================
    # 2. IDLE ANIMATION (frames 0, 2, 4, 6, 8, 10, 12, 14, 16)
    # ==========================================================
    idle_action = bpy.data.actions.new(name="Idle")
    arm_obj.animation_data.action = idle_action
    clear_pose(arm_obj)

    idle_poses = [
        # f, pelvis_z, pelvis_rx, head_y, head_z, head_rx/rz, hatM_rx/rz, hatT_rx/rz, armR_rx/rz, staff_z, staff_rx/ry
        (0,  0.000,  0.0,  0.000,  0.000, ( 0.0,  0.0), ( 0.0,  0.0), ( 0.0,  0.0), ( 0.0,  0.0), 0.002, ( 0.0,  0.0)),
        (2,  0.006, -0.8, -0.004,  0.003, (-1.0,  1.2), (-1.5,  1.0), (-2.5,  1.5), (-1.2,  0.6), 0.006, ( 0.8,  0.6)),
        (4,  0.014, -1.5, -0.008,  0.006, (-1.8,  2.0), (-3.0,  2.2), (-5.0,  3.2), (-2.2,  1.2), 0.010, ( 1.5,  1.2)),
        (6,  0.018, -1.2, -0.006,  0.007, (-1.2,  1.0), (-2.2,  1.6), (-4.0,  2.8), (-1.6,  0.8), 0.011, ( 1.0,  0.8)),
        (8,  0.012, -0.4,  0.000,  0.004, ( 0.0, -0.8), ( 0.5, -0.5), ( 1.5, -0.5), (-0.4, -0.4), 0.007, ( 0.2, -0.4)),
        (10, 0.004,  0.5,  0.005,  0.000, ( 1.2, -1.8), ( 2.5, -1.8), ( 4.5, -2.5), ( 1.0, -1.0), 0.003, (-0.8, -1.0)),
        (12, 0.001,  0.8,  0.006, -0.002, ( 1.5, -1.2), ( 3.0, -1.5), ( 5.5, -2.8), ( 1.4, -0.8), 0.002, (-1.0, -0.8)),
        (14, 0.000,  0.3,  0.002, -0.001, ( 0.6, -0.4), ( 1.2, -0.6), ( 2.5, -1.2), ( 0.5, -0.3), 0.002, (-0.4, -0.3)),
    ]
    idle_poses.append((16,) + idle_poses[0][1:])

    for p in idle_poses:
        (f, pz, prx, hy, hz, hrot, hm, ht, ar, sz, srot) = p
        key_pose_world_offset(arm_obj, "Root", (0, 0, 0), (0, 0, 0), f)
        key_pose_world_offset(arm_obj, "Pelvis_Cloak", (0, 0, pz), (prx, 0, 0), f)
        key_pose_world_offset(arm_obj, "Foot_L", (0, 0, 0), (0, 0, 0), f)
        key_pose_world_offset(arm_obj, "Foot_R", (0, 0, 0), (0, 0, 0), f)
        key_pose_world_offset(arm_obj, "Head", (0, hy, hz), (hrot[0], 0, hrot[1]), f)
        key_pose_world_offset(arm_obj, "Hat_Mid", (0, 0, 0), (hm[0], 0, hm[1]), f)
        key_pose_world_offset(arm_obj, "Hat_Tip", (0, 0, 0), (ht[0], 0, ht[1]), f)
        key_pose_world_offset(arm_obj, "Arm_R", (0, 0, 0), (ar[0], 0, ar[1]), f)
        key_pose_world_offset(arm_obj, "Staff", (0, 0, sz), (srot[0], srot[1], 0), f)

    set_action_stepped(idle_action)

    # Push both actions onto NLA tracks so glTF exports both cleanly
    for act in (idle_action, walk_action):
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = act.name
        strip = track.strips.new(act.name, 0, act)
        strip.action_frame_start = 0
        strip.action_frame_end = 16
        track.mute = False

    arm_obj.animation_data.action = None
    return walk_action, idle_action


def measure_character(wiz_obj, arm_obj, walk_action, idle_action):
    """Measure rest-pose dimensions, triangle count, walk head travel, and min Z across all frames."""
    deps = bpy.context.evaluated_depsgraph_get()
    # Rest pose measurements
    arm_obj.data.pose_position = "REST"
    bpy.context.view_layer.update()
    eval_obj = wiz_obj.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    eval_mesh.calc_loop_triangles()
    tri_count = len(eval_mesh.loop_triangles)
    mat_count = len(wiz_obj.data.materials)

    # Separate wizard body vs staff Z bounds using vertex groups
    staff_vg_idx = wiz_obj.vertex_groups["Staff"].index
    body_z_min, body_z_max = 1e9, -1e9
    staff_z_min, staff_z_max = 1e9, -1e9
    for v in eval_mesh.vertices:
        wco = eval_obj.matrix_world @ v.co
        is_staff = any(g.group == staff_vg_idx and g.weight > 0.5 for g in wiz_obj.data.vertices[v.index].groups)
        if is_staff:
            staff_z_min = min(staff_z_min, wco.z)
            staff_z_max = max(staff_z_max, wco.z)
        else:
            body_z_min = min(body_z_min, wco.z)
            body_z_max = max(body_z_max, wco.z)
    eval_obj.to_mesh_clear()

    # Animated measurements
    arm_obj.data.pose_position = "POSE"
    # Mute NLA tracks while evaluating individual actions
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True

    def eval_action_stats(action):
        arm_obj.animation_data.action = action
        head_ys = []
        min_z = 1e9
        for f in range(0, 17):
            bpy.context.scene.frame_set(f)
            bpy.context.view_layer.update()
            deps_f = bpy.context.evaluated_depsgraph_get()
            pb_head = arm_obj.pose.bones["Head"]
            head_world = arm_obj.matrix_world @ pb_head.tail
            head_ys.append(head_world.y)

            eo = wiz_obj.evaluated_get(deps_f)
            em = eo.to_mesh()
            for v in em.vertices:
                wz = (eo.matrix_world @ v.co).z
                if wz < min_z:
                    min_z = wz
            eo.to_mesh_clear()
        return (max(head_ys) - min(head_ys)) * 100.0, min_z

    walk_head_cm, walk_min_z = eval_action_stats(walk_action)
    idle_head_cm, idle_min_z = eval_action_stats(idle_action)

    # Restore NLA tracks for glTF export
    arm_obj.animation_data.action = None
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = False

    log("=== MEASUREMENTS ===")
    log(f"Wizard Body Height: {body_z_max - body_z_min:.4f} m (Z: {body_z_min:.4f} .. {body_z_max:.4f})")
    log(f"Staff Height:       {staff_z_max - staff_z_min:.4f} m (Z: {staff_z_min:.4f} .. {staff_z_max:.4f})")
    log(f"Triangle Count:     {tri_count}")
    log(f"Material Count:     {mat_count}")
    log(f"Bone Count:         {len(arm_obj.data.bones)}")
    log(f"Walk Head Travel:   {walk_head_cm:.2f} cm")
    log(f"Idle Head Travel:   {idle_head_cm:.2f} cm")
    log(f"Walk Floor Min Z:   {walk_min_z:.4f} m")
    log(f"Idle Floor Min Z:   {idle_min_z:.4f} m")


def export_glb(arm_obj, wiz_obj):
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    wiz_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    export_kwargs = dict(
        filepath=GLB_PATH,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_frame_range=True,
        export_force_sampling=False,
        export_optimize_animation_size=False,
        export_nla_strips=True,
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
    )
    rna_props = bpy.ops.export_scene.gltf.get_rna_type().properties
    if "export_sampling_interpolation_fallback" in rna_props:
        export_kwargs["export_sampling_interpolation_fallback"] = "STEP"
    bpy.ops.export_scene.gltf(**export_kwargs)
    size_bytes = os.path.getsize(GLB_PATH)
    log(f"Exported GLB: {GLB_PATH} ({size_bytes} bytes)")


def setup_studio_and_render(arm_obj, walk_action, idle_action):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.25

    # World dark studio backdrop #120A2E
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = srgb_to_linear("#120A2E")
        bg.inputs["Strength"].default_value = 0.65

    # Subtle dark studio ground disc so boots/staff cast grounded contact shadows
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=2.2, depth=0.04, location=(0, 0, -0.02))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    fmat = bpy.data.materials.new("Studio_Floor_Mat")
    fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    fbsdf.inputs["Base Color"].default_value = srgb_to_linear("#120A2E")
    fbsdf.inputs["Roughness"].default_value = 0.92
    floor.data.materials.append(fmat)

    def add_area_light(name, loc, target, color_hex, energy, size):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.color = srgb_to_linear(color_hex)[:3]
        ldata.energy = energy
        ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        scene.collection.objects.link(lobj)
        lobj.location = Vector(loc)
        direction = Vector(target) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    # Warm amber left key (#FFB82A), cool ice-cyan right rim (#38EEFF), subtle lavender fill
    # Positioned to light both front and back nicely for turnaround clarity
    add_area_light("Key_Amber_Front",  ( 2.2, -2.0, 2.3), (0, 0, 0.65), "#FFB82A", 145.0, 1.4)
    add_area_light("Key_Amber_Back",   ( 2.0,  2.2, 2.2), (0, 0, 0.65), "#FFB82A", 130.0, 1.4)
    add_area_light("Rim_Cyan_Right",   (-2.3,  0.4, 2.0), (0, 0, 0.72), "#38EEFF", 135.0, 1.2)
    add_area_light("Fill_Soft_Front",  (-1.4, -2.2, 1.5), (0, 0, 0.60), "#9B7EFF",  42.0, 2.0)

    # Camera
    cam_data = bpy.data.cameras.new("Studio_Cam")
    cam_data.lens = 52.0
    cam_obj = bpy.data.objects.new("Studio_Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def point_cam(loc, target):
        cam_obj.location = Vector(loc)
        direction = Vector(target) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Mute NLA so we can pick exact action + frame
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True

    target = (0.0, 0.0, 0.66)
    views = [
        # (filename, action, frame, cam_loc, cam_target)
        ("view_back34.png",  idle_action, 0, (-1.05,  2.15, 1.38), (-0.06, 0.00, 0.66)),  # Back 3/4 Iso (moon + staff)
        ("view_front34.png", idle_action, 0, (-1.10, -2.18, 1.06), (-0.05, -0.02, 0.65)), # Front 3/4 Iso (eyes + sleeves + boots)
        ("view_side.png",    idle_action, 0, (-2.45, -0.25, 0.90), (-0.04, 0.01, 0.66)),  # Side Profile (chibi silhouette + crooked hat + staff)
        ("view_walk.png",    walk_action, 2, (-2.04, -1.52, 0.96), (-0.04, -0.02, 0.66)), # Walk Mid-Thrust (pigeon head-bob + stride + glowing eyes)
    ]

    for fname, act, frame, cloc, ctgt in views:
        arm_obj.animation_data.action = act
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        point_cam(cloc, ctgt)
        out_path = os.path.join(OUT_DIR, fname)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        log(f"Rendered {out_path}")


def main():
    log("Starting Contender D (Gemini Neon Medium) Wizard Spike Build...")
    clear_scene()
    mats = make_materials()

    p_cloak = build_cloak(mats["cloak"], mats["shadow"])
    p_head_hat = build_hat_and_head(mats["hat"], mats["gold"], mats["shadow"], mats["eyes"])
    p_sleeves = build_sleeves_and_hands(mats["hat"], mats["gold"], mats["shadow"])
    p_boots = build_boots(mats["boots"])
    p_staff = build_staff(mats["bark"], mats["crystal"])

    arm_obj = build_armature()
    wiz_obj = join_and_skin_wizard([p_cloak, p_head_hat, p_sleeves, p_boots, p_staff], arm_obj)

    walk_action, idle_action = build_animations(arm_obj)
    measure_character(wiz_obj, arm_obj, walk_action, idle_action)
    export_glb(arm_obj, wiz_obj)
    setup_studio_and_render(arm_obj, walk_action, idle_action)
    log("BUILD SUCCESS")


try:
    main()
except Exception:
    log("BUILD FAILED:")
    log(traceback.format_exc())
finally:
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
