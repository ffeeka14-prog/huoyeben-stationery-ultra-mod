"""Audit the new mesh against its 2.1 baseline. Requires Python 3.10+ and NumPy."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from sculpt_nibs import Model, MODEL, SOURCE, FAMILIES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(folder):
    return json.loads((folder/'manifest.json').read_text(encoding='utf-8'))


def audit_mesh(p,normal,indices):
    """Check physical, welded topology across UV seams and face orientations."""
    assert np.isfinite(p).all() and np.isfinite(normal).all()
    assert np.max(np.abs(np.linalg.norm(normal,axis=1)-1))<.002
    a,b,c = p[indices].transpose(1,0,2)
    face = np.cross(b-a,c-a)
    assert np.min(np.linalg.norm(face,axis=1))>1.e-12
    assert np.min(np.sum(face*normal[indices].mean(1),axis=1))>0.
    unique,ids = np.unique(p,axis=0,return_inverse=True)
    f = ids.reshape(-1)[indices]
    # One edge in each direction per welded edge. This detects cracks,
    # non-manifold attachments and wrong winding, including hidden end caps.
    start,end = f.ravel().astype('i8'),np.roll(f,-1,axis=1).ravel().astype('i8')
    forward = np.sort(start*len(unique)+end)
    assert np.all(np.diff(forward)>0)
    assert np.array_equal(forward,np.sort(end*len(unique)+start))


def check_model(old,new):
    a,b = old.doc,new.doc
    for key in a.keys()-{'nodes','scenes','meshes','buffers','bufferViews','accessors'}:
        assert a[key]==b[key],key
    assert len(b['nodes'])==len(a['nodes'])+18
    assert b['scenes'][0]['nodes']==a['scenes'][0]['nodes']+list(range(len(a['nodes']),len(b['nodes'])))
    assert len(new.bin)==b['buffers'][0]['byteLength']
    for i,source in enumerate(a['nodes']):
        expected = source
        if source['extras']['module']=='feed':
            expected = dict(source,extras=dict(source['extras'],nibFamily='classic'))
        assert b['nodes'][i]==expected,source['name']
        assert a['meshes'][source['mesh']]==b['meshes'][source['mesh']]
    changed = set()
    poses = set()
    feeds = set()
    for node in b['nodes']:
        e = node['extras']
        m = b['meshes'][node['mesh']]
        k, = m['primitives']
        attrs = k['attributes']
        if e['module']=='feed':
            key = (e['nibFamily'],e['feedOption'],bool(e.get('inkMeniscus')))
            assert key not in feeds
            feeds.add(key)
            assert k['material']==(2 if key[2] else 7)
            changed.update([*attrs.values(),k['indices']])
        elif e.get('nibFace') or e.get('overfeed'):
            changed.update(attrs[key] for key in ['POSITION','NORMAL','TANGENT'])
            for target in k.get('targets',[]):
                changed.update(target.values())
        else:
            continue
        indices = new.array(k['indices']).reshape(-1,3)
        normal = new.array(attrs['NORMAL']).astype('f8')
        tangent = new.array(attrs['TANGENT'])
        assert np.max(np.abs((normal*tangent[:,:3]).sum(1)))<.003
        assert np.max(np.abs(np.linalg.norm(tangent[:,:3],axis=1)-1))<.003
        assert np.all(np.abs(tangent[:,3])==1)
        for name,target in zip([e['nibFamily']]+m.get('extras',{}).get('targetNames',[]),
                               [{}]+k.get('targets',[]),strict=True):
            def posed(model,attr):
                return model.array(attrs[attr]).astype('f8')+(model.array(target[attr]) if target else 0)
            p = posed(new,'POSITION')*1000
            audit_mesh(p,posed(new,'NORMAL'),indices)
            if not e.get('nibFace'):
                continue
            before = posed(old,'POSITION')*1000
            locked = before[:,0]>=17.24
            assert np.array_equal(before[locked],p[locked])
            assert p[:,0].min()>.17
            for sign in (-1,1):
                cheek = p[(p[:,0]>7)&(p[:,0]<14.5)&(sign*p[:,2]>2.)]
                assert cheek[:,1].min()<-.63
            poses.add((name,e['nibOption']))
            if e['nibOption']=='round':
                visible = p[p[:,0]<15.70]
                far = np.argmax(visible[:,2])
                print('%-12s shoulder x %.2f mm, span %.2f mm, edge y %.2f mm' %
                      (name,visible[far,0],np.ptp(visible[:,2]),visible[:,1].min()))
    assert len(poses)==30
    assert feeds=={(f,o,ink) for f in FAMILIES for o,ink in [('rail',False),('vented',False),('vented',True)]}
    for i,acc in enumerate(b['accessors']):
        values = new.array(i)
        if i not in changed:
            assert acc==a['accessors'][i] and old.array(i).tobytes()==values.tobytes(),i
        else:
            assert np.isfinite(values).all()
            if 'min' in acc:
                assert acc['min']==values.min(0).tolist() and acc['max']==values.max(0).tolist()
    print('PASS 21 blades + 9 poses, 3 tabs, 14 feeds, 7 ink films. Closed seams, orientation, slots, UVs and protected data.')


def check_pack(src,dst):
    v1,v2 = manifest(src),manifest(dst)
    for k in ['schemaVersion','id','contributes','nibFeelCompatible']:
        assert v1[k]==v2[k]
    assert len(v2['contributes']['models3d'])==6
    assert v2['version']=='2.2.0' and v2['totalBytes']==sum(x['sizeBytes'] for x in v2['assets'])<160*1048576
    for old_item,item in zip(v1['assets'],v2['assets'],strict=True):
        assert old_item['path']==item['path'] and old_item['file']==item['file']
        path = dst/item['file']
        assert item['sizeBytes']==path.stat().st_size<96*1048576 and item['sha256']==digest(path)
        if path.name!=MODEL:
            assert old_item==item
    print('PASS file sizes, six slots, 8 SHA-256 hashes and package manifest.')


if __name__=='__main__':
    src,dst = map(Path,sys.argv[1:])
    assert digest(src/MODEL)==SOURCE
    check_model(Model(src/MODEL),Model(dst/MODEL))
    check_pack(src,dst)
