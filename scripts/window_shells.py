"""True capsule inspection ports with continuous inside and outside chamfers."""
import numpy as np
from fabrication import Shell

# Control rings follow the original lathe, including both mechanical seats.
FACET = (
    [(49, 5.48), (49.06, 5.617), (49.19, 5.748), (49.41, 5.849),
     (49.87, 5.932), (50.36, 5.95), (70, 6.02), (84, 6.019), (99, 5.99),
     (113, 5.779), (118, 5.62), (126.55, 5.234), (127.10, 5.190), (127.62, 5.090),
     (128, 4.93), (128.21, 4.74), (128.31, 4.59), (128.35, 4.44)],
    [(49, 5.10), (49.026, 4.951), (49.12, 4.72), (70, 4.80), (126.7, 4.15),
     (127.85, 3.45), (128.22, 3.50), (128.335, 3.582), (128.35, 3.64)])
CLICK = (
    [(47, 4.58), (47.08, 4.86), (47.35, 5.08), (47.73, 5.228), (48.25, 5.30),
     (60, 5.34), (79, 5.258), (104, 5.05), (120, 4.84), (125.16, 4.651),
     (125.4, 4.62), (125.77, 4.52), (125.92, 4.44), (125.985, 4.355), (126, 4.32)],
    [(47, 4.42), (47.031, 4.32), (47.12, 4.24), (66, 4.43), (112, 4.09),
     (125.4, 3.39), (125.85, 3.42), (125.97, 3.515), (126, 3.56)])


def shell(facet, *, polished=False):
    profiles = FACET if facet else CLICK
    sides = 80 if facet else 64
    half = 8 if facet else 7
    left, right, radius = (56., 68., 1.7) if facet else (97.2, 113.2, 1.38)
    start, span = (49, 79.35) if facet else (47, 79)
    offset = 0 if facet else .52
    centres = [sides//4, 3*sides//4] if facet else [0, sides//2]
    step = 2*np.pi/sides
    extra = radius+(.72 if facet else .78)
    rows = np.array([left-extra, left-radius, left-.80, left, .74*left+.26*right,
                     (left+right)*.5, .26*left+.74*right, right, right+.8, right+radius, right+extra])
    shell = Shell()

    def section(x, interior, angle, depth=0):
        xp, rp = np.array(profiles[interior]).T
        r = np.interp(x, xp, rp)
        y, z = np.sin(angle)*r, -np.cos(angle)*r
        if facet:
            limit = .91*r
            amount = np.clip((np.abs(y)-limit+.148)/.296, 0, 1)
            y = np.sign(y)*(np.abs(y)-.148*amount**2)
            y -= depth*np.sign(y)
        else:
            z -= depth*np.sign(z)
        return np.column_stack((np.broadcast_to(x, y.shape), y, z))

    outer = []
    omit = [(c+i) % sides for c in centres for i in range(-half, half)]
    for inside in (0, 1):
        axis = [x for x, _ in profiles[inside] if x < rows[0]]
        base = len(axis)
        axis += list(rows)+[x for x, _ in profiles[inside] if x > rows[-1]]
        rings = [shell.ring(section(x, inside, np.arange(sides)*step)) for x in axis]
        for j, (a, b) in enumerate(zip(rings, rings[1:])):
            shell.bridge(a, b, chart=inside, turn=inside, omit=omit if base <= j < base+len(rows)-1 else ())
        outer.append((rings[0], rings[-1], np.array(rings[base:base+len(rows)])))
    shell.bridge(outer[1][0], outer[0][0], chart=1)
    shell.bridge(outer[0][1], outer[1][1], chart=1)
    # A rectangle in the cylindrical chart is projected along rays from the
    # centreline of each slot. This eliminates boolean slivers at both ends.
    border = [(i, -half) for i in range(len(rows)-1)]
    border += [(len(rows)-1, j) for j in range(-half, half)]
    border += [(i, half) for i in range(len(rows)-1, 0, -1)]
    border += [(0, j) for j in range(half, -half, -1)]
    i, j = np.array(border).T
    for side, c in enumerate(centres):
        shift = offset*(1-2*side)
        s = 4.74*np.sin(j*step)-shift
        cx = np.clip(rows[i], left, right)
        dx = rows[i]-cx
        length = np.hypot(s, dx)
        paths = []
        for inside in (0, 1):
            xp, rp = np.array(profiles[inside]).T
            path = [outer[inside][2][i, (j+c) % sides]]
            # Keep the outside print cutout unchanged. The polishing
            # wheel rounds the inner step into the through wall only.
            edge=[(.108,0),(.057,.010),(.016,.047),(0,.098)]
            if polished:
                edge=[*edge[:2],(.031,.023),(.012,.045),(.003,.074),(0,.111),(.001,.151)]
            for pad, bite in edge:
                x = cx+(radius+pad)*dx/length
                lateral = shift+(radius+pad)*s/length
                theta = c*step+np.arcsin(lateral/np.interp(x, xp, rp))
                path.append(shell.ring(section(x, inside, theta, bite*(1-2*inside))))
            paths.append(path)
        path = paths[0]+paths[1][::-1]
        for k, (a, b) in enumerate(zip(path, path[1:])):
            shell.bridge(a, b, chart=int(k > 1), turn=True)
    return shell.export(start, span)
