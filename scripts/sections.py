"""Section and ray queries on the actual triangulated kit. Coordinates in mm."""
import numpy as np


def objects(model):
    for node in model.doc['nodes']:
        mesh = model.doc['meshes'][node['mesh']]
        primitive, = mesh['primitives']
        yield node, mesh, primitive


def surfaces(model):
    for node, mesh, primitive in objects(model):
        e = node['extras']
        if e['module'] not in ('nib', 'feed'):
            continue
        family = e['nibFamily']
        kind = next((k for k in ('nibFace', 'contact', 'overfeed', 'inkMeniscus') if e.get(k)), 'feed')
        option = e.get('nibOption', e.get('feedOption'))
        for name, pose in zip([family] + mesh.get('extras', {}).get('targetNames', []),
                              [{}] + primitive.get('targets', []), strict=True):
            p = model.array(primitive['attributes']['POSITION']).astype('f8')
            if pose:
                p += model.array(pose['POSITION'])
            yield (family, kind, option, name), Surface(p*1000, model.array(primitive['indices']))


class Surface:
    """Cuts are made on original triangles including bore, sidewalls and UV seams."""

    def __init__(self, p, faces):
        self.p = p
        self.tri = p[faces.reshape(-1, 3)]
        self.lo = self.tri[:, :, 0].min(1)
        self.hi = self.tri[:, :, 0].max(1)

    def cut(self, x):
        """Segment endpoints (z, y), one pair per intersected triangle."""
        t = self.tri[(self.lo <= x) & (self.hi > x)]
        if not len(t):
            return np.empty((0, 2, 2))
        u = np.roll(t, -1, axis=1)
        edges = (t[:, :, 0] <= x) != (u[:, :, 0] <= x)
        a, b = t[edges], u[edges]
        points = a + (b-a)*((x-a[:, 0]) / (b[:, 0]-a[:, 0]))[:, None]
        return points[:, :0:-1].reshape(-1, 2, 2)

    @staticmethod
    def heights(chords, z, upper=False):
        a, b = chords[:, 0], chords[:, 1]
        run = b[:, 0] - a[:, 0]
        u = (np.asarray(z)[:, None] - a[:, 0]) / np.where(run == 0, np.inf, run)
        hit = (run != 0) & (u >= -1.e-9) & (u <= 1.+1.e-9)
        y = a[:, 1] + (b[:, 1] - a[:, 1])*u
        if upper:
            return np.max(y, axis=1, initial=-np.inf, where=hit)
        return np.min(y, axis=1, initial=np.inf, where=hit)

    def profile(self, x, z, upper=False):
        return np.stack([self.heights(self.cut(xx), zz, upper) for xx, zz in zip(x, z, strict=True)])
