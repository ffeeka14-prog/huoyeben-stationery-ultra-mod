"""Generate Ultra 2.3 from the pinned 2.2 distribution. No authoring app required."""
import argparse
from pathlib import Path
import hashlib
import json
import numpy as np
from sculpt_nibs import Model
from sections import objects
from kit_buffers import replace
from form_stock import form_stock
from feed_seating import fit_feeds
from tipping import polish_pads
from machining import finish_turns
from shaped_stock import inlay, ergonomic, hood, hexagonal, fluted, knurl, hair
from window_shells import shell
from springs import CLIPS, bent_wire, stamped, helix, hanging_loop
from desk_parts import moulding

KITS = {'folio-01.glb': 'folio', 'retractable.glb':'click', 'atelier.glb':'atelier'}
BASE_MANIFEST = '14d64060b09bb9bf10a47310c22cbaabedf49919c064efd6c7e33317fc2eee10'


def patch(model, node, k, kit):
    e, name = node['extras'], node['name']
    if kit == 'folio' and e.get('contact'):
        return polish_pads(model, k, e['nibFamily'] == 'music')
    if name in ('Windowed shell', 'Barrel'):
        return shell(name == 'Barrel')
    if name == 'Clip':
        return bent_wire()
    if name in CLIPS or name in ('Fineliner clip', 'Signpen clip'):
        return stamped(name)
    if name in ('CouplingThread', 'ClassicSectionThread', 'Feed spring'):
        return helix(name)
    if name.startswith('Brush cord'):
        return hanging_loop(name.endswith('bamboo'))
    if name == 'Grip':
        return ergonomic()
    if name == 'Hood':
        return hood()
    if name == 'ClassicCrownStar':
        return inlay(model, k)
    if name == 'Diamond metal grip':
        return knurl(model, k)
    if name == 'Faceted shell' or name.endswith('faceted'):
        return hexagonal(name)
    if name.startswith('Brush hair'):
        p = model.array(k['attributes']['POSITION'])
        return hair(name, np.max(np.abs(p[p[:, 0] == 0, 1:]), axis=0)*1000)
    if name == 'Fineliner grip':
        return fluted()
    if name.startswith(('Tape ', 'Highlighter ')):
        return moulding(name)
    return finish_turns(model, node, k, kit)


def generate(src, dst):
    for filename, kit in KITS.items():
        model = Model(src/filename)
        updates = {}
        if kit == 'folio':
            form_stock(model)
            updates = fit_feeds(model)
        for node, _, k in objects(model):
            e = node['extras']
            if e['module'] == 'feed' or e.get('nibFace') or e.get('overfeed'):
                continue
            updates[node['name']] = patch(model, node, k, kit)
        assert len(updates) == len(model.doc['nodes'])-(24 if kit == 'folio' else 0)
        replace(model, updates)
        model.save(dst/filename)
        print(filename, len(model.doc['nodes']), 'nodes', (dst/filename).stat().st_size, 'bytes', flush=True)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def build(src, dst):
    assert src.resolve() != dst.resolve()
    assert digest(src/'manifest.json') == BASE_MANIFEST, 'Expected pristine Ultra 2.2.0'
    data = json.loads((src/'manifest.json').read_text(encoding='utf-8'))
    assert data['version'] == '2.2.0' and data['id'] == 'pkg-github-ultra-stationery-3d'
    for asset in data['assets']:
        path = src/asset['file']
        assert path.stat().st_size == asset['sizeBytes'] and digest(path) == asset['sha256']
    dst.mkdir(parents=True, exist_ok=True)
    generate(src, dst)
    from surface_finish import finish
    finish(dst, data)
    for asset in data['assets']:
        path = dst/asset['file']
        asset.update(sizeBytes=path.stat().st_size, sha256=digest(path))
    total = sum(a['sizeBytes'] for a in data['assets'])
    data.update(version='2.3.0', title='至臻精工 · 折肩笔尖与精修文具',
                totalBytes=total, totalMegabytes=round(total/1048576, 2))
    (dst/'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Ultra', data['version'], total, 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
