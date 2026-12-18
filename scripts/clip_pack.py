"""Write uncompressed, independent pen & clip GLBs for the V2 joint reader.

Keep these in a companion file. The original Ultra endpoint is used on C67
as well, and its version-1 stationery validator rejects 'parts' outright.
"""
from pathlib import Path
import json, struct, sys, subprocess
import numpy as np
from sculpt_nibs import Model
from check_profiles import digest, audit_mesh
from editions26 import EDITIONS, furniture, ANCHORS, LABELS, PRINTABLE
from birdwork import eagle, heron, swallow, peacock

CASTS={'eagle':('金雕 · 钩喙',eagle),'heron':('白鹭 · 长翎',heron),'swallow':('雨燕 · 双翼',swallow),'peacock':('孔雀 · 眼翎',peacock)}
PACKAGE='ultra-aviary'

def burnish(work):
    # The static part reader derives the bitangent from UV gradients.
    # Axial UVs on a narrowing quill make arbitrary triangular highlights.
    # Unwrap on physical polishing planes instead. Keep the surface welded
    # by reference and use a single, dimensional grain pitch on all solids.
    positions=work['POSITION']*1000
    f=work['indices'].reshape(-1,3)
    a,b,c=positions[f].transpose(1,0,2)
    n=np.cross(b-a,c-a)
    chart=np.argmax(abs(n),axis=1)
    tags,face=np.unique(f+chart[:,None]*len(positions),return_inverse=True)
    raw=tags%len(positions)
    planes=tags//len(positions)
    x,y,z=positions[raw].T
    u=np.where(planes==0,y,x)
    v=np.where(planes==2,y,z)
    return dict(POSITION=work['POSITION'][raw],NORMAL=work['NORMAL'][raw],
                indices=face.reshape(-1,1),
                TEXCOORD_0=np.column_stack([u*.021,v*.109]))


def store(out,name,slot,parts):
    buf=bytearray()
    streams=[]
    views=[]
    nodes=[]
    meshes=[]
    def entry(array,kind):
        element=kind=='indices'
        num=len(views)
        a=np.ascontiguousarray(array,dtype='<u2' if element else '<f4')
        assert np.isfinite(a).all()
        info=dict(componentType=5123 if element else 5126,count=len(a),bufferView=num,
                  type='SCALAR' if element else 'VEC'+str(a.shape[1]))
        if kind=='POSITION':
            info.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        streams.append(info)
        views.append(dict(buffer=0,byteOffset=len(buf),byteLength=a.nbytes,target=34963 if element else 34962))
        buf.extend(a.tobytes())
        buf.extend(b'\0'*(-len(buf)%4))
        return num
    faces=vertices=0
    low,high=np.inf,-np.inf
    for i,work in enumerate(parts):
        p=work['POSITION'].astype('<f4')
        f=work['indices'].astype('<u2')
        assert len(p)<65535 and work['indices'].min()>=0 and work['indices'].max()<len(p)
        audit_mesh(p.astype('f8')*1000,work['NORMAL'],f.reshape(-1,3))
        vertices+=len(p)
        faces+=len(f)//3
        assert faces<=60000 and len(work['TEXCOORD_0'])==len(p)
        low,high=min(low,p[:,0].min()),max(high,p[:,0].max())
        attributes={k:entry(work[k],k) for k in ('POSITION','NORMAL','TEXCOORD_0')}
        primitive=dict(attributes=attributes,indices=entry(f,'indices'))
        role='trim' if i else 'shell'
        label=name+('-trim' if i else '')
        nodes.append(dict(mesh=i,name=label,extras=dict(module=slot,role=role)))
        meshes.append(dict(name=label,primitives=[primitive]))
    glb=Model.__new__(Model)
    glb.bin=buf
    glb.doc=dict(asset=dict(version='2.0',generator='Huoyeben Ultra / Aviary',copyright='CC0-1.0'),
                 scene=0,scenes=[dict(nodes=list(range(len(nodes))))],nodes=nodes,meshes=meshes,
                 accessors=streams,bufferViews=views,buffers=[dict(byteLength=len(buf))])
    glb.save(out)
    ext=[round(float(v)*1000,4) for v in (low,high)]
    print(name,vertices,'vertices',faces,'triangles',out.stat().st_size,'bytes',ext)
    return ext


def delivery(host,parts):
    # Simplify first, before splitting the UV edges along the polishing
    # planes of the birds. Do not decimate lettering, jewels or body meshes.
    blob=bytearray()
    selected={}
    for name,values in parts.items():
        for i,work in enumerate(values):
            # The sweeping edge of the pierced swift is a continuous
            # polished silhouette. Keep its original topology throughout.
            if i or name=='swallow' or name.endswith(('-crown','-body')):
                continue
            limit=.005 if name in CASTS else .006
            p=work['POSITION']*1000
            f=work['indices']
            blob+=struct.pack('<II',len(p),f.size)
            blob+=p.astype('<f4').tobytes()
            blob+=np.column_stack((work['NORMAL'],work['TEXCOORD_0'])).astype('<f4').tobytes()
            blob+=f.astype('<u4').tobytes()
            blob+=struct.pack('<ff',limit,.49)
            selected[name]=work
    exe=Path(__file__).with_name('part_lod.mjs')
    result=subprocess.check_output(['node',exe,host],input=blob)
    offset=0
    reduced={}
    for name,work in selected.items():
        count,err=struct.unpack_from('<If',result,offset)
        offset+=8
        flat=np.frombuffer(result,dtype='<u4',count=count,offset=offset)
        offset+=count*4
        ids,remap=np.unique(flat,return_inverse=True)
        p=work['POSITION'][ids].astype('<f4').astype('f8')*1000
        audit_mesh(p,work['NORMAL'][ids],remap.reshape(-1,3))
        new={k:v[ids] for k,v in work.items() if k!='indices'}
        new['indices']=remap.reshape(-1,1)
        reduced[name]=(new,*parts[name][1:])
        print(name,len(work['indices'])//3,'->',count//3,'cost %.6f'%err)
    assert offset==len(result)
    return {**parts,**reduced}


def build(out,host):
    out.mkdir(parents=True,exist_ok=True)
    kit=dict(version=2,bodies=[],materials=[],parts=[],pens=[])
    doc=dict(schemaVersion=1,id=PACKAGE,title='飞羽 · 整笔与雕花笔夹',version='1.0.0',author='活页本+ · Ultra',
             category='stationery-3d',section='appearance',targetApp='huoyeben-plus >= 0.2.2D beta',
             license='CC0-1.0',assets=[],contributes=dict(stationery=kit))
    def register(name,label,slot,work,bases,anchor):
        f=out/(name+'.glb')
        bounds=store(f,name,slot,work)
        path='aviary/'+f.name
        doc['assets'].append(dict(file=f.name,path=path,sha256=digest(f),sizeBytes=f.stat().st_size))
        part=dict(id=name,label=label,slot=slot,model=path,fits=bases,anchorMm=anchor,extentMm=bounds)
        if slot in PRINTABLE:
            part['printableMm']=PRINTABLE[slot]
        kit['parts'].append(part)
    model=Model(out.parent/'stock/folio-01.glb')
    batches={name:(master(),) for name,(_,master) in CASTS.items()}
    for name in EDITIONS:
        for slot,work in furniture(model,name).items():
            batches[name+'-'+slot]=work
    ready=delivery(host,batches)
    for name,(label,_) in CASTS.items():
        register(name,label,'clip',(burnish(ready[name][0]),),['classic','facet','stream'],157)
    for name,(label,base,clip) in EDITIONS.items():
        refs={'clip':clip}
        for slot in ANCHORS:
            work=ready[name+'-'+slot]
            refs[slot]=name+'-'+slot
            # Grips are cut to a single nib and bore; the turned components
            # are interchangeable across all three base pens.
            fits=[base] if slot=='grip' else ['classic','facet','stream']
            register(refs[slot],label.split(' ')[0]+' · '+LABELS[slot],slot,work,fits,ANCHORS[slot])
        kit['pens'].append(dict(id=name,label=label,base=base,parts=refs))
    doc['totalBytes']=sum(a['sizeBytes'] for a in doc['assets'])
    meta=json.dumps(doc,ensure_ascii=False,indent=2).encode()+b'\n'
    (out/'manifest.json').write_bytes(meta)
    with (out/'Ultra-Aviary-1.0.0.hymod').open('wb') as file:
        file.write(struct.pack('<8sI',b'HYMOD001',len(meta)))
        file.write(meta)
        for a in doc['assets']:
            file.write((out/a['file']).read_bytes())
    return doc


if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('Usage: clip_pack.py <work>/aviary <host source with dependencies>')
    build(*map(Path,sys.argv[1:]))
