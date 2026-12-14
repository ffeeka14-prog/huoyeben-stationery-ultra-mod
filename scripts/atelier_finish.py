"""Periodic optical finishes for the 512 x 256 surface tile in the writer and studio."""
import numpy as np
from PIL import Image
from surface_finish import laminate, metallurgy, engine_turn

# Optical values apply only to the independently addressable surfaces.
PLATES=[
 ('drawn-palladium','铂银细拉丝','satin','#b8bec3','#767c82',.283,.926,.115),
 ('champagne-silk','香槟金缎面','satin','#d8b274','#936a3e',.31,.91,.085),
 ('graphite-blast','石墨喷砂钛','satin','#40454a','#797c7e',.466,.79,.238),
 ('frosted-titanium','雾银微喷砂','satin','#a1a5a9','#dddeda',.407,.78,.197),
 ('bronze-rose','古铜玑镂','alloy','#aa694c','#4f2d25',.298,.925,.23),
 ('night-rose','午夜蓝玑镂','alloy','#223852','#6798ae',.255,.82,.22),
 ('oxblood','勃艮第酒红纵纹','lacquer','#692638','#e19876',.205,.035,.038),
 ('moonstone','月白贝母纵纹','lacquer','#d4cbb9','#edeee9',.178,.055,.029),
]
def rgb(code):
    return np.array(list(bytes.fromhex(code[1:])),dtype='f4')

def veneer(key,colour):
    # Avoid simulated light stripes. Only intrinsic grain is stored, leaving
    # specular reflections, lens angle and lighting to the host.
    h,w=256,512
    y,x=np.mgrid[0:h,0:w].astype('f4')
    u,v=(x+.5)/w*2*np.pi,(y+.5)/h*2*np.pi
    rng=np.random.default_rng(10863+sum(map(ord,key)))
    def noise(sigma_x,sigma_y):
        r=rng.standard_normal((h,w))
        fx=np.fft.fftfreq(w)[None,:]*sigma_x
        fy=np.fft.fftfreq(h)[:,None]*sigma_y
        a=np.fft.ifft2(np.fft.fft2(r)*np.exp(-2*np.pi**2*(fx**2+fy**2))).real
        return (a-a.mean())/a.std()
    if key in ['drawn-palladium','champagne-silk']:
        gain=1 if key=='drawn-palladium' else .78
        z=(noise(17,.28)*5.7+noise(62,.12)*3.3+noise(3,.6)*1.8+noise(.4,.4)*1.4)*gain
    elif key in ['graphite-blast','frosted-titanium']:
        z=noise(.32,.33)*6.85+noise(1,1)*2.1+noise(6,7)*.96
    elif key.endswith('rose'):
        # Interleaved bands on an engine-turned sleeve. Five samples per cut.
        a,b=32*u+16*v+.75*np.sin(4*v),32*u-16*v+.75*np.sin(2*u)
        p,q=.5+.5*np.cos(a),.5+.5*np.cos(b)
        z=14*(p+q-1)-22*(p**8+q**8-.39)+13*(p**22+q**22-.24)+noise(.45,.5)*1.4
    elif key=='vermilion-ripple':
        m=6*v+1.93*np.sin(2*u+v)+1.4*np.sin(u-v)+.54*np.sin(4*u-2*v)+noise(15,9)*.14
        r=np.clip(.53+.28*np.sin(m)+.11*np.sin(3*m+u)+.09*np.cos(8*m)+noise(3,1)*.025,0,1)
        return rgb('#201619')+r[:,:,None]**2*rgb('#bf4322')
    elif key=='smoked-walnut':
        wander=1.1*np.sin(u+v)+.8*np.sin(3*u-v)+.25*np.sin(4*u+3*v)
        m=18*v+wander+noise(33,6)*.51
        pores=np.maximum(noise(3,.4)-1.04,0)
        z=11*np.sin(m)+4*np.sin(2*m)+noise(28,1.8)*7+noise(4,.25)*4-13*pores
    else:
        raise ValueError(key)
    return rgb(colour)+z[:,:,None]

def apply(dst,data):
    engine_turn(dst,detail=True)
    metallurgy(dst,detail=True)
    ext=data['contributes']['stationery']
    ext['materials'] += [dict(id=i,label=l,kind=k,baseColor=c,secondaryColor=s,roughness=r,
                            metalness=m,normalStrength=n,textureScale=1) for i,l,k,c,s,r,m,n in PLATES]
    for mat in ext['materials'][2:]:
        key=mat['id']
        file=key+'.webp'
        if key=='oxblood':
            laminate(dst,key,28,[30,12,23],[145,36,55],[251,184,139])
        elif key=='moonstone':
            laminate(dst,key,24,[77,75,78],[210,202,183],[255,253,243])
        else:
            tile=veneer(key,mat['baseColor'])
            Image.fromarray(np.rint(tile.clip(0,255)).astype('uint8')).save(dst/file,lossless=True,method=5)
        mat['texture']='ultra-stationery/'+file
        data['assets'].append(dict(path=mat['texture'],file=file))
