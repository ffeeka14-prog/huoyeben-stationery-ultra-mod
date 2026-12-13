"""Small-scale turning operations for the existing three kits, in mm."""
import numpy as np
from feed_geometry import smooth
from turning import trace, turn, profile_edit, score

PRINT = {'folio': (49, 79.35), 'click': (47, 79), 'calligraphy': (46.5, 96.),
         'fineliner': (47, 80), 'signpen': (49, 80), 'highlighter': (44, 74)}

BANDS = ('ClassicCapRing lower', 'ClassicCapRing fine', 'ClassicCapRing wide',
         'ClassicCapRing crown', 'ClassicNibCollar', 'ClassicPistonRing', 'FacetNibCollar',
         'TwinBand0', 'TwinBand1', 'Collar', 'ClassicSectionTrim', 'Locking ferrule',
         'Fineliner ring', 'Signpen ring')


def bezel(profile, name, sides):
    left, right = profile[:, 0].min(), profile[:, 0].max()
    w = right-left
    bevel = min(w*.27, .165)
    high = profile[:, 1].max()
    low = min(profile[0, 1], high-.135)
    back = min(profile[np.argmax(profile[:, 0]), 1], high-.122)
    tilt = {'ClassicPistonRing':-.019, 'ClassicSectionTrim':.096, 'Locking ferrule':.043}.get(name, 0)
    # A shallow barrelled cut on the matt central land, flanked by polished
    # beads on the wider cap bands. Narrow trim has a single convex crest.
    def level(x):
        return high+min(0, -tilt)+tilt*x/w+.011*np.sin(np.pi*x/w)
    arc = [(0, low), (.14*bevel, level(0)-.083), (.47*bevel, level(0)-.024),
           (.76*bevel, level(0)-.004), (bevel, level(bevel))]
    if w >= 1.30:
        for t, d in ((.043, .001), (.117, .014), (.156, .044), (.188, .047), (.234, .023), (.28, .018)):
            x = bevel+t
            arc.append((x, level(x)-d))
        arc.append((w*.5, level(w*.5)-.011))
        for x, r in arc[5:11][::-1]:
            arc.append((w-x, level(w-x)-(level(x)-r)))
    else:
        arc.append((w*.5, level(w*.5)+.004))
    arc += [(w-bevel, level(w-bevel)), (w-.76*bevel, level(w)-.004),
            (w-.47*bevel, level(w)-.024), (w-.14*bevel, level(w)-.083),
            (w, back), (w, min(low, back)-.094), (0, min(low, back)-.094)]
    profile = np.array(arc)+[left, 0]
    # Match the chord error to the largest view of each ring. The back
    # edge meets the barrel, so do not subdivide a buried back face.
    if w >= 1.30:
        profile = np.delete(profile, [3, 5, 9, 13, 17, 19], axis=0)
    else:
        profile = np.delete(profile, [3, 7], axis=0)
    limit = 48 if name in ('Fineliner ring', 'Signpen ring', 'Locking ferrule') else 64
    return turn(profile, min(limit, sides), True)


def shaped_bead(name):
    rad = {'Ball':.33, 'Bullet':.26, 'Cone':.32, 'Needle':.175}[name.split()[0]]
    # The visible hemisphere meets the burnished crimp before the buried rear
    # of the ball. Retain the original axial travel and maximum diameter.
    x = np.array([0, .009, .028, .058, .097, .145, .192, .23, .265, .31, .362, .407, .45])
    r = rad*np.sqrt(np.maximum(0, 1-((x-.23)/.241)**2))
    r[0] = .035
    return turn(np.stack([x, r], axis=1), 24)


def sleeve(name, a):
    if name != 'Lead nose':
        front = a[0, 0]
        size = {'Ball nose':.355, 'Bullet nose':.297, 'Cone nose':.361, 'Needle nose':.205}[name]
        lip = [[0, 0], [.014, .016], [.040, .028], [.075, .032]]
        profile = [(front+x, size+y) for x, y in lip]
        if name == 'Needle nose':
            profile += [(.365, .257), (.45, .300)]
        else:
            profile += [(a[2, 0], a[2, 1])]
        a = np.vstack([profile, a[3:]])
    else:
        a = np.vstack([[(.66, .286), (.673, .319), (.716, .361), (.757, .370)], a[2:]])
    # An optical break separates the turned cone from its locking shoulder.
    a = score(a, 11.31, .145, .056)
    if name in ('Needle nose', 'Lead nose'):
        a = score(a, 5.86 if name.startswith('Needle') else 5.22, .09, .029)
    return a


def flutes(x, theta, radius):
    envelope = smooth(108.35, 108.79, x)*(1-smooth(116.68, 117.2, x))
    return radius-.088*envelope*(.5+.5*np.cos(18*theta))**2


def reed(x, theta, radius):
    # Polished internodes carry a slight off-round grain under the finish.
    k = smooth(47.2, 55, x)*(1-smooth(136, 141, x))
    grain = .024*np.sin(theta*3+.053*x)+.016*np.sin(7*theta-.074*x)+.009*np.cos(13*theta+.076*x)
    return radius+k*grain


def bristle(x, theta, radius):
    return radius*(1+smooth(0, 1.6, x)*(1-smooth(7.5, 9.2, x))*(
        .011*np.sin(11*theta+.08*x)+.008*np.sin(17*theta-.14*x)))


def porcelain(x, theta, radius):
    return radius+.004*np.cos(10*theta+.06*x)*smooth(0, .18, x)*(1-smooth(.61, .85, x))


def finish_turns(model, node, k, kit):
    name = node['name']
    if name.endswith('tip bead'):
        return shaped_bead(name)
    a, closed, sides = trace(model, k)
    if name in BANDS:
        return bezel(a, name, sides)
    warp = None
    printed = None
    if node['extras']['module'] == 'body':
        printed = PRINT[node['extras'].get('tool', kit)]
    # Strips at the ends of the stock are not painted. Keep the two original
    # mount positions through all alterations to the generatrix.
    if name == 'ClassicBarrel':
        a = profile_edit(a, [(110.5, .038), (114.45, .012), (114.81, .004),
                             (114.94, -.075), (115.50, -.075), (115.64, -.012),
                             (115.73, 0), (116.07, .008)])
        a = score(a, 115.89, .106, .064)
        a = profile_edit(a, [(124.06, .048), (125.1, .073), (125.69, .044)])
    elif name == 'StreamBarrel':
        a = profile_edit(a, [(57.4, .005), (60.7, .016), (63.8, .009)])
        a = score(a, 122.21, .19, .069)
    elif name == 'Rounded shell':
        a = profile_edit(a, [(61, .003), (78.6, .042), (96.2, .024)])
        a = score(a, 122.2, .178, .052)
    elif name in ('ClassicCap', 'StreamCap', 'Cap'):
        # Rolled mouth with a narrow interior return; the outside remains
        # clean where the factory cap bands and print projector land.
        raised = {'ClassicCap':.043, 'StreamCap':.018, 'Cap':.041}[name]
        a = profile_edit(a, [(99.813, raised*.49), (99.84, raised), (99.88, raised*.59)])
        if name != 'ClassicCap':
            a = score(a, 101.18 if name == 'Cap' else 101.92, .147, .063)
        if name == 'Cap':
            a = profile_edit(a, [(107, .019), (121.25, .038), (132, .028), (147, .005)])
            a = score(a, 160.15, .12, .051)
        elif name == 'StreamCap':
            a = profile_edit(a, [(114, .016), (120, .021), (125.6, .002)])
            a = score(a, 158.85, .117, .044)
        else:
            a = profile_edit(a, [(112, .017), (118.2, .025), (127.9, .004)])
    elif name == 'ClassicSection':
        sides = 72
        a = profile_edit(a, [(17.73, -.008), (18.86, -.031), (20.2, -.041),
                             (21.35, -.039), (23.33, -.016)])
        a = score(a, 43.26, .154, .067)
    elif name in ('ClassicCrown', 'StreamCrown', 'Crown'):
        station = {'ClassicCrown':162.10, 'StreamCrown':163.25, 'Crown':162.90}[name]
        a = score(a, station, .113, .045)
    elif name == 'CrownInlay':
        # Leave the centre flat for the user's art. Roll the edge around it.
        a = np.array([(163.52, 2.16), (163.62, 2.15), (163.69, 2.106),
                      (163.742, 2.042), (163.76, 1.978), (163.76, 1.915),
                      (163.736, 1.885), (163.728, 1.822), (163.736, 1.75)])
    elif name == 'Cartridge':
        a = profile_edit(a, [(52.97, -.006), (53.15, -.033), (53.41, -.033), (53.56, 0)])
        a = np.vstack([a, [86.086, 3.018]])
    elif name == 'ConverterCollar':
        a = score(a, 86.99, .196, .072)
        a = score(a, 90.94, .196, .072)
    elif name == 'ConverterSpindle':
        a[0] = [91.91, 1.62]
        a = profile_edit(a, [(108.79, 0), (116.68, 0)])
        warp, sides = flutes, 72
        a = score(a, 106.56, .28, .095)
    elif name == 'Spigot':
        a = score(a, 48.57, .18, .089)
    elif name.endswith(' nose'):
        a = sleeve(name, a)
    elif name == 'Graphite lead':
        a = np.array([(0, .180), (.012, .194), (.047, .223), (.072, .230), (.92, .230)])
    elif name == 'Grip shell':
        a = profile_edit(a, [(21.72, -.024), (23.8, -.067), (25.17, -.035)])
        a = score(a, 44.1, .25, .093)
    elif name == 'Ribbed grip':
        # Soften the broad rubber flats between successive moulded ribs.
        i = np.arange(6, len(a)-3, 6)
        a[i, 1] -= .024
        a[i+1, 1] += .017
        a[i+4, 1] += .017
    elif name == 'Tail seat':
        a = score(a, 126.66, .172, .073)
        a = np.vstack([a, [128.72, 3.302], [128.684, 3.232], [128.598, 3.187]])
    elif name in ('Rounded plunger', 'Flat plunger'):
        a = profile_edit(a, [(128.77, -.037), (129.06, -.037), (129.32, 0)])
        a = score(a, 129.62, .173, .072)
        if name == 'Flat plunger':
            a = np.vstack([a, [135.55, 2.38], [135.517, 2.32], [135.484, 2.24]])
    elif name == 'Cam':
        a = profile_edit(a, [(120.10, 0), (122.89, 0)])
        def ratchet(x, t, r):
            amount = smooth(119.8, 120.10, x)*(1-smooth(122.89, 123.2, x))
            return r-amount*.23*(.5+.5*np.cos(6*t))**1.5
        warp, sides = ratchet, 48
    elif name == 'Refill sheath':
        a = profile_edit(a, [(23.7, .002), (23.96, .047), (24.36, .047), (24.63, 0)])
    elif name == 'Ink tube':
        a = profile_edit(a, [(97.62, 0), (98.18, -.026), (98.4, -.069)])
    elif name == 'Follower plug':
        a = profile_edit(a, [(99.1, -.014), (100.3, -.012), (102.5, -.008)])
    elif name == 'Reservoir plug':
        a = score(a, 110.21, .31, .122)
        a = score(a, 111.54, .31, .122)
    elif name == 'Spring retaining shoulder':
        a = score(a, 16.91, .104, .054)
    elif name in ('Fineliner cap', 'Signpen cap'):
        a = score(a, a[0, 0]+1.14, .171, .082)
        a = score(a, a[0, 0]+1.63, .128, .039)
    elif name in ('Fineliner body', 'Signpen body'):
        a = score(a, a[-1, 0]-1.46, .218, .074)
        a = profile_edit(a, [(51.1, .014), (58.2, .025), (71.95, .001)])
    elif name == 'Signpen grip':
        a = score(a, 44.19, .188, .069)
    elif name == 'Fineliner needle sleeve':
        a = profile_edit(a, [(.866, .024), (.927, .009)])
        a = score(a, 7.01, .105, .035)
    elif name == 'Fineliner nib tip':
        a = np.array([(0, .060), (.016, .109), (.051, .154), (.11, .185), (.194, .205),
                      (.34, .21), (.85, .21), (1.15, .21)])
        warp = porcelain
    elif name == 'Signpen brush tip':
        a = profile_edit(a, [(.069, -.009), (.143, .007)])
        warp, sides = bristle, 64
    elif name == 'Signpen tip collar':
        a = score(a, 10.77, .135, .066)
    elif name.startswith('Brush ferrule'):
        # Rounded horn lip at the inserted root and a small recessed face.
        r = a[0, 1]
        a = np.vstack([[(25.78, 1.24), (25.78, 1.48), (25.71, 1.74), (25.64, 2.26),
                        (25.61, 2.63), (25.59, r-.21), (25.596, r-.07)], a])
        a = score(a, 27.72, .175, .073)
        a = score(a, 28.19, .105, .028)
    elif name.startswith('Brush shaft'):
        if name == 'Brush shaft bamboo':
            warp = reed
            # One tight and one soft shoulder at each node, leaving the
            # irregular natural internodes visible all the way around.
            for x in (68, 100, 130):
                a = profile_edit(a, [(x-.23, -.024), (x, -.043), (x+.18, .018)])
        else:
            a = score(a, 48.16, .23, .066)
            a = profile_edit(a, [(55.7, .009), (60.1, .024), (70.31, .006)])
    elif name.startswith('Brush tail cap'):
        a = score(a, a[0, 0]+1.09, .15, .052)
    elif name == 'Brush collar ring':
        a = profile_edit(a, [(43.86, .026), (44.24, .047), (44.62, .017)])
        a = profile_edit(a, [(45.18, -.048), (45.32, -.071), (45.42, -.055)])
    else:
        raise ValueError(name)
    # Avoid paying the cost of the macro nib view on the small internal
    # parts. Retain multiples of four for the vertical and lateral extrema.
    if warp is None:
        radius = a[:, 1].max()
        limit = (28 if radius < 2 else 36 if radius < 3.5 else 48 if radius < 4.9 else 64)
        if kit == 'atelier':
            limit = min(limit, 40)
        elif kit == 'click':
            limit = min(limit, 48)
        elif name.startswith(('ClassicSection','StreamCap','ClassicCap')) or name == 'Cap':
            limit = 72
        sides = min(sides, limit)
    return turn(a, sides, closed, printed, warp, inner_at=np.argmax(a[:, 0]) if closed and printed else None)
