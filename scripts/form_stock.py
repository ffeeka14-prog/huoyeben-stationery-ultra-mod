"""Form a common saddle for the four interchangeable classic shoulder dies.

All deformations are in local mm. Preserve the cut of each vent, x coordinates
and UV islands. Only form the free edge once the upper and lower surfaces agree.
"""
import numpy as np
from sculpt_nibs import DIES, smooth, unit, reconcile_rim, fair_vent


def deform(points, normals, tangent, transform):
    # Work in the welded coordinate domain. A point on a UV seam must have
    # exactly one image even when it is on a different material island.
    p, ids = np.unique(points, axis=0, return_inverse=True)
    ids = ids.ravel()
    eps = 2.e-5
    jac = np.stack([(transform(p+d)-transform(p-d))/(2*eps) for d in eps*np.eye(3)], axis=2)
    assert np.min(np.linalg.det(jac)) > .08
    j = jac[ids]
    n = unit(np.linalg.solve(j.transpose(0, 2, 1), normals[:, :, None])[:, :, 0])
    t = None
    if tangent is not None:
        direction = (j @ tangent[:, :3, None])[:, :, 0]
        t = np.column_stack((unit(direction-n*(direction*n).sum(1, keepdims=True)), tangent[:, 3]))
    return transform(p)[ids], n, t


def die(x, z, dimensions):
    pivot, radius, heel, depth, seat = dimensions[:5]
    t = np.clip((x-pivot)/(15.7-pivot), 0, 1)
    r = radius-(radius-heel)*(.68*smooth(0, .90, t)+.32*smooth(0, 1, t))
    h = .018+.112*x+depth+(seat-depth)*smooth(0, 1, t)-.15
    a = z/r
    return h*(.64*a*a+.36*a**4), h*(1.28*a+1.44*a**3)/r, r


# Width of the neutral plane at the shoulder and tang, side draft, depth at
# the crease and tang. The four classic dies share a mandrel at the heel.
FORMERS = {
    'classic': (3.062, 2.532, .143, 1.24, 1.126),
    'falcon': (3.02, 2.55, .180, 1.13, 1.055),
    'century': (2.736, 2.175, .167, 1.08, .952),
    'crescent': (2.910, 2.47, .196, 1.14, 1.10),
    'music': (3.112, 2.58, .172, 1.23, 1.096),
    'emperor': (3.148, 2.647, .163, 1.257, 1.13),
    'industrial': (2.56, 2.19, .151, 1.00, .965)
}


def form(p, name):
    """Press a convex crown, tight bend and ruled side into the same stock.

    Convert depth in the old blank back to signed normal stock thickness.
    On a steep face this puts the gauge across the wall, not along its height.
    """
    x, y, z = p.T
    drop, slope, radius = die(x, z, DIES[name])
    crown = .018+.112*x-.071
    amount = smooth(3.28, 6.43, x)*(1-smooth(15.85, 17.22, x))
    gauge = (y-crown+drop)/np.sqrt(1+slope**2)
    width, tail, draft, depth, seat = FORMERS.get(name, FORMERS['classic'])
    b = smooth(7.92, 15.58, x)
    w = width+(tail-width)*(.55*b+.45*np.clip((x-7.82)/7.65, 0, 1))
    # Small changes to the press at the shoulders preserve the 21K and 15
    # profiles, without leaving their dark feed standing away from the back.
    height = crown+depth+(seat-depth)*b-.071
    q = np.abs(z)/radius
    v = .765*q**2+.235*q**4
    dv = 1.53*q+.94*q**3
    # A Hermite bend ends tangent to the flat return. The top dies flow past
    # the slit before the shoulder is trimmed, as on a stamped sheet.
    a, c = .612, .847
    pitch = 1.238
    k = (q-a)/(c-a)
    v1 = .765*c*c+.235*c**4
    left, dl = pitch*w*a, pitch*w
    right = w-draft*height*(1-v1)
    dr = draft*height*(1.53*c+.94*c**3)
    bend = left+(right-left)*k*k*(3-2*k)+(c-a)*k*(1-k)*((1-k)*dl-k*dr)
    rate = (right-left)*6*k*(1-k)/(c-a)+dl*(1-4*k+3*k*k)+dr*k*(3*k-2)
    rim = np.where(q < a, pitch*w*q, np.where(q < c, bend, w-draft*height*(1-v)))
    dz = np.where(q < a, dl, np.where(q < c, rate, draft*height*dv))
    dy = height*dv
    norm = np.hypot(dz, dy)
    level = crown-height*v+gauge*dz/norm
    lateral = np.sign(z)*(rim+gauge*dy/norm)
    return np.column_stack((x, y+amount*(level-y), z+amount*(lateral-z)))


def reservoir(blade):
    """Press the raised reservoir strip and both wings in the same die.
    Densify only the transverse turn so a coarse diagonal cannot cut across it.
    """
    from fabrication import loft
    from sculpt_nibs import spline
    xp = [2.426, 2.44, 2.50, 2.61, 2.79, 3.08, 3.57, 5.18, 7.57, 9.29, 9.71,
          10.085, 10.465, 10.848, 11.234, 11.621, 12.01, 12.399, 12.79, 13.17,
          13.55, 13.99, 14.52, 15.15, 15.8, 16.45]
    zp = [.147, .220, .303, .406, .513, .620, .65, .720, .775, .788, .855,
          1.093, 1.632, 2.361, 3.116, 3.35, 3.30, 3.05, 2.285, 1.582,
          1.051, .778, .701, .680, .660, .640]
    x = np.concatenate([np.linspace(a, b, int(np.ceil((b-a)/(.119 if 9.71 <= a < 13.55 else .55))),
                                     endpoint=False) for a, b in zip(xp, xp[1:])]+[[xp[-1]]])
    w = spline(x, xp, zp)
    # The leading edge is turned under. The clasp retains a clear central arch.
    width = np.minimum(w, die(x, 0*x, DIES['emperor'])[2]*1.006)
    bevel = .031
    u = np.linspace(-1, 1, 31)
    u = u*(1.34-.34*u*u)
    z = (width[:, None]-bevel)*u
    edge = width[:, None]+np.array([-.011, 0., 0., -.011])
    zz = np.hstack((z, edge, -z, -edge))
    f = np.tile(np.r_[np.ones(len(u)), [.927, .752, .248, .073],
                      np.zeros(len(u)), [.073, .248, .752, .927]], (len(x), 1))
    xx = np.broadcast_to(x[:, None], zz.shape)
    sag, slope, _ = die(xx, zz, DIES['emperor'])
    gauge = np.sqrt(1+slope**2)
    face = .018+.112*xx-sag+.071*(gauge-1)
    # Follow the true lip of the original stock before and after the bend.
    for i, t in enumerate(x):
        if t < 3.6 or t > 15.74:
            chord = blade.cut(t)
            q = np.abs(zz[i])
            face[i] = blade.heights(chord, np.maximum(q, .079), upper=True)
            assert np.isfinite(face[i]).all()
    gap = (.007+.036*smooth(2.94, 5.3, xx)*(1-smooth(8.7, 10.73, xx))
           +.010*smooth(9.4, 10.1, xx)*(1-smooth(13.45, 14.36, xx))
           +.017*smooth(1.37, 2.46, np.abs(zz)))
    thick = .128-.027*(1-smooth(2.426, 2.54, xx))
    yy = face+gauge*(gap+f*thick)
    sheet = np.stack((xx, yy, zz), axis=-1)
    return loft(form(sheet.reshape(-1, 3), 'emperor').reshape(sheet.shape))


def fold_tabs(model):
    from sections import surfaces, objects
    from kit_buffers import replace
    blades = {option:s for (family, kind, option, _), s in surfaces(model)
              if family == 'emperor' and kind == 'nibFace'}
    replace(model, {node['name']:reservoir(blades[node['extras']['nibOption']])
                    for node, _, _ in objects(model) if node['extras'].get('overfeed')})


def form_stock(model):
    fold_tabs(model)
    for e, primitive, names in model.blades():
        if e.get('overfeed'):
            continue
        attrs = primitive['attributes']
        options = [e['nibFamily']]+names
        variants = [{}]+primitive.get('targets', [])
        for i, (name, variant) in enumerate(zip(options, variants, strict=True)):
            def posed(k):
                return model.array(attrs[k]).astype('f8')+(model.array(variant[k]) if variant else 0)
            p, n = posed('POSITION')*1000, posed('NORMAL')
            t = None if i else posed('TANGENT')
            transform = lambda a: form(a, name)
            pp, nn, tt = deform(p, n, t, transform)
            if name == "century":
                pp *= .001
                fair_vent(pp, nn, model.array(primitive["indices"]).reshape(-1, 3))
                pp *= 1000
            reconcile_rim(pp, nn, model.array(primitive["indices"]).reshape(-1, 3), tt)
            if not i:
                original = p, n
                base = pp, nn, tt
            else:
                moved = (p[:, 0] > 2.05) & (p[:, 0] < 17.22)
                model.store(variant['POSITION'], (pp-base[0])*.001, moved)
                model.store(variant['NORMAL'], nn-base[1], moved)
        p, n = original
        moved = (p[:, 0] > 2.05) & (p[:, 0] < 17.22)
        for k, values in zip(('POSITION', 'NORMAL', 'TANGENT'), (base[0]*.001, base[1], base[2])):
            model.store(attrs[k], values, moved)
