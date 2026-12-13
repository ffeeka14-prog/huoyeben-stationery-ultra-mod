"""Revolve the kit control rings. Keep the barrel print domain, optical axis
and mounting stations. Continuous charts on turned surfaces replace the small
per-polygon islands previously used outside the print domain.
"""
import numpy as np
from feed_geometry import unit, smooth
from fabrication import mesh, join


def trace(model, prim):
    """Recover the oriented generatrix of a revolved part across split UVs."""
    p = model.array(prim['attributes']['POSITION']).astype('f8')*1000
    angle = np.arctan2(p[:, 2], p[:, 1])
    xr = np.stack((p[:, 0], np.linalg.norm(p[:, 1:], axis=1)), axis=1)
    f = model.array(prim['indices']).reshape(-1, 3)
    f = f[(xr[f, 1] > .0001).all(1)]
    active = np.unique(f)
    a, ids = np.unique(xr[active].round(3), axis=0, return_inverse=True)
    label = np.full(len(p), -1)
    label[active] = ids.ravel()
    equal = label[f] == label[np.roll(f, -1, axis=1)]
    edges = {}
    for j in range(3):
        take = equal[:, j] & ~equal[:, (j+1) % 3]
        u, v, w = f[take].T[[j, (j+1) % 3, (j+2) % 3]]
        keep = np.sin(angle[v]-angle[u]) > 0
        for fr, to in zip(label[u[keep]], label[w[keep]]):
            assert edges.get(fr, to) == to
            edges[fr] = to
    closed = len(edges) == len(a)
    start = np.argmin(a[:, 0]*100-a[:, 1]) if closed else next(iter(set(edges)-set(edges.values())))
    order = []
    for _ in range(len(a)):
        assert start not in order and start is not None
        order.append(start)
        start = edges.get(start)
    sides = len(np.unique(p[active], axis=0))//len(a)
    assert 20 <= sides <= 160
    return a[order], closed, sides


def disk(x, r, sign, sides, print_surface=False, rim=None):
    a = 2*np.pi*np.arange(sides)/sides
    yz = r*np.column_stack((np.sin(a), -np.cos(a))) if rim is None else rim
    p = np.column_stack((np.full(sides+1, x), np.vstack((yz, [0., 0.]))))
    ids = np.arange(sides)
    tri = np.column_stack((ids, np.roll(ids, -1), np.full(sides, sides)))
    uv = .5+.48*p[:, 1:]/r
    if print_surface:
        uv[:, 1] = -.02-.06*uv[:, 1]
    normal = np.tile([sign, 0., 0.], (sides+1, 1))
    axis = np.tile([0., 1., 0.], (sides+1, 1))
    return mesh(p, tri[:, ::sign], uv, normal, axis, sign)


def turn(profile, sides, closed=False, printed=None, warp=None, inner_at=None):
    """Hard end plates, area-independent bevel normals and one optical seam."""
    xr = np.asarray(profile, dtype='f8')
    assert (xr[:, 1] > 0).all()
    if closed:
        xr = np.vstack([xr, xr[0]])
    count = len(xr)
    edge = unit(np.diff(xr, axis=0))
    assert np.min(np.linalg.norm(edge, axis=1)) > .999
    along = unit(np.vstack((edge[-1 if closed else 0], edge))+np.vstack((edge, edge[0 if closed else -1])))
    x, r = xr.T[:, :, None]
    a = np.broadcast_to(np.arange(sides)*(2*np.pi/sides), (count, sides))
    u, v = np.sin(a), -np.cos(a)
    if warp is not None:
        r = warp(x, a, r)
    p = np.stack(np.broadcast_arrays(x, r*u, r*v), axis=2)
    if warp is None:
        dx, dr = along.T[:, :, None]
        n = np.stack(np.broadcast_arrays(-dr, u*dx, v*dx), axis=2)
        tangent = np.stack(np.broadcast_arrays(dx, u*dr, v*dr), axis=2)
    else:
        d = unit(np.diff(p, axis=0))
        tangent = unit(np.concatenate([d[:1], d])+np.concatenate([d, d[-1:]]))
        around = np.roll(p, -1, 1)-np.roll(p, 1, 1)
        n = unit(np.cross(around, tangent))
    # Duplicate one seam only. At a closed loop the last section repeats its
    # position and normal but receives a different longitudinal coordinate.
    ui = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xr, axis=0), axis=1))]
    ui /= ui[-1]
    vi = np.linspace(1., 0., sides+1)
    idx = np.arange((count-1)*(sides+1)).reshape(-1, sides+1)[:, :-1].ravel()
    faces = np.vstack((np.column_stack((idx, idx+1, idx+sides+1)),
                       np.column_stack((idx+1, idx+sides+2, idx+sides+1))))
    def seam(arr):
        return np.concatenate([arr, arr[:, :1]], axis=1).reshape(-1, 3)
    tex = np.stack(np.broadcast_arrays(ui[:, None], vi), axis=2).reshape(-1, 2)
    points, normals, tangents = (seam(field) for field in (p, n, tangent))
    if printed:
        start, span = printed
        # The axial decal participates only on the outside of a body.
        tex[:, 0] = (points[:, 0]-start)/span
        if inner_at is not None:
            inside = np.min(faces//(sides+1), axis=1) >= inner_at
            take = np.unique(faces[inside])
            m = np.full(len(points), -1)
            m[take] = np.arange(len(take))+len(points)
            faces[inside] = m[faces[inside]]
            interior = tex[take].copy()
            interior[:, 0] = ui[take//(sides+1)]
            interior[:, 1] = -.08+.06*interior[:, 1]
            tex = np.vstack([tex, interior])
            points, normals, tangents = [np.vstack([v, v[take]]) for v in (points, normals, tangents)]
            select, ids = np.unique(faces, return_inverse=True)
            points, normals, tangents, tex = [v[select] for v in (points, normals, tangents, tex)]
            faces = ids.reshape(-1, 3)
    core = mesh(points, faces, tex, normals, tangents, 1)
    if closed:
        return core
    caps = [disk(xr[i, 0], xr[i, 1], sign, sides, bool(printed), p[i, :, 1:]) for i, sign in ((0, -1), (-1, 1))]
    return join(core, *caps)


def profile_edit(a, entries):
    """Entries are (x, radial change relative to the stock), on the outer pass."""
    if not entries:
        return a
    x, delta = np.asarray(entries).T
    assert (np.diff(x) > 0).all()
    main = a[np.argmin(a[:, 0]):np.argmax(a[:, 0])+1]
    assert x.min() >= main[0, 0] and x.max() <= main[-1, 0]
    start, end = np.argmin(a[:, 0]), np.argmax(a[:, 0])
    new = np.column_stack([x, np.interp(x, main[:, 0], main[:, 1])+delta])
    keep = (main[:, 0] < x[0]-.0001) | (main[:, 0] > x[-1]+.0001)
    middle = np.vstack((main[keep], new))
    return np.vstack((a[:start], middle[np.argsort(middle[:, 0])], a[end+1:]))


def score(a, x, half, depth):
    # Diamond-tool cut with a very small flat bottom and relieved flanks.
    return profile_edit(a, [(x+half*t, depth*v) for t, v in
                            [(-1, 0), (-.55, -.13), (-.13, -.97), (.13, -.97), (.55, -.13), (1, 0)]])
