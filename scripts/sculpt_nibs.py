"""Form Ultra 2.2 blades and their matched feeds from the 2.1 package. Input and output must be separate dist directories."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import numpy as np

from feed_geometry import replace_feeds

MODEL = 'folio-01.glb'
SOURCE = '6e10b5ac68f3922343d7e168abaaaa5046e04f8ffceeee3a62dad32939457754'


class Model:
    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, size, offset, kind = struct.unpack_from('<4sIII4s', raw)
        assert (magic, version, size, kind) == (b'glTF', 2, len(raw), b'JSON')
        self.doc = json.loads(raw[20:20+offset])
        self.bin = bytearray(raw[28+offset:])
        assert raw[24+offset:28+offset] == b'BIN\0'

    def array(self, index):
        a = self.doc['accessors'][index]
        view = self.doc['bufferViews'][a['bufferView']]
        cols = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        assert 'byteStride' not in view and 'sparse' not in a
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        dtype = {5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']]
        return np.frombuffer(self.bin, dtype=dtype, count=cols*a['count'], offset=start).reshape(-1,cols)

    def store(self, index, values, active):
        out = self.array(index)
        out[active] = values[active]
        a = self.doc['accessors'][index]
        if 'max' in a:
            a['min'], a['max'] = out.min(0).tolist(), out.max(0).tolist()

    def blades(self):
        for node in self.doc['nodes']:
            e = node.get('extras', {})
            if e.get('nibFace') or e.get('overfeed'):
                mesh = self.doc['meshes'][node['mesh']]
                primitive, = mesh['primitives']
                yield e, primitive, mesh.get('extras', {}).get('targetNames', [])

    def save(self, path):
        doc = json.dumps(self.doc, ensure_ascii=False, separators=(',',':')).encode()
        doc += b' ' * (-len(doc) % 4)
        header = struct.pack('<4sIII4s', b'glTF', 2, 28+len(doc)+len(self.bin), len(doc), b'JSON')
        with path.open('wb') as out:
            out.write(header)
            out.write(doc)
            out.write(struct.pack('<I4s', len(self.bin), b'BIN\0'))
            out.write(self.bin)


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3-2*t)


def spline(x, stations, values):
    """Cubic Hermite interpolation in millimetres, matching the original loft."""
    s, v = np.array(stations), np.array(values)
    i = np.clip(np.searchsorted(s, x)-1, 0, len(s)-2)
    l, r = np.maximum(0,i-1), np.minimum(len(s)-1,i+2)
    span = s[i+1]-s[i]
    t = np.clip((x-s[i])/span, 0., 1.)
    m0 = (v[i+1]-v[l])*span/(s[i+1]-s[l])
    m1 = (v[r]-v[i])*span/(s[r]-s[i])
    return v[i]+(v[i+1]-v[i])*t*t*(3-2*t)+t*(1-t)*((1-t)*m0-t*m1)


# Shoulder location, half width, heel half width, skirt depth at shoulder
# and heel, shoulder corner radius (axial blend), and original loft multiplier.
# All values in mm. Fitted to the shared 15.7 mm exposed length, not a scan.
DIES = {
    'classic':    (7.94,3.74,2.95,1.31,1.13,.53,1.12),
    'falcon':     (8.05,3.53,2.96,1.16,1.08,.38,1.12),
    'century':    (7.48,3.09,2.27,1.09,1.03,.60,1.09),
    'crescent':   (8.32,3.29,2.83,1.15,1.12,.93,1.11),
    'music':      (8.27,3.72,2.98,1.26,1.13,.48,1.14),
    'emperor':    (7.68,3.77,3.00,1.36,1.16,.41,1.15),
    'industrial': (8.40,2.97,2.56,1.02,1.00,1.42,.98),
    'pelikanM800':(8.10,3.47,2.87,1.26,1.11,.60,1.12),
    'sailor21k':  (7.27,3.17,2.56,1.22,1.18,.34,1.12),
    'pilot15':    (7.95,3.09,2.66,1.18,1.09,.46,1.12),
}

FAMILIES = tuple(DIES)[:7]


def loft(x,name,grind):
    """Undistorted transverse radius of the 2.1 dies, before apertures."""
    if name == 'crescent':
        width = spline(x,[.18,.55,2,4.8,7.6,10.4,12.3,14.5,17.3],
                       [.205,.295,.585,1.38,2.43,3.17,3.26,3.03,2.75])
    else:
        width = spline(x,[.18,.55,2,4.8,7.6,9.4,10.6,12.3,14.5,17.3],
                       [.205,.265,.505,1.36,2.77,3.34,3.46,3.32,2.96,2.75])
    width *= 1+(DIES[name][-1]-1)*np.minimum(1,x/3.8)
    if name=='music':
        width += (.52 if grind=='stub' else .42)*np.maximum(0,1-x/5.4)
        if grind=='naginata':
            width += .08*np.maximum(0,1-x/3.2)
    elif grind=='stub':
        width += .33*np.maximum(0,1-x/2.8)
    elif grind=='naginata':
        width += .11*np.maximum(0,1-x/3.2)
    return width


def shape(p, name, grind, overfeed=False):
    x,y,z = p.T
    pivot, radius, heel, depth, seat, bevel, _ = DIES[name]
    width = loft(x,name,grind)
    q = np.abs(z)/width
    # Carry the slit and vent with the centre of the shoulder. Keep UVs on
    # the original die. The rear blends out *inside* the ferrule.
    offset = {'sailor21k':.78, 'century':.64, 'emperor':.48,
              'classic':.20, 'pelikanM800':.12, 'pilot15':.21}.get(name,0.)
    X = x-offset*smooth(1.7,7.3,x)*(1-smooth(9.0,15.5,x))
    window = 1-smooth(15.85,17.23,x)
    t = np.clip((X-pivot)/(15.7-pivot),0,1)
    # Continuous concave tines, rounded angular shoulders, then a shallow
    # reverse taper. The FA cutout is embedded in the source q coordinates.
    s = np.maximum(0,(X-1.6)/(pivot-1.6))
    rise = (.43+(.20 if name=='music' else 0))
    u = np.maximum(s-1+bevel/(pivot-1.6),0.)
    r = s-.5*(u*u - np.maximum(0,s-1)**2)*(pivot-1.6)/bevel
    # Integrate the corner to a horizontal tangent without a cusp.
    r = np.clip(r/(1-.5*bevel/(pivot-1.6)),0,1)
    front = rise+(radius-rise)*(.35*r+.65*r**2.23)
    back = radius-(radius-heel)*(.68*smooth(0,.90,t)+.32*smooth(0,1,t))
    desired = np.where(X<pivot,front,back)
    outer = q*smooth(.17,.79,q)
    weight = smooth(1.7,4.8,X)*window
    delta = (desired-width)*weight*outer
    if name=='falcon':
        delta += .24*np.maximum(0,1-((x-11.55)/2.15)**2)**1.2*outer
    # Preserve the centre slit and weld. Round off shoulders of the gold
    # stock hidden under the welded stub and long-grind tipping pads.
    if name!='music' and grind!='round':
        cut = .47 if grind=='stub' else .48
        delta -= np.abs(z)*cut*(1-smooth(.18,.75,x))*smooth(.08,.98,q)
    Z = z+np.sign(z)*delta
    if name=='music':
        Z -= np.sign(z)*smooth(.12,.35,np.abs(z))*.245*x/8.48*(1-smooth(.61,1.64,x))
    if name=='century':
        # The 3776 reference has a small, long heart with a modest cleft.
        Z *= 1-.22*(1-smooth(.67,1.60,np.abs(z)))*smooth(5.3,7.32,x)*(1-smooth(9.1,10.6,x))
    # Rise into an arched blade, then turn the wings down over the feed.
    # Target a continuous, almost straight cheek all the way to the ferrule.
    # Compensate for thinning on the steep part of the rolled sheet.
    arch = .018+.112*x
    sheet = arch-(.050+.76*arch)*q*q*(.35+.65*q*q)**.3
    if name not in ('music','crescent') and not overfeed:
        sheet -= (.018+.045*arch)*np.maximum(0,(q-.68)/.32)**2
    # Roll one untrimmed blank, *then* trim to the tine silhouette. Its
    # curvature is independent of the shoulder corner and the FA scallop.
    # This avoids a false transverse dent in raking light at the shoulder.
    crown = .018+.112*X
    height = crown+depth+(seat-depth)*smooth(0,1,t)-.15
    a = np.abs(Z)/back
    sag = height*(.64*a*a+.36*a**4)
    slope = height*(1.28*a+1.44*a**3)/back
    gauge = np.sqrt(1+slope*slope)
    thick = y-sheet
    roll = crown-sag+(gauge-1)*.071
    if overfeed:
        # Keep the underside outside the top skin even around the folded tab.
        roll += thick+.016
    else:
        roll += gauge*thick
    strength = smooth(1.12,3.55,X)*window
    Y = y+(roll-y)*strength
    if grind=='stub' or name=='music':
        Y += .051*(1-smooth(.18,.74,x))*smooth(.3,1,q)

    return np.column_stack((X,Y,Z))


def seat(x,family):
    """Lower envelope of the supported dies at the collector stations."""
    poses = [family] if family!='classic' else ['classic','pelikanM800','sailor21k','pilot15']
    spans,sections = [],[]
    for name in poses:
        samples = np.linspace(.18,17.4,2048)
        axis = np.column_stack((samples,np.zeros((len(samples),2))))
        orig = np.interp(x,shape(axis,name,'round')[:,0],samples)
        w = loft(orig,name,'round')
        if name=='falcon':
            w -= 1.08*np.maximum(0,1-((orig-11.55)/2.15)**2)**1.15
        arch = .018+.112*orig
        thickness = (.132 if name=='music' else .126)+.026*np.clip((orig-.5)/11.5,0,1)
        z = w[:,None]*np.linspace(0,1,65)
        q = z/loft(orig,name,'round')[:,None]
        y = (arch-thickness)[:,None]-(.050+.76*arch)[:,None]*q*q*(.35+.65*q*q)**.3
        if name not in ('music','crescent'):
            y -= (.018+.045*arch)[:,None]*np.maximum(0,(q-.68)/.32)**2
        points = np.stack((np.broadcast_to(orig[:,None],z.shape),y,z),axis=-1)
        grid = shape(points.reshape(-1,3),name,'round').reshape(points.shape)
        spans.append(grid[:,-1,2])
        sections.append(grid)
    def surface(z):
        return np.minimum.reduce([np.stack([np.interp(samples,row[:,2],row[:,1]) for samples,row in zip(z,grid)])
                                  for grid in sections])
    return np.minimum.reduce(spans),surface


def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1.e-12)


def reshape(points, normals, name, grind, tangent=None, overfeed=False):
    p = points*1000
    def deform(values):
        return shape(values,name,grind,overfeed)
    moved = deform(p)
    eps = 1.e-4
    jac = np.stack([(deform(p+d)-deform(p-d))/(2*eps) for d in eps*np.eye(3)],axis=2)
    assert np.min(np.linalg.det(jac)) > .10, (name,np.min(np.linalg.det(jac)))
    n = unit(np.linalg.solve(jac.transpose(0,2,1),normals[:,:,None])[:,:,0])
    if tangent is not None:
        t = (jac@tangent[:,:3,None])[:,:,0]
        tangent = np.column_stack((unit(t-n*(t*n).sum(1,keepdims=True)),tangent[:,3]))
    return moved/1000,n,tangent


def fair_vent(points, normals, triangles, margin=.00035):
    """Unfold slivers on the two sides of the breather rim.

    Some punched n-gons in the source were triangulated across the cleft.
    Keep the index buffer, UVs and vertex seams. Relax only the few inverted
    faces in the aperture, moving position duplicates as a single vertex.
    """
    centre = points[triangles].mean(1)
    local = (centre[:,0]>.0065)&(centre[:,0]<.0096)&(np.abs(centre[:,2])<.0010)
    tri = triangles[local]
    guide = unit(normals[tri].mean(1))
    cloud,remap = np.unique(points*1000,axis=0,return_inverse=True)
    remap = remap.reshape(-1)
    faces = remap[tri]
    before = cloud.copy()
    for _ in range(120):
        a,b,c = cloud[faces].transpose(1,0,2)
        ab,ac,bc = b-a,c-a,c-b
        areas = np.cross(ab,ac)
        score = np.sum(areas*guide,axis=1)
        lengths = np.sum(ab*ab+ac*ac+bc*bc,axis=1)
        error = margin*lengths+.085*np.linalg.norm(areas,axis=1)-score
        bad = error>1.e-10
        if not bad.any():
            break
        grad = np.cross(np.stack((-bc[bad],ac[bad],-ab[bad]),axis=1),guide[bad,None,:])
        step = (.85*error[bad]/np.sum(grad**2,axis=(1,2)))[:,None,None]*grad
        np.add.at(cloud,faces[bad],step)
    moved = np.any(cloud!=before,axis=1)
    if moved.any():
        assert np.max(np.linalg.norm(cloud-before,axis=1))<.095
        points[:] = cloud[remap]*.001


def reconcile_rim(points, normals, triangles, tangent=None):
    """Keep the back of a steeply rolled sheet on the correct normal hemisphere."""
    a,b,c = points[triangles].transpose(1,0,2)
    face = unit(np.cross(b-a,c-a))
    # Exported bevel normals near a sharp turn can point through the reverse
    # side after forming. Use the actual, per-seam adjacent normal cone there.
    for _ in range(8):
        cos = (normals[triangles]*face[:,None,:]).sum(2)
        bad = (cos.mean(1)<.09)
        if not bad.any():
            break
        ids = np.unique(triangles[bad][cos[bad]<.18])
        total = np.zeros_like(normals)
        for corner in triangles.T:
            np.add.at(total,corner,face)
        normals[ids] = unit(total[ids])
    if tangent is not None:
        t = tangent[:,:3]
        t = t-normals*(t*normals).sum(1,keepdims=True)
        # One exported bevel vertex has a zero UV tangent. Pick the most
        # transverse basis vector there to give the normal map a unit frame.
        missing = np.linalg.norm(t,axis=1)<1.e-7
        axes = np.eye(3)[np.argmin(np.abs(normals[missing]),axis=1)]
        t[missing] = np.cross(normals[missing],axes)
        tangent[:,:3] = unit(t)


def sculpt(model):
    count = 0
    for extra, primitive, names in model.blades():
        attrs = primitive['attributes']
        p,n,t = (model.array(attrs[k]).astype('f8') for k in ('POSITION','NORMAL','TANGENT'))
        grind = extra['nibOption']
        base,normal,tangent = reshape(p,n,extra['nibFamily'],grind,t,extra.get('overfeed',False))
        triangles = model.array(primitive['indices']).reshape(-1,3)
        if extra.get('nibFace'):
            fair_vent(base,normal,triangles,.004 if extra["nibFamily"]=="industrial" else .00035)
            reconcile_rim(base,normal,triangles,tangent)
        active = (p[:,0]<.01724)
        for k,a in zip(('POSITION','NORMAL','TANGENT'),(base,normal,tangent)):
            model.store(attrs[k],a,active)
        for name,target in zip(names,primitive.get('targets',[]),strict=True):
            mp,mn,_ = reshape(p,n,name,grind)
            fair_vent(mp,mn,triangles)
            reconcile_rim(mp,mn,triangles)
            model.store(target['POSITION'],mp-base,active)
            model.store(target['NORMAL'],mn-normal,active)
        count += 1
    assert count == 24


def build(src, dst):
    assert src.resolve()!=dst.resolve()
    manifest = json.loads((src/'manifest.json').read_text(encoding='utf-8'))
    assert manifest['version']=='2.1.0' and hashlib.sha256((src/MODEL).read_bytes()).hexdigest()==SOURCE
    model = Model(src/MODEL)
    sculpt(model)
    replace_feeds(model,seat)
    dst.mkdir(parents=True,exist_ok=True)
    model.save(dst/MODEL)
    for entry in manifest['assets']:
        path = dst/entry['file']
        if path.name!=MODEL:
            shutil.copyfile(src/path.name,path)
        entry.update(sizeBytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    total = sum(e['sizeBytes'] for e in manifest['assets'])
    manifest.update(version='2.2.0',title='至臻精工 · 弧面笔尖与纵纹树脂',totalBytes=total,totalMegabytes=round(total/1048576,2))
    (dst/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Ultra',manifest['version'],total,'bytes')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('source',type=Path)
    args.add_argument('output',type=Path)
    ns = args.parse_args()
    build(ns.source,ns.output)
