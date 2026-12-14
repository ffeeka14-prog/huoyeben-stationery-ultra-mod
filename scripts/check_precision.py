"""Audit the entire 2.3 distribution against pristine 2.2, including both wings."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image
from check_profiles import audit_mesh, manifest, digest
from sculpt_nibs import Model
from precision import KITS
from sections import objects, surfaces, Surface


def seat_profile(blade, support):
    """Sample both sides of 81 cuts. Depth is the closest bearing land, not
    the air below an ink channel. Width is the projected lip beyond the feed.
    Limit the width measurement to the exposed shank, aft of the shoulder.
    """
    gaps, spans = [], []
    for x in np.linspace(support.p[:, 0].min()+.19, 15.61, 81):
        a, b = blade.cut(x), support.cut(x)
        assert len(a) and len(b)
        for side in (-1, 1):
            w = np.max(side*b[:, :, 0])
            if x >= 8.4:
                spans.append(np.max(side*a[:, :, 0])-w)
            z = side*w*np.linspace(.24, .90, 25)
            gap = Surface.heights(a, z)-Surface.heights(b, z, True)
            assert np.any(np.isfinite(gap))
            gaps.append(np.min(gap))
    return np.array([*np.percentile(spans, [50, 95]), min(gaps),
                     *np.percentile(gaps, [50, 95]), max(gaps)])


def compare_seats(old, new):
    before, after = dict(surfaces(old)), dict(surfaces(new))
    assert before.keys() == after.keys()
    audit = []
    print('Pose / support | lip median 2.2 > 2.3 | closest land median 2.2 > 2.3 (mm)')
    for key, blade in after.items():
        family, kind, grind, pose = key
        if kind != 'nibFace':
            continue
        for support in ('vented', 'rail'):
            pair = family, 'feed', support, family
            stats = seat_profile(blade, after[pair])
            audit.append(stats)
            assert .14 <= stats[0] <= .26 and stats[1] < .34, (key, support, stats)
            assert stats[2] > 0 and stats[-1] < .035, (key, support, stats)
            if grind == 'round':
                prev = seat_profile(before[key], before[pair])
                print(f'{pose:13} {support:6}  {prev[0]:.4f} > {stats[0]:.4f}   {prev[3]:.4f} > {stats[3]:.4f}')
    assert len(audit) == 60
    print('PASS 60 seats, 9,720 half-sections, 243,000 transverse samples')


def check_model(old, new, *, verify_chart=None):
    a, b = old.doc, new.doc
    for key in a.keys()-{'meshes', 'buffers', 'bufferViews', 'accessors'}:
        assert a[key] == b[key], key
    assert len(new.bin) == b['buffers'][0]['byteLength']
    assert len(b['accessors']) == len(b['bufferViews'])
    for i, acc in enumerate(b['accessors']):
        view = b['bufferViews'][acc['bufferView']]
        assert view['byteOffset'] % 4 == 0
        data = new.array(i)
        assert np.isfinite(data).all() and len(data) and data.nbytes == view['byteLength']
        if 'min' in acc:
            assert acc['min'] == data.min(0).tolist() and acc['max'] == data.max(0).tolist(), i
    faces, changed, poses = 0, 0, 0
    for base, cur in zip(objects(old), objects(new), strict=True):
        node, mesh, k = cur
        name, e = node['name'], node['extras']
        _, ref_mesh, ref = base
        for key in ref_mesh.keys()-{'primitives'}:
            assert mesh[key] == ref_mesh[key], name
        assert k['material'] == ref['material']
        assert k['attributes'].keys() == ref['attributes'].keys()
        ia, ib = ref['attributes'], k['attributes']
        p0, p1 = old.array(ia['POSITION']), new.array(ib['POSITION'])
        if not np.array_equal(p0, p1):
            changed += 1
        idx = new.array(k['indices']).reshape(-1, 3)
        assert idx.max() < len(p1) and len(np.unique(idx)) == len(p1), name
        faces += len(idx)
        n = new.array(ib['NORMAL'])
        t = new.array(ib['TANGENT'])
        assert np.max(abs(np.linalg.norm(t[:, :3], axis=1)-1)) < .003, name
        assert np.max(abs((n*t[:, :3]).sum(1))) < .003, name
        assert (abs(t[:, 3]) == 1).all()
        assert all(len(new.array(i)) == len(p1) for i in ib.values())
        if e.get('nibFace'):
            if verify_chart is not None:
                # The underside may be welded across unprinted islands.
                # Compare oriented triangle corners, including each pose.
                verify_chart(old, ref, new, k, name)
            else:
                assert np.array_equal(old.array(ref['indices']), new.array(k['indices'])), name
                assert np.array_equal(old.array(ia['TEXCOORD_0']), new.array(ib['TEXCOORD_0'])), name
        if e.get('contact') and e.get('nibFamily'):
            def contacts(points):
                return np.unique(points[points[:, 0] == 0], axis=0)
            assert len(contacts(p0)) and np.array_equal(contacts(p0), contacts(p1)), name
        if p0[:, 0].min() == 0:
            assert p1[:, 0].min() == 0, name
            # The leading flat on the highlighter now has a complete edge.
            # Otherwise preserve the centre and two extents of the bearing.
            if name == 'Highlighter chisel nib':
                pt = p0[p0[:, 0] == 0][0]
                assert np.any(np.linalg.norm(p1-pt, axis=1) < 1.e-8)
            else:
                def limits(p):
                    return np.max(np.abs(p[p[:, 0] == 0, 1:]), axis=0)
                assert np.allclose(limits(p0), limits(p1), atol=1.e-8), name
        for source, target in zip([{}]+ref.get('targets', []), [{}]+k.get('targets', []), strict=True):
            def xyz(model, attr, delta, key):
                return model.array(attr[key]).astype('f8')+(model.array(delta[key]) if delta else 0)
            p = xyz(new, ib, target, 'POSITION')*1000
            try:
                audit_mesh(p, xyz(new, ib, target, 'NORMAL'), idx)
            except AssertionError as exc:
                raise AssertionError(name) from exc
            if e.get('nibFace'):
                prev = xyz(old, ia, source, 'POSITION')*1000
                if verify_chart is not None:
                    prev=prev[old.array(ref['indices']).ravel()]
                    p=p[idx.ravel()]
                root = prev[:, 0] >= 17.24
                assert root.any() and np.array_equal(p[root], prev[root]), name
                assert p[:, 0].min() > .17
                poses += 1
    assert changed == len(b['nodes']), (changed, len(b['nodes']))
    return changed, faces, poses


def check_brush(model):
    """Check all studio brush widths at the smallest allowed ferrule diameter.

    The host scales the length of the bundle independently of its thickness.
    Bound each ring by a circle, interpolate at both sets of axial stations
    and compare against the inscribed polygon of each ferrule.
    """
    from turning import trace
    heads, ferrules = {}, {}
    for node, _, prim in objects(model):
        name = node['name']
        if name.startswith('Brush hair'):
            p = model.array(prim['attributes']['POSITION']).astype('f8')*1000
            x = np.unique(p[:, 0])
            r = [np.linalg.norm(p[p[:, 0] == t, 1:], axis=1).max() for t in x]
            heads[name] = x, np.array(r)
        elif name.startswith('Brush ferrule'):
            profile, _, n = trace(model, prim)
            profile = profile[np.argmin(profile[:, 0]):]
            ferrules[name] = profile[:, 0], profile[:, 1]*np.cos(np.pi/n)*(1-.22*.34)
    assert len(heads) == len(ferrules) == 3
    overlaps, gaps = [], []
    for hx, hr in heads.values():
        for fx, fr in ferrules.values():
            for width in np.linspace(.6, 3.5, 59):
                radial = .72+(width-.6)/2.9*.56
                x = hx*(.92+(radial-1)*.16)
                overlaps.append(x[-1]-25.78)
                stations = np.unique(np.r_[x, fx])
                stations = stations[(stations >= fx[0]) & (stations <= x[-1])]
                head = np.interp(stations, x, hr)*radial
                sleeve = np.interp(stations, fx, fr)
                gaps.append((sleeve-head).min())
    assert min(overlaps) > .6 and min(gaps) > .02, (min(overlaps), min(gaps))
    print(f'PASS {len(gaps)} brush seats, min insertion {min(overlaps):.3f} mm, min radial margin {min(gaps):.3f} mm')


def check(src, dst):
    a, b = manifest(src), manifest(dst)
    assert a['version'] == '2.2.0' and b['version'] == '2.3.0'
    for k in ('id', 'schemaVersion', 'targetApp', 'category', 'license', 'nibFeelCompatible'):
        assert a[k] == b[k]
    assert b['contributes']['models3d'] == a['contributes']['models3d']
    ext = b['contributes']['stationery']
    assert ext['version'] == 1 and not ext.get('bodies')
    assert [m['id'] for m in ext['materials']] == ['jade-fine', 'ocean-wide', 'vermilion-ripple', 'smoked-walnut']
    assert sum(x['sizeBytes'] for x in b['assets']) == b['totalBytes'] < a['totalBytes'] < 160*1048576
    assert len(b['assets']) == 8
    for old, new in zip(a['assets'], b['assets'], strict=True):
        assert old['file'] == new['file'] and old['path'] == new['path']
        for info, base in [(old, src), (new, dst)]:
            path = base/info['file']
            assert info['sizeBytes'] == path.stat().st_size < 96*1048576 and info['sha256'] == digest(path)
        if path.suffix in ('.png', '.webp'):
            expected = (512, 256) if path.suffix == '.webp' else (2048, 2048) if '2k' in path.name else (4096, 2048)
            with Image.open(path) as im:
                im.load()
                assert im.size == expected
                if 'normal' in path.name:
                    pixels = np.asarray(im, dtype='f4')/127.5-1
                    assert np.max(np.abs(np.linalg.norm(pixels, axis=2)-1)) < .008
                if 'roughness' in path.name:
                    assert abs(np.array(im).mean()-128) < 1
    nodes = poses = 0
    for filename in KITS:
        old, new = Model(src/filename), Model(dst/filename)
        count, faces, states = check_model(old, new)
        print(f'PASS {filename}: {count} parts, {faces} stored triangles, {states} face states', flush=True)
        if states:
            compare_seats(old, new)
        if filename == 'atelier.glb':
            check_brush(new)
        nodes += count
        poses += states
    assert (nodes, poses) == (174, 30)
    print('PASS complete model, contact and material audit')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    check(args.source, args.candidate)
