"""Offline finishing pass on the published 2.0.1 kit. Python 3.11+, NumPy and Pillow."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageFilter

# Preserve the asset library and UV layout. Only shade the end faces of lathed
# parts independently of their side walls. The old weighted normals at the rim
# pulled bright streaks across the entire end disk, especially on metal caps.
def finish_model(src, dst):
    data = bytearray(src.read_bytes())
    assert data[:4] == b'glTF'
    size, tag = struct.unpack_from('<I4s', data, 12)
    assert tag == b'JSON'
    doc = json.loads(data[20:20+size])

    def attr(idx):
        a = doc['accessors'][idx]
        view = doc['bufferViews'][a['bufferView']]
        assert 'byteStride' not in view and 'sparse' not in a
        n = {'SCALAR':1, 'VEC2':2, 'VEC3':3, 'VEC4':4}[a['type']]
        fmt = {5126:'<f4', 5123:'<u2', 5125:'<u4'}[a['componentType']]
        offset = size + 28 + view.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(data, fmt, count=a['count']*n, offset=offset).reshape(-1,n)

    count = 0
    for node in doc['nodes']:
        group = node.get('extras',{}).get('module')
        if group not in ('body','cap','ring','crown','hardware','grip','core'):
            continue
        for prim in doc['meshes'][node['mesh']]['primitives']:
            at = prim['attributes']
            if 'TANGENT' not in at or prim.get('targets'):
                continue
            pos, norm, tang = [attr(at[key]) for key in ('POSITION','NORMAL','TANGENT')]
            ids = attr(prim['indices']).reshape(-1,3)
            p,q,r = pos[ids].transpose(1,0,2)
            face = np.cross(q-p,r-p)
            # Only strictly coplanar faces at an end. Never edit shared side
            # vertices, tangent handedness, sloping bevels or contact pieces.
            for sign in (-1,1):
                plane = (sign*pos[:,0]).max()
                flat = ((pos[ids,0]*sign == plane).all(1) & (face[:,0]*sign > 1e-14))
                if flat.sum() < 6:
                    continue
                use = np.setdiff1d(ids[flat],ids[~flat])
                use = use[(norm[use,0]*sign > .45) & (norm[use,0]*sign < .999999)
                          & (np.abs(tang[use,0]) < .95)]
                if not len(use):
                    continue
                norm[use] = [sign,0,0]
                tang[use,0] = 0
                tang[use,1:3] /= np.linalg.norm(tang[use,1:3],axis=1,keepdims=True)
                count += len(use)
    dst.write_bytes(data)
    print(src.name, 'planar vertex normals:', count)


def finish_maps(src, dst):
    # Filter subpixel sparkle, preserving the engraved weave and draw direction.
    for file in ('guilloche-normal-2k.png', 'nib-metallurgy-normal-4k.png'):
        image = Image.open(src/file).convert('RGB')
        if file.startswith('guilloche'):
            # Wrap the filter at the repeat seam.
            padded = Image.fromarray(np.pad(np.asarray(image),((4,4),(4,4),(0,0)),mode='wrap'))
            image = padded.filter(ImageFilter.GaussianBlur(.65)).crop((4,4,image.width+4,image.height+4))
        else:
            # Smooth only along the nib, retaining the lateral hairlines.
            image = image.filter(ImageFilter.Kernel((3,3), [0,0,0,1,2,1,0,0,0],scale=4))
        xy = (np.asarray(image,dtype=np.float32)[:,:,:2]-127.5)/127.5
        z = np.sqrt(np.maximum(0,1-(xy**2).sum(axis=2)))
        rgb = Image.merge('RGB',(*image.split()[:2],Image.fromarray(np.rint(127.5*z+127.5).astype('uint8'))))
        rgb.save(dst/file,compress_level=9)
    # The RGB channels are identical. Strip the unused opaque alpha too.
    file = 'nib-metallurgy-roughness-4k.png'
    im = Image.open(src/file)
    r,g,b = im.split()[:3]
    assert r.tobytes() == g.tobytes() == b.tobytes()
    g.save(dst/file,compress_level=9)


def stripe(dst, key, name, count, main, shadow):
    # Axial UV: U tip -> tail, V around barrel. Break the nacre into
    # short overlapping fibres. Both edges share the dark bonding line.
    w,h = 512,1024
    y,x = np.mgrid[:h,:w].astype(np.float32)
    band = (y+.5)*count/h
    i = np.floor(band)
    phase = band-i
    rng = np.random.default_rng(4100+count)
    light = rng.uniform(.65,1.1,count)[i.astype(int)]
    for frequency,gain in ((5,.22),(19,.09),(63,.045)):
        angle = rng.uniform(-.12,.12,count)[i.astype(int)]
        offset = rng.uniform(0,2*np.pi,count)[i.astype(int)]
        light += gain*np.sin(2*np.pi*frequency*(x/w+phase*angle) + offset)
    light += .10*np.sin(phase*31+i*11+.7*np.sin(x/33))
    edge = np.minimum(phase,1-phase)
    seam = np.clip((edge-.13)*h/count+.5,0,1)
    glint = .17*np.exp(-((edge-.175)/.025)**2)
    weight = np.clip(seam*light+glint,0,1.4)[:,:,None]
    low,high = (np.array(bytes_to_rgb(c)) for c in (shadow,main))
    rgb = np.clip(low+(high-low)*weight,0,255).astype('uint8')
    file = key+'.webp'
    Image.fromarray(rgb).save(dst/file,lossless=True,method=5)
    return dict(id=key,label=name,kind='lacquer',baseColor=main,secondaryColor=shadow,
                roughness=.21,metalness=.03,normalStrength=.055,textureScale=1,
                texture='ultra-stationery/'+file)


def bytes_to_rgb(color):
    return list(bytes.fromhex(color[1:]))


def info(root, file):
    b = (root/file).read_bytes()
    return dict(sizeBytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def build(src, dst):
    assert src.resolve() != dst.resolve()
    m = json.loads((src/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='2.0.1' and m['id']=='pkg-github-ultra-stationery-3d'
    dst.mkdir(parents=True,exist_ok=True)
    for a in m['assets']:
        assert info(src,a['file']) == {k:a[k] for k in ('sha256','sizeBytes')}
        if a['file'].endswith('.glb'):
            finish_model(src/a['file'],dst/a['file'])
    finish_maps(src,dst)
    materials = [
        stripe(dst,'jade-fine','翡翠细纵纹',32,'#38996f','#091e1c'),
        stripe(dst,'ocean-wide','海蓝宽纵纹',24,'#477fb2','#0c1728')
    ]
    m['contributes']['stationery'] = dict(version=1,materials=materials)
    for mat in materials:
        m['assets'].append(dict(path=mat['texture'],file=Path(mat['texture']).name))
    for a in m['assets']:
        a.update(info(dst,a['file']))
    total = sum(a['sizeBytes'] for a in m['assets'])
    m.update(version='2.1.0',totalBytes=total,totalMegabytes=round(total/2**20,2),
             title='至臻精工 · 纵纹树脂与精修文具')
    (dst/'manifest.json').write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n', encoding='utf-8')
    print(total,'bytes')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='unmodified dist from 9559cd0')
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    build(args.source,args.output)
