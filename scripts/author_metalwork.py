"""Rebuild the editable millimetre engineering scene in Blender 4.3.
Pass the uncompressed 2.4, 2.5 or 2.6 kit and destination .blend after --.
"""
from pathlib import Path
import bpy
import sys
import json
from mathutils import Quaternion

src,dest=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
version=json.loads((src/'manifest.json').read_text())['version'] if (src/'manifest.json').exists() else '2.4.0'
assert version in ('2.4.0','2.5.0','2.6.0')
title='Ultra '+version[:-2]
sc.name=title+' • 01 Master'
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
groups={}

def group(parent,key,hidden=False):
    if (parent.name,key) not in groups:
        col=bpy.data.collections.new(key)
        parent.children.link(col)
        col.hide_viewport=col.hide_render=hidden
        groups[parent.name,key]=col
    return groups[parent.name,key]

for file,label in [('folio-01','01 Fountain'),('atelier','02 Atelier'),('retractable','03 Retractable')]:
    path=src/(file+'.glb')
    with path.open('rb') as f:
        h=f.read(20)
        doc=json.loads(f.read(int.from_bytes(h[12:16],'little')))
    assert not doc.get('extensionsRequired')
    nodes={n['name']:n['extras'] for n in doc['nodes']}
    kit=group(sc.collection,label,file!='folio-01')
    prior=set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()),merge_vertices=False,import_shading='NORMALS')
    added=set(sc.objects)-prior
    assert {ob.name for ob in added}==set(nodes)
    for ob in sorted(added,key=lambda ob:ob.name):
        e=nodes[ob.name]
        assert ob.data.uv_layers and ob.type=='MESH'
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        if file=='folio-01':
            family=e.get('nibFamily')
            if family:
                fg=group(kit,'Nib • '+family,family!='classic')
                option=e.get('nibOption') or e.get('feedOption') or 'common'
                c=group(fg,family+' / '+option,option not in ('round','vented','common'))
            else:
                variant=e.get('variant',e['module'])
                c=group(kit,'Set • '+variant,variant not in ('classic','ring'))
                if ob.name=='Collar':
                    c=group(kit,'Single ring',True)
        else:
            c=group(kit,file+' / '+e.get('tool',e['module']))
        c.objects.link(ob)
        if e['module']=='clip':
            weld=ob.modifiers.new('Close UV seam • preview','WELD')
            weld.merge_threshold=.00000005
            sub=ob.modifiers.new('Burnish • editable high mesh','SUBSURF')
            sub.levels=0 if version=='2.6.0' else 1
            sub.render_levels=2
    print(file,len(added),'objects')
# Renderable high mesh on the clips; never round the stamped slit or contact pad.
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.clip_start=.000015
        space.clip_end=8.
        space.overlay.show_floor=False
        space.overlay.show_axis_x=False
        space.overlay.show_axis_y=False
        space.overlay.show_cursor=False
        space.shading.color_type='MATERIAL'
        space.shading.show_cavity=True
        region=space.region_3d
        region.view_perspective='ORTHO'
        region.view_location=(.083,0.,0.)
        region.view_distance=.143
        region.view_rotation=Quaternion((1.,0.,0.),.34)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=bpy.data.objects['ClassicClip']
readme=bpy.data.texts.new('START HERE')
readme.write(title+' • 初始为经典装配。按系列开关集合，展开笔尖集合时只选择一套研磨和笔舌。\n'
             '单位为米，界面显示毫米。保留未应用的原始网格。六个笔夹另带可编辑焊接和细分预览。\n'
             '工作台的刻花、印刷、表面微纹和动态补托由客户端生成。此文件供编辑和观察。\n'
             '运行时导出由建模脚本控制。直接覆盖导出的 GLB 会破坏节点、着色切线、形变或资源校验。')
assert len(sc.objects)==(182 if version=='2.6.0' else 174)
print('Shape key objects',sum(ob.data.shape_keys is not None for ob in sc.objects))
if version in ('2.5.0','2.6.0'):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import lightbox
    lightbox.setup(sc,src)
if version=='2.6.0' and (src.parent/'aviary/manifest.json').is_file():
    import aviary_blend
    aviary_blend.mount(sc,src,group,readme)
    bpy.context.view_layer.objects.active=bpy.data.objects['ClassicClip']
bpy.ops.wm.save_as_mainfile(filepath=str(dest.resolve()),compress=True)
