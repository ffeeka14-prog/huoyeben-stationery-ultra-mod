"""Create configurable retractable instruments and the two daily projections."""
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


body = material("Enamel", (.46, .46, .46), .12, .26, coat=.45, coat_rough=.08)
grip = material("Rubber", (.16, .17, .18), .04, .50)
metal = material("Steel", (.72, .75, .78), .93, .16, coat=.26, coat_rough=.06)
ink = material("InkCore", (.36, .36, .36), .02, .28)
poly_sheath = material("PolySheath", (.72, .80, .84), .01, .10, coat=.85, coat_rough=.05, alpha=.16)
follower_gel = material("FollowerGel", (.82, .68, .32), .01, .16, coat=.60, coat_rough=.08, alpha=.68)
dark = material("Graphite", (.055, .058, .062), .28, .40)
carbide = material("Carbide", (.62, .67, .71), .96, .08, coat=.38, coat_rough=.04)
band = material("Trim", (.68, .64, .53), .90, .16, coat=.30, coat_rough=.06)


def add_weighted_normal(obj):
    normal = obj.modifiers.new("Planar normals", "WEIGHTED_NORMAL")
    normal.keep_sharp = True
    normal.weight = 50


def bevel(obj, width, segments=2, angle=.44):
    mod = obj.modifiers.new("Tool edge radius", "BEVEL")
    mod.width = width * MM
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = angle
    mod.use_clamp_overlap = True
    add_weighted_normal(obj)


def make(name, vertices, faces, mat, group, option="", smooth_faces=None, weighted=False):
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
    for idx, face in enumerate(mesh.polygons):
        face.use_smooth = True if smooth_faces is None else smooth_faces(idx, face)
    if weighted:
        add_weighted_normal(obj)
    obj["module"] = group
    obj["option"] = option
    parts.append(obj)
    return obj


def lathe(name, rings, mat, group, option="", sides=56, hollow=False, facet=False, weighted=True):
    vertices = []
    # For hexagonal barrel, subdivide each hex face with micro-chamfered corners (6 * 8 = 48 verts)
    # so hex edges catch crisp metallic/lacquer highlights instead of pillow-shading.
    if facet:
        corners = 6
        sub = 8
        sides = corners * sub
    for x, r in rings:
        for i in range(sides):
            if facet:
                sector = i // 8
                local = (i % 8) / 8.0
                # Smoothly clamp transitions near corners (0 and 1) while keeping flat middle planes
                t = .06 + .88 * local if 0 < (i % 8) < 7 else (0.0 if (i % 8) == 0 else .975)
                a0 = 2 * math.pi * sector / 6 + math.pi / 6
                a1 = 2 * math.pi * (sector + 1) / 6 + math.pi / 6
                p0 = (math.cos(a0), math.sin(a0))
                p1 = (math.cos(a1), math.sin(a1))
                # Slight corner rounding radius
                py = r * ((1 - t) * p0[0] + t * p1[0])
                pz = r * ((1 - t) * p0[1] + t * p1[1])
                if (i % 8) in (0, 7):
                    scale_corner = .986
                    py *= scale_corner
                    pz *= scale_corner
                vertices.append((x, py, pz))
            else:
                a = 2 * math.pi * i / sides
                vertices.append((x, r * math.cos(a), r * math.sin(a)))
    faces = []
    for i in range(len(rings) if hollow else len(rings) - 1):
        j = (i + 1) % len(rings)
        for v in range(sides):
            w = (v + 1) % sides
            faces.append((i * sides + v, i * sides + w, j * sides + w, j * sides + v))
    if not hollow:
        faces.extend([tuple(reversed(range(sides))), tuple(range(len(vertices) - sides, len(vertices)))])
    return make(name, vertices, faces, mat, group, option, weighted=weighted)


# --- Outer barrels with micro-chamfered lips ---
shell = [
    (47.0, 4.58), (47.08, 4.86), (47.35, 5.08), (48.25, 5.30), (60.0, 5.34), (104.0, 5.05),
    (120.0, 4.84), (125.4, 4.62), (125.92, 4.44), (126.0, 4.32), (126.0, 3.56),
    (125.85, 3.42), (125.4, 3.39), (112.0, 4.09), (66.0, 4.43), (47.12, 4.24), (47.0, 4.42)
]
lathe("Rounded shell", shell, body, "body", "round", sides=56, hollow=True)
lathe("Faceted shell", shell, body, "body", "facet", hollow=True, facet=True)

# Side-window click shell ("click" bodyModel in UI): capsule port at x=97.2..113.2 exposes follower gel & cam.
win_shell = lathe("Windowed shell", shell, body, "body", "window", sides=56, hollow=True, weighted=False)
slot_segs = 18 if low else 30
slot_pts = []
for sx, sa in ((113.2, -math.pi / 2), (97.2, math.pi / 2)):
    for si in range(slot_segs + 1):
        ang = sa + math.pi * si / slot_segs
        slot_pts.append((sx + 1.38 * math.cos(ang), .52 + 1.38 * math.sin(ang)))
sn = len(slot_pts)
jig_v = [(sx, sy, sz) for sy in (-8.0, 8.0) for sx, sz in slot_pts]
jig_f = [tuple(reversed(range(sn))), tuple(range(sn, 2 * sn))] + [(i, (i + 1) % sn, (i + 1) % sn + sn, i + sn) for i in range(sn)]
jig_obj = make("Window cutter", jig_v, jig_f, dark, "jig")
cut_mod = win_shell.modifiers.new("Side window", "BOOLEAN")
cut_mod.operation = "DIFFERENCE"
cut_mod.solver = "EXACT"
cut_mod.object = jig_obj
bpy.context.view_layer.objects.active = win_shell
bpy.ops.object.modifier_apply(modifier=cut_mod.name)
parts.remove(jig_obj)
bpy.data.objects.remove(jig_obj, do_unlink=True)
bevel(win_shell, .028, 1 if low else 2, angle=.42)

# --- Multi-layer realistic refill assembly (ink column + clear PP sheath + follower gel + rear plug) ---
lathe("Ink tube", [
    (16.8, .92), (19.5, 1.38), (22.0, 1.46), (98.4, 1.46), (98.6, 1.25)
], ink, "core", sides=36)
lathe("Refill sheath", [
    (15.0, 1.08), (16.5, 1.38), (20.2, 1.78), (23.5, 1.93), (108.2, 1.93),
    (108.2, 1.54), (23.5, 1.54), (20.2, 1.42), (16.5, 1.16), (15.0, .98)
], poly_sheath, "hardware", sides=36, hollow=True)
lathe("Follower plug", [
    (98.45, 1.26), (98.7, 1.50), (103.6, 1.50), (103.9, 1.28)
], follower_gel, "hardware", sides=32)
lathe("Spring retaining shoulder", [
    (16.40, 1.36), (16.55, 2.22), (16.72, 2.36), (17.08, 2.39), (17.34, 2.31), (17.46, 1.45)
], metal, "hardware", sides=40)
lathe("Reservoir plug", [
    (108.0, 1.56), (108.15, 1.92), (108.4, 1.99), (115.0, 1.99), (115.25, 1.82), (115.35, 1.66)
], dark, "hardware", sides=36)

# --- Grips: Smooth elastomer, Ribbed elastomer, and Crisp Flat-Faceted Diamond Metal Knurling ---
lathe("Grip shell", [
    (12.0, 2.76), (12.08, 2.86), (12.9, 3.20), (17.0, 3.66), (21.0, 4.15),
    (26.0, 4.54), (37.0, 4.91), (45.3, 5.03), (46.3, 5.00), (47.35, 4.70)
], grip, "grip", "smooth", sides=56)

rib_profile = [(12.0, 2.76), (12.08, 2.86), (12.9, 3.20), (17.0, 3.66), (21.0, 4.15), (24.9, 4.51)]
for i in range(9):
    # Moulded elastomer rib: flat groove floor, draft-angled flanks and a softly crowned land.
    x = 25.35 + i * 2.28
    r = 4.54 + (x - 25.0) * .021
    rib_profile.extend([
        (x, r - .05), (x + .26, r + .11), (x + .52, r + .21),
        (x + 1.30, r + .21), (x + 1.56, r + .11), (x + 1.82, r - .05)
    ])
rib_profile.extend([(45.9, 5.03), (46.35, 4.98), (47.4, 4.70)])
lathe("Ribbed grip", rib_profile, grip, "grip", "ribbed", sides=48)

# True 45-degree diagonal criss-cross diamond pyramid knurling (seamless manifold triangle lattice).
knurl_k = 24
knurl_m = 15
x0_k, x1_k = 22.55, 45.25
dx_k = (x1_k - x0_k) / knurl_m

def knurl_r(x):
    return 4.58 + (x - x0_k) * .0095

k_verts = []
k_faces = []

def add_ring(x, r, n_pts, phase=0.0):
    start_idx = len(k_verts)
    for j in range(n_pts):
        a = 2 * math.pi * (j + phase) / n_pts
        k_verts.append((x, r * math.cos(a), r * math.sin(a)))
    return start_idx

# Smooth front nose section (rings with knurl_k * 2 = 48 verts, transitioning cleanly into knurl_k valleys + peaks)
n_smooth = knurl_k * 2
front_rings = []
for x, r in [(12.0, 2.77), (12.08, 2.88), (13.0, 3.28), (18.0, 4.08), (21.3, 4.47), (22.15, 4.56), (22.40, 4.49), (x0_k, knurl_r(x0_k))]:
    front_rings.append(add_ring(x, r, n_smooth))
for r_i in range(len(front_rings) - 1):
    ra, rb = front_rings[r_i], front_rings[r_i + 1]
    for j in range(n_smooth):
        jn = (j + 1) % n_smooth
        k_faces.append((ra + j, ra + jn, rb + jn, rb + j))
front_cap_face_idx = len(k_faces)
k_faces.append(tuple(reversed(range(front_rings[0], front_rings[0] + n_smooth))))

# Note: on front_rings[-1] (at x0_k, 2*K verts):
# Even indices 2*j are valley corners V_int[0][j]; odd indices 2*j+1 are boundary half-diamond peaks B[0][j]!
v_int = [[front_rings[-1] + 2 * j for j in range(knurl_k)]]
b_peak = [[front_rings[-1] + 2 * j + 1 for j in range(knurl_k)]]
v_half = []
a_peak = []

for m in range(knurl_m):
    xm_half = x0_k + (m + .5) * dx_k
    xm_next = x0_k + (m + 1.0) * dx_k
    fade_a = .65 if m in (0, knurl_m - 1) else 1.0
    v_half.append([add_ring(xm_half, knurl_r(xm_half) - .02, 1, phase=0) if False else 0 for _ in range(0)])
    vh_row = add_ring(xm_half, knurl_r(xm_half) - .022, knurl_k, phase=.5)
    ap_row = add_ring(xm_half, knurl_r(xm_half) + .135 * fade_a, knurl_k, phase=0.0)
    v_half[-1] = [vh_row + j for j in range(knurl_k)]
    a_peak.append([ap_row + j for j in range(knurl_k)])

    if m < knurl_m - 1:
        vi_row = add_ring(xm_next, knurl_r(xm_next) - .022, knurl_k, phase=0.0)
        bp_row = add_ring(xm_next, knurl_r(xm_next) + .135, knurl_k, phase=.5)
        v_int.append([vi_row + j for j in range(knurl_k)])
        b_peak.append([bp_row + j for j in range(knurl_k)])

# Rear boundary ring at x1_k (2*K verts: even = V_int[M], odd = B[M] flush on cylinder)
rear_start = add_ring(x1_k, knurl_r(x1_k), n_smooth)
v_int.append([rear_start + 2 * j for j in range(knurl_k)])
b_peak.append([rear_start + 2 * j + 1 for j in range(knurl_k)])

knurl_face_start = len(k_faces)
for m in range(knurl_m):
    for j in range(knurl_k):
        jp = (j + 1) % knurl_k
        jm = (j - 1) % knurl_k
        # Full 45-degree diamond centred at A[m][j]
        ap = a_peak[m][j]
        vb = v_int[m][j]
        vf = v_int[m + 1][j]
        vr = v_half[m][j]
        vl = v_half[m][jm]
        k_faces.extend([
            (ap, vb, vr),
            (ap, vr, vf),
            (ap, vf, vl),
            (ap, vl, vb),
        ])
        # Staggered 45-degree diamond centred at B[m][j] (for m == 0, front half along x0_k)
        bp_f = b_peak[m][j]
        if m == 0:
            k_faces.extend([
                (bp_f, v_int[0][j], v_half[0][j]),
                (bp_f, v_half[0][j], v_int[0][jp]),
            ])
        else:
            k_faces.extend([
                (bp_f, v_half[m - 1][j], v_int[m][j]),
                (bp_f, v_int[m][j], v_half[m][j]),
                (bp_f, v_half[m][j], v_int[m][jp]),
                (bp_f, v_int[m][jp], v_half[m - 1][j]),
            ])

# Close rear boundary half-diamonds along m == knurl_m
for j in range(knurl_k):
    jp = (j + 1) % knurl_k
    bp_r = b_peak[knurl_m][j]
    k_faces.extend([
        (bp_r, v_half[knurl_m - 1][j], v_int[knurl_m][j]),
        (bp_r, v_int[knurl_m][jp], v_half[knurl_m - 1][j]),
    ])
knurl_face_end = len(k_faces)

# Smooth rear collar rings (2*K = 48 verts)
rear_rings = [rear_start]
for x, r in [(45.45, 4.74), (45.70, 4.89), (46.4, 4.90), (47.4, 4.70)]:
    rear_rings.append(add_ring(x, r, n_smooth))
for r_i in range(len(rear_rings) - 1):
    ra, rb = rear_rings[r_i], rear_rings[r_i + 1]
    for j in range(n_smooth):
        jn = (j + 1) % n_smooth
        k_faces.append((ra + j, ra + jn, rb + jn, rb + j))
k_faces.append(tuple(range(rear_rings[-1], rear_rings[-1] + n_smooth)))

make(
    "Diamond metal grip",
    k_verts,
    k_faces,
    metal,
    "grip",
    "knurl",
    smooth_faces=lambda idx, _f: not (knurl_face_start <= idx < knurl_face_end),
    weighted=False,
)

# --- Trim ferrule, tail seat, plungers, click cam, coil spring, and rolled pocket clip ---
lathe("Locking ferrule", [
    (46.32, 4.90), (46.46, 5.10), (46.72, 5.19), (48.12, 5.25), (48.32, 5.18), (48.46, 5.02)
], band, "ring", sides=56)
lathe("Tail seat", [
    (124.5, 3.52), (125.95, 4.38), (126.20, 4.49), (127.15, 4.52),
    (127.6, 4.38), (128.35, 3.96), (128.62, 3.60), (128.72, 3.46)
], metal, "cap", sides=56)
lathe("Rounded plunger", [
    (128.55, 3.04), (133.9, 3.04), (135.2, 2.98), (136.05, 2.74),
    (136.58, 2.28), (136.82, 1.58), (136.92, .72), (136.95, .18)
], grip, "crown", "round", sides=48)
lathe("Flat plunger", [
    (128.55, 3.04), (135.05, 3.04), (135.38, 2.99), (135.52, 2.86), (135.55, 2.60)
], grip, "crown", "flat", sides=48)
lathe("Cam", [
    (115.2, 1.95), (117.8, 2.12), (119.8, 2.86), (123.2, 2.87), (126.3, 2.68), (130.0, 2.68)
], dark, "hardware", sides=36)

coil = []
steps_c = 156
for i in range(steps_c + 1):
    a = 2 * math.pi * 6.5 * i / steps_c
    for j in range(8):
        b = 2 * math.pi * j / 8
        r = 2.33 + .19 * math.cos(b)
        coil.append((17.0 + .72 * a / (2 * math.pi) + .19 * math.sin(b), r * math.cos(a), r * math.sin(a)))
make(
    "Feed spring",
    coil,
    [(i * 8 + j, i * 8 + (j + 1) % 8, (i + 1) * 8 + (j + 1) % 8, (i + 1) * 8 + j) for i in range(steps_c) for j in range(8)]
    + [tuple(range(8)), tuple(range(steps_c * 8, steps_c * 8 + 8))],
    metal,
    "hardware",
)

# Sculpted rolled-edge pocket clip with a pressed ball foot resting on the barrel and crowned spine.
def ball_end(x0, radius, shell_r, thick, arch, samples, lift=-.03):
    rows = []
    for k in range(samples):
        theta = math.radians(16 + (98 - 16) * k / (samples - 1))
        fill = math.sin(theta)
        t = thick * (.42 + .58 * fill)
        rows.append((x0 + radius * (1 - math.cos(theta)), radius * fill, shell_r + lift + t, arch * (.45 + .55 * fill), t))
    return rows


clip_stations = ball_end(93.7, .90, 5.11, .32, .27, 5 if low else 8) + [
    (95.95, .76, 5.46, .24, .25),
    (97.2, .98, 5.70, .26, .22),
    (98.6, 1.20, 5.95, .27, .22),
    (103.0, 1.30, 6.14, .27, .21),
    (110.0, 1.40, 6.17, .27, .21),
    (116.5, 1.50, 6.10, .27, .21),
    (121.2, 1.60, 5.98, .26, .21),
    (124.3, 1.58, 5.60, .25, .20),
    (125.80, 1.48, 5.02, .22, .20),
    (126.38, 1.38, 4.54, .19, .22),
    (126.64, 1.26, 4.14, .15, .22),
]
clip_verts = []
cols = 10
for x, w, z, arch, thick in clip_stations:
    for py, pz in [
        (-w, z - thick), (-w * .98, z - thick * .25), (-w * .84, z + arch * .58),
        (-w * .44, z + arch * .92), (0.0, z + arch), (w * .44, z + arch * .92),
        (w * .84, z + arch * .58), (w * .98, z - thick * .25), (w, z - thick), (0.0, z - thick * .78)
    ]:
        clip_verts.append((x, py, pz))
rows_c = len(clip_stations)
clip_faces = [(r * cols + i, r * cols + (i + 1) % cols, (r + 1) * cols + (i + 1) % cols, (r + 1) * cols + i)
              for r in range(rows_c - 1) for i in range(cols)]
clip_faces.extend([(0, 9, 8, 7), (0, 7, 5, 3), (0, 3, 2, 1), (3, 5, 4), (5, 7, 6)])
bc = (rows_c - 1) * cols
clip_faces.extend([(bc + 7, bc + 8, bc + 9, bc + 0), (bc + 3, bc + 5, bc + 7, bc + 0), (bc + 1, bc + 2, bc + 3, bc + 0), (bc + 3, bc + 4, bc + 5), (bc + 5, bc + 6, bc + 7)])
clip_obj = make("Pocket clip", clip_verts, clip_faces, metal, "clip")
bevel(clip_obj, .065, 1 if low else 3, angle=.48)

# --- 5 precision machined nose cones + crimped ball sockets / lead sleeve ---
tips = {
    "bullet": [
        (.22, .22), (.28, .27), (.55, .44), (1.8, .72), (4.0, 1.17),
        (8.8, 2.18), (11.72, 2.72), (11.88, 2.75), (11.98, 2.78), (12.45, 2.78)
    ],
    "needle": [
        (.21, .14), (.27, .20), (.45, .30), (4.68, .30), (4.78, .35), (4.88, .45),
        (5.22, .48), (5.36, .54), (5.50, .66), (6.1, .90), (10.5, 2.54), (11.82, 2.74), (11.96, 2.77), (12.45, 2.78)
    ],
    "cone": [
        (.25, .28), (.33, .35), (.80, .52), (3.0, .96), (8.0, 2.13),
        (11.78, 2.74), (11.92, 2.76), (12.02, 2.78), (12.45, 2.78)
    ],
    "ball": [
        (.23, .26), (.31, .31), (.80, .43), (1.55, .58), (4.0, .94),
        (7.0, 1.55), (11.78, 2.74), (11.92, 2.77), (12.02, 2.79), (12.45, 2.79)
    ],
    "lead": [
        (.66, .31), (.74, .37), (3.96, .37), (4.06, .43), (4.18, .53), (4.62, .54),
        (4.78, .62), (4.96, .76), (7.4, 1.25), (11.78, 2.74), (11.92, 2.77), (12.02, 2.79), (12.45, 2.79)
    ],
}
for name, rings in tips.items():
    lathe(name.title() + " nose", rings, metal, "nib", name, sides=48)
    if name == "lead":
        lathe("Graphite lead", [(0.0, .18), (.05, .23), (.92, .23)], dark, "nib", name, sides=32)
    else:
        size = {"needle": .175, "bullet": .26, "cone": .32, "ball": .33}[name]
        lathe(
            name.title() + " tip bead",
            [(0.0, .035), (.04, size * .52), (.11, size * .80), (.23, size), (.35, size * .86), (.45, size * .62)],
            carbide,
            "nib",
            name,
            sides=36,
        )

# Apply modifiers, clean n-gons for MikkTSpace tangents, and generate clean UVs with zero degenerate faces.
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
    group = obj["module"]
    for face in mesh_d.polygons:
        coords = [mesh_d.vertices[mesh_d.loops[i].vertex_index].co / MM for i in face.loop_indices]
        axis = max(range(3), key=lambda k: abs(face.normal[k]))
        a, b = [k for k in range(3) if k != axis]
        lo = min(p[a] for p in coords)
        hi = min(p[b] for p in coords)
        size = max(max(p[a] for p in coords) - lo, max(p[b] for p in coords) - hi, 1e-5)
        center = face.center / MM
        exterior = group == "body" and face.normal.y * center.y + face.normal.z * center.z > 1 and abs(face.normal.x) < .82
        angles = [(math.atan2(p.z, p.y) / (2 * math.pi)) % 1 for p in coords]
        wraps = max(angles) - min(angles) > .5
        for i, p, angle in zip(face.loop_indices, coords, angles):
            if exterior:
                uv.data[i].uv = ((p.x - 47) / 79, angle + (1 if wraps and angle < .5 else 0))
            else:
                u = (face.index % cols_u + .06 + .88 * (p[a] - lo) / size) / cols_u
                v = (face.index // cols_u + .06 + .88 * (p[b] - hi) / size) / cols_u
                uv.data[i].uv = (u, (1.02 + v * .06) if group == "body" else v)

asset_objects = tuple(parts)
bpy.ops.object.select_all(action="DESELECT")
for obj in asset_objects:
    obj.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=str(out / "retractable.glb"),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_tangents=True,
    export_extras=True,
)
if low or mode == "ultra":
    sys.exit(0)


def make_camera():
    camera = bpy.data.objects.new("Product camera", bpy.data.cameras.new("Product optic"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.clip_start = .0001
    return camera


camera = make_camera()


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


light("Overhead softbox", (66, -65, 98), (68, 0, 0), .68, 188, 44, (1.0, .98, .95))
light("Long edge", (102, 56, 42), (68, 0, 0), .66, 156, 14, (.92, .96, 1.0))
light("Tip card", (-46, -34, 42), (14, 0, 0), .30, 48, 40, (1.0, .99, .96))
light("Under bounce", (52, -28, -75), (56, 0, 0), .18, 120, 56, (.94, .97, 1.0))

scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (.24, .27, .30, 1)
bg.inputs["Strength"].default_value = .22
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -.35
scene.render.engine = "CYCLES"
scene.cycles.samples = 56
scene.cycles.use_denoising = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 8
scene.render.film_transparent = True
scene.render.image_settings.color_mode = "RGBA"


def shot(name, target, direction, width, height, span, axial=False):
    forward = Vector(direction).normalized()
    camera.location = (Vector(target) + forward * 235) * MM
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


def isolate(choices):
    for obj in asset_objects:
        group = obj["module"]
        obj.hide_render = group not in choices or bool(choices[group]) and obj["option"] != choices[group]


base = {"body": "round", "core": "", "hardware": "", "ring": "", "cap": "", "crown": "round", "clip": ""}
body_node = body.node_tree.nodes.get("Principled BSDF")
grip_node = grip.node_tree.nodes.get("Principled BSDF")
ink_node = ink.node_tree.nodes.get("Principled BSDF")

for kind, tip, sleeve, barrel_shape, tone, ink_tone in [
    ("gel", "needle", "ribbed", "round", (.34, .56, .64), (.012, .035, .085)),
    ("ballpoint", "ball", "smooth", "round", (.15, .19, .26), (.04, .06, .14)),
    ("pencil", "lead", "knurl", "facet", (.24, .16, .09), (.06, .06, .06)),
]:
    choices = {**base, "body": barrel_shape, "nib": tip, "grip": sleeve}
    isolate(choices)
    body_node.inputs["Base Color"].default_value = (*tone, 1)
    ink_node.inputs["Base Color"].default_value = (*ink_tone, 1)
    grip_node.inputs["Base Color"].default_value = (.035, .044, .050, 1)
    if kind == "gel":
        # Clean blended polycarbonate demonstrator shell with crisp clearcoat instead of noisy dithered alpha.
        body.surface_render_method = "BLENDED"
        body_node.inputs["Alpha"].default_value = .22
        body_node.inputs["Roughness"].default_value = .045
        set_input(body_node, ("Coat Weight", "Clearcoat"), 1.0)
        set_input(body_node, ("Coat Roughness", "Clearcoat Roughness"), .025)
    else:
        body_node.inputs["Alpha"].default_value = 1.0
        body_node.inputs["Roughness"].default_value = .22 if kind == "ballpoint" else .25
        set_input(body_node, ("Coat Weight", "Clearcoat"), .85 if kind == "ballpoint" else .35)
        set_input(body_node, ("Coat Roughness", "Clearcoat Roughness"), .05 if kind == "ballpoint" else .16)
    shot(kind, (68, 0, 0), (32, -114, 151), 1440, 520, 156)
    if kind == "gel":
        shot("needle-detail", (12, 0, 0), (-25, -115, 151), 1200, 700, 32)
    for obj in asset_objects:
        obj.hide_set(obj.hide_render)
    if kind == "gel":
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "retractable.blend"))

# Reset neutral tinting grey for 2x resolution (12 px/mm = 1776 x 312) daily projection bakes.
body_node.inputs["Alpha"].default_value = 1.0
body_node.inputs["Base Color"].default_value = (.48, .48, .48, 1)
body_node.inputs["Roughness"].default_value = .22
set_input(body_node, ("Coat Weight", "Clearcoat"), .65)
set_input(body_node, ("Coat Roughness", "Clearcoat Roughness"), .07)
ink_node.inputs["Base Color"].default_value = (.38, .38, .38, 1)
grip_node.inputs["Base Color"].default_value = (.20, .21, .22, 1)

scene.cycles.samples = 36
layers = [("body", name) for name in ("round", "facet", "window")] + [("grip", name) for name in ("smooth", "ribbed", "knurl")]
layers += [("nib", name) for name in tips] + [("crown", name) for name in ("round", "flat")]
layers += [(name, "") for name in ("core", "hardware", "ring", "cap", "clip")]
for group, option in layers:
    isolate({group: option})
    for name, direction in [("portrait", (0, -55, 141)), ("held", (.69, -.34, .639))]:
        shot("-".join(filter(None, [name, group, option])), (70, 0, 0), direction, 1776, 312, 148, True)
