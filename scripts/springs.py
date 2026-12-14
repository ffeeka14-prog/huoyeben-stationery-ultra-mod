"""Form stamped clips, drawn wire, travelling threads and silk loops."""
import numpy as np
from feed_geometry import unit, smooth
from fabrication import loft
from fabrication import mesh, join
from sculpt_nibs import spline

# x, half-width, lower datum, web thickness, transverse crown.
# Integral ball feet turn up ahead of the bearing point. The rear closes
# inside the existing collar. The spring arch is free between these points.
CLIPS = {
    'ClassicClip': [
        (117.54,.21,7.44,.151,.078), (117.67,.56,7.311,.254,.118),
        (117.98,.91,7.217,.341,.205), (118.43,1.036,7.152,.374,.296),
        (118.88,1.028,7.162,.365,.303), (119.38,.918,7.241,.313,.273),
        (120.1,.867,7.336,.247,.245), (122.8,1.075,7.57,.219,.238),
        (130.,1.28,7.837,.217,.254), (138.,1.35,7.925,.211,.272),
        (146.,1.44,7.894,.213,.271), (153.5,1.56,7.642,.216,.269),
        (157.9,1.545,7.18,.215,.242), (159.94,1.46,6.51,.213,.219),
        (160.72,1.35,5.86,.22,.187), (161.12,1.22,5.05,.22,.151)],
    'LeafClip': [
        (121.8,.22,7.033,.143,.080), (122.12,.688,6.857,.197,.167),
        (122.59,.968,6.813,.222,.266), (123.12,1.11,6.812,.229,.291),
        (123.93,1.22,6.945,.240,.301), (125.6,1.38,7.40,.248,.322),
        (130,1.50,7.88,.243,.33), (137,1.60,7.96,.24,.33),
        (144,1.70,7.97,.24,.32), (151,1.84,7.81,.23,.31),
        (154.8,1.87,7.44,.22,.29), (156.5,1.76,6.82,.20,.26),
        (157.05,1.52,5.90,.18,.22), (157.15,1.36,5.31,.16,.18)],
    'Pocket clip': [
        (93.73,.182,5.316,.15,.068), (93.89,.514,5.186,.248,.153),
        (94.18,.781,5.137,.275,.216), (94.59,.895,5.112,.321,.266),
        (95.11,.88,5.125,.311,.268), (95.95,.76,5.232,.240,.24),
        (97.2,.98,5.48,.22,.26), (98.6,1.20,5.73,.22,.27),
        (103,1.3,5.93,.21,.27), (110,1.4,5.96,.21,.27),
        (116.5,1.5,5.89,.21,.27), (121.2,1.6,5.77,.21,.26),
        (124.3,1.58,5.4,.2,.25), (125.8,1.48,4.82,.2,.22),
        (126.38,1.38,4.32,.22,.19), (126.64,1.26,3.93,.22,.15)]
}


def stamped(name, fluted=False):
    if name in CLIPS:
        control = np.array(CLIPS[name])
    else:
        fine = name == 'Fineliner clip'
        x0, tail, radius, width = (94, 136, 4.648, 1.174) if fine else (96, 137, 5.031, 1.274)
        control = np.array([
            (x0,.15,radius+.51,.15,.06), (x0+.2,.53,radius+.32,.26,.16),
            (x0+.62,.78,radius+.128,.37,.229), (x0+1.54,.92,radius+.01,.44,.302),
            (x0+2.03,.96,radius-.019,.46,.315), (x0+2.64,.98,radius+.003,.44,.31),
            (x0+4.18,1.,radius+.37,.343,.285), (x0+7.,1.02,radius+.70,.297,.271),
            (x0+19.,width*.94,radius+.938,.298,.301), (tail-10.,width,radius+1.203,.35,.28),
            (tail-5.,width,radius+1.235,.379,.297), (tail-2.8,width,radius+1.014,.36,.25),
            (tail-1.,width*.97,radius+.46,.41,.243), (tail-.27,width*.91,radius-.22,.42,.22),
            (tail,width*.88,radius-.48,.41,.18)])
    t = control[:, 0]
    x = np.sort(np.r_[t, (t[:-1]+t[1:])*.5])
    w, y, h, dome = [spline(x, t, v) for v in control.T[1:]]
    if name == "Pocket clip":
        y -= .009*(1-smooth(96, 100, x))
    arch = smooth(t[1], t[6], x)*(1-smooth(t[-4], t[-1], x))
    # Profile is a pressed strip with a real rolled return along both edges.
    # The classic ridge disappears into the ball foot and the crown ferrule.
    ridge = arch*{'ClassicClip':.054, 'LeafClip':.028, 'Pocket clip':.035}.get(name, .018)
    points = []
    stations = (0., .097, .21, .5, .76, .9, .963)
    if fluted:
        stations = (0., .10, .23, .36, .44, .50, .56, .64, .77, .87, .925, .963)
    for u in stations:
        groove = -.047*arch*np.exp(-((u-.50)/.083)**2) if fluted else 0
        points.append((u*w, y+h+dome*(1-.66*u**2-.18*u**6)+ridge*np.exp(-(u/.139)**2)+groove))
    points += [(.988*w, y+h*.83), (w, y+h*.46), (.997*w, y+h*.19),
               (.971*w, y+h*.042), (.916*w, y), (.816*w, y+h*.12),
               (.59*w, y+h*(.12+.38*arch)),
               (0*w, y+h*.675*arch)]
    a = np.array(points).transpose(2, 0, 1)
    a = np.concatenate((a, a[:, -2:0:-1]*[-1, 1]), axis=1)
    return loft(np.stack((np.broadcast_to(x[:, None], a.shape[:2]), a[:, :, 1], a[:, :, 0]), axis=-1))


def tubing(rings, closed=False):
    """Sweep a seam-free tube, including end plates with their own normals."""
    count, sides, _ = rings.shape
    d = unit(np.diff(rings, axis=0))
    t = unit(np.concatenate([d[-1:] if closed else d[:1], d])+
             np.concatenate([d, d[:1] if closed else d[-1:]]))
    n = unit(np.cross(np.roll(rings, -1, 1)-np.roll(rings, 1, 1), t))
    uv = np.stack(np.meshgrid(np.linspace(0, 1, count), np.linspace(0, 1, sides+1), indexing='ij'), axis=-1)
    def seam(arr):
        return np.concatenate([arr, arr[:, :1]], axis=1).reshape(-1, 3)
    idx = np.arange((count-1)*(sides+1)).reshape(-1, sides+1)[:, :-1].ravel()
    f = np.vstack([np.column_stack((idx, idx+1, idx+sides+1)),
                   np.column_stack((idx+1, idx+sides+2, idx+sides+1))])
    data = mesh(seam(rings), f, uv.reshape(-1, 2), seam(n), seam(t))
    if closed:
        return data
    plates = []
    for i, sign in ((0, -1), (-1, 1)):
        ring = rings[i]
        p = np.vstack([ring, ring.mean(0)])
        ids = np.arange(sides)
        f = np.column_stack((ids, np.roll(ids, -1), np.full(sides, sides)))
        a = ids*2*np.pi/sides
        uv = np.vstack((.5+.45*np.stack((np.sin(a), np.cos(a)), axis=1), [.5, .5]))
        plates.append(mesh(p, f[:, ::sign], uv))
    return join(data, *plates)


def bent_wire(sides=16):
    # A continuous U with two sockets. Flatten just the contact patch against
    # the cap. The highly polished rails remain circular on the bridge.
    c = np.array([(157.,5.50,1.70), (157.50,6.70,1.90), (157.12,7.59,1.99),
                  (156.,8.248,2.0), (151.,8.65,2.0), (139.,8.565,1.99),
                  (130.,8.25,1.95), (126.,7.792,1.90), (123.94,7.438,1.721),
                  (122.60,7.403,1.496), (121.738,7.382,1.039), (121.25,7.374,0.)])
    c = np.vstack([c, c[-2::-1]*[1, 1, -1]])
    s = np.r_[0., np.linalg.norm(np.diff(c, axis=0), axis=1).cumsum()]
    t = np.r_[np.concatenate([np.linspace(a, b, 6, endpoint=False) for a, b in zip(s, s[1:])]), s[-1]]
    p = np.column_stack([spline(t, s, v) for v in c.T])
    tangent = unit(np.gradient(p, axis=0))
    normal = np.empty_like(tangent)
    normal[0] = unit(np.cross(tangent[0], [1., 0, 0]))
    for i in range(1, len(normal)):
        v = normal[i-1]
        normal[i] = unit(v-tangent[i]*np.dot(tangent[i], v))
    a = (2*np.pi*np.arange(sides)/sides)[:, None]
    radial = normal[:, None]*np.cos(a)+np.cross(tangent, normal)[:, None]*np.sin(a)
    press = 1-smooth(121.26, 124.42, p[:, 0])
    radius = .607+.023*smooth(126, 146, p[:, 0])+.014*press
    radial[:, :, 1] *= 1-.017*press[:, None]
    return tubing(p[:, None]+radius[:, None, None]*radial)


def helix(name, fine=False):
    spring = name == 'Feed spring'
    if spring:
        turns, steps, sides = 6.50, 162, 8
    elif name == 'ClassicSectionThread':
        turns, steps, sides = 3.15, 158, 8
    else:
        turns, steps, sides = 3.85, 166, 8
    if fine:
        steps += 60
        if spring:
            sides = 12
    t = np.linspace(0, 1, steps+1)
    a = t*2*np.pi*turns
    if spring:
        # Close up the pitch near the spring seats.
        x = 17.+.72*turns*(t-.325*np.sin(t*2*np.pi)/(2*np.pi))
        r = 2.33+0*t
    elif name == 'ClassicSectionThread':
        x = 45.1+3.24*t
        r = 5.36+.11*t
    else:
        x = 50+.995*turns*t
        r = 4.53+0*t
    centre = np.column_stack((x, r*np.sin(a), -r*np.cos(a)))
    u = np.column_stack((0*t, np.sin(a), -np.cos(a)))
    v = unit(np.cross(unit(np.gradient(centre, axis=0)), u))
    if spring:
        u0, v0 = .19*np.cos(np.arange(sides)*2*np.pi/sides), .19*np.sin(np.arange(sides)*2*np.pi/sides)
    else:
        # Relieve the crest and run out the thread into the parent cylinder.
        u0 = np.array([1., .862, -.12, -.77, -1., -.77, -.12, .862])
        v0 = np.array([0., .356, .946, 1., 0., -1., -.946, -.356])
        runout = .20+.80*smooth(0, .058, t)*(1-smooth(.94, 1, t))
        u *= ((.155 if name == 'ClassicSectionThread' else .23)*runout)[:, None]
        v *= ((.135 if name == 'ClassicSectionThread' else .216)*(.82+.18*runout))[:, None]
    return tubing(centre[:, None]+u[:, None]*u0[:, None]+v[:, None]*v0[:, None])


def hanging_loop(bamboo):
    cx = 151.3 if bamboo else 150.1
    t = np.linspace(0, 2*np.pi, 61)
    c = np.column_stack((cx+3.2*(1.28*np.cos(t)+.92), 2.688*np.sin(t), np.zeros_like(t)))
    u = unit(np.column_stack((.84*np.cos(t), 1.28*np.sin(t), 0*t)))
    v = [0., 0., -1.]
    a = 2*np.pi*np.arange(12)/12
    radius = .494+.029*np.cos(3*a-24*t[:, None])
    rings = c[:, None]+radius[:, :, None]*(u[:, None]*np.cos(a[:, None])+v*np.sin(a[:, None]))
    rings[-1] = rings[0]
    return tubing(rings, True)
