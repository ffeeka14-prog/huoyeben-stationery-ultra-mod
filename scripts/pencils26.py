"""Polished nib sockets, drawn steel, thumb rests and lacquered brush ferrules."""
import numpy as np
from turning import turn, profile_edit, score
from goldsmith import trace
from feed_geometry import smooth


def round_tool(a,c,half,delta):
    # A rounded bead whose tangent rejoins the polished stock at both edges.
    return profile_edit(a,[(c+half*t,delta*s) for t,s in [
        (-1,0),(-.702,.131),(-.363,.718),(0,1),(.363,.718),(.702,.131),(1,0)]])


def bright_nose(a,name):
    # Each nose has different die stations. Cut the land on the narrow
    # syringe sleeve, and keep the graphite socket and the ball untouched.
    if name in ('Lead nose','Needle nose','Fineliner needle sleeve'):
        r={'Lead nose':3.821,'Needle nose':4.559,'Fineliner needle sleeve':4.491}[name]
        start,shelf={'Lead nose':(5.78,8.91),'Needle nose':(6.16,9.51),
                     'Fineliner needle sleeve':(8.71,13.29)}[name]
        a=score(a,r-.133,.068,.017)
        a=round_tool(a,r+.025,.079,.019)
    else:
        start,shelf={'Ball nose':(2.29,8.39),'Bullet nose':(2.07,8.18),
                     'Cone nose':(2.34,8.86)}[name]
    # Two-stage draw. A narrow swaged seam at the change of material,
    # then a very shallow hollow-ground taper out to the locking collar.
    along=np.linspace(start,shelf-.6,9)
    offset=-.049*np.sin(np.linspace(0,np.pi,len(along)))**2
    a=profile_edit(a,list(zip(along,offset)))
    a=round_tool(a,shelf-.194,.134,.029)
    a=score(a,shelf,.067,.043)
    a=round_tool(a,shelf+.223,.159,.027)
    return turn(a,56)


def shank(a,closed,sides,name):
    # Recessed matte pad between the original reliefs. Only the central
    # barrel is rolled, not the latch, disk or tactile spherical end.
    x0,x1=130.62,(132.9 if name.startswith('Rounded') else 133.14)
    a=profile_edit(a,[(x0+t*(x1-x0),v) for t,v in [
        (0,0),(.035,.019),(.068,.021),(.112,0),(.179,-.046),
        (.235,-.067),(.792,-.067),(.87,-.041),(.935,.016),(.971,.017),(1,0)]])
    def roll(x,t,r):
        a=(x-x0)/(x1-x0)
        ribs=smooth(.068,.202,a)*(1-smooth(.813,.94,a))
        grooves=(.5+.5*np.cos(24*t))**1.6
        return r+ribs*(.041-.074*grooves)
    return turn(a,120,closed,warp=roll)


def ferrule(a,closed,sides,name):
    # A lacquered swell makes the narrow end look seated, not suspended.
    # Preserve the mouth and 25.59 mm entry of the brush tenon.
    if name.startswith('Brush ferrule'):
        a=round_tool(a,28.889,.326,.058)
        a=profile_edit(a,[(x,offset) for x,offset in [
            (29.654,0),(30.528,-.044),(32.501,-.103),(34.34,-.128),
            (36.415,-.106),(38.731,-.044),(39.966,0)]])
        a=round_tool(a,40.665,.323,.067)
        a=score(a,41.163,.104,.039)
    elif name=='Brush collar ring':
        a=score(a,43.994,.09,.048)
        a=round_tool(a,46.117,.181,.053)
        a=score(a,46.392,.084,.031)
    elif name=='Signpen tip collar':
        a=round_tool(a,11.584,.338,.035)
        a=score(a,14.177,.127,.061)
        a=round_tool(a,14.56,.246,.049)
    elif name=='Locking ferrule':
        a=round_tool(a,47.089,.161,.047)
        a=score(a,47.401,.085,.072)
        a=round_tool(a,47.679,.162,.046)
    return turn(a,sides,closed)


def grip_stock(a,closed,sides,name):
    # Broad low-profile indexing grooves. A slight draft into the rest
    # keeps the grip round as it meets the mechanism at the rear.
    start,end=27.46,38.84
    if name=='Grip shell':
        a=profile_edit(a,[(start+(end-start)*q,-.146*np.sin(np.pi*q)**2) for q in np.linspace(0,1,11)])
        for x in (39.176,39.89,40.604):
            a=round_tool(a,x,.279,-.119)
    elif name=='Fineliner cap' or name=='Signpen cap':
        offset=0 if name=='Fineliner cap' else 2.4
        a=score(a,137.511+offset,.119,.074)
        a=round_tool(a,138.051+offset,.347,.047)
    return turn(a,sides,closed)


def office(m,k,name):
    if name in ('Ball nose','Cone nose','Bullet nose','Lead nose','Needle nose','Fineliner needle sleeve'):
        a,closed,_=trace(m,k)
        assert not closed
        return bright_nose(a,name)
    if name in ('Rounded plunger','Flat plunger'):
        return shank(*trace(m,k),name)
    if name.startswith('Brush ferrule') or name in ('Brush collar ring','Signpen tip collar','Locking ferrule'):
        return ferrule(*trace(m,k),name)
    if name in ('Grip shell','Fineliner cap','Signpen cap'):
        return grip_stock(*trace(m,k),name)
