"""Repack the existing, tightly packed glTF streams without leaking old views."""
from copy import deepcopy
import numpy as np
from sections import objects


def replace(model, patches):
    doc = model.doc
    assert len(doc['buffers']) == 1 and len(doc['bufferViews']) == len(doc['accessors'])
    data = {}
    used = {}
    for node, mesh, k in objects(model):
        streams = patches.get(node['name'], {})
        entries = [('indices',k,streams)]
        entries.extend((key,k['attributes'],streams) for key in k['attributes'])
        # A re-indexed mesh must remap every shape key in the same pass.
        if 'targets' in streams:
            for group, values in zip(k.get('targets', []), streams['targets'], strict=True):
                assert values.keys() == group.keys()
                entries.extend((key,group,values) for key in group)
        for key, group, values in entries:
            i = group[key]
            if key not in values:
                buf = model.array(i)
            elif key == 'indices':
                raw = streams[key].reshape(-1, 1)
                assert raw.min() >= 0 and raw.max() < len(streams['POSITION']) < 65535
                assert len(raw) % 3 == 0
                buf = raw.astype('<u2')
            else:
                buf = np.asarray(values[key], dtype='<f4')
                assert len(buf) == len(streams['POSITION'])
            assert np.isfinite(buf).all()
            payload = buf.tobytes()
            if payload in used.get(i, {}):
                group[key] = used[i][payload]
                continue
            if i in used:
                group[key] = len(doc['accessors'])
                doc['accessors'].append(deepcopy(doc['accessors'][i]))
                doc['bufferViews'].append(deepcopy(doc['bufferViews'][i]))
            j = group[key]
            used.setdefault(i, {})[payload] = j
            a = doc['accessors'][j]
            a.update(bufferView=j, count=len(buf), componentType=5123 if key == 'indices' else 5126)
            if 'min' in a:
                a.update(min=buf.min(0).tolist(), max=buf.max(0).tolist())
            data[j] = payload
    packed = bytearray()
    for i, a in enumerate(doc['accessors']):
        view = doc['bufferViews'][i]
        assert a['bufferView'] == i and not a.get('byteOffset')
        payload = data[i] if i in data else model.array(i).tobytes()
        view.update(byteOffset=len(packed), byteLength=len(payload))
        packed.extend(payload)
        packed.extend(b'\0'*(-len(packed) % 4))
    model.bin = packed
    doc['buffers'][0]['byteLength'] = len(packed)
