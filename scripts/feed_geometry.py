"""Family-specific ebonite feeds using the existing feedOption/nibFamily selector."""
from copy import deepcopy
import numpy as np

# Nose, first collector, number, rear half width, depth, width of a collector.
FEEDS = {
    'classic':    (2.36,5.83,14,2.18,2.52,.55),
    'falcon':     (2.48,7.40,10,2.24,2.13,.54),
    'century':    (2.14,6.78,11,1.94,2.03,.53),
    'crescent':   (2.48,7.22,10,2.31,2.25,.48),
    'music':      (1.96,6.14,13,2.47,2.30,.51),
    'emperor':    (2.23,6.07,14,2.42,2.49,.57),
    'industrial': (2.62,8.16, 9,2.06,1.86,.51),
}


def smooth(a,b,x):
    t = np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)


def plate_faces(points):
    """Ear-clip each non-convex collector end, including the ink channels."""
    ring = list(range(len(points)))
    faces = []
    def side(a,b,p):
        u,v = b-a
        return u*(p[...,1]-a[1])-v*(p[...,0]-a[0])
    while len(ring)>3:
        best = -1
        score = 0.
        for i,b in enumerate(ring):
            a,c = ring[i-1],ring[(i+1)%len(ring)]
            p,q,r = points[[a,b,c]]
            area = side(p,q,r)
            if area<=1.e-12:
                continue
            other = points[[k for k in ring if k not in (a,b,c)]]
            if ((side(p,q,other)>=-1.e-12)&(side(q,r,other)>=-1.e-12)&(side(r,p,other)>=-1.e-12)).any():
                continue
            ratio = area/np.sum((r-p)**2)
            if ratio>score:
                score,best = ratio,i
        assert best>=0
        faces.append((ring[best-1],ring[best],ring[(best+1)%len(ring)]))
        ring.pop(best)
    return np.array(faces+[tuple(ring)])


def loft(rings):
    """Sweep a watertight section, including two hard-normal end plates."""
    rows,cols,_ = rings.shape
    def bisector(a,b,c):
        return unit(unit(c-b)+unit(b-a))
    axial = np.vstack([rings[1:2]-rings[0:1],
                       bisector(rings[:-2],rings[1:-1],rings[2:]),
                       rings[-1:]-rings[-2:-1]])
    tangent = unit(axial)
    around = bisector(np.roll(rings,1,1),rings,np.roll(rings,-1,1))
    normal = unit(np.cross(around,axial))
    ids = np.arange(cols*rows).reshape(rows,cols)
    a = ids[:-1].ravel()
    b = np.roll(ids,-1,1)[:-1].ravel()
    faces = np.vstack([np.column_stack([a,b,a+cols]),np.column_stack([b,b+cols,a+cols])])
    u = (rings[:,:,0]-rings[0,0,0])/(rings[-1,0,0]-rings[0,0,0])
    v = np.tile(np.arange(cols)/cols,(rows,1))
    uv = np.stack((u,v),axis=-1).reshape(-1,2)
    points = rings.reshape(-1,3)
    normal = normal.reshape(-1,3)
    tangent = tangent.reshape(-1,3)
    for row,sign in [(0,-1),(-1,1)]:
        end = rings[row]
        centre = .5*(end.max(0)+end.min(0))
        cap = end
        count = len(cap)
        caps = len(points)+plate_faces(cap[:,1:])
        faces = np.vstack([faces,caps[:,::sign]])
        points = np.vstack([points,cap])
        normal = np.vstack([normal,np.tile([sign,0,0],(count,1))])
        tangent = np.vstack([tangent,np.tile([0,1,0],(count,1))])
        uv = np.vstack([uv,.5+.13*(cap-centre)[:,1:]])
    assert len(points)<65535 and np.isfinite(points).all()
    return {'POSITION':points*.001,'NORMAL':normal,'TEXCOORD_0':uv,
            'TANGENT':np.column_stack([tangent,-np.ones(len(tangent))]),
            'indices':faces.reshape(-1,1)}


def stations(family,vented):
    nose,start,count,_,_,fill = FEEDS[family]
    pitch = (15.36-start)/count
    front = [nose,nose+.09,nose+.24,nose+.48,nose+.80]
    front += list(np.linspace(nose+1.1,start-.18,8))
    if vented:
        # Rounded leading and trailing edges with a deep trough between fins.
        teeth = [(start+(i+s)*pitch,v) for i in range(count) for s,v in
                 [(0,0),(.055,.89),(.105,1),(fill-.05,1),(fill,.89),(fill+.055,0)]]
    else:
        teeth = [(x,0) for x in np.linspace(start,15.2,21)]
    all_rows = [(x,0) for x in front]+teeth+[(x,0) for x in (15.52,15.88,16.3,17.4)]
    return np.array(all_rows).T


def section_data(x,family,vented,skin):
    nose,first,_,max_w,depth,_ = FEEDS[family]
    end = smooth(15.72,17.24,x)
    # A common classic seat must work with all three alternate shoulder dies.
    free, surface = skin(x,family)
    width = np.minimum(max_w*(1 if vented else .94),free*(.79 if vented else .81))
    width *= (.36+.64*smooth(nose-.16,nose+.60,x))
    width = width*(1-end)+end*2.15
    bulk = smooth(nose-1.0,first+3.15,x)
    floor = -.30-(depth-.30)*bulk*(.79 if vented else .86)
    floor -= .08*smooth(11.9,15.7,x)
    floor += .10*(1-smooth(nose,nose+.18,x))
    # Half of one closed section, from dorsal slot to belly centreline.
    # Music has two channels matched to the two slit axes.
    if family=='music':
        rail = np.minimum(.385+.245*np.minimum(x/8.48,1),.59*width)
        gap = np.minimum(.075,.105*width)
        z = np.stack((0*x,.50*rail,rail-gap*1.38,rail-gap,rail-.66*gap,
                      rail+.66*gap,rail+gap,rail+1.38*gap,.81*width,.90*width,.95*width),axis=1)
        groove = np.array([0,0,0,.020,.114,.114,.020,0,0,0,0])
    else:
        g = np.minimum(.110,.20*width)
        z = np.stack((0*x,.62*g,.91*g,1.08*g,1.42*g,.39*width,
                      .55*width,.70*width,.82*width,.90*width,.95*width),axis=1)
        groove = np.array([.114,.114,.096,.014,0,0,0,0,0,0,0])
    top = surface(z)-.034-groove[None,:]-.11*(z/width[:,None])**4
    top[:,-1] -= .055
    return width, floor, z, top


def collector(family,vented,skin):
    x,fin = stations(family,vented)
    w,floor,z,top = section_data(x,family,vented,skin)
    nose,first,_,_,depth,_ = FEEDS[family]
    # The ribs flare only below the support shoulders. Keep a continuous
    # centre web under the slit rather than a chain of disconnected discs.
    rib = fin*(.63+.37*smooth(first,first+1.8,x))
    edge = top[:,-1]
    wall = np.minimum(edge-.052, .5*(edge+floor))
    floor = np.minimum(floor,wall-.056)
    points = [(z[:,i],top[:,i]) for i in range(z.shape[1])]
    points += [(.982*w,edge+.34*(wall-edge)), (w,wall)]
    for angle in (.18,.40,.65,.89,1.10,1.29,1.41,1.46,1.51,np.pi/2):
        s,c = np.sin(angle),np.cos(angle)
        breadth = w*c + .26*rib*(1-np.exp(-6*s))*c
        groove = smooth(1.37,1.54,angle)*smooth(nose+.20,nose+2.25,x)
        relief = (.095 if vented else .14)*groove
        level = wall+(floor-wall)*s**.80-.225*depth*rib*s**.57+relief
        points.append((breadth,level))
    coords = np.array(points).transpose(2,0,1)
    coords[:,-1,0] = 0
    full = np.concatenate((coords,coords[:,-2:0:-1]*[-1,1]),axis=1)
    return loft(np.stack((np.broadcast_to(x[:,None],full.shape[:2]),full[:,:,1],full[:,:,0]),axis=-1))


def meniscus(family,skin):
    # Small ink film inside the dorsal channel. No host code or extra texture.
    nose = FEEDS[family][0]
    x = np.linspace(nose+1.15,15.94,44)
    w,_,z,top = section_data(x,family,True,skin)
    taper = .58+.42*(smooth(x[0],x[0]+.43,x)*(1-smooth(15.29,x[-1],x)))
    angle = np.arange(8)*np.pi/4
    centre = (z[:,4]+z[:,5])*.5 if family=='music' else np.zeros(len(x))
    y = (top[:,4]+top[:,5])*.5 if family=='music' else top[:,0]
    y = y+.049
    pieces = []
    for side in ([-1,1] if family=='music' else [1]):
        width = np.minimum(.034,w*.052)
        zz = side*centre[:,None]+(width*taper)[:,None]*np.sin(angle)
        yy = y[:,None]+(.022*taper)[:,None]*np.cos(angle)
        pieces.append(loft(np.stack((np.broadcast_to(x[:,None],zz.shape),yy,zz),axis=-1)))
    if len(pieces)==1:
        return pieces[0]
    pieces[1]['indices'] += len(pieces[0]['POSITION'])
    return {k:np.vstack([part[k] for part in pieces]) for k in pieces[0]}


def replace_feeds(model,skin):
    """Replace the shared feeds and pack new variants without retaining old buffers."""
    doc = model.doc
    assert len(doc['buffers'])==1 and len(doc['accessors'])==len(doc['bufferViews'])
    payload = {}
    for i,(accessor,view) in enumerate(zip(doc['accessors'],doc['bufferViews'])):
        assert i==accessor['bufferView'] and not accessor.get('byteOffset')
        start = view.get('byteOffset',0)
        payload[i] = model.bin[start:start+view['byteLength']]
    existing = [n for n in doc['nodes'] if n['extras'].get('module')=='feed']
    assert len(existing)==3
    for template in existing:
        mesh_base = doc['meshes'][template['mesh']]
        original_name = template['name']
        for index,family in enumerate(FEEDS):
            if index:
                node = deepcopy(template)
                node.update(name=original_name+' '+family,mesh=len(doc['meshes']))
                mesh = deepcopy(mesh_base)
                mesh['name'] = node['name']
                doc['scenes'][doc.get('scene',0)]['nodes'].append(len(doc['nodes']))
                doc['nodes'].append(node)
                doc['meshes'].append(mesh)
            else:
                node,mesh = template,mesh_base
            e = node['extras']
            e['nibFamily'] = family
            data = meniscus(family,skin) if e.get('inkMeniscus') else collector(family,e['feedOption']=='vented',skin)
            prim, = mesh['primitives']
            for key,values in data.items():
                target = prim if key=='indices' else prim['attributes']
                if index:
                    target[key] = len(doc['accessors'])
                    doc['accessors'].append({})
                    doc['bufferViews'].append({})
                i = target[key]
                ids = key=='indices'
                values = np.asarray(values,dtype='<u2' if ids else '<f4')
                assert np.isfinite(values).all()
                payload[i] = values.tobytes()
                doc['bufferViews'][i] = dict(buffer=0,byteLength=len(payload[i]),target=34963 if ids else 34962)
                doc['accessors'][i] = a = dict(bufferView=i,componentType=5123 if ids else 5126,
                                               count=len(values),type='SCALAR' if ids else 'VEC'+str(values.shape[1]))
                if key=='POSITION':
                    a.update(min=values.min(0).tolist(),max=values.max(0).tolist())
    out = bytearray()
    for i,view in enumerate(doc['bufferViews']):
        view['byteOffset'] = len(out)
        out.extend(payload[i])
        out.extend(b'\0'*(-len(out)%4))
    model.bin = out
    doc['buffers'][0]['byteLength'] = len(out)
