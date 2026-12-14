"""Generate tangent-space PBR signals and prefiltered resin laminations."""
import numpy as np
from PIL import Image
from feed_geometry import smooth

TAU = np.float32(2*np.pi)


def normal_map(path, dx, dy):
    # Store an actual unit vector, not two independent colours. Avoid any
    # directional light or cast shadow that would rotate with the stationery.
    inv = 127.5/np.sqrt(1+dx*dx+dy*dy)
    data = np.stack((127.5-inv*dx, 127.5-inv*dy, 127.5+inv), axis=2)
    Image.fromarray(np.rint(data).astype('uint8')).save(path, compress_level=8)


def engine_turn(dst, detail=False):
    # The renderer repeats this tile 16 x 8. Two crossing families of
    # eccentric cuts resolve at pen scale; satin draw marks survive close-up.
    n = 2048
    u = (np.arange(n, dtype='f4')[None, :]+.5)/n
    v = (np.arange(n, dtype='f4')[:, None]+.5)/n
    f = TAU*(10*u+6*v)+.51*np.sin(TAU*(2*v-u))
    g = TAU*(10*u-6*v)-.51*np.sin(TAU*(2*v+u))
    a, b = .5+.5*np.cos(f), .5+.5*np.cos(g)
    h = .46*(a+b)+.23*a*b-.248*(a**10+b**10)+.078*(a**24+b**24)
    h += .013*np.sin(TAU*62*v+.63*np.sin(TAU*3*u))
    h += .004*np.sin(TAU*114*v-.56*np.cos(TAU*2*u))
    if detail:
        # A second diamond tool scores fine paired edges in alternating cells.
        h += .026*(np.sin(5*f)*np.sin(g)+np.sin(5*g)*np.sin(f))
        h += .011*np.sin(TAU*(78*v+3*u)+.2*np.sin(f-g))
    du = (np.roll(h, -1, 1)-np.roll(h, 1, 1))*5.71
    dv = (np.roll(h, -1, 0)-np.roll(h, 1, 0))*8.05
    normal_map(dst/'guilloche-normal-2k.png', du, dv)


def metallurgy(dst, detail=False, *, lapped=False):
    # Nib chart in mm: 18 along the tines, 8 across. The client adds the
    # user's die, slit polish and plating after this signal is sampled.
    h, w = 2048, 4096
    x = (np.arange(w, dtype='f4')[None, :]+.5)*18/w
    v = (np.arange(h, dtype='f4')[:, None]+.5)/h
    z = (v-.5)*8
    rng = np.random.default_rng(128051)
    def bands(sigma):
        stream = rng.standard_normal((h, 1), dtype=np.float32)
        weights = np.exp(-.5*(np.arange(-6, 7, dtype='f4')/sigma)**2)
        out = sum(a*np.roll(stream, i-6, 0) for i, a in enumerate(weights))
        return out/np.std(out)
    # A broad polish over the rolled edges, more pronounced draw marks down
    # the centre. Leave the underside UV gutter quiet under a grazing light.
    crown = np.exp(-((np.abs(z)/2.07)**2.8))
    lip = np.exp(-((np.abs(z)-2.46)/.37)**2)
    wear = smooth(.055, .089, v)*smooth(.9, 3.06, x)
    fibre = .67*bands(1.47)+.32*bands(.58)
    polish = .24+.69*crown+.17*lip
    height = .065*fibre*polish*wear
    # Wide breaks in the tooling streaks avoid a repeating comb of highlights.
    wave = .59*np.sin(.69*x+.74*z)+.27*np.cos(1.22*x-1.42*z)
    height += .024*np.sin(168*z+wave)*polish*wear
    height += .032*np.cos(51*z+.45*np.sin(.92*x-5*z))*wear
    height += .017*np.sin(27*x+.6*np.cos(5*z))*lip*wear
    for side in (-1, 1):
        for origin, lane, slope in ((3.77, .92, .18), (8.19, 2.26, -.085), (13.58, 1.94, -.05)):
            dx = x-origin-side*.109
            dist = side*z-lane-slope*dx+.008*dx**2
            sweep = np.exp(-.5*(dx/1.49)**2)
            height += (.045*np.exp(-(dist/.024)**2)-.023*np.exp(-((dist-.034)/.039)**2))*sweep
    if detail:
        # Interrupted polishing tracks with a smooth exit on the rolled wings.
        marks = bands(.65)*np.sin(.71*x+.4*bands(2.4)) + .61*bands(.36)*np.sin(1.28*x)
        height += .019*marks*wear*(.87-.48*lip)
    if lapped:
        # A shallow change in polishing direction on the shoulders. The
        # footprint follows the return at the heel but contains no hole,
        # branding or lettering. Those differ between dies and belong on
        # the active workbench layers.
        distance=np.abs(z)-2.365+.34*smooth(8.26,15.85,x)
        flank=smooth(4.99,7.82,x)*(1-smooth(15.8,16.79,x))
        burnish=np.exp(-(distance/.146)**2)*flank
        satin=np.exp(-((distance+.235)/.12)**2)*flank
        sweep=np.sin(76*z+.42*np.sin(.7*x+z)+.063*x*x)
        height=height*(1-.62*burnish)
        height+=.025*sweep*wear*(1.1*satin+.5*crown)
        height+=.016*wear*np.cos(46*x+.66*wave+9*z)*(satin-.32*burnish)
        # A few fine, intermittent laps in the direction of draw. Avoid
        # full-frame white noise. It shimmers under mip filtering.
        crossed=np.cos(.84*x+.93*bands(1.74)+.6*wave)
        cuts=np.maximum(crossed,0)**3*bands(.85)
        height+=.033*cuts*wear*polish
        height*=smooth(.047,.058,v)
    dx = np.gradient(height, axis=1)*6.25
    dz = np.gradient(height, axis=0)*1.36
    normal_map(dst/'nib-metallurgy-normal-4k.png', dx, dz)
    # 128 is zero variation for both the worker and fallback decoder.
    rough = 109+wear*(20+17*crown-28*lip+11*fibre+10*bands(3.21)+3.6*wave)
    rough += 4.1*np.cos(28*z-.25*np.sin(.63*x))*wear
    if detail:
        rough += (5.7*marks-3.1*lip)*wear
    if lapped:
        rough+=(21*satin-18*burnish+7.6*cuts+2.8*sweep*crown)*wear
        rough+=128-np.mean(rough)
        # No directional detail in the UV gutter under the nib.
        rough=109+(rough-109)*smooth(.048,.056,v)
    im = np.rint(np.clip(rough, 52, 201)).astype('uint8')
    Image.fromarray(im).save(dst/'nib-metallurgy-roughness-4k.png', compress_level=8)


def laminate(dst, key, count, base, mid, light):
    # Supersample in the circumferential direction, average in linear light
    # into the exact 512 x 256 surface tile used by the desktop and writer.
    h, w = 256*8, 512
    u = (np.arange(w, dtype='f4')[None, :]+.5)/w
    v = (np.arange(h, dtype='f4')[:, None]+.5)/h
    rng = np.random.default_rng(6614+count)
    index = np.floor(v*count).astype(int)
    local = v*count-index
    edge = np.minimum(local, 1-local)
    def random(lo, hi):
        return rng.uniform(lo, hi, count)[index].astype('f4')
    # The narrow bonding strips run the full length. Only the nacre inside
    # them changes orientation and tone, never the cylinder's seam position.
    value = random(.41, .83)
    for frequency, tilt, gain in ((3, 1.18, .157), (8, .83, .108), (19, .40, .061), (41, .27, .036)):
        phase = random(0, TAU)
        yaw = random(-tilt, tilt)*(local-.5)
        value = value+gain*np.sin(TAU*(frequency*u+yaw)+phase+.43*np.sin(2*TAU*u+phase*.21))
    fibre = local*4+random(-.61, .61)*np.sin(2*TAU*u+random(0, TAU))
    value += .044*np.cos(TAU*fibre)+.016*np.cos(TAU*(1.71*fibre+.21*np.sin(4*TAU*u)))
    value += .158*np.exp(-((edge-.169)/.039)**2)
    chroma = np.asarray([base, mid, light], dtype='f4')
    band = smooth(.102, .167, edge)
    # Match the existing signed-off emerald and ocean palettes with a soft
    # pearl highlight, separate from the renderer's moving clearcoat.
    rgb = base+(chroma[1]-chroma[0])*smooth(.06, .69, value)[:, :, None]
    rgb += (chroma[2]-chroma[1])*smooth(.65, 1.27, value)[:, :, None]
    rgb = chroma[0]+band[:, :, None]*(rgb-chroma[0])
    linear = np.mean((rgb.reshape(256, 8, w, 3)/255)**2.2, axis=1)
    tile = np.rint(np.clip(linear, 0, 1)**(1/2.2)*255).astype('uint8')
    Image.fromarray(tile).save(dst/(key+'.webp'), lossless=True, method=6)


def finish(dst, manifest):
    engine_turn(dst)
    metallurgy(dst)
    laminate(dst, 'jade-fine', 32, [8, 26, 24], [37, 135, 94], [191, 224, 172])
    laminate(dst, 'ocean-wide', 24, [10, 21, 40], [52, 113, 172], [169, 214, 231])
    ext = manifest['contributes']['stationery']
    ext['studio'] = {'freeFlight':True}
    jade, ocean = ext['materials']
    jade.update(roughness=.223, normalStrength=.034)
    ocean.update(roughness=.202, normalStrength=.038)
    ext['materials'].extend([
        dict(id='vermilion-ripple', label='朱漆波纹硬橡胶', kind='ebonite',
             baseColor='#271e22', secondaryColor='#a74834', roughness=.294, metalness=.017,
             normalStrength=.097, textureScale=1),
        dict(id='smoked-walnut', label='烟熏胡桃木', kind='wood',
             baseColor='#5c392a', secondaryColor='#d19056', roughness=.37, metalness=.014,
             normalStrength=.145, textureScale=1)])
