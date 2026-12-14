"""Secondary tools. Preserve the print charts and contact footprints.
Dimensions, including the draft and all lathe witness marks, are in mm.
"""
import numpy as np
from fabrication import frames, unpack
from feed_geometry import smooth
from goldsmith import trace
from turning import turn, score, profile_edit
from shaped_stock import formed_shell, hair
from desk_parts import MOULDS, drum, oval


def reframe(data,normal):
    t=data['TANGENT']
    data['NORMAL'],data['TANGENT']=frames(data['POSITION'],None,normal,t[:,:3],t[:,3])
    return data


def strand(data,start,end,pitch,strength):
    # Comb the bundles along their own axis. Keep the hard end cuts at
    # exactly the angle of the stock. No hair cards or translucent shell.
    x,y,z=(data['POSITION']*1000).T
    a=np.arctan2(y,-z)
    n=data['NORMAL']
    u=(x-start)/(end-start)
    weight=smooth(0,.087,u)*(1-smooth(.78,1,u))
    tangent=np.column_stack((x*0,np.cos(a),np.sin(a)))
    phase=pitch*a+.84*np.sin(3*a-2*u)+.38*np.cos(5*a+5*u)
    clumps=.58*np.sin(phase)+.27*np.sin(phase-7*a-2.4*u)+.24*np.cos(phase+3*a+4.2*u)
    return reframe(data,n+(strength*clumps*weight*(1-abs(n[:,0])))[:,None]*tangent)


def pressed_felt():
    # Eight rubbing flats converge onto the original contact corner. The
    # wide sides of a chisel have subtle compressed striations. The final
    # 0.9 mm sits in the ferrule and stays untouched.
    rings=[]
    contour=oval(.92,2.45,.38,0.)
    profile=[(0,.9),(.005,.915),(.017,.934),(.038,.95),(.092,.97),
             (.19,.987),(.36,1.009),(.51,1.025),(.68,1.04),(.83,1.05),(.92,1.058),(1.,1.06)]
    sections=[]
    for a,b in zip(contour,np.roll(contour,-1,axis=0)):
        segments=1 if np.linalg.norm(a-b)<.15 else 12
        sections.extend(a+(b-a)*i/segments for i in range(segments))
    section=np.array(sections)
    for t,f in profile:
        x=(section[:,1].max()-section[:,1])*.68*(1-t)+9.2*t
        y,z=(section*f).T
        taper=smooth(.012,.16,t)*(1-smooth(.76,.94,t))
        line=np.sin(17*z+.13*x)+.42*np.sin(9.4*z-.07*x)
        y=y*(1+taper*.008*line*smooth(.76,.91,abs(y)))
        rings.append(np.column_stack((x,y,z)))
    return formed_shell(np.array(rings))


def applicator():
    # Two shallow compression bands where the carrier rounds the head.
    # Leave the flat contact line and the end entering the guard unchanged.
    stock=np.array(MOULDS['Tape roller nose'])
    x=np.sort(np.r_[stock[:,0],.066,.23,.54,.61,.69,.84,1.12,2.9,5.0,7.7,9.4,9.74,9.89,10.07,10.3,11.24])
    y,z,r=(np.interp(x,stock[:,0],s) for s in stock.T[1:])
    shoulder=.052*np.exp(-((x-.616)/.086)**2)+.071*np.exp(-((x-9.9)/.193)**2)
    sections=[]
    for xx,yy,zz,rr,groove in zip(x,y,z,r,shoulder,strict=True):
        yz=oval(yy-groove,zz-groove,rr,0. if xx==0 else .012)
        sections.append(np.column_stack((np.full(len(yz),xx),yz)))
    return formed_shell(np.array(sections))


def swage(model,k,name):
    a,closed,_=trace(model,k)
    assert not closed
    # The polished balls and graphite point have a separate contact mesh.
    # Reduce only the lip behind the pressed socket. The two flat annuli
    # of the needle and lead guide remain straight all the way to the step.
    if name in ('Ball nose','Bullet nose','Cone nose'):
        start={'Ball nose':.635,'Bullet nose':.474,'Cone nose':.581}[name]
        a=profile_edit(a,[(start+d,r) for d,r in [(-.082,0),(-.042,.008),(-.005,.009),
                      (.024,-.016),(.062,-.020),(.089,-.004),(.131,0)]])
        a=score(a,1.80 if name!='Bullet nose' else 1.53,.058,.013)
    else:
        start={'Lead nose':4.39,'Needle nose':5.051,'Fineliner needle sleeve':5.34}[name]
        a=score(a,start,.103,.024)
    return turn(a,48)


def buttons(model,k,name):
    a,closed,_=trace(model,k)
    assert not closed
    if name=='Flat plunger':
        # The rubber thumb rest rolls over at the outer rim, then
        # becomes a shallow dish with a secondary raised annulus.
        a=np.vstack((a[a[:,0]<135.01],
                     [[135.048,3.04],[135.276,3.025],[135.46,2.937],
                      [135.531,2.801],[135.55,2.676],[135.55,2.464],
                      [135.523,2.391],[135.487,2.338],[135.472,2.26],
                      [135.492,2.17],[135.492,2.035],[135.462,1.92],
                      [135.394,1.55],[135.308,1.07],[135.265,.43]]))
    else:
        a=score(a,133.51,.103,.047)
    a=score(a,130.21,.079,.034)
    return turn(a,52)


def finish(model,name,k):
    if name.startswith('Brush hair '):
        p=model.array(k['attributes']['POSITION']).astype('f8')*1000
        contact=np.max(abs(p[p[:,0]==0,1:]),axis=0)
        head=hair(name,contact,combed=True,foot=p[:68])
        # The original centre vertex is shared with the old flat cut.
        old=p[p[:,0]==0]
        pts=head['POSITION']
        centre=(pts[:,0]==0)&(np.linalg.norm(pts,axis=1)<1.e-6)
        pts[centre]=old[np.argmin(np.linalg.norm(old,axis=1))]*.001
        return strand(head,.37,25.16,34,.061)
    if name.startswith('Brush ferrule '):
        a,closed,_=trace(model,k)
        a=score(a,41.77,.169,.067)
        a=score(a,42.21,.094,.036)
        return turn(a,60,closed)
    if name=='Highlighter chisel nib':
        return pressed_felt()
    if name=='Tape roller nose':
        return applicator()
    if name=='Tape supply axle':
        return drum(52.,-.8,2.08,.75,4.25,detail=True)
    if name=='Tape takeup axle':
        return drum(76.5,1.2,2.36,.82,4.05,detail=True)
    if name=='Fineliner nib tip':
        return strand(unpack(model,k),.016,.891,9,.048)
    if name=='Signpen brush tip':
        return strand(unpack(model,k),.075,8.92,23,.079)
    if name in ('Ball nose','Bullet nose','Cone nose','Lead nose','Needle nose','Fineliner needle sleeve'):
        return swage(model,k,name)
    if name in ('Flat plunger','Rounded plunger'):
        return buttons(model,k,name)
    if name in ('Signpen tip collar','Tail seat','Grip shell','Ribbed grip'):
        a,closed,n=trace(model,k)
        spec={'Signpen tip collar':[(9.84,.079,.041)],'Tail seat':[(127.42,.117,.057)],
              'Grip shell':[(21.04,.185,.048),(21.50,.087,.026)],
              'Ribbed grip':[(24.36,.18,.063),(23.79,.109,.028)]}
        for params in spec[name]:
            a=score(a,*params)
        return turn(a,n,closed)
