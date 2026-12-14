"""Form the two grips, rounded polygon barrels and mechanical knurl."""
import numpy as np
from feed_geometry import unit, smooth
from fabrication import Shell, unpack, split_vertices
from springs import tubing
from turning import score, turn
from machining import PRINT


def ergonomic(*, chased=False):
    profile = np.array([(16.35, 2.88), (15.86, 3.06), (15.72, 3.24), (15.70, 3.44),
                        (15.79, 3.68), (15.98, 3.86), (16.36, 3.92), (17.18, 3.891),
                        (18, 3.85), (19.16, 3.756), (20.09, 3.70), (22, 3.655),
                        (25.1, 3.69), (28, 3.82), (36, 4.52), (40.4, 4.998),
                        (43, 5.28), (44.82, 5.461), (46.56, 5.584), (47.35, 5.60),
                        (47.55, 5.56), (48.4, 5.50), (49.35, 5.42)])
    def facet(x, a, r):
        envelope = smooth(16, 20.86, x)*(1-smooth(41.46, 47.15, x))
        projection = .84*np.abs(np.cos(a))+.543*np.sin(a)
        excess = r*(projection-1+.249*envelope)
        return r-.5*(excess+np.sqrt(excess**2+.15**2))*np.minimum(1, envelope*9)
    if chased:
        profile=score(profile,42.76,.092,.042)
        profile=score(profile,43.19,.139,.065)
        profile=score(profile,17.56,.085,.026)
    return turn(score(profile,45.69,.16,.082),72 if chased else 68,warp=facet)


def hood(*, chased=False):
    # The sloping mouth is also the seat of the client's feed socket.
    profile = np.array([(0,2.54), (.062,2.646), (.18,2.74), (.55,2.86), (1.4,2.98),
                        (4,3.27), (7.2,3.552), (9.,3.68), (13.5,3.853), (16,3.96),
                        (22,4.25), (28,4.63), (35,5.14), (40.4,5.48), (41.82,5.52),
                        (41.98,5.42), (42,4.65), (34,4.21), (15,2.96), (3,2.51),
                        (.35,2.35), (.09,2.38), (0,2.42)])
    shell = Shell()
    profile = score(profile, 38.70, .149, .069)
    if chased:
        profile=score(profile,38.17,.11,.045)
        profile=score(profile,1.02,.109,.028)
    a = np.arange(64)*2*np.pi/64
    rings = []
    for pos, r in profile:
        x = 7+pos+max(0., 1-pos/19)*(1-np.sin(a))*3.8
        rings.append(shell.ring(np.stack((x, r*np.sin(a), -r*np.cos(a)), axis=1)))
    for i, row in enumerate(rings):
        shell.bridge(row, rings[(i+1) % len(rings)])
    return shell.export(7, 42)


def inlay(model, k):
    data = unpack(model, k)
    p = data['POSITION']*1000
    # Seat the underside of the inset into the dome. Keep the crests clear of
    # the substrate when the user changes the axial crown scale.
    a = np.arctan2(p[:, 1], p[:, 2])
    s = np.linalg.norm(p[:, 1:], axis=1)
    y = .117-.015*np.cos(6*a)
    p[:, 0] += (.009+.006*np.cos(6*a))*smooth(.24, 1.77, s)-.028*(1-smooth(-.11, .0, p[:, 0]-166.18+y*s*s))
    data['POSITION'] = p*.001
    return data


def knurl(model, k):
    data = unpack(model, k)
    p, normal = data['POSITION']*1000, data['NORMAL']
    x, y, z = p.T
    r = np.hypot(y, z)
    radial = np.column_stack((x*0, y/r, z/r))
    middle = (x > 22.56) & (x < 45.24)
    crown = middle & (r > 4.60+(x-22.55)*.0095)
    # Ease the tips of the pyramids. Keep a crisp break on the flanks, and
    # turn back both dividing grooves before the smooth flared collars.
    delta = np.where(crown, -.012, 0.)-.053*np.isclose(x, 22.4)-.042*np.isclose(x, 45.45)
    p += delta[:, None]*radial
    strength = np.where(crown, .29, np.where(middle, .046, 0.))[:, None]
    n = unit(normal*(1-strength)+radial*strength)
    # The plating grain follows the lathe, not the diagonal UV islands.
    from fabrication import mesh, join
    tri = data['indices'].reshape(-1, 3)
    u = (x-12)/35.4
    v = 1-(np.arctan2(y, -z)/(2*np.pi)) % 1
    end = (np.ptp(x[tri], axis=1) < .0001)
    def chart(faces, planar=False):
        take, f = np.unique(faces, return_inverse=True)
        f = f.reshape(-1, 3)
        if planar:
            axis = np.broadcast_to([0., 1., 0.], n[take].shape)
            return mesh(p[take], f, .5+p[take, 1:]/10.8, n[take], axis, np.sign(n[take, 0]))
        tex = np.column_stack((u[take], v[take]))
        part = mesh(p[take], f, tex, n[take], sign=1)
        gap = np.ptp(tex[f, 1], axis=1) > .5
        extra = split_vertices(part, gap, tex[:, 1] > .5)
        part['TEXCOORD_0'][extra, 1] -= 1
        used, ids = np.unique(part['indices'], return_inverse=True)
        return {k:val[used] for k, val in part.items() if k != 'indices'} | {'indices':ids.reshape(-1, 1)}
    return join(chart(tri[~end]), chart(tri[end], True))


def formed_shell(rings, printed=None, close=False):
    if close:
        rings = np.concatenate((rings, rings[:1]))
    data = tubing(rings, close)
    rows, n = rings.shape[:2]
    if printed:
        start, span = printed
        # The external, user-facing chart uses exactly the kit's axial mapping.
        points = data['POSITION'][:rows*(n+1)].reshape(rows, n+1, 3)*1000
        tex = data['TEXCOORD_0'][:rows*(n+1)].reshape(rows, n+1, 2)
        tex[:, :, 0] = (points[:, :, 0]-start)/span
        tex[:, :, 1] = 1-np.unwrap(np.arctan2(points[:, :, 1], -points[:, :, 2]), axis=1)/(2*np.pi)
        data['TANGENT'][:rows*(n+1), 3] = 1
        if not close:
            data['TEXCOORD_0'][rows*(n+1):, 1] *= -.07
        else:
            end = np.argmax(points[:, 0, 0])
            faces = data['indices'].reshape(-1, 3)
            row = np.arange(len(data['POSITION']))//(n+1)
            back = np.min(row[faces], axis=1) >= end
            new = split_vertices(data, back, row == end)
            chart = data['TEXCOORD_0']
            chart[(end+1)*(n+1):, 1] = -.02-.06*(1-chart[(end+1)*(n+1):, 1])
            chart[(end+1)*(n+1):rows*(n+1), 0] = np.repeat(np.linspace(.95, 0, rows-end-1), n+1)
            chart[new, 0] = 1
    return data


def hexagonal(name):
    click = name == 'Faceted shell'
    if click:
        from window_shells import CLICK
        outer, inner = CLICK
        profile = score(np.array(outer), 122.2, .178, .052)
        profile = np.vstack([profile, inner[::-1]])
        tool = 'click'
    else:
        fine = name.startswith('Fineliner')
        tool = 'fineliner' if fine else 'signpen'
        profile = np.array([(46.9,4.54), (47.12,4.729), (47.3,4.82), (51,4.85),
                            (72,4.85), (105,4.82), (126.4,4.76), (127,4.46)] if fine else
                           [(48.5,4.90), (48.75,5.08), (49.,5.18), (60,5.27),
                            (74,5.30), (104,5.18), (129,4.86), (129.6,4.55)])
        profile = score(profile, profile[-1, 0]-1.46, .218, .074)
    a = (np.arange(6)*2+1)*np.pi/6
    sweep = np.linspace(-np.pi/6, np.pi/6, 6)
    def yz(t):
        return np.stack((np.sin(t), -np.cos(t)), axis=-1)
    # Round a true six-flat section without a scallop at its corners.
    frac = .118 if click else .146
    section = (1-frac)*yz(a[:, None])+frac*yz(a[:, None]+sweep)
    section = np.roll(section.reshape(-1, 2), 1, axis=0)
    section = np.insert(section, 1, (section[0]+section[1])*.5, axis=0)
    section = np.roll(section, -1, axis=0)
    rings = []
    for x, r in profile:
        # Keep the under-clip ridge at the same height as the round model.
        k = 1.002 if click else (.983 if fine else .985)
        ring = section*r*k
        rings.append(np.column_stack((np.full(len(ring), x), ring)))
    return formed_shell(np.array(rings), PRINT[tool], click)


def fluted():
    profile = np.array([(15.,3.02), (15.4,3.234), (16.4,3.55), (19.,4.10), (21.5,4.32),
                        (25.,4.48), (30,4.574), (34.,4.62), (38.2,4.645), (41.,4.66),
                        (43.8,4.68), (44.2,4.45)])
    def grooves(x, a, r):
        envelope = np.sin(np.clip((x-19)/22, 0, 1)*np.pi)
        return r-.107*envelope*(.5+.5*np.cos(16*a))**1.4
    return turn(score(profile, 42.64, .226, .073), 64, warp=grooves)


def hair(name, contact, *, combed=False, foot=None):
    end = name.split()[-1]
    profiles = {
       'point': [.05,.14,.36,.78,1.38,1.97,2.55,2.99,3.24,3.30,3.12,2.72,2.29,1.97,1.935,2.02,2.10,2.12],
       'round': [.08,.216,.58,1.25,2.08,2.88,3.57,3.97,4.18,4.12,3.75,3.12,2.56,2.19,2.096,2.18,2.33,2.34],
       'fan': [.165,.42,.98,1.84,2.76,3.62,4.28,4.66,4.84,4.64,4.03,3.20,2.56,2.19,2.096,2.18,2.33,2.34]}
    # The kit scales hair length and radius independently. An inset shank
    # must pass the 25.60 mm seat at .8752 axial scale, yet stay behind the
    # smallest ferrule when the fan opens at 1.28 radial scale.
    samples = [0,.35,1.2,2.8,5,7.6,10.5,13.4,16,18.6,21.2,23.5,25,26.05,26.59,27.50,29.24,30.24]
    if end == 'round':
        samples[2:4] = [1.3,3.]
    if end == 'fan':
        samples[1:4] = [.45,1.5,3.2]
    x, r = (np.array(s)[:, None] for s in (samples, profiles[end]))
    if combed:
        # Interpolate only the exposed part. Keep the last circular rings
        # of the tenon at the exact stations used for the ferrule test.
        from scipy.interpolate import PchipInterpolator
        radius=PchipInterpolator(x[:,0],r[:,0])
        x=np.sort(np.r_[x[:,0],(x[:12,0]+x[1:13,0])*.5])[:,None]
        r=radius(x)
    count=136 if combed else 68
    a = np.arange(count)*2*np.pi/count
    # Irregular clumps taper into the wetted point and close to a round tenon.
    env = smooth(.18, 6., x)*(1-smooth(20., 25.56, x))
    offset = .038*np.sin(.16*x)+.016*np.sin(3*a+.26*x)
    grain = .017*np.sin(13*(a+offset))+.010*np.cos(21*a-.21*x)+.005*np.sin(29*a+.14*x)
    if combed:
        gather=a+offset+.011*np.cos(4*a-.27*x)
        valley=(.5+.5*np.cos(17*gather))**5
        grain=grain*.69-.012*valley+.0035*np.sin(38*gather)
    width = r*(1+env*grain)
    fan = (.127272727+.00873*smooth(0., 1.6, x))*(1-smooth(19.2, 25.6, x)) if end == 'fan' else 0
    y = width*(1-fan)*np.sin(a)+.045*env*np.sin(.17*x)
    z = -width*(1+fan)*np.cos(a)+.036*env*np.sin(.32*x)
    # Keep the existing two-dimensional contact footprint even on the
    # asymmetric fan, irrespective of how many angular samples are used.
    y[0] *= contact[0]/np.abs(y[0]).max()
    z[0] *= contact[1]/np.abs(z[0]).max()
    rings = np.stack(np.broadcast_arrays(x, y, z), axis=2)
    if combed:
        # Preserve each point of the old bearing and insert one point
        # on each straight edge. A denser curve would alter the footprint.
        assert foot is not None and foot.shape==(68,3)
        rings[0,::2]=foot
        rings[0,1::2]=(foot+np.roll(foot,-1,axis=0))*.5
    return formed_shell(rings, (0, 30.24))
