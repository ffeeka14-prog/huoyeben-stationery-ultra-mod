"""Bevelled marker mouldings and a continuous path through the tape dispenser."""
import numpy as np
from fabrication import join
from feed_geometry import unit, smooth
from machining import PRINT
from shaped_stock import formed_shell
from turning import turn
from springs import tubing


def oval(y, z, radius, crown=.012):
    # Four circular bends with tangent flats and a subtle parting crown.
    a = np.arange(4)[:, None]*np.pi/2
    t = a+np.linspace(0, np.pi/2, 6)
    q = np.stack((np.sign(np.sin(a+.71))*(y-radius)+np.sin(t)*radius,
                  -np.sign(np.cos(a+.71))*(z-radius)-np.cos(t)*radius), axis=2)
    centres = .5*(np.roll(q[:, -1], 1, axis=0)+q[:, 0])
    centres += crown*unit(centres)
    return np.concatenate([centres[:, None], q], axis=1).reshape(-1, 2)


def shape(x, y, z, r):
    section = oval(y, z, r, 0. if x == 0 else .012)
    return np.column_stack((np.full(len(section), x), section))


MOULDS = {
    'Highlighter collar': [(8.6,1.58,3.15,.75), (8.76,1.69,3.31,.82), (9.4,1.85,3.45,.9),
        (10.05,1.925,3.546,.94), (10.22,1.86,3.479,.92), (10.38,1.958,3.589,.98),
        (15.5,2.45,4.25,1.35), (20.1,3.023,5.062,1.78), (20.5,3.05,5.10,1.8)],
    'Highlighter grip': [(20.2,3.018,5.05,1.78), (20.51,3.12,5.203,1.83),
        (24,3.55,5.95,2.15), (28.2,3.856,6.51,2.42), (32,4.10,6.85,2.55),
        (37.56,4.315,7.223,2.72), (37.74,4.241,7.156,2.69), (37.96,4.321,7.232,2.73),
        (39.6,4.35,7.28,2.75)],
    'Highlighter ring': [(39.4,4.32,7.24,2.72), (39.64,4.463,7.43,2.79),
        (39.88,4.526,7.514,2.86), (40.14,4.537,7.525,2.86), (40.39,4.464,7.45,2.79),
        (40.55,4.494,7.48,2.81), (43,4.494,7.48,2.81), (43.21,4.468,7.45,2.79),
        (43.43,4.53,7.52,2.86), (43.72,4.5,7.48,2.83), (44.2,4.36,7.28,2.75)],
    'Highlighter body': [(44,4.38,7.32,2.76), (44.47,4.45,7.439,2.82),
        (45.2,4.48,7.48,2.85), (60,4.512,7.54,2.87), (80,4.52,7.55,2.88),
        (104,4.487,7.512,2.835), (116.15,4.44,7.42,2.80),
        (116.56,4.414,7.386,2.78), (117.06,4.431,7.405,2.797), (118,4.25,7.16,2.66)],
    'Highlighter cap': [(117.8,4.26,7.18,2.68), (118.14,4.42,7.389,2.79),
        (118.6,4.46,7.46,2.82), (119.24,4.472,7.468,2.83),
        (119.46,4.376,7.371,2.78), (119.68,4.469,7.465,2.82),
        (131.5,4.34,7.28,2.72), (132.5,4.16,7.09,2.61), (133.2,3.85,6.65,2.40),
        (133.74,3.41,6.03,2.12), (133.95,3.08,5.62,1.90), (134,2.95,5.4,1.8)],
    'Tape roller nose': [(0,2.25,.55,.26), (.115,2.285,.742,.34), (.42,2.36,.891,.38),
        (1.4,2.48,1.15,.42), (6.2,2.85,2.45,.75), (13.5,3.40,4.20,1.15)],
    'Tape tip guard': [(11.5,3.7,4.25,1.30), (11.89,3.89,4.56,1.41), (14,4.2,5.45,1.65),
        (14.84,4.413,5.94,1.82), (15.09,4.348,5.95,1.77), (15.41,4.514,6.24,1.85),
        (16.71,4.797,6.99,2.045), (17.5,4.85,7.20,2.15)]
}


def chisel():
    # Keep the cut plane at x=0 on the leading corner. The rolled edge is
    # confined to the felt, leaving a broad, flat writing face.
    rings = []
    for t, f in [(0,.9), (.005,.915), (.017,.934), (.038,.95), (.19,.987),
                 (.51,1.025), (.83,1.05), (1.,1.06)]:
        yz = oval(.92, 2.45, .38, 0.)
        x = (yz[:, 1].max()-yz[:, 1])*.68*(1-t)+9.2*t
        rings.append(np.column_stack((x, yz*f)))
    return formed_shell(np.array(rings))


def cover_row(x, delta=0.):
    u = (x-16.5)/81
    if u < .45:
        t = u/.45
        z = 7+10.6*np.sin(t*np.pi/2)
        y = 4.9+2*np.sin(t*np.pi/2)
        centre = .5*t
    else:
        t = (u-.45)/.55
        z = 17.6*np.cos(t*np.pi/2*.92)**.78
        y = 6.9*np.cos(t*np.pi/2*.85)**.52
        centre = .5-1.6*t
    p = shape(x, y+delta, z+delta, min(z*.62, y*.82)+delta)
    p[:, 2] -= centre
    return p


def cover(trim):
    if not trim:
        x = [16.5,16.98,18.3,20,24,28,32,37,42,46,48,50,52,54,56,60,65,70,75,79,
             82.4,85.6,88.5,91,93.5,95.3,96.2,96.87,97.25,97.4]
        return formed_shell(np.stack([cover_row(t) for t in x]))
    # A thin open bezel leaves the winding and centre spindle visible.
    bands = []
    for start in [48., 55.06]:
        profile = [(0,-.074), (.052,.081), (.138,.147), (.25,.16), (.68,.16),
                   (.82,.133), (.901,.057), (.94,-.074), (.94,-.139), (0,-.139)]
        rings = [cover_row(start+dx, delta) for dx, delta in profile]
        bands.append(formed_shell(np.array(rings), close=True))
    return join(*bands)


def drum(x, z, radius, bore, half, teeth=0, winding=False, detail=False):
    lip = min(.154, (radius-bore)*.17)
    if teeth:
        outline = [(-half,radius-.16),(-half+.071,radius),(-half+.29,radius),
                   (-half+.38,radius-.03),(-half+.44,radius-.113),
                   (half-.44,radius-.113),(half-.38,radius-.03),(half-.29,radius),
                   (half-.071,radius),(half,radius-.16)]
        count = teeth*(8 if detail else 5)
    else:
        outline = [(-half,radius-lip),(-half+.046,radius-.045),(-half+lip,radius),
                   (half-lip,radius),(half-.046,radius-.045),(half,radius-lip)]
        count = (80 if winding else 40) if detail else (44 if winding else 24)
    # Recessed boss and visible winding lines on each face.
    inside = [(half-.04, bore+lip), (half-lip, bore)]
    if winding:
        inside = [(half,radius-.28)]
        for rad in ((11.93,11.38,10.76,10.08,9.33,8.52,7.63,6.65) if detail else (11., 9.18, 7.24)):
            inside.extend([(half, rad+.089), (half-.052, rad), (half, rad-.089)])
        inside.extend([(half, bore+.26), (half-.045, bore+.109), (half-.12, bore)])
    elif teeth:
        inside = [(half, radius-.436), (half-.091, radius-.55),
                  (half-.161, radius-.64), (half-.161, bore+.62),
                  (half-.052, bore+.51), (half, bore+.40), (half, bore+.16), (half-.143, bore)]
    outline += inside+[(-xx, rr) for xx, rr in inside[::-1]]
    def tooth(ax, angle, r):
        wave = smooth(-.79, .344, np.cos(teeth*angle))
        return r+wave*(.31 if teeth == 10 else 1.01)*smooth(half-.422, half-.283, np.abs(ax))*smooth(radius-.16, radius, r)
    obj = turn(outline, count, True, warp=tooth if teeth else None)
    for key in ('POSITION', 'NORMAL', 'TANGENT'):
        a = obj[key]
        a[:, :2] = a[:, [1, 0]]*[-1, 1]
    obj['POSITION'] += np.array([x, 0, z])*.001
    return obj


def ribbon(supply):
    # Paths in the XZ plane: tangent to the inlet roller, then tangent to
    # either the full supply reel or the take-up core. Both have real width.
    if supply:
        tip, pin, reel = np.array([14.1,-3.77]), np.array([24.5,.40]), np.array([52.,-.8])
        r, end = 1.88, -12.63
    else:
        tip, pin, reel = np.array([14.1,3.77]), np.array([41.,12.41]), np.array([76.5,1.2])
        r, end = 1.26, 7.517
    d = pin-tip
    lo = np.arctan2(d[1], d[0])+np.arccos(-r/np.linalg.norm(d))
    d = reel-pin
    hi = np.arctan2(d[1], d[0])+np.arccos((r-end)/np.linalg.norm(d))
    a = np.linspace(lo, hi, 12)
    n = np.stack([np.cos(a), np.sin(a)], axis=1)
    path = np.vstack([tip, pin+r*n, reel+end*n[-1]])
    n = np.vstack([n[0], n, n[-1]])
    # A rectangular ribbon with slightly rounded corners.
    rings = []
    for yy, offset in [(-2.51,.026), (2.51,.026), (2.56,.017), (2.56,-.017),
                       (2.51,-.026), (-2.51,-.026), (-2.56,-.017), (-2.56,.017)]:
        x, z = (path+n*offset).T
        rings.append(np.column_stack((x, np.full(len(x), yy), z)))
    return tubing(np.stack(rings, axis=1)[:, ::-1])


def moulding(name):
    if name in MOULDS:
        printed = PRINT['highlighter'] if name == 'Highlighter body' else None
        return formed_shell(np.stack([shape(*row) for row in MOULDS[name]]), printed)
    if name == 'Highlighter chisel nib':
        return chisel()
    if name == 'Tape trim accent' or name == 'Tape outer shell':
        return cover('trim' in name)
    if name == 'Tape supply coil':
        return join(drum(52., -.8, 12.6, 5.59, 3.05, winding=True), ribbon(True), ribbon(False))
    if name == 'Tape supply hub':
        return drum(52., -.8, 5.295, 2.09, 3.65, 10)
    if name == 'Tape supply axle':
        return drum(52., -.8, 2.08, .75, 4.25)
    if name == 'Tape takeup gear':
        return drum(76.5, 1.2, 7.6, 2.38, 3.35, 14)
    if name == 'Tape takeup axle':
        return drum(76.5, 1.2, 2.36, .82, 4.05)
    if name == 'Tape guide pin':
        return join(drum(24.5, .4, 1.85, .62, 3.50), drum(41., 12.41, 1.23, .47, 3.13))
    raise ValueError(name)
