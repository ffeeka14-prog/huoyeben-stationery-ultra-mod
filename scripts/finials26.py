"""Original inlaid end jewels. UV axes agree with the host's end-print view."""
import numpy as np
from fabrication import mesh, join
from feed_geometry import unit


def field(name,rows):
    # Small lettering follows the gemstone curvature. The back sits inside
    # the solid even at the shallow surfaces of an oblique domed tip.
    xy=np.array(rows[::-1])
    limit=np.nonzero(xy[:,1]>3.5)[0][0]+1 if xy[0,1]<=3.5 else 1
    x0,r0=xy[:limit].T
    def form(x,y,depth):
        r=np.hypot(x,y)
        assert np.max(r)<=r0[-1],name
        return np.stack([np.interp(r,r0,x0)+depth,y,-x],axis=-1)
    pieces=[]
    def inlay(path,width,raise_mm=.072,facet=False):
        # A closed wired setting whose section flattens out at the rim.
        path=np.asarray(path)
        count=len(path)
        forward=unit(np.gradient(path,axis=0))
        side=forward[:,[1,0]]*[-1,1]
        radius=np.broadcast_to(width,(count,))
        profile=np.asarray([(1.,-.045),(1.,.013),(.65,.63*raise_mm),(0,raise_mm),
                            (-.65,.63*raise_mm),(-1.,.013),(-1.,-.045)])
        if facet:
            profile=np.asarray([(1.,-.045),(1.,.017),(.12,raise_mm),(-1.,.017),(-1.,-.045)])
        lateral,depth=profile.T
        x,y=(path[:,None,:]+side[:,None,:]*radius[:,None,None]*lateral[None,:,None]).transpose(2,0,1)
        rings=form(x,y,depth)
        pts=rings.reshape(-1,3)
        m=len(lateral)
        a=np.arange(m*(count-1))
        b=np.roll(a.reshape(-1,m),-1,axis=1).ravel()
        end=np.column_stack([np.zeros(m-2,int),np.arange(1,m-1),np.arange(2,m)])
        tri=np.vstack([np.column_stack([a,b,a+m]),np.column_stack([b,b+m,a+m]),
                       end[:,::-1],end+(count-1)*m])
        pieces.append(mesh(pts,tri,.5+pts[:,1:]/7.2))
    def stroke(xy,width,n=18,h=.074,facet=False):
        t=np.linspace(0,1,n)
        path=np.c_[(1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3]@np.array(xy)
        inlay(path,np.interp(t,np.linspace(0,1,len(width)),width),h,facet)
    def ray(angle,r0,r1,w0,w1,h=.075):
        unit=np.array([np.cos(angle),np.sin(angle)])
        inlay(np.linspace(r0,r1,7)[:,None]*unit,np.linspace(w0,w1,7),h,True)
    def bead(x,y,r):
        a=np.arange(20)*np.pi/10
        b=np.linspace(0,1,10)
        theta=2.19-2.122*b
        m=20
        rad=r*np.sin(theta)[:,None]
        rings=form(x+rad*np.cos(a),y+rad*np.sin(a),.091*np.cos(theta)[:,None])
        pts=rings.reshape(-1,3)
        a=np.arange(m*(len(theta)-1))
        b=np.roll(a.reshape(-1,m),-1,axis=1).ravel()
        disk=np.column_stack([np.zeros(m-2,int),np.arange(1,m-1),np.arange(2,m)])
        tri=np.vstack([np.column_stack([a,b,a+m]),np.column_stack([b,b+m,a+m]),
                       disk[:,::-1],disk+(len(theta)-1)*m])
        pieces.append(mesh(pts,tri,.5+pts[:,1:]/7.2))
    if name=='octave':
        # A pierced compass rose. The oblique points end one step inside.
        for i in range(8):
            ray(i*np.pi/4,.587,2.764 if i%2==0 else 1.981,.177 if i%2==0 else .129,.014,.104)
        bead(0,0,.345)
    if name=='bamboo':
        # Curved stem and four brush-cut leaves.
        stroke([(-1.97,-1.562),(-.935,.031),(.174,.679),(2.41,1.281)],[.088,.062,.05,.021])
        stroke([(-1.776,-1.213),(-1.46,-.33),(-1.68,.673),(-.407,2.349)],[.031,.19,.238,.162,.011])
        stroke([(-1.149,-.562),(-.027,-.826),(.737,-1.43),(1.252,-2.21)],[.023,.175,.265,.189,.011])
        stroke([(-.444,.178),(.02,1.298),(.546,1.84),(1.221,2.233)],[.025,.184,.203,.122,.01])
        stroke([(.109,.421),(.988,.28),(1.826,.281),(2.387,-.933)],[.019,.128,.278,.158,.014])
    if name=='column':
        # Deco sunrise. Each ray is an individual enamel-separated wedge.
        for i in range(13):
            a=np.pi*(i+.74)/13.48
            ray(a,1.138,2.457 if i%2==0 else 2.127,.028,.139,.097)
        a=np.linspace(.08,np.pi-.08,27)
        inlay(.806*np.c_[np.cos(a),np.sin(a)],.097)
        for z,r in [(-.241,2.269),(-.674,1.656),(-1.104,.813)]:
            x=np.linspace(-r,r,21)
            inlay(np.c_[x,np.full_like(x,z)],.079)
    if name=='luna':
        # Waxing moon and a small constellation. Two nested circle arcs are
        # expressed as one smooth tapering stem so the tips cannot detach.
        a=np.linspace(-1.87,2.246,42)
        xy=np.c_[-.057-2.064*np.cos(a),2.076*np.sin(a)]
        inlay(xy,.013+.331*np.sin(np.linspace(0,np.pi,len(a)))**1.34,.092)
        for x,y,r in [(.348,.492,.206),(1.153,-.776,.135),(1.914,.402,.096)]:
            bead(x,y,r)
    return join(*pieces)
