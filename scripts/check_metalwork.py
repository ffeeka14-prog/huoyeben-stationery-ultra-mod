"""Audit 2.4 matrices and contact surfaces. Run on the uncompressed build."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from precision import KITS, Model, objects, digest
from check_precision import check_brush, check_model, seat_profile, surfaces, manifest


def run(baseline, master, kit):
    old=manifest(master)
    data=manifest(kit)
    assert old['version']=='2.3.0' and data['version']=='2.4.0'
    assert data['id']==old['id'] and data['schemaVersion']==1
    assert data['contributes']['models3d']==old['contributes']['models3d']
    assert len(data['assets'])==18
    assert [(a['file'],a['path']) for a in data['assets'][:8]]==[(a['file'],a['path']) for a in old['assets']]
    assert data['totalBytes']==sum(a['sizeBytes'] for a in data['assets'])
    for a in data['assets']:
        path=kit/a['file']
        assert digest(path)==a['sha256'] and path.stat().st_size==a['sizeBytes']
        if path.suffix=='.glb':
            continue
        with Image.open(path) as im:
            assert im.size==((512,256) if path.suffix=='.webp' else (2048,2048) if '2k' in path.name else (4096,2048))
            if 'normal' in path.name:
                assert np.max(np.abs(np.linalg.norm(np.asarray(im,dtype='f4')/127.5-1,axis=2)-1))<.008
            elif 'roughness' in path.name:
                assert abs(np.array(im).mean()-128)<1
    changed=seats=total=0
    for filename in KITS:
        original=Model(master/filename)
        model=Model(kit/filename)
        count,tri,poses=check_model(Model(baseline/filename),model)
        print(filename,count,tri,poses)
        total+=count
        assert original.doc['nodes']==model.doc['nodes']
        for (n,_,before),(_,_,after) in zip(objects(original),objects(model),strict=True):
            different=not np.array_equal(model.array(after['attributes']['POSITION']),original.array(before['attributes']['POSITION']))
            changed+=int(different)
            if n['extras'].get('nibFamily') or not different:
                for key in before['attributes']:
                    assert np.array_equal(original.array(before['attributes'][key]),model.array(after['attributes'][key]))
                assert np.array_equal(original.array(before['indices']),model.array(after['indices']))
                for old,new in zip(before.get('targets',[]),after.get('targets',[]),strict=True):
                    for key in old:
                        assert np.array_equal(original.array(old[key]),model.array(new[key]))
            if different and n['extras']['module']=='body':
                # Printed stations may have denser circumferential sampling.
                for prim,source in [(before,original),(after,model)]:
                    attr=prim['attributes']
                    p=source.array(attr['POSITION'])
                    uv=source.array(attr['TEXCOORD_0'])
                    outside=uv[:,1]>=0
                    a=np.unique(np.column_stack([p[outside,0],uv[outside,0]]),axis=0)
                    if source is original:
                        base=a
                    else:
                        assert np.allclose(a,base,atol=2e-6),n['name']
        if poses:
            groups=dict(surfaces(model))
            for (family,kind,grind,pose),blade in groups.items():
                if kind!='nibFace':
                    continue
                for support in ('vented','rail'):
                    stats=seat_profile(blade,groups[family,'feed',support,family])
                    assert .14<=stats[0]<=.26 and stats[1]<.34 and 0<stats[2]<=stats[-1]<.035
                    seats+=1
        if filename=='atelier.glb':
            check_brush(model)
    print(total,'parts,',changed,'refined,',seats,'nib / feed combinations')
    assert (total,changed,seats)==(174,59,60)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
