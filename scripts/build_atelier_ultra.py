"""Create high-craft 3D atelier instruments (calligraphy brush, fineliner, signpen, highlighter, correction tape)
and bake 2x Cycles portrait & writer projections."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
out = Path(args[0]).resolve()
mode = args[1] if len(args) > 1 else "final"
low = mode == "runtime"
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "MILLIMETERS"
parts = []
MM = .001


def set_input(node, names, value):
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return


def material(name, color, metal, rough, coat=0.0, coat_rough=0.06, alpha=1.0):
    m = bpy.data.materials.new(name)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    if coat > 0:
        set_input(bs, ("Coat Weight", "Clearcoat"), coat)
        set_input(bs, ("Coat Roughness", "Clearcoat Roughness"), coat_rough)
    if alpha < 1.0:
        bs.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    m.diffuse_color = (*color, alpha)
    return m


# Shared tint-friendly neutral PBR materials (recolored live in WebGL and via StationeryTint in 2D WebP layers)
body_mat = material("AtelierBody", (.50, .50, .50), .06, .24, coat=.55, coat_rough=.07)
bamboo_mat = material("BambooShaft", (.52, .48, .42), .03, .30, coat=.48, coat_rough=.12)
lacquer_mat = material("AtelierLacquer", (.46, .46, .46), .04, .18, coat=1.0, coat_rough=.04)
ferrule_mat = material("HornFerrule", (.045, .042, .040), .05, .24, coat=.55, coat_rough=.10)
grip_mat = material("AtelierGrip", (.16, .17, .18), .04, .48)
metal_mat = material("AtelierSteel", (.74, .77, .80), .94, .15, coat=.28, coat_rough=.06)
trim_mat = material("AtelierTrim", (.76, .66, .46), .93, .14, coat=.34, coat_rough=.05)
hair_base_mat = material("HairBase", (.78, .73, .64), .00, .62, coat=.04, coat_rough=.45)
hair_tip_mat = material("HairTip", (.34, .34, .34), .00, .48, coat=.14, coat_rough=.28)
ink_felt_mat = material("InkFelt", (.46, .46, .46), .01, .52, coat=.10, coat_rough=.35)
tape_shell_mat = material("TapeShell", (.52, .52, .52), .02, .08, coat=.95, coat_rough=.04, alpha=.46)
tape_ribbon_mat = material("TapeRibbon", (.92, .91, .89), .01, .30, coat=.16, coat_rough=.18)
spool_mat = material("TapeSpool", (.36, .39, .42), .10, .34, coat=.24, coat_rough=.16)
cord_mat = material("SilkCord", (.42, .14, .13), .02, .55)


def build_brush_hair_shader(mat):
    """Procedural organic calligraphy bristle shader: fine longitudinal hair strands + feathered capillary ink gradient."""
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    set_input(bsdf, ("Sheen Weight", "Sheen"), 0.42)
    set_input(bsdf, ("Sheen Roughness",), 0.45)

    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex.outputs["UV"], sep.inputs["Vector"])

    # Fine hair strands running along U (x-axis) modulated across V (circumference)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.6, 85.0, 1.0)
    nt.links.new(tex.outputs["UV"], mapping.inputs["Vector"])

    strand_noise = nt.nodes.new("ShaderNodeTexNoise")
    strand_noise.inputs["Scale"].default_value = 2.6
    strand_noise.inputs["Detail"].default_value = 8.0
    strand_noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(mapping.outputs["Vector"], strand_noise.inputs["Vector"])

    # Feathered capillary ink wicking along individual strands: U + noise*0.18
    wick_mul = nt.nodes.new("ShaderNodeMath")
    wick_mul.operation = "MULTIPLY"
    wick_mul.inputs[1].default_value = 0.22
    nt.links.new(strand_noise.outputs["Fac"], wick_mul.inputs[0])

    wick_add = nt.nodes.new("ShaderNodeMath")
    wick_add.operation = "ADD"
    nt.links.new(sep.outputs["X"], wick_add.inputs[0])
    nt.links.new(wick_mul.outputs["Value"], wick_add.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "B_SPLINE"
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.28
    e0.color = (0.04, 0.06, 0.09, 1.0)
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.66
    e1.color = (0.82, 0.75, 0.63, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.47)
    e_mid.color = (0.28, 0.27, 0.26, 1.0)
    nt.links.new(wick_add.outputs["Value"], ramp.inputs["Fac"])

    # Subtle strand luminance variation on top of the gradient
    strand_tint = nt.nodes.new("ShaderNodeMix")
    strand_tint.data_type = "RGBA"
    strand_tint.blend_type = "MULTIPLY"
    strand_tint.inputs["Factor"].default_value = 0.24
    nt.links.new(ramp.outputs["Color"], strand_tint.inputs[6])
    nt.links.new(strand_noise.outputs["Fac"], strand_tint.inputs[7])
    nt.links.new(strand_tint.outputs[2], bsdf.inputs["Base Color"])

    # Roughness: slightly damper near ink tip (0.42), softer dry hair near ferrule (0.68)
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.inputs["From Min"].default_value = 0.25
    rough_map.inputs["From Max"].default_value = 0.68
    rough_map.inputs["To Min"].default_value = 0.40
    rough_map.inputs["To Max"].default_value = 0.70
    nt.links.new(wick_add.outputs["Value"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Micro strand bump
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.00025
    nt.links.new(strand_noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    return ramp


brush_hair_mat = bpy.data.materials.new("BrushHairUnified")
brush_hair_ramp = build_brush_hair_shader(brush_hair_mat)


def add_weighted_normal(obj):
    normal = obj.modifiers.new("Planar normals", "WEIGHTED_NORMAL")
    normal.keep_sharp = True
    normal.weight = 50


def make(name, vertices, faces, mat, tool, group, option="", smooth=True, weighted=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(c * MM for c in p) for p in vertices], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = smooth
    if weighted:
        add_weighted_normal(obj)
    obj["tool"] = tool
    obj["module"] = group
    obj["option"] = option
    parts.append(obj)
    return obj


def lathe(name, rings, mat, tool, group, option="", sides=56, cap_ends=True, profile_fn=None, weighted=True):
    """Build revolved solid along +X with optional circumferential sculpting profile_fn(x, r, angle)->(ry, rz)."""
    vertices = []
    for x, r in rings:
        for i in range(sides):
            a = 2 * math.pi * i / sides
            if profile_fn is not None:
                py, pz = profile_fn(x, r, a)
            else:
                py, pz = r * math.cos(a), r * math.sin(a)
            vertices.append((x, py, pz))
    faces = []
    for k in range(len(rings) - 1):
        a0, b0 = k * sides, (k + 1) * sides
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((a0 + i, a0 + j, b0 + j, b0 + i))
    if cap_ends:
        x0, r0 = rings[0]
        if r0 > 1e-4:
            c0 = len(vertices)
            vertices.append((x0, 0.0, 0.0))
            for i in range(sides):
                j = (i + 1) % sides
                faces.append((c0, j, i))
        x1, r1 = rings[-1]
        if r1 > 1e-4:
            c1 = len(vertices)
            vertices.append((x1, 0.0, 0.0))
            base = (len(rings) - 1) * sides
            for i in range(sides):
                j = (i + 1) % sides
                faces.append((c1, base + i, base + j))
    return make(name, vertices, faces, mat, tool, group, option, smooth=True, weighted=weighted)


def loft_sections(name, sections, mat, tool, group, option="", cap_ends=True, weighted=True):
    """Loft closed 2D cross-sections [(x, [(y, z), ...]), ...] with equal vertex counts."""
    n = len(sections[0][1])
    vertices = []
    for x, pts in sections:
        for py, pz in pts:
            vertices.append((x, py, pz))
    faces = []
    for k in range(len(sections) - 1):
        a0, b0 = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a0 + i, a0 + j, b0 + j, b0 + i))
    if cap_ends:
        x0, pts0 = sections[0]
        cy0 = sum(p[0] for p in pts0) / n
        cz0 = sum(p[1] for p in pts0) / n
        c0 = len(vertices)
        vertices.append((x0, cy0, cz0))
        for i in range(n):
            j = (i + 1) % n
            faces.append((c0, j, i))
        x1, pts1 = sections[-1]
        cy1 = sum(p[0] for p in pts1) / n
        cz1 = sum(p[1] for p in pts1) / n
        c1 = len(vertices)
        vertices.append((x1, cy1, cz1))
        base = (len(sections) - 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((c1, base + i, base + j))
    return make(name, vertices, faces, mat, tool, group, option, smooth=True, weighted=weighted)


def rounded_rect_pts(half_y, half_z, radius, n_per_corner=6):
    r = min(radius, half_y * .92, half_z * .92)
    cy, cz = half_y - r, half_z - r
    pts = []
    corners = [(cy, cz, 0.0), (-cy, cz, math.pi / 2), (-cy, -cz, math.pi), (cy, -cz, 1.5 * math.pi)]
    for ox, oz, start in corners:
        for k in range(n_per_corner):
            a = start + (math.pi / 2) * (k / n_per_corner)
            pts.append((ox + r * math.cos(a), oz + r * math.sin(a)))
    return pts


def build_pocket_clip(name, tool, x_tail, x_tip, base_r, width, thick, drop_z=0.0):
    """Sculpted spring clip sitting along +Z side of barrel."""
    pts = []
    steps = 22
    for i in range(steps + 1):
        t = i / steps
        x = x_tail + (x_tip - x_tail) * t
        if t < .08:
            z = base_r + .25 + (t / .08) * 1.35
            w = width * (.82 + .18 * t / .08)
            h = thick * 1.15
        elif t < .88:
            u = (t - .08) / .80
            z = base_r + 1.60 - .45 * math.sin(u * math.pi * .65) + drop_z * u
            w = width * (1.0 - .18 * u)
            h = thick * (1.0 - .12 * u)
        else:
            u = (t - .88) / .12
            z = base_r + 1.15 - .55 * math.sin(u * math.pi) + .25 * u + drop_z
            w = width * (.82 - .32 * u)
            h = thick * (.88 + .15 * math.sin(u * math.pi))
        pts.append((x, z, w / 2, h))

    profile_n = 12
    sections = []
    for x, z, hw, h in pts:
        ring = []
        for k in range(profile_n):
            a = 2 * math.pi * k / profile_n
            py = hw * math.cos(a)
            pz = z + (h / 2) * math.sin(a)
            ring.append((py, pz))
        sections.append((x, ring))
    return loft_sections(name, sections, metal_mat, tool, "clip", "", cap_ends=True, weighted=True)


# =============================================================================
# 1. CALLIGRAPHY BRUSH (毛笔) — HERO SCULPTED 3D INSTRUMENT
# =============================================================================
def bristle_profile(form):
    def fn(x, r, a):
        env = math.sin(min(1.0, max(0.0, x / 26.5)) * math.pi)
        # Organic clustered fine bristle flutes so both WebGL and Cycles catch realistic hair bundles
        flute = (
            1.0
            + (.034 if form == "fan" else .022) * env * math.sin(22 * a)
            + .014 * env * math.sin(39 * a + .7)
            + .008 * env * math.sin(61 * a + 1.4)
        )
        if form == "fan":
            flute += .042 * (1.0 - min(1.0, x / 17.0)) * math.sin(10 * a + .3)
            return r * flute * 1.12 * math.cos(a), r * flute * .88 * math.sin(a)
        return r * flute * math.cos(a), r * flute * math.sin(a)
    return fn


hair_profiles = {
    "point": [
        (0.0, .05), (.35, .14), (1.2, .38), (2.8, .82), (5.0, 1.42), (7.6, 2.02),
        (10.5, 2.58), (13.4, 3.00), (16.0, 3.24), (18.6, 3.30), (21.2, 3.20),
        (23.6, 3.04), (25.6, 2.92), (26.8, 2.86),
    ],
    "round": [
        (0.0, .08), (.35, .22), (1.3, .60), (3.0, 1.28), (5.2, 2.12), (7.8, 2.92),
        (10.6, 3.58), (13.4, 3.98), (16.0, 4.18), (18.6, 4.12), (21.2, 3.90),
        (23.6, 3.58), (25.6, 3.26), (26.8, 3.12),
    ],
    "fan": [
        (0.0, .16), (.45, .42), (1.5, .98), (3.2, 1.84), (5.5, 2.78), (8.2, 3.64),
        (11.0, 4.28), (13.5, 4.66), (16.0, 4.84), (18.6, 4.64), (21.2, 4.24),
        (23.6, 3.78), (25.6, 3.38), (26.8, 3.18),
    ],
}

for form, rings in hair_profiles.items():
    pf = bristle_profile(form)
    h_obj = lathe(f"Brush hair {form}", rings, brush_hair_mat, "calligraphy", "nib", form, sides=64, profile_fn=pf, weighted=False)
    h_obj["brushHair"] = True

# Ferrule / pen mouth (笔斗) — 3 distinct sculpted styles
lathe("Brush ferrule original", [
    (25.6, 3.22), (26.0, 3.65), (26.8, 3.96), (29.5, 4.28), (34.0, 4.62),
    (39.0, 4.86), (42.8, 4.94), (43.4, 4.78), (43.8, 4.42),
], ferrule_mat, "calligraphy", "grip", "original", sides=56)

lathe("Brush ferrule bamboo", [
    (25.6, 3.22), (26.0, 3.62), (27.0, 3.90), (31.0, 4.25), (36.5, 4.55),
    (41.8, 4.72), (43.0, 4.88), (43.5, 4.66), (43.8, 4.36),
], ferrule_mat, "calligraphy", "grip", "bamboo", sides=56)

lathe("Brush ferrule slender", [
    (25.6, 3.16), (26.1, 3.50), (27.2, 3.74), (32.0, 4.02), (38.0, 4.22),
    (42.6, 4.30), (43.4, 4.18), (43.8, 4.00),
], lacquer_mat, "calligraphy", "grip", "slenderBrush", sides=56)

# Double ornamental collar rings (金环/黄铜束圈)
lathe("Brush collar ring", [
    (43.4, 4.58), (43.7, 5.02), (44.8, 5.06), (45.1, 4.76),
    (45.5, 4.76), (45.8, 5.02), (46.5, 5.00), (46.8, 4.62),
], trim_mat, "calligraphy", "ring", "", sides=56)

# Brush shafts (笔杆) — 3 distinct sculpted styles
# 1) original: rosewood / stained bamboo gently contoured barrel
lathe("Brush shaft original", [
    (46.5, 4.56), (47.2, 4.84), (56.0, 4.94), (74.0, 5.02), (96.0, 4.96),
    (118.0, 4.78), (136.0, 4.52), (140.4, 4.40), (141.0, 4.12),
], bamboo_mat, "calligraphy", "body", "original", sides=56)

# 2) bamboo: realistic segmented bamboo nodes (竹节双棱凹凸)
bamboo_rings = [(46.5, 4.52), (47.2, 4.72), (56.0, 4.68), (64.5, 4.66)]
for node_x in (68.0, 100.0, 130.0):
    bamboo_rings += [
        (node_x - 2.4, 4.72), (node_x - 1.2, 5.10), (node_x - .4, 5.04),
        (node_x, 4.78),
        (node_x + .4, 5.02), (node_x + 1.2, 5.08), (node_x + 2.5, 4.70),
    ]
    if node_x < 125.0:
        bamboo_rings += [(node_x + 14.0, 4.60), (node_x + 27.5, 4.64)]
bamboo_rings += [(138.0, 4.56), (142.2, 4.46), (142.8, 4.18)]
lathe("Brush shaft bamboo", bamboo_rings, bamboo_mat, "calligraphy", "body", "bamboo", sides=56)

# 3) slenderBrush: sleek piano-lacquer tapered fine brush shaft
lathe("Brush shaft slender", [
    (46.5, 4.16), (47.2, 4.30), (62.0, 4.18), (85.0, 3.92), (112.0, 3.52),
    (136.0, 3.04), (146.5, 2.74), (148.0, 2.35), (148.8, 1.55), (149.2, .45),
], lacquer_mat, "calligraphy", "body", "slenderBrush", sides=56)

# Tail cap + braided silk loop (牛角顶帽 + 挂绳) for original & bamboo
lathe("Brush tail cap", [
    (140.6, 4.15), (141.2, 4.46), (144.8, 4.36), (147.6, 4.02), (149.2, 3.30),
    (150.0, 2.15), (150.4, .95),
], ferrule_mat, "calligraphy", "cap", "original", sides=48)
lathe("Brush tail cap bamboo", [
    (142.4, 4.20), (143.0, 4.52), (146.4, 4.42), (149.0, 4.05), (150.5, 3.20),
    (151.2, 1.95), (151.6, .85),
], ferrule_mat, "calligraphy", "cap", "bamboo", sides=48)

# Silk hanging cord torus at tail
def make_cord_loop(name, cx, opt):
    ring_n, tube_n = 28, 12
    R, r_tube = 3.2, .52
    verts, faces = [], []
    for i in range(ring_n):
        u = 2 * math.pi * i / ring_n
        # Slight teardrop stretch along +X
        px = cx + R * (1.28 * math.cos(u) + .92)
        pz = R * .84 * math.sin(u)
        tx, tz = -1.28 * math.sin(u), .84 * math.cos(u)
        tl = math.hypot(tx, tz) or 1.0
        nx, nz = tz / tl, -tx / tl
        for j in range(tube_n):
            v = 2 * math.pi * j / tube_n
            vx = px + r_tube * math.cos(v) * nx
            vy = r_tube * math.sin(v)
            vz = pz + r_tube * math.cos(v) * nz
            verts.append((vx, vy, vz))
    for i in range(ring_n):
        ni = (i + 1) % ring_n
        for j in range(tube_n):
            nj = (j + 1) % tube_n
            faces.append((i * tube_n + j, ni * tube_n + j, ni * tube_n + nj, i * tube_n + nj))
    return make(name, verts, faces, cord_mat, "calligraphy", "cap", opt, smooth=True, weighted=False)

make_cord_loop("Brush cord original", 150.1, "original")
make_cord_loop("Brush cord bamboo", 151.3, "bamboo")


# =============================================================================
# 2. FINELINER (针管勾线笔) — PRECISION DRAFTING INSTRUMENT
# =============================================================================
tip_f = lathe("Fineliner nib tip", [
    (0.0, .06), (.06, .20), (.55, .21), (1.15, .21),
], ink_felt_mat, "fineliner", "nib", "", sides=32)
tip_f["contact"] = True
lathe("Fineliner needle sleeve", [
    (.85, .28), (.95, .36), (4.60, .36), (4.72, .54), (4.85, .64), (7.60, .64),
    (7.78, .92), (8.05, 1.14), (11.2, 1.62), (14.6, 2.55), (15.2, 3.05),
], metal_mat, "fineliner", "nib", "", sides=48)

def fineliner_grip_profile(x, r, a):
    if 19.0 <= x <= 41.0:
        env = math.sin((x - 19.0) / 22.0 * math.pi)
        r = r * (1.0 - .025 * env * (0.5 + 0.5 * math.cos(16 * a)))
    return r * math.cos(a), r * math.sin(a)

lathe("Fineliner grip", [
    (15.0, 3.02), (16.4, 3.55), (19.0, 4.10), (25.0, 4.48), (34.0, 4.62),
    (41.0, 4.66), (43.8, 4.68), (44.2, 4.45),
], grip_mat, "fineliner", "grip", "", sides=64, profile_fn=fineliner_grip_profile)

lathe("Fineliner ring", [
    (44.0, 4.48), (44.3, 4.78), (46.8, 4.78), (47.1, 4.52),
], trim_mat, "fineliner", "ring", "", sides=56)

def hex_barrel_profile(_x, r, a):
    """Micro-chamfered 6-sided drafting barrel profile so faceted bodies catch crisp planar highlights."""
    sector = math.floor((a / (2 * math.pi)) * 6)
    local = ((a / (2 * math.pi)) * 6) - sector
    t = .06 + .88 * local if .08 < local < .92 else (0.0 if local <= .08 else .975)
    a0 = 2 * math.pi * sector / 6 + math.pi / 6
    a1 = 2 * math.pi * (sector + 1) / 6 + math.pi / 6
    py = r * ((1 - t) * math.cos(a0) + t * math.cos(a1))
    pz = r * ((1 - t) * math.sin(a0) + t * math.sin(a1))
    if local <= .08 or local >= .92:
        py *= .988
        pz *= .988
    return py, pz


lathe("Fineliner body", [
    (46.9, 4.54), (47.3, 4.72), (72.0, 4.74), (105.0, 4.72), (126.4, 4.68), (127.0, 4.46),
], body_mat, "fineliner", "body", "round", sides=60)

lathe("Fineliner body faceted", [
    (46.9, 4.54), (47.3, 4.82), (72.0, 4.85), (105.0, 4.82), (126.4, 4.76), (127.0, 4.46),
], body_mat, "fineliner", "body", "faceted", sides=48, profile_fn=hex_barrel_profile)

lathe("Fineliner cap", [
    (126.8, 4.48), (127.3, 4.74), (138.8, 4.68), (140.4, 4.35), (141.2, 3.60), (141.6, 2.10),
], ferrule_mat, "fineliner", "cap", "", sides=56)

build_pocket_clip("Fineliner clip", "fineliner", 136.0, 94.0, 4.70, 2.35, .92)


# =============================================================================
# 3. SIGNPEN (软头签字笔 / 秀丽笔) — FLEXIBLE BRUSH-TIP SIGNING PEN
# =============================================================================
tip_s = lathe("Signpen brush tip", [
    (0.0, .09), (.25, .20), (1.0, .46), (2.4, .88), (4.6, 1.36), (7.4, 1.66), (9.2, 1.72),
], hair_tip_mat, "signpen", "nib", "", sides=48)
tip_s["contact"] = True
lathe("Signpen tip collar", [
    (8.8, 1.76), (9.3, 2.02), (12.0, 2.52), (15.2, 3.12), (16.0, 3.35),
], ferrule_mat, "signpen", "nib", "", sides=48)

lathe("Signpen grip", [
    (15.8, 3.34), (18.5, 3.92), (24.0, 4.48), (32.0, 4.80), (41.0, 4.98), (45.6, 5.04), (46.0, 4.82),
], grip_mat, "signpen", "grip", "", sides=56)

lathe("Signpen ring", [
    (45.8, 4.85), (46.1, 5.14), (48.4, 5.14), (48.7, 4.88),
], trim_mat, "signpen", "ring", "", sides=56)

lathe("Signpen body", [
    (48.5, 4.90), (49.0, 5.08), (74.0, 5.20), (104.0, 5.08), (129.0, 4.78), (129.6, 4.55),
], lacquer_mat, "signpen", "body", "round", sides=60)

lathe("Signpen body faceted", [
    (48.5, 4.90), (49.0, 5.18), (74.0, 5.30), (104.0, 5.18), (129.0, 4.86), (129.6, 4.55),
], lacquer_mat, "signpen", "body", "faceted", sides=48, profile_fn=hex_barrel_profile)

lathe("Signpen cap", [
    (129.4, 4.56), (130.0, 4.82), (138.0, 4.62), (141.6, 4.02), (143.2, 2.95), (144.0, 1.45),
], lacquer_mat, "signpen", "cap", "", sides=56)

build_pocket_clip("Signpen clip", "signpen", 137.0, 96.0, 4.95, 2.55, 1.0)


# =============================================================================
# 4. HIGHLIGHTER (斜头荧光笔) — BEVELED CHISEL-TIP FLAT-OVAL MARKER
# =============================================================================
# Chisel felt nib: beveled rectangular cross-section sliced at 34 deg along Y
chisel_pts = rounded_rect_pts(2.45, .92, .38, n_per_corner=5)
chisel_sections = []
for frac in (0.0, .06, .35, .70, 1.0):
    pts_s = []
    for py, pz in chisel_pts:
        # At front face (frac=0), slant x by py so tip forms authentic 34-degree chisel wedge
        slope_x = (py + 2.45) * .68
        x = (slope_x * (1.0 - frac) + 9.2 * frac)
        scale = (.90 + .10 * frac) if frac < .1 else (1.0 + .06 * frac)
        pts_s.append((x, py * scale, pz * scale))
    chisel_sections.append(pts_s)

# Build chisel directly since x varies across front face
c_n = len(chisel_pts)
c_verts, c_faces = [], []
for ring in chisel_sections:
    c_verts.extend(ring)
for k in range(len(chisel_sections) - 1):
    a0, b0 = k * c_n, (k + 1) * c_n
    for i in range(c_n):
        j = (i + 1) % c_n
        c_faces.append((a0 + i, a0 + j, b0 + j, b0 + i))
# Front chisel face cap
fc = len(c_verts)
f_avg = tuple(sum(p[d] for p in chisel_sections[0]) / c_n for d in range(3))
c_verts.append(f_avg)
for i in range(c_n):
    j = (i + 1) % c_n
    c_faces.append((fc, j, i))
# Back cap
bc = len(c_verts)
b_avg = tuple(sum(p[d] for p in chisel_sections[-1]) / c_n for d in range(3))
c_verts.append(b_avg)
base_b = (len(chisel_sections) - 1) * c_n
for i in range(c_n):
    j = (i + 1) % c_n
    c_faces.append((bc, base_b + i, base_b + j))

h_nib = make("Highlighter chisel nib", c_verts, c_faces, ink_felt_mat, "highlighter", "nib", "", smooth=True, weighted=True)
h_nib["contact"] = True

# Stepped collar + ergonomic flat-oval grip/ring/body/cap
loft_sections("Highlighter collar", [
    (8.6, rounded_rect_pts(3.15, 1.58, .75)),
    (9.4, rounded_rect_pts(3.45, 1.85, .90)),
    (15.5, rounded_rect_pts(4.25, 2.45, 1.35)),
    (20.5, rounded_rect_pts(5.10, 3.05, 1.80)),
], ferrule_mat, "highlighter", "nib", "")

loft_sections("Highlighter grip", [
    (20.2, rounded_rect_pts(5.10, 3.05, 1.80)),
    (24.0, rounded_rect_pts(5.95, 3.55, 2.15)),
    (32.0, rounded_rect_pts(6.85, 4.10, 2.55)),
    (39.6, rounded_rect_pts(7.28, 4.35, 2.75)),
], grip_mat, "highlighter", "grip", "")

loft_sections("Highlighter ring", [
    (39.4, rounded_rect_pts(7.24, 4.32, 2.72)),
    (40.0, rounded_rect_pts(7.52, 4.52, 2.86)),
    (43.6, rounded_rect_pts(7.52, 4.52, 2.86)),
    (44.2, rounded_rect_pts(7.28, 4.36, 2.75)),
], trim_mat, "highlighter", "ring", "")

loft_sections("Highlighter body", [
    (44.0, rounded_rect_pts(7.32, 4.38, 2.76)),
    (45.2, rounded_rect_pts(7.48, 4.48, 2.85)),
    (80.0, rounded_rect_pts(7.55, 4.52, 2.88)),
    (116.8, rounded_rect_pts(7.42, 4.44, 2.80)),
    (118.0, rounded_rect_pts(7.16, 4.25, 2.66)),
], body_mat, "highlighter", "body", "")

loft_sections("Highlighter cap", [
    (117.8, rounded_rect_pts(7.18, 4.26, 2.68)),
    (118.6, rounded_rect_pts(7.46, 4.46, 2.82)),
    (131.5, rounded_rect_pts(7.28, 4.34, 2.72)),
    (133.2, rounded_rect_pts(6.65, 3.85, 2.40)),
    (134.0, rounded_rect_pts(5.40, 2.95, 1.80)),
], ferrule_mat, "highlighter", "cap", "")


# =============================================================================
# 5. CORRECTION TAPE (修正带) — CRYSTAL-SHELL GEARED DISPENSER
# =============================================================================
# Roller nose tip + white tape ribbon strip wrapping around leading edge
t_nose = loft_sections("Tape roller nose", [
    (0.0, rounded_rect_pts(.55, 2.25, .26, n_per_corner=4)),
    (1.4, rounded_rect_pts(1.15, 2.48, .42, n_per_corner=4)),
    (6.2, rounded_rect_pts(2.45, 2.85, .75, n_per_corner=4)),
    (13.5, rounded_rect_pts(4.20, 3.40, 1.15, n_per_corner=4)),
], tape_ribbon_mat, "tape", "nib", "")
t_nose["contact"] = True

# Protective tip collar
loft_sections("Tape tip guard", [
    (11.5, rounded_rect_pts(4.25, 3.70, 1.30, n_per_corner=4)),
    (14.0, rounded_rect_pts(5.45, 4.20, 1.65, n_per_corner=4)),
    (17.5, rounded_rect_pts(7.20, 4.85, 2.15, n_per_corner=4)),
], ferrule_mat, "tape", "grip", "")

# Internal geared spools (visible through translucent shell!)
def make_gear_spool(name, cx, cy, r_outer, r_inner, half_z, teeth=0, mat=spool_mat):
    n = teeth * 4 if teeth > 0 else 44
    pts_outer = []
    for i in range(n):
        a = 2 * math.pi * i / n
        if teeth > 0:
            tooth = 1.0 if (i % 4) in (1, 2) else 0.0
            rad = r_outer + tooth * 1.15
        else:
            rad = r_outer
        pts_outer.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    verts, faces = [], []
    # Front/back rings at -half_z and +half_z with center hole r_inner
    for z in (-half_z, half_z):
        for px, py in pts_outer:
            verts.append((px, py, z))
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((cx + r_inner * math.cos(a), cy + r_inner * math.sin(a), z))
    stride = 2 * n
    for i in range(n):
        j = (i + 1) % n
        # Outer rim
        faces.append((i, j, stride + j, stride + i))
        # Inner axle hole
        faces.append((n + j, n + i, stride + n + i, stride + n + j))
        # -Z face
        faces.append((j, i, n + i, n + j))
        # +Z face
        faces.append((stride + i, stride + j, stride + n + j, stride + n + i))
    return make(name, verts, faces, mat, "tape", "core", "", smooth=(teeth == 0), weighted=True)

# Supply spool: white coiled tape ribbon + dark hub + turned steel axles & guide pin
make_gear_spool("Tape supply coil", 52.0, 0.8, 12.6, 5.2, 3.05, teeth=0, mat=tape_ribbon_mat)
make_gear_spool("Tape supply hub", 52.0, 0.8, 5.4, 2.1, 3.65, teeth=10, mat=spool_mat)
make_gear_spool("Tape supply axle", 52.0, 0.8, 2.08, 0.75, 4.25, teeth=0, mat=metal_mat)
# Take-up gear wheel + steel axle + front tension roller pin
make_gear_spool("Tape takeup gear", 76.5, -1.2, 7.6, 2.4, 3.35, teeth=14, mat=spool_mat)
make_gear_spool("Tape takeup axle", 76.5, -1.2, 2.36, 0.82, 4.05, teeth=0, mat=metal_mat)
make_gear_spool("Tape guide pin", 24.5, -0.4, 1.85, 0.62, 3.50, teeth=0, mat=metal_mat)

# Ergonomic teardrop outer shell (translucent clearcoat polycarbonate)
def tape_shell_profile(x):
    # x from 16.5 to 97.5mm; teardrop contour in Y, sleek rounded thickness in Z
    u = (x - 16.5) / 81.0
    if u < .45:
        t = u / .45
        hy = 7.0 + 10.6 * math.sin(t * math.pi / 2)
        hz = 4.9 + 2.0 * math.sin(t * math.pi / 2)
        cy = .5 * t
    else:
        t = (u - .45) / .55
        hy = 17.6 * math.cos(t * math.pi / 2 * .92) ** .78
        hz = 6.9 * math.cos(t * math.pi / 2 * .85) ** .52
        cy = .5 - 1.6 * t
    hy = max(2.0, hy)
    hz = max(1.8, hz)
    r = min(hy * .62, hz * .82)
    pts = rounded_rect_pts(hy, hz, r, n_per_corner=6)
    return [(py + cy, pz) for py, pz in pts]

shell_xs = [16.5, 19.0, 24.0, 32.0, 42.0, 52.0, 62.0, 72.0, 81.0, 88.5, 93.5, 96.2, 97.4]
loft_sections("Tape outer shell", [(x, tape_shell_profile(x)) for x in shell_xs], tape_shell_mat, "tape", "body", "")

# Accent side trim ring hugging the shell waist
loft_sections("Tape trim accent", [
    (48.0, [(py * 1.015, pz * 1.015) for py, pz in tape_shell_profile(48.0)]),
    (52.0, [(py * 1.022, pz * 1.022) for py, pz in tape_shell_profile(52.0)]),
    (56.0, [(py * 1.015, pz * 1.015) for py, pz in tape_shell_profile(56.0)]),
], trim_mat, "tape", "ring", "")


# =============================================================================
# UV GENERATION & CLEANUP (Zero n-gons, MikkTSpace tangents)
# =============================================================================
body_ranges = {
    "calligraphy": (46.5, 96.0),
    "fineliner": (47.0, 80.0),
    "signpen": (49.0, 80.0),
    "highlighter": (44.0, 74.0),
    "tape": (20.0, 72.0),
}

for obj in parts:
    bpy.context.view_layer.objects.active = obj
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    degen = [f for f in bm.faces if f.calc_area() < 1e-12]
    if degen:
        bmesh.ops.dissolve_faces(bm, faces=degen)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    mesh_d = obj.data
    for existing in list(mesh_d.uv_layers):
        mesh_d.uv_layers.remove(existing)
    uv = mesh_d.uv_layers.new(name="Surface")
    cols_u = math.ceil(math.sqrt(max(1, len(mesh_d.polygons))))
    tool = obj["tool"]
    group = obj["module"]
    x0, span_x = body_ranges.get(tool, (45.0, 80.0))
    for face in mesh_d.polygons:
        coords = [mesh_d.vertices[mesh_d.loops[i].vertex_index].co / MM for i in face.loop_indices]
        axis = max(range(3), key=lambda k: abs(face.normal[k]))
        a_ax, b_ax = [k for k in range(3) if k != axis]
        lo = min(p[a_ax] for p in coords)
        hi = min(p[b_ax] for p in coords)
        fsize = max(max(p[a_ax] for p in coords) - lo, max(p[b_ax] for p in coords) - hi, 1e-5)
        center = face.center / MM
        exterior = (
            (group == "body" and tool != "tape" and face.normal.y * center.y + face.normal.z * center.z > .8 and abs(face.normal.x) < .82)
            or bool(obj.get("brushHair"))
        )
        angles = [(math.atan2(p.z, p.y) / (2 * math.pi)) % 1 for p in coords]
        wraps = max(angles) - min(angles) > .5
        for i, p, angle in zip(face.loop_indices, coords, angles):
            if obj.get("brushHair"):
                uv.data[i].uv = (max(0.0, min(1.0, p.x / 26.8)), angle + (1 if wraps and angle < .5 else 0))
            elif exterior:
                uv.data[i].uv = ((p.x - x0) / span_x, angle + (1 if wraps and angle < .5 else 0))
            else:
                u = (face.index % cols_u + .06 + .88 * (p[a_ax] - lo) / fsize) / cols_u
                v = (face.index // cols_u + .06 + .88 * (p[b_ax] - hi) / fsize) / cols_u
                uv.data[i].uv = (u, (1.02 + v * .06) if group == "body" else v)

asset_objects = tuple(parts)
bpy.ops.object.select_all(action="DESELECT")
for obj in asset_objects:
    obj.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=str(out / "atelier.glb"),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_tangents=True,
    export_extras=True,
)
if low or mode == "ultra":
    sys.exit(0)


# =============================================================================
# CYCLES STUDIO & 2x HD LAYER BAKING
# =============================================================================
camera = bpy.data.objects.new("Product camera", bpy.data.cameras.new("Product optic"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
camera.data.clip_start = .0001


def light(name, pos, target, power, sx, sy, color=(1.0, 1.0, 1.0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.color = color
    data.shape = "RECTANGLE"
    data.size = sx * MM
    data.size_y = sy * MM
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = Vector(pos) * MM
    obj.rotation_euler = (Vector(target) * MM - obj.location).to_track_quat("-Z", "Y").to_euler()


light("Overhead softbox", (68, -68, 102), (70, 0, 0), .74, 196, 46, (1.0, .98, .94))
light("Long edge rim", (105, 58, 46), (70, 0, 0), .68, 165, 16, (.92, .96, 1.0))
light("Tip accent", (-48, -32, 44), (14, 0, 0), .34, 52, 42, (1.0, .99, .95))
light("Under bounce", (55, -30, -78), (60, 0, 0), .20, 128, 58, (.95, .97, 1.0))

scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (.25, .28, .31, 1)
bg.inputs["Strength"].default_value = .24
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -.30
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 8
scene.render.film_transparent = True
scene.render.image_settings.color_mode = "RGBA"


def shot(name, target, direction, width, height, span, axial=False):
    forward = Vector(direction).normalized()
    camera.location = (Vector(target) + forward * 245) * MM
    camera.data.ortho_scale = span * MM
    if axial:
        right = (Vector((1, 0, 0)) - forward * forward.x).normalized()
        camera.rotation_euler = Matrix((right, forward.cross(right), forward)).transposed().to_euler()
        camera.data.ortho_scale *= right.x
    else:
        camera.rotation_euler = (-forward).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)


def isolate(tool, module_opts):
    for obj in asset_objects:
        if obj["tool"] != tool:
            obj.hide_render = True
            continue
        group = obj["module"]
        if group not in module_opts:
            obj.hide_render = True
            continue
        wanted = module_opts[group]
        zone = obj.get("hairZone", "")
        if isinstance(wanted, tuple):
            opt_w, zone_w = wanted
            obj.hide_render = (bool(opt_w) and obj["option"] != opt_w) or (bool(zone_w) and zone != zone_w)
        else:
            obj.hide_render = bool(wanted) and obj["option"] != wanted


# Hero showcase renders + editable .blend save
body_node = body_mat.node_tree.nodes.get("Principled BSDF")
bamboo_node = bamboo_mat.node_tree.nodes.get("Principled BSDF")
lacquer_node = lacquer_mat.node_tree.nodes.get("Principled BSDF")
hair_tip_node = hair_tip_mat.node_tree.nodes.get("Principled BSDF")
hair_base_node = hair_base_mat.node_tree.nodes.get("Principled BSDF")
felt_node = ink_felt_mat.node_tree.nodes.get("Principled BSDF")
tape_shell_node = tape_shell_mat.node_tree.nodes.get("Principled BSDF")

# Bake jobs: (tool, layer_key, isolate_map, center_x, span)
# When mode == "calligraphy", re-render ONLY calligraphy showcase + calligraphy hair/ferrule layers cleanly.
only_calligraphy = mode == "calligraphy"

# Showcase calligraphy brush (original)
bamboo_node.inputs["Base Color"].default_value = (.34, .20, .11, 1)
isolate("calligraphy", {"nib": "round", "grip": "original", "ring": "", "body": "original", "cap": "original"})
shot("showcase-calligraphy", (76, 0, 0), (30, -112, 152), 1440, 520, 166)
shot("showcase-calligraphy-tip", (14, 0, 0), (-20, -110, 152), 1200, 700, 38)

# Save editable blend with calligraphy visible
for obj in asset_objects:
    obj.hide_set(obj.hide_render)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "atelier.blend"))

if not only_calligraphy:
    tape_shell_node.inputs["Base Color"].default_value = (.28, .44, .54, 1)
    tape_shell_node.inputs["Alpha"].default_value = .32
    isolate("tape", {"nib": "", "grip": "", "core": "", "body": "", "ring": ""})
    shot("showcase-tape", (49, 0, 0), (26, -98, 158), 1200, 560, 118)

# Reset neutral grey for tintable 2x HD daily layers
bamboo_node.inputs["Base Color"].default_value = (.50, .50, .50, 1)
body_node.inputs["Base Color"].default_value = (.50, .50, .50, 1)
lacquer_node.inputs["Base Color"].default_value = (.50, .50, .50, 1)
felt_node.inputs["Base Color"].default_value = (.50, .50, .50, 1)
tape_shell_node.inputs["Base Color"].default_value = (.52, .52, .52, 1)
tape_shell_node.inputs["Alpha"].default_value = .46

scene.cycles.samples = 32

calligraphy_jobs = [
    ("calligraphy", "calligraphy-nib-point", {"nib": "point"}, 74, 160),
    ("calligraphy", "calligraphy-nib-round", {"nib": "round"}, 74, 160),
    ("calligraphy", "calligraphy-nib-fan", {"nib": "fan"}, 74, 160),
    ("calligraphy", "calligraphy-grip-original", {"grip": "original"}, 74, 160),
    ("calligraphy", "calligraphy-grip-bamboo", {"grip": "bamboo"}, 74, 160),
    ("calligraphy", "calligraphy-grip-slenderBrush", {"grip": "slenderBrush"}, 74, 160),
    ("calligraphy", "calligraphy-ring", {"ring": ""}, 74, 160),
    ("calligraphy", "calligraphy-body-original", {"body": "original"}, 74, 160),
    ("calligraphy", "calligraphy-body-bamboo", {"body": "bamboo"}, 74, 160),
    ("calligraphy", "calligraphy-body-slenderBrush", {"body": "slenderBrush"}, 74, 160),
    ("calligraphy", "calligraphy-cap-original", {"cap": "original"}, 74, 160),
    ("calligraphy", "calligraphy-cap-bamboo", {"cap": "bamboo"}, 74, 160),
]

other_jobs = [
    ("fineliner", "fineliner-nib", {"nib": ""}, 74, 160),
    ("fineliner", "fineliner-grip", {"grip": ""}, 74, 160),
    ("fineliner", "fineliner-ring", {"ring": ""}, 74, 160),
    ("fineliner", "fineliner-body", {"body": "round"}, 74, 160),
    ("fineliner", "fineliner-cap", {"cap": ""}, 74, 160),
    ("fineliner", "fineliner-clip", {"clip": ""}, 74, 160),
    ("signpen", "signpen-nib", {"nib": ""}, 74, 160),
    ("signpen", "signpen-grip", {"grip": ""}, 74, 160),
    ("signpen", "signpen-ring", {"ring": ""}, 74, 160),
    ("signpen", "signpen-body", {"body": "round"}, 74, 160),
    ("signpen", "signpen-cap", {"cap": ""}, 74, 160),
    ("signpen", "signpen-clip", {"clip": ""}, 74, 160),
    ("highlighter", "highlighter-nib", {"nib": ""}, 74, 160),
    ("highlighter", "highlighter-grip", {"grip": ""}, 74, 160),
    ("highlighter", "highlighter-ring", {"ring": ""}, 74, 160),
    ("highlighter", "highlighter-body", {"body": ""}, 74, 160),
    ("highlighter", "highlighter-cap", {"cap": ""}, 74, 160),
    ("tape", "tape-nib", {"nib": ""}, 74, 160),
    ("tape", "tape-grip", {"grip": ""}, 74, 160),
    ("tape", "tape-core", {"core": ""}, 74, 160),
    ("tape", "tape-body", {"body": ""}, 74, 160),
    ("tape", "tape-ring", {"ring": ""}, 74, 160),
]

for tool, key_name, iso_map, cx, span in (calligraphy_jobs if only_calligraphy else calligraphy_jobs + other_jobs):
    isolate(tool, iso_map)
    for view_name, direction in [("portrait", (0, -55, 141)), ("held", (.69, -.34, .639))]:
        shot(f"{view_name}-{key_name}", (cx, 0, 0), direction, 1600, 440, span, True)
