"""Reproducible Ultra 2.6 master. Only local files are read or written."""
from pathlib import Path
import json,sys,subprocess,shutil
from precision import KITS, Model, objects, digest, replace
from metalwork import seal
from filigree import share_streams
from metallic26 import trim
from pencils26 import office
from fibres26 import treatment
from veneer26 import colour_plates
from lapping import plates
import ribbon26, editions26

SCRIPTS=Path(__file__).resolve().parent
SOURCE='ba43db447bae1860e46a3052310b6debbc0a6c3679a3cf9b7ae267ae58629be1'

def finish_stock(src,out):
    out.mkdir(exist_ok=True,parents=True)
    for filename in KITS:
        m=Model(src/filename)
        work={}
        changes=[]
        for node,mesh,k in objects(m):
            name=node['name']
            try:
                if node["extras"].get("nibFace"):
                    stock=ribbon26.nib(m,node,mesh,k)
                elif node["extras"]["module"]=="feed" and not node["extras"].get("inkMeniscus"):
                    stock=ribbon26.collector(m,k,node)
                else:
                    stock=editions26.original(m,k,name) if filename=="folio-01.glb" else None
                    if stock is None:
                        stock=trim(m,k,name)
                    if stock is None:
                        stock=office(m,k,name)
                    if stock is None:
                        stock=treatment(m,k,name)
            except Exception:
                print('During',name,flush=True)
                raise
            if stock is not None:
                changes.append(name)
            else:
                stock={}
            # Source accessors may be shared. Capture all old views before
            # changing even one count in the accessor table.
            for key,index in k['attributes'].items():
                if key not in stock:
                    stock[key]=m.array(index)
            if 'indices' not in stock:
                stock['indices']=m.array(k['indices'])
            work[name]=stock
        if filename=="folio-01.glb":
            editions26.add_bodies(m,work)
        replace(m,work)
        share_streams(m)
        m.save(out/filename)
        print(filename,len(changes),'refined',', '.join(changes),flush=True)


def pack(raw,dist,host,d):
    dist.mkdir(parents=True,exist_ok=True)
    seal(d,raw)
    for a in d['assets']:
        file=a['file']
        if file in KITS:
            subprocess.run(['node',host/'scripts/assets/pack-glb-meshopt.mjs',raw/file,dist/file],check=True)
        else:
            shutil.copyfile(raw/file,dist/file)
    seal(d,dist)
    subprocess.run(['node',SCRIPTS/'verify_metalwork.mjs',raw,dist,host],check=True)
    subprocess.run(['node','scripts/check-ultra-dist.mjs',dist],check=True,cwd=host)


def build(master,work,host):
    assert digest(master/'manifest.json')==SOURCE
    d=json.loads((master/'manifest.json').read_text(encoding='utf-8'))
    for a in d['assets']:
        assert digest(master/a['file'])==a['sha256']
    work.mkdir(parents=True,exist_ok=False)
    old,raw,dist=work/'source',work/'stock',work/'dist'
    subprocess.run(['node',SCRIPTS/'unpack_stock.mjs',master,old,host],check=True)
    subprocess.run(['node',SCRIPTS/'verify_metalwork.mjs',old,master,host],check=True)
    finish_stock(old,raw)
    colour_plates(raw,d)
    plates(raw)
    d['contributes']['stationery']['bodies']=editions26.body_catalog()
    d.update(version='2.6.0',title='飞羽精工 · 四款笔身与雕花笔夹')
    pack(raw,dist,host,d)


if __name__=='__main__':
    if len(sys.argv)!=4:
        sys.exit('Usage: lapidary.py <2.5-dist> <new directory> <host source with dependencies>')
    build(*(Path(s).resolve() for s in sys.argv[1:]))
