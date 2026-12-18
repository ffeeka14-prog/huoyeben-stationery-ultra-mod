"""Coin the front, preserve the slit, and reduce unprinted seam duplicates.

All dimensions are in local millimetres. A changed vertex is only permitted
in the free skin of the nib. The underside, mating edges, and every outside
vertex used by a wall are locked together, even across all three shape keys.
"""
import numpy as np
from scipy.sparse import csr_matrix, eye
from scipy.sparse.linalg import spsolve
from fabrication import unpack, frames
from feed_geometry import smooth, unit
from form_stock import FORMERS


def back_faces(uv,tri):
    # build_folio_ultra reserved the 0.005..0.045 gutter for the individually
    # projected polygons below the die. A few *printed* edge vertices also
    # enter this interval, so never classify from a vertex position alone.
    chart=uv[tri]
    spans=np.ptp(chart,axis=1)
    back=(chart[:,:,1].max(1)<=.045)&(spans[:,1]<.00041)&(spans[:,0]<.0102)
    back_ids=np.unique(tri[back])
    printed=np.unique(tri[~back])
    assert not np.intersect1d(back_ids,printed).size
    assert len(printed)+len(back_ids)==len(uv)
    assert len(back_ids)>19000 and len(printed)>4200
    return back


def coin(p,n,tri,back,pose):
    """Form a shallow swell over the shoulder, two lapped margins and the
    lips of the punch openings. Return the signed displacement in mm."""
    f=tri[~back]
    weld,ids=np.unique(p,axis=0,return_inverse=True)
    ids=ids.ravel()
    fixed=np.ones(len(weld),bool)
    fixed[ids[f]]=False
    fixed[ids[tri[back]]]=True
    locked=fixed[ids]
    x,y,z=p.T
    side=np.abs(z)
    w,heel=FORMERS.get(pose,FORMERS['classic'])[:2]
    width=w+(heel-w)*smooth(7.86,15.6,x)
    shoulder=smooth(5.13,7.79,x)*(1-smooth(14.42,16.15,x))
    t=side/width
    # Restrict the cutting tool to the crown. No blanket thickening of
    # the rolled wall. A gentler relief on the narrow industrial shoulder.
    wide=pose not in ('industrial','century','pilot15')
    pitch=.783 if wide else .758
    ridge=.037 if wide else .023
    if pose=='pelikanM800':
        pitch=.738
        ridge=.046
    if pose=='sailor21k':
        pitch=.824
    track=t-pitch+.032*(1-smooth(7.3,10.9,x))
    rail=(ridge*np.exp(-(track/.082)**2)
          -.013*np.exp(-((track+.093)/.058)**2)
          +.007*np.exp(-((track+.155)/.069)**2))
    roll=smooth(.32,.82,n[:,1])*smooth(.08,.32,side)
    press=rail*shoulder*roll
    # The twin blades have a very subtle crown each. The mirror band
    # next to the cut fades into the punched rim instead of crossing it.
    if pose!='music':
        tines=smooth(1.36,3.4,x)*(1-smooth(5.88,7.61,x))
        press+=tines*.021*np.exp(-((side-.237)/.197)**2)*smooth(.015,.066,side)
    # Follow the *actual* round, crescent, twin and heart vent edges
    # rather than baking a shared circular hole into the 4K texture.
    border=locked & (np.abs(z)<1.19)&(x>6.87)&(x<9.42)&(n[:,1]>.27)&(n[:,1]<.968)
    rim=np.unique(p[border][:,[0,2]],axis=0)
    local=(~locked)&(x>6.88)&(x<9.62)&(side<1.45)&(n[:,1]>.76)
    if len(rim):
        delta=p[local][:,None,[0,2]]-rim[None,:,:]
        r=np.sqrt((delta*delta).sum(2).min(axis=1))
        lip=.018*np.exp(-((r-.073)/.070)**2)-.0063*np.exp(-((r-.20)/.094)**2)
        press[local]+=smooth(.026,.059,r)*lip*smooth(6.997,7.5,x[local])*(1-smooth(9.14,9.55,x[local]))
    # The emperor is covered by a second sheet with very little clearance.
    # Avoid forming that region through the reservoir tab.
    if pose=='emperor':
        press*=smooth(.91,1.48,side)*(1-smooth(8.49,9.94,x))
    press*=smooth(.34,.71,n[:,1])
    press[locked]=0.
    return strike(p,n,f,weld,ids,fixed,locked,press,pose)


def strike(p,n,f,weld,ids,fixed,locked,press,pose):
    """Project prescribed heights onto bounded slopes, keeping seams fixed."""
    # Use a single value at each physical vertex even on a mirrored seam.
    depth=np.bincount(ids,press)/np.bincount(ids)
    shift=depth[ids]
    shift[abs(shift)<.000035]=0.
    assert np.max(np.abs(shift))<.058
    assert not np.any(shift[locked])
    # Keep x and z (blade width, section stations, slit and edge) fixed.
    after=p.copy()
    # Limit the extra slope on the original triangulation. Multiplying
    # all three heights on a sliver by a constant introduces a crease
    # in the next face. Instead project only the *height differences*
    # onto two linear bounds on the change of oriented area. Since the
    # displacements are parallel, there is no second-order cross term.
    a,b,c=p[f].transpose(1,0,2)
    surface=np.cross(b-a,c-a)
    base=unit(surface)
    support=ids[f]
    weak=(n[f].mean(1)*base).sum(1)<.29
    fixed[support[weak]]=True
    fixed[abs(depth)<.000035]=True
    if np.any(weak):
        # Also protect shading at the cusp, where three patches meet.
        fixed[support[np.any(np.isin(support,support[weak]),axis=1)]]=True
    disp=depth.copy()
    disp[fixed]=0.
    dst=np.repeat(support,2,axis=0)
    coef=np.stack((b-c,c-a,a-b),axis=1)[:,:,[2,0]].transpose(0,2,1).reshape(-1,3)
    coef[fixed[dst]]=0.
    limits=.148*np.repeat(np.linalg.norm(surface,axis=1),2)
    active=(np.abs(disp[dst]).max(1)>0)
    dst,coef,limits=dst[active],coef[active],limits[active]
    # Fit the relief with a small penalty for steep new facets. Reweight
    # only the violated bounds (the long thin chord beside a piercing
    # otherwise needs many iterations of pairwise edge smoothing).
    vs,col=np.unique(dst,return_inverse=True)
    constraints=csr_matrix(((coef/limits[:,None]).ravel(),col.ravel(),
                            np.arange(0,3*len(dst)+1,3)),shape=(len(dst),len(vs)))
    weights=np.full(len(dst),.000006)
    eye_n=eye(len(vs))
    heights=disp[vs]
    for _ in range(20):
        laplace=constraints.T@constraints.multiply(weights[:,None])
        values=spsolve(eye_n+laplace,heights)
        gradient=np.abs(constraints@values)
        if gradient.max()<=1:
            break
        weights[gradient>1]*=3.2
    assert gradient.max()<1.01,(pose,int((gradient>1).sum()),gradient.max())
    disp[vs]=values
    shift=disp[ids]
    assert np.max(abs(shift))<.058 and not np.any(shift[locked])
    after[:,1]=p[:,1]+shift
    # Apply the change of each face's slope to the split source normals.
    # Do not smooth a crease into an adjacent wall, or average across the slit.
    def directions(pts):
        a,b,c=pts[f].transpose(1,0,2)
        face=unit(np.cross(b-a,c-a))
        accum=np.zeros_like(weld)
        for corner in f.T:
            np.add.at(accum,ids[corner],face)
        return unit(accum)
    dn=(directions(after)-directions(p))[ids]
    affected=(~fixed[ids])&(np.linalg.norm(dn,axis=1)>.000003)
    normal=n.copy()
    normal[affected]=unit(n[affected]+dn[affected])
    return after,normal


def compact(terms,back):
    """Refit only the non-printing undersides to continuous planar charts.
    Share equal positions/normals in *all* poses within each such chart.
    Leave the printable face, print UV and triangle traversal intact.
    """
    tri=terms['indices'].reshape(-1,3)
    p=terms['POSITION']*1000
    a,b,c=p[tri[back]].transpose(1,0,2)
    cross=np.cross(b-a,c-a)
    axis=np.argmax(abs(cross),axis=1)
    face_class=2*axis+(np.take_along_axis(cross,axis[:,None],axis=1).ravel()>0)
    selected=np.unique(tri[~back])
    order=[selected]
    triangles=np.zeros_like(tri)
    triangles[~back]=np.searchsorted(selected,tri[~back])
    slices=[terms['TEXCOORD_0'][selected]]
    tangents=[terms['TANGENT'][selected]]
    all_posed=[terms['POSITION'],terms['NORMAL']]
    for state in terms['targets']:
        all_posed.extend([state['POSITION'],state['NORMAL']])
    signature=np.hstack(all_posed).astype('<f4')
    # A split at a dominant-axis change prevents UV fold-over. A co-planar
    # inner join is continuous, instead of having a tangent per triangle.
    for chart in range(6):
        faces=np.flatnonzero(back)[face_class==chart]
        if not len(faces):
            continue
        raw=tri[faces].ravel()
        _,which,remap=np.unique(signature[raw],axis=0,return_index=True,return_inverse=True)
        take=raw[which]
        triangles[faces]=remap.reshape(-1,3)+sum(map(len,order))
        order.append(take)
        u,v=[i for i in range(3) if i!=chart//2]
        du=(p[take,u]/18. if not u else .5+p[take,u]/8.5)
        dv=.024+p[take,v]*.0043
        coordinates=np.column_stack((du,dv))
        assert np.all((dv>.005)&(dv<.045)&(du>0)&(du<1))
        slices.append(coordinates)
        handed=(-1 if chart//2==1 else 1)*(1 if chart%2 else -1)
        along=np.broadcast_to(np.eye(3)[u],(len(take),3))
        tangents.append(frames(p[take],None,terms['NORMAL'][take],along,handed)[1])
    ids=np.concatenate(order)
    out=dict(POSITION=terms['POSITION'][ids],NORMAL=terms['NORMAL'][ids],
             TEXCOORD_0=np.vstack(slices),TANGENT=np.vstack(tangents),
             indices=triangles.reshape(-1,1),
             targets=[{k:v[ids] for k,v in state.items()} for state in terms['targets']])
    assert len(ids)<.52*len(p)
    for k in ['POSITION','NORMAL','TEXCOORD_0','TANGENT']:
        test=~back if k in ('TEXCOORD_0','TANGENT') else slice(None)
        assert np.array_equal(out[k][triangles[test]].astype('f4'),terms[k][tri[test]].astype('f4'))
    for before,after in zip(terms['targets'],out['targets'],strict=True):
        for k in before:
            assert np.array_equal(before[k][tri].astype('f4'),after[k][triangles].astype('f4'))
    return out


def press(model,node,mesh,k):
    stock=unpack(model,k)
    tri=stock['indices'].reshape(-1,3)
    back=back_faces(stock['TEXCOORD_0'],tri)
    family=node['extras']['nibFamily']
    names=[family]+mesh.get('extras',{}).get('targetNames',[])
    p=stock['POSITION']*1000
    n=stock['NORMAL']
    after,nn=coin(p,n,tri,back,names[0])
    axis=stock['TANGENT']
    _,tt=frames(after,None,nn,axis[:,:3],axis[:,3])
    changes=(nn!=n).any(1)
    axis[changes]=tt[changes]
    states=[]
    for name,target in zip(names[1:],k.get('targets',[]),strict=True):
        dp=model.array(target['POSITION']).astype('f8')
        dn=model.array(target['NORMAL']).astype('f8')
        formed,normal=coin(p+dp*1000,n+dn,tri,back,name)
        dp[:,1]=(formed[:,1]-after[:,1])*.001
        dn[:]=normal-nn
        states.append(dict(POSITION=dp,NORMAL=dn))
    stock.update(POSITION=after*.001,NORMAL=nn,targets=states)
    return compact(stock,back)
