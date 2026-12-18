"""Tipped bundles, dry guard hairs and compressed chisel felt. Millimetres."""
import numpy as np
from scipy.interpolate import CubicSpline
from feed_geometry import smooth
from shaped_stock import formed_shell
from studio_details import strand, reframe


def insert(old,steps):
    """Sample a periodic ring without rounding the established contact flat."""
    sides=old.shape[1]
    full=np.concatenate([old,old[:,:1]],1)
    samples=np.arange(steps*sides)/steps
    dense=CubicSpline(np.arange(sides+1),full,axis=1,bc_type='periodic')(samples)
    for i in range(steps):
        dense[0,i::steps]=old[0]+(np.roll(old[0],-1,0)-old[0])*(i/steps)
    return dense


def brush(points):
    row=137
    old=points[:30*row].reshape(30,row,3)[:,:-1]
    bundle=insert(old,2)
    n=bundle.shape[1]
    x=old[:,0,0,None]
    a=2*np.pi*np.arange(n)/n
    # A few long irregular channels under the finer split hairs. A slight
    # curl at the free end. Do not change the ferrule tenon or contact.
    phase=a+.018*np.cos(.38*x+3*a)+.036*np.cos(.205*x+a)
    channels=(.5+.5*np.cos(23*phase+.22*np.sin(8*a)))**4
    ribs=(.5+.5*np.sin(58*phase+.31*np.cos(13*a)))**2
    crest=np.sin(71*phase+.08*x)
    damp=smooth(.34,4.89,x)*(1-smooth(18.84,24.71,x))
    dist=(.013-.020*channels-.015*ribs+.0054*crest)*damp
    bundle[:,:,1]+=dist*np.sin(a)
    bundle[:,:,2]-=dist*np.cos(a)
    data=formed_shell(bundle,(0,30.24))
    data['POSITION'][30*(n+1)+n]=points[31*row-1]*.001
    # Carry the ink line along each lock. Keep the seam and the original
    # axial UV coordinate at the two ends. The host paints this chart.
    st=data['TEXCOORD_0'][:30*(n+1)].reshape(30,n+1,2)
    change=.0047*np.sin(6*a+.23*x)+.0021*np.cos(17*a+.64*x)
    drift=.0047*np.sin(3*a+.18*x)+.002*np.cos(5*a+.31*x)
    st[:,:,0]+=np.column_stack((change,change[:,0]))*damp
    st[:,:,1]+=np.column_stack((drift,drift[:,0]))*damp
    return strand(data,.37,25.16,79,.098)


def tip(points,small):
    rows,cols=(8,33) if small else (9,65)
    old=points[:rows*cols].reshape(rows,cols,3)[:,:-1]
    rings=insert(old,2)
    n=rings.shape[1]
    x=rings[:,:,0]
    a=np.arange(n)*2*np.pi/n
    weight=smooth(.02,.15,x/x.max())*(1-smooth(.56,.82,x/x.max()))
    depth=.0028 if small else .0103
    t=(17 if small else 29)*a+.19*x+.38*np.cos(4*a+.91*x)
    dark=depth*weight*(np.sin(t)-.43*np.cos(t-6*a))
    rings[:,:,1]+=dark*np.sin(a)
    rings[:,:,2]-=dark*np.cos(a)
    data=formed_shell(rings)
    data['POSITION'][rows*(n+1)+n]=points[(rows+1)*cols-1]*.001
    return strand(data,.016,.891 if small else 8.92,23 if small else 37,.122)


def felt(points):
    # The top fibre bed is much wider than the radiused ends. Concentrate
    # samples on the rubbing faces. Keep the oblique end face planar.
    old=points[:12*117].reshape(12,117,3)[:,:-1]
    rows=[]
    for i in range(116):
        a,b=old[:,i],old[:,(i+1)%116]
        steps=5 if abs(a[-1,2]-b[-1,2])>.094 else 1
        for j in range(steps):
            rows.append(a+(b-a)*(j/steps))
    rings=np.stack(rows,axis=1)
    x,y,z=rings.transpose(2,0,1)
    t=np.arange(12)[:,None]
    strokes=smooth(.7,4,t)*(1-smooth(9,11,t))*smooth(.77,.927,abs(y))
    warp=39*z+.42*np.sin(x*.25+z)
    pile=np.cos(warp)+.43*np.cos(23*z+.17*x)
    y+=.0041*pile*strokes*np.sign(y)
    data=formed_shell(rings)
    x,y,z=(data['POSITION']*1000).T
    normal=data['NORMAL'].copy()
    w=smooth(.71,.883,abs(y))*(1-smooth(7.3,8.7,x))*(1-abs(normal[:,0]))
    normal[:,2]+=w*(.092*np.sin(45*z-.58*x)+.056*np.cos(27*z+.57*x))
    return reframe(data,normal)


def treatment(m,k,name):
    if name.startswith('Brush hair ') or name in ('Highlighter chisel nib','Fineliner nib tip','Signpen brush tip'):
        p=m.array(k['attributes']['POSITION']).astype('f8')*1000
        if name.startswith('Brush hair '):
            return brush(p)
        if name=='Highlighter chisel nib':
            return felt(p)
        return tip(p,name=='Fineliner nib tip')
