"""Finish the exposed skin, leaving contact, vent, underside and UVs in place."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from fabrication import unpack, frames
from feed_geometry import smooth, unit, FEEDS
from nib_stock import strike


def backing(p,uv,tri):
    # Identify each of the three planar projections in the 2.5 underside
    # chart. A simple V threshold also catches the rolled outside of 4 dies.
    under=np.zeros(len(uv),bool)
    for u,v in ((1,2),(0,2),(0,1)):
        du=.5+p[:,u]/8.5 if u else p[:,u]/18.
        dv=.024+p[:,v]*.0043
        under|=(abs(du-uv[:,0])<2.e-7)&(abs(dv-uv[:,1])<1.e-7)
    assert under.sum()>3100 and not np.any(np.ptp(under[tri].astype(int),axis=1))
    return under[tri[:,0]]


def draw_margin(p,n,f,back,pose):
    # Use the real outside edge at each station, including the independently
    # shaped shoulder morphs. Do not stamp generic curves across the vent.
    weld,ids=np.unique(p,axis=0,return_inverse=True)
    ids=ids.ravel()
    fixed=np.ones(len(weld),bool)
    fixed[ids[f]]=False
    fixed[ids[back]]=True
    x,y,z=p.T
    w=abs(z)
    live=np.unique(f)
    lock=fixed[ids]
    edge=live[lock[live]]
    xs=np.arange(1,17.6,.13)
    widths=[w[edge[abs(x[edge]-s)<.217]].max(initial=0) for s in xs]
    good=np.array(widths)>.1
    span=gaussian_filter1d(np.interp(xs,xs[good],np.array(widths)[good]),1.56)
    radius=np.interp(x,xs,span)
    lateral=radius-w
    track=lateral-.119*(1-smooth(4.4,7.87,x))
    # A crowned fold and a second shallow return. Widths follow each die.
    industrial=pose in ('industrial','pilot15','century')
    extra=1.106 if pose=='pelikanM800' else .77 if industrial else 1.
    fold=smooth(1.92,5.78,x)*(1-smooth(14.72,16.43,x))*smooth(.21,.68,w)
    fold*=smooth(.24,.71,n[:,1])
    profile=extra*(.0268*np.exp(-((track-.383)/.184)**2)
           -.0149*np.exp(-((track-.627)/.115)**2)
           +.0096*np.exp(-((track-.811)/.076)**2))
    emboss=profile*fold
    # Slight burnish either side of the actual cut(s), then a rounded
    # bright edge on the vent land. Derive distances from the physical
    # border, so round, heart, crescent and twin-punch tooling all work.
    nose=edge[(x[edge]>1.42)&(x[edge]<7.73)&(w[edge]<.671)&(n[edge,1]>.07)]
    vent=edge[(x[edge]>6.85)&(x[edge]<9.61)&(w[edge]<1.2)&(n[edge,1]>.1)]
    if len(nose):
        d=cKDTree(p[nose][:,[0,2]]).query(p[:,[0,2]])[0]
        lip=smooth(1.46,3.28,x)*(1-smooth(5.795,7.19,x))*smooth(.022,.069,d)
        emboss+=lip*(.013*np.exp(-((d-.098)/.092)**2)-.0067*np.exp(-((d-.304)/.139)**2))
    if len(vent):
        d=cKDTree(p[vent][:,[0,2]]).query(p[:,[0,2]])[0]
        rim=smooth(7.014,7.57,x)*(1-smooth(9.13,9.795,x))*smooth(.018,.058,d)
        emboss+=rim*(.0166*np.exp(-((d-.166)/.112)**2)-.0094*np.exp(-((d-.298)/.097)**2))
    # Form the belly between the shoulder rails, keeping the heel seated.
    emboss+=.026*np.exp(-((x-11.27)/3.16)**2)*np.exp(-(z/1.17)**2)*smooth(8.79,10.97,x)
    emboss*=smooth(.18,.74,n[:,1])*smooth(1.4,2.22,x)*(1-smooth(14.67,16.24,x))
    if pose=='emperor':
        emboss*=smooth(1.05,1.52,w)*(1-smooth(8.316,9.68,x))
    emboss[lock]=0.
    return strike(p,n,f,weld,ids,fixed,lock,emboss,pose)


def nib(model,node,mesh,k):
    stock=unpack(model,k)
    tri=stock['indices'].reshape(-1,3)
    p=stock['POSITION']*1000
    under=backing(p,stock['TEXCOORD_0'],tri)
    shell,back=tri[~under],tri[under]
    n=stock['NORMAL']
    base=node['extras']['nibFamily']
    after,normal=draw_margin(p,n,shell,back,base)
    t=stock['TANGENT']
    _,nt=frames(p,None,normal,t[:,:3],t[:,3])
    changed=(normal!=n).any(1)
    t[changed]=nt[changed]
    poses=[]
    for pose,target in zip(mesh.get('extras',{}).get('targetNames',[]),k.get('targets',[]),strict=True):
        dp=model.array(target['POSITION']).astype('f8')
        dn=model.array(target['NORMAL']).astype('f8')
        pp,nn=draw_margin(p+dp*1000,n+dn,shell,back,pose)
        dp[:,1]=(pp[:,1]-after[:,1])*.001
        poses.append(dict(POSITION=dp,NORMAL=nn-normal))
    stock.update(POSITION=after*.001,NORMAL=normal,targets=poses)
    return stock


def collector(model,k,node):
    # Finish only the underside of the exposed collector. Never change the
    # shank, the support lands or the channel carrying the meniscus.
    a=unpack(model,k)
    p=a['POSITION']*1000
    x,y,z=p.T
    family=node['extras']['nibFamily']
    vented=node['extras']['feedOption']=='vented'
    nose,start,count,_,_,_=FEEDS[family]
    depth=smooth(.23,.93,-y)*smooth(nose+.36,nose+2.71,x)*(1-smooth(14.87,15.54,x))
    # Symmetric variable width return channels. The centre rib remains
    # uninterrupted; the upper first half-millimetre stays as manufactured.
    z0=.336+.067*smooth(6.5,11,x)
    rail=abs(z)-z0
    recess=.043*np.exp(-(rail/.132)**2)-.021*np.exp(-((rail-.198)/.142)**2)
    g=.011*np.exp(-((abs(z)-.082)/.08)**2)
    if vented:
        corrugation=(x-start)/(15.36-start)*count
        land=smooth(start-.14,start+.96,x)
        g+=.0174*np.sin(2*np.pi*corrugation+.62)*land*smooth(.626,1.113,abs(z))
    else:
        g+=.031*np.exp(-((abs(z)-1.324)/.169)**2)*smooth(4.87,7.14,x)
    dy=depth*(recess+g)
    # Deform normal and tangent fields with the same tool by measuring
    # the change across each welded face, preserving every hard edge.
    q=p.copy()
    q[:,1]+=dy
    idx=a['indices'].reshape(-1,3)
    _,order=np.unique(p,axis=0,return_inverse=True)
    order=order.ravel()
    def field(points):
        l,c,r=points[idx].transpose(1,0,2)
        cross=np.cross(c-l,r-l)
        acc=np.zeros((order.max()+1,3))
        for i in range(3):
            np.add.at(acc,order[idx[:,i]],cross)
        return unit(acc)[order]
    n=a['NORMAL']
    t=a['TANGENT']
    nn,tt=frames(q,None,n+field(q)-field(p),t[:,:3],t[:,3])
    active=depth>0
    n[active]=nn[active]
    t[active]=tt[active]
    a['POSITION']=q*.001
    return a
