"""Assemble an offline D69 cap authoring page. No CDN, font or upload."""
from pathlib import Path
from base64 import b64encode
import json,sys
import numpy as np
from precision import Model,objects
from editions26 import cap as cap_blank

TEMPLATES=Path(__file__).parent/'inscription'


def package(part):
    out={}
    for key,a in part.items():
        isindex=key=='indices'
        if isindex:
            assert np.max(a)<65536
        b=a.astype('<u2' if isindex else '<f4').tobytes()
        out[key]=b64encode(b).decode('ascii')
    return out


def read(model,primitive):
    part={field:model.array(primitive['attributes'][field]) for field in ('POSITION','NORMAL','TEXCOORD_0')}
    part['indices']=model.array(primitive['indices'])
    return package(part)


def emit(stock,dest):
    # Packed shells match the installed GLBs. Shanks without a factory band
    # get a turned bezel, without changing the seat of the clip or crown.
    settings={
        'classic':('圆顶',103.11,7.283,161.65),
        'facet':('棱窗',103.458,7.054,162.7),
        'stream':('流线',103.687,6.905,163.06),
        'octave':('折光',102.565,7.11,162.615),
        'bamboo':('青篁',103.127,7.11,162.615),
        'column':('廊柱',103.0935,7.273,162.615),
        'luna':('月弧',103.303,7.194,162.615)
    }
    master=Model(stock/'folio-01.glb')
    refs={n['name']:k for n,_,k in objects(master)}
    casts={}
    for key,(label,x,r,last) in settings.items():
        fits=[key]
        if key in ('classic','facet','stream'):
            names={'classic':['ClassicCap','ClassicCapRing crown','ClassicCapRing fine','ClassicCapRing lower'],
                    'facet':['Cap'],'stream':['StreamCap']}[key]
            components={name:read(master,refs[name]) for name in names}
        else:
            model=Model(stock.parent/'aviary'/(key+'-cap.glb'))
            first=model.doc['meshes'][0]['primitives'][0]
            _,trim=cap_blank(key,blank=True)
            components={key+'-cap':read(model,first),
                        key+'-trim':package({s:v for s,v in trim.items() if s!='TANGENT'})}
            fits=['facet','classic','stream']
        casts[key]=dict(label=label,x=x,r=r,extent=last,fits=fits,parts=components)
    html=(TEMPLATES/'studio.html').read_text()
    code='\n'.join((TEMPLATES/file).read_text() for file in ('cut.js','export.js','viewer.js','app.js'))
    assert '</script' not in code.lower()
    html=html.replace('/*STUDIO*/',code).replace('/*CAP*/',json.dumps(casts,separators=(',',':'),ensure_ascii=False))
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(html,encoding='utf-8')
    print(dest.name,dest.stat().st_size,'bytes')


if __name__=='__main__':
    emit(*map(Path,sys.argv[1:]))
