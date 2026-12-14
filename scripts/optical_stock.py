"""Celluloid striations and polished finishes for the shared 512 x 256 tile."""
import numpy as np
from PIL import Image
from feed_geometry import smooth
from atelier_finish import PLATES, rgb, veneer
from surface_finish import metallurgy, engine_turn

ADDITIONS=[
    ('fir-black','松石绿黑纵纹','lacquer','#397765','#101c19',.192,.028,.021),
    ('moss-glass','橄榄蜜金渐变纵纹','lacquer','#9b9a40','#433a1f',.203,.034,.025),
    ('tortoise-honey','琥珀玳瑁纵纹','lacquer','#ab6228','#391c14',.198,.042,.027),
    ('obsidian','曜石黑亮漆','lacquer','#131517','#383d45',.159,.023,.009),
    ('ivory-cream','暖象牙白亮漆','lacquer','#efdfbe','#d3bc98',.207,.016,.011),
    ('fluted-gilt','浅金直线雕纹','alloy','#d2ad6e','#796343',.243,.891,.048),
]
# Bonding strip, body and nacre colours in sRGB, then pitch in turns and
# fraction of the pitch occupied by a black spacer.
STRIPS={
    'fir-black':        ('#071814','#38836e','#93bba0',32,.239),
    'moss-glass':       ('#242014','#828735','#d6d27a',32,.216),
    'tortoise-honey':   ('#29120f','#ae5c22','#fcd171',24,.187),
    'jade-fine':        ('#081c1a','#22785a','#a5d398',32,.224),
    'ocean-wide':       ('#09162d','#285c93','#8ab4db',24,.249),
    'moonstone':        ('#5f5c54','#cfc3b4','#fffcf1',24,.166),
    'oxblood':          ('#230e17','#812432','#dc8e70',28,.222),
}


def celluloid(key):
    """Axial u, circumferential v. Sample a bundle of nacre lamellae
    per strip. No lens highlights, fake shadow or screen-space term.
    Both axes close; only the *interior* undulates along the rod.
    """
    base,body,pearl,count,bond=STRIPS[key]
    rng=np.random.default_rng(61407+sum(map(ord,key)))
    w,h=512,256
    samples=8
    tau=np.float32(2*np.pi)
    t=tau*((np.arange(w,dtype='f4')[None,:]+.5)/w)
    row=(np.arange(h*samples,dtype='f4')[:,None]+.5)*count/(h*samples)
    j=row.astype(int)
    f=row-j.astype('f4')
    def random(lo,hi):
        return rng.uniform(lo,hi,count)[j].astype('f4')
    # A 2% pitch allowance for hand-assembled laminates. The cement
    # remains straight even on the tortoise and semi-clear fade.
    margin=.5*bond+random(-.012,.012)
    edge=np.minimum(f,1-f)
    cover=smooth(margin-.029,margin+.028,edge)
    facet=(f-.5)/(1-2*margin)
    a=random(0.,tau)
    b=random(0.,tau)
    tilt=random(-.83,.83)
    # Pearlescent fibre follows each slice. Silvered edge inclusions
    # live underneath the outer lacquer. Avoid full-scale white runs.
    flow=tilt*facet+.17*np.sin(t*2+a)+.12*np.sin(t*3+b)
    value=random(.465,.662)+random(-.133,.133)*facet
    var=.102*np.sin(t+a+flow)+.071*np.cos(3*t+b+flow*3.6)
    var+=.043*np.sin(7*t+a+flow*5.1)+.017*np.cos(19*t+b+flow*4.7)
    var+=.014*np.sin(4*t+a+14*f)+.032*np.cos(9*facet-b*.4)
    if key=='fir-black':
        var*=.52
        value=.85*value+.126
    elif key=='tortoise-honey':
        roll=np.sin(2*t+a+flow*.64)+.54*np.sin(5*t+b+flow*2.74)
        var+=.33*np.tanh(2.08*roll)+.023*np.cos(18*t+a+flow*6.3)
    elif key=='moonstone':
        var*=.7
        value+=.065
    elif key=='moss-glass':
        var*=.72
    luminance=value+var+.118*np.exp(-((edge-margin-.068)/.042)**2)
    resin=rgb(body)+(rgb(pearl)-rgb(body))*smooth(.526,.996,luminance)[:,:,None]
    resin=rgb(base)+(resin-rgb(base))*smooth(.02,.53,luminance)[:,:,None]
    seam=rgb(base)
    if key=='moss-glass':
        # A dyed sleeve, with a short amber window towards the grip. The
        # transition is staggered from strip to strip and closes behind
        # the posted cap, keeping the tile usable on a cap or grip too.
        u=t/tau
        step=random(.145,.351)
        window=(1-smooth(step-.028,step+.026,u))+smooth(.827,.991,u)
        warm=(1-smooth(.098,.49,u))+smooth(.805,1,u)
        grain=.29*np.sin(3*t+b)+.12*np.cos(5*t+a+6*facet)
        amber=rgb('#e3b729')+(grain+.025)[:,:,None]*rgb('#536130')
        resin=resin*(1-.89*warm[:,:,None])+amber*(warm*.89)[:,:,None]
        seam=seam+(amber*.66-seam)*(window*.93)[:,:,None]
    rgb_tile=seam+(resin-seam)*cover[:,:,None]
    linear=(rgb_tile.clip(0,255).reshape(h,samples,w,3)/255)**2.2
    return np.mean(linear,axis=1)**(1/2.2)*255


def colour_stock(key,base):
    if key in STRIPS:
        return celluloid(key)
    if key in ('obsidian','ivory-cream','fluted-gilt'):
        rng=np.random.default_rng(1546)
        v,u=np.mgrid[0:256,0:512].astype('f4')
        u,v=2*np.pi*(u+.5)/512,2*np.pi*(v+.5)/256
        pore=rng.standard_normal(u.shape)
        wave=np.sin(3*u+v+.25*np.sin(u))+np.cos(u-4*v)
        if key=='fluted-gilt':
            s=(v*40)/(2*np.pi)
            fine=.5+.5*np.cos(s*2*np.pi)
            z=-57*fine**7+7*fine+10*np.cos(s*2*np.pi+.94)+2.6*pore+.95*wave
            return rgb(base)+z[:,:,None]
        if key=='obsidian':
            return rgb(base)+(.56*wave+.29*pore)[:,:,None]
        return rgb(base)+(1.63*wave+.77*pore+.51*np.cos(8*v+np.sin(u*3+v)))[:,:,None]
    a=veneer(key,base)
    if key in ('graphite-blast','frosted-titanium'):
        # Retain the grain normal from the physical renderer. Reduce
        # granular colour variation that looked like white specks.
        gain=.48 if key=='graphite-blast' else .62
        return rgb(base)+gain*(a-rgb(base))
    if key=='smoked-walnut':
        y,x=np.mgrid[0:256,0:512]
        x,y=(x+.5)*np.pi/256,(y+.5)*np.pi/128
        warp=2.84*np.sin(y-2*x+.4*np.cos(3*y))+.41*np.cos(3*x+4*y)
        growth=7*y+warp
        line=(.5+.5*np.cos(growth))**15
        return a+(-.159*line+.069*np.cos(growth+.6))[:,:,None]*rgb('#905735')
    return a


def plates(dst,data):
    engine_turn(dst,detail=True)
    metallurgy(dst,detail=True,lapped=True)
    ext=data['contributes']['stationery']
    ext['materials'] += [dict(id=i,label=l,kind=k,baseColor=c,secondaryColor=s,roughness=r,
                        metalness=m,normalStrength=n,textureScale=1) for i,l,k,c,s,r,m,n in PLATES+ADDITIONS]
    present={a['file'] for a in data['assets']}
    for mat in ext['materials']:
        key=mat['id']
        file=key+'.webp'
        tile=colour_stock(key,mat['baseColor'])
        assert np.isfinite(tile).all() and tile.shape==(256,512,3)
        Image.fromarray(np.rint(tile.clip(0,255)).astype('uint8')).save(dst/file,lossless=True,method=5)
        mat['texture']='ultra-stationery/'+file
        if file not in present:
            data['assets'].append(dict(path=mat['texture'],file=file))
