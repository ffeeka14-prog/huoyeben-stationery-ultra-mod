"""Small-scale presswork and fine turning. All dimensions in mm."""
import numpy as np
from springs import CLIPS, spline, smooth, loft, stamped, bent_wire, helix
from turning import turn, score
from machining import BANDS

def trace(model,k):
    """Read each optical seam exactly, without rounding adjacent bevels together."""
    p=model.array(k['attributes']['POSITION']).astype('f8')*1000
    seam=np.flatnonzero((p[:,1]==0)&(p[:,2]<0))
    sides=int(seam[1])
    assert 20<=sides<=128 and np.array_equal(p[0],p[sides])
    idx=np.arange(0,len(p)-sides,sides+1)
    count=int(np.logical_and.accumulate((p[idx]==p[idx+sides]).all(1)).sum())
    a=p[idx[:count]][:,[0,2]]*[1,-1]
    a=a[np.r_[True,np.any(np.diff(a,axis=0)!=0,axis=1)]]
    closed=np.array_equal(a[0],a[-1])
    if not closed:
        assert len(p)==(count+2)*(sides+1)
    assert count>3
    return (a[:-1] if closed else a),closed,sides


def pressed(name):
    """Press a returning channel into the web. Keep the original shoe datum."""
    foil = name in ('ClassicClip','LeafClip')
    if name not in CLIPS:
        return stamped(name, fluted=True)
    control=np.array(CLIPS[name])
    t=control[:,0]
    x=np.unique(np.r_[t,(t[:-1]+t[1:])*.5,t[0]+np.linspace(.18,1.58,20),
                     t[-1]-np.array([5.4,4.2,3.8,2.4,1.88])])
    x=x[np.r_[True,np.diff(x)>.012]]
    w,y,h,d=[spline(x,t,v) for v in control.T[1:]]
    if not foil:
        y-=.009*(1-smooth(96,100,x))
    w*=1+.105*smooth(t[-5],t[-4],x)*(1-smooth(t[-4],t[-2],x))-.045*smooth(t[5],t[7],x)*(1-smooth(t[-6],t[-5],x))
    fade=smooth(.12,.79,x-t[0])*smooth(.72,2.9,t[-1]-x)
    points=[]
    for u in [0,.12,.238,.308,.36,.407,.457,.5,.543,.594,.65,.711,.753,.796,.839,.887,.932,.963]:
        # Radius in the rounded nose of the die, tangential to both walls.
        r=np.hypot(u,np.maximum(1.41-(x-t[0]),0)/1.14)
        if name=='ClassicClip':
            relief=(.047*(1-smooth(.29,.49,r))-.049*np.exp(-((r-.50)/.073)**2)
                    +.012*np.exp(-((r-.616)/.074)**2)-.018*np.exp(-((r-.79)/.069)**2))
        elif name=='LeafClip':
            relief=-.082*(1-smooth(.59,.753,r))+.017*np.exp(-((r-.81)/.10)**2)
        else:
            relief=.04*np.exp(-(r/.24)**2)-.025*np.exp(-((r-.407)/.086)**2)
        points.append((u*w,y+h+d*(1-.66*u**2-.18*u**6)+fade*relief))
    arch=smooth(t[1],t[6],x)*(1-smooth(t[-4],t[-1],x))
    points += [(.988*w,y+h*.83),(w,y+h*.46),(.997*w,y+h*.19),(.971*w,y+h*.042),
               (.916*w,y),(.816*w,y+h*.12),(.59*w,y+h*(.12+.38*arch)),(0*w,y+h*.675*arch)]
    a=np.array(points).transpose(2,0,1)
    a=np.concatenate((a,a[:,-2:0:-1]*[-1,1]),axis=1)
    return loft(np.stack((np.broadcast_to(x[:,None],a.shape[:2]),a[:,:,1],a[:,:,0]),axis=-1))

def band(model,k,name):
    """Diamanté rim on the wide bezel. Only the two lips are reeded.
    Do not repeat all of the cylinder's hidden rings at the tooth density."""
    a,closed,sides=trace(model,k)
    assert closed
    if name!='ClassicCapRing wide':
        return turn(a,76 if sides>=60 else 60,True)
    # Continuous micro-reeding in two narrow lands. Keep a smooth central
    # cartouche, radiused edges and the cap-side bore intact.
    lo,hi=a[:,0].min(),a[:,0].max()
    rim=a[:,1].max()
    mid=(hi+lo)/2
    xr=[(lo,rim-.146),(lo+.027,rim-.076),(lo+.088,rim-.024),
        (lo+.139,rim-.01),(lo+.172,rim-.016),(lo+.211,rim-.047),
        (lo+.237,rim-.054),(lo+.263,rim-.032),(lo+.31,rim-.028),
        (lo+.36,rim-.043),(lo+.395,rim-.052),(lo+.423,rim-.032),
        (lo+.48,rim-.017)]
    xr=xr+[(mid,rim)]+[(lo+hi-x,r) for x,r in xr[::-1]]+[(hi,a[:,1].min()),(lo,a[:,1].min())]
    # The fine period goes into shading normals; the concentric steps
    # change the silhouette. No extra material groups or coplanar faces.
    out=turn(xr,192,True)
    p=out['POSITION']*1000
    ang=np.arctan2(p[:,1],-p[:,2])
    s=np.minimum(p[:,0]-lo,hi-p[:,0])
    z=smooth(.231,.266,s)*(1-smooth(.352,.394,s))
    n=out['NORMAL']
    n+=np.column_stack([np.zeros(len(p)),np.cos(ang),np.sin(ang)])*(z*.29*np.sin(48*ang))[:,None]
    n/=np.linalg.norm(n,axis=1)[:,None]
    return out

def upgrade(model,name,k):
    if name in ('Tape supply coil','Tape takeup gear','Tape supply hub','Tape guide pin','Tape tip guard',
                'Highlighter grip','Highlighter cap','Highlighter collar','Highlighter ring'):
        return desk_detail(name)
    if name in BANDS:
        return band(model,k,name)
    if name in CLIPS or name in ('Fineliner clip','Signpen clip'):
        return pressed(name)
    if name=='Clip':
        return bent_wire(24)
    if name in ('CouplingThread','ClassicSectionThread','Feed spring'):
        return helix(name,fine=True)
    # Retain print stations and all mounting planes, including the ends.
    if name in ('ClassicCap','StreamCap','Cap','ClassicCrown','StreamCrown','Crown','ClassicSection',
                'CrownInlay','Fineliner cap','Signpen cap','Fineliner needle sleeve','Signpen tip collar',
                'Ball nose','Bullet nose','Cone nose','Needle nose','Lead nose','Spring retaining shoulder',
                'Brush ferrule bamboo','Brush ferrule original','Brush ferrule slender','Brush collar ring',
                'ClassicBarrel','StreamBarrel','Rounded shell','Fineliner body','Signpen body'):
        from machining import PRINT
        a,closed,sides=trace(model,k)
        # Tiny turned witness lines stop short of the decal area.
        if name=='ClassicCap':
            a=score(a,105.45,.104,.035)
        if name in ('Ball nose','Bullet nose','Cone nose','Needle nose','Lead nose'):
            a=score(a,10.94,.075,.026)
        if name in ('Fineliner cap','Signpen cap'):
            a=score(a,a[0,0]+2.02,.089,.029)
        if name=='ClassicSection':
            a=score(a,42.85,.087,.032)
        if name in ('ClassicCrown','StreamCrown'):
            a=score(a,162.45 if name=='ClassicCrown' else 163.62,.077,.022)
        printed={'ClassicBarrel':'folio','StreamBarrel':'folio','Rounded shell':'click','Fineliner body':'fineliner','Signpen body':'signpen'}.get(name)
        return turn(a, min(96, sides+24),closed, PRINT[printed] if printed else None,
                    inner_at=np.argmax(a[:,0]) if closed and printed else None)


def desk_detail(name):
    """Cut grip grooves and two rolled knuckles above the guard shoulder."""
    from desk_parts import MOULDS,shape,formed_shell,drum,ribbon,join
    if name=='Tape supply coil':
        return join(drum(52.,-.8,12.6,5.59,3.05,winding=True,detail=True),ribbon(True),ribbon(False))
    if name=='Tape takeup gear':
        return drum(76.5,1.2,7.6,2.38,3.35,14,detail=True)
    if name=='Tape supply hub':
        return drum(52.,-.8,5.295,2.09,3.65,10,detail=True)
    if name=='Tape guide pin':
        return join(drum(24.5,.4,1.85,.62,3.50,detail=True),drum(41.,12.41,1.23,.47,3.13,detail=True))
    cuts={
        'Highlighter grip':([25.1,26.24,27.38,29.03,30.17,31.31],.32,.105),
        'Highlighter cap':([120.15,120.61],.146,.064),
        'Highlighter collar':([11.15,11.75],.219,.071),
        'Highlighter ring':([40.94,42.61],.141,.053),
        'Tape tip guard':([12.56,13.16],.205,.104)
    }
    loc,half,depth=cuts[name]
    profile=np.array(MOULDS[name])
    sections=list(profile)
    for x in loc:
        for t,d in [(-1,0),(-.74,.16),(-.49,.84),(0,1),(.49,.84),(.74,.16),(1,0)]:
            pos=x+t*half
            sizes=[np.interp(pos,profile[:,0],a) for a in profile.T[1:]]
            sections.append(np.r_[pos,sizes-np.array([1.,1.,.51])*depth*d])
    return formed_shell(np.stack([shape(*row) for row in sorted(sections,key=lambda r:r[0])]))
