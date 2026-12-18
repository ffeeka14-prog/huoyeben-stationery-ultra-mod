"""Authoring views, Blender 4.3. These scenes are not shipped in the app."""
import bpy
import json
from mathutils import Vector


def finish(label):
    return bpy.data.materials['Finish • '+label]


def textured(src,filename,label):
    mat=finish('Fir black').copy()
    mat.name='Finish • '+label
    image=bpy.data.images.load(str((src/filename).resolve()))
    image.pack()
    image.filepath='//'+filename
    tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
    tex.image=image
    return mat


def mount(master,src,group,readme):
    tray=group(master.collection,'04 Aviary • 飞羽零件',True)
    directory=src.parent/'aviary'
    catalog=json.loads((directory/'manifest.json').read_text())['contributes']['stationery']
    sources={}
    lacquer,gold=finish('Obsidian'),finish('18k')
    silver=gold.copy()
    silver.name='Finish • Silver'
    silver.diffuse_color=(.701,.765,.844,1.)
    silver.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=silver.diffuse_color
    walnut=textured(src,'smoked-walnut.webp','Walnut')
    blue=textured(src,'ocean-wide.webp','Ocean')
    kit_colors={'octave':(lacquer,lacquer,silver),'bamboo':(walnut,walnut,gold),
                'column':(lacquer,lacquer,gold),'luna':(blue,lacquer,gold)}
    for part in catalog['parts']:
        key=part['id']
        if part['slot']=='body':
            # Already present in the V1 kit. Do not edit two copies.
            prefix=key.split('-')[0].title()
            sources[key]=[(master.objects[prefix+suffix],role) for suffix,role in
                          [('Shell','shell'),('Ferrule','trim')]]
            continue
        prior=set(master.objects)
        bpy.ops.import_scene.gltf(filepath=str((directory/(key+'.glb')).resolve()),
                                 merge_vertices=False,import_shading='NORMALS')
        added=sorted(set(master.objects)-prior,key=lambda ob:ob.name)
        assert added[0].name==key and all(ob.type=='MESH' and ob.data.uv_layers for ob in added)
        sources[key]=[]
        for obj in added:
            role=obj['role']
            sources[key].append((obj,role))
            obj.name='Aviary • '+key+' '+role
            obj.data.materials.clear()
            obj.data.materials.append(gold if role=='trim' or part['slot']=='clip' else lacquer)
            for c in list(obj.users_collection):
                c.objects.unlink(obj)
            group(tray,part['label'],key!='eagle').objects.link(obj)
    assert len(master.objects)==209
    rig=bpy.data.scenes['Ultra • 02 Lightbox']
    core={'Cartridge':finish('Channel'),'Spigot':finish('Vulcanite'),
          'ConverterCollar':silver,'CouplingThread':finish('Vulcanite'),
          'ConverterSpindle':silver}
    for i,pen in enumerate(catalog['pens']):
        label=pen['label']
        body,cap,metal=kit_colors[pen['id']]
        scene=bpy.data.scenes.new('Ultra • %02d '%(3+i)+label)
        scene.unit_settings.system='METRIC'
        scene.unit_settings.length_unit='MILLIMETERS'
        scene.world=rig.world
        for c in rig.collection.children:
            if c.name!='Display • Classic':
                scene.collection.children.link(c)
        scene.camera=rig.camera
        scene.render.engine='CYCLES'
        scene.cycles.samples=72
        scene.cycles.use_denoising=False
        scene.cycles.max_bounces=5
        scene.render.resolution_x=1800
        scene.render.resolution_y=1125
        scene.view_settings.look='AgX - Medium High Contrast'
        assembly=group(scene.collection,label+' • 总成')
        def place(original,material,slot):
            ob=original.copy()
            ob.name=label[:2]+' • '+original.name
            ob.modifiers.clear()
            assert ob.data.polygons and ob.material_slots
            for surface in ob.material_slots:
                surface.link='OBJECT'
                surface.material=material
            group(assembly,label[:2]+' • '+slot).objects.link(ob)
            return ob
        hood=pen['base']=='stream'
        for slot,ref in pen['parts'].items():
            for original,role in sources[ref]:
                mat=metal if slot=='clip' or role=='trim' else body if slot=='body' else lacquer if slot=='grip' else cap
                ob=place(original,mat,slot)
                if slot=='grip' and hood:
                    # Mirror the host's axial fit about the 49 mm joint.
                    ob.scale.x=(49-15.7*.72)/(49-15.7)
                    ob.location.x=.049*(1-ob.scale.x)
        for name,mat in {**core,'Collar':metal}.items():
            place(master.objects[name],mat,'内芯与笔环')
        family='Classic' if pen['base']=='classic' else 'Industrial'
        front={family+' round nib':finish('Nib') if family=='Classic' else silver,
               family+' round tipping':finish('Tipping alloy')}
        if family=='Classic':
            front.update({'Finned feed':finish('Vulcanite'),'InkMeniscus':finish('Channel')})
        else:
            front['Rail feed industrial']=finish('Vulcanite')
        for name,mat in front.items():
            ob=place(master.objects[name],mat,'笔尖与笔舌')
            if hood:
                ob.scale=Vector((.72,.77,.77))
        # Non-rendering physical datums. X remains the length axis when
        # imported by Blender, the clip sits along local Z.
        anchors=group(scene.collection,label[:2]+' • 接口基准',True)
        for key,x in [('落笔',0),('笔身',49),('笔帽',99.8),('笔夹',157),('天冠',161.6)]:
            ob=bpy.data.objects.new(label[:2]+' • '+key,None)
            ob.empty_display_type='CIRCLE'
            ob.empty_display_size=.0076
            ob.location.x=.001*x
            ob.rotation_euler.y=1.5707963268
            ob['datum_mm']=x
            anchors.objects.link(ob)
    readme.write(
        '\n03 至 06 为飞羽四款整笔。每个场景可切换六台相机，展开“接口基准”查看毫米坐标。\n'
        '四款分别使用雨燕、白鹭、金雕、孔雀笔夹。工程场景中的“04 Aviary”收纳独立零件。\n'
        '整笔与工程场景共用原始网格。外观另用物体级材质，方便分别调整配色。\n'
        '笔尖在 X=0，正 X 沿笔杆向后。导入 Blender 后正 Z 指向笔夹。编写工坊零件时请按 glTF 的正 Y 定向。\n')
    print('PASS',len(sources),'registered components;',len(bpy.data.scenes),'scenes')
