"""Make an offline download that GitHub Raw won't serve as plain text.

The cap comes from the browser export test, using only the default inscription
and published sample geometry. Never put an arbitrary named user mod in here.
"""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json
import sys


def bundle(html, source, readme, target):
    body = source.read_bytes()
    magic, n = unpack_from('<8sI', body)
    assert magic == b'HYMOD001' and 0 < n < 8192
    meta = json.loads(body[12:12+n])
    assert meta['title'] == '圆顶笔帽 · 见字如晤'
    assert meta['author'] == '个人刻字'
    kit = meta['contributes']['stationery']
    part, = kit['parts']
    assert part['slot'] == 'cap' and part['fits'] == ['classic']
    model = body[12+n:]
    asset, = meta['assets']
    assert asset['sizeBytes'] == len(model) == meta['totalBytes']
    assert asset['sha256'] == sha256(model).hexdigest()
    assert meta['id'] == 'folio-band-' + asset['sha256'][:16]
    assert model[:4] == b'glTF'
    files = [('README.txt', readme.read_text(encoding='utf-8').encode('utf-8-sig')),
             ('Folio-Engraving.html', html.read_bytes()), ('Folio-Classic.hymod', body)]
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
        for name, data in files:
            info = ZipInfo(name, (2026, 12, 18, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(target, 'r') as archive:
        assert archive.testzip() is None
        assert all(archive.read(name) == data for name, data in files)
    print('PASS', target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit('Usage: download_studio.py <html> <personal.hymod> <readme> <zip>')
    bundle(*(Path(p) for p in sys.argv[1:]))
