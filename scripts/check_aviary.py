"""Check live mount combinations, the offline archive and small castings."""
import json, struct, sys
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from check_profiles import audit_mesh
from check_fit import touches, polydata
from precision import Model, objects, digest
from clip_pack import CASTS, PACKAGE
from editions26 import ANCHORS,PRINTABLE,LABELS,EDITIONS


def geometry(model,k):
    pos=model.array(k['attributes']['POSITION']).astype('f8')*1000
    normal=model.array(k['attributes']['NORMAL']).astype('f8')
    faces=model.array(k['indices']).reshape(-1,3)
    audit_mesh(pos,normal,faces)
    return pos,faces


def bonded(name,raw,faces):
    # Keep the UV seam out of the component count. A casting may consist
    # of many closed shells, but each must be in contact with its support.
    p,weld=np.unique(raw,axis=0,return_inverse=True)
    tri=weld.ravel()[faces]
    a,b=tri.ravel(),np.roll(tri,-1,1).ravel()
    adj=csr_matrix((np.ones_like(a),(a,b)),shape=(len(p),len(p)))
    count,labels=connected_components(adj,directed=False)
    pieces=[tri[labels[tri[:,0]]==i] for i in range(count)]
    shapes=[polydata(p[f.ravel()],np.arange(f.size).reshape(-1,3)) for f in pieces]
    starts=np.array([p[f].min((0,1)) for f in pieces])
    ends=np.array([p[f].max((0,1)) for f in pieces])
    todo=set(range(count))
    attached={max(todo,key=lambda j:(ends[j]-starts[j])[0])}
    todo-=attached
    while todo:
        remaining=len(todo)
        for i in list(todo):
            for j in attached:
                if np.all(starts[i]<=ends[j]) and np.all(starts[j]<=ends[i]) and touches(shapes[i],shapes[j]):
                    todo.remove(i)
                    attached.add(i)
                    break
        assert len(todo)<remaining,(name,'loose casting',starts[list(todo)])
    return count


def part_files(path):
    file=path/'Ultra-Aviary-1.0.0.hymod'
    raw=file.read_bytes()
    magic,length=struct.unpack('<8sI',raw[:12])
    assert magic==b'HYMOD001' and length<512*1024
    meta=raw[12:12+length]
    assert meta==(path/'manifest.json').read_bytes()
    data=json.loads(meta)
    reg=data['contributes']['stationery']
    assert data['id']==PACKAGE and data['version']=='1.0.0' and reg['version']==2
    assert len(reg['pens'])==4 and len(reg['parts'])==20
    assert not reg['bodies'] and not reg['materials']
    assert len(raw)-(12+length)==data['totalBytes']<10*1024*1024
    assert len({p['model'] for p in reg['parts']})==20
    start=12+length
    table={}
    for part,a in zip(reg['parts'],data['assets'],strict=True):
        name=part['id']
        slot=part['slot']
        assert name not in table
        if slot=='clip':
            assert part['label']==CASTS[name][0] and part['anchorMm']==157
        else:
            variant,key=name.split('-')
            assert slot==key and part['anchorMm']==ANCHORS[slot]
            assert part.get('printableMm')==PRINTABLE.get(slot)
            assert part['label']==EDITIONS[variant][0].split(' ')[0]+' · '+LABELS[slot]
        if slot=='grip':
            assert part['fits']==[EDITIONS[variant][1]]
        else:
            assert sorted(part['fits'])==['classic','facet','stream']
        assert a['file']==name+'.glb' and part['model']==a['path']=='aviary/'+a['file']
        src=path/a['file']
        end=start+a['sizeBytes']
        assert raw[start:end]==src.read_bytes() and digest(src)==a['sha256']
        start=end
        model=Model(src)
        roots=model.doc['nodes']
        assert len(roots)==(1 if slot=='clip' or name=='luna-grip' else 2)
        parts=[]
        for i,(node,_,k) in enumerate(objects(model)):
            assert node['extras']==dict(module=slot,role='trim' if i else 'shell')
            p,f=geometry(model,k)
            assert len(p)<65536
            parts.append((p,f))
        p=np.vstack([g[0] for g in parts])
        f=np.vstack([part[1]+(len(parts[0][0]) if i else 0) for i,part in enumerate(parts)])
        assert len(f)<=60000 and np.abs(p[:,1:]).max()<={'clip':12,'crown':8,'grip':7,'cap':10,'body':9}[slot]
        assert np.allclose([p[:,0].min(),p[:,0].max()],part['extentMm'],atol=.0001)
        assert bonded(name,p,f)>0
        table[name]=parts
    assert start==len(raw)
    for pen,(variant,(label,base,clip)) in zip(reg['pens'],EDITIONS.items(),strict=True):
        assert pen==dict(id=variant,label=label,base=base,
                         parts=dict(clip=clip,**{s:variant+'-'+s for s in ANCHORS}))
        assert set(pen['parts'].values())<=table.keys()
    print('PASS archive',len(raw),'bytes',digest(file))
    return table


def check(stock,path):
    model=Model(stock/'folio-01.glb')
    files=part_files(path)
    keys=('classic','facet','stream')
    seats={key:{} for key in ANCHORS}
    clips={id:files[id][0] for id in CASTS}
    for n,_,k in objects(model):
        a=n['extras']
        slot=a['module']
        if slot in seats and not a.get('overlay') and n['name']!='CrownInlay':
            raw=geometry(model,k)
            seats[slot][a['variant']]=polydata(*raw)
            if slot=='body' and a['variant'] in EDITIONS:
                other=files[a['variant']+'-body'][0]
                assert all(np.array_equal(o,c) for o,c in zip(raw,other,strict=True))
        elif slot=='clip':
            clips[n['name']]=geometry(model,k)
    for slot in ('cap','grip','crown'):
        for name in EDITIONS:
            seats[slot][name]=polydata(*files[name+'-'+slot][0])
    assert len(clips)==7 and all(len(g)==7 for g in seats.values())
    for name,(p,f) in clips.items():
        count=bonded(name,p,f)
        x=p[f,0]
        for label,mask,target in [('toe',x.max(1)<130,True),
                                  ('arch',(x.min(1)>=130)&(x.max(1)<=149),False),
                                  ('joint',x.min(1)>=150,True)]:
            assert mask.any()
            part=polydata(p,f[mask])
            for cap,shell in seats['cap'].items():
                assert touches(shell,part)==target,(cap,name,label)
        print(name,count,'connected solids,',len(f),'faces')
    print('PASS all 49 cap/clip combinations, toe, arch and root')
    for i,body in seats['body'].items():
        for slot in ('cap','grip'):
            for j,other in seats[slot].items():
                assert touches(body,other),(slot,i,j)
    mates=0
    for i,cap in seats['cap'].items():
        for j,crown in seats['crown'].items():
            # An unmodified factory cap and its crown share a selector. A
            # v2 item in either slot is an independent selection.
            if i in keys and j in keys and i!=j:
                continue
            assert touches(cap,crown),(i,j)
            mates+=1
    assert mates==43
    print('PASS 49 barrel/grip joints, 49 posted caps and',mates,'crown sockets')


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
