"""Fair the pad longitudinally, retaining every original welding section,
slit width and x=0 contact vertex of each of the 21 nib assemblies.
"""
import numpy as np
from feed_geometry import unit, plate_faces
from fabrication import mesh, join


def lap(points, side):
    # The median bar is a full chisel. Each outer pellet has a flat slit face.
    x = np.unique(points[:, 0])
    rows = []
    for value in x:
        ring = points[points[:, 0] == value]
        if side:
            ring = ring[np.argsort(ring[:, 1])[::-side]]
        else:
            c = ring.mean(0)
            angle = np.arctan2(ring[:, 2]-c[2], ring[:, 1]-c[1])
            ring = ring[np.argsort((angle+.01) % (2*np.pi))]
        rows.append(ring)
    p = np.stack(rows)
    assert p.shape[:2] == (10, 39 if side else 76)
    # Chord-length interpolation protects the rounded nose at a steep tangent.
    dist = np.r_[0., np.linalg.norm(np.diff(p, axis=0), axis=2).mean(1).cumsum()]
    slope = np.gradient(p, dist, axis=0)
    refined = []
    for i, row in enumerate(p[:-1]):
        refined.append(row)
        if i in (0, 1, 3):
            refined.append(.5*(row+p[i+1])+.125*(dist[i+1]-dist[i])*(slope[i]-slope[i+1]))
    p = np.stack(refined+[p[-1]])
    count, sides, _ = p.shape
    t = unit(np.gradient(p, axis=0))
    around = unit(np.roll(p, -1, 1)-np.roll(p, 1, 1))
    if side:
        around[:, 0] = unit(p[:, 1]-p[:, 0])
        around[:, -1] = unit(p[:, -1]-p[:, -2])
    n = unit(np.cross(around, t))
    tangents = unit(t-n*np.sum(t*n, axis=2, keepdims=True))
    u = p[:, :, 0]/x[-1]
    v = np.broadcast_to(np.linspace(0, 1, sides), u.shape)
    uv = np.stack((u, v), axis=2)
    result = []

    def strip(p, n, tangent, uv, loop):
        cols = p.shape[1]
        a = np.arange((count-1)*cols).reshape(-1, cols)
        b = np.roll(a, -1, 1)
        if not loop:
            a, b = a[:, :-1], b[:, :-1]
        a, b = a.ravel(), b.ravel()
        triangles = np.vstack([np.column_stack((a,b,a+cols)), np.column_stack((b,b+cols,a+cols))])
        result.append(mesh(p.reshape(-1, 3), triangles, uv.reshape(-1, 2), n.reshape(-1, 3),
                           tangent.reshape(-1, 3)))
    if side:
        strip(p, n, tangents, uv, False)
    else:
        # Keep the music crossbar seamless without interpolating 1 -> 0
        # through the entire polishing texture on its last facet.
        def close(a):
            return np.concatenate([a, a[:, :1]], axis=1)
        mid_uv = close(uv)
        mid_uv[:, :, 1] = np.linspace(0, 1, sides+1)
        strip(close(p), close(n), close(tangents), mid_uv, False)
    if side:
        wall = p[:, [-1, 0]]
        strip(wall, np.broadcast_to([0, 0, -side], wall.shape), t[:, [-1, 0]], uv[:, [0, -1]], False)
    for i, sign in ((0, -1), (-1, 1)):
        pts = p[i]
        tri = plate_faces(pts[:, 1:])
        coords = .5+.85*(pts[:, 1:]-pts[:, 1:].mean(0))/np.ptp(pts[:, 1:], axis=0).max()
        result.append(mesh(pts, tri[:, ::sign], coords))
    return join(*result)


def polish_pads(model, k, music):
    points = np.unique(model.array(k['attributes']['POSITION']).astype('f8')*1000, axis=0)
    label = np.sign(points[:, 2])
    if music:
        label[np.abs(points[:, 2]) < .385] = 0
    return join(*[lap(points[label == side], int(side)) for side in np.unique(label)])
