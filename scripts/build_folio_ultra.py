"""Build Folio 01. Blender -b --factory-startup -P build_folio.py -- <output> <preview|final|runtime>."""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

out, mode = sys.argv[sys.argv.index("--") + 1:]
out = Path(out).resolve()
out.mkdir(parents=True, exist_ok=True)
low = mode == "runtime"
steps = 84 if mode == "ultra" else (46 if low else 128)
mm = .001
scene = bpy.context.scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "MILLIMETERS"
bpy.context.preferences.filepaths.save_version = 0


def set_input(node, names, value):
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return


def material(name, color, metal, roughness, grain=False, coat=0.0, coat_rough=0.05):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = roughness
    if coat > 0:
        set_input(bs, ("Coat Weight", "Clearcoat"), coat)
        set_input(bs, ("Coat Roughness", "Clearcoat Roughness"), coat_rough)
    if grain and not low and mode != "ultra":
        nodes = m.node_tree.nodes
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 8200
        noise.inputs["Detail"].default_value = 3
        coord = nodes.new("ShaderNodeTexCoord")
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = .000014
        bump.inputs["Strength"].default_value = .16
        link = m.node_tree.links.new
        link(coord.outputs["Object"], noise.inputs["Vector"])
        link(noise.outputs["Fac"], bump.inputs["Height"])
        link(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


body = material("Enamel", (.012, .094, .079), .035, .31, True, coat=.18, coat_rough=.28)
capmat = material("CapResin", (.012, .094, .079), .035, .30, True, coat=.18, coat_rough=.28)
steel = material("NibSteel", (.72, .75, .78), .94, .17, True, coat=.22, coat_rough=.06)
wire = material("SpringSteel", (.54, .59, .63), .94, .15, coat=.25, coat_rough=.06)
trim = material("Trim", (.56, .37, .17), .90, .18, coat=.28, coat_rough=.07)
gold = material("NibGold", (.85, .58, .27), .95, .15, True, coat=.28, coat_rough=.05)
gold_trim = material("GoldTrim", (.83, .56, .25), .95, .14, coat=.32, coat_rough=.05)
pellet = material("TippingAlloy", (.68, .73, .77), .96, .09, coat=.35, coat_rough=.04)
feed = material("Ebonite", (.016, .020, .022), .03, .31, True, coat=.16, coat_rough=.26)
ink = material("Reservoir", (.027, .051, .066), .22, .16)
crown_ivory = material("CrownIvory", (.93, .92, .88), .01, .09, False, coat=1.0, coat_rough=.025)
parts = []


def mesh(name, vertices, faces, mat, group):
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(mm * c for c in p) for p in vertices], [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.update()
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    data.materials.append(mat)
    for face in data.polygons:
        face.use_smooth = True
    obj["module"] = group
    parts.append(obj)
    return obj


def add_weighted_normal(obj, weight=50):
    normal = obj.modifiers.new("Planar normals", "WEIGHTED_NORMAL")
    normal.keep_sharp = True
    normal.weight = weight


def bevel(obj, width, segments=2, angle=.42, normal_weight=50):
    mod = obj.modifiers.new("Tool edge radius", "BEVEL")
    mod.width = width * mm
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = angle
    mod.use_clamp_overlap = True
    mod.harden_normals = False
    add_weighted_normal(obj, weight=normal_weight)


def surface(name, rings, mat, group, shape=None, n=None, hollow=False, weighted=True):
    n = n or steps
    vertices = []
    for x, r in rings:
        for i in range(n):
            a = 2 * math.pi * i / n
            y, z = r * math.cos(a), r * math.sin(a)
            if shape:
                y, z = shape(x, r, y, z)
            vertices.append((x, y, z))
    faces = []
    for row in range(len(rings) if hollow else len(rings) - 1):
        nxt = (row + 1) % len(rings)
        for i in range(n):
            j = (i + 1) % n
            faces.append((row * n + i, row * n + j, nxt * n + j, nxt * n + i))
    if not hollow:
        faces += [tuple(reversed(range(n))), tuple(range(len(vertices) - n, len(vertices)))]
    obj = mesh(name, vertices, faces, mat, group)
    if weighted:
        add_weighted_normal(obj)
    return obj


def flat(x, r, y, z):
    # Two anti-roll planes with radiused transitions at the ends.
    limit = r * .91
    transition = .11
    edge = max(0, min(1, (abs(z) - limit + transition) / (2 * transition)))
    height = min(limit, abs(z) - transition * edge * edge)
    return y, math.copysign(height, z)


def grip_section(x, r, y, z):
    weight = max(0, min(1, (x - 16.0) / 4.8, (47.2 - x) / 5.8))
    weight = weight * weight * (3 - 2 * weight)
    for normal in (-.84, .84):
        projection = normal * y + .543 * z
        # Smooth radiused ergonomic facet transition instead of a sharp crease.
        raw = projection - r * (1 - .255 * weight)
        soft = .16
        excess = .5 * (raw + math.sqrt(raw * raw + soft * soft)) if weight > 0 else 0
        y -= normal * excess
        z -= .543 * excess
    return y, z


def tube(name, points, radius, mat, group):
    path = bpy.data.curves.new(name, "CURVE")
    path.dimensions = "3D"
    path.resolution_u = 8 if low else 18
    path.bevel_depth = radius * mm
    path.bevel_resolution = 3 if low else 7
    path.use_fill_caps = True
    spline = path.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, xyz in zip(spline.bezier_points, points):
        point.co = Vector(xyz) * mm
        point.handle_left_type = point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, path)
    scene.collection.objects.link(obj)
    path.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    for face in obj.data.polygons:
        face.use_smooth = True
    obj["module"] = group
    parts.append(obj)
    return obj


def slot_cutter(x0, x1, r):
    outline = []
    segs = 20 if low else 32
    for x, angle in [(x1, -math.pi / 2), (x0, math.pi / 2)]:
        for i in range(segs + 1):
            a = angle + math.pi * i / segs
            outline.append((x + r * math.cos(a), r * math.sin(a)))
    n = len(outline)
    v = [(x, y, z) for z in (-8, 8) for x, y in outline]
    f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return mesh("Routing jig", v, f, feed, "jig")


def make_rolled_clip(name, stations, mat, group, bevel_w, low_seg=1, hi_seg=3):
    # Dense 10-point rolled-edge cross-section with crowned top arch and smooth underside.
    vertices = []
    cols = 10
    for x, w, z, arch, thick in stations:
        profile = [
            (-w, z - thick),
            (-w * .98, z - thick * .25),
            (-w * .84, z + arch * .58),
            (-w * .44, z + arch * .92),
            (0.0, z + arch),
            (w * .44, z + arch * .92),
            (w * .84, z + arch * .58),
            (w * .98, z - thick * .25),
            (w, z - thick),
            (0.0, z - thick * .78),
        ]
        for py, pz in profile:
            vertices.append((x, py, pz))
    rows = len(stations)
    faces = [(r * cols + i, r * cols + (i + 1) % cols, (r + 1) * cols + (i + 1) % cols, (r + 1) * cols + i)
             for r in range(rows - 1) for i in range(cols)]
    # Quad-grid end caps avoid n-gon pinching under bevel.
    faces.extend([
        (0, 9, 8, 7), (0, 7, 5, 3), (0, 3, 2, 1), (3, 5, 4, 3)[:3], (5, 7, 6, 5)[:3]
    ])
    b = (rows - 1) * cols
    faces.extend([
        (b + 7, b + 8, b + 9, b + 0),
        (b + 3, b + 5, b + 7, b + 0),
        (b + 1, b + 2, b + 3, b + 0),
        (b + 3, b + 4, b + 5),
        (b + 5, b + 6, b + 7),
    ])
    obj = mesh(name, vertices, faces, mat, group)
    bevel(obj, bevel_w, low_seg if low else hi_seg, angle=.48)
    return obj


def ball_end(x0, radius, shell_r, thick, arch, samples, lift=-.03):
    """Rounded clip foot: circular in plan, domed in elevation, underside resting on the shell."""
    rows = []
    for k in range(samples):
        theta = math.radians(16 + (98 - 16) * k / (samples - 1))
        fill = math.sin(theta)
        t = thick * (.42 + .58 * fill)
        rows.append((x0 + radius * (1 - math.cos(theta)), radius * fill, shell_r + lift + t, arch * (.45 + .55 * fill), t))
    return rows


# --- 01 / Facet master ---
barrel = surface("Barrel", [
    (49.0, 5.48), (49.08, 5.62), (49.38, 5.84), (50.3, 5.95), (70.0, 6.02), (99.0, 5.99),
    (118.0, 5.62), (127.1, 5.19), (128.0, 4.93), (128.28, 4.62), (128.35, 4.44),
    (128.35, 3.64), (128.22, 3.50), (127.85, 3.45), (126.7, 4.15), (70.0, 4.80), (49.12, 4.72), (49.0, 5.10)
], body, "body", flat, hollow=True, weighted=False)
jig = slot_cutter(56, 68, 1.7)
cut = barrel.modifiers.new("Ink inspection port", "BOOLEAN")
cut.operation = "DIFFERENCE"
cut.solver = "EXACT"
cut.object = jig
bpy.context.view_layer.objects.active = barrel
bpy.ops.object.modifier_apply(modifier=cut.name)
parts.remove(jig)
bpy.data.objects.remove(jig, do_unlink=True)
bevel(barrel, .032, 1 if low else 2, angle=.40)

surface("Grip", [
    (16.35, 2.88), (15.86, 3.06), (15.72, 3.24),
    (15.70, 3.44), (15.79, 3.68), (15.98, 3.86), (16.36, 3.92), (18.0, 3.85), (22.0, 3.68),
    (28.0, 3.82), (36.0, 4.52), (43.0, 5.28), (47.35, 5.60), (47.55, 5.56), (48.4, 5.50), (49.35, 5.42)
], body, "grip", grip_section)
facet_collar = surface("FacetNibCollar", [
    (15.80, 3.68), (15.88, 3.88), (16.00, 3.96), (16.36, 3.96), (16.46, 3.88), (16.50, 3.68),
    (16.50, 3.50), (15.80, 3.50)
], trim, "grip", n=40 if low else 96, hollow=True)
facet_collar["overlay"] = "grip-trim"
surface("Collar", [
    (47.62, 5.51), (47.70, 5.64), (47.80, 5.69), (48.50, 5.69), (48.60, 5.64), (48.68, 5.51)
], trim, "ring")
surface("Cartridge", [
    (43.0, 1.7), (49.0, 2.3), (51.0, 3.7), (52.3, 4.02), (82.0, 4.02), (85.0, 3.82), (86.0, 3.12)
], ink, "core", n=40 if low else 72)
surface("ConverterCollar", [
    (86.05, 3.10), (86.25, 3.72), (86.55, 3.84), (91.4, 3.84), (91.75, 3.70), (92.0, 2.25)
], gold_trim, "core", n=40 if low else 72)
surface("ConverterSpindle", [
    (92.05, 1.62), (92.2, 1.78), (107.6, 1.78), (108.0, 2.68), (108.35, 2.96),
    (117.2, 2.96), (117.8, 2.74), (118.2, 2.10), (118.35, .65)
], wire, "core", n=36 if low else 68)
surface("Spigot", [
    (47.2, 4.30), (47.4, 4.46), (50.0, 4.55), (54.2, 4.55), (54.7, 4.23)
], feed, "core", n=40 if low else 80)

thread = []
samples = 196 if mode == "ultra" else (76 if low else 320)
for i in range(samples + 1):
    a = 2 * math.pi * 3.85 * i / samples
    for j in range(6):
        v = 2 * math.pi * j / 6
        radius = 4.53 + .23 * math.cos(v)
        thread.append((50 + .995 * a / (2 * math.pi) + .22 * math.sin(v), radius * math.cos(a), radius * math.sin(a)))
mesh("CouplingThread", thread, [(i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j)
     for i in range(samples) for j in range(6)] + [tuple(range(6)), tuple(range(samples * 6, samples * 6 + 6))], feed, "core")

surface("Cap", [
    (99.80, 6.20), (99.90, 6.48), (100.08, 6.68), (100.65, 6.85), (103.0, 6.87), (148.0, 6.57),
    (160.6, 6.38), (162.25, 6.14), (162.62, 5.82), (162.70, 5.66), (162.70, 4.94), (162.15, 4.70),
    (160.7, 5.13), (125.0, 5.46), (101.1, 5.79), (99.95, 5.94)
], capmat, "cap", hollow=True)
surface("Crown", [
    (161.6, 5.29), (162.65, 5.62), (162.92, 5.63), (163.35, 5.27), (163.56, 4.65), (163.62, 4.46)
], feed, "crown")
surface("CrownInlay", [
    (163.52, 2.16), (163.62, 2.15), (163.73, 2.08), (163.76, 1.96)
], trim, "crown", n=36 if low else 64)
tube("Clip", [
    (157.0, -1.7, 5.5), (157.5, -1.9, 6.7), (156.0, -2.0, 8.25), (151.0, -2.0, 8.65),
    (130.0, -1.95, 8.25), (124.0, -1.75, 7.18), (121.6, -1.0, 6.85), (121.25, 0.0, 6.88),
    (121.6, 1.0, 6.85), (124.0, 1.75, 7.18), (130.0, 1.95, 8.25), (151.0, 2.0, 8.65),
    (156.0, 2.0, 8.25), (157.5, 1.9, 6.7), (157.0, 1.7, 5.5)
], .63, wire, "clip")


def outer_profile(stations, x):
    for i, ((xa, a), (xb, b)) in enumerate(zip(stations, stations[1:])):
        if x <= xb:
            t = (x - xa) / (xb - xa)
            before = stations[max(0, i - 1)]
            after = stations[min(len(stations) - 1, i + 2)]
            da = (b - before[1]) / (xb - before[0]) * (xb - xa)
            db = (after[1] - a) / (after[0] - xa) * (xb - xa)
            return (2 * t**3 - 3 * t * t + 1) * a + (t**3 - 2 * t * t + t) * da + (-2 * t**3 + 3 * t * t) * b + (t**3 - t * t) * db
    return stations[-1][1]


nib_widths = [
    # Tine tips widen slightly so they meet the welded tipping ball instead of ending in a pin-head.
    (.18, .205), (.55, .265), (2.0, .505), (4.8, 1.36), (7.6, 2.77),
    (9.4, 3.34), (10.6, 3.46), (12.3, 3.32), (14.5, 2.96), (17.3, 2.75)
]


def build_feed(style):
    # Crisp machined collector fins, recessed dorsal capillary slot & wet ink meniscus on ebonite feed.
    base = [
        (1.95, .28), (2.42, .55), (3.60, 1.05), (5.55, 1.58), (7.65, 2.12),
        (9.60, 2.49), (11.7, 2.57), (15.5, 2.56), (17.4, 2.62)
    ]
    stations = {x: 0.0 for x, _ in base}
    stations.update({x: 0.0 for x in (2.8, 4.6, 6.0, 6.6, 7.2, 7.55, 15.8, 16.3, 16.8)})
    if style == "vented":
        # 11 razor-crisp collector fins with micro-chamfered shoulders.
        fin_spec = ((0.0, 0.0), (.045, .41), (.285, .41), (.33, 0.0)) if low else (
            (0.0, 0.0), (.03, .37), (.065, .415), (.265, .415), (.30, .37), (.33, 0.0)
        )
        for i in range(11):
            start = 7.72 + i * .72
            for dx, height in fin_spec:
                stations[round(start + dx, 4)] = height
    rings = [(x, outer_profile(base, x) + fin) for x, fin in sorted(stations.items())]

    def profile(x, r, y, z):
        width = outer_profile(base, x)
        fin = max(0.0, r - width)
        fn = fin / .415 if style == "vented" else 0.0
        u, v = y / r, z / r
        if v >= 0:
            across = .95 * width * u
            arch = .017 + .112 * x
            minimum_width = outer_profile(nib_widths, x)
            heel = abs(across) / minimum_width
            nib_bottom = arch - (.052 + arch * .76) * min(1, heel)**2.35 - .145
            z_top = min(-.24 + .62 * width * v, nib_bottom - .032)
            if style == "vented":
                # Hand-cut dorsal capillary ink trench directly beneath the nib slit & breather hole.
                slot_x = max(0.0, min(1.0, (x - 2.30) / .55, (16.45 - x) / .55))
                slot_y = max(0.0, 1.0 - (abs(across) / .24) ** 2)
                z_top -= .148 * slot_x * (slot_y ** 1.25)
            return across, z_top
        # Underside profile: smooth elliptical belly + crisp planar fin plates + central dorsal groove.
        belly = (-v)**.46
        groove = max(0.0, 1.0 - (abs(u) / .13)**2) * max(0.0, min(1.0, (x - 3.6) / .8, (16.4 - x) / .8))
        if style == "vented":
            fin_lateral = fin * .74 * (abs(u)**.65) * (1 if u >= 0 else -1)
            fin_depth = fin * .88 * ((-v)**.28) * max(0.0, 1.0 - .55 * groove)
            front_pocket = max(0.0, min(1.0, (x - 4.7) / .55, (7.45 - x) / .55)) * max(0.0, 1.0 - abs(u) * 3.8)
            yy = .95 * width * u + fin_lateral
            zz = -.24 - width * .48 * belly - fin_depth + .28 * front_pocket + .22 * groove * (1.0 - .35 * fn)
            return yy, zz
        pocket = max(0.0, min(1.0, (x - 12.2) / .50, (16.2 - x) / .50)) * max(0.0, 1.0 - abs(u) * 2.5)
        rail = max(0.0, 1.0 - abs(abs(u) - .56) * 6.8)
        return .95 * width * u, -.24 - (width * .48 + .19 * rail) * belly + .36 * pocket + .10 * groove

    obj = surface(
        "Finned feed" if style == "vented" else "Rail feed",
        rings,
        feed,
        "feed",
        profile,
        n=92 if mode == "ultra" else (40 if low else 128),
    )
    obj["feedOption"] = style

    if style == "vented":
        # Wet capillary ink meniscus filament glistening inside the dorsal ink slot beneath the breather hole & slit!
        m_stations = [
            (2.58, .042), (3.10, .062), (4.50, .082), (6.50, .098), (8.20, .106),
            (10.50, .104), (13.20, .100), (15.20, .092), (15.72, .052),
        ]
        m_n = 14 if low else 24
        m_verts = []
        for x, hw in m_stations:
            arch = .017 + .112 * x
            nib_bottom = arch - .145
            z_center = nib_bottom - .088
            hz = min(.030, hw * .42)
            for i in range(m_n):
                a = 2 * math.pi * i / m_n
                m_verts.append((x, hw * math.cos(a), z_center + hz * math.sin(a)))
        m_faces = []
        for row in range(len(m_stations) - 1):
            for i in range(m_n):
                j = (i + 1) % m_n
                m_faces.append((row * m_n + i, row * m_n + j, (row + 1) * m_n + j, (row + 1) * m_n + i))
        m_faces += [tuple(reversed(range(m_n))), tuple(range(len(m_verts) - m_n, len(m_verts)))]
        meniscus = mesh("InkMeniscus", m_verts, m_faces, ink, "feed")
        add_weighted_normal(meniscus)
        meniscus["feedOption"] = "vented"
        meniscus["inkMeniscus"] = True


for style in ("vented", "rail"):
    build_feed(style)


def build_tipping_alloy(family, grind, music=False):
    """Build slit-bisected welded platinum-iridium tipping alloy (exact X=0 contact origin preserved!).
    Supports standard 2-tine pellets (round / stub / naginata) with hand-lapped writing sweet-spot
    AND authentic 3-segment chisel music tipping bars for 3-tine dual-slit music nibs."""
    stub = grind == "stub"
    naginata = grind == "naginata"
    if naginata and not music:
        pellet_rings = [
            (0.0, .048), (.03, .134), (.09, .210), (.20, .262), (.36, .286),
            (.55, .276), (.76, .236), (.98, .178), (1.18, .106), (1.32, .042)
        ]
    else:
        pellet_rings = [
            (0.0, .052), (.025, .136), (.08, .204), (.17, .248), (.30, .262),
            (.45, .242), (.62, .196), (.80, .136), (.98, .078), (1.10, .036)
        ]
    semi = 38 if mode == "ultra" else (18 if low else 32)
    slit_gap = .0085
    p_verts = []
    p_faces = []

    def append_segment(y_center, half_w_fn, x_rings, sign_wall=0):
        # Closed manifold lozenge / semi-ellipsoid tipping segment along X.
        # sign_wall: +1 right of single slit, -1 left of single slit, 0 symmetric center music bar.
        base_idx = len(p_verts)
        ring_n = (semi + 1) if sign_wall != 0 else (2 * semi)
        for x, r in x_rings:
            hw = half_w_fn(r)
            # Hand-lapped writing sweet-spot subtle flat bevel on the underside at x = 0.14..0.48
            lap_x = max(0.0, min(1.0, (x - .08) / .14, (.58 - x) / .18))
            for i in range(ring_n):
                if sign_wall != 0:
                    a = -math.pi / 2 + math.pi * i / semi
                    cos_a = math.cos(a)
                    sin_a = math.sin(a)
                    if naginata and not music:
                        wy = .92 * hw * (cos_a ** 1.18)
                        keel = 1.44 * (1.0 - .30 * cos_a) if sin_a < 0 else .74
                        wz = keel * r * sin_a
                        pad_z = -.062 * math.sin(math.pi / 2 * min(1.0, x / .48)) - .038 * max(0.0, (x - .48) / .84)
                    else:
                        wy = hw * cos_a
                        wz = (.66 if (stub or music) else (.78 if sin_a > 0 else 1.06)) * r * sin_a
                        if sin_a < -.55:
                            # Micro-lapped writing sweet-spot bevel
                            wz += .11 * r * lap_x * ((-sin_a - .55) / .45)
                        pad_z = -.046 * math.sin(math.pi / 2 * min(1.0, x / .34)) - .044 * max(0.0, (x - .34) / .76)
                    y = y_center + sign_wall * (slit_gap + wy)
                    z = wz + pad_z
                else:
                    a = 2 * math.pi * i / ring_n
                    cos_a = math.cos(a)
                    sin_a = math.sin(a)
                    # Center music tipping bar: crisp square-chisel sides facing the two parallel slits
                    wy = hw * math.copysign(abs(cos_a) ** .55, cos_a)
                    wz = .68 * r * sin_a
                    if sin_a < -.55:
                        wz += .10 * r * lap_x * ((-sin_a - .55) / .45)
                    pad_z = -.046 * math.sin(math.pi / 2 * min(1.0, x / .34)) - .044 * max(0.0, (x - .34) / .76)
                    y = y_center + wy
                    z = wz + pad_z
                p_verts.append((x, y, z))
        rows_p = len(x_rings)
        for row in range(rows_p - 1):
            for i in range(ring_n):
                j = (i + 1) % ring_n
                a0 = base_idx + row * ring_n + i
                a1 = base_idx + row * ring_n + j
                b1 = base_idx + (row + 1) * ring_n + j
                b0 = base_idx + (row + 1) * ring_n + i
                p_faces.append((a0, a1, b1, b0) if sign_wall >= 0 else (a0, b0, b1, a1))
        front_cap = [base_idx + i for i in range(ring_n)]
        back_cap = [base_idx + (rows_p - 1) * ring_n + i for i in range(ring_n)]
        if sign_wall >= 0:
            p_faces.append(tuple(reversed(front_cap)))
            p_faces.append(tuple(back_cap))
        else:
            p_faces.append(tuple(front_cap))
            p_faces.append(tuple(reversed(back_cap)))

    if music:
        # Three aligned chisel music tipping segments separated by twin slits at y = ±0.385 mm
        slit_c = .385
        outer_scale = 2.08 if stub else 1.72
        append_segment(-slit_c, lambda r: outer_scale * r, pellet_rings, sign_wall=-1)
        append_segment(0.0, lambda r: min(.368, .368 * min(1.0, (r / .20) ** .65)), pellet_rings, sign_wall=0)
        append_segment(+slit_c, lambda r: outer_scale * r, pellet_rings, sign_wall=+1)
    else:
        w_mult = 2.08 if stub else 1.04
        append_segment(0.0, lambda r: w_mult * r, pellet_rings, sign_wall=-1)
        append_segment(0.0, lambda r: w_mult * r, pellet_rings, sign_wall=+1)

    tip = mesh(f"{family.title()} {grind} tipping", p_verts, p_faces, pellet, "nib")
    add_weighted_normal(tip)
    tip["nibFamily"] = family
    tip["nibOption"] = grind
    tip["contact"] = True
    return tip


def make_emperor_overfeed(metal, shoulder, grind):
    """Build authentic Sailor King Eagle / Emperor 3D curved gold overfeed reservoir tab
    hovering cleanly above the nib crown with smoothly forged twin side clamping wings."""
    stub = grind == "stub"
    naginata = grind == "naginata"
    xs = [
        2.45, 2.52, 2.64, 2.84, 3.15, 3.65, 4.45, 5.55, 6.80, 8.05, 9.15,
        9.75, 10.15, 10.50, 10.85, 11.20, 11.55, 11.90, 12.25, 12.60,
        12.95, 13.30, 13.65, 14.05, 14.55, 15.15, 15.80, 16.45
    ]
    across = 18 if mode == "ultra" else (9 if low else 16)

    def nib_w_arch(x):
        w_arch = outer_profile(nib_widths, x) * (1 + (shoulder - 1) * min(1.0, x / 3.8))
        if stub:
            w_arch += .33 * max(0.0, 1.0 - x / 2.8)
        elif naginata:
            w_arch += .11 * max(0.0, 1.0 - x / 3.2)
        return w_arch, .018 + .112 * x

    def z_nib(y_abs, w_arch, arch):
        u = min(1.12, y_abs / max(w_arch, 1e-4))
        return arch - (.050 + arch * .76) * (u * u * (.35 + .65 * u * u) ** .3)

    def tab_half_w(x, w_arch):
        # Smooth teardrop nose -> slender golden spine -> organic flowing forged S-curve clasp wings -> rear tang
        nose = min(1.0, max(0.0, (x - 2.45) / .72))
        base_w = .16 + .48 * (nose ** .52) + .14 * math.sin(math.pi * min(1.0, max(0.0, (x - 2.45) / 14.0)))
        wing = math.exp(-((abs(x - 12.10) / 1.12) ** 2.4))
        return base_w + wing * (w_arch + .22 - base_w)

    verts = []
    faces = []
    rings = []
    thick = .135

    def add_v(pt):
        idx = len(verts)
        verts.append(pt)
        return idx

    for x in xs:
        w_arch, arch = nib_w_arch(x)
        tw = tab_half_w(x, w_arch)
        seat = max(0.0, min(1.0, (x - 11.4) / 3.8))
        lift = .18 * (1.0 - .84 * seat)
        top_row = []
        bot_row = []
        for k in range(-across, across + 1):
            y = tw * (k / across)
            y_abs = abs(y)
            overhang = max(0.0, y_abs - (w_arch + .03))
            zt = z_nib(min(y_abs, w_arch + .02), w_arch, arch) + lift + thick - .92 * overhang
            top_row.append(add_v((x, y, zt)))
        for k in range(across, -across - 1, -1):
            y = tw * (k / across)
            y_abs = abs(y)
            overhang = max(0.0, y_abs - (w_arch + .03))
            zt = z_nib(min(y_abs, w_arch + .02), w_arch, arch) + lift + thick - .92 * overhang
            bot_row.append(add_v((x, y, zt - thick)))
        rings.append(top_row + bot_row)

    loop_len = 2 * (2 * across + 1)
    for r in range(len(rings) - 1):
        ra, rb = rings[r], rings[r + 1]
        for i in range(loop_len):
            j = (i + 1) % loop_len
            faces.append((ra[i], ra[j], rb[j], rb[i]))
    f0 = rings[0]
    f0_top, f0_bot = f0[:2 * across + 1], list(reversed(f0[2 * across + 1:]))
    for k in range(2 * across):
        faces.append((f0_top[k], f0_top[k + 1], f0_bot[k + 1], f0_bot[k]))
    f1 = rings[-1]
    f1_top, f1_bot = f1[:2 * across + 1], list(reversed(f1[2 * across + 1:]))
    for k in range(2 * across):
        faces.append((f1_top[k], f1_bot[k], f1_bot[k + 1], f1_top[k + 1]))

    ov = mesh(f"Emperor {grind} overfeed", verts, faces, metal, "nib")
    bevel(ov, .018, 1 if low else 2, angle=.62, normal_weight=12)
    ov["nibFamily"] = "emperor"
    ov["nibOption"] = grind
    ov["overfeed"] = True
    return ov


def make_music_nib(metal, shoulder, grind):
    """Build true 3-Tine, Dual-Slit, Twin-Breather-Hole Pilot/Sailor Music Nib (100% manifold!)."""
    stub = grind == "stub"
    naginata = grind == "naginata"
    ring_x = 8.18
    radius = .30
    hole_start = round(ring_x - radius, 5)
    hole_end = round(ring_x + radius, 5)

    xs_front = {.18, .35, .62, 1.05, 1.65, 2.4, 3.5, 4.8, 6.1, 7.25}
    front_div = 42 if mode == "ultra" else (16 if low else 36)
    xs_front.update(.18 + i * (hole_start - .18) / front_div for i in range(1, front_div))
    hole_div = 34 if mode == "ultra" else (18 if low else 28)
    for i in range(hole_div + 1):
        t_h = i / hole_div
        hx = hole_start + (hole_end - hole_start) * (0.5 - 0.5 * math.cos(math.pi * t_h))
        xs_front.add(round(hx, 5))

    xs_back = {
        round(hole_end + .03, 5), round(hole_end + .08, 5), round(hole_end + .18, 5),
        round(hole_end + .36, 5), 9.25, 10.1, 11.2, 12.3, 13.6, 15.0, 16.2, 17.3
    }
    back_div = 40 if mode == "ultra" else (26 if low else 36)
    xs_back.update(hole_end + i * (17.3 - hole_end) / back_div for i in range(1, back_div + 1))

    def dedup(vals):
        out_x = []
        for v in sorted(vals):
            if not out_x or v - out_x[-1] > .005:
                out_x.append(v)
        return out_x

    front_xs = [x for x in dedup(xs_front) if x < hole_end - .004]
    back_xs = [hole_end] + [x for x in dedup(xs_back) if x > hole_end + .004]

    n_outer = 13 if mode == "ultra" else (8 if low else 12)
    n_mid = 9 if mode == "ultra" else (6 if low else 8)
    n_total = 2 * n_outer + n_mid

    def swaged_thick(x):
        return .132 + .024 * min(1.0, max(0.0, (x - .5) / 11.5))

    def section_half(x):
        w_arch = outer_profile(nib_widths, x) * (1 + (shoulder - 1) * min(1.0, x / 3.8))
        # Authentic wide music-nib forehead giving all 3 tines substantial structural shoulders
        w_arch += (.52 if stub else .42) * max(0.0, 1.0 - x / 5.4)
        if naginata:
            w_arch += .08 * max(0.0, 1.0 - x / 3.2)
        arch = .018 + .112 * x
        return w_arch, arch

    def z_curve(y_abs, w_arch, arch):
        u = min(1.12, y_abs / max(w_arch, 1e-4))
        return arch - (.050 + arch * .76) * (u * u * (.35 + .65 * u * u) ** .3)

    def slit_center(x):
        return .385 + .245 * min(1.0, max(0.0, x / hole_end))

    def vent_r(x):
        return math.sqrt(max(0.0, radius * radius - (x - ring_x) ** 2))

    verts = []
    faces = []

    def add_v(pt):
        idx = len(verts)
        verts.append(pt)
        return idx

    # 1. Unified rear body from hole_end to tail (x = 17.3) with column splits at n_outer and n_outer + n_mid!
    rear_rings = []
    for x in back_xs:
        w, arch = section_half(x)
        th = swaged_thick(x)
        t_tail = max(0.0, (x - hole_end) / (17.3 - hole_end))
        ysplit = slit_center(hole_end) * (1.0 - t_tail) + (.32 * w) * t_tail
        ys = []
        for k in range(n_outer):
            t = k / n_outer
            ys.append(-w * (1.0 - t) - ysplit * t)
        for k in range(n_mid):
            t = k / n_mid
            ys.append(-ysplit * (1.0 - 2.0 * t))
        for k in range(n_outer + 1):
            t = k / n_outer
            ys.append(ysplit * (1.0 - t) + w * t)
        top_row = [add_v((x, y, z_curve(abs(y), w, arch))) for y in ys]
        bot_row = [add_v((x, y, z_curve(abs(y), w, arch) - th)) for y in reversed(ys)]
        rear_rings.append(top_row + bot_row)

    loop_len = 2 * (n_total + 1)
    for r in range(len(rear_rings) - 1):
        ra, rb = rear_rings[r], rear_rings[r + 1]
        for i in range(loop_len):
            j = (i + 1) % loop_len
            faces.append((ra[i], ra[j], rb[j], rb[i]))

    tail = rear_rings[-1]
    tail_top = tail[:n_total + 1]
    tail_bot = list(reversed(tail[n_total + 1:]))
    for k in range(n_total):
        faces.append((tail_top[k], tail_bot[k], tail_bot[k + 1], tail_top[k + 1]))

    first_rear = rear_rings[0]
    first_top = first_rear[:n_total + 1]
    first_bot = list(reversed(first_rear[n_total + 1:]))

    # 2. Three independent front tines seamlessly sharing the twin breather-hole rear poles!
    def build_tine(y_bounds_fn, count, bridge_start):
        tine_rings = []
        for x in front_xs:
            w, arch = section_half(x)
            th = swaged_thick(x)
            y0, y1 = y_bounds_fn(x, w)
            ys = [y0 + (y1 - y0) * (k / count) for k in range(count + 1)]
            top_pts = [add_v((x, y, z_curve(abs(y), w, arch))) for y in ys]
            bot_pts = [add_v((x, y, z_curve(abs(y), w, arch) - th)) for y in reversed(ys)]
            tine_rings.append(top_pts + bot_pts)
        bridge_top = first_top[bridge_start:bridge_start + count + 1]
        bridge_bot = list(reversed(first_bot[bridge_start:bridge_start + count + 1]))
        tine_rings.append(bridge_top + bridge_bot)
        t_loop = 2 * (count + 1)
        for r in range(len(tine_rings) - 1):
            ra, rb = tine_rings[r], tine_rings[r + 1]
            for i in range(t_loop):
                j = (i + 1) % t_loop
                faces.append((ra[i], ra[j], rb[j], rb[i]))
        tip_ring = tine_rings[0]
        tip_top = tip_ring[:count + 1]
        tip_bot = list(reversed(tip_ring[count + 1:]))
        for k in range(count):
            faces.append((tip_top[k], tip_top[k + 1], tip_bot[k + 1], tip_bot[k]))

    def slit_w(x):
        return max(.012 + max(0.0, 1.0 - x / 3.4) * .008, vent_r(x))

    build_tine(lambda x, w: (-w, -(slit_center(x) + slit_w(x))), n_outer, 0)
    build_tine(lambda x, w: (-(slit_center(x) - slit_w(x)), +(slit_center(x) - slit_w(x))), n_mid, n_outer)
    build_tine(lambda x, w: (+(slit_center(x) + slit_w(x)), +w), n_outer, n_outer + n_mid)

    blade = mesh(f"Music {grind} nib", verts, faces, metal, "nib")
    bevel(blade, .014, 1 if low else 2, angle=.52, normal_weight=10)
    blade["nibFamily"] = "music"
    blade["nibFace"] = True
    blade["nibOption"] = grind

    build_tipping_alloy("music", grind, music=True)


def make_nib(family, metal, shoulder, grind):
    """Build hyper-realistic stamped fountain pen nib replicas:
    - 'classic': #8/#9 wide-shoulder luxury nib (Montblanc 149 / Sailor 21K / Pelikan M800 silhouette)
    - 'falcon': Pilot Custom 743 <FA> Falcon flex nib with signature scalloped shoulder waist cutouts
    - 'century': Platinum #3776 Century nib with true 3D pierced heart-shaped breather hole
    - 'crescent': Visconti Dreamtouch nib with true 3D pierced crescent-moon breather hole
    - 'music': Pilot / Sailor 3-tine dual-slit twin-breather-hole music nib
    - 'emperor': Sailor King Eagle / Emperor oversized nib with sculpted 3D arched gold overfeed reservoir tab
    - 'industrial': Streamlined narrow-shoulder precision nib (Parker 51 / Lamy 2000 / Hero 100)
    Plus 3 authentic welded iridium tipping grinds: 'round', 'stub', and 'naginata' (curved katana keel)."""
    if family == "music":
        make_music_nib(metal, shoulder, grind)
        return

    stub = grind == "stub"
    naginata = grind == "naginata"
    is_falcon = family == "falcon"
    is_century = family == "century"
    is_crescent = family == "crescent"
    is_emperor = family == "emperor"

    ring_x = 8.18 if is_century else (8.05 if is_crescent else (8.32 if is_falcon else (8.22 if family in ("classic", "emperor") else 8.15)))
    radius = .36 if family == "industrial" else (.59 if is_crescent else (.52 if is_century else .46))
    hole_start = round(7.42 if is_century else (7.46 if is_crescent else (ring_x - radius)), 5)
    hole_end = round(8.76 if is_century else (8.64 if is_crescent else (ring_x + radius)), 5)

    xs_front = {.18, .35, .62, 1.05, 1.65, 2.4, 3.5, 4.8, 6.1, 7.15}
    front_div = 46 if mode == "ultra" else (16 if low else 42)
    xs_front.update(.18 + i * (hole_start - .18) / front_div for i in range(1, front_div))
    hole_div = 38 if mode == "ultra" else (20 if low else 30)
    for i in range(hole_div + 1):
        t_h = i / hole_div
        hx = hole_start + (hole_end - hole_start) * (0.5 - 0.5 * math.cos(math.pi * t_h))
        xs_front.add(round(hx, 5))

    xs_back = {
        round(hole_end + .028, 5), round(hole_end + .075, 5), round(hole_end + .155, 5),
        round(hole_end + .28, 5), round(hole_end + .46, 5),
        9.35, 9.75, 10.15, 10.55, 10.95, 11.35, 11.55, 11.75, 12.15, 12.55, 12.95, 13.35, 13.75,
        14.5, 15.9, 17.3
    }
    back_div = 40 if mode == "ultra" else (16 if low else 36)
    xs_back.update(hole_end + i * (17.3 - hole_end) / back_div for i in range(1, back_div + 1))

    def dedup(vals):
        s = sorted(vals)
        out_x = []
        for v in s:
            if not out_x or v - out_x[-1] > .005:
                out_x.append(v)
        return out_x

    front_xs = [x for x in dedup(xs_front) if x < hole_end - .004]
    back_xs = [hole_end] + [x for x in dedup(xs_back) if x > hole_end + .004]

    across = 15 if mode == "ultra" else (10 if low else 14)

    def swaged_thick(x):
        return .126 + .026 * min(1.0, max(0.0, (x - .5) / 11.5))

    crescent_widths = [
        (.18, .205), (.55, .295), (2.0, .585), (4.8, 1.38), (7.6, 2.43),
        (10.4, 3.17), (12.3, 3.26), (14.5, 3.03), (17.3, 2.75),
    ]
    def section_half(x):
        profile = crescent_widths if is_crescent else nib_widths
        w_arch = outer_profile(profile, x) * (1 + (shoulder - 1) * min(1.0, x / 3.8))
        if stub:
            w_arch += .33 * max(0.0, 1.0 - x / 2.8)
        elif naginata:
            w_arch += .11 * max(0.0, 1.0 - x / 3.2)
        w = w_arch
        if is_falcon:
            xc, span = 11.55, 2.15
            u = (x - xc) / span
            if abs(u) < 1.0:
                s_env = (1.0 - u * u)
                w -= 1.08 * (s_env ** 1.15)
        arch = .018 + .112 * x
        return w, w_arch, arch

    def z_curve(y_abs, w_arch, arch):
        u = min(1.12, y_abs / max(w_arch, 1e-4))
        roll = max(0.0, (u - .68) / .32)
        edge_drop = (.018 + .045 * arch) * roll * roll
        return arch - (.050 + arch * .76) * (u * u * (.35 + .65 * u * u)**.3) - (0.0 if is_crescent else edge_drop)

    def warp_x(x_base, y_abs, is_rear=False):
        if is_crescent:
            # Silky C-infinity diffeomorphism (dX/ds >= 0.78 > 0 everywhere) carving crease-free Visconti Crescent-Moon hole!
            h_env = math.exp(-(((x_base - hole_end) / 1.48) ** 2))
            center_indent = -.36 * math.exp(-((y_abs / .44) ** 2))
            horn_pull = +.20 * math.exp(-(((y_abs - .68) / .46) ** 2))
            return x_base + h_env * (center_indent + horn_pull)
        if is_century:
            fade_x = max(0.0, 1.0 - abs(x_base - hole_end) / 1.10)
            if fade_x <= 0.0:
                return x_base
            cleft = max(0.0, 1.0 - (y_abs / .38) ** 2)
            return x_base - .32 * (cleft ** 1.65) * fade_x * fade_x * (3.0 - 2.0 * fade_x)
        return x_base

    def vent_half_width(x):
        if is_century:
            if x <= hole_start or x >= hole_end:
                return 0.0
            t = (x - hole_start) / (hole_end - hole_start)
            return .62 * (t ** .78) * ((1.0 - t) ** .46) / ((.68 ** .78) * (.32 ** .46))
        if is_crescent:
            if x <= hole_start or x >= hole_end:
                return 0.0
            t = (x - hole_start) / (hole_end - hole_start)
            return .66 * (t ** .70) * ((1.0 - t) ** .50) / ((.58 ** .70) * (.42 ** .50))
        return math.sqrt(max(0.0, radius * radius - (x - ring_x) ** 2))

    verts = []
    faces = []

    def add_v(pt):
        idx = len(verts)
        verts.append(pt)
        return idx

    # 1. Unified rear body from hole_end to tail (x = 17.3).
    rear_rings = []
    for x in back_xs:
        w, w_arch, arch = section_half(x)
        th = swaged_thick(x)
        top_row = []
        bot_row = []
        for k in range(-across, across + 1):
            y = w * (k / across)
            xp = warp_x(x, abs(y), is_rear=True)
            _, wa_p, arch_p = section_half(xp) if is_crescent else (w, w_arch, arch)
            zt = z_curve(abs(y), wa_p, arch_p)
            top_row.append(add_v((xp, y, zt)))
        for k in range(across, -across - 1, -1):
            y = w * (k / across)
            xp = warp_x(x, abs(y), is_rear=True)
            _, wa_p, arch_p = section_half(xp) if is_crescent else (w, w_arch, arch)
            zt = z_curve(abs(y), wa_p, arch_p)
            bot_row.append(add_v((xp, y, zt - th)))
        rear_rings.append(top_row + bot_row)

    loop_len = 2 * (2 * across + 1)
    for r in range(len(rear_rings) - 1):
        ra, rb = rear_rings[r], rear_rings[r + 1]
        for i in range(loop_len):
            j = (i + 1) % loop_len
            faces.append((ra[i], ra[j], rb[j], rb[i]))

    tail = rear_rings[-1]
    tail_top = tail[:2 * across + 1]
    tail_bot = list(reversed(tail[2 * across + 1:]))
    for k in range(2 * across):
        faces.append((tail_top[k], tail_bot[k], tail_bot[k + 1], tail_top[k + 1]))

    # 2. Split left & right tines from x = 0.18 up to hole_end, seamlessly sharing rear_rings[0]!
    first_rear = rear_rings[0]
    first_top = first_rear[:2 * across + 1]
    first_bot = list(reversed(first_rear[2 * across + 1:]))

    tine_loop = 2 * (across + 1)
    for sign in (-1, 1):
        tine_rings = []
        for x in front_xs:
            w, w_arch, arch = section_half(x)
            th = swaged_thick(x)
            slit = .013 + max(0.0, 1.0 - x / 3.4) * .009
            vent = vent_half_width(x)
            inside = max(slit, vent)
            top_pts = []
            bot_pts = []
            ks = range(0, across + 1) if sign > 0 else range(across, -1, -1)
            for k in ks:
                t = k / across
                y_abs = inside * ((1.0 - t) ** 1.85) + w * t
                y = sign * y_abs
                xp = warp_x(x, y_abs, is_rear=False)
                _, wa_p, arch_p = section_half(xp) if is_crescent else (w, w_arch, arch)
                zt = z_curve(y_abs, wa_p, arch_p)
                top_pts.append(add_v((xp, y, zt)))
            for k in reversed(list(ks)):
                t = k / across
                y_abs = inside * ((1.0 - t) ** 1.85) + w * t
                y = sign * y_abs
                xp = warp_x(x, y_abs, is_rear=False)
                _, wa_p, arch_p = section_half(xp) if is_crescent else (w, w_arch, arch)
                zt = z_curve(y_abs, wa_p, arch_p)
                bot_pts.append(add_v((xp, y, zt - th)))
            tine_rings.append(top_pts + bot_pts)

        if sign > 0:
            bridge_top = first_top[across:2 * across + 1]
            bridge_bot = list(reversed(first_bot[across:2 * across + 1]))
        else:
            bridge_top = first_top[0:across + 1]
            bridge_bot = list(reversed(first_bot[0:across + 1]))
        tine_rings.append(bridge_top + bridge_bot)

        for r in range(len(tine_rings) - 1):
            ra, rb = tine_rings[r], tine_rings[r + 1]
            for i in range(tine_loop):
                j = (i + 1) % tine_loop
                faces.append((ra[i], ra[j], rb[j], rb[i]))

        tip_ring = tine_rings[0]
        tip_top = tip_ring[:across + 1]
        tip_bot = list(reversed(tip_ring[across + 1:]))
        for k in range(across):
            faces.append((tip_top[k], tip_top[k + 1], tip_bot[k + 1], tip_bot[k]))

    blade = mesh(f"{family.title()} {grind} nib", verts, faces, metal, "nib")
    if family != "century":
        bevel(blade, .015 if is_crescent else .022, 2, angle=.72 if is_crescent else .58, normal_weight=10)
    else:
        add_weighted_normal(blade, weight=10)
    blade["nibFamily"] = family
    blade["nibFace"] = True
    blade["nibOption"] = grind

    build_tipping_alloy(family, grind, music=False)
    if is_emperor:
        make_emperor_overfeed(metal, shoulder, grind)


for family, metal, shoulder in (
    ("industrial", steel, 0.98),
    ("classic", gold, 1.12),
    ("falcon", gold, 1.12),
    ("century", gold, 1.09),
    ("crescent", gold, 1.11),
    ("music", gold, 1.14),
    ("emperor", gold, 1.15),
):
    for grind in ("round", "stub", "naginata"):
        make_nib(family, metal, shoulder, grind)

# Interchangeable shells use the same axial shoulder, nib rail, cap seat and clip mount.
shared_modules = {"body", "cap", "crown", "clip", "grip"}
for obj in parts:
    if obj["module"] in shared_modules:
        obj["variant"] = "facet"

# --- 02 / Stream master ---
start = len(parts)
surface("StreamBarrel", [
    (49.0, 5.42), (49.10, 5.52), (50.0, 5.60), (55.0, 5.72), (65.0, 5.98), (77.0, 6.12),
    (86.0, 6.17), (95.0, 6.10), (104.0, 5.93), (114.0, 5.62), (121.0, 5.30), (125.0, 4.92),
    (127.5, 4.10), (128.3, 3.35), (128.52, 2.75), (128.56, 2.52), (128.45, 2.22),
    (127.5, 2.12), (124.0, 3.86), (116.0, 4.46), (74.0, 4.93), (49.10, 4.68), (49.0, 5.05)
], body, "body", hollow=True)
surface("StreamCap", [
    (99.80, 6.18), (99.92, 6.40), (100.15, 6.55), (101.5, 6.67), (111.0, 6.81), (126.0, 6.82),
    (137.0, 6.73), (146.0, 6.52), (153.0, 6.21), (157.0, 5.89), (160.0, 5.40), (161.7, 4.84),
    (162.7, 4.10), (163.02, 3.52), (163.06, 3.36), (162.95, 3.12), (162.3, 3.05),
    (160.0, 4.08), (152.0, 5.27), (126.0, 5.56), (100.3, 5.91), (99.85, 6.02)
], capmat, "cap", hollow=True)
surface("StreamCrown", [
    (162.3, 3.34), (162.95, 3.46), (163.12, 3.44), (163.45, 3.16),
    (163.78, 2.51), (164.04, 1.33), (164.11, .42), (164.12, .14)
], wire, "crown")

# Semi-hooded grip with crisp front lip bevel around the nib aperture.
hood_rings = [
    (0.0, 2.54), (.18, 2.74), (.55, 2.86), (1.4, 2.98), (4.0, 3.27), (9.0, 3.68),
    (16.0, 3.96), (22.0, 4.25), (28.0, 4.63), (35.0, 5.14), (40.4, 5.48),
    (41.82, 5.52), (41.98, 5.42), (42.0, 4.65), (34.0, 4.21), (15.0, 2.96),
    (3.0, 2.51), (.35, 2.35), (0.0, 2.42)
]
n = steps
hoodverts = []
for pos, r in hood_rings:
    for i in range(n):
        a = 2 * math.pi * i / n
        x = 7.0 + pos + max(0.0, 1.0 - pos / 19.0) * (1.0 - math.sin(a)) * 3.8
        hoodverts.append((x, r * math.cos(a), r * math.sin(a)))
hoodfaces = [(row * n + i, row * n + (i + 1) % n, ((row + 1) % len(hood_rings)) * n + (i + 1) % n, ((row + 1) % len(hood_rings)) * n + i)
             for row in range(len(hood_rings)) for i in range(n)]
hood_obj = mesh("Hood", hoodverts, hoodfaces, body, "grip")
add_weighted_normal(hood_obj)

# Sculpted folded stainless leaf clip with tapered spring tip and crowned spine.
make_rolled_clip("LeafClip", [
    (121.8, .42, 6.72, .20, .18),
    (122.4, .88, 6.80, .26, .22),
    (123.6, 1.20, 7.05, .30, .24),
    (125.6, 1.38, 7.68, .32, .24),
    (130.0, 1.50, 8.12, .33, .24),
    (137.0, 1.60, 8.20, .33, .24),
    (144.0, 1.70, 8.21, .32, .24),
    (151.0, 1.84, 8.04, .31, .23),
    (154.8, 1.87, 7.66, .29, .22),
    (156.5, 1.76, 7.02, .26, .20),
    (157.05, 1.52, 6.08, .22, .18),
    (157.15, 1.36, 5.46, .18, .16),
], wire, "clip", .07, low_seg=1, hi_seg=3)
for obj in parts[start:]:
    obj["variant"] = "stream"

# --- 03 / Classic master ---
start = len(parts)
surface("ClassicBarrel", [
    (49.0, 5.52), (49.10, 5.68), (49.35, 5.78), (50.2, 5.89), (64.0, 6.14), (85.0, 6.26),
    (105.0, 6.07), (117.0, 5.58), (122.5, 5.29), (126.0, 4.75), (128.05, 4.02), (129.25, 3.06),
    (129.93, 1.85), (130.17, .74), (130.21, .20), (129.48, .21), (128.83, 2.18),
    (124.8, 3.73), (107.0, 4.72), (69.0, 4.91), (49.12, 4.73), (49.0, 5.12)
], body, "body", hollow=True)
# Piston blind-cap gold trim ring near barrel tail (Montblanc 149 / Pelikan M800 piston-knob detail).
surface("ClassicPistonRing", [
    (114.88, 5.48), (114.94, 5.69), (115.02, 5.75), (115.46, 5.73), (115.54, 5.67), (115.60, 5.46),
    (115.60, 5.36), (114.88, 5.36)
], gold_trim, "body", n=40 if low else 120, hollow=True)
# Recessed front nib bore gives real wall thickness around the nib/feed socket instead of a flat plug.
surface("ClassicSection", [
    (16.35, 2.88), (15.86, 3.08), (15.72, 3.28), (15.70, 3.50), (15.78, 3.76), (15.92, 3.96),
    (16.22, 4.09), (16.58, 4.05), (16.82, 3.94), (17.20, 3.82), (19.5, 3.76), (24.0, 3.82),
    (30.0, 4.06), (37.0, 4.49), (42.7, 4.96), (43.75, 5.11), (44.82, 5.36), (45.05, 5.38),
    (48.4, 5.47), (49.26, 5.41)
], body, "grip", n=38 if low else 128)
# Precision front gold bezel collar framing the emerging nib & ebonite feed.
surface("ClassicNibCollar", [
    (15.78, 3.82), (15.86, 4.06), (15.98, 4.14), (16.40, 4.14), (16.52, 4.05), (16.58, 3.84),
    (16.58, 3.66), (15.78, 3.66)
], gold_trim, "grip", n=44 if low else 120, hollow=True)
surface("ClassicSectionTrim", [
    (43.76, 5.10), (43.84, 5.22), (43.96, 5.27), (44.58, 5.36), (44.72, 5.37), (44.80, 5.28)
], gold_trim, "grip", n=44 if low else 120)

thread = []
samples = 64 if low else 220
for i in range(samples + 1):
    a = 2 * math.pi * 3.15 * i / samples
    for j in range(6 if low else 8):
        v = 2 * math.pi * j / (6 if low else 8)
        r = 5.36 + .11 * i / samples + (.065 + .098 * math.sin(math.pi * i / samples)) * math.cos(v)
        thread.append((45.10 + 3.24 * i / samples + .135 * math.sin(v), r * math.cos(a), r * math.sin(a)))
t_sides = 6 if low else 8
mesh("ClassicSectionThread", thread, [(i * t_sides + j, i * t_sides + (j + 1) % t_sides, (i + 1) * t_sides + (j + 1) % t_sides, (i + 1) * t_sides + j)
     for i in range(samples) for j in range(t_sides)] + [tuple(range(t_sides)), tuple(range(samples * t_sides, samples * t_sides + t_sides))],
     feed, "grip")

surface("ClassicCap", [
    (99.80, 6.28), (99.92, 6.58), (100.15, 6.80), (101.0, 7.02), (102.5, 7.13),
    (108.0, 7.22), (128.0, 7.15), (145.0, 6.94), (154.8, 6.67), (158.8, 6.41),
    (161.45, 5.90), (161.65, 5.76), (161.65, 5.10), (160.4, 5.00), (152.0, 5.30),
    (121.0, 5.55), (100.3, 5.94), (99.86, 6.06)
], capmat, "cap", hollow=True)
surface("ClassicCrown", [
    (161.50, 5.72), (162.0, 5.72), (162.55, 5.63), (163.25, 5.34), (164.05, 4.86),
    (164.88, 4.17), (165.50, 3.25), (165.86, 2.25), (166.06, 1.25), (166.15, .52), (166.17, .14)
], capmat, "crown")

# Sculpted 6-pointed Alpine snowcap ivory resin star emblem flush-inlaid on ClassicCrown apex!
star_segs = 96 if low else 144
star_verts = []
star_faces = []
def star_r(ang):
    # Broad rounded Alpine snowcap petals + sleek valleys using 2nd harmonic shaping
    return 1.66 + .58 * math.cos(6 * ang) - .11 * math.cos(12 * ang)
def star_x(rad):
    return 166.205 - .065 * rad * rad
# Smooth spherical dome rings eliminate center pole pinch and keep petal tips glassy-smooth
star_rings = [(.12, .022), (.38, .022), (.70, .021), (.91, .018), (.98, .006), (1.0, -.038), (.95, -.14)]
for s_scale, x_off in star_rings:
    for i in range(star_segs):
        ang = 2 * math.pi * i / star_segs
        rad = star_r(ang) * s_scale
        star_verts.append((star_x(rad) + x_off, rad * math.cos(ang), rad * math.sin(ang)))
for row in range(len(star_rings) - 1):
    for i in range(star_segs):
        j = (i + 1) % star_segs
        star_faces.append((row * star_segs + i, row * star_segs + j, (row + 1) * star_segs + j, (row + 1) * star_segs + i))
c_top = len(star_verts)
star_verts.append((star_x(0.0) + .023, 0.0, 0.0))
c_bot = len(star_verts)
star_verts.append((star_x(0.0) - .14, 0.0, 0.0))
for i in range(star_segs):
    j = (i + 1) % star_segs
    star_faces.append((c_top, j, i))
    b0 = (len(star_rings) - 1) * star_segs
    star_faces.append((c_bot, b0 + i, b0 + j))
crown_star = mesh("ClassicCrownStar", star_verts, star_faces, crown_ivory, "crown")
add_weighted_normal(crown_star, weight=80)

# Authentic Triple Cap Band (lower fine + wide center + upper fine) + crown clip ring.
for name, pos, width, radius in (
    ("lower", 101.20, .42, 7.18),
    ("wide", 102.12, 1.98, 7.26),
    ("fine", 104.62, .42, 7.29),
    ("crown", 160.75, .46, 6.14),
):
    surface("ClassicCapRing " + name, [
        (pos, radius - .24), (pos + .05, radius - .04), (pos + .11, radius),
        (pos + width - .11, radius), (pos + width - .05, radius - .04), (pos + width, radius - .23),
        (pos + width, radius - .32), (pos, radius - .32)
    ], gold_trim, "cap", n=36 if low else 120, hollow=True)

# Classic rolled gold clip ending in a pressed ball foot and rooted directly into the 160.75 mm crown clip-ring.
make_rolled_clip("ClassicClip", ball_end(117.5, 1.04, 7.19, .36, .29, 5 if low else 8) + [
    (119.90, .86, 7.54, .26, .26),
    (121.4, .98, 7.67, .26, .22),
    (124.0, 1.16, 7.84, .26, .20),
    (130.0, 1.28, 8.04, .26, .20),
    (138.0, 1.35, 8.13, .27, .20),
    (146.0, 1.44, 8.10, .27, .20),
    (153.5, 1.56, 7.86, .27, .20),
    (158.0, 1.54, 7.38, .25, .20),
    (159.95, 1.45, 6.72, .22, .20),
    (160.72, 1.35, 6.08, .19, .22),
    (161.12, 1.22, 5.26, .16, .22),
], gold_trim, "clip", .070, low_seg=1, hi_seg=3)

for obj in parts[start:]:
    obj["variant"] = "classic"
    if obj.name.startswith("ClassicCapRing"):
        obj["overlay"] = "cap-trim"
    if obj.name in ("ClassicSectionTrim", "ClassicSectionThread", "ClassicNibCollar"):
        obj["overlay"] = "grip-trim"
    if obj.name == "ClassicPistonRing":
        obj["overlay"] = "body-trim"
    if obj.name == "ClassicCrownStar":
        obj["overlay"] = "crown-inlay"

for obj in parts:
    if obj["module"] == "ring":
        obj["bandOption"] = "single"
for i, x in enumerate((47.28, 48.63)):
    band = surface("TwinBand" + str(i), [
        (x, 5.48), (x + .07, 5.61), (x + .14, 5.66), (x + .44, 5.66), (x + .51, 5.61), (x + .58, 5.48)
    ], trim, "ring")
    band["bandOption"] = "double"

# Apply modifiers on all modes before generating continuous cylindrical & nib UVs so zero-area UV faces = 0.
for obj in parts:
    bpy.context.view_layer.objects.active = obj
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    # Remove any tiny degenerate faces created by bevel clamping, and triangulate n-gons so MikkTSpace tangents export cleanly.
    degen = [f for f in bm.faces if f.calc_area() < (1e-14 if obj.get("nibFamily") == "century" else 1e-11)]
    if degen:
        bmesh.ops.dissolve_faces(bm, faces=degen)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    data = obj.data
    cells = math.ceil(math.sqrt(max(1, len(data.polygons))))
    for existing in list(data.uv_layers):
        data.uv_layers.remove(existing)
    uv = data.uv_layers.new(name="Axial")
    for face in data.polygons:
        coords = [data.vertices[data.loops[j].vertex_index].co / mm for j in face.loop_indices]
        angles = [(math.atan2(p.z, p.y) / (2 * math.pi)) % 1 for p in coords]
        wrap = max(angles) - min(angles) > .5
        for j, p, v in zip(face.loop_indices, coords, angles):
            uv.data[j].uv = ((p.x - 49) / 79.35, v + (1 if wrap and v < .5 else 0)) if abs(face.normal.x) < .94 else (.5 + p.y / 16, .5 + p.z / 16)
        if obj.get("nibFace"):
            if face.normal.z > .35:
                for j, p in zip(face.loop_indices, coords):
                    uv.data[j].uv = (p.x / 18, .5 + p.y / 8)
            else:
                axis = max(range(3), key=lambda k: abs(face.normal[k]))
                u, v = [k for k in range(3) if k != axis]
                lo = [min(p[k] for p in coords) for k in (u, v)]
                span = max(max(p[k] for p in coords) - o for k, o in zip((u, v), lo)) or 1e-3
                col, row = face.index % cells, face.index // cells
                for j, p in zip(face.loop_indices, coords):
                    u_c = (col + .06 + .88 * (p[u] - lo[0]) / span) / cells
                    v_c = .955 + .04 * ((row + .06 + .88 * (p[v] - lo[1]) / span) / cells)
                    uv.data[j].uv = (u_c, v_c)
            continue
        shell = obj["module"] == "body"
        centre = face.center / mm
        exterior = shell and face.normal.y * centre.y + face.normal.z * centre.z > 4.1 and abs(face.normal.x) < .82
        if not exterior:
            axis = max(range(3), key=lambda k: abs(face.normal[k]))
            u, v = [k for k in range(3) if k != axis]
            lo = [min(p[k] for p in coords) for k in (u, v)]
            span = max(max(p[k] for p in coords) - o for k, o in zip((u, v), lo)) or 1
            col, row = face.index % cells, face.index // cells
            for j, p in zip(face.loop_indices, coords):
                u_coord = (col + .05 + .90 * (p[u] - lo[0]) / span) / cells
                v_coord = (row + .05 + .90 * (p[v] - lo[1]) / span) / cells
                uv.data[j].uv = (u_coord, (v_coord * .06 + 1.02) if shell else v_coord)
    obj["asset"] = "folio-kit"
    obj["revision"] = 3


def write_glb():
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(out / "folio-01.glb"),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_tangents=True,
        export_extras=True,
        export_yup=True,
    )


if mode == "ultra":
    import numpy as np

    def save_png_rgba(name, width, height, rgba_float):
        img = bpy.data.images.new(name, width=width, height=height, alpha=True, is_data=True)
        img.pixels.foreach_set(np.clip(rgba_float, 0.0, 1.0).astype(np.float32).ravel())
        img.filepath_raw = str(out / name)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    # A. 2K (2048x2048) Horological Guilloche Barleycorn Alloy Normal Map
    g_size = 2048
    gy, gx = np.mgrid[0:g_size, 0:g_size].astype(np.float32) / g_size
    pi2 = 2.0 * 3.14159265
    wave1 = np.sin(gx * pi2 * 64.0 + np.sin(gy * pi2 * 24.0) * 1.35)
    wave2 = np.cos(gy * pi2 * 48.0 + np.cos(gx * pi2 * 32.0) * 1.15)
    rng = np.random.default_rng(202602)
    micro_g = rng.normal(size=(g_size, g_size)).astype(np.float32) * 0.12
    gh = 0.52 * wave1 * wave2 + 0.28 * np.sin((gx + gy) * pi2 * 96.0) + micro_g
    gdx = (np.roll(gh, -1, 1) - np.roll(gh, 1, 1)) * 0.44
    gdy = (np.roll(gh, -1, 0) - np.roll(gh, 1, 0)) * 0.44
    gnorm = np.stack((-gdx, -gdy, np.ones_like(gdx)), axis=-1)
    gnorm /= np.linalg.norm(gnorm, axis=-1, keepdims=True)
    gpix = np.ones((g_size, g_size, 4), dtype=np.float32)
    gpix[:, :, :3] = 0.5 + 0.5 * gnorm
    save_png_rgba("guilloche-normal-2k.png", g_size, g_size, gpix)

    # B. 4K (4096x2048) Cold-Rolled Drawn-Gold Nib Metallurgy Normal & Roughness PBR Maps
    nw, nh = 4096, 2048
    ny = np.linspace(0.0, 1.0, nh, endpoint=False, dtype=np.float32)[:, None]
    nx = np.linspace(0.0, 1.0, nw, endpoint=False, dtype=np.float32)[None, :]

    # Real 14K/18K/21K rolled gold nib physics:
    # 1) Fine longitudinal rolling-mill draw lines running axially along X (varying across Y)
    #    Strongest along the central crown spine (|v - 0.5| < 0.24), polishing out into liquid-mirror wings on shoulders!
    crown_env = np.exp(-((np.abs(ny - 0.5) / 0.24) ** 2.4)).astype(np.float32)
    tip_polish = np.clip((nx - 0.10) / 0.16, 0.22, 1.0).astype(np.float32)

    # Multi-harmonic cold-rolled longitudinal hairlines (1D bands stretched along X with gentle organic wander)
    row_noise1 = rng.normal(size=(nh, 64)).astype(np.float32)
    # Upsample smoothly along X (64 -> 4096) so draw lines run continuously along the nib axis
    xp = np.linspace(0.0, 63.0, nw, dtype=np.float32)
    x0 = np.floor(xp).astype(np.int32)
    x1 = np.minimum(63, x0 + 1)
    xf = (xp - x0)[None, :]
    axial_bands = row_noise1[:, x0] * (1.0 - xf) + row_noise1[:, x1] * xf

    row_fine = rng.normal(size=(nh, 256)).astype(np.float32)
    xp2 = np.linspace(0.0, 255.0, nw, dtype=np.float32)
    k0 = np.floor(xp2).astype(np.int32)
    k1 = np.minimum(255, k0 + 1)
    kf = (xp2 - k0)[None, :]
    fine_hairlines = row_fine[:, k0] * (1.0 - kf) + row_fine[:, k1] * kf

    # Fine lengthwise striations survive on the crown and fade at the hand-buffed
    # shoulders. Filter along neighbouring rows to avoid pixel-scale sparkle.
    soft_bands = (np.roll(axial_bands, 1, 0) + 2 * axial_bands + np.roll(axial_bands, -1, 0)) * .25
    # UV domain is 18 x 8 mm. A few shallow curved polishing sweeps interrupt
    # the draw lines without encoding a fixed lighting direction in the colour.
    u_mm, v_mm = nx * 18, (ny - .5) * 8
    wing = 1 - crown_env
    draw_strength = (.24 + .76 * crown_env) * tip_polish
    h_nib = (.73 * soft_bands + .27 * fine_hairlines) * draw_strength
    sweep = np.zeros_like(h_nib)
    for sign in (-1, 1):
        for x0, y0, length, slope in ((3.2, .66, 1.25, .18), (7.8, 1.72, 1.65, .12),
                                     (10.4, 2.38, 1.4, -.035), (13.8, 2.60, 1.12, -.06)):
            local = u_mm - x0 - sign * .13
            groove = sign * v_mm - y0 - slope * local + .013 * local ** 2
            sweep += np.exp(-((local / length) ** 2) - (groove / .011) ** 2)
    h_nib -= .32 * sweep
    ndx = np.gradient(h_nib, axis=1) * .15
    ndy = np.gradient(h_nib, axis=0) * .19
    nnorm = np.stack((-ndx, -ndy, np.ones_like(ndx)), axis=-1)
    nnorm /= np.linalg.norm(nnorm, axis=-1, keepdims=True)
    npix = np.ones((nh, nw, 4), dtype=np.float32)
    npix[:, :, :3] = 0.5 + 0.5 * nnorm
    save_png_rgba("nib-metallurgy-normal-4k.png", nw, nh, npix)

    # Correlated 4K Roughness Variance Map (0.5 = neutral; >0.5 brushed crown striation troughs; <0.5 mirror-buffed wings & tine tip!)
    # Renderer interprets 128 as neutral roughness variation, then blends the
    # result with the installed finish and the user-selected engraving relief.
    wing_mirror = -.28 * wing - .10 * (1 - tip_polish)
    striation_var = .105 * soft_bands * draw_strength + .06 * sweep
    rough_norm = np.clip(.54 + wing_mirror + striation_var, .12, .80)
    rpix = np.ones((nh, nw, 4), dtype=np.float32)
    rpix[:, :, 0] = rough_norm
    rpix[:, :, 1] = rough_norm
    rpix[:, :, 2] = rough_norm
    save_png_rgba("nib-metallurgy-roughness-4k.png", nw, nh, rpix)

    # Log nib-only triangle count for verification
    nib_tris = sum(len(o.data.polygons) for o in parts if o.get("module") == "nib")
    print(f"ULTRA NIB GEOMETRY TOTAL POLYGONS ACROSS 7 FAMILIES: {nib_tris:,}")

    # The installed 0.2.1f renderer uses the default wide 149 blade. Clients
    # that read named glTF morphs can also select the M800, 1911 and #15 dies.
    # Profiles taper back to the shared iridium weld and the section mounting seat.
    dies = {
        "pelikanM800": [(.18,1), (2,1.03), (5,1.06), (8,.96), (10.6,.92), (13,.96), (15.7,1), (17.3,1)],
        "sailor21k": [(.18,1), (2,.92), (5,.82), (8,.86), (10.6,.90), (13,.94), (15.7,1), (17.3,1)],
        "pilot15": [(.18,1), (2,.91), (5,.87), (8,.93), (10.6,.94), (13,.98), (15.7,1), (17.3,1)],
    }
    for blade in parts:
        if not blade.get("nibFace") or blade.get("nibFamily") != "classic":
            continue
        blade.shape_key_add(name="Basis")
        for name, stations in dies.items():
            key = blade.shape_key_add(name=name)
            for vertex in key.data:
                x = vertex.co.x / mm
                vertex.co.y *= outer_profile(stations, max(.18, min(x, 17.3)))
    write_glb()
    sys.exit(0)
if low:
    import numpy as np
    rng = np.random.default_rng(42)
    noise = rng.normal(size=(256, 256))
    grain = .58 * noise + .28 * np.roll(noise, 1, axis=1) + .14 * np.roll(noise, 1, axis=0)
    dx = (np.roll(grain, -1, 1) - np.roll(grain, 1, 1)) * .14
    dy = (np.roll(grain, -1, 0) - np.roll(grain, 1, 0)) * .21
    normals = np.stack((-dx, -dy, np.ones_like(dx)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    pixels = np.ones((256, 256, 4), dtype=np.float32)
    pixels[:, :, :3] = .5 + .5 * normals
    tile = bpy.data.images.new("Satin grain", width=256, height=256, alpha=True, is_data=True)
    tile.pixels.foreach_set(pixels.ravel())
    tile.filepath_raw = str(out / "grain.png")
    tile.file_format = "PNG"
    tile.save()
    write_glb()
    sys.exit(0)


def place(obj, point):
    obj.location = Vector(point) * mm


def aim(obj, target):
    obj.rotation_euler = (Vector(target) * mm - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(name, xyz, target, power, size, width, color=(1.0, 1.0, 1.0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.color = color
    data.shape = "RECTANGLE"
    data.size = size * mm
    data.size_y = width * mm
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    place(obj, xyz)
    aim(obj, target)
    return obj


light("Long softbox", (58, -64, 114), (65, 0, 0), .76, 205, 38, (1.0, .98, .95))
light("Edge strip", (82, 76, 50), (69, 0, 0), .96, 184, 14, (.92, .96, 1.0))
light("Front card", (-50, -60, 29), (10, 0, 0), .42, 64, 48, (1.0, .99, .96))
light("Cap kicker", (165, -14, 74), (139, 0, 0), .34, 70, 28, (.96, .98, 1.0))
under_bounce = light("Under bounce", (18, -32, -78), (12, 0, 0), .24, 96, 62, (.94, .97, 1.0))

scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (.22, .25, .28, 1)
background.inputs["Strength"].default_value = .26
scene.view_settings.exposure = -.72

bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, -.00692))
sweep = bpy.context.object
sweep.name = "Studio paper"
sweep.data.materials.append(material("Paper", (.048, .058, .063), 0, .84, True))

camera = bpy.data.objects.new("Product camera", bpy.data.cameras.new("Product optic"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
camera.data.clip_start = .0001
camera.data.clip_end = 4
scene.render.engine = "CYCLES"
scene.cycles.samples = 16 if mode == "preview" else 56
scene.cycles.use_denoising = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 8
scene.render.film_transparent = True
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"

collections = {}
for obj in parts:
    variant = obj.get("variant", "common")
    if variant not in collections:
        col = bpy.data.collections.new({"facet": "01 / Facet", "stream": "02 / Stream", "classic": "03 / Classic", "common": "Hardware / shared"}[variant])
        scene.collection.children.link(col)
        collections[variant] = col
    collections[variant].objects.link(obj)
    scene.collection.objects.unlink(obj)
    obj.hide_render = variant != "facet" and variant != "common" or obj.get("nibFamily", "industrial") != "industrial" or obj.get("feedOption") == "vented" or obj.get("nibOption", "round") != "round" or obj.get("bandOption") == "double"
    obj.hide_set(obj.hide_render)

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_distance = .25
            space.region_3d.view_location = (.08, 0, 0)
            space.region_3d.view_rotation = Vector((-.25, 1, -1.5)).to_track_quat("-Z", "Y")
            space.clip_start = .0001
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
bpy.ops.object.select_all(action="DESELECT")
barrel.select_set(True)
bpy.context.view_layer.objects.active = barrel


def shot(name, target, direction, span, width=1680, height=680, save=False):
    place(camera, Vector(target) + Vector(direction).normalized() * 240)
    aim(camera, target)
    camera.data.ortho_scale = span * mm
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 55 if mode == "preview" else 100
    scene.render.filepath = str(out / (name + ".png"))
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "folio-01.blend"))
    bpy.ops.render.render(write_still=True)


def assembly(variant):
    for obj in parts:
        obj.hide_render = (obj.get("variant", variant) != variant or obj.get("nibOption", "round") != "round" or
                           obj.get("nibFamily", "classic" if variant == "classic" else "industrial") != ("classic" if variant == "classic" else "industrial") or
                           obj.get("bandOption", "single") != "single" or
                           obj.get("feedOption", "vented" if variant == "classic" else "rail") != ("vented" if variant == "classic" else "rail"))
        if obj["module"] in ("nib", "feed"):
            obj.scale.y = obj.scale.z = .77 if variant == "stream" else 1


def resin(tone, roughness, coat=.18, coat_rough=.24):
    for mat in (body, capmat):
        bs = mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*tone, 1)
        bs.inputs["Roughness"].default_value = roughness
        set_input(bs, ("Coat Weight", "Clearcoat"), coat)
        set_input(bs, ("Coat Roughness", "Clearcoat Roughness"), coat_rough)
        mat.diffuse_color = (*tone, 1)


if mode != "layers":
    under_bounce.hide_render = True
    assembly("classic")
    for obj in parts:
        obj.hide_set(obj.hide_render)
    # Deep jet-black piano lacquer with true clearcoat reflection.
    resin((.004, .005, .007), .19, coat=1.0, coat_rough=.035)
    shot("classic", (81, 0, 0), (44, -112, 125), 178, save=True)
    shot("classic-tip", (11, 0, 0), (-30, -73, 157), 26, 1280, 720)
    under_bounce.hide_render = False
    shot("classic-tip-side", (10, 0, -.4), (-30, -170, 7), 25, 1280, 720)
    sweep.hide_render = True
    scene.render.film_transparent = False
    shot("classic-tip-under", (9, 0, -.4), (-40, -35, -140), 30, 1280, 720)
    scene.render.film_transparent = True
    sweep.hide_render = False
    under_bounce.hide_render = True
    shot("classic-cap", (131, 0, 0), (42, -106, 124), 76, 1280, 650)
    if mode != "preview":
        for obj in parts:
            obj.rotation_euler.y = math.radians(-38)
        sweep.location.z = -.00020
        shot("classic-writing", (46, 0, 32), (112, -107, 175), 114, 1440, 720)
        for obj in parts:
            obj.rotation_euler.y = 0
        sweep.location.z = -.00692

    assembly("facet")
    resin((.020, .048, .22), .22, coat=.45, coat_rough=.12)
    shot("oblique", (80, 0, 0), (56, -140, 120), 178)
    shot("nib", (11, 0, 0), (-34, -83, 157), 27, 1280, 680)

    assembly("stream")
    resin((.042, .050, .060), .33, coat=.12, coat_rough=.34)
    shot("stream", (80, 0, 0), (44, -95, 145), 178)
    shot("hood-macro", (13, 0, 0), (-68, -100, 140), 32, 1280, 680)
    if mode == "preview":
        sys.exit(0)
    for obj in parts:
        obj.scale = (1, 1, 1)

# Bake daily display lighting at 2x linear resolution (12 px/mm = 2064 x 384).
# Exact contact projects to x=0, y=32 in millimetre coordinates.
under_bounce.hide_render = False
for mat in [body, capmat, trim]:
    bs = mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (.48, .48, .48, 1)
    bs.inputs["Metallic"].default_value = .10 if mat != trim else .82
    bs.inputs["Roughness"].default_value = .24 if mat != trim else .16
    set_input(bs, ("Coat Weight", "Clearcoat"), .55 if mat != trim else .30)
    set_input(bs, ("Coat Roughness", "Clearcoat Roughness"), .08)
sweep.hide_render = True
scene.cycles.samples = 36
layers = {"nib": {"nib"}, "grip": {"grip"}, "ring": {"ring"}, "core": {"core"}, "body": {"body"},
          "cap": {"cap"}, "crown": {"crown"}, "clip": {"clip"}}
render_layers = [(k, v, "facet", "industrial", "round") for k, v in layers.items()]
for variant in ("stream", "classic"):
    render_layers += [(variant + "-" + k, {k}, variant, "industrial", "round") for k in ("body", "grip", "cap", "crown", "clip")]
render_layers += [
    ("classic-cap-trim", {"cap"}, "classic", "classic", "round"),
    ("classic-grip-trim", {"grip"}, "classic", "classic", "round"),
    ("classic-nib", {"nib"}, "classic", "classic", "round"),
    ("classic-stub-nib", {"nib"}, "classic", "classic", "stub"),
    ("stub-nib", {"nib"}, "facet", "industrial", "stub"),
    ("double-ring", {"ring"}, "facet", "industrial", "round"),
    ("feed-vented", {"feed"}, "facet", "industrial", "round"),
    ("feed-rail", {"feed"}, "facet", "industrial", "round"),
]
for name, groups, variant, nib_family, nib_option in render_layers:
    wanted_overlay = {"classic-cap-trim": "cap-trim", "classic-grip-trim": "grip-trim"}.get(name)
    for obj in parts:
        band_option = "double" if name == "double-ring" else "single"
        obj.hide_render = (obj["module"] not in groups or obj.get("variant", variant) != variant or
                           obj.get("nibOption", nib_option) != nib_option or obj.get("bandOption", band_option) != band_option or
                           obj.get("nibFamily", nib_family) != nib_family or obj.get("overlay") != wanted_overlay or
                           (obj["module"] == "feed" and name != "feed-" + obj.get("feedOption", "")))
    shot("layer-" + name, (84, 0, 0), (0, -64, 140), 172, 2064, 384)
    direction = Vector((.72, -.37, .588)).normalized()
    right = (Vector((1, 0, 0)) - direction * direction.x).normalized()
    up = direction.cross(right)
    camera.rotation_euler = Matrix((right, up, direction)).transposed().to_euler()
    place(camera, Vector((84, 0, 0)) + direction * 240)
    camera.data.ortho_scale = 172 * mm * right.x
    scene.render.filepath = str(out / ("held-" + name + ".png"))
    bpy.ops.render.render(write_still=True)
