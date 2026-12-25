import json
import math
import os
import struct
import traceback
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler, Quaternion

# ==============================================================================
# Paths & Constants
# ==============================================================================
OUT_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\blender_spike\neon_high"
TEX_DIR = r"K:\Data\Code\Claude\1.44Floppy\game\diorama\assets\textures"

TEX_CLOAK = os.path.join(TEX_DIR, "wizard_cloak.png")
TEX_CRYSTAL = os.path.join(TEX_DIR, "crystal_facet.png")
TEX_BARK = os.path.join(TEX_DIR, "bark.png")

GLB_PATH = os.path.join(OUT_DIR, "wizard.glb")
REPORT_PATH = os.path.join(OUT_DIR, "build_report.txt")

VIEW_BACK_PATH = os.path.join(OUT_DIR, "view_back_iso.png")
VIEW_FRONT_PATH = os.path.join(OUT_DIR, "view_front_iso.png")
VIEW_SIDE_PATH = os.path.join(OUT_DIR, "view_side.png")
VIEW_WALK_PATH = os.path.join(OUT_DIR, "view_walk.png")

BONE_NAMES = [
    "Root",
    "Pelvis_Cloak",
    "Foot_L",
    "Foot_R",
    "Head",
    "Hat_Mid",
    "Hat_Tip",
    "Arm_R",
    "Staff",
]

LOG_LINES = []


def log(msg: str):
    LOG_LINES.append(str(msg))
    print(msg)


def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(hex_str: str, alpha: float = 1.0):
    h = hex_str.lstrip("#")
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def hex_rgb(hex_str: str):
    r, g, b, _ = hex_rgba(hex_str)
    return (r, g, b)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def catmull_rom(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def sample_spline(points, num_samples: int):
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    segs = n - 1
    for i in range(num_samples):
        u = i / float(num_samples - 1)
        s = min(segs - 1, int(u * segs))
        local_t = (u * segs) - s
        if i == num_samples - 1:
            s = segs - 1
            local_t = 1.0
        out.append(catmull_rom(ext[s], ext[s + 1], ext[s + 2], ext[s + 3], local_t))
    return out


def compute_frames(centers):
    n = len(centers)
    tangents = []
    for i in range(n):
        if i == 0:
            t = (centers[1] - centers[0]).normalized()
        elif i == n - 1:
            t = (centers[-1] - centers[-2]).normalized()
        else:
            t = (centers[i + 1] - centers[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    ref = Vector((0.0, -1.0, 0.0))
    if abs(t0.dot(ref)) > 0.9:
        ref = Vector((1.0, 0.0, 0.0))
    n0 = (ref - t0 * t0.dot(ref)).normalized()
    b0 = t0.cross(n0).normalized()

    frames = [(tangents[0], n0, b0)]
    prev_t, prev_n, prev_b = t0, n0, b0
    for i in range(1, n):
        cur_t = tangents[i]
        rot = prev_t.rotation_difference(cur_t)
        cur_n = (rot @ prev_n).normalized()
        cur_b = cur_t.cross(cur_n).normalized()
        cur_n = cur_b.cross(cur_t).normalized()
        frames.append((cur_t, cur_n, cur_b))
        prev_t, prev_n, prev_b = cur_t, cur_n, cur_b
    return frames


# ==============================================================================
# Scene Reset & Materials
# ==============================================================================
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24
    scene.frame_start = 0
    scene.frame_end = 16


def load_packed_image(path: str):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing texture: {path}")
    img = bpy.data.images.load(path, check_existing=True)
    img.pack()
    return img


def make_principled_mat(
    name: str,
    base_hex: str,
    roughness: float = 0.8,
    metallic: float = 0.0,
    specular: float = 0.25,
    emission_hex: str = None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = hex_rgba(base_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if emission_hex is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_rgba(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_textured_mat(
    name: str,
    image_path: str,
    roughness: float = 0.85,
    specular: float = 0.2,
    metallic: float = 0.0,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = load_packed_image(image_path)
    tex_node.interpolation = "Closest"
    tex_node.extension = "REPEAT"
    tex_node.location = (-360, 260)

    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular

    if emission_strength > 0.0:
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def build_materials():
    mats = {}
    mats["cloak"] = make_textured_mat(
        "WizardCloakMat",
        TEX_CLOAK,
        roughness=0.84,
        specular=0.14,
        emission_strength=0.0,
    )
    mats["cloth_violet"] = make_principled_mat(
        "WizardClothVioletMat",
        "#7226E6",
        roughness=0.78,
        specular=0.18,
    )
    mats["cloth_dark"] = make_principled_mat(
        "WizardClothDarkMat",
        "#290B5B",
        roughness=0.90,
        specular=0.10,
    )
    mats["gold"] = make_principled_mat(
        "WizardGoldTrimMat",
        "#FFB82A",
        roughness=0.28,
        metallic=0.55,
        specular=0.60,
        emission_hex="#FFB82A",
        emission_strength=0.14,
    )
    mats["shadow_head"] = make_principled_mat(
        "WizardShadowHeadMat",
        "#080412",
        roughness=0.98,
        specular=0.02,
    )
    mats["eyes"] = make_principled_mat(
        "WizardEyesGlowMat",
        "#FFD64A",
        roughness=0.15,
        specular=0.40,
        emission_hex="#FFD64A",
        emission_strength=5.0,
    )
    mats["leather"] = make_principled_mat(
        "WizardLeatherMat",
        "#2B142A",
        roughness=0.50,
        specular=0.35,
    )
    mats["bark"] = make_textured_mat(
        "WizardStaffBarkMat",
        TEX_BARK,
        roughness=0.86,
        specular=0.18,
    )
    mats["crystal"] = make_textured_mat(
        "WizardCrystalMat",
        TEX_CRYSTAL,
        roughness=0.12,
        specular=0.85,
        emission_strength=2.6,
    )
    return mats


# ==============================================================================
# Mesh Building Helpers
# ==============================================================================
def finish_bmesh_object(bm, name: str, mat, smooth: bool = True, recalc_normals: bool = True):
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = smooth
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def set_uniform_weight(obj, bone_name: str, weight: float = 1.0):
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    idxs = [v.index for v in obj.data.vertices]
    vg.add(idxs, weight, "REPLACE")


def add_weighted_groups(obj, weight_fn):
    groups = {}
    for v in obj.data.vertices:
        wdict = weight_fn(v.co)
        total = sum(max(0.0, w) for w in wdict.values())
        if total <= 1e-8:
            wdict = {"Pelvis_Cloak": 1.0}
            total = 1.0
        for bname, w in wdict.items():
            if w <= 1e-6:
                continue
            vg = groups.get(bname)
            if vg is None:
                vg = obj.vertex_groups.get(bname) or obj.vertex_groups.new(name=bname)
                groups[bname] = vg
            vg.add([v.index], w / total, "REPLACE")


# ==============================================================================
# 1. Sweeping Fluted Bell Cloak (UV-mapped to wizard_cloak.png)
# ==============================================================================
def build_cloak(mats):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    n_seg = 28
    # Sweeping chibi bell silhouette: fuller flare at the bottom hem like reference image!
    # (z, rx, ry, v_coord, flute_scale)
    outer_profile = [
        (0.112, 0.340, 0.295, 0.020, 1.00),  # wide bell hem outer edge
        (0.150, 0.324, 0.282, 0.075, 0.94),  # just above gold trim
        (0.240, 0.288, 0.256, 0.205, 0.80),  # sweeping concave bell flare
        (0.355, 0.254, 0.230, 0.375, 0.65),  # lower-mid
        (0.475, 0.226, 0.208, 0.550, 0.50),  # mid back (moon center)
        (0.595, 0.200, 0.186, 0.725, 0.34),  # upper chest/back
        (0.700, 0.170, 0.160, 0.880, 0.16),  # shoulders
        (0.768, 0.136, 0.130, 0.985, 0.04),  # neck tuck
    ]

    outer_rings = []
    for r_idx, (z_base, rx, ry, v_uv, f_scale) in enumerate(outer_profile):
        ring = []
        for i in range(n_seg):
            u = i / float(n_seg)
            phi = 2.0 * math.pi * u  # 0=front(-Y), pi/2=+X(left), pi=+Y(back), 3pi/2=-X(right)
            d_back = abs(phi - math.pi)
            # Keep center-back moon patch smooth so golden crescent reads super crisply
            back_damp = 0.25 + 0.75 * smoothstep(0.30, 0.92, d_back)
            flute = math.cos(8.0 * phi) * 0.022 * f_scale * back_damp
            hem_factor = max(0.0, 1.0 - r_idx / 2.2)
            front_lift = (0.015 * (0.5 + 0.5 * math.cos(phi)) ** 2) * hem_factor
            hem_wave = (0.008 * math.cos(8.0 * phi) * back_damp) * hem_factor

            x = (rx + flute) * math.sin(phi)
            y = -(ry + flute) * math.cos(phi)
            z = z_base + front_lift + hem_wave
            ring.append(bm.verts.new((x, y, z)))
        outer_rings.append((ring, v_uv))

    for r_idx in range(len(outer_rings) - 1):
        ring_a, v_a = outer_rings[r_idx]
        ring_b, v_b = outer_rings[r_idx + 1]
        for i in range(n_seg):
            i_next = (i + 1) % n_seg
            u0 = i / float(n_seg)
            u1 = (i + 1) / float(n_seg)
            f = bm.faces.new((ring_a[i], ring_a[i_next], ring_b[i_next], ring_b[i]))
            f.material_index = 0
            f.smooth = True
            for loop, uv in zip(f.loops, [(u0, v_a), (u1, v_a), (u1, v_b), (u0, v_b)]):
                loop[uv_layer].uv = uv

    # Thick turned-under hem lip + dark inner skirt (watertight)
    hem_ring = outer_rings[0][0]
    inner_lip_ring = []
    for i in range(n_seg):
        v_out = hem_ring[i].co
        radial = Vector((v_out.x, v_out.y, 0.0))
        r_dir = radial.normalized() if radial.length > 1e-6 else Vector((1.0, 0.0, 0.0))
        lip_co = Vector((v_out.x - r_dir.x * 0.020, v_out.y - r_dir.y * 0.020, v_out.z - 0.003))
        inner_lip_ring.append(bm.verts.new(lip_co))

    inner_cap = bm.verts.new((0.0, 0.0, 0.34))
    top_cap = bm.verts.new((0.0, 0.0, 0.768))
    top_ring = outer_rings[-1][0]

    for i in range(n_seg):
        i_next = (i + 1) % n_seg
        f1 = bm.faces.new((hem_ring[i_next], hem_ring[i], inner_lip_ring[i], inner_lip_ring[i_next]))
        f1.material_index = 1
        f1.smooth = True
        for loop in f1.loops:
            loop[uv_layer].uv = (0.05, 0.01)

        f2 = bm.faces.new((inner_lip_ring[i_next], inner_lip_ring[i], inner_cap))
        f2.material_index = 1
        f2.smooth = False
        for loop in f2.loops:
            loop[uv_layer].uv = (0.05, 0.01)

        f3 = bm.faces.new((top_ring[i], top_ring[i_next], top_cap))
        f3.material_index = 1
        f3.smooth = False
        for loop in f3.loops:
            loop[uv_layer].uv = (0.5, 0.99)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Cloak_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Cloak", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["cloak"])
    obj.data.materials.append(mats["cloth_dark"])

    def cloak_weights(co: Vector):
        w_head = 0.50 * smoothstep(0.68, 0.768, co.z)
        return {"Pelvis_Cloak": 1.0 - w_head, "Head": w_head}

    add_weighted_groups(obj, cloak_weights)
    return obj


# ==============================================================================
# 2. Sculpted Cowl / Shoulder Mantle Collar
# ==============================================================================
def build_cowl_collar(mats):
    bm = bmesh.new()
    n_seg = 20
    ring_defs = [
        (0.768, 0.132, 0.126, 0.0),
        (0.758, 0.172, 0.164, 0.0),
        (0.718, 0.200, 0.188, -0.018),
        (0.710, 0.175, 0.165, -0.012),
    ]
    rings = []
    for z_base, rx, ry, front_dip in ring_defs:
        ring = []
        for i in range(n_seg):
            phi = 2.0 * math.pi * (i / float(n_seg))
            front_w = (0.5 + 0.5 * math.cos(phi)) ** 2
            scallop = 0.005 * math.cos(6.0 * phi)
            x = rx * math.sin(phi)
            y = -ry * math.cos(phi)
            z = z_base + front_dip * front_w + scallop
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for r in range(len(rings)):
        ra = rings[r]
        rb = rings[(r + 1) % len(rings)]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            bm.faces.new((ra[i], ra[inext], rb[inext], rb[i])).smooth = True

    obj = finish_bmesh_object(bm, "CowlCollar", mats["cloth_violet"], smooth=True)

    def cowl_weights(co: Vector):
        w_head = smoothstep(0.69, 0.768, co.z) * 0.72
        return {"Pelvis_Cloak": 1.0 - w_head, "Head": w_head}

    add_weighted_groups(obj, cowl_weights)
    return obj


# ==============================================================================
# 3. Shadowed Head & Warm Glowing Amber Eyes
# ==============================================================================
def build_head_and_eyes(mats):
    bm_head = bmesh.new()
    bmesh.ops.create_uvsphere(bm_head, u_segments=12, v_segments=8, radius=1.0)
    for v in bm_head.verts:
        v.co.x *= 0.138
        v.co.y *= 0.142
        v.co.z *= 0.126
        if v.co.z < 0.0:
            v.co.x *= 0.94
        v.co += Vector((0.0, -0.015, 0.795))
    head_obj = finish_bmesh_object(bm_head, "ShadowHead", mats["shadow_head"], smooth=True)
    set_uniform_weight(head_obj, "Head", 1.0)

    bm_eyes = bmesh.new()
    for side in (-1.0, 1.0):
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=5, radius=1.0)
        rot = Euler((math.radians(-4.0), math.radians(side * -10.0), math.radians(side * -16.0)), "XYZ").to_matrix()
        for v in ret["verts"]:
            p = Vector((v.co.x * 0.025, v.co.y * 0.011, v.co.z * 0.018))
            if p.x * side > 0:
                p.z *= 0.85
            p = rot @ p
            v.co = p + Vector((side * 0.049, -0.150, 0.778))

    eyes_obj = finish_bmesh_object(bm_eyes, "GlowingEyes", mats["eyes"], smooth=True)
    set_uniform_weight(eyes_obj, "Head", 1.0)
    return head_obj, eyes_obj


# ==============================================================================
# 4. Oversized Crooked Pointed Wizard Hat + Wavy Brim + Gold Hatband & Buckle
# ==============================================================================
def build_wizard_hat(mats):
    # ---- A. Wide Storybook Wavy Brim (closed thick beveled disc) ----
    bm_brim = bmesh.new()
    n_seg = 24
    brim_profile = [
        (0.145, +0.024),  # inner top seam inside crown
        (0.245, +0.005),  # mid brim top
        (0.345, -0.007),  # outer bevel top
        (0.368, -0.018),  # thick rounded storybook rim edge
        (0.342, -0.030),  # outer bevel bottom
        (0.235, -0.018),  # mid brim underside
        (0.155, -0.005),  # inner brim underside
    ]

    brim_rings = []
    for r_base, z_off in brim_profile:
        ring = []
        radial_t = smoothstep(0.15, 0.36, r_base)
        for i in range(n_seg):
            phi = 2.0 * math.pi * (i / float(n_seg))
            rx = r_base * 1.05
            ry = r_base * 0.98
            # Expressive undulating brim wave: gently arched up over brow so amber eyes glow clearly!
            front_arch = 0.030 * (0.5 + 0.5 * math.cos(phi)) ** 2
            side_droop = -0.024 * (math.sin(phi) ** 2)
            whimsy_wave = 0.014 * math.sin(3.0 * phi + 0.45) + 0.008 * math.cos(2.0 * phi - 0.5)
            z_wave = (front_arch + side_droop + whimsy_wave) * radial_t

            x = rx * math.sin(phi)
            y = -ry * math.cos(phi) + 0.006
            z = 0.838 + z_off + z_wave
            ring.append(bm_brim.verts.new((x, y, z)))
        brim_rings.append(ring)

    n_p = len(brim_rings)
    for r in range(n_p):
        ra = brim_rings[r]
        rb = brim_rings[(r + 1) % n_p]
        m_idx = 0 if r < 4 else 1
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            f = bm_brim.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
            f.material_index = m_idx
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm_brim, faces=bm_brim.faces)
    brim_mesh = bpy.data.meshes.new("HatBrim_Mesh")
    bm_brim.to_mesh(brim_mesh)
    bm_brim.free()
    brim_obj = bpy.data.objects.new("HatBrim", brim_mesh)
    bpy.context.collection.objects.link(brim_obj)
    brim_obj.data.materials.append(mats["cloth_violet"])
    brim_obj.data.materials.append(mats["cloth_dark"])
    set_uniform_weight(brim_obj, "Head", 1.0)

    # ---- B. Expressive Crooked Slouching Pointed Crown (~37% of total height) ----
    bm_crown = bmesh.new()
    n_cseg = 18
    # Pronounced whimsical slouch/crook curving left-back to a crisp pointed tip (peak ~1.298 m!)
    spine_ctrl = [
        (0.000, 0.002, 0.836),   # base inside brim
        (0.008, 0.014, 0.942),   # sturdy lower crown above gold band
        (0.036, 0.044, 1.052),   # mid crown beginning slouch
        (0.105, 0.098, 1.178),   # charismatic cloth bend/crook
        (0.205, 0.155, 1.268),   # sweeping upper arch (peak Z ~1.295 with radius)
        (0.295, 0.192, 1.272),   # playful flopped pointed tip curling gently!
    ]
    num_rings = 10
    centers = sample_spline(spine_ctrl, num_rings)
    frames = compute_frames(centers)

    radii = [0.175, 0.165, 0.150, 0.130, 0.108, 0.088, 0.068, 0.046, 0.024, 0.006]

    crown_rings = []
    for k in range(num_rings):
        c = centers[k]
        _, n_vec, b_vec = frames[k]
        rad = radii[k]
        ring = []
        # Authentic soft fabric crease on the inside of the slouch bend (k=4,5)
        pinch = 0.011 * math.exp(-((k - 4.6) ** 2) / 1.2)
        for i in range(n_cseg):
            ang = 2.0 * math.pi * (i / float(n_cseg))
            rib = 1.0 + 0.026 * math.cos(5.0 * ang + k * 0.18)
            local_r = max(0.003, rad * rib - pinch * (0.5 + 0.5 * math.sin(ang + 0.7)))
            offset = n_vec * (math.cos(ang) * local_r) + b_vec * (math.sin(ang) * local_r)
            ring.append(bm_crown.verts.new(c + offset))
        crown_rings.append(ring)

    for k in range(num_rings - 1):
        ra = crown_rings[k]
        rb = crown_rings[k + 1]
        for i in range(n_cseg):
            inext = (i + 1) % n_cseg
            bm_crown.faces.new((ra[i], ra[inext], rb[inext], rb[i])).smooth = True

    # Crisp pointed storybook hat tip!
    tip_co = centers[-1] + frames[-1][0] * 0.018
    tip_v = bm_crown.verts.new(tip_co)
    base_v = bm_crown.verts.new(centers[0])
    for i in range(n_cseg):
        inext = (i + 1) % n_cseg
        bm_crown.faces.new((crown_rings[-1][i], crown_rings[-1][inext], tip_v)).smooth = True
        bm_crown.faces.new((crown_rings[0][inext], crown_rings[0][i], base_v)).smooth = False

    crown_obj = finish_bmesh_object(bm_crown, "HatCrown", mats["cloth_violet"], smooth=True)

    def crown_weights(co: Vector):
        t_mid = smoothstep(0.89, 1.00, co.z)
        t_tip = smoothstep(1.10, 1.22, co.z)
        return {
            "Head": 1.0 - t_mid,
            "Hat_Mid": t_mid * (1.0 - t_tip),
            "Hat_Tip": t_tip,
        }

    add_weighted_groups(crown_obj, crown_weights)

    # ---- C. Warm-Gold Hatband + Sculpted Gold Buckle ----
    bm_band = bmesh.new()
    n_bseg = 20
    band_profile = [
        (0.850, 0.168),
        (0.856, 0.183),
        (0.898, 0.178),
        (0.904, 0.164),
    ]
    b_rings = []
    for bz, br in band_profile:
        ring = []
        t_z = (bz - 0.836) / 0.104
        cx = 0.008 * t_z
        cy = 0.002 + 0.012 * t_z
        for i in range(n_bseg):
            phi = 2.0 * math.pi * (i / float(n_bseg))
            ring.append(bm_band.verts.new((cx + br * math.sin(phi), cy - br * math.cos(phi), bz)))
        b_rings.append(ring)

    for r in range(len(b_rings)):
        ra = b_rings[r]
        rb = b_rings[(r + 1) % len(b_rings)]
        for i in range(n_bseg):
            inext = (i + 1) % n_bseg
            bm_band.faces.new((ra[i], ra[inext], rb[inext], rb[i])).smooth = True

    buckle_angle = math.radians(18.0)
    buckle_center = Vector((0.184 * math.sin(buckle_angle), -0.184 * math.cos(buckle_angle) + 0.006, 0.878))
    buckle_rot = Matrix.Rotation(buckle_angle, 4, "Z")

    def add_box(bm_target, size_xyz, local_pos):
        ret = bmesh.ops.create_cube(bm_target, size=1.0)
        for v in ret["verts"]:
            p = Vector((v.co.x * size_xyz[0], v.co.y * size_xyz[1], v.co.z * size_xyz[2])) + Vector(local_pos)
            v.co = (buckle_rot @ p) + buckle_center

    bw, bd, bh, bar = 0.068, 0.016, 0.058, 0.013
    add_box(bm_band, (bw, bd, bar), (0.0, 0.0, +(bh - bar) * 0.5))
    add_box(bm_band, (bw, bd, bar), (0.0, 0.0, -(bh - bar) * 0.5))
    add_box(bm_band, (bar, bd, bh - 2 * bar), (-(bw - bar) * 0.5, 0.0, 0.0))
    add_box(bm_band, (bar, bd, bh - 2 * bar), (+(bw - bar) * 0.5, 0.0, 0.0))
    add_box(bm_band, (0.010, bd * 0.8, bh * 0.65), (0.0, -0.003, 0.0))

    band_obj = finish_bmesh_object(bm_band, "HatBand", mats["gold"], smooth=True)
    set_uniform_weight(band_obj, "Head", 1.0)

    return brim_obj, crown_obj, band_obj


# ==============================================================================
# 5. Wide Flared Bell Sleeves + Gold Cuff Trim + Compact Gloved Hands
# ==============================================================================
def build_sleeve_and_hand(name_prefix: str, spine_pts, radii, hand_pos, bone_name: str, is_right: bool, mats):
    bm = bmesh.new()
    n_seg = 12
    num_rings = len(radii)
    centers = sample_spline(spine_pts, num_rings)
    frames = compute_frames(centers)

    rings = []
    for k in range(num_rings):
        c = centers[k]
        _, n_vec, b_vec = frames[k]
        rad = radii[k]
        flare_t = smoothstep(0.35, 1.0, k / float(num_rings - 1))
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * (i / float(n_seg))
            ripple = 1.0 + 0.06 * math.cos(4.0 * ang) * flare_t
            drape = Vector((0.0, 0.0, -0.016 * flare_t))
            offset = n_vec * (math.cos(ang) * rad * ripple) + b_vec * (math.sin(ang) * rad * ripple)
            ring.append(bm.verts.new(c + offset + drape))
        rings.append(ring)

    for k in range(num_rings - 1):
        ra = rings[k]
        rb = rings[k + 1]
        m_idx = 2 if k == num_rings - 2 else 0
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            f = bm.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
            f.material_index = m_idx
            f.smooth = True

    cuff_ring = rings[-1]
    c_end = centers[-1]
    t_end = frames[-1][0]
    in_lip = [bm.verts.new(c_end + (v.co - c_end) * 0.84 - t_end * 0.010) for v in cuff_ring]
    deep_cap = bm.verts.new(c_end - t_end * 0.095)
    shoulder_cap = bm.verts.new(centers[0])

    for i in range(n_seg):
        inext = (i + 1) % n_seg
        f_lip = bm.faces.new((cuff_ring[i], cuff_ring[inext], in_lip[inext], in_lip[i]))
        f_lip.material_index = 2
        f_lip.smooth = True

        f_in = bm.faces.new((in_lip[i], in_lip[inext], deep_cap))
        f_in.material_index = 1
        f_in.smooth = False

        f_sh = bm.faces.new((rings[0][inext], rings[0][i], shoulder_cap))
        f_sh.material_index = 0
        f_sh.smooth = False

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name_prefix}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    sleeve_obj = bpy.data.objects.new(name_prefix, mesh)
    bpy.context.collection.objects.link(sleeve_obj)
    sleeve_obj.data.materials.append(mats["cloth_violet"])
    sleeve_obj.data.materials.append(mats["cloth_dark"])
    sleeve_obj.data.materials.append(mats["gold"])

    if is_right:
        def r_sleeve_weights(co: Vector):
            w_arm = smoothstep(-0.140, -0.245, co.x)
            return {"Pelvis_Cloak": 1.0 - w_arm, "Arm_R": w_arm}
        add_weighted_groups(sleeve_obj, r_sleeve_weights)
    else:
        set_uniform_weight(sleeve_obj, "Pelvis_Cloak", 1.0)

    bm_hand = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm_hand, u_segments=8, v_segments=5, radius=1.0)
    hp = Vector(hand_pos)
    for v in ret["verts"]:
        v.co = Vector((v.co.x * 0.045, v.co.y * 0.050, v.co.z * 0.043)) + hp
    if is_right:
        ret_t = bmesh.ops.create_uvsphere(bm_hand, u_segments=6, v_segments=4, radius=1.0)
        for v in ret_t["verts"]:
            v.co = Vector((v.co.x * 0.022, v.co.y * 0.026, v.co.z * 0.022)) + hp + Vector((0.026, -0.018, 0.022))

    hand_obj = finish_bmesh_object(bm_hand, f"{name_prefix}_Hand", mats["leather"], smooth=True)
    set_uniform_weight(hand_obj, bone_name, 1.0)
    return sleeve_obj, hand_obj


def build_sleeves(mats):
    # Right sleeve (-X side) extended slightly further outward so Back 3/4 Iso cleanly reveals sleeve + grip!
    r_spine = [
        (-0.140, -0.015, 0.625),
        (-0.235, -0.060, 0.568),
        (-0.325, -0.125, 0.515),
        (-0.368, -0.165, 0.495),
    ]
    r_radii = [0.072, 0.080, 0.095, 0.114, 0.122]
    r_sleeve, r_hand = build_sleeve_and_hand(
        "Sleeve_R", r_spine, r_radii, (-0.398, -0.190, 0.486), "Arm_R", True, mats
    )

    # Left sleeve (+X side) balanced compact chibi drape
    l_spine = [
        (0.140, -0.010, 0.625),
        (0.220, -0.040, 0.538),
        (0.285, -0.078, 0.452),
        (0.312, -0.105, 0.410),
    ]
    l_radii = [0.072, 0.080, 0.094, 0.112, 0.120]
    l_sleeve, l_hand = build_sleeve_and_hand(
        "Sleeve_L", l_spine, l_radii, (0.318, -0.115, 0.394), "Pelvis_Cloak", False, mats
    )
    return [r_sleeve, r_hand, l_sleeve, l_hand]


# ==============================================================================
# 6. Tiny Stubby Dark-Leather Boots (grounded strictly at Z = 0.000)
# ==============================================================================
def build_boot(name: str, x_center: float, yaw_deg: float, bone_name: str, mats):
    bm = bmesh.new()
    n_seg = 10
    # Cute compact stubby chibi boots peeking neatly from under the wide bell cloak hem!
    boot_rings_spec = [
        (0.000, -0.068, 0.052, 0.088),  # flat grounded sole bottom
        (0.018, -0.072, 0.058, 0.096),  # sole welt & bulbous stubby toe
        (0.058, -0.066, 0.055, 0.088),  # plump vamp
        (0.102, -0.042, 0.046, 0.058),  # instep
        (0.158, -0.032, 0.045, 0.048),  # ankle tucked cleanly inside cloak
    ]

    rot_z = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    origin = Vector((x_center, -0.072, 0.0))

    rings = []
    for r_i, (bz, by, rx, ry) in enumerate(boot_rings_spec):
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * (i / float(n_seg))
            lx = rx * math.sin(ang)
            ly = by - ry * math.cos(ang)
            lz = bz
            if r_i == 1 and math.cos(ang) > 0.5:
                lz += 0.006 * (math.cos(ang) - 0.5)
            p = (rot_z @ Vector((lx, ly, lz))) + origin
            if r_i == 0:
                p.z = 0.0
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for r in range(len(rings) - 1):
        ra = rings[r]
        rb = rings[r + 1]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            bm.faces.new((ra[i], ra[inext], rb[inext], rb[i])).smooth = True

    bot_c = bm.verts.new((rot_z @ Vector((0.0, -0.068, 0.0))) + origin)
    bot_c.co.z = 0.0
    top_c = bm.verts.new((rot_z @ Vector((0.0, -0.032, 0.158))) + origin)
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        bm.faces.new((rings[0][inext], rings[0][i], bot_c)).smooth = False
        bm.faces.new((rings[-1][i], rings[-1][inext], top_c)).smooth = False

    obj = finish_bmesh_object(bm, name, mats["leather"], smooth=True)
    set_uniform_weight(obj, bone_name, 1.0)
    return obj


# ==============================================================================
# 7. Slender Gnarled Wooden Staff + Forked Prongs + Faceted Ice-Cyan Crystal
# ==============================================================================
def build_staff_and_crystal(mats):
    bm_staff = bmesh.new()
    uv_layer = bm_staff.loops.layers.uv.new("UVMap")

    n_seg = 8
    shaft_ctrl = [
        (-0.368, -0.130, 0.006),  # grounded bottom tip
        (-0.380, -0.158, 0.240),  # lower gentle curve
        (-0.398, -0.190, 0.486),  # right-hand grip center
        (-0.416, -0.214, 0.780),  # upper organic gnarl sway
        (-0.422, -0.224, 1.015),  # crown neck swell
        (-0.428, -0.232, 1.125),  # fork cradle base
    ]
    num_rings = 12
    centers = sample_spline(shaft_ctrl, num_rings)
    frames = compute_frames(centers)

    rings = []
    for k in range(num_rings):
        t = k / float(num_rings - 1)
        c = centers[k]
        _, n_vec, b_vec = frames[k]
        base_r = 0.022 - 0.002 * math.sin(t * math.pi) + 0.011 * smoothstep(0.75, 1.0, t)
        knot = 0.0035 * math.sin(t * 17.0)
        twist = t * 2.2
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * (i / float(n_seg))
            gnarl = 1.0 + 0.11 * math.sin(3.0 * ang + twist) + 0.06 * math.cos(2.0 * ang - twist * 0.7)
            r = (base_r + knot) * gnarl
            offset = n_vec * (math.cos(ang) * r) + b_vec * (math.sin(ang) * r)
            ring.append(bm_staff.verts.new(c + offset))
        rings.append((ring, t * 2.8))

    for k in range(num_rings - 1):
        ra, va = rings[k]
        rb, vb = rings[k + 1]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            u0 = i / float(n_seg)
            u1 = (i + 1) / float(n_seg)
            f = bm_staff.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
            f.smooth = True
            for loop, uv in zip(f.loops, [(u0, va), (u1, va), (u1, vb), (u0, vb)]):
                loop[uv_layer].uv = uv

    bot_v = bm_staff.verts.new(centers[0] - Vector((0.0, 0.0, 0.004)))
    top_v = bm_staff.verts.new(centers[-1] + Vector((0.0, 0.0, 0.012)))
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        fb = bm_staff.faces.new((rings[0][0][inext], rings[0][0][i], bot_v))
        fb.smooth = False
        for loop in fb.loops:
            loop[uv_layer].uv = (0.5, 0.0)
        ft = bm_staff.faces.new((rings[-1][0][i], rings[-1][0][inext], top_v))
        ft.smooth = False
        for loop in ft.loops:
            loop[uv_layer].uv = (0.5, 1.0)

    # 3 organic gnarled forked prongs cradling the crystal
    cradle_base = centers[-1] - Vector((0.0, 0.0, 0.025))
    crystal_center = Vector((-0.431, -0.236, 1.250))
    n_pseg = 5
    prong_angles = [math.radians(35.0), math.radians(155.0), math.radians(275.0)]
    prong_heights = [0.215, 0.195, 0.228]

    for pang, p_h in zip(prong_angles, prong_heights):
        rad_dir = Vector((math.cos(pang), math.sin(pang), 0.0))
        tan_dir = Vector((-math.sin(pang), math.cos(pang), 0.0))
        p_ctrl = [
            cradle_base + rad_dir * 0.014,
            cradle_base + rad_dir * 0.056 + tan_dir * 0.014 + Vector((0.0, 0.0, p_h * 0.36)),
            cradle_base + rad_dir * 0.086 + tan_dir * 0.020 + Vector((0.0, 0.0, p_h * 0.72)),
            cradle_base + rad_dir * 0.068 + tan_dir * 0.008 + Vector((0.0, 0.0, p_h)),
        ]
        p_centers = sample_spline(p_ctrl, 5)
        p_frames = compute_frames(p_centers)
        p_radii = [0.018, 0.015, 0.013, 0.010, 0.005]
        p_rings = []
        for k in range(len(p_centers)):
            pc = p_centers[k]
            _, pn, pb = p_frames[k]
            pr = p_radii[k]
            pring = []
            for i in range(n_pseg):
                a = 2.0 * math.pi * (i / float(n_pseg))
                pring.append(bm_staff.verts.new(pc + pn * (math.cos(a) * pr) + pb * (math.sin(a) * pr)))
            p_rings.append((pring, k / 4.0))

        for k in range(len(p_rings) - 1):
            ra, va = p_rings[k]
            rb, vb = p_rings[k + 1]
            for i in range(n_pseg):
                inext = (i + 1) % n_pseg
                u0 = i / float(n_pseg)
                u1 = (i + 1) / float(n_pseg)
                f = bm_staff.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
                f.smooth = True
                for loop, uv in zip(f.loops, [(u0, va), (u1, va), (u1, vb), (u0, vb)]):
                    loop[uv_layer].uv = uv

        ptip = bm_staff.verts.new(p_centers[-1] + p_frames[-1][0] * 0.007)
        pbot = bm_staff.verts.new(p_centers[0])
        for i in range(n_pseg):
            inext = (i + 1) % n_pseg
            ft = bm_staff.faces.new((p_rings[-1][0][i], p_rings[-1][0][inext], ptip))
            ft.smooth = True
            for loop in ft.loops:
                loop[uv_layer].uv = (0.5, 1.0)
            fb = bm_staff.faces.new((p_rings[0][0][inext], p_rings[0][0][i], pbot))
            fb.smooth = False
            for loop in fb.loops:
                loop[uv_layer].uv = (0.5, 0.0)

    staff_obj = finish_bmesh_object(bm_staff, "StaffWood", mats["bark"], smooth=True)
    set_uniform_weight(staff_obj, "Staff", 1.0)

    # Faceted glowing ice-cyan diamond crystal (6 crisp facets mapped to crystal_facet.png)
    bm_crys = bmesh.new()
    uv_c = bm_crys.loops.layers.uv.new("UVMap")
    n_c = 6
    z_bot, z_g1, z_g2, z_top = 1.132, 1.215, 1.268, 1.374
    cx, cy = crystal_center.x, crystal_center.y
    v_bot = bm_crys.verts.new((cx, cy, z_bot))
    v_top = bm_crys.verts.new((cx, cy, z_top))

    ring_g1, ring_g2 = [], []
    for i in range(n_c):
        ang = 2.0 * math.pi * (i / float(n_c)) + math.radians(15.0)
        asym = 1.0 + 0.08 * math.cos(2.0 * ang)
        r1 = 0.068 * asym
        r2 = 0.062 * asym
        ring_g1.append(bm_crys.verts.new((cx + r1 * math.cos(ang), cy + r1 * math.sin(ang), z_g1)))
        ring_g2.append(bm_crys.verts.new((cx + r2 * math.cos(ang), cy + r2 * math.sin(ang), z_g2)))

    for i in range(n_c):
        inext = (i + 1) % n_c
        u0, u1 = i / float(n_c), (i + 1) / float(n_c)
        u_mid = 0.5 * (u0 + u1)

        f_lo = bm_crys.faces.new((v_bot, ring_g1[inext], ring_g1[i]))
        f_lo.smooth = False
        for loop, uv in zip(f_lo.loops, [(u_mid, 0.03), (u1, 0.38), (u0, 0.38)]):
            loop[uv_c].uv = uv

        f_mid = bm_crys.faces.new((ring_g1[i], ring_g1[inext], ring_g2[inext], ring_g2[i]))
        f_mid.smooth = False
        for loop, uv in zip(f_mid.loops, [(u0, 0.38), (u1, 0.38), (u1, 0.68), (u0, 0.68)]):
            loop[uv_c].uv = uv

        f_hi = bm_crys.faces.new((ring_g2[i], ring_g2[inext], v_top))
        f_hi.smooth = False
        for loop, uv in zip(f_hi.loops, [(u0, 0.68), (u1, 0.68), (u_mid, 0.98)]):
            loop[uv_c].uv = uv

    crystal_obj = finish_bmesh_object(bm_crys, "StaffCrystal", mats["crystal"], smooth=False)
    set_uniform_weight(crystal_obj, "Staff", 1.0)
    return staff_obj, crystal_obj


# ==============================================================================
# Join Parts into Single Clean Skinned Mesh
# ==============================================================================
def join_parts(parts, name="WizardMesh"):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    joined.data.name = name + "_Data"
    return joined


# ==============================================================================
# 9-Bone Armature & Skinning
# ==============================================================================
def build_armature():
    arm_data = bpy.data.armatures.new("WizardRig_Data")
    arm_obj = bpy.data.objects.new("WizardRig", arm_data)
    bpy.context.collection.objects.link(arm_obj)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def make_bone(name, head, tail, parent=None, use_connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.use_deform = True
        if parent is not None:
            b.parent = parent
            b.use_connect = use_connect
        return b

    b_root = make_bone("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.16))
    b_pelvis = make_bone("Pelvis_Cloak", (0.0, 0.0, 0.24), (0.0, 0.0, 0.72), parent=b_root)
    make_bone("Foot_L", (0.105, -0.090, 0.095), (0.105, -0.195, 0.035), parent=b_root)
    make_bone("Foot_R", (-0.105, -0.090, 0.095), (-0.105, -0.195, 0.035), parent=b_root)
    b_head = make_bone("Head", (0.0, -0.010, 0.72), (0.0, -0.010, 0.90), parent=b_pelvis)
    b_hat_mid = make_bone("Hat_Mid", (0.012, 0.020, 0.92), (0.105, 0.098, 1.17), parent=b_head)
    make_bone("Hat_Tip", (0.105, 0.098, 1.17), (0.292, 0.188, 1.292), parent=b_hat_mid)
    b_arm_r = make_bone("Arm_R", (-0.160, -0.025, 0.62), (-0.390, -0.180, 0.49), parent=b_pelvis)
    make_bone("Staff", (-0.398, -0.190, 0.486), (-0.430, -0.234, 1.250), parent=b_arm_r)

    bpy.ops.object.mode_set(mode="OBJECT")

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    return arm_obj


def bind_mesh_to_armature(mesh_obj, arm_obj):
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True


# ==============================================================================
# Animation Helpers (Blender 4.5 Slotted Actions + CONSTANT "On-Twos" Keyframes)
# ==============================================================================
def iter_action_fcurves(action):
    found = False
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            found = True
                            yield fc
    if not found and hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc


def set_action_constant_interpolation(action):
    count = 0
    for fc in iter_action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
            count += 1
        fc.update()
    return count


def clear_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = (1.0, 1.0, 1.0)


def apply_bone_world_delta(arm_obj, bone_name: str, world_offset=(0.0, 0.0, 0.0), world_euler_deg=(0.0, 0.0, 0.0)):
    pb = arm_obj.pose.bones[bone_name]
    bone = arm_obj.data.bones[bone_name]
    rest_rot = bone.matrix_local.to_3x3()
    rest_rot_inv = rest_rot.inverted()

    pb.location = rest_rot_inv @ Vector(world_offset)
    e = Euler(tuple(math.radians(a) for a in world_euler_deg), "XYZ").to_matrix()
    pb.rotation_quaternion = (rest_rot_inv @ e @ rest_rot).to_quaternion()


def keyframe_all_bones(arm_obj, frame: int):
    for bname in BONE_NAMES:
        pb = arm_obj.pose.bones[bname]
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def author_action(arm_obj, action_name: str, poses_8):
    action = bpy.data.actions.new(name=action_name)
    action.use_fake_user = True
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = action
    if hasattr(action, "slots") and len(action.slots) > 0:
        arm_obj.animation_data.action_slot = action.slots[0]

    key_schedule = [(idx * 2, poses_8[idx]) for idx in range(8)] + [(16, poses_8[0])]

    for frame, pose_dict in key_schedule:
        bpy.context.scene.frame_set(frame)
        clear_pose(arm_obj)
        for bname, (loc, rot) in pose_dict.items():
            apply_bone_world_delta(arm_obj, bname, loc, rot)
        keyframe_all_bones(arm_obj, frame)

    kp_count = set_action_constant_interpolation(action)
    log(f"Authored action '{action_name}': 9 stepped keyframes (0..16), {kp_count} CONSTANT keyframe points")

    track = arm_obj.animation_data.nla_tracks.new()
    track.name = action_name
    strip = track.strips.new(name=action_name, start=0, action=action)
    strip.action_frame_start = 0.0
    strip.action_frame_end = 16.0
    strip.frame_start = 0.0
    strip.frame_end = 16.0
    if hasattr(strip, "action_slot") and hasattr(action, "slots") and len(action.slots) > 0:
        strip.action_slot = action.slots[0]
    track.mute = False

    arm_obj.animation_data.action = None
    clear_pose(arm_obj)
    return action


def build_animations(arm_obj):
    # ------------------------------------------------------------------
    # 1. WALK: Compact hobbit steps + signature pigeon head-bob (~14 cm world travel!)
    #    Strictly >= 0.000 m floor clearance on all 16 frames!
    # ------------------------------------------------------------------
    walk_poses = [
        # Pose 0 (frame 0): Right foot planted back, Left lifted stepping forward; Head HELD BACK
        {
            "Pelvis_Cloak": ((0.004, 0.003, 0.008), (1.5, -3.5, -5.0)),
            "Foot_L": ((0.0, -0.055, 0.056), (-12.0, 0.0, 0.0)),
            "Foot_R": ((0.0, +0.045, 0.000), (0.0, 0.0, 0.0)),
            "Head": ((0.0, +0.032, -0.006), (-5.0, -2.0, 3.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (8.0, 2.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (14.0, 4.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.012), (-7.0, -3.0, -4.0)),
            "Staff": ((0.0, 0.0, 0.022), (5.0, 2.0, 0.0)),
        },
        # Pose 1 (frame 2): Left strikes forward, Right pushes off cleanly above Z=0; Head THRUSTING FORWARD
        {
            "Pelvis_Cloak": ((0.002, -0.003, 0.004), (4.0, -1.5, -3.0)),
            "Foot_L": ((0.0, -0.088, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R": ((0.0, +0.072, 0.030), (8.0, 0.0, 0.0)),
            "Head": ((0.0, -0.022, +0.006), (5.0, 0.0, 1.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (-7.0, -2.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (-14.0, -3.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.018), (4.0, -2.0, 2.0)),
            "Staff": ((0.0, 0.0, 0.024), (-3.0, 2.0, 0.0)),
        },
        # Pose 2 (frame 4): WALK MID-THRUST! High bounce, Right foot passing high, Head PEAK FORWARD (~14 cm world!)
        {
            "Pelvis_Cloak": ((-0.003, -0.008, 0.032), (6.0, 2.5, 4.0)),
            "Foot_L": ((0.0, -0.035, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R": ((0.0, -0.010, 0.064), (-10.0, 0.0, 0.0)),
            "Head": ((0.0, -0.058, +0.014), (10.0, 2.0, -2.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (-14.0, -5.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (-22.0, -8.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.020), (11.0, 3.0, 5.0)),
            "Staff": ((0.0, 0.0, 0.026), (-8.0, -2.0, 0.0)),
        },
        # Pose 3 (frame 6): Left pushing back, Right reaching forward; Head RETRACTING
        {
            "Pelvis_Cloak": ((-0.004, -0.001, 0.016), (3.0, 3.0, 5.0)),
            "Foot_L": ((0.0, +0.020, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R": ((0.0, -0.072, 0.040), (-9.0, 0.0, 0.0)),
            "Head": ((0.0, +0.008, +0.002), (-1.0, 2.0, -3.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (5.0, 3.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (11.0, 5.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.014), (2.0, 2.0, 2.0)),
            "Staff": ((0.0, 0.0, 0.022), (-1.0, -2.0, 0.0)),
        },
        # Pose 4 (frame 8): Left planted back, Right lifted forward; Head HELD BACK
        {
            "Pelvis_Cloak": ((-0.004, 0.003, 0.008), (1.5, 3.5, 5.0)),
            "Foot_L": ((0.0, +0.045, 0.000), (0.0, 0.0, 0.0)),
            "Foot_R": ((0.0, -0.055, 0.056), (-12.0, 0.0, 0.0)),
            "Head": ((0.0, +0.032, -0.006), (-5.0, 2.0, -3.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (8.0, -2.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (14.0, -4.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.016), (8.0, 3.0, 4.0)),
            "Staff": ((0.0, 0.0, 0.024), (-6.0, -2.0, 0.0)),
        },
        # Pose 5 (frame 10): Right strikes forward, Left pushes off cleanly above Z=0; Head THRUSTING FORWARD
        {
            "Pelvis_Cloak": ((-0.002, -0.003, 0.004), (4.0, 1.5, 3.0)),
            "Foot_L": ((0.0, +0.072, 0.030), (8.0, 0.0, 0.0)),
            "Foot_R": ((0.0, -0.088, 0.000), (0.0, 0.0, 0.0)),
            "Head": ((0.0, -0.022, +0.006), (5.0, 0.0, -1.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (-7.0, 2.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (-14.0, 3.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.014), (-2.0, -1.0, -2.0)),
            "Staff": ((0.0, 0.0, 0.026), (2.0, 1.0, 0.0)),
        },
        # Pose 6 (frame 12): High bounce mirror, Left passing high; Head PEAK FORWARD
        {
            "Pelvis_Cloak": ((0.003, -0.008, 0.032), (6.0, -2.5, -4.0)),
            "Foot_L": ((0.0, -0.010, 0.064), (-10.0, 0.0, 0.0)),
            "Foot_R": ((0.0, -0.035, 0.000), (0.0, 0.0, 0.0)),
            "Head": ((0.0, -0.058, +0.014), (10.0, -2.0, 2.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (-14.0, 5.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (-22.0, 8.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.016), (-10.0, -3.0, -5.0)),
            "Staff": ((0.0, 0.0, 0.028), (7.0, 2.0, 0.0)),
        },
        # Pose 7 (frame 14): Right pushing back, Left reaching forward; Head RETRACTING
        {
            "Pelvis_Cloak": ((0.004, -0.001, 0.016), (3.0, -3.0, -5.0)),
            "Foot_L": ((0.0, -0.072, 0.040), (-9.0, 0.0, 0.0)),
            "Foot_R": ((0.0, +0.020, 0.000), (0.0, 0.0, 0.0)),
            "Head": ((0.0, +0.008, +0.002), (-1.0, -2.0, 3.0)),
            "Hat_Mid": ((0.0, 0.0, 0.0), (5.0, -3.0, 0.0)),
            "Hat_Tip": ((0.0, 0.0, 0.0), (11.0, -5.0, 0.0)),
            "Arm_R": ((0.0, 0.0, 0.012), (-5.0, -2.0, -2.0)),
            "Staff": ((0.0, 0.0, 0.022), (4.0, 2.0, 0.0)),
        },
    ]

    # ------------------------------------------------------------------
    # 2. IDLE: Gentle compact breathing bob, hat-tip settle, staff drift
    # ------------------------------------------------------------------
    idle_poses = []
    for k in range(8):
        phase = 2.0 * math.pi * (k / 8.0)
        breath = 0.5 - 0.5 * math.cos(phase)
        lag_breath = 0.5 - 0.5 * math.cos(phase - math.pi / 4.0)
        sway = math.sin(phase)
        idle_poses.append(
            {
                "Pelvis_Cloak": ((0.003 * sway, 0.0, 0.018 * breath), (-1.5 * breath, 1.2 * sway, 0.0)),
                "Foot_L": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
                "Foot_R": ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
                "Head": ((0.0, -0.010 * breath, 0.008 * breath), (-2.5 * breath, -1.5 * sway, 2.0 * sway)),
                "Hat_Mid": ((0.0, 0.0, 0.0), (3.5 * lag_breath, 2.5 * sway, 0.0)),
                "Hat_Tip": ((0.0, 0.0, 0.0), (6.0 * lag_breath, 4.5 * sway, 0.0)),
                "Arm_R": ((0.0, 0.0, 0.010 * breath), (2.5 * breath, -1.5 * sway, 0.0)),
                "Staff": ((0.0, 0.0, 0.012 * breath + 0.005), (-2.0 * breath, 2.2 * sway, 0.0)),
            }
        )

    walk_action = author_action(arm_obj, "Walk", walk_poses)
    idle_action = author_action(arm_obj, "Idle", idle_poses)
    return walk_action, idle_action


# ==============================================================================
# Measurements & Verification
# ==============================================================================
def measure_rigged_mesh(mesh_obj, arm_obj, walk_action, idle_action):
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def eval_bounds():
        bpy.context.view_layer.update()
        eval_obj = mesh_obj.evaluated_get(depsgraph)
        emesh = eval_obj.to_mesh()
        min_z = 1e9
        max_z = -1e9
        body_max_z = -1e9
        staff_min_z = 1e9
        staff_max_z = -1e9

        staff_vg_idx = mesh_obj.vertex_groups["Staff"].index
        mw = eval_obj.matrix_world
        for v in emesh.vertices:
            co = mw @ v.co
            if co.z < min_z:
                min_z = co.z
            if co.z > max_z:
                max_z = co.z
            is_staff = any(g.group == staff_vg_idx and g.weight > 0.5 for g in v.groups)
            if is_staff:
                staff_min_z = min(staff_min_z, co.z)
                staff_max_z = max(staff_max_z, co.z)
            else:
                body_max_z = max(body_max_z, co.z)

        emesh.calc_loop_triangles()
        tri_count = len(emesh.loop_triangles)
        vert_count = len(emesh.vertices)
        eval_obj.to_mesh_clear()
        return {
            "min_z": min_z,
            "max_z": max_z,
            "body_max_z": body_max_z,
            "staff_min_z": staff_min_z,
            "staff_max_z": staff_max_z,
            "tris": tri_count,
            "verts": vert_count,
        }

    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = True
    arm_obj.animation_data.action = None
    clear_pose(arm_obj)
    rest = eval_bounds()

    def eval_action_stats(action):
        arm_obj.animation_data.action = action
        if hasattr(action, "slots") and len(action.slots) > 0:
            arm_obj.animation_data.action_slot = action.slots[0]
        min_z_all = 1e9
        head_ys = []
        for f in range(17):
            bpy.context.scene.frame_set(f)
            b = eval_bounds()
            min_z_all = min(min_z_all, b["min_z"])
            pb_head = arm_obj.pose.bones["Head"]
            head_world = arm_obj.matrix_world @ pb_head.head
            head_ys.append(head_world.y)
        y_travel_cm = (max(head_ys) - min(head_ys)) * 100.0
        arm_obj.animation_data.action = None
        clear_pose(arm_obj)
        return min_z_all, y_travel_cm

    walk_min_z, walk_head_travel_cm = eval_action_stats(walk_action)
    idle_min_z, idle_head_travel_cm = eval_action_stats(idle_action)

    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = False

    return {
        "rest": rest,
        "walk_min_z": walk_min_z,
        "walk_head_travel_cm": walk_head_travel_cm,
        "idle_min_z": idle_min_z,
        "idle_head_travel_cm": idle_head_travel_cm,
    }


# ==============================================================================
# Export GLB
# ==============================================================================
def export_glb(arm_obj, mesh_obj):
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.gltf(
        filepath=GLB_PATH,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_skins=True,
        export_all_influences=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_force_sampling=False,
        export_optimize_animation_size=False,
        export_optimize_animation_keep_anim_armature=True,
        export_frame_range=False,
        export_frame_step=1,
        export_bake_animation=False,
        export_def_bones=True,
    )
    enforce_glb_step_on_twos(GLB_PATH)
    size_bytes = os.path.getsize(GLB_PATH)
    log(f"Exported GLB: {GLB_PATH} ({size_bytes} bytes)")
    return size_bytes


def enforce_glb_step_on_twos(glb_path: str):
    """
    Blender's glTF 2.0 exporter always resamples Armature bone channels per frame
    with LINEAR interpolation. Convert all exported animation samplers cleanly to
    true glTF 2.0 STEP interpolation keeping only the 9 on-twos keyframes
    (frames 0, 2, 4, 6, 8, 10, 12, 14, 16 at 24 fps = 0.0000..0.6667 s).
    """
    with open(glb_path, "rb") as f:
        raw = f.read()

    magic, version, _total_len = struct.unpack("<4sII", raw[:12])
    if magic != b"glTF" or version != 2:
        raise ValueError("Invalid GLB header")

    json_len, json_type = struct.unpack("<I4s", raw[12:20])
    if json_type != b"JSON":
        raise ValueError("Expected JSON chunk first")
    gltf = json.loads(raw[20 : 20 + json_len].decode("utf-8"))

    bin_offset = 20 + json_len
    bin_len, bin_type = struct.unpack("<I4s", raw[bin_offset : bin_offset + 8])
    if bin_type != b"BIN\x00":
        raise ValueError("Expected BIN chunk second")
    bin_buf = bytearray(raw[bin_offset + 8 : bin_offset + 8 + bin_len])

    type_comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    keep_indices = [0, 2, 4, 6, 8, 10, 12, 14, 16]

    def read_float_accessor(acc_idx):
        acc = gltf["accessors"][acc_idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        comps = type_comps[acc["type"]]
        stride = bv.get("byteStride", comps * 4)
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        vals = []
        for i in range(acc["count"]):
            off = base + i * stride
            vals.append(struct.unpack_from(f"<{comps}f", bin_buf, off))
        return acc, vals, comps

    def append_float_accessor(vals, acc_type: str, include_minmax: bool):
        comps = type_comps[acc_type]
        # 4-byte align
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        bv_offset = len(bin_buf)
        for tup in vals:
            bin_buf.extend(struct.pack(f"<{comps}f", *tup))
        bv_len = len(bin_buf) - bv_offset

        bv_idx = len(gltf["bufferViews"])
        gltf["bufferViews"].append({
            "buffer": 0,
            "byteOffset": bv_offset,
            "byteLength": bv_len,
        })
        acc_dict = {
            "bufferView": bv_idx,
            "componentType": 5126,  # FLOAT
            "count": len(vals),
            "type": acc_type,
        }
        if include_minmax and len(vals) > 0:
            acc_dict["min"] = [min(v[c] for v in vals) for c in range(comps)]
            acc_dict["max"] = [max(v[c] for v in vals) for c in range(comps)]
        acc_idx = len(gltf["accessors"])
        gltf["accessors"].append(acc_dict)
        return acc_idx

    # Shared 9-keyframe timestamp accessor (0, 2, 4, ..., 16 at 24 fps)
    step_times = [(k / 24.0,) for k in keep_indices]
    shared_time_acc = append_float_accessor(step_times, "SCALAR", include_minmax=True)

    sampler_count = 0
    for anim in gltf.get("animations", []):
        for sampler in anim.get("samplers", []):
            sampler["interpolation"] = "STEP"
            in_acc, _in_vals, _ = read_float_accessor(sampler["input"])
            out_acc, out_vals, _ = read_float_accessor(sampler["output"])
            if in_acc["count"] == 17 and out_acc["count"] == 17:
                decimated = [out_vals[idx] for idx in keep_indices]
                # Enforce bit-exact loop endpoint closure (frame 16 == frame 0)
                decimated[-1] = decimated[0]
                sampler["input"] = shared_time_acc
                sampler["output"] = append_float_accessor(decimated, out_acc["type"], include_minmax=False)
            sampler_count += 1

    # Update buffer length and write valid 4-byte padded GLB
    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_buf)

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<4sII", b"glTF", 2, total_length)
    json_chunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    bin_chunk = struct.pack("<I4s", len(bin_buf), b"BIN\x00") + bytes(bin_buf)

    with open(glb_path, "wb") as f:
        f.write(header + json_chunk + bin_chunk)

    log(f"Enforced glTF 2.0 STEP on-twos interpolation on {sampler_count} samplers (9 keyframes, 0..16 @ 24fps)")


# ==============================================================================
# Cycles CPU Studio Setup & 4-View Turnaround Render
# ==============================================================================
def point_camera_at(cam_obj, target_pt):
    direction = Vector(target_pt) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def setup_studio_and_render(arm_obj, walk_action):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.view_settings.view_transform = (
        "AgX"
        if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
        else "Standard"
    )
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = hex_rgba("#120A2E")
    bg.inputs["Strength"].default_value = 0.78

    # Subtle seamless dark studio floor plane at Z = -0.001 for clean contact shadows
    bm_floor = bmesh.new()
    bmesh.ops.create_cone(bm_floor, cap_ends=True, cap_tris=False, segments=48, radius1=3.2, radius2=3.2, depth=0.02)
    for v in bm_floor.verts:
        v.co.z -= 0.0105
    floor_mat = make_principled_mat("StudioFloorMat", "#140B32", roughness=0.95, specular=0.04)
    finish_bmesh_object(bm_floor, "StudioFloor", floor_mat, smooth=True)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 56.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    rig_empty = bpy.data.objects.new("LightRig", None)
    bpy.context.collection.objects.link(rig_empty)

    def add_area_light(name, loc, target, color_hex, energy, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.color = hex_rgb(color_hex)
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.parent = rig_empty
        lo.location = Vector(loc)
        d = Vector(target) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return lo

    # Warm amber left key (#FFB82A)
    add_area_light("KeyAmber", (-2.2, -1.8, 2.0), (0.0, 0.0, 0.70), "#FFB82A", 148.0, 1.4)
    # Cool ice-cyan right rim (#38EEFF)
    add_area_light("RimCyan", (2.2, 1.4, 1.8), (0.0, 0.0, 0.75), "#38EEFF", 168.0, 1.1)
    # Subtle soft lavender fill
    add_area_light("FillSoft", (1.6, -2.3, 0.9), (0.0, 0.0, 0.65), "#9E7CFF", 44.0, 2.0)
    # Gentle top fill
    add_area_light("TopSoft", (0.0, 0.8, 2.8), (0.0, 0.0, 0.85), "#D8C8FF", 32.0, 1.8)

    # Enchanted crystal local cyan glow
    c_light_data = bpy.data.lights.new(name="CrystalGlowLight", type="POINT")
    c_light_data.color = hex_rgb("#38EEFF")
    c_light_data.energy = 11.0
    c_light_data.shadow_soft_size = 0.08
    c_light_obj = bpy.data.objects.new(name="CrystalGlowLight", object_data=c_light_data)
    bpy.context.collection.objects.link(c_light_obj)
    c_light_obj.parent = arm_obj
    c_light_obj.parent_type = "BONE"
    c_light_obj.parent_bone = "Staff"
    c_light_obj.location = Vector((0.0, 0.76, 0.0))

    def render_view(out_path, cam_pos, target_pos, pose_walk_frame=None):
        for tr in arm_obj.animation_data.nla_tracks:
            tr.mute = True
        if pose_walk_frame is not None:
            arm_obj.animation_data.action = walk_action
            if hasattr(walk_action, "slots") and len(walk_action.slots) > 0:
                arm_obj.animation_data.action_slot = walk_action.slots[0]
            scene.frame_set(pose_walk_frame)
        else:
            arm_obj.animation_data.action = None
            clear_pose(arm_obj)
            scene.frame_set(0)

        bpy.context.view_layer.update()

        cam_obj.location = Vector(cam_pos)
        point_camera_at(cam_obj, target_pos)

        dx = target_pos[0] - cam_pos[0]
        dy = target_pos[1] - cam_pos[1]
        az = math.atan2(dy, dx) - math.pi / 2.0
        rig_empty.rotation_euler = (0.0, 0.0, az)

        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        log(f"Rendered: {out_path}")

    # Generous, well-framed studio shots across all 4 quadrants:
    # 1. Back 3/4 Iso: upright golden crescent moon + stars, crooked hat, right sleeve + glowing cyan staff
    render_view(VIEW_BACK_PATH, (1.16, 2.58, 1.24), (-0.06, 0.0, 0.68), pose_walk_frame=None)

    # 2. Front 3/4 Iso: shadowed cowl, glowing amber eyes, gold hatband & buckle, bell sleeves, cute boots, staff
    render_view(VIEW_FRONT_PATH, (1.08, -2.62, 0.94), (-0.06, -0.02, 0.68), pose_walk_frame=None)

    # 3. Side Profile: clean profile with generous headroom for crystal apex & staff base
    render_view(VIEW_SIDE_PATH, (-2.94, -0.18, 0.76), (-0.03, -0.03, 0.68), pose_walk_frame=None)

    # 4. Walk Mid-Thrust (frame 4): lower eye-level angle showcasing pigeon head-bob thrust, glowing eyes, stride, hat flop
    render_view(VIEW_WALK_PATH, (2.28, -1.68, 0.74), (-0.04, -0.04, 0.68), pose_walk_frame=4)


# ==============================================================================
# Main Entrypoint
# ==============================================================================
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    log("=== Contender E (Gemini Neon High) — Blender 4.5.18 LTS Wizard Spike ===")
    log(f"Blender version: {bpy.app.version_string}")

    clear_scene()
    mats = build_materials()

    cloak_obj = build_cloak(mats)
    cowl_obj = build_cowl_collar(mats)
    head_obj, eyes_obj = build_head_and_eyes(mats)
    brim_obj, crown_obj, band_obj = build_wizard_hat(mats)
    sleeve_parts = build_sleeves(mats)
    boot_l = build_boot("Boot_L", +0.105, +12.0, "Foot_L", mats)
    boot_r = build_boot("Boot_R", -0.105, -12.0, "Foot_R", mats)
    staff_obj, crystal_obj = build_staff_and_crystal(mats)

    all_parts = [
        cloak_obj,
        cowl_obj,
        head_obj,
        eyes_obj,
        brim_obj,
        crown_obj,
        band_obj,
        *sleeve_parts,
        boot_l,
        boot_r,
        staff_obj,
        crystal_obj,
    ]
    wizard_mesh = join_parts(all_parts, name="WizardMesh")

    arm_obj = build_armature()
    bind_mesh_to_armature(wizard_mesh, arm_obj)
    walk_action, idle_action = build_animations(arm_obj)

    stats = measure_rigged_mesh(wizard_mesh, arm_obj, walk_action, idle_action)
    rest = stats["rest"]
    body_h = rest["body_max_z"] - rest["min_z"]
    staff_h = rest["staff_max_z"] - rest["staff_min_z"]

    log("--- Measurements ---")
    log(f"Wizard body height: {body_h:.4f} m (min_z={rest['min_z']:.4f}, body_max_z={rest['body_max_z']:.4f})")
    log(f"Staff height:       {staff_h:.4f} m (staff_min_z={rest['staff_min_z']:.4f}, staff_max_z={rest['staff_max_z']:.4f})")
    log(f"Triangles:          {rest['tris']}")
    log(f"Vertices:           {rest['verts']}")
    log(f"Materials:          {len(wizard_mesh.data.materials)}")
    log(f"Bones:              {len(arm_obj.data.bones)} ({', '.join(b.name for b in arm_obj.data.bones)})")
    log(f"Walk head travel:   {stats['walk_head_travel_cm']:.2f} cm (forward/back)")
    log(f"Idle head travel:   {stats['idle_head_travel_cm']:.2f} cm")
    log(f"Floor contact minZ: rest={rest['min_z']:.4f} m, walk={stats['walk_min_z']:.4f} m, idle={stats['idle_min_z']:.4f} m")

    glb_size = export_glb(arm_obj, wizard_mesh)
    log(f"GLB size bytes:     {glb_size}")

    setup_studio_and_render(arm_obj, walk_action)
    log("=== BUILD SUCCEEDED ===")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("=== BUILD FAILED ===")
        log(traceback.format_exc())
        raise
    finally:
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(LOG_LINES) + "\n")
