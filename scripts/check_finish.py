"""Compare a candidate with the approved 2.0.1 asset contract, including morph deltas."""
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

from refine_pack import info


def glb(file):
    b = file.read_bytes()
    assert b[:4] == b'glTF' and struct.unpack_from('<II',b,4) == (2,len(b))
    length = struct.unpack_from('<I',b,12)[0]
    doc = json.loads(b[20:20+length])
    return doc, memoryview(b)[28+length:]


def verify_model(old, new):
    doc, a = glb(old)
    after, b = glb(new)
    # Includes scene graph, module and variant tags, all slots, morphs and counts.
    assert doc == after and len(a) == len(b)
    editable = set()
    tris = 0
    for node in doc['nodes']:
        for prim in doc['meshes'][node['mesh']]['primitives']:
            tris += doc['accessors'][prim['indices']]['count']//3
            if node['extras']['module'] in ('nib','feed','clip') or prim.get('targets'):
                continue
            for name,n in [('NORMAL',3),('TANGENT',4)]:
                if name not in prim['attributes']:
                    continue
                idx = prim['attributes'][name]
                view = doc['accessors'][idx]['bufferView']
                editable.add(view)
                spec = doc['bufferViews'][view]
                def vectors(buf):
                    return np.frombuffer(buf, '<f4', offset=spec.get('byteOffset',0),
                                         count=spec['byteLength']//4).reshape(-1,n)
                old_v,new_v = vectors(a),vectors(b)
                changed = (old_v!=new_v).any(axis=1)
                assert np.isfinite(new_v).all()
                if n==4:
                    assert np.array_equal(old_v[:,3],new_v[:,3])
                assert np.allclose(np.linalg.norm(new_v[changed,:3],axis=1),1,atol=1e-5)
    for idx,v in enumerate(doc['bufferViews']):
        if idx not in editable:
            start = v.get('byteOffset',0)
            end = start+v['byteLength']
            assert a[start:end] == b[start:end], (new.name,idx)
    print(new.name,len(doc['nodes']),'nodes,',tris,'triangles across variants')


def main(src,dst):
    orig,m = (json.loads((p/'manifest.json').read_text(encoding='utf-8')) for p in [src,dst])
    assert orig['id']==m['id'] and m['schemaVersion']==1
    assert tuple(map(int,m['version'].split('.'))) > tuple(map(int,orig['version'].split('.')))
    paths = {x['path']:x['file'] for x in m['assets']}
    assert len(paths)==len(set(paths.values()))==len(m['assets'])
    assert all(paths[x['path']]==x['file'] for x in orig['assets'])
    assert orig['contributes']['models3d']==m['contributes']['models3d']
    assert set(m['contributes']['models3d'].values()) <= paths.keys()
    assert set(m['contributes'])=={'models3d','stationery'}
    ext = m['contributes']['stationery']
    assert set(ext)=={'version','materials'} and ext['version']==1
    assert len(ext['materials'])==2
    total = 0
    for asset in m['assets']:
        name = asset['file']
        assert name == Path(name).name and asset['path']=='ultra-stationery/'+name
        assert info(dst,name)=={k:asset[k] for k in ('sha256','sizeBytes')}
        total += asset['sizeBytes']
        assert asset['sizeBytes']<=96*2**20
        if name.endswith('.glb'):
            verify_model(src/name,dst/name)
        elif name.endswith('.png'):
            with Image.open(dst/name) as image:
                assert image.size == ((2048,2048) if name.startswith('guilloche') else (4096,2048))
                if 'roughness' in name:
                    assert image.tobytes()==Image.open(src/name).getchannel('G').tobytes()
        else:
            assert name.endswith('.webp')
    pixels = 0
    for mat,bands in zip(ext['materials'],[32,24]):
        path = dst/paths[mat['texture']]
        assert path.stat().st_size<=8*2**20
        with Image.open(path) as image:
            assert image.n_frames == 1 and max(image.size)<=4096
            pixels+=image.width*image.height
            rgb=np.asarray(image)
            assert (rgb[0]==rgb[-1]).all()
            strips = rgb.mean(axis=(1,2))>45
            assert np.count_nonzero(strips[1:]!=strips[:-1])==2*bands
    assert pixels<=8388608
    assert total == m['totalBytes'] <= 160*2**20
    assert m['totalMegabytes']==round(total/2**20,2)
    print('OK:',len(paths),'assets,',pixels,'extra texels,',total,'bytes')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
