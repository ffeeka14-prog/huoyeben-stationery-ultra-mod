"""Material colour plates for the 512 × 256 authoring contract.

The same tile wraps a barrel, a cap, a grip or a projected side view. All
fields live on a torus. Only the constituents of the stock are represented
here, never a reflection of the studio or the cast shadow of another part.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
from feed_geometry import smooth
from atelier_finish import rgb

TAU = np.float32(2*np.pi)

# Liner, deep dye, body, lamella, shell, sections, width of the bonding leaf.
BLANKS = {
    'jade-fine':      ('#041410','#063829','#11805b','#75c18a','#e2ebba',32,.222),
    'ocean-wide':     ('#060f22','#10264a','#275992','#60acd9','#c1ebf5',24,.240),
    'oxblood':        ('#190911','#420c1c','#902031','#ce6558','#f7cf97',28,.228),
    'fir-black':      ('#071211','#10322d','#277869','#71aa8e','#c9e2b9',32,.252),
    'moonstone':      ('#70665e','#9f9392','#d7c5b0','#f5ead7','#fffffa',24,.152),
    'tortoise-honey': ('#20100b','#502415','#bc6524','#f5af43','#ffe8a2',24,.186),
    'moss-glass':     ('#242015','#474221','#858733','#cbca5c','#f8e799',32,.212),
}
# Roughness and normal strength are multiplied with the host's stock grain.
# Do not boost the normal of the buried pearl layer through the polished resin.
FINISH = {
    'jade-fine': (.203,.025,.021), 'ocean-wide': (.190,.024,.023),
    'moonstone': (.194,.046,.018), 'fir-black': (.175,.020,.014),
    'moss-glass': (.193,.028,.022), 'tortoise-honey': (.187,.038,.020),
    'oxblood': (.185,.026,.019), 'obsidian': (.141,.018,.009),
    'ivory-cream': (.198,.013,.017), 'vermilion-ripple': (.314,.012,.082),
    'smoked-walnut': (.414,.012,.152), 'graphite-blast': (.475,.834,.21),
    'frosted-titanium': (.417,.831,.178), 'champagne-silk': (.305,.923,.075),
    'drawn-palladium': (.268,.94,.09), 'bronze-rose': (.265,.931,.285),
    'night-rose': (.236,.863,.266), 'fluted-gilt': (.218,.931,.012)
}


def mix(a,b,f):
    return a+(b-a)*f[...,None]


def palette(f,entries):
    """Interpolate dyes. Knots use measured working sRGB values."""
    x,c=zip(*entries)
    return np.stack([np.interp(f,x,ch).astype('f4') for ch in zip(*map(rgb,c))],axis=-1)


def filter_colour(pixels):
    s=pixels.clip(0,255)/np.float32(255)
    h,w,_=s.shape
    # Area filter linear radiance, not gamma-encoded channel values.
    lin=np.where(s<.04045,s/12.92,((s+.055)/1.055)**2.4)
    lin=lin.reshape(256,h//256,512,w//512,3).mean((1,3))
    return 255*np.where(lin<.0031308,lin*12.92,1.055*lin**(1/2.4)-.055)


class Stock:
    def __init__(self,key,sx=2,sy=4):
        self.key=key
        self.rng=np.random.default_rng(260601+sum((i+1)*ord(c) for i,c in enumerate(key)))
        self.u=(np.arange(sx*512,dtype='f4')[None,:]+.5)/(sx*512)
        self.v=(np.arange(sy*256,dtype='f4')[:,None]+.5)/(sy*256)

    def grain(self,nx,ny,du=0,dv=0):
        # C2 joins in both directions, including through a distorted domain.
        base=self.rng.standard_normal((ny,nx),dtype='f4')
        y,x=np.broadcast_arrays((self.v+dv)*ny,(self.u+du)*nx)
        return map_coordinates(base,[y,x],order=3,mode='grid-wrap')

    def nacre(self):
        key,u,v=self.key,self.u,self.v
        liner,dark,body,pearl,shell,count,bond=BLANKS[key]
        j=(v*count).astype(int)
        f=v*count-j.astype('f4')
        def leaf(lo,hi):
            return self.rng.uniform(lo,hi,count).astype('f4')[j]
        # Each sheet in the roll has its own fibre axis, dye density and
        # fraction of clear binder. Keep the cement lines mechanically true.
        a,b,angle=leaf(0,TAU),leaf(0,TAU),leaf(-1,1)
        margin=bond*.5+leaf(-.009,.009)
        edge=np.minimum(f,1-f)-margin
        ramp=smooth(-.024,.024,edge)
        shoulder=np.exp(-((edge-.066)/.036)**2)
        t=u*TAU
        curl=self.grain(11,count*2)
        du=angle*.093*(f-.5)+.027*np.sin(t*2+a+f*2.5)+.0047*curl
        dv=(.50*np.sin(3*t+b)+.17*curl+.065*np.sin(8*t+b+4*f))/count
        segments=self.grain(14,count*2,du,dv)
        fleck=self.grain(53,count*6,du*.29,dv*.39)
        split=self.grain(29,count*4,du*.37,dv*.26)
        fine=self.grain(83,count*12,du*.072,dv*.22)
        # Broken, overlapping shell fragments. A fraction of flakes flip
        # together, a fraction show the differently coloured lower sheet.
        broad=.114*np.sin(t+a+2*f*angle)+.082*np.cos(3*t+b+angle*f*4)
        strata=.124*np.tanh(segments*1.74)+.069*np.tanh(split*2.35)
        chips=.078*fleck+.047*fine+.123*smooth(.80,1.40,fleck+.4*split)
        split_edge=np.exp(-((split-.41)/.245)**2)
        tone=leaf(.444,.608)+.074*angle*(f-.5)+.075*shoulder
        if key=='tortoise-honey':
            blot=self.grain(11,count*2,du*.34,dv*.47)
            tone=tone+.292*np.tanh(2.7*blot)+.72*broad+.85*strata+.54*chips
            tone+=.123*np.exp(-((blot-.29)/.17)**2)
        elif key=='moonstone':
            tone=tone+.042+.76*broad+strata+chips+.064*split_edge
        elif key=='fir-black':
            tone=tone+.049+.65*broad+.78*strata+.58*chips
        elif key=='ocean-wide':
            tone=tone+broad+1.1*strata+chips+.067*split_edge
        else:
            tone=tone+broad+strata+chips+.035*split_edge
        cell=palette(tone,[(.05,dark),(.48,body),(.79,pearl),(1.17,shell)])
        if key=='moonstone':
            # Rose and blue-green platelets are enclosed in the ivory core.
            cell+=np.tanh(segments-split)[...,None]*np.array([8,-2,-14],'f4')
        if key in ('ocean-wide','jade-fine','fir-black'):
            cell+=np.tanh(split+curl*.38)[...,None]*np.array([2,-2,11],'f4')
        resin=rgb(liner)+(.036*np.sin(3*t+a)+.015*segments)[...,None]*rgb(body)
        if key=='moss-glass':
            # Dyed sleeve. The staggered ends of the green sheets are still
            # visible through the warm band; the far seam closes in amber.
            run=leaf(.155,.325)+.007*fleck
            window=(1-smooth(run-.027,run+.035,u))+smooth(.865,.995,u)
            transition=(1-smooth(.10,.52,u))+smooth(.808,1,u)
            honey=palette(.55+.095*segments+.076*fleck+broad,[
                (.04,'#8d4915'),(.54,'#dfa722'),(.91,'#ffe76b'),(1.14,'#fff2bc')])
            cell=mix(cell,honey,.87*transition)
            resin=mix(resin,honey*.74,window*.92)
        return mix(resin,cell,ramp)

    def walnut(self):
        u,v=self.u,self.v
        # Sawed figure with irregular latewood spacing, deflected around
        # small pin knots. The long vessels bend with the annual rings.
        wave=.018*np.sin(TAU*(2*u+v))+.014*np.cos(TAU*(u-3*v))
        axis=v+wave+.012*self.grain(6,7)+.0029*self.grain(16,10)
        knots=np.zeros_like(axis)
        for x,y,rx,ry in [(.36,.33,.113,.062),(.78,.82,.084,.041)]:
            s=np.sin(np.pi*(u-x))/(np.pi*rx)
            r=np.sin(TAU*(v-y))/(TAU*ry)
            d=(np.sin(np.pi*(v-y))/(np.pi*ry))**2+s*s
            axis+=.89*ry*r*np.exp(-.74*d)
            knots+=np.exp(-3.4*d)+.18*np.exp(-((d-.57)/.13)**2)
        rings=14*axis+.30*self.grain(4,10,dv=axis-v)
        late=(.5+.5*np.cos(TAU*rings))**7
        curl=self.grain(22,48,dv=.47*(axis-v))
        ray=self.grain(108,32,dv=.46*(axis-v))
        vessel=self.grain(61,274,dv=.59*(axis-v))
        long=self.grain(12,157,dv=.48*(axis-v))
        medulla=self.grain(228,59,dv=.33*(axis-v))
        pores=smooth(.61,1.68,vessel+.28*long)
        light=.51+.064*self.grain(6,7)+.108*np.sin(TAU*rings+1.34)
        light+=.116*long+.044*curl-.194*late-.237*pores-.38*knots
        light+=.035*ray+.053*smooth(1.0,1.7,medulla+.56*ray)
        return palette(light,[(-.13,'#1e100d'),(.27,'#422317'),(.54,'#623b27'),
                              (.78,'#885539'),(1.18,'#ca915f')])

    def ripple(self):
        # Alternating red and black vulcanized stock, folded back into a
        # solid rod. Multiple fold wavelengths and fine sulphur-bearing veins.
        u,v=self.u,self.v
        bend=self.grain(4,6)
        swirl=v+.057*np.sin(TAU*(2*u+v))+.044*np.cos(TAU*(u-2*v))
        swirl+=.021*np.sin(TAU*(3*u+2*swirl))+.014*bend
        swirl+=.0039*self.grain(14,20,dv=(swirl-v)*.62)
        lamina=TAU*(7*swirl+.087*self.grain(7,12,dv=swirl-v))
        core=.48+.36*np.sin(lamina)+.13*np.cos(2*lamina+.7)+.073*np.cos(3*lamina+.35*bend)
        veins=.113*np.sin(4*lamina+.55*bend)+.083*np.sin(7*lamina-TAU*u)
        value=core+veins+.056*self.grain(23,84,dv=swirl-v)
        ink=palette(value,[(-.15,'#100e13'),(.22,'#24161b'),(.47,'#431920'),
                           (.63,'#70241d'),(.87,'#b44327'),(1.11,'#db7542')])
        return ink+self.grain(240,200)[...,None]*1.12

    def quiet(self,base):
        u,v=self.u,self.v
        # Lacquer is exceptionally even. Only break up the solid sRGB
        # ground; bright ribbons must come from the moving environment.
        mist=self.grain(7,7)+.49*self.grain(33,19)
        if self.key=='obsidian':
            bloom=self.grain(5,10)+.24*np.sin(TAU*(4*v-u))
            return base+mist[...,None]*.83+bloom[...,None]*np.array([.3,1.18,2.02],'f4')
        grain=.44*self.grain(14,118)+.73*mist
        weave=np.cos(TAU*(23*v+2*u)+np.sin(TAU*(3*u+v))*.45)
        weave*=np.cos(TAU*(23*v-2*u)-np.sin(TAU*(2*u-v))*.29)
        return base+(grain+.86*weave)[...,None]*np.array([1.3,2.2,3.1],'f4')

    def metals(self,base):
        u,v=self.u,self.v
        key=self.key
        dust=self.grain(430,240)
        if key in ('drawn-palladium','champagne-silk'):
            # Independent long draws, interrupted skips and overlapping laps.
            slope=.00066*self.grain(4,8)
            if key=='drawn-palladium':
                brushed=self.grain(8,261,dv=slope)+.42*self.grain(5,103)
                fade=self.grain(29,136)
                skipping=self.grain(18,330,dv=.00043*np.sin(4*TAU*u))
                tone=9.2*brushed+4.1*fade+6.6*skipping+1.7*dust
                tone-=12*smooth(1.2,1.74,skipping-.25*fade)
            else:
                # A softer circumferential dress, rather than a recoloured
                # copy of the lengthwise brushed silver.
                lathe=self.grain(468,6,du=slope)
                dress=self.grain(212,14)+.54*self.grain(420,21)
                tone=6.7*lathe+3.8*dress+2.4*dust+1.8*self.grain(31,8)
        elif key in ('graphite-blast','frosted-titanium'):
            # A second, finer bead blast without hard isolated white points.
            grit=self.grain(410,190)
            pits=smooth(.82,1.49,grit)
            fine=np.tanh(.98*dust+.26*grit)
            if key=='graphite-blast':
                tone=7*fine+3.3*grit-5.2*pits+1.9*self.grain(57,32)
            else:
                tone=8.8*fine+2.3*grit-3.2*pits+1.38*self.grain(78,38)
        elif key=='fluted-gilt':
            # 32 burnished flats with narrow V recesses. The more deeply
            # cut grooves retain a little of the cooler base alloy.
            root=.5+.5*np.cos(TAU*32*v)
            cut=root**9
            rim=np.exp(-((root-.692)/.13)**2)
            tone=9-67*cut+11*rim-4.2*root+3.1*self.grain(19,239)+1.44*dust
        elif key.endswith('-rose'):
            # The GLB albedo is a canvas with flipY=false, while the 2K
            # alloy tile is an HTML image uploaded with flipY=true.
            p,q=rose(16*u,-8*v)
            dark=np.maximum((.5+.5*np.cos(p))**5,(.5+.5*np.cos(q))**5)
            mid=.5*(np.cos(p)+np.cos(q))
            tone=12-28*dark+5*mid+1.6*dust
            if key=='night-rose':
                tone*=.82
        else:
            raise ValueError(key)
        return base+tone[...,None]

    def develop(self,base):
        if self.key in BLANKS:
            return self.nacre()
        if self.key=='smoked-walnut':
            return self.walnut()
        if self.key=='vermilion-ripple':
            return self.ripple()
        if self.key in ('obsidian','ivory-cream'):
            return self.quiet(base)
        return self.metals(base)


def rose(u,v):
    """Two intersecting passes of the same eccentric rose engine."""
    bend=.47*np.sin(TAU*v)+.145*np.sin(2*TAU*v)
    drift=.29*np.sin(TAU*u)
    return TAU*(3*u+4*v)+bend+drift,TAU*(3*u-4*v)+bend-drift


def colour_plates(dst,manifest):
    materials=manifest['contributes']['stationery']['materials']
    assert set(FINISH)=={p['id'] for p in materials}
    for plate in materials:
        key=plate['id']
        plate['roughness'],plate['metalness'],plate['normalStrength']=FINISH[key]
        layers=Stock(key).develop(rgb(plate['baseColor']))
        result=filter_colour(layers)
        assert np.isfinite(result).all() and result.shape==(256,512,3)
        tile=Image.fromarray(np.rint(result).clip(0,255).astype('uint8'))
        tile.save(dst/(key+'.webp'),lossless=True,method=6)
        print(key, 'mean sRGB',result.mean((0,1)).round(1),'deviation',result.std((0,1)).round(1),flush=True)
