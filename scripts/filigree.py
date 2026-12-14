"""Ultra 2.5 authoring pass, with lossless stream interning before Meshopt."""
import sys, json, shutil, subprocess
from copy import deepcopy
from pathlib import Path
from precision import KITS, Model, objects, digest, replace
from metalwork import geometry, seal
from filigree_trim import trim
from nib_stock import press
from feed_seating import fit_feeds
from studio_details import finish

def share_streams(model):
    """Share *identical* buffer views. Retain attribute roles and all targets.

    Each view in this kit is tight, one accessor per view. Only static
    arrays with the very same payload and layout can share an accessor.
    Keep morph targets distinct from geometry attributes (Three.js assigns
    names to them) and do not merge similar floats.
    """
    doc = model.doc
    assert not any(doc.get(key) for key in ('skins','animations','images'))
    views, accessors, packed = [], [], bytearray()
    seen, remap = {}, {}
    def register(i,role):
        if (i,role) in remap:
            return remap[i,role]
        a = deepcopy(doc['accessors'][i])
        v = deepcopy(doc['bufferViews'][a.pop('bufferView')])
        assert v['buffer']==0 and not a.get('byteOffset') and not v.get('byteStride')
        v.pop('byteOffset',None)
        raw=model.array(i).tobytes()
        assert len(raw)==v['byteLength']
        key=role,json.dumps([a,v],sort_keys=True),raw
        if key not in seen:
            j=len(views)
            seen[key]=j
            v['byteOffset']=len(packed)
            a['bufferView']=j
            packed.extend(raw)
            packed.extend(b'\0'*(-len(packed)%4))
            views.append(v)
            accessors.append(a)
        remap[i,role]=seen[key]
        return seen[key]
    for mesh in doc['meshes']:
        for k in mesh['primitives']:
            k['indices']=register(k['indices'],'indices')
            for name,i in k['attributes'].items():
                k['attributes'][name]=register(i,name)
            for j,target in enumerate(k.get('targets',[])):
                for name,i in target.items():
                    target[name]=register(i,('shape',j,name))
    assert len(set(i for i,_ in remap))==len(doc['accessors'])
    print(len(model.bin)-len(packed),'bytes shared;',len(views),'views')
    model.bin=packed
    doc.update(accessors=accessors,bufferViews=views)
    doc['buffers'][0]['byteLength']=len(packed)

def finish_kit(src,out):
    out.mkdir(exist_ok=True,parents=True)
    for filename in KITS:
        model=Model(src/filename)
        patches=fit_feeds(model,machined=True) if filename=="folio-01.glb" else {}
        for node,mesh,k in objects(model):
            name=node['name']
            piece=press(model,node,mesh,k) if node["extras"].get("nibFace") else trim(model,name,k)
            if piece is None:
                piece=finish(model,name,k)
            if piece is not None:
                patches[name]=piece
        replace(model,patches)
        share_streams(model)
        model.save(out/filename)
        print(filename,len(patches),'refined',flush=True)

def build(master,work,host):
    assert digest(master/'manifest.json')=='5aab463e3554357db2c6e7ba685ca6947d4fdb5e12c15ff8aab12e606bbfd32f'
    d=json.loads((master/'manifest.json').read_text())
    for a in d['assets']:
        assert digest(master/a['file'])==a['sha256']
    work.mkdir(parents=True,exist_ok=False)
    base,raw,dist=work/'source',work/'stock',work/'dist'
    dist.mkdir()
    geometry(master,base)
    finish_kit(base,raw)
    from optical_stock import plates
    plates(raw,d)
    d.update(version='2.5.0',title='至臻精工 · 镶嵌天冠与层压纵纹')
    seal(d,raw)
    for a in d['assets']:
        file=a['file']
        if file in KITS:
            subprocess.run(['node',host/'scripts/assets/pack-glb-meshopt.mjs',raw/file,dist/file],check=True)
        else:
            shutil.copyfile(raw/file,dist/file)
    seal(d,dist)
    subprocess.run(['node','scripts/check-ultra-dist.mjs',dist],check=True,cwd=host)

if __name__=='__main__':
    if len(sys.argv)!=4:
        sys.exit('Usage: filigree.py <2.3-dist> <new directory> <host source with dependencies>')
    build(*(Path(s).resolve() for s in sys.argv[1:]))
