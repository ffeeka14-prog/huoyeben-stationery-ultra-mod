"""Clearance, topology and version checks for Ultra 2.6. Run without -O."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from copy import copy
from check_profiles import manifest, digest, audit_mesh
from editions26 import body_catalog
from check_filigree import printed
from check_precision import check_model, check_brush, seat_profile, surfaces
from precision import KITS, Model, objects
from ribbon26 import backing


def release(old,dist):
    a,b=manifest(old),manifest(dist)
    assert (a['version'],b['version'])==('2.5.0','2.6.0')
    for key in ('schemaVersion','id','targetApp','category','author','license','nibFeelCompatible'):
        assert a[key]==b[key],key
    assert a['contributes']['models3d']==b['contributes']['models3d']
    before,now=(d['contributes']['stationery'] for d in (a,b))
    assert now['version']==1 and (before.keys()|{'bodies'})==now.keys()
    assert not before.get('bodies') and now['bodies']==body_catalog()
    for key in now.keys()-{'materials','bodies'}:
        assert before[key]==now[key]
    assert len(now['materials'])==18
    for p,q in zip(before['materials'],now['materials'],strict=True):
        for k in p.keys()-{'metalness','roughness','normalStrength'}:
            assert p[k]==q[k],(k,p['id'])
    paths={e['file'] for e in b['assets']}
    assert len(paths)==len(b['assets'])==24
    assert {p.name for p in dist.iterdir()}==paths|{'manifest.json'}
    assert sum(e['sizeBytes'] for e in b['assets'])==b['totalBytes']<32*1048576
    for oldfile,file in zip(a['assets'],b['assets'],strict=True):
        path=dist/file['file']
        assert oldfile['file']==file['file'] and oldfile['path']==file['path']
        assert path.stat().st_size==file['sizeBytes'] and digest(path)==file['sha256']
        assert oldfile['sha256']!=file['sha256'],file['file']
        if path.suffix=='.glb':
            continue
        with Image.open(path) as im:
            size=(512,256) if path.suffix=='.webp' else (2048,2048) if '2k' in path.name else (4096,2048)
            assert im.size==size
            im.load()
            if 'normal' in path.name:
                pixels=np.asarray(im,dtype='f4')/127.5-1
                assert np.max(abs(np.linalg.norm(pixels,axis=2)-1))<.008
                if '4k' in path.name:
                    assert np.max(abs(pixels[:94,:,:2]))<.0041
            elif 'roughness' in path.name:
                pixels=np.array(im)
                assert abs(pixels.mean()-128)<1 and np.ptp(pixels[:94])==0
            else:
                assert im.mode=='RGB' and np.ptp(np.asarray(im),axis=(0,1)).max()>0
    print('PASS 18 finishes, 24 updated assets,',b['totalBytes'],'bytes',flush=True)


def blade(m,k,target,attr):
    data=m.array(k['attributes'][attr]).astype('f8')
    return data+m.array(target[attr]) if target else data


def inspect_nib(src,dst,first,second):
    old=first['attributes']
    cur=second['attributes']
    assert np.array_equal(src.array(old['TEXCOORD_0']),dst.array(cur['TEXCOORD_0']))
    tri=src.array(first['indices']).reshape(-1,3)
    assert np.array_equal(tri,dst.array(second['indices']).reshape(-1,3))
    blank=src.array(old['POSITION']).astype('f8')*1000
    back=backing(blank,src.array(old['TEXCOORD_0']),tri)
    lock=np.unique(tri[back])
    peaks=[]
    for a,b in zip([None]+first.get('targets',[]),[None]+second.get('targets',[]),strict=True):
        x,y=[blade(m,k,v,'POSITION')*1000 for m,k,v in ((src,first,a),(dst,second,b))]
        assert np.array_equal(x[:,[0,2]],y[:,[0,2]])
        assert np.array_equal(x[lock],y[lock])
        assert np.array_equal(x[x[:,0]<1.35],y[x[:,0]<1.35])
        delta=abs(y[:,1]-x[:,1]).max()
        assert .0005<delta<.052,delta
        peaks.append(delta)
    return peaks


def baseline_contacts(m,k):
    p=m.array(k['attributes']['POSITION'])
    return np.unique(p[p[:,0]==0],axis=0)


def ring(name,p):
    # Confirm cut geometry as distinct from material changes.
    wide=name=='ClassicCapRing wide'
    x0,r,w=(103.11,7.283,.621) if wide else (48.15,5.705,.342)
    body=p[abs(p[:,0]-x0)<w]
    depth=r-np.linalg.norm(body[:,1:],axis=1)
    assert abs(depth.min())<.0001
    assert .02<np.percentile(depth,90)<.065
    assert .02<depth.max()<.065


def inspect_table(src,dst,expect):
    # Run the complete historic audit against the original prefix, then
    # validate each appended primitive with no predecessor independently.
    count=len(src.doc['nodes'])
    assert dst.doc['nodes'][:count]==src.doc['nodes']
    novel=dst.doc['nodes'][count:]
    assert len(novel)==(8 if expect else 0)
    if not novel:
        return dst
    d=dst.doc
    assert len(d['meshes'])==len(src.doc['meshes'])+len(novel)
    scene,=d['scenes']
    assert scene['nodes']==src.doc['scenes'][0]['nodes']+list(range(count,count+len(novel)))
    assert [n['extras']['variant'] for n in novel[::2]]==[b['variant'] for b in body_catalog()]
    for i,(n,_,k) in enumerate(list(objects(dst))[count:]):
        assert n['mesh']==len(src.doc['meshes'])+i
        e=n['extras']
        assert e['module']=='body' and e['variant']==novel[i//2*2]['extras']['variant']
        assert (e.get('overlay'),k['material'])==(('body-trim',5) if i%2 else (None,0))
        p,nor,t,uv=[dst.array(k['attributes'][key]).astype('f8') for key in ['POSITION','NORMAL','TANGENT','TEXCOORD_0']]
        f=dst.array(k['indices']).reshape(-1,3)
        assert len(np.unique(f))==len(t)==len(nor)==len(p)==len(uv)
        assert np.max(abs(np.linalg.norm(t[:,:3],axis=1)-1))<.0001
        assert np.max(abs((t[:,:3]*nor).sum(1)))<.0001 and (abs(t[:,3])==1).all()
        audit_mesh(p*1000,nor,f)
        if not i%2:
            assert np.isclose(p[:,0].min(),.049) and .126<p[:,0].max()<.131
            assert len(f)<=22000 and np.ptp(uv[:,0])>.99
            assert np.max(np.linalg.norm(p[:,1:],axis=1))<.0071
    prefix=copy(dst)
    prefix.doc=dict(d,nodes=d['nodes'][:count],scenes=[dict(scene,nodes=scene['nodes'][:count])])
    return prefix


def check(reference,old,work):
    release(old,work/'dist')
    seats,peaks=[],[]
    total=changed=poses=0
    for file in KITS:
        src=Model(work/'source'/file)
        dst=Model(work/'stock'/file)
        dst=inspect_table(src,dst,file=='folio-01.glb')
        n,t,pose=check_model(Model(reference/file),dst,verify_chart=printed)
        total+=n
        poses+=pose
        delta=0
        for (node,_,first),(_,_,second) in zip(objects(src),objects(dst),strict=True):
            attrs=node['extras']
            name=node['name']
            aa,bb=first['attributes'],second['attributes']
            def same(key):
                return np.array_equal(src.array(aa[key]),dst.array(bb[key]))
            if attrs.get('nibFace'):
                peaks.extend(inspect_nib(src,dst,first,second))
            if attrs.get('contact') or attrs.get('brushHair') or name.startswith('Brush hair'):
                p0,p1=baseline_contacts(src,first),baseline_contacts(dst,second)
                assert len(p0) and len(p1),name
                assert np.array_equal(p0.min(0),p1.min(0)) and np.array_equal(p0.max(0),p1.max(0)),name
                assert all((p1==v).all(1).any() for v in p0),name
            if (attrs.get('contact') and attrs.get('nibFamily')) or attrs.get('inkMeniscus') or attrs.get('overfeed'):
                assert all(same(k) for k in aa),name
            if name in ('ClassicCapRing wide','Collar'):
                ring(name,dst.array(bb['POSITION']).astype('f8')*1000)
            if not all(same(k) for k in aa):
                delta+=1
        changed+=delta
        print(file,n,'parts,',delta,'changed,',t,'faces over all variants,',pose,'nib poses',flush=True)
        if file=='atelier.glb':
            check_brush(dst)
        if not pose:
            continue
        group=dict(surfaces(dst))
        for (family,kind,grind,key),part in group.items():
            if kind!='nibFace':
                continue
            for support in ('rail','vented'):
                result=seat_profile(part,group[family,'feed',support,family])
                assert .14<=result[0]<=.26 and result[1]<.34 and 0<result[2]<=result[-1]<.035,(family,grind,key,result)
                seats.append(result)
    assert (total,poses,len(peaks),len(seats))==(174,30,30,60)
    print('PASS',total,'existing nodes + 8 additional,',changed,'existing revised;',poses,'posed dies, peak relief %.4f mm'%max(peaks))
    print('PASS 60 seats, 243000 samples, gap %.5f – %.5f mm'%(min(x[2] for x in seats),max(x[-1] for x in seats)))


if __name__=='__main__':
    if not __debug__:
        sys.exit('Assertions must be enabled')
    check(*map(Path,sys.argv[1:]))
