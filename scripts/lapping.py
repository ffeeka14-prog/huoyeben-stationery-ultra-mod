"""Tool paths for the shared nib plate and the two engine-turned finishes.

Dimensions use the client charts. No nib logo, border, hole or lettering is
ever etched into these plates. The active die and grind belong to the client.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
from PIL import Image
from surface_finish import normal_map, TAU
from feed_geometry import smooth
from veneer26 import rose


def lathe(dst):
    # A physical cut crosses the boundary of the raw plate, so use periodic
    # differences, including at both ends of each tangent. The client's
    # colour canvas and this normal map have opposite upload orientations.
    n=2048
    u=(np.arange(n,dtype='f4')[None,:]+.5)/n
    v=(np.arange(n,dtype='f4')[:,None]+.5)/n
    a,b=rose(u,v)
    def path(angle):
        # A V tool with rounded nose, slightly bowed land and a second
        # fine ornamental line on either side of the main pass.
        radius=np.sqrt(.0025+.5-.5*np.cos(angle))
        slope=smooth(.013,.58,radius)
        bevel=np.exp(-((radius-.63)/.071)**2)
        return .69*slope+.265*radius-.078*bevel
    p,q=path(a),path(b)
    # Cutting the second family doesn't deposit metal at a crossing.
    h=.5*(p+q-np.sqrt(.0019+(p-q)**2))+.108*p*q
    h+=.0054*np.sin(TAU*(49*v+u)+.63*np.cos(b))+.0031*np.sin(TAU*(83*v-2*u)+.31*np.sin(a))
    du=(np.roll(h,-1,1)-np.roll(h,1,1))*23.4
    dv=(np.roll(h,1,0)-np.roll(h,-1,0))*24.2
    normal_map(dst/'guilloche-normal-2k.png',du,dv)


def edging(x,r):
    # A pair of graduated bright cuts on the rolled wings. All supported
    # dies share this shoulder region; leave the central lettering, grind
    # and slit fields quiet. Keep the cut shallow at each end of a stroke.
    guide=CubicSpline([3.48,4.58,5.96,7.26,8.7,10.36,11.92,14.25,15.54,16.62],
        [.882,1.292,1.884,2.382,2.669,2.759,2.708,2.635,2.553,2.414])
    mid=guide(x).astype('f4')
    scallop=r-mid
    land=smooth(4.39,6.65,x)*(1-smooth(14.87,16.002,x))
    width=.038+.119*land
    g=abs(scallop)
    thinned=np.exp(-((g-width)/.020)**2)
    polished=np.exp(-((g-width-.036)/.027)**2)
    path=(x-5.13)*TAU/.464+.35*np.sin((x-4.22)*2.984)
    turn=.089*np.sin(path)*land
    inner=np.exp(-((g-abs(turn))/.017)**2)
    lip=.5+.5*np.cos(2*path)
    bright=(.23*polished-.575*thinned-.312*inner*land)*land
    bright+=.108*lip*land*np.exp(-(g/.035)**2)
    return bright,(thinned+inner*.68-.67*polished)*land


def nib(dst):
    # 18 mm x 8 mm. Apply long, coherent rolling-stock streaks, then
    # overlapping sweeps from the polishing mop. No isotropic white noise.
    w,h=4096,2048
    x=(np.arange(w,dtype='f4')[None,:]+.5)*18/w
    v=(np.arange(h,dtype='f4')[:,None]+.5)/h
    z=(v-.5)*8
    r=abs(z)
    rng=np.random.default_rng(3620301)

    def drag(blur):
        a=rng.standard_normal((h,1),dtype='f4')
        a=gaussian_filter1d(a,blur,axis=0)
        return (a-a.mean())/a.std()

    fine,medium,lap,band=drag(.71),drag(1.9),drag(5.2),drag(19)
    tilt=drag(8.6)
    centre=np.exp(-(r/1.75)**2)
    wing=r+.30*smooth(8.1,15.2,x)-2.43
    shoulder=smooth(4.52,7.2,x)*(1-smooth(15.45,17.29,x))
    bright=np.exp(-(wing/.17)**2)*shoulder
    satin=np.exp(-((wing+.35)/.21)**2)*shoulder
    buff=smooth(.76,2.55,x)*smooth(.047,.066,v)
    # The slit lips are buffed lengthwise, away from the flexible tines.
    hem=np.exp(-((r-.102)/.074)**2)*(1-smooth(5.7,7.3,x))
    drift=.68*np.sin(1.01*x+.76*z)+.4*np.sin(.38*x-1.6*z)
    drawn=.66*fine+.46*medium+.19*lap
    skip=.48+.27*np.sin(1.36*x+tilt)+.25*np.sin(.67*x+.93*lap)
    laps=np.clip(.41+.54*np.cos(.75*x+.77*tilt+.21*drift),0,1)**2
    hgt=(.064*drawn+.031*fine*skip+.044*medium*laps)*(.83+.25*centre)
    hgt+=.038*np.sin(98*z+.75*drift+.083*x)*(.48+skip)
    hgt+=.022*np.sin(46*z-.54*drift+.24*tilt)
    hgt+=.014*np.cos(16*z+.1*x+.43*drift+.4*band)
    # Two successive buffs change direction over the rolled wing.
    hgt+=satin*(.037*np.sin(78*wing+.82*drift)+.014*np.sin(24*x+38*wing))
    hgt*=1-.7*bright-.69*hem
    for side in (-1,1):
        # Shallow interrupted laps around the tine, shoulder and heel.
        for start,lane,yaw,bow,span in ((3.68,.8,.215,-.012,1.11),
              (6.71,1.85,.167,-.046,1.31),(10.6,2.09,-.067,.011,1.92),
              (13.55,1.6,-.091,.004,1.54)):
            sx=x-start-side*.154
            dz=side*z-lane-yaw*sx-bow*sx*sx
            hgt+=(.049*np.exp(-(dz/.025)**2)-.023*np.exp(-((dz-.042)/.038)**2))*np.exp(-.5*(sx/span)**2)
    hgt*=buff
    # Work at native resolution in the transverse direction; the long
    # axial component is held shallow to survive the client's mip chain.
    ornament,cut=edging(x,r)
    # Hand-lap the broad uncluttered fields. At real pen scale these
    # become a satin reflection, while a macro lens resolves the strokes.
    hgt+=.057*lap*buff*(.84+.32*skip)*(.54+.57*centre)
    hgt+=.027*np.cos(64*z+.73*drift)*buff
    dx=np.gradient(hgt,axis=1)*4.4+np.gradient(ornament,axis=1)*3.62
    dz=np.gradient(hgt,axis=0)*2.16+np.gradient(ornament,axis=0)*3.97
    normal_map(dst/'nib-metallurgy-normal-4k.png',dx,dz)
    rough=118+buff*(12+14*centre+9.6*band+13.3*drawn+9*lap-32*bright+26*satin-24*hem)
    rough+=buff*(5.2*drift+7.6*skip*medium+10.2*laps+4.9*np.cos(37*z-.74*np.sin(.47*x)))
    rough+=33.2*cut+5.1*lap*buff
    rough+=128-rough.mean()
    out=np.rint(np.clip(rough,48,210)).astype('uint8')
    assert abs(out.mean()-128)<.5 and np.ptp(out[:94])==0
    Image.fromarray(out).save(dst/'nib-metallurgy-roughness-4k.png',compress_level=9)


def plates(dst):
    lathe(dst)
    nib(dst)
