"""Presswork for clips, band stock, crowns and ferrules, dimensions in mm."""
import numpy as np
from springs import CLIPS, spline, smooth
from fabrication import loft, frames
from goldsmith import trace
from turning import turn, score
from shaped_stock import hood, ergonomic
from window_shells import shell
from machining import PRINT, BANDS
from crown_work import crown, pearl


def leaf(variant):
    # Longitudinal stations: thickness and spring set are independent of
    # outline. The foot and hinge keep the existing attachment coordinates.
    classic = variant=='ClassicClip'
    spec = np.array(CLIPS[variant])
    t = spec[:,0]
    stations = np.r_[t,(t[:-1]+t[1:])*.5,
                     t[0]+np.linspace(.18,2.35,14),
                     t[0]+[2.54,2.92,3.35,3.87,4.2,5.45],
                     t[-1]-[.09,.29,.71,1.03,1.59,2.08,2.71,3.82,4.5,5.23,6.36]]
    x = np.unique(stations)
    x = x[np.r_[True,np.diff(x)>.024]]
    w,y,h,d = [spline(x,t,v) for v in spec.T[1:]]
    a = x-t[0]
    b = t[-1]-x
    shoe = smooth(.05,1.12,a)*(1-smooth(1.54,4.73,a))
    shoulder = smooth(.09,3.84,b)*(1-smooth(4.1,9.57,b))
    web = smooth(2.37,9.42,a)*smooth(6.06,15.6,b)
    if classic:
        # Widen the toe and draw a slender, gently concave throat into
        # a fan at the hinge. Do not extend the bottom below the cap.
        w=spline(a,[0,.135,.44,.925,1.37,2.21,3.32,4.74,8.1,14.,23.,31.,35.4,
                    38.8,40.3,41.82,42.84,43.58],
                   [.217,.666,1.054,1.364,1.43,1.366,1.177,1.126,1.181,1.252,
                    1.329,1.464,1.598,1.892,1.953,1.8,1.536,1.203])
        y -= .009*(1-smooth(1.81,3.76,a))
        y += .596*(1-smooth(0,.867,b))
        d += .081*shoe+.086*shoulder
        h += .038*shoe+.049*shoulder
    else:
        w *= 1+.115*shoe+.033*shoulder-.058*web
        d += .046*shoe+.066*shoulder
        h += .046*shoulder
    # The raised spine terminates on a rounded spoon. Two tapered rails
    # surround it and curve together around the nose. A small pressing
    # at the hinge is relieved before it runs beneath the turned bezel.
    arch = smooth(t[1],t[6],x)*(1-smooth(t[-4],t[-1],x))
    fade = smooth(.21,1.,a)*smooth(.57,2.95,b)
    points = []
    for u in (0,.113,.224,.323,.402,.482,.555,.615,.655,.699,.74,.778,.824,.89,.934,.967):
        r = np.hypot(u,np.maximum(1.952-a,0)/1.904)
        if classic:
            camber = .091*web*(1-smooth(0,.65,u))
            flute = -.052*np.exp(-((r-.699)/.062)**2)+.027*np.exp(-((r-.817)/.064)**2)
            bowl = -.115*shoe*(1-smooth(.28,.652,r))
            heel = .064*shoulder*(1-smooth(.18,.57,u))
            relief = camber+flute+bowl+heel
        else:
            relief = (-.092*(1-smooth(.55,.775,r))+.026*np.exp(-((r-.842)/.1)**2)
                      +.028*web*np.exp(-(u/.202)**2))
        points.append((u*w,y+h+d*(1-.56*u*u-.27*u**6)+fade*relief))
    points += [(.991*w,y+h*.86),(w,y+h*.49),(.993*w,y+h*.195),(.963*w,y+h*.059),
               (.91*w,y),(.795*w,y+h*.1),(.55*w,y+h*(.1+.4*arch)),(w*0,y+h*.7*arch)]
    half=np.array(points).transpose(2,0,1)
    row=np.concatenate([half,half[:,-2:0:-1]*[-1,1]],axis=1)
    data=loft(np.stack([np.broadcast_to(x[:,None],row.shape[:2]),row[:,:,1],row[:,:,0]],axis=2))
    # Keep the brushed direction parallel to the drawn strip across the
    # fold instead of compressing most of the metal grain into the lip.
    p=data['POSITION']*1000
    uv=data['TEXCOORD_0']
    face=np.abs(data['NORMAL'][:,0])<.999
    # A long satin panel between the burnished returns. Space the
    # lengthwise polishing streaks by the local width of the strip.
    u=(p[:,0]-t[0])/(t[-1]-t[0])
    v=p[:,2]/np.interp(p[:,0],x,w)
    tangent=data['TANGENT']
    n=data['NORMAL'].copy()
    comb=.013*np.sin(26*v+.57*np.sin(7*u))+.006*np.sin(19*v-.35*np.sin(12*u))
    shape=smooth(.13,.23,u)*(1-smooth(.731,.895,u))
    n[:,2]+=comb*shape*(1-smooth(.38,.7,abs(v)))*smooth(.62,.92,n[:,1])
    data['NORMAL'],data['TANGENT']=frames(p,None,n,tangent[:,:3],tangent[:,3])
    # The seam stays on the original split vertex pair.
    v=uv[:,1]
    roll=np.interp(v,[0,.24,.33,.5,.67,.76,1],[0,.311,.434,.5,.566,.689,1])
    uv[face,1]=roll[face]
    return data


def annulus(model,prim,name):
    # Print-free trim. The bore sits just inside the surrounding resin.
    if name=='ClassicCapRing wide':
        # Rounding, plain belt and two engine-turned lines. Use the normal
        # field for the radial strokes, not the hidden cylindrical wall.
        profile=[(102.12,7.061),(102.139,7.181),(102.19,7.242),
                 (102.237,7.269),(102.35,7.27),(102.39,7.25),(102.43,7.216),
                 (102.493,7.23),(102.55,7.265),(103.11,7.277)]
        a=profile+[(206.22-x,r+.017) for x,r in profile[-2::-1]]+[(104.10,6.91),(102.12,6.91)]
        part=turn(a,96,True)
        p=part['POSITION']*1000
        x,y,z=p.T
        ang=np.arctan2(y,-z)
        s=np.abs(x-103.11)
        depth=smooth(.48,.625,s)*(1-smooth(.68,.745,s))
        tangent=np.column_stack([x*0,np.cos(ang),np.sin(ang)])
        n=part['NORMAL']+tangent*(depth*.245*np.sin(32*ang))[:,None]
        part['NORMAL'],part['TANGENT']=frames(p,None,n,part['TANGENT'][:,:3],1)
        return part
    if name=='ClassicCapRing crown':
        # Widen just the external hinge seat. A three-point step leaves
        # a sliver of shadow between it and the collar at x=161.55.
        return turn([(160.35,5.936),(160.39,6.128),(160.465,6.229),
                     (160.541,6.25),(160.632,6.234),(160.689,6.188),
                     (160.745,6.179),(160.798,6.21),(160.90,6.237),
                     (161.19,6.181),(161.313,6.106),(161.37,6.016),
                     (161.402,5.871),(161.41,5.78),(160.35,5.78)],76,True)
    if name in ('ClassicCapRing lower','ClassicCapRing fine'):
        # The outside radius follows the taper here. Both beads project
        # by the same amount along the entire width of their landing.
        x,r=(101.20,7.05) if name.endswith('lower') else (104.62,7.165)
        return turn([(x+s,r+u+.044*s) for s,u in [(0,-.076),(.018,.019),
                    (.051,.094),(.095,.127),(.139,.14),(.296,.14),
                    (.362,.109),(.395,.061),(.42,-.009),(.42,-.151),(0,-.151)]],72,True)
    if name=='ClassicNibCollar' or name=='FacetNibCollar':
        # A satin shoulder terminating in a small raised bead on the lip.
        a,_,_=trace(model,prim)
        left,right=a[:,0].min(),a[:,0].max()
        r=a[:,1].max()
        return turn([(left+t*(right-left),r+d) for t,d in [
            (0,-.305),(.016,-.186),(.052,-.065),(.137,.002),(.224,.017),
            (.298,-.001),(.361,-.042),(.429,-.034),(.533,.012),
            (.787,.006),(.889,-.022),(.95,-.067),(1,-.209),
            (1,-.367),(0,-.367)]],64,True)
    a,closed,sides=trace(model,prim)
    assert closed
    return turn(a,64 if sides>=60 else 56,True)


def trim(model,name,prim):
    if name=='Hood':
        return hood(chased=True)
    if name=='Grip':
        return ergonomic(chased=True)
    if name in ('Barrel','Windowed shell'):
        return shell(name=='Barrel',polished=True)
    if name=='ClassicCrownStar':
        return pearl()
    if name in ('CrownInlay','Crown','ClassicCrown','StreamCrown'):
        return crown(name)
    if name in ('ClassicClip','LeafClip'):
        return leaf(name)
    if name in BANDS:
        return annulus(model,prim,name)
    if name in ('ClassicSection','ClassicCap','StreamCap','Cap','ClassicBarrel','StreamBarrel'):
        a,closed,_=trace(model,prim)
        if name=='ClassicSection':
            a=score(a,42.46,.095,.029)
            a=score(a,17.44,.075,.018)
        printed=name.endswith('Barrel')
        return turn(a,80 if name.endswith('Cap') or printed else 72,closed,PRINT['folio'] if printed else None,
                    inner_at=np.argmax(a[:,0]) if closed and printed else None)
