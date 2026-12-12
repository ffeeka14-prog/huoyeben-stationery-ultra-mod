"""Optional triangle collision tests. Requires VTK 9 and NumPy."""
from pathlib import Path
import sys
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray

from sculpt_nibs import Model, MODEL


def polydata(points,faces):
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points),deep=True))
    cells = vtk.vtkCellArray()
    data = np.column_stack((np.full(len(faces),3),faces)).astype('int64').ravel()
    cells.SetCells(len(faces),numpy_to_vtkIdTypeArray(data,deep=True))
    out = vtk.vtkPolyData()
    out.SetPoints(pts)
    out.SetPolys(cells)
    return out


def parts(model):
    for node in model.doc['nodes']:
        e = node['extras']
        if e['module'] not in ['nib','feed']:
            continue
        mesh = model.doc['meshes'][node['mesh']]
        kind = next((k for k in ['nibFace','contact','overfeed','inkMeniscus'] if e.get(k)), 'feed')
        prim, = mesh['primitives']
        p = model.array(prim['attributes']['POSITION']).astype('f8')*1000
        tri = model.array(prim['indices']).reshape(-1,3)
        for key,target in zip(['default']+mesh.get('extras',{}).get('targetNames',[]),
                              [{}]+prim.get('targets',[]),strict=True):
            xyz = p+(model.array(target['POSITION']).astype('f8')*1000 if target else 0)
            family = e['nibFamily']
            if kind=='contact':
                # Test each welded pad separately, including the music centre.
                centre = xyz[tri,2].mean(1)
                groups = np.sign(centre)
                if family=='music':
                    groups[np.abs(centre)<.385] = 0
                assert len(np.unique(groups))==(3 if family=='music' else 2)
                for side in np.unique(groups):
                    for scale in (.62,1.,1.65):
                        yield (family,kind,e['nibOption'],side,scale),polydata(xyz*[1,scale,scale],tri[groups==side])
            else:
                yield (family,kind,e.get('nibOption',e.get('feedOption')),key),polydata(xyz,tri)


def touches(a,b):
    f = vtk.vtkCollisionDetectionFilter()
    f.SetInputData(0,a)
    f.SetInputData(1,b)
    f.SetTransform(0,vtk.vtkTransform())
    f.SetTransform(1,vtk.vtkTransform())
    f.SetBoxTolerance(0)
    f.SetCellTolerance(0)
    f.SetNumberOfCellsPerNode(3)
    f.SetCollisionModeToFirstContact()
    f.Update()
    return f.GetNumberOfContacts()>0


def check(model):
    meshes = dict(parts(model))
    seats = welds = films = tabs = 0
    for key,mesh in meshes.items():
        family,kind,option = key[:3]
        if kind=='inkMeniscus':
            assert not touches(mesh,meshes[(family,'feed','vented','default')]),key
            films += 1
        if kind!='nibFace':
            continue
        for feed in ('rail','vented'):
            assert not touches(mesh,meshes[(family,'feed',feed,'default')]),(key,feed)
            seats += 1
        assert not touches(mesh,meshes[(family,'inkMeniscus','vented','default')]),key
        if family=='emperor':
            assert not touches(mesh,meshes[(family,'overfeed',option,'default')]),key
            tabs += 1
        for scale in (.62,1.,1.65):
            for side in ([-1,0,1] if family=='music' else [-1,1]):
                pad = meshes[(family,'contact',option,side,scale)]
                assert touches(mesh,pad),(key,side,scale)
                welds += 1
    assert (seats,welds,films,tabs)==(60,189,7,3)
    print(f'PASS {seats} seats, {welds} pad contacts, {films} ink films, {tabs} overfeeds.')


if __name__=='__main__':
    check(Model(Path(sys.argv[1])/MODEL))
