"""Generate the shared ebonite collectors from final, fully posed blade triangles."""
import numpy as np
from feed_geometry import FEEDS, smooth
from fabrication import loft
from sections import Surface, surfaces, objects


def rows_for(family, vented):
    nose, first, count, _, _, fill = FEEDS[family]
    front = [nose, nose+.055, nose+.145, nose+.27, nose+.43, nose+.63, nose+.86]
    front += list(np.linspace(nose+1.08, first-.20, 8))
    if vented:
        pitch = (15.36-first)/count
        # A tiny bevel on each edge. Collectors remain joined by a solid web.
        profile = [(0, 0), (.072, .937), (.17, 1), (fill-.022, .96), (fill+.058, 0)]
    else:
        count = 7
        pitch = (15.36-first)/count
        profile = [(0, 0), (.112, 1), (.245, 1), (.36, 0), (.69, 0)]
    rows = [(x, 0) for x in front]
    rows += [(first+(i+t)*pitch, value) for i in range(count) for t, value in profile]
    # At the two tightest bends, refine the bearing locally. Interpolate
    # the fin cut itself so the extra stations cannot create an extra tooth.
    if vented and family in ('music', 'emperor'):
        centre = 7.9 if family == 'music' else 7.03
        a, b = np.array(rows).T
        for t in (centre-.13, centre-.054, centre, centre+.06, centre+.147):
            if np.min(abs(a-t)) > .013:
                rows.append((t, np.interp(t, a, b)))
        rows.sort()
    rows += [(x, 0) for x in [15.39, 15.58, 15.76, 15.91, 16.02, 16.16, 16.28, 16.44,
                              16.55, 16.66, 16.77, 16.88, 17.02, 17.15, 17.265, 17.40]]
    return np.array(rows).T


def support_grid(x, w, family):
    # The music collector straddles the middle tine with two separate channels.
    if family == 'music':
        rail = np.minimum(.385+.245*np.minimum(x/8.48, 1), .53*w)
        gap = np.minimum(.073, .108*w)
        e = rail+1.45*gap
        z = [x*0, .45*rail, rail-gap*1.45, rail-gap, rail-.64*gap,
             rail+.64*gap, rail+gap, e, e+.31*(w-e), e+.55*(w-e),
             e+.75*(w-e), e+.88*(w-e), e+.936*(w-e)]
        groove = [0, 0, 0, .016, .101, .101, .016, 0, 0, 0, 0, 0, 0]
    else:
        g = np.minimum(.099, .185*w)
        e = 1.38*g
        z = [x*0, .58*g, .93*g, 1.08*g, e] + [
            e+u*(w-e) for u in (.13, .27, .42, .56, .70, .815, .903, .961)]
        groove = [.102, .102, .086, .011, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    z += [.985*w, w]
    widths = np.stack(z, axis=1)
    assert np.min(np.diff(widths, axis=1)) > 0
    return widths, np.array(groove+[0, 0])


def seat(blades, x, family, vented):
    nose, first, _, max_w, depth, _ = FEEDS[family]
    cuts = [[blade.cut(t) for blade in blades] for t in np.minimum(x, 17.26)]
    # Allow for the narrower FA relief and for the three alternate dies.
    span = np.array([min(min(-a[:, :, 0].min(), a[:, :, 0].max()) for a in row) for row in cuts])
    # A thin shelf continues towards the folded edge. Leave enough room
    # for the true stock thickness at the lip and for the tip of the FA cut.
    rim = .207 if vented else .219
    w = span-np.minimum(.178*span, rim)
    w = np.minimum(w, max_w+.95)
    w *= 1-.035*(1-smooth(3.21, 6.35, x))
    w *= .43+.57*smooth(nose-.12, nose+.59, x)
    w += (2.15-w)*smooth(15.71, 17.24, x)
    z, groove = support_grid(x, w, family)
    # Both contact lands share the lowest of the left and right intersections.
    # Bridge only the *absent* sections inside a slit or breather by an even
    # quartic fit to the immediate shoulders. Never treat a sidewall as a seat.
    heights = []
    for t, sections, widths, half in zip(x, cuts, z, w):
        samples = np.r_[widths, np.linspace(.075, .98, 16)*half]
        both = np.r_[samples, -samples]
        measured = np.minimum.reduce([Surface.heights(c, both) for c in sections])
        low = measured.reshape(2, -1).min(0)
        valid = np.isfinite(low)
        s = (samples/half)**2
        if not valid.all():
            assert valid.sum() > 5, (family, t)
            near = valid & (s < .46)
            if near.sum() < 5:
                near = valid
            poly = np.polynomial.polynomial.polyfit(s[near], low[near], 2)
            low[~valid] = np.polynomial.polynomial.polyval(s[~valid], poly)
        heights.append(low[:len(widths)])
    u = z/w[:, None]
    relief = .0033+.0027*u**5+.019*smooth(.90, .992, u)
    relief += (.003*(1-smooth(nose, 3.75, x))+.011*smooth(15.75, 16.27, x))[:, None]
    # Relieve the underside locally where the pierced lip turns inward.
    # The long bearing strips on either side are intentionally left intact.
    def pocket(a, b, spread, width):
        return (smooth(a-spread, a, x)*(1-smooth(b, b+spread, x)))[:, None]*(1-smooth(width, width+.24, z))
    relief += .0031*pocket(7.23, 8.86, .61, .56)
    if family == 'century':
        relief += .023*pocket(7.73, 8.28, .29, .41)
        relief += .007*smooth(15.78, 16.11, x)[:, None]*smooth(.62, .83, u)
    elif family == 'emperor':
        relief += .0068*pocket(7.28, 7.83, .23, .56)
    elif family == 'music':
        relief += .0057*pocket(2.15, 2.71, .35, .59)
    relief += .006*smooth(.71, .97, u)
    relief += .025*smooth(15.68, 15.91, x)[:, None]*smooth(.72, .947, u)
    relief += .005*smooth(.85, .948, u)
    if family == 'falcon':
        relief += .012*pocket(9.26, 9.91, .30, 2.95)*smooth(.81, .94, u)
    if family == 'music':
        relief += .016*pocket(7.86, 8.67, .39, .67)
        if vented:
            # Relief at the forward cusp of the music breather. Its lip sits
            # just inside the two slit channels, clear of the bearing strips.
            relief += .009*pocket(7.81, 8.02, .17, .71)
    if family == 'century':
        relief += .0031*pocket(7.73, 8.29, .41, 1.04)
    top = np.asarray(heights)-relief-groove
    bulk = smooth(nose-1.0, first+3.15, x)
    floor = -.30-(depth-.30)*bulk*(.79 if vented else .86)
    floor -= .08*smooth(11.9, 15.7, x)
    floor += .10*(1-smooth(nose, nose+.18, x))
    return z, top, w, floor


def collector(family, vented, x, fins, z, top, w, floor, *, machined=False):
    nose, first, _, _, depth, _ = FEEDS[family]
    rib = fins*(.61+.39*smooth(first, first+1.8, x))
    edge = top[:, -1]
    wall = edge-.091-.081*smooth(nose, 8.3, x)
    floor = np.minimum(floor, wall-.145)
    points = [(z[:, i], top[:, i]) for i in range(z.shape[1])]
    points += [(.993*w, wall)]
    # Twin runner shoulders under a narrow longitudinal recess. Rib height
    # falls away continuously towards the sides, leaving both lands intact.
    taper = smooth(nose+.08, nose+2.25, x)
    angles = [.135, .37, .61, .865, 1.06]
    if family == 'falcon' or not vented:
        angles.extend([1.14, 1.21])
    angles += [1.275, 1.38, 1.445, 1.51, np.pi/2]
    if machined:
        # The visible lower profile can be cut independently of the
        # channel lands and of the small protected neck at the front.
        angles=sorted(set(angles+[.25,.738,1.165,1.34,1.408,1.478,1.54]))
        finish=smooth(nose+.22,nose+1.68,x)*(1-smooth(15.05,15.70,x))
        stack=smooth(first-.26,first+.82,x)*(1-smooth(14.96,15.60,x))
    for angle in angles:
        s, c = np.sin(angle), np.cos(angle)
        breadth = w*c*(.993-.063*(1-np.exp(-6*s)))
        channel = smooth(1.405, 1.54, angle)
        level = wall+(floor-wall)*s**.81
        if vented:
            breadth += (.157*rib-.062)*s**.80*c
            tooth = rib
            if family == 'music':
                # Paired stacks of fins with a deep, open centre valley.
                tooth = rib*(1-smooth(1.34, 1.49, angle))
                level += .088*smooth(1.37, 1.50, angle)*taper
            elif family == 'falcon':
                # Side cutters leave a continuous flat central spine.
                side = 1-smooth(1.06, 1.26, angle)
                tooth = .73*side*rib+.62*(1-side)*smooth(first, first+1.12, x)
                level += .101*np.exp(-((angle-1.14)/.07)**2)*taper
            level -= .219*depth*tooth*s**.66
            if family != 'music':
                level += (.051 if family == 'falcon' else .116)*channel*taper
        else:
            slot = smooth(.44, .68, angle)*(1-smooth(1.05, 1.21, angle))
            level += (.19*slot*rib+.131*channel-.052*np.exp(-((angle-1.21)/.068)**2))*taper
        if machined:
            # Leave a glossy lip where each rib meets the barrel of the
            # collector. Use the same stations as the original tooth.
            land=np.exp(-((angle-.738)/.119)**2)
            groove=np.exp(-((angle-.373)/.081)**2)
            level+=finish*(.034*groove-.028*land)
            if vented:
                # Turn down the middle of the cutters to leave a smooth
                # spine or a pair of runners depending on the channel.
                wide=family in ('classic','century','emperor','industrial')
                if wide:
                    cut=smooth(1.28,1.414,angle)
                    level+=stack*cut*(.211*depth*rib*s**.66-.29)
                    level+=finish*(.055*np.exp(-((angle-1.34)/.037)**2)
                              -.048*np.exp(-((angle-1.445)/.034)**2))
                    if family=='industrial':
                        level-=stack*.092*channel
                elif family=='music':
                    level+=finish*(.053*channel-.062*np.exp(-((angle-1.38)/.038)**2))
                elif family=='falcon':
                    level+=finish*(.087*channel-.042*np.exp(-((angle-1.34)/.067)**2))
                else:
                    level+=finish*(.046*channel-.048*np.exp(-((angle-1.34)/.042)**2))
            else:
                # Thin ink return slots and an unbroken centre keel.
                level+=finish*(.064*np.exp(-((angle-1.38)/.051)**2)
                              -.053*np.exp(-((angle-1.51)/.032)**2))
        points.append((breadth, level))
    coords = np.array(points).transpose(2, 0, 1)
    coords[:, -1, 0] = 0
    full = np.concatenate((coords, coords[:, -2:0:-1]*[-1, 1]), axis=1)
    return loft(np.stack((np.broadcast_to(x[:, None], full.shape[:2]), full[:, :, 1], full[:, :, 0]), axis=-1))


def film(family, x, z, top, w):
    # The meniscus follows the channel floor at the very same stations.
    # Keep the film free of z-fighting on either wall and under the tines.
    take = (x > FEEDS[family][0]+.76) & (x < 15.96)
    x, z, top, w = x[take], z[take], top[take], w[take]
    taper = .47+.53*(smooth(x[0], x[0]+.43, x)*(1-smooth(15.29, x[-1], x)))
    angle = np.arange(8)*np.pi/4
    music = family == 'music'
    centre = (z[:, 4]+z[:, 5])*.5 if music else np.zeros(len(x))
    y = (top[:, 4]+top[:, 5])*.5 if music else top[:, 0]
    pieces = []
    for side in ([-1, 1] if music else [1]):
        width = np.minimum(.034 if music else .046, w*.052)
        zz = side*centre[:, None]+(width*taper)[:, None]*np.sin(angle)
        yy = y[:, None]+.0035+(.033*taper)[:, None]*(1+np.cos(angle))
        pieces.append(loft(np.stack((np.broadcast_to(x[:, None], zz.shape), yy, zz), axis=-1)))
    if not music:
        return pieces[0]
    pieces[1]['indices'] += len(pieces[0]['POSITION'])
    return {k:np.vstack([part[k] for part in pieces]) for k in pieces[0]}


def fit_feeds(model, *, machined=False):
    blades = {name:[] for name in FEEDS}
    for (family, kind, _, _), s in surfaces(model):
        if kind == 'nibFace':
            blades[family].append(s)
    meshes = {}
    for family, members in blades.items():
        for vented in (True, False):
            x, fins = rows_for(family, vented)
            z, top, w, floor = seat(members, x, family, vented)
            key = family, 'vented' if vented else 'rail', False
            meshes[key] = collector(family, vented, x, fins, z, top, w, floor, machined=machined)
            if vented:
                meshes[family, 'vented', True] = film(family, x, z, top, w)
    result = {}
    for node, _, _ in objects(model):
        e = node['extras']
        if e['module'] == 'feed':
            result[node['name']] = meshes.pop((e['nibFamily'], e['feedOption'], bool(e.get('inkMeniscus'))))
    assert not meshes and len(result) == 21
    return result
