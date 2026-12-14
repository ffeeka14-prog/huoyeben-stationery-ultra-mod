"""Verify 2.5 with the original raw 2.2 and 2.4 kits. NumPy and Pillow."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from precision import KITS, Model, objects, digest
from check_precision import check_brush, check_model, seat_profile, surfaces, manifest


def printed(old,ref,new,k,name):
    a=old.array(ref['attributes']['TEXCOORD_0'])
    b=new.array(k['attributes']['TEXCOORD_0'])
    j=old.array(ref['indices']).reshape(-1,3)
    i=new.array(k['indices']).reshape(-1,3)
    assert len(j)==len(i) and len(b)<.52*len(a),name
    # An independent check of the source chart. Only a compact triangle
    # placed wholly in the spare strip can have its UV reassigned.
    delta=np.ptp(a[j],axis=1)
    gutter=(a[j][:,:,1].max(1)<=.045)&(delta[:,0]<.0102)&(delta[:,1]<.00041)
    assert np.array_equal(a[j[~gutter]],b[i[~gutter]]),name
    assert len(np.unique(i[~gutter]))>4200
    unprinted=b[i[gutter]]
    assert .005<unprinted[:,:,1].min()<unprinted[:,:,1].max()<.045
    assert 0<unprinted[:,:,0].min()<unprinted[:,:,0].max()<1
    return gutter


def forming(source,before,result,after,name):
    gutter=printed(source,before,result,after,name)
    def posed(model,k,delta,attribute):
        f=model.array(k['indices']).reshape(-1,3)
        data=model.array(k['attributes'][attribute]).astype('f8')
        if delta:
            data+=model.array(delta[attribute])
        return data[f]
    def normal(points):
        a,b,c=points.transpose(1,0,2)
        n=np.cross(b-a,c-a)
        return n/np.linalg.norm(n,axis=1)[:,None]
    peaks=[]
    for a,b in zip([{}]+before.get('targets',[]),[{}]+after.get('targets',[]),strict=True):
        src=posed(source,before,a,'POSITION')
        dst=posed(result,after,b,'POSITION')
        assert np.array_equal(src[:,:,[0,2]],dst[:,:,[0,2]]),name
        assert np.array_equal(src[gutter],dst[gutter]),name
        assert np.array_equal(posed(source,before,a,'NORMAL')[gutter],posed(result,after,b,'NORMAL')[gutter]),name
        assert np.array_equal(src[src[:,:,0]<.00135],dst[src[:,:,0]<.00135]),name
        assert np.min((normal(src)*normal(dst)).sum(1))>.975,name
        heights=np.abs(dst[:,:,1]-src[:,:,1])*1000
        assert .001<heights.max()<.058,(name,heights.max())
        peaks.append(heights.max())
    return peaks


def check_pack(base,folder):
    a,b=manifest(base),manifest(folder)
    assert (a['version'],b['version'])==('2.4.0','2.5.0')
    assert a['id']==b['id'] and a['schemaVersion']==b['schemaVersion']==1
    assert a['contributes']['models3d']==b['contributes']['models3d']
    old=a['contributes']['stationery']
    data=b['contributes']['stationery']
    assert [(m['id'],m['kind']) for m in old['materials']]==[(m['id'],m['kind']) for m in data['materials'][:len(old['materials'])]]
    assert all(data[key]==value for key,value in old.items() if key!='materials')
    assert len(data['materials'])==len({m['id'] for m in data['materials']})==18
    assert len(b['assets'])==len({e['file'] for e in b['assets']})==24
    names=lambda d:[(e['path'],e['file']) for e in d['assets']]
    assert names(b)[:len(a['assets'])]==names(a)
    assert sum(e['sizeBytes'] for e in b['assets'])==b['totalBytes']<40*1048576
    for asset in b['assets']:
        path=folder/asset['file']
        assert path.stat().st_size==asset['sizeBytes'] and digest(path)==asset['sha256'],path
        if path.suffix=='.glb':
            continue
        with Image.open(path) as im:
            assert im.size==((512,256) if path.suffix=='.webp' else (2048,2048) if '2k' in path.name else (4096,2048))
            if 'normal' in path.name:
                pixels=np.asarray(im,dtype='f4')/127.5-1
                assert np.max(abs(np.linalg.norm(pixels,axis=2)-1))<.008
                if '4k' in path.name:
                    assert np.max(abs(pixels[:94,:,:2]))<.0041
            elif 'roughness' in path.name:
                pixels=np.array(im)
                assert abs(pixels.mean()-128)<1 and np.ptp(pixels[:94])==0,(pixels.mean(),np.ptp(pixels[:94]))
    print('PASS',folder,len(b['assets']),'assets',b['totalBytes'],'bytes',flush=True)


def run(baseline,master,kit):
    check_pack(master,kit)
    counts=changed=poses=0
    peaks=[]
    seats=[]
    for file in KITS:
        source=Model(master/file)
        result=Model(kit/file)
        assert source.doc['nodes']==result.doc['nodes']
        n,t,p=check_model(Model(baseline/file),result,verify_chart=printed)
        counts+=n
        poses+=p
        delta=0
        for (node,_,before),(_,_,after) in zip(objects(source),objects(result),strict=True):
            name=node['name']
            a=node['extras']
            if a.get('nibFace'):
                peaks.extend(forming(source,before,result,after,name))
            equal=lambda key:np.array_equal(source.array(before['attributes'][key]),result.array(after['attributes'][key]))
            # The metal pads, ink films and reservoir tab have no new finish.
            # A fibre tip may change shading or subdivide its contact line.
            # Its footprint remains exactly the 2.4 bearing, in all axes.
            if a.get('contact') or a.get('brushHair'):
                def bearing(m,k):
                    pts=m.array(k['attributes']['POSITION'])
                    return np.unique(pts[pts[:,0]==0],axis=0)
                first=bearing(source,before)
                second=bearing(result,after)
                assert len(first) and len(second),name
                assert np.array_equal(first.min(0),second.min(0)) and np.array_equal(first.max(0),second.max(0)),name
                for pt in first:
                    assert (second==pt).all(1).any(),name
            if (a.get('contact') and a.get('nibFamily')) or a.get('inkMeniscus') or a.get('overfeed'):
                assert all(equal(key) for key in before['attributes']),name
            if not all(equal(k) for k in before['attributes']):
                delta+=1
            if a['module']=='body' and not equal('POSITION'):
                def stations(model,attrs):
                    uv=model.array(attrs['TEXCOORD_0'])
                    p=model.array(attrs['POSITION'])
                    visible=uv[:,1]>=0
                    return np.unique(np.c_[p[visible,0],uv[visible,0]],axis=0)
                assert np.allclose(stations(source,before['attributes']),stations(result,after['attributes']),atol=2.e-6),name
        changed+=delta
        print(file,n,'parts,',delta,'revised,',t,'triangles across all choices,',p,'poses',flush=True)
        if file=='atelier.glb':
            check_brush(result)
        if not p:
            continue
        groups=dict(surfaces(result))
        for (family,kind,grind,pose),blade in groups.items():
            if kind!='nibFace':
                continue
            for support in ('rail','vented'):
                sample=seat_profile(blade,groups[family,'feed',support,family])
                assert .14<=sample[0]<=.26 and sample[1]<.34 and 0<sample[2]<=sample[-1]<.035,(family,grind,pose,support,sample)
                seats.append(sample)
    assert (counts,poses,len(peaks),len(seats))==(174,30,30,60)
    print('PASS',counts,'parts,',changed,'revised,',poses,'posed dies, peak relief %.4f mm'%max(peaks))
    print('PASS 60 seats, 243000 samples, gap %.5f – %.5f mm'%(min(x[2] for x in seats),max(x[-1] for x in seats)))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
