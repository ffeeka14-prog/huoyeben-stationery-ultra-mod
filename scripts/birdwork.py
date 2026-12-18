"""Sculpted clip masters for the Folio pen system. Dimensions in mm.

A spring, setting, quills and face are all solid. Dark lines between chased
surfaces are undercuts in the model; the active pen supplies the metal.
Coordinates: +X to the end cap, +Y out from the clip, +Z across the spring.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from fabrication import join, loft, frames
from turning import turn
from feed_geometry import smooth


def sample(control,sub):
    a=np.array(control,'f8')
    t=a[:,0]
    assert np.all(np.diff(t)>0)
    x=np.concatenate([np.linspace(u,v,sub,endpoint=False) for u,v in zip(t,t[1:])]+[t[-1:]])
    return x,*PchipInterpolator(t,a[:,1:])(x).T


def centre(x):
    # The leaf takes a shallow set along its length. A second, tighter
    # return at the crown catches the edge of the cap.
    return 8.14+.47*np.sin(.076*(x-117))-.33*smooth(151,158,x)-1.37*smooth(157,160,x)


def deck(x,z):
    return centre(x)-.044*z*z


def press(rows,sub=3,sides=16,section='oval',*,mini=False):
    # x, lateral centre, half width, top and bottom relative to the deck.
    if mini:
        sub=max(1,(sub+1)//2)
        sides=max(10,sides*2//3)
    x,z,w,top,low=sample(rows,sub)
    assert (w>0).all() and (top-low>.0009).all()
    t=np.arange(sides)*np.pi*2/sides
    a,b=np.sin(t),np.cos(t)
    if section=='leaf':
        # Raised rachis, convex vane, turned-down edge and flat return.
        a,b=np.array([(0,1),(.116,.63),(.44,.46),(.78,.24),(.944,.02),(1,-.34),
                      (.89,-.82),(.44,-.96),(0,-1),(-.44,-.96),(-.89,-.82),(-1,-.34),
                      (-.944,.02),(-.78,.24),(-.44,.46),(-.116,.63)]).T
    if section=='strap':
        a,b=np.array([(0,1),(.46,.928),(.686,.79),(.755,.6),(.833,.85),(.916,.79),
                      (.976,.52),(1,.12),(.99,-.4),(.929,-.86),(.763,-.99),(.38,-.918),(0,-.895)]).T
        a,b=np.r_[a,-a[-2:0:-1]],np.r_[b,b[-2:0:-1]]
    if section=='blade':
        a,b=np.array([(0,1),(.24,.813),(.79,.215),(.95,-.115),(1,-.5),
                      (.88,-.865),(.35,-.96),(0,-1)]).T
        a,b=np.r_[a,-a[-2:0:-1]],np.r_[b,b[-2:0:-1]]
    zz=z[:,None]+w[:,None]*a
    yy=deck(x[:,None],zz)+(.5*(top+low))[:,None]+(.5*(top-low))[:,None]*b
    return loft(np.stack([np.broadcast_to(x[:,None],zz.shape),yy,zz],axis=2))


def foot(x,low=-1.67,width=.98):
    return press([(x-1.65,0,.16,-.21,-.36),(x-1.38,0,.5,-.19,-.72),
        (x-.96,0,width*.87,-.22,low+.34),(x-.44,0,width,-.27,low+.05),
        (x,0,width,-.31,low),(x+.57,0,.89*width,-.31,low+.12),
        (x+1.24,0,width*.74,-.26,-.74),(x+1.8,0,.19,-.24,-.4)],sub=3,sides=14)


def spring(start=119,footprint=121.5):
    return [press([(start,0,.186,-.18,-.39),(start+.3,0,.794,-.12,-.447),
        (start+1.2,0,1.243,-.064,-.553),(footprint+1.6,0,1.34,-.072,-.586),
        (128.5,0,1.39,-.082,-.527),(134.4,0,1.47,-.07,-.537),
        (142.5,0,1.57,-.049,-.503),(150.7,0,1.72,-.033,-.586),
        (154,0,1.754,-.019,-.6),(155.9,0,1.82,-.013,-.618),
        (157.7,0,1.89,-.013,-.769),(158.46,0,1.797,-.024,-.992),
        (159.09,0,1.65,-.074,-1.232),(159.55,0,1.477,-.152,-1.31),
        (159.84,0,1.365,-.764,-1.38),(159.92,0,1.268,-1.042,-1.303)],
        section='strap'),foot(footprint)]


def quill(x0,x1,z0,z1,bow,w,high,tip=None,heel=-.22,sub=2,blade=False,mini=False):
    # Scissors-cut vanes, with their spine ground into each raised vane
    # instead of many tiny disconnected scratch lines.
    if tip is None:
        tip=.038
    rows=[]
    for t,r,k in ((0,.057,.4),(.058,.386,.7),(.22,.804,.96),(.48,1,1),(.71,.812,.85),(.887,.485,.54),(.967,.232,.35),(1,.036,.15)):
        x=x0+(x1-x0)*t
        z=z0+(z1-z0)*t+4*t*(1-t)*bow
        thick=.03+(.28+.28*w)*r
        roof=tip+(high-tip)*k
        rows.append([x,z,r*w,roof,min(roof-.019,max(heel,roof-thick))])
    return press(rows,sub,section='blade' if blade else 'leaf',mini=mini)


def cabochon(x,z,height,size,oblong=1.,hole=False,mini=False):
    # Polished raised setting and a reverse cut on its inside edge.
    if hole:
        outline=[(-.83,.89),(-.42,1),(.0,.92),(.082,.708),(-.12,.555),(-.46,.42),(-.55,.22)]
    else:
        outline=[(-.85,.86),(-.28,.97),(-.057,1),(.06,.936),(.085,.837),(.00,.782),
                 (-.24,.712),(-.24,.59),(-.056,.552),(.037,.447),(.27,.396),(.31,.239),(.323,.12)]
    obj=turn(outline,20 if mini else 32)
    for name in ('POSITION','NORMAL','TANGENT'):
        a=obj[name][:,:3]
        a[:]=np.column_stack([-a[:,1],a[:,0],a[:,2]])
    a=obj['POSITION']
    a[:,0]*=oblong
    a[:]=a*size+np.array([x,deck(x,z)+height,z])*.001
    n=obj['NORMAL']
    n[:,0]/=oblong
    t=obj['TANGENT']
    t[:,0]*=oblong
    obj['NORMAL'],obj['TANGENT']=frames(a,None,n,t[:,:3],t[:,3])
    return obj


def neck(x,z):
    # Smooth envelope for the overlapping cape, followed by a long taper.
    cap=1.37-.998*smooth(123.55,134,x)+.04*np.sin(1.25*x)
    return cap-(.118-.103*smooth(124,134,x))*z*z


def vane(x0,length,start,stop,curl,w,offset,mini=False):
    t=np.array([0,.047,.113,.211,.302,.418,.54,.66,.77,.853,.916,.965,1])[:,None]
    if mini:
        t=t[::2]
    x=x0+t*length
    z=start+(stop-start)*t+4*t*(1-t)*curl
    width=w*(.024+.974*np.sin(np.pi*t)**.71*(.73+.49*t))
    roof=.15*smooth(.0,.39,t)+.094*t+offset
    a,b=np.array([(0,1),(.19,.77),(.484,.62),(.834,.429),(.982,.052),(1,-.293),(.74,-.89),(0,-1)]).T
    a,b=np.r_[a,-a[-2:0:-1]],np.r_[b,b[-2:0:-1]]
    zz=z+width*a
    yy=deck(x,zz)+neck(x,zz)+roof+(.157+.291*width)*(b-1)
    return loft(np.stack([np.broadcast_to(x,zz.shape),yy,zz],axis=2))


def tools(mini):
    from functools import partial
    return [partial(fn,mini=mini) for fn in (press,quill,vane,cabochon)]


def eagle(mini=False):
    press,quill,vane,cabochon=tools(mini)
    o=[] if mini else spring(119.23,121.8)
    # Return at the hinge. Long primary flights are shallow at the heel,
    # arranged over a sprung channel with its polished edge still visible.
    for side in (-1,1):
        for i,(z,tail,width,bow) in enumerate(((1.83,154.4,.56,.19),(.998,156.58,.61,.147),(.26,158.68,.515,.1))):
            o.append(quill(125.1+.62*i,tail,side*(z*.76),side*(z*.651),side*bow,width,.35+.08*i,.014,sub=3))
        for j in range(5):
            start=124.7+j*2.882
            o.append(quill(start,start+10.32+j*.83,side*.104,side*(2.291-.096*j),side*.38,
                           .558-.026*j,.751-.051*j,.023,sub=2))
    o.append(quill(125.43,155.42,0,0,0,.482,.688,.233,sub=4,blade=True))
    for j in range(0 if mini else 3):
        # Three nested cuffs turn under the cap-band seat.
        x=155.19+j*.64
        o.append(press([(x,0,1.616,.027,-.142),(x+.114,0,1.707,.144,-.173),
                        (x+.247,0,1.718,.161,-.192),(x+.407,0,1.674,.013,-.177)],sub=2,sides=20))
    # Overlap trailing feather tips over the following tier. Each blade
    # rides a common double-curved envelope, including its narrow edges.
    for j in range(2 if mini else 3):
        for i in range(5+j%2):
            f=i/(4+j%2)
            start=122.24+2.11*j+1.14*np.sin(3.11*f)-.3*f
            span=5.2+.57*j+.69*np.sin(4.71*f+.98*j)
            root=-1.76+f*3.516
            tip=-2.478+f*4.925+.166*np.sin(i+j)
            o.append(vane(start,span,root,tip,(f-.53)*.67,.617-.128*(j%2),
                       .092-.165*j+.062*np.cos(5*f+j)))
    # Skull in profile. The crown of the head flows into the flights.
    o.append(press([(119.48,-.276,.231,.466,-.162),(119.86,-.257,1.121,.841,-.226),
        (120.41,-.225,1.724,1.244,-.273),(120.86,-.218,2.021,1.452,-.265),
        (121.62,-.133,2.381,1.579,-.294),(122.58,-.064,2.569,1.602,-.322),
        (123.27,-.094,2.607,1.543,-.314),(124.27,-.143,2.576,1.417,-.281),
        (125.28,-.141,2.402,1.232,-.263),(126.27,-.116,2.271,1.02,-.265),
        (127.36,-.079,1.922,.832,-.234),(128.158,0,1.32,.633,-.206),
        (129.144,0,.206,.325,-.178)],sub=5,sides=54))
    # A short hooked beak. The upper blade turns over the lower one and
    # curls back towards the breast. No separate flat decal for the mouth.
    beak=tools(False)[0]([(116.044,2.032,.052,.316,.201),(116.064,1.744,.272,.407,.096),
        (116.098,1.378,.539,.461,.009),(116.184,.943,.815,.59,-.053),
        (116.26,.686,.96,.677,-.101),(116.391,.459,1.096,.781,-.144),
        (116.547,.207,1.19,.889,-.185),(116.906,-.087,1.169,1.021,-.209),
        (117.315,-.253,1.128,1.159,-.248),(117.926,-.392,1.096,1.244,-.278),
        (118.566,-.445,1.022,1.299,-.293),(119.054,-.417,.973,1.357,-.292),
        (119.62,-.348,.811,1.381,-.281),(120.149,-.388,.923,1.429,-.245),
        (120.48,-.436,.867,1.439,-.244),(120.944,-.543,.355,1.338,.29)],sub=4,sides=44)
    # Curl the hook on the die as a single forging. Inverse-transpose
    # normals keep the reflected edge continuous around the tip.
    pp,n,t=beak['POSITION'],beak['NORMAL'],beak['TANGENT']
    curl=np.maximum(pp[:,2]*1000-1.035,0)
    pp[:,0]+=.000571*curl**2
    n[:,2]-=1.142*curl*n[:,0]
    t[:,0]+=1.142*curl*t[:,2]
    beak['NORMAL'],beak['TANGENT']=frames(pp,None,n,t[:,:3],t[:,3])
    o.append(beak)
    o.append(press([(117.035,1.084,.08,.587,.309),(117.313,1.072,.213,.819,.098),
        (117.682,1.068,.318,.931,-.084),(118.113,1.096,.419,1.087,-.159),
        (118.839,1.083,.541,1.136,-.178),(119.463,1.095,.673,1.193,-.206),
        (120.41,1.037,.798,1.238,-.193),(121.05,.862,.537,1.135,-.141),
        (121.628,.749,.21,.921,-.027)],sub=4,sides=28))
    o.append(cabochon(118.463,-.322,1.316,.203,1.57,True))
    # Cere and brow folded over a recessed eye.
    o.append(press([(119.16,-.592,.032,1.293,1.039),(119.731,-.524,.16,1.419,1.011),
        (120.251,-.485,.293,1.59,.881),(120.883,-.547,.298,1.767,1.09),
        (121.811,-.811,.339,1.873,1.09),(122.922,-1.362,.353,1.727,.777),
        (123.745,-1.659,.281,1.434,.497),(124.64,-1.935,.167,1.152,.286),
        (125.52,-2.187,.026,.75,.404)],sub=4,section='blade'))
    o.append(cabochon(121.927,-.259,1.66,.636,1.145))
    o.append(press([(119.853,.506,.021,1.367,.969),(120.468,.468,.124,1.549,.972),
        (121.81,.466,.188,1.73,.963),(122.567,.294,.195,1.718,1.01),
        (123.041,-.104,.245,1.654,.93),(124.873,-.858,.052,1.429,.687)],
        sub=5,section='blade'))
    # Changing feather direction below the cheek and at the supercilium.
    for j in range(3):
        o.append(vane(120.33+.71*j,4.88+.234*j,.713+.138*j,2.296+.124*j,
                       -.36-.094*j,.398,.172-.035*j))
    for j in range(2):
        o.append(vane(122.243+.79*j,4.431+.488*j,-1.183-.25*j,-2.367-.18*j,
                       -.32,.263,.219-.065*j))
    return join(*o)


def hinge(start=152.36):
    """Barrel return, two burnished beads and an inset waist."""
    return [press([(start,0,.81,-.03,-.45),(start+.26,0,1.096,.13,-.416),
                   (start+.71,0,1.512,.067,-.57),(155.26,0,1.714,.06,-.59),
                   (156.63,0,1.87,.081,-.69),(157.63,0,1.913,.119,-.773),
                   (158.11,0,1.868,.097,-.88),(158.64,0,1.878,.033,-1.087),
                   (159.053,0,1.731,-.083,-1.299),(159.61,0,1.468,-.321,-1.371),
                   (159.846,0,1.325,-.741,-1.303),(159.925,0,1.241,-.998,-1.225)],
                  sub=3,section='strap')]+[
             press([(x,0,w*.971,.04,-.223),(x+.092,0,w*.987,.193,-.229),
                    (x+.21,0,w,.223,-.227),(x+.381,0,w*.984,.041,-.21)],sub=2,sides=22)
             for x,w in [(155.05,1.756),(156.111,1.833)]]


def heron():
    # A long bill and an S-shaped neck cut free of the cap. The spring is
    # the bird itself. Only the bill pad and the return touch the barrel.
    o=[foot(124.54,-1.814,.858)]
    o.append(press([(114.913,.594,.044,.262,.127),(115.161,.536,.102,.352,.047),
        (116.991,.165,.234,.568,-.096),(119.9,-.294,.386,.85,-.23),
        (121.518,-.51,.488,.958,-.282),(122.787,-.617,.521,1.106,-.281),
        (123.646,-.659,.271,.846,-.256)],sub=4,section='blade'))
    o.append(press([(115.35,.621,.041,.184,.081),(116.97,.501,.097,.343,.027),
        (119.8,.291,.207,.636,-.189),(121.539,.188,.238,.819,-.226),
        (122.863,.227,.443,1.017,-.219),(123.942,.029,.23,1.079,-.194)],sub=4))
    o.append(press([(121.87,-.153,.227,.865,-.041),(122.622,-.22,1.043,1.08,-.245),
        (123.381,-.227,1.397,1.29,-.375),(124.297,-.309,1.522,1.356,-.507),
        (125.225,-.248,1.417,1.302,-.447),(126.299,.075,1.172,1.097,-.439),
        (127.431,.713,.983,.812,-.514),(128.917,1.647,.924,.619,-.512),
        (130.219,1.906,.873,.501,-.51),(131.371,1.723,1.038,.479,-.526),
        (132.583,1.099,1.23,.517,-.557),(134.4,-.306,1.329,.676,-.573),
        (135.765,-1.039,1.136,.797,-.524),(137.168,-1.362,1.061,.901,-.552),
        (138.916,-1.149,1.438,.995,-.488),(140.516,-.691,1.756,.838,-.554),
        (142.313,-.338,1.211,.548,-.239),(144.186,-.179,.493,.179,-.174)],sub=4,sides=26))
    # A tiny bead in a bezel and a forked streaming aigrette.
    o.append(cabochon(123.703,-.524,1.305,.397,1.17))
    o.append(press([(122.36,-.74,.036,1.047,.465),(123.73,-1.155,.144,1.314,.372),
        (125.1,-1.356,.251,1.145,.14),(126.83,-1.818,.25,.787,.31),
        (128.246,-1.92,.226,.561,.004),(130.168,-1.583,.154,.368,.018),
        (131.861,-.986,.039,.268,.104)],sub=4,section='leaf'))
    o.append(press([(124.577,-1.234,.042,.899,.415),(125.314,-1.538,.21,.853,.143),
        (126.7,-2.231,.167,.502,.132),(128.601,-2.858,.112,.248,-.068),
        (129.59,-2.892,.026,.098,-.024)],sub=3,section='blade'))
    # A thread of polished metal follows the throat continuously.
    o.append(press([(124.713,.451,.026,1.123,.856),(125.911,.583,.126,1.182,.62),
         (127.411,1.141,.148,.835,.28),(129.301,2.076,.231,.508,-.011),
         (130.367,2.314,.226,.541,-.017),(131.62,2.026,.198,.545,-.091),
         (132.826,1.297,.164,.639,-.01),(134.461,.013,.132,.748,.071),
         (135.935,-.673,.029,.79,.334)],sub=4,section='blade'))
    o.append(press([(137.154,-.858,.195,.159,-.13),(138.141,-.09,1.513,.527,-.314),
        (139.203,.176,2.083,.813,-.51),(140.812,.145,2.443,.931,-.54),
        (143.081,.028,2.541,1.006,-.567),(146.454,-.063,2.24,.797,-.454),
        (150.307,-.164,1.428,.334,-.37),(152.741,0,1.126,.098,-.415),
        (154.515,0,.715,.063,-.423)],sub=4,sides=32))
    for i in range(6):
        f=i/5
        o.append(quill(139.293+.618*i,150.83+.808*i,-1.438+f*2.331,-2.063+f*3.58,
                -.694+1.34*f,.509,1.14-.318*abs(2*f-1),.239,sub=3))
    for j in range(5):
        o.append(quill(138.88+.62*j,143.258+.872*j,-1.191+.381*j,-1.514+.638*j,
                 .17,.496,1.273-.099*abs(2-j),.717,sub=2))
    return join(*o,*hinge())


def swallow():
    # The long primary feathers and fork of the tail surround actual
    # open space. Keep a full depth spring beneath the breast.
    o=[foot(121.66,-1.704,.962)]
    o.append(press([(116.802,-.121,.044,.26,.165),(118.347,-.12,.379,.639,-.033),
        (119.411,0,.681,.96,-.271),(120.356,0,.408,.799,-.258)],section='blade',sub=5))
    o.append(press([(118.939,0,.192,.444,-.188),(119.58,0,.933,1.029,-.347),
        (120.711,0,1.456,1.501,-.484),(121.695,0,1.486,1.469,-.521),
        (123.228,0,1.244,1.258,-.462),(124.914,0,1.574,1.248,-.489),
        (127.413,0,1.723,1.219,-.513),(131.791,0,1.451,1.029,-.48),
        (135.16,0,.981,.61,-.407),(139.224,0,.783,.346,-.383),
        (142.802,0,.494,.238,-.324),(144.827,0,.153,.147,-.109)],sub=4,sides=30))
    for side in [-1,1]:
        o.append(cabochon(120.769,side*.867,1.273,.261,1.206))
        wing=[(122.191,.78,.124,.749,.307),(122.89,1.558,.578,.891,-.041),
             (124.47,2.443,1.061,1.044,-.193),(126.729,2.888,1.436,1.109,-.148),
             (129.983,3.51,1.338,.879,-.078),(133.185,3.999,1.108,.692,-.069),
             (136.763,4.318,.733,.491,-.127),(141.745,4.305,.146,.184,-.132),
             (142.649,4.199,.029,.045,-.11)]
        o.append(press([(x,side*z,w,h,b) for x,z,w,h,b in wing],sub=4,sides=22))
        for j in range(6):
            u=j/5
            o.append(quill(123.705+2.17*u,143.749-9.556*u,side*(2.446-.67*u),side*(4.469-2.347*u),
                            side*(1.208-1.683*u),.447-.107*u,1.074-.048*u,.161,sub=3))
        for i in range(4):
            o.append(quill(122.216+.419*i,126.691+.958*i,side*(1.008+.2*i),side*(1.4+.863*i),
                           side*.458,.414,1.321,.739,sub=2))
        # A thin, strongly arched tail with a chamfer on its outer edge.
        o.append(press([(x,side*z,w,t,b) for x,z,w,t,b in [
            (134.981,.263,.115,.323,-.248),(137.115,.513,.432,.375,-.329),
            (139.901,.67,.632,.39,-.428),(143.282,1.203,.639,.472,-.463),
            (147.673,1.588,.624,.589,-.386),(150.169,1.615,.56,.517,-.382),
            (152.807,1.124,.51,.387,-.36),(154.114,.842,.449,.238,-.236),
            (155.343,.413,.044,.08,-.096)]],sub=3,section='strap'))
    o.append(quill(122.12,139.435,0,0,0,.581,1.369,.286,sub=4))
    return join(*o,*hinge())


def peacock(mini=False):
    """Curved feather with a three-step eye and fine, split barbs."""
    press,quill,_,cabochon=tools(mini)
    o=[] if mini else [foot(122.865,-1.778,.864),*hinge()]
    # Main shaft and foot run continuously under the setting. The shaft
    # becomes narrower where the individual barbs leave the stem.
    o.append(press([(117.131,0,.089,.11,-.102),(117.581,0,.69,.233,-.258),
          (118.741,.061,1.362,.285,-.278),(120.623,.074,1.614,.317,-.346),
          (123.367,.127,1.686,.289,-.466),(125.34,.134,1.539,.233,-.465),
          (128.11,.089,1.158,.118,-.421),(131.216,-.047,.723,.115,-.409),
          (134.672,-.193,.626,.152,-.392),(140.211,-.386,.536,.239,-.387),
          (144.816,-.337,.534,.282,-.414),(149.135,-.017,.584,.251,-.448),
          (154.611,0,.86,.129,-.447)],sub=4,section='strap'))
    # The eye spot is chased in three concentric drops. Keep a crescent
    # visible in the lower lobe by offsetting the central seed towards +X.
    def drop(x,length,z,r,base,rise):
        return press([(x+t*length,z+.155*r*t,w*r,base+rise*h,base-.17-.066*w)
             for t,w,h in [(0,.024,.14),(.027,.366,.35),(.091,.669,.592),
             (.194,.893,.831),(.329,1,.997),(.443,.957,.964),(.568,.813,.796),
             (.701,.597,.644),(.841,.318,.369),(.96,.089,.155),(1,.026,.084)]],
             sub=3,sides=28)
    o.extend([drop(117.182,14.19,-.131,2.063,.185,.432),
              drop(118.241,10.317,-.033,1.551,.496,.354),
              drop(119.579,6.132,.032,1.055,.73,.345)])
    o.append(cabochon(122.291,.132,1.017,.658,1.647))
    # Fine, paired filaments curl around the eye, sweeping back to join
    # the central stem. Varying lengths preserve the split silhouette.
    for s in [-1,1]:
        for i in range(0,4,2 if mini else 1):
            x0=117.646+.689*i
            arc=1.831+i*.203
            o.append(press([(x0+t*(15.694+.284*i),s*arc*z+.113*(1-t),w*(.22+.012*i),
                        .115+.284*h-.069*i,-.19-.041*i) for t,z,w,h in
                       [(0,.11,.108,.0),(.073,.483,.368,.33),(.157,.876,.831,.703),
                        (.247,1.059,1,.845),(.394,1.078,1,.974),(.565,.863,.916,.964),
                        (.812,.342,.865,.61),(.956,.156,.491,.32),(1,.061,.14,.19)]],
                        sub=2,section='blade'))
        for i in range(0,11,2 if mini else 1):
            x=123.42+2.12*i+.373*s
            length=10.03-.35*i+.514*np.cos(2.111*i+.327*s)
            start=2.245-.116*i+.268*np.sin(i*1.37)
            across=np.interp(x,[123,133,141,149],[.132,-.09,-.361,-.07])
            head=np.interp(x+length,[131,141,149,155],[-.11,-.339,-.015,0])
            o.append(quill(x,x+length,across+s*start,head+s*.165,
                          s*(.481-.021*i),(.392 if mini else .314)-.004*i,.249+.042*np.cos(i),.086,
                          heel=-.286,sub=2,blade=True))
    o.append(press([(126.02,.062,.054,.707,.348),(128.482,.063,.137,.461,.049),
        (131.704,-.072,.211,.343,-.185),(135.61,-.214,.215,.331,-.22),
        (140.825,-.37,.193,.382,-.107),(145.118,-.307,.195,.404,-.087),
        (150.436,0,.178,.341,-.08),(154.117,0,.047,.173,-.109)],sub=4,section='blade'))
    return join(*o)
