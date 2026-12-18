"""Physical checks on actual downloads from check_inscription.mjs."""
from pathlib import Path
import sys,json,struct,hashlib
from tempfile import TemporaryDirectory
import numpy as np
from check_aviary import geometry,bonded
from check_fit import polydata,touches
from precision import Model,objects


def inspect(directory):
    with TemporaryDirectory() as temp:
        ids=set()
        for key in ('personal','mixed','name','complex','facet','stream','octave','bamboo','column','luna'):
            data=(directory/(key+'.hymod')).read_bytes()
            magic,n=struct.unpack_from('<8sI',data)
            assert magic==b'HYMOD001'
            meta=json.loads(data[12:12+n])
            payload=data[12+n:]
            sha=hashlib.sha256(payload).hexdigest()
            assert meta['id']=='folio-band-'+sha[:16] and meta['id'] not in ids
            ids.add(meta['id'])
            assert sha==meta['assets'][0]['sha256']
            part,=meta['contributes']['stationery']['parts']
            assert part['slot']=='cap' and part['anchorMm']==99.8
            file=Path(temp)/'sample.glb'
            file.write_bytes(payload)
            model=Model(file)
            count=offset=0
            points=[]
            faces=[]
            for i,(node,_,prim) in enumerate(objects(model)):
                p,f=geometry(model,prim)
                assert (i==0)==(node['extras']['role']=='shell')
                if i==0:
                    shell=polydata(p,f)
                elif node['name']=='Incised band':
                    assert touches(shell,polydata(p,f)),key
                    low,high=p[:,0].min(),p[:,0].max()
                    assert 101<low<high<106 and abs(high-low-1.98)<.0001
                    centre=(low+high)/2
                    front=p[abs(p[:,0]-centre)<.635]
                    radial=np.linalg.norm(front[:,1:],axis=1)
                    depth=radial.max()-radial.min()
                    assert .014<=depth<=.0541,(key,depth)
                points.append(p)
                faces.append(f+offset)
                count+=len(f)
                offset+=len(p)
            assert count<=60000 and node['name']=='Incised band'
            xyz=np.vstack(points)
            assert np.allclose(part['extentMm'],[xyz[:,0].min(),xyz[:,0].max()],atol=.0001)
            solids=bonded(key,xyz,np.vstack(faces))
            print('PASS',key,solids,'attached solids,',count,'faces, %.4f mm recess'%depth)
        assert len(ids)==10


if __name__=='__main__':
    inspect(Path(sys.argv[1]))
