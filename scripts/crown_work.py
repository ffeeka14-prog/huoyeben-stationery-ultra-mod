"""Crown jewellery in mm. Keep the host's cap-art cutout and flat-cap switch.

A local drawing plane (right, up) maps to (-Z, +Y) when viewed from the tail.
The anchor has a pierced eye, one hard face and a two-step burnished rim.
All of it, including the bezel, belongs to CrownInlay so a user print removes
the entire emblem. Nothing is attached to a billboard or to the clip.
"""
import numpy as np
from fabrication import mesh, join
from feed_geometry import plate_faces, unit
from turning import turn


def anchor():
    # Walk the right half from the keel to the stock and around the eye.
    # The stem gently bells out at the heel. Rounded flukes taper towards
    # the points but retain a flat land for the goldsmith's bevel.
    xy = [(0., -2.23)]
    def curve(b, c, d, count):
        a = xy[-1]
        for t in np.arange(1, count+1)/count:
            xy.append(np.array([(1-t)**3, 3*t*(1-t)**2, 3*t*t*(1-t), t**3]) @ [a,b,c,d])
    curve((.30,-1.84), (1.06,-2.03), (1.675,-.96), 11)
    xy.extend([(1.87,-1.035), (1.82,-.25), (1.77,-.205), (1.145,-.772), (1.386,-.805)])
    curve((1.176,-1.28), (.59,-1.47), (.36,-1.43), 7)
    curve((.13,-1.4), (.198,-.86), (.165,.585), 7)
    xy.extend([(.898,.585), (1.025,.5), (1.123,.5), (1.123,.94),
               (1.025,.94), (.891,.865), (.159,.865), (.152,1.075)])
    center, radius = 1.568, .517
    for a in np.linspace(-1.24, np.pi/2, 21):
        xy.append([radius*np.cos(a), center+radius*np.sin(a)])
    xy[-1][0] = 0.
    outline = np.array(xy)
    circle = np.linspace(np.pi/2, -np.pi/2, 18)
    eye = np.column_stack((.252*np.cos(circle), center+.252*np.sin(circle)))
    eye[[0,-1],0] = 0.
    # Offset a mirrored profile (including the true central eye).
    half = np.vstack([outline,eye])
    offsets = []
    for path in (outline,eye):
        extended = np.vstack([path[1]*[-1,1],path,path[-2]*[-1,1]])
        edge = unit(np.diff(extended,axis=0))
        bisector = unit(edge[1:]+edge[:-1])
        offsets.append(bisector[:,::-1]*[-1.,1.] / np.maximum(.37,(bisector*edge[:-1]).sum(1))[:,None])
    offset = np.vstack(offsets)
    levels = []
    indices = []
    # Seat below the resin, then a vertical wall and a narrow polished break.
    for x,inset in [(163.570,0.),(163.671,0.),(163.706,.013),(163.731,.044)]:
        face = half+offset*inset
        levels.append(np.column_stack((np.full(len(face), x), face[:,1], -face[:,0])))
    size = len(half)
    for j in range(len(levels)-1):
        for i in range(size-1):
            if i==len(outline)-1:
                continue
            a = i+j*size
            indices += [(a,a+1,a+size), (a+1,a+size+1,a+size)]
    points = np.vstack(levels)
    # The two halves share all centreline edges when welded. Keep the same
    # triangles on the reflected side to avoid a visual seam across the shank.
    components = []
    for i,sign in [(0,-1),(-1,1)]:
        plate = levels[i]
        tri = plate_faces(plate[:,1:])[:,::sign]
        components.append(mesh(plate,tri,.5+plate[:,1:]/6,np.tile([sign,0.,0.],(size,1)),
                               np.tile([0.,1.,0.],(size,1)),sign))
    wall = mesh(points,np.array(indices),.5+points[:,1:]/6)
    axis = np.array([0,len(outline)-1,len(outline),size-1])
    centerline = (axis[None,:]+size*np.arange(len(levels))[:,None]).ravel()
    wall['NORMAL'][centerline,2] = 0.
    from fabrication import frames
    wall['NORMAL'],wall['TANGENT']=frames(points,np.array(indices),wall['NORMAL'])
    side = join(wall,*components)
    other = {k:v.copy() for k,v in side.items()}
    for name in ['POSITION','NORMAL','TANGENT']:
        other[name][:,2] *= -1
    other['indices'] = other['indices'].reshape(-1,3)[:,::-1].reshape(-1,1)
    other['TANGENT'][:,3] *= -1
    return join(side,other)


def coronet():
    # A thin annular setting. Back is let into the cap, never coplanar.
    return join(anchor(),turn([
        (163.563,3.196),(163.641,3.196),(163.687,3.186),(163.713,3.15),
        (163.721,3.092),(163.713,3.052),(163.675,3.017),(163.563,3.016)
    ],88,True))


def crown(name):
    if name=='CrownInlay':
        return coronet()
    if name=='Crown':
        # Leave a flat enamel field inside the 4.39 mm print radius.
        return turn([
            (161.60,5.29),(162.65,5.62),(162.768,5.627),(162.823,5.61),
            (162.853,5.553),(162.90,5.55),(162.949,5.59),(163.010,5.55),
            (163.281,5.34),(163.396,5.167),(163.493,4.986),(163.558,4.81),
            (163.583,4.735),(163.572,4.690),(163.54,4.661),(163.54,4.611),
            (163.59,4.56),(163.619,4.493),(163.62,4.43)
        ],84)
    if name=='ClassicCrown':
        # Preserve the polar cap seating the six-lobed pearl, down to r=2.25.
        return turn([
            (161.50,5.72),(161.84,5.72),(161.91,5.706),(161.977,5.645),
            (162.02,5.637),(162.068,5.652),(162.115,5.688),(162.177,5.702),
            (162.366,5.683),(162.594,5.612),(162.893,5.515),(163.25,5.34),
            (163.665,5.119),(164.05,4.86),(164.415,4.584),(164.88,4.17),
            (165.22,3.73),(165.50,3.25),(165.703,2.75),(165.86,2.25),
            (166.06,1.25),(166.15,.52),(166.17,.14)
        ],80)
    if name=='StreamCrown':
        # Small sunburst cut on the shoulder, clear of the 2.72 mm art disk.
        def cuts(x,a,r):
            return r - .027*np.sin(16*a)**2*np.interp(x,[163.05,163.22,163.51,163.595],[0,1,1,0])
        return turn([
            (162.30,3.34),(162.95,3.46),(163.04,3.452),(163.131,3.402),
            (163.22,3.356),(163.32,3.292),(163.46,3.16),(163.51,3.078),
            (163.60,2.911),(163.639,2.816),(163.62,2.784),(163.65,2.741),
            (163.78,2.51),(163.932,1.994),(164.04,1.33),(164.11,.42),(164.12,.14)
        ],96,warp=cuts)


def pearl():
    """Six lobes follow the dome on both sides of the resin/pearl joint.
    The fine hairline is part of the same removable inlay. The deepest
    point of the setting is inside the resin even under the crown scale.
    """
    from springs import tubing
    a=np.arange(96)*(2*np.pi/96)
    crest=np.cos(6*a)
    edge=1.692+.463*crest-.073*np.cos(12*a)
    def dome(r):
        return np.interp(r,[.14,.52,1.25,2.25,2.75,3.25],
                         [166.17,166.15,166.06,165.86,165.703,165.50])
    rings=[]
    for t,bias in [(.095,-.091),(.44,-.078),(.83,-.088),(.98,-.087),(1.,-.059),
                   (1.,.015),(.995,.043),(.976,.068),(.94,.081),(.825,.091),
                   (.63,.097),(.38,.098),(.17,.099),(.078,.10)]:
        r=t*edge
        x=dome(r)+bias
        rings.append(np.column_stack([x,r*np.sin(a),-r*np.cos(a)]))
    outer=[(2.534,-.057),(2.534,.004),(2.524,.02),(2.50,.031),
           (2.474,.032),(2.45,.022),(2.439,.005),(2.439,-.047)]
    hairline=turn([(dome(r)+b,r) for r,b in outer],88,True)
    return join(tubing(np.stack(rings)),hairline)
