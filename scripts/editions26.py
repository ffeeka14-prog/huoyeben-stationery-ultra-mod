"""Turn original shells and four interchangeable editions in millimetres.

X is the writing axis, +Y is the clip. All shells have two surfaces and an
axially turned lip. The nib seat, ink channel, coupling and printed through
window of the original masters are kept registered to their old datums.
"""
from copy import deepcopy
import numpy as np
from scipy.interpolate import PchipInterpolator
from fabrication import unpack, frames, join
from turning import trace, turn, score
from machining import PRINT

# variant : name, base joint, clip
EDITIONS={
    'octave':('折光 · 八棱平顶','facet','swallow'),
    'bamboo':('青篁 · 双节竹','classic','heron'),
    'column':('廊柱 · 纵棱','classic','eagle'),
    'luna':('月弧 · 长圆','stream','peacock'),
}
ANCHORS={'body':49,'cap':99.8,'crown':161.6,'grip':49}
PRINTABLE={'body':[52,98],'cap':[106,157]}
LABELS={'body':'笔杆','cap':'笔帽','grip':'握位','crown':'天冠'}


def body_catalog():
    return [dict(id=k,label=label,variant=k) for k,(label,_,_) in EDITIONS.items()]


def ease(x,a,b):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


def curve(keys,step=7.25):
    x,r=np.array(keys,dtype='f8').T
    interp=PchipInterpolator(x,r)
    # Sample long tapers by their chord error, not by longitudinal pitch.
    # Avoid redundant rings on straight lands. Preserve every tool stop.
    def sample(a,b):
        t=np.linspace(a,b,7)
        y=interp(t)
        if b-a>step or (b-a>.97 and np.max(abs(y-np.linspace(y[0],y[-1],len(y))))>.006):
            m=.5*(a+b)
            return sample(a,m)+sample(m,b)
        return [a]
    grid=sum([sample(a,b) for a,b in zip(x,x[1:])],[])+[x[-1]]
    return list(zip(grid,interp(grid)))


def alter(profile,keys,step=7.25):
    a=np.argmax(profile[:,0])
    left,right=keys[0][0],keys[-1][0]
    keep=profile[:a]
    return np.vstack([keep[keep[:,0]<left-.0001],curve(keys,step),keep[keep[:,0]>right+.0001],profile[a:]])


def stretch(work,field):
    # Transport both axes of the existing tangent frame through the forming
    # tool. This also keeps split normals on the polished lips of the window.
    q=work['POSITION']*1000
    n,t=work['NORMAL'],work['TANGENT']
    def tangent(v):
        return (field(q+v*.0001)-field(q-v*.0001))/.0002
    a=tangent(t[:,:3])
    b=tangent(np.cross(n,t[:,:3]))
    p=field(q)
    n,t=frames(p,None,np.cross(a,b),a,t[:,3])
    return dict(work,POSITION=p*.001,NORMAL=n,TANGENT=t)


def original(model,k,name):
    if name in ('Grip','Hood','Barrel'):
        def press(p):
            x,y,z=p.T
            r=np.hypot(y,z)
            if name=='Barrel':
                # Two long planed faces flank the existing sight glass. The
                # side opposite the clip has the same feel for a left hand.
                h=ease(x,49.5,55)*ease(x,116,85)
                h*=ease(r,4.94,5.36)
                s=ease(abs(z),4.72,6.03)
                return np.column_stack([x,y*(1+.023*h),z*(1-.044*h*s)])
            if name=='Grip':
                h=ease(x,16.85,22)*ease(x,42.55,29)
                # Broader thumb saddle, narrower waist near the first finger.
                return np.column_stack([x,y*(1-.037*h),z*(1+.026*h)])
            h=ease(x,10,26)*ease(x,45,34)*ease(r,2.5,3.2)
            return np.column_stack([x+.189*ease(x,48.795,49),y*(1+.049*h),z*(1+.025*h)])
        return stretch(unpack(model,k),press)
    if name=='Crown':
        # A wider undercut seats the original flat medallion both on the
        # thick facet shell and on the recessed universal cap shoulder.
        a,_,sides=trace(model,k)
        return turn([(161.462,5.218),(161.495,5.367),(161.581,5.472),
                     (161.717,5.505),(162.367,5.549),(162.571,5.601)]+a[1:].tolist(),sides)
    if name not in ('ClassicSection','ClassicBarrel','ClassicCap','StreamBarrel','StreamCap','Cap'):
        return
    a,closed,_=trace(model,k)
    warp=prints=None
    if name=='ClassicSection':
        # Retain the original bore and both threaded collars.
        a=alter(a,[(17.73,3.798),(19.4,3.757),(21,3.743),(24,3.78),(32,4.095),
                   (37,4.396),(40.7,4.731),(42.365,4.932)],1.55)
    if name=='ClassicBarrel':
        prints=PRINT['folio']
        a=alter(a,[(50.2,5.89),(51.6,5.952),(58,6.236),(69.8,6.47),(76,6.493),
                   (84.9,6.433),(93,6.28),(97.9,6.132),(105,6.006),(110.5,5.883)])
        a=score(a,51.38,.142,.038)
    if name=='StreamBarrel':
        prints=PRINT['folio']
        a=alter(a,[(50,5.60),(53.7,5.705),(62,5.783),(74,5.914),(85,6.017),
                   (92,6.032),(102,5.988),(110,5.811),(114,5.62)])
        a=score(a,51.05,.12,.042)
    if name=='ClassicCap':
        # Convex lip, then a shallow hollow between the clip feet. The
        # custom inscription tool uses this same socket and cap shoulder.
        a=alter(a,[(105.554,7.18),(107.5,7.246),(111,7.274),(118.2,7.209)])
        a=alter(a,[(128,7.15),(133,7.062),(142,6.905),(150,6.802),(154.8,6.67)])
        a=score(a,106.07,.092,.025)
        a=score(a,159.81,.124,.036)
    if name=='Cap':
        # Align the planed sides and window of the original angular barrel.
        a=alter(a,[(103,6.87),(106,6.938),(116,6.854),(121.25,6.786),
                   (132,6.705),(147,6.582),(155,6.503),(160.03,6.389)])
        a=score(a,102.31,.124,.061)
        def warp(x,t,r):
            return r-ease(r,5.98,6.53)*ease(x,103,107)*ease(x,159,151)*.209*abs(np.cos(t))**12
    if name=='StreamCap':
        a=alter(a,[(102.067,6.678),(108,6.821),(114,6.848),(120,6.837),
                   (126,6.82),(136,6.678),(146,6.427),(153,6.21)])
        a=score(a,102.42,.102,.031)
    return turn(a,76 if name!='ClassicSection' else 64,closed,prints,warp,
                np.argmax(a[:,0]) if prints else None)


def cornice(x,r,breadth,rise=.124,sides=64,warp=None):
    # Two rolled edges and a small flat, with a foot sunk into the socket.
    b=min(.072,.23*breadth)
    a=[(x,r-.08),(x+.21*b,r+.021),(x+.56*b,r+.84*rise),
       (x+b,r+rise),(x+breadth-b,r+rise),(x+breadth-.56*b,r+.84*rise),
       (x+breadth-.21*b,r+.021),(x+breadth,r-.078),
       (x+breadth-.04,r-.162),(x+.036,r-.171)]
    return turn(a,sides,True,warp=warp)


def planed(t):
    # Circular arcs relieved to eight flats with a 1/4 mm rounded arris.
    a=(t+np.pi/8)%(np.pi/4)-np.pi/8
    v=1/np.cos(a)-1
    return v-.014*np.logaddexp(0,(v-.076)/.014)


def reed(t):
    # Sixteen concave flutes, each stopped short of the end collars.
    return .25*(np.cos(t*16)-1)-.5*np.sin(t*8)**2


def cylinder(keys,sides,tail,warp=None,print_chart=None,scores=()):
    outside=np.asarray(keys)
    for x,w,h in scores:
        outside=score(outside,x,w,h)
    # Last point of the outside is not necessarily the last axial station
    # on a rounded lip. The UVs on its unseen return live in a quiet strip.
    rings=np.vstack([outside,tail])
    return turn(rings,sides,True,print_chart,warp,len(outside)-1 if print_chart else None)


def barrel(name):
    start=[(49,5.465),(49.049,5.595),(49.161,5.713),(49.33,5.781)]
    tail=[(128.35,3.82),(128.28,3.618),(127.75,3.517),(126.9,4.025),
          (123.9,4.235),(117.4,4.459),(105.3,4.687),(80.2,4.803),
          (49.14,4.678),(49.032,4.922),(49,5.086)]
    back=[(118,5.57),(124.6,5.281),(126.9,5.111),(127.6,4.943),
          (127.956,4.798),(128.18,4.635),(128.31,4.474),(128.35,4.309)]
    cuts=[]
    warp=None
    sides=72
    if name=='octave':
        main=[(50,5.885),(51.15,5.941),(52.48,5.963),(54.2,6.037),(57,6.091),
              (70,6.098),(86,6.06),(93,6.004),(97.96,5.98),(102,5.94),(109,5.814)]
        def warp(x,t,r):
            return r*(1+planed(t)*ease(x,51,54)*ease(x,102,96)*ease(r,5,5.8))
        trim=[cornice(49.93,5.887,1.084,.134),cornice(51.336,5.948,.296,.081)]
        cuts=[(52.02,.115,.032),(113.4,.106,.048)]
        sides=80
    elif name=='bamboo':
        def knee(x,r):
            return [(x+t,r+d) for t,d in [
                (-3,-.015),(-1.37,.157),(-.744,.314),(-.504,.442),(-.384,.48),
                (-.22,.449),(-.16,.411),(-.06,.343),(.041,.321),(.248,.383),
                (.431,.507),(.562,.517),(.746,.46),(.96,.349),(1.47,.154),(3.82,-.008)]]
        main=[(50.14,5.932),(52,6.039),(54.67,6.048),(56.6,5.997)]+knee(61,6.01)+[
              (68,5.839),(73,5.75),(78,5.753),(82.25,5.832)]+knee(87,6.046)+[
              (94,6.034),(99,5.994),(107,5.802),(113,5.64)]
        # Irregular cambium ridges fade out before the circular metal ties.
        def warp(x,t,r):
            knots=ease(x,50,57)*ease(x,101,92)*ease(r,4.91,5.43)
            a=knots*ease(abs(x-61),.4,2.7)*ease(abs(x-87),.4,2.7)
            return r+a*(.038*np.cos(3*t+x*.029)+.022*np.sin(5*t-x*.019)+.014*np.sin(13*t+.46))
        trim=[cornice(x-.118,r+.37,.29,.089) for x,r in [(61,6.01),(87,6.046)]]
        cuts=[(50.1,.111,.036)]
    elif name=='column':
        sides=96
        main=[(49.86,5.877),(50.4,6.139),(50.9,6.339),(51.154,6.383),(52.9,6.383),
              (53.5,6.332),(54.3,6.322),(56,6.307),(61,6.303),(73,6.269),
              (91.2,6.171),(92.8,6.166),(93.62,6.173),(94.4,6.224),(95.4,6.244),
              (96.65,6.217),(98.05,6.096),(102,5.955),(111,5.736)]
        def warp(x,t,r):
            return r+.331*reed(t)*ease(r,5,5.89)*ease(x,53.46,56.42)*ease(x,94.72,91.16)
        trim=[cornice(51.17,6.383,1.19,.146),cornice(52.7,6.372,.323,.097),
              cornice(94.86,6.246,.345,.099),cornice(95.56,6.248,.994,.132)]
        cuts=[(53.31,.11,.052),(94.47,.105,.052)]
    elif name=='luna':
        main=[(50.1,5.899),(53.2,6.233),(61.5,6.697),(70,6.842),(77.4,6.813),
              (88,6.54),(93,6.299),(99.8,6.032),(109,5.78)]
        back=[(116,5.479),(122.5,5.029),(125,4.743),(126.87,4.256),(127.72,3.787),
              (128.27,3.297),(128.59,2.841),(128.75,2.451),(128.89,1.94),(128.98,1.248),
              (129.005,.7),(129.01,.198)]
        tail=[(128.38,.196),(128.215,1.66),(127.49,2.827),(125.24,3.756),(118.1,4.327)]+tail[5:]
        trim=[cornice(49.53,5.841,.45,.139),cornice(50.414,5.963,.238,.104)]
        cuts=[(51.36,.12,.046)]
    else:
        raise KeyError(name)
    profile=start+curve(main+back[:-4])+back[-4:]
    return cylinder(profile,sides,tail,warp,PRINT['folio'],cuts),join(*trim)


def add_bodies(model,work):
    """Append to the existing v1 joint table. Do not reassign stock IDs."""
    doc=model.doc
    for variant in EDITIONS:
        for trim,part in enumerate(barrel(variant)):
            label=variant.title()+('Ferrule' if trim else 'Shell')
            ref=next(n for n in doc['nodes'] if n['name']==('ClassicPistonRing' if trim else 'Barrel'))
            n=deepcopy(ref)
            n['name']=label
            n['extras']['variant']=variant
            mesh=deepcopy(doc['meshes'][ref['mesh']])
            mesh['name']=label
            n['mesh']=len(doc['meshes'])
            doc['scenes'][doc.get('scene',0)]['nodes'].append(len(doc['nodes']))
            doc['nodes'].append(n)
            doc['meshes'].append(mesh)
            # Each original accessor provides a layout. The common packer
            # assigns separate streams to distinct payloads, even if the
            # template mesh shares its index stream with another component.
            work[label]=part


def struck_band(x,r,width):
    """Hollow-ground bezel. Rescale the punch along with the bezel."""
    from hallmark26 import inscription
    def resize(p):
        return np.column_stack([x+(p[:,0]-102.12)*(width/1.98),
                                p[:,1:]*(r+.167)/7.283])
    return stretch(inscription(True),resize)


def cap(name,blank=False):
    # All seven springs share two working lands. Under the shank leave
    # daylight. The turning stops down to a 3.2 mm radius inside the crown.
    start=[(99.8,6.275),(99.819,6.369),(99.904,6.519),(100.042,6.641),(100.24,6.753)]
    throat=[(161.57,5.734),(161.59,5.418),(161.52,5.196),(161.501,4.861),
            (161.495,3.741),(161.578,3.319),(161.844,3.262),(162.51,3.245),
            (162.61,3.194),(162.615,3.07),(162.568,2.96),(161.34,2.864),
            (160.8,3.336),(160.35,4.898),(156.4,5.057),(131,5.453),(108,5.748),
            (101.21,5.914),(100.04,5.957),(99.914,6.047),(99.823,6.178)]
    warp=None
    sides=72
    if name=='octave':
        sides=80
        outer=[(100.83,6.935),(101.3,6.942),(103.38,6.935),(105.47,6.93),
               (109,6.922),(118,6.901),(122,6.893),(129,6.811),(148,6.628),
               (153,6.518),(157,6.418),(159.2,6.277),(160,6.181),
               (160.99,6.131),(161.23,6.071),(161.51,5.858)]
        def warp(x,t,r):
            return r*(1+planed(t)*ease(x,103.8,106.82)*ease(x,159,155.34)*ease(r,5.74,6.23))
        cuts=[(103.918,.128,.064),(159.57,.114,.061)]
        trim=[cornice(101.064,6.937,.289,.123),cornice(101.716,6.941,1.548,.164),
              cornice(160.027,6.172,.949,.14)]
    elif name=='bamboo':
        outer=[(100.67,6.845),(102,6.921),(105.4,6.932),(107.4,6.984),(109.6,7.19),
               (110.27,7.381),(110.59,7.539),(110.74,7.565),(110.92,7.491),
               (111.08,7.341),(111.29,7.376),(111.48,7.516),(111.68,7.561),
               (111.91,7.502),(112.37,7.288),(113.48,7.108),(116.1,7.005),
               (122.4,6.91),(133.7,6.668),(145.8,6.511),(151,6.48),
               (154.7,6.433),(157,6.34),(159,6.16),(159.87,6.111),
               (160.7,6.104),(161.16,6.062),(161.42,5.976),(161.51,5.858)]
        def warp(x,t,r):
            return r+.041*np.sin(5*t-x*.025)*ease(x,112,116)*ease(x,156,149)*ease(r,5.79,6.14)
        trims=7.393
        trim=[cornice(101.341,6.92,.431,.102),cornice(111.034,trims,.246,.088),
              cornice(159.824,6.107,.69,.126)]
        cuts=[(102.176,.109,.039),(159.443,.11,.034)]
    elif name=='column':
        sides=96
        outer=[(100.67,6.999),(101.001,7.095),(101.44,7.104),(104.94,7.105),
               (105.43,7.095),(105.93,7.067),(106.39,7.061),(108.4,7.085),
               (116,7.103),(123,7.071),(130,6.909),(145,6.763),(151,6.637),
               (154,6.562),(155.5,6.557),(157,6.552),(159,6.449),
               (159.5,6.372),(160.39,6.29),(160.882,6.211),(161.16,6.109),(161.51,5.858)]
        def warp(x,t,r):
            # Keep a full-height strip under the spring, including its heel.
            depth=.283*ease(x,106.1,108.52)*ease(x,156.3,153.58)*ease(r,5.61,6.47)
            return r+depth*reed(t)*ease(np.sin(t),.991,.92)
        trim=[cornice(101.367,7.105,.351,.143),struck_band(102.04,7.106,2.107),
              cornice(104.528,7.105,.396,.143),cornice(156.62,6.552,.43,.118),
              cornice(159.835,6.353,.492,.167)]
        cuts=[(105.508,.142,.03),(156.159,.11,.037)]
    elif name=='luna':
        outer=[(100.71,6.911),(101.44,6.978),(102.61,7.019),(105.716,7.036),
               (111,7.095),(116,7.109),(121.45,7.067),(130,6.961),
               (139,6.863),(147,6.733),(153,6.57),(157,6.35),(159,6.229),
               (160.764,6.022),(161.265,5.983),(161.51,5.858)]
        trim=[struck_band(102.4,7.022,1.806),cornice(104.61,7.039,.216,.07),
              cornice(160.63,6.048,.365,.123)]
        cuts=[(101.815,.087,.043),(105.183,.109,.054)]
    else:
        raise KeyError(name)
    # A custom 1.98 mm band replaces the factory bezel. Leave the same
    # unmarked station on the bamboo version, which has no broad bezel.
    if blank and name!='bamboo':
        del trim[0 if name=='luna' else 1]
    part=cylinder(start+curve(outer),sides,throat,warp,None,cuts)
    return part,join(*trim)


def crown(name):
    # A blind socket covers the cap tenon. The outside return to the axis
    # is closed with a face on its own flat UV island (no pinched poles).
    stem=[(162.807,2.759),(162.785,3.098),(162.737,3.225),(162.669,3.268),
          (161.624,3.279),(161.543,3.366),(161.538,5.42),(161.567,5.683)]
    sides=80
    warp=None
    if name=='octave':
        sides=80
        def warp(x,t,r):
            return r*(1+planed(t)*ease(x,161.552,161.99)*ease(x,163.728,163.459)*ease(r,4.53,5.26))
        rows=[(161.66,5.764),(162.051,5.755),(163.204,5.71),(163.303,5.693),
              (163.486,5.557),(163.63,5.383),(163.724,4.974),(163.72,4.894),
              (163.646,4.82),(163.629,4.679),(163.738,4.351),(163.761,4.269),
              (163.777,3.966),(163.783,3.7)]
        trim=[cornice(163.608,4.763,.132,.083)]
    elif name=='bamboo':
        rows=[(161.702,5.756),(162.3,5.789),(162.581,5.824),(162.89,5.906),
              (163.255,5.895),(163.47,5.809),(163.661,5.696),(163.781,5.63),
              (163.861,5.56),(164.139,5.339),(164.32,5.011),(164.476,4.531),
              (164.499,4.312),(164.428,4.141),(164.344,4.028),(164.497,3.859),
              (164.531,3.707),(164.577,3.132),(164.6,2.321),(164.65,1.402),(164.687,.5)]
        trim=[cornice(161.994,5.792,.246,.095)]
    elif name=='column':
        sides=96
        def warp(x,t,r):
            return r+.238*reed(t)*ease(x,161.722,162.176)*ease(x,163.689,163.21)*ease(r,4.7,5.25)
        rows=[(161.72,5.767),(161.99,5.805),(162.31,5.8),(162.955,5.795),
              (163.197,5.786),(163.481,5.696),(163.73,5.47),(163.77,5.339),
              (163.776,5.024),(163.82,4.913),(163.901,4.886),(164.078,4.87),
              (164.191,4.801),(164.273,4.702),(164.313,4.565),(164.34,4.38),
              (164.41,4.223),(164.452,4.211),(164.522,4.036),(164.572,3.39),(164.595,2.59)]
        trim=[cornice(163.808,4.915,.288,.094)]
    elif name=='luna':
        q=np.linspace(.015,1.547,24)
        rows=list(zip(161.574+6.248*np.sin(q),5.683*np.cos(q)))
        trim=[cornice(162.115,5.655,.221,.086)]
    else:
        raise KeyError(name)
    from finials26 import field
    return turn(stem+rows,sides,False,warp=warp),join(*trim,field(name,rows))


def section(model,name):
    # A new silhouette over the established nib/feed seats. Each end of
    # the grip is inside the untouched part of the forming field.
    from sections import objects
    table={n['name']:k for n,_,k in objects(model)}
    joint=EDITIONS[name][1]
    blank={'classic':'ClassicSection','facet':'Grip','stream':'Hood'}[joint]
    def read(label):
        return unpack(model,table[label])
    def form(p):
        x,y,z=p.T
        r=np.hypot(y,z)
        a=np.arctan2(y,-z)
        h=ease(x,17.5 if name!='luna' else 14,23.4)*ease(x,42.22,37.94)*ease(r,2.94,3.627)
        if name=='octave':
            d=h*(planed(a)*r-.067)
        if name=='bamboo':
            d=h*(.36*np.exp(-((x-31.25)/2.14)**2)-.1+.051*np.cos(a*3+x*.296))
        if name=='column':
            d=h*(.138+.14*reed(a))
        if name=='luna':
            d=h*(.264+.086*np.cos(2*a))
        s=1+d/np.maximum(r,.01)
        return np.column_stack([x,y*s,z*s])
    trim=[]
    if joint=='classic':
        # The v2 reader exposes just shell and trim here. Keep the black
        # coupling helix in the resin shell, never recolour it as metal.
        main=read(blank)
        if name=='column':
            a,closed,_=trace(model,table[blank])
            main=turn(a,96,closed)
        formed=join(stretch(main,form),read('ClassicSectionThread'))
        trim=[read('ClassicSectionTrim'),read('ClassicNibCollar')]
    else:
        formed=stretch(read(blank),form)
        if joint=='facet':
            trim=[read('FacetNibCollar')]
    return (formed,join(*trim)) if trim else (formed,)


def furniture(model,name):
    return {'body':barrel(name),'cap':cap(name),'crown':crown(name),'grip':section(model,name)}
