"""Small indexed mesh utilities for machined surfaces. Input units are mm."""
import numpy as np
from feed_geometry import unit


def frames(p, faces, normal=None, axis=None, handedness=-1):
    if normal is None:
        a, b, c = p[faces].transpose(1, 0, 2)
        n = unit(np.cross(b-a, c-a))
        normal = np.zeros_like(p, dtype='f8')
        for i in range(3):
            u, v = unit(b-a), unit(c-a)
            angle = np.arctan2(np.linalg.norm(np.cross(u, v), axis=1), (u*v).sum(1))
            np.add.at(normal, faces[:, i], n*angle[:, None])
            a, b, c = b, c, a
    normal = unit(normal)
    axis = np.broadcast_to([1., 0, 0], p.shape) if axis is None else axis
    t = axis-normal*(normal*axis).sum(1, keepdims=True)
    mask = np.linalg.norm(t, axis=1) < 1.e-7
    t[mask] = np.eye(3)[np.argmin(np.abs(normal[mask]), axis=1)]
    t = unit(t-normal*(normal*t).sum(1, keepdims=True))
    return normal, np.column_stack((t, np.broadcast_to(handedness, len(p))))


def mesh(p, f, uv, n=None, axis=None, sign=-1):
    n, t = frames(p, f, n, axis, sign)
    return dict(POSITION=p*.001, NORMAL=n, TEXCOORD_0=uv, TANGENT=t, indices=f.reshape(-1, 1))


def unpack(model, prim):
    return {k:model.array(i).astype('f8') for k, i in prim['attributes'].items()} | {
        'indices': model.array(prim['indices']).astype('i8')}


def join(*components):
    result = {}
    starts = np.cumsum([0]+[len(c['POSITION']) for c in components[:-1]])
    for key in components[0]:
        result[key] = np.vstack([c[key]+(i if key == 'indices' else 0)
                                 for i, c in zip(starts, components, strict=True)])
    return result


class Shell:
    """Manifold ring sweeps with seam splitting only in texture space."""
    def __init__(self):
        self.p = []
        self.f = []
        self.chart = []

    def ring(self, xyz):
        first = len(self.p)
        self.p.extend(xyz)
        return np.arange(first, len(self.p))

    def bridge(self, a, b, chart=0, turn=False, omit=()):
        before = len(self.f)
        keep = np.ones(len(a), dtype=bool)
        keep[list(omit)] = False
        i = np.flatnonzero(keep)
        j = (i+1) % len(a)
        assert len(a) == len(b)
        if turn:
            i, j = j, i
        self.f.extend(np.column_stack((a[i], a[j], b[i])))
        self.f.extend(np.column_stack((a[j], b[j], b[i])))
        self.chart.extend([chart]*(len(self.f)-before))

    def export(self, start, span):
        p, f = np.array(self.p), np.array(self.f)
        n, _ = frames(p, f)
        # Match the kit's right-handed glTF V and its wrapped Blender seam.
        uv = np.column_stack(((p[:, 0]-start)/span,
                              1-(np.arctan2(p[:, 1], -p[:, 2])/(2*np.pi)) % 1))
        v = uv[f, 1]
        seam = (np.ptp(v, axis=1)[:, None] > .5) & (v > .5)
        labels = (f+len(p)*(seam.astype(int)+2*np.array(self.chart)[:, None])).ravel()
        unique, ids = np.unique(labels, return_inverse=True)
        origin = unique % len(p)
        coords = uv[origin].copy()
        coords[:, 1] -= (unique//len(p)) % 2
        inside = unique >= 2*len(p)
        # Reserve the original negative band for the return, liner and rim.
        coords[inside, 1] = -.02-.06*(1-coords[inside, 1])
        return mesh(p[origin], ids.reshape(-1, 3), coords, n[origin], sign=1)


def split_vertices(data, mask, select):
    """Split only the chart boundary, preserving welded positions and shading."""
    faces = data['indices'].reshape(-1, 3)
    targets = faces[mask]
    which = select[targets]
    use, ids = np.unique(targets[which], return_inverse=True)
    first = len(data['POSITION'])
    for k in data.keys()-{'indices'}:
        data[k] = np.concatenate((data[k], data[k][use]))
    targets[which] = first+ids.ravel()
    faces[mask] = targets
    return slice(first, None)


def loft(rings):
    """Share the old end plate triangulator, but unwrap the longitudinal join."""
    from feed_geometry import loft as base
    data = base(rings)
    f = data['indices'].reshape(-1, 3)
    uv = data['TEXCOORD_0']
    end = rings.shape[0]*rings.shape[1]
    wall = np.max(f, axis=1) < end
    cut = wall & (np.ptp(uv[f, 1], axis=1) > .5)
    extra = split_vertices(data, cut, uv[:, 1] < .5)
    data['TEXCOORD_0'][extra, 1] += 1
    return data
