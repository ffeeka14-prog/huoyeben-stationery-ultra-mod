"""Incise original small capitals with a V tool in the unwrapped band.
No font, decal, floating shell, added draw call or app shader is needed.
Coordinates are in mm. The word reads around a pen held cap uppermost.
"""
import numpy as np
from scipy.spatial import Delaunay
from fabrication import mesh, join
from feed_geometry import unit

# Letter drawings on a cap-height grid. Additional contours form counters.
# Light cross strokes, bracketed serifs, wider stems, optical overshoot on O.
def punches():
    side=[(0,0),(39,0),(39,4),(30,5),(27,8)]
    left=[(12,8),(9,5),(0,4)]
    t=np.arange(32)*np.pi/16
    def oval(a,b):
        return np.column_stack((46+a*np.sin(t)+1.9*np.sin(2*t),50+b*np.cos(t)))
    return {
        'F':[side+[(27,48),(47,48),(53,46),(56,36),(60,36),(60,66),(56,66),
              (53,56),(47,54),(27,54),(27,94),(53,94),(63,91),(68,79),
              (72,79),(71,100),(0,100),(0,96),(9,95),(12,92)]+left],
        'O':[oval(46,52),oval(29,46)],
        'L':[[(0,0),(72,0),(78,23),(73,23),(66,12),(59,7),(48,6),
              (27,6),(27,92),(30,95),(40,96),(40,100),(0,100),(0,96),
              (9,95),(12,92)]+left],
        'I':[side+[(27,92),(30,95),(39,96),(39,100),(0,100),(0,96),(9,95),(12,92)]+left],
        'U':[[(0,100),(39,100),(39,96),(30,95),(27,92),(27,37),
              (28,24),(31,16),(37,10),(46,7),(57,7),(68,11),(75,19),
              (78,30),(78,89),(76,94),(65,96),(65,100),(98,100),
              (98,96),(88,94),(86,89),(86,35),(84,22),(80,13),(73,6),
              (63,1),(53,-1),(43,-1),(33,1),(24,5),(17,12),(13,22),
              (12,33),(12,92),(9,95),(0,96)]],
        'T':[[(23,0),(65,0),(65,4),(55,5),(52,8),(52,94),(70,94),
              (77,91),(82,77),(86,77),(85,100),(3,100),(2,77),(6,77),
              (11,91),(18,94),(37,94),(37,8),(34,5),(23,4)]],
        'R':[side+[(27,44),(39,44),(64,7),(69,2),(76,0),(91,0),(91,4),
              (84,6),(78,11),(53,46),(64,50),(72,57),(76,65),(76,77),
              (73,85),(67,92),(56,98),(43,100),(0,100),(0,96),(9,95),(12,92)]+left,
             [(27,50),(27,94),(41,94),(49,92),(55,88),(59,81),(60,72),
              (59,64),(55,57),(48,52),(40,50)]],
        'A':[[(0,0),(31,0),(31,4),(21,6),(21,10),(30,34),(66,34),(76,8),
              (74,5),(65,4),(65,0),(104,0),(104,4),(95,6),(91,11),(55,101),
              (50,101),(12,10),(8,6),(0,4)],[(33,41),(48,80),(63,41)]],
    }


def hallmark(radius,wide):
    # Four separated cartouches. Leave a clean space across the UV seam.
    glyphs=punches()
    pitch=np.pi*radius/2
    marks=[]
    for i,word in enumerate(('FOLIO','ULTRA')*2):
        origin=(i+.5)*pitch
        scale=.0106 if wide else .0057
        widths=[np.ptp(np.asarray(glyphs[c][0])[:,0]) for c in word]
        gap=27 if wide else 33
        width=sum(widths)+gap*(len(word)-1)
        start=origin-.5*width*scale
        for w,c in zip(widths,word):
            for contour in glyphs[c]:
                q=np.asarray(contour,dtype=float)
                q[:,0]-=min(v[0] for v in glyphs[c][0])
                marks.append((q-[0,50])*scale+[start,0])
            start+=(w+gap)*scale
        for side in (-1,1):
            # Lozenge, split quill and small four-pointed star.
            for profile in [
                [(0,-4),(52,-12),(111,-4),(52,-6)],
                [(0,4),(52,12),(111,4),(52,6)],
                [(126,0),(151,9),(162,35),(173,9),(198,0),(173,-9),(162,-35),(151,-9)],
                [(152,0),(162,11),(172,0),(162,-11)]
            ]:
                d=3.02 if wide else 1.74
                q=np.array(profile)*scale
                q[:,0]*=1 if wide else 1.87
                q[:,0]=origin+side*(q[:,0]+d)
                marks.append(q)
    return marks


def inside(pts,outlines):
    c=pts
    incised=np.zeros(len(c),bool)
    for q in outlines:
        idx=((q.min(0)<c)&(c<q.max(0))).all(1)
        if not idx.any():
            continue
        u,v=c[idx].T[:,:,None]
        a,b=q.T
        x,y=np.roll(q,-1,0).T
        hit=((b>v)!=(y>v))&(u<(x-a)*(v-b)/np.where(y==b,1,y-b)+a)
        incised[idx]^=hit.sum(1)%2!=0
    return incised


def dies(loops,cut):
    # Point every contour into the cut, including the holes in the O/A/R.
    # Give the graver a flat bottom, and a narrow, polished left and right
    # flute. The point bisectors maintain constant width around the serifs.
    result=[]
    for i,p in enumerate(loops):
        d=np.roll(p,-1,0)-p
        n=unit(np.column_stack((-d[:,1],d[:,0])))
        if not inside((p[:1]+d[:1]/2)+n[:1]*1.e-6,loops)[0]:
            p=p[::-1].copy()
            loops[i]=p
            n=-np.roll(n[::-1],-1,0)
            d=np.roll(p,-1,0)-p
        t=unit(n+np.roll(n,1,0))
        q=p+t*(cut/np.sum(t*n,1))[:,None]
        assert ((d*(np.roll(q,-1,0)-q)).sum(1)>1.e-7).all(),i
        result.append(q)
    return result


def pattern(perimeter,span,n,loops,beds):
    """Triangulate the land and the cuts together. Protect contour edges
    with midpoint insertion until all segments occur in the triangulation.
    The two outer rails must match the neighbouring lathe pass exactly.
    """
    us=np.linspace(0,perimeter,n+1)
    vs=np.linspace(-span,span,9)
    points=[(u,v) for v in (-span,span) for u in us]
    points.extend((u,v) for u in (0,perimeter) for v in vs[1:-1])
    for i in range(12):
        loop=np.concatenate(loops)
        if i==0:
            field=np.stack(np.meshgrid(us[1:-1],vs[1:-1]),-1).reshape(-1,2)
            # No unrequested vertices within a letter.
            for glyph in loops:
                delta=np.maximum(glyph.min(0)-field,field-glyph.max(0))
                field=field[delta.max(1)>.035]
            field=np.vstack((points,field))
        chart=np.vstack((field,loop))
        tri=Delaunay(chart).simplices.astype('i8')
        bottom=np.vstack(beds)
        inside_tri=Delaunay(bottom).simplices.astype('i8')
        inner=np.stack((inside_tri.ravel(),np.roll(inside_tri,-1,1).ravel()),1)+len(field)
        inner_set=set(map(tuple,np.sort(inner,axis=1)))
        edges=np.column_stack((tri.ravel(),np.roll(tri,-1,1).ravel()))
        edge_set=set(map(tuple,np.sort(edges,axis=1)))
        valid=edge_set & inner_set
        offset=len(field)
        split=False
        for k,q in enumerate(loops):
            a=np.arange(len(q))+offset
            offset+=len(q)
            keep=np.array([tuple(sorted(e)) in valid for e in zip(a,np.roll(a,-1))])
            if not keep.all():
                split=True
                for curves in (loops,beds):
                    p=curves[k]
                    pts=np.stack([p,(p+np.roll(p,-1,0))/2],axis=1)
                    curves[k]=pts.reshape(-1,2)[np.column_stack((np.ones(len(p),bool),~keep)).ravel()]
        if not split:
            break
    else:
        raise ValueError('Intersecting contours in hallmark')
    land=tri[~inside(chart[tri].mean(axis=1),loops)]
    floor=inside_tri[inside(bottom[inside_tri].mean(axis=1),beds)]
    return chart,land,bottom,floor


def inscription(wide):
    if wide:
        centre,radius,span,n,depth=103.11,7.283,.634,120,.042
        shoulder=[(.666,7.279),(.699,7.253),(.736,7.212),(.768,7.224),
                  (.803,7.269),(.852,7.283),(.896,7.279),(.945,7.245),
                  (.976,7.191),(.99,7.066),(.99,6.91)]
    else:
        centre,radius,span,n,depth=48.15,5.705,.353,96,.024
        shoulder=[(.389,5.699),(.411,5.684),(.434,5.661),(.457,5.666),
                  (.48,5.65),(.504,5.617),(.527,5.552),(.53,5.419)]
    perimeter=2*np.pi*radius
    loops=hallmark(radius,wide)
    beds=dies(loops,.0176 if wide else .00938)
    chart,plain,bottom,floor=pattern(perimeter,span,n,loops,beds)
    offset=-np.pi/4
    def revolved(v,u,r):
        t=offset+(u%1).round(13)*2*np.pi
        return np.column_stack((centre+v,r*np.cos(t),r*np.sin(t)))
    def flatten(uv,depth):
        u,v=uv.T
        along=u/perimeter
        pos=revolved(v,along,radius-depth)
        tex=np.column_stack((.5+v/(4*span),along))
        normal=pos.copy()
        normal[:,0]=0
        return pos,tex,unit(normal)
    def surface(p,f,st,n):
        ids,ix=np.unique(f,return_inverse=True)
        return mesh(p[ids],ix.reshape(-1,3),st[ids],n[ids],sign=-1)
    pos,st,vnormal=flatten(chart,0)
    blocks=[surface(pos,plain,st,vnormal)]
    depth_floor=depth*(1+.34*bottom[:,1]/span)
    bed,coord,vnormal=flatten(bottom,depth_floor)
    # A rounded graver leaves a draw line across the bottom. Its
    # burnished face directs the highlight away from the untouched metal.
    grain=2*np.pi*bottom[:,0]/perimeter+offset
    rake=.305+.068*np.sin(3*grain+.76*bottom[:,1]/span)
    vnormal[:,0]=.235+.077*np.sin(5*grain-.94*bottom[:,1]/span)
    vnormal[:,1]-=np.sin(grain)*rake
    vnormal[:,2]+=np.cos(grain)*rake
    blocks.append(surface(bed,floor,coord,vnormal))
    mouth,stamp,_=flatten(np.vstack(loops),0)
    first=0
    # Quad per cut. Polish short chords of the round punches continuously
    # but leave a crisp corner on the foot of each serif.
    for contour in loops:
        a=np.arange(len(contour))+first
        b=np.roll(a,-1)
        first+=len(contour)
        land=mouth[b]-mouth[a]
        wall=unit(np.cross(land,bed[b]-mouth[a]))
        prev=np.roll(wall,1,axis=0)
        blend=(wall*prev).sum(1)>.80
        normal=unit(wall+prev)
        na=np.where(blend[:,None],normal,wall)
        nb=np.where(np.roll(blend,-1)[:,None],np.roll(normal,-1,0),wall)
        g=np.arange(len(a))*4
        f=np.vstack([np.column_stack((g,g+1,g+2)),np.column_stack((g,g+2,g+3))])
        p=np.stack([mouth[a],mouth[b],bed[b],bed[a]],1).reshape(-1,3)
        tex=np.stack([stamp[a],stamp[b],coord[b],coord[a]],1).reshape(-1,2)
        wn=np.stack([na,nb,nb,na],1).reshape(-1,3)
        blocks.append(mesh(p,f,tex,wn,sign=-1))
    # Turn the rolled shoulders and the entire back in one pass.
    profile=[(span,radius),*shoulder,*[(-x,r) for x,r in shoulder[::-1]],(-span,radius)]
    v,r=np.repeat(profile,n+1,axis=0).T
    along=np.tile(np.linspace(0,1,n+1),len(profile))
    pos=revolved(v,along,r)
    grid=pos.reshape(len(profile),n+1,3)
    step=unit(np.diff(grid,axis=0))
    tangent=unit(np.concatenate([step[:1],step])+np.concatenate([step,step[-1:]]))
    tangent[[0,-1]]=[1,0,0]
    theta=offset+2*np.pi*along
    around=np.column_stack([np.zeros_like(theta),-np.sin(theta),np.cos(theta)])
    normal=np.cross(around,tangent.reshape(-1,3))
    a=np.arange(len(pos)).reshape(-1,n+1)[:-1,:-1].ravel()
    b,c,d=a+1,a+n+2,a+n+1
    faces=np.vstack([np.column_stack([a,b,c]),np.column_stack([a,c,d])])
    # Narrow disjoint UV strips for the back; same axial grain as the crown.
    coords=np.column_stack((np.repeat(np.linspace(0,.24,len(profile)),n+1),along))
    blocks.append(mesh(pos,faces,coords,normal,tangent.reshape(-1,3),-1))
    return join(*blocks)
