"""Ultra 2.4 authoring pass over the pristine 2.3.0 uncompressed kit."""
import sys, json, shutil, subprocess
from pathlib import Path
from precision import KITS, Model, objects, digest, replace
from goldsmith import upgrade

def geometry(src,out):
    out.mkdir(exist_ok=True,parents=True)
    for fn in KITS:
        m=Model(src/fn)
        changed={}
        for node,_,k in objects(m):
            name=node['name']
            try:
                stock=upgrade(m,name,k)
            except Exception:
                print('Failed:',name)
                raise
            if stock is not None:
                changed[name]=stock
        replace(m,changed)
        m.save(out/fn)
        print(fn,len(changed),list(changed))

def seal(data,out):
    total=0
    for a in data['assets']:
        path=out/a['file']
        size=path.stat().st_size
        assert 0<size<96*1048576
        a.update(sha256=digest(path),sizeBytes=size)
        total+=size
    assert total<160*1048576
    data.update(totalBytes=total,totalMegabytes=round(total/1048576,2))
    (out/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(out,total,total/1048576,'MiB',flush=True)

def build(src,work,app):
    from atelier_finish import apply
    assert digest(src/'manifest.json')=='5aab463e3554357db2c6e7ba685ca6947d4fdb5e12c15ff8aab12e606bbfd32f'
    data=json.loads((src/'manifest.json').read_text())
    for a in data['assets']:
        assert digest(src/a['file'])==a['sha256']
    raw,packed=work/'stock',work/'dist'
    work.mkdir(parents=True,exist_ok=False)
    packed.mkdir()
    geometry(src,raw)
    for name in ['jade-fine.webp','ocean-wide.webp']:
        shutil.copyfile(src/name,raw/name)
    apply(raw,data)
    data.update(version='2.4.0',title='至臻精工 · 压纹笔夹与缎面金属')
    seal(data,raw)
    for a in data['assets']:
        f=a['file']
        if f in KITS:
            subprocess.run(['node',app/'scripts/assets/pack-glb-meshopt.mjs',raw/f,packed/f],check=True)
        else:
            shutil.copyfile(raw/f,packed/f)
    seal(data,packed)
    subprocess.run(['node','scripts/check-ultra-dist.mjs',packed.resolve()],check=True,cwd=app)

if __name__=='__main__':
    if len(sys.argv)!=4:
        sys.exit('Usage: metalwork.py <2.3-dist> <new directory> <host source with dependencies>')
    build(*(Path(p).resolve() for p in sys.argv[1:]))
