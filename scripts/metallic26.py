"""Relief dies, rolled springs, cap trim and polished tool steel, in mm."""
import numpy as np
from fabrication import join, frames, unpack, loft
from feed_geometry import smooth
from studio_details import reframe
from birdwork import eagle, peacock, deck
from springs import bent_wire, tubing
from hallmark26 import inscription


def keeper(rows):
    # Round the underside of the swaged button. It must catch on either
    # of the slimmer caps even when a user mixes caps and springs.
    from scipy.interpolate import PchipInterpolator
    stations=np.asarray(rows)
    t=stations[:,0]
    x=np.sort(np.r_[t,(t[:-1]+t[1:])*.5])
    w,low,high=PchipInterpolator(t,stations[:,1:])(x).T
    theta=np.arange(18)*np.pi/9
    z=w[:,None]*np.sin(theta)
    y=(low+high)[:,None]/2+(high-low)[:,None]/2*np.cos(theta)
    return loft(np.stack((np.broadcast_to(x[:,None],y.shape),y,z),axis=2))


def lands(classic):
    if classic:
        shoe=keeper([(117.89,.091,7.208,7.313),(118.042,.478,6.997,7.324),
                     (118.308,.799,6.781,7.345),(118.664,.891,6.729,7.402),
                     (118.93,.865,6.762,7.45),(119.293,.737,6.914,7.458),
                     (119.652,.532,7.146,7.466),(119.994,.153,7.35,7.439)])
        pin=keeper([(159.465,.57,6.624,6.799),(159.676,.957,6.381,6.739),
                    (159.914,1.103,5.866,6.665),(160.088,1.094,5.431,6.632),
                    (160.272,1.071,5.192,6.535),(160.558,.942,5.147,6.403),
                    (160.731,.858,5.227,6.324),(160.928,.679,5.52,6.17),
                    (161.067,.384,5.714,5.93)])
        return [shoe,pin]
    return [keeper([(122.224,.156,6.851,6.91),(122.459,.466,6.78,6.921),
                    (122.812,.711,6.68,6.932),(123.115,.698,6.707,6.943),
                    (123.464,.481,6.79,6.961),(123.742,.115,6.891,6.969)])]


def leaf_die(stock,name):
    # Fit a new low-relief casting to the crest of the signed-off spring,
    # without moving its toe or its bend into the crown collar.
    classic=name=='ClassicClip'
    overlay=eagle(mini=True) if classic else peacock(mini=True)
    base=stock['POSITION']*1000
    axis,group=np.unique(base[:,0],return_inverse=True)
    crest=np.full(len(axis),-np.inf)
    np.maximum.at(crest,group,base[:,1])
    p=overlay['POSITION']*1000
    x,y,z=p.T
    x0,x1=(121.68,155.74) if classic else (125.98,153.78)
    sx=(x1-x0)/np.ptp(x)
    sy,sz=(.431,.471) if classic else (.458,.5)
    X=x0+(x-x.min())*sx
    Z=sz*z
    fall=.126 if classic else .079
    def top(t):
        return np.interp(t,axis,crest)
    Y=top(X)-fall*Z*Z+sy*(y-deck(x,z))-(.045 if classic else .051)
    overlay['POSITION']=np.column_stack((X,Y,Z))*.001
    # Transform normals by inverse transpose of the curved die. Smooth
    # changing slope over the same range as a burnishing tool.
    dy=sx*(top(X+.58)-top(X-.58))/1.16-sy*(deck(x+.43,z)-deck(x-.43,z))/.86
    dz=(.088*sy-2*fall*sz*sz)*z
    nx,ny,nz=overlay['NORMAL'].T
    n=np.column_stack([(nx-dy*ny/sy)/sx,ny/sy,(nz-dz*ny/sy)/sz])
    tt=overlay['TANGENT']
    tx,ty,tz=tt[:,:3].T
    t=np.column_stack([sx*tx,sy*ty+dy*tx+dz*tz,sz*tz])
    overlay['NORMAL'],overlay['TANGENT']=frames(p,None,n,t,tt[:,3])
    return join(stock,overlay,*lands(classic))


def rolled_wire():
    # Draw the two long limbs into a shallow oval. Preserve the turn
    # contacting the cap and the exact width where it enters the sockets.
    old=bent_wire(32)
    p=old['POSITION'][:133*33].reshape(133,33,3)[:,:32]*1000
    mid=p.mean(axis=1,keepdims=True)
    r=p-mid
    x=mid[:,:,0]
    t=smooth(125.21,132.71,x)*(1-smooth(151.61,156.51,x))
    # Three small rings before the roots turn under, followed by a soft
    # relief. Increase longitudinal sampling only next to the mill.
    from scipy.interpolate import CubicSpline
    time=np.arange(len(mid))
    dense=[]
    for i in time[:-1]:
        n=7 if 152.4<x[i,0]<156.2 else 1
        dense.extend(i+np.arange(n)/n)
    dense=np.r_[dense,len(time)-1]
    r[:,:,1]*=1-.116*t
    r[:,:,2]*=1+.077*t
    p=CubicSpline(time,mid+r,axis=0)(dense)
    mid=p.mean(axis=1,keepdims=True)
    x=mid[:,:,0]
    shoulder=.067*smooth(153.44,153.83,x)*(1-smooth(155.38,155.68,x))
    for loc in [153.916,154.58,155.214]:
        shoulder-=.104*np.exp(-((x-loc)/.124)**2)
    return tubing(mid+(p-mid)*(1+shoulder[:,:,None]))


def folded(stock):
    # Crisp the raised margins of the thin shanks of the second kit.
    p=stock['POSITION']*1000
    x,y,z=p.T
    axial,ii=np.unique(x,return_inverse=True)
    width=np.zeros(len(axial))
    np.maximum.at(width,ii,abs(z))
    rel=z/width[ii]
    n=stock['NORMAL'].copy()
    u=(x-x.min())/np.ptp(x)
    body=smooth(.079,.279,u)*(1-smooth(.794,.955,u))
    rim=smooth(.54,.924,n[:,1])*(1-smooth(.85,.971,abs(rel)))*body
    tooth=.118*np.sin(5.1*rel)+.045*np.sin(14.41*rel)
    n[:,2]+=rim*tooth
    return reframe(stock,n)


def trim(model,k,name):
    if name in ('ClassicCapRing wide','Collar'):
        return inscription(name=='ClassicCapRing wide')
    if name in ('ClassicClip','LeafClip'):
        return leaf_die(unpack(model,k),name)
    if name=='Clip':
        return rolled_wire()
    if name in ('Pocket clip','Fineliner clip','Signpen clip'):
        return folded(unpack(model,k))
