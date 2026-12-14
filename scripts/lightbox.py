"""A separate, editable product-lighting scene. Nothing here is exported.
Use linked meshes so editing the source assembly also edits the lightbox.
"""
import bpy
from math import radians
from mathutils import Vector, Quaternion
from math import pi


def setup(master,src):
    rig=bpy.data.scenes.new('Ultra • 02 Lightbox')
    rig.unit_settings.system='METRIC'
    rig.unit_settings.length_unit='MILLIMETERS'
    rig.render.engine='CYCLES'
    rig.cycles.device='CPU'
    rig.cycles.samples=144
    rig.cycles.use_denoising=False
    rig.cycles.max_bounces=5
    rig.cycles.sample_clamp_indirect=3.5
    rig.cycles.use_adaptive_sampling=True
    rig.cycles.adaptive_threshold=.018
    rig.render.resolution_x=1800
    rig.render.resolution_y=1125
    rig.render.resolution_percentage=100
    rig.render.image_settings.file_format='PNG'
    rig.view_settings.view_transform='AgX'
    rig.view_settings.look='AgX - Medium High Contrast'
    rig.world=bpy.data.worlds.new('Neutral reflection')
    rig.world.use_nodes=True
    rig.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.37,.41,.44,1)
    rig.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.36
    def mount(label):
        col=bpy.data.collections.new(label)
        rig.collection.children.link(col)
        return col
    pen=mount('Display • Classic')
    stage=mount('Display • Studio')
    views=mount('Display • Cameras')
    lacquer=(.006,.009,.011)
    shell=(.786,.689,.530)
    def coating(label,color,metal,rough,coat=.0,texture=None):
        mat=bpy.data.materials.new('Finish • '+label)
        mat.use_nodes=True
        mat.diffuse_color=(*color,1)
        tree=mat.node_tree
        shader=tree.nodes['Principled BSDF']
        def set_input(k,v):
            shader.inputs[k].default_value=v
        set_input('Base Color',(*color,1))
        set_input('Metallic',metal)
        set_input('Roughness',rough)
        set_input('Coat Weight',coat)
        set_input('Coat Roughness',.10)
        if texture:
            image=tree.nodes.new('ShaderNodeTexImage')
            image.location=(-520,270)
            image.image=bpy.data.images.load(str((src/texture).resolve()))
            image.image.pack()
            image.image.filepath='//'+texture
            tree.links.new(image.outputs['Color'],shader.inputs['Base Color'])
        return mat
    cap=coating('Obsidian',lacquer,.024,.173,.56)
    ivory=coating('Ivory cream',shell,.022,.188,.5)
    jade=coating('Fir black',(.059,.226,.14),.03,.206,.53,'fir-black.webp')
    honey=coating('Moss glass',(.54,.37,.096),.03,.192,.6,'moss-glass.webp')
    # Keep the 2nd pair selectable even if neither slot has been switched yet.
    for option in [ivory,honey]:
        option.use_fake_user=True
    gold=coating('18k',(.908,.587,.227),.985,.16,.08)
    stamp=coating('Nib',(.989,.689,.304),.984,.118,.048)
    penTip=coating('Tipping alloy',(.69,.73,.78),.974,.165)
    ebonite=coating('Vulcanite',(.009,.008,.009),.0,.337,.13)
    nacre=coating('Inlaid pearl',(.919,.912,.847),.048,.214,.56)
    ink=coating('Channel',(.004,.038,.048),.04,.113,.62)
    chart={'GoldTrim':gold,'Trim':gold,'TippingAlloy':penTip,'CrownIvory':nacre,
           'NibGold':stamp,'CapResin':cap,'Enamel':cap,'Ebonite':ebonite,'Reservoir':ink}
    for original in master.objects:
        if not (original.name.startswith('Classic') or
                original.name in ('Finned feed','InkMeniscus','TwinBand0','TwinBand1','Spigot','CouplingThread')):
            continue
        if original.name.startswith(('Classic stub','Classic naginata')):
            continue
        ob=original.copy()
        ob.name='Display • '+original.name
        pen.objects.link(ob)
        for slot in ob.material_slots:
            old=slot.material.name.split('.')[0]
            slot.link='OBJECT'
            slot.material=jade if original.name=='ClassicBarrel' else chart[old]
        # The mobile stock is final geometry. Keep the separate sculpting
        # modifiers on the master for editing, not on this fidelity proof.
        ob.modifiers.clear()
    mat=coating('Slate',(.023,.038,.043),.0,.55)
    plane=bpy.data.meshes.new('Slate')
    plane.from_pydata([(-.72,-.72,0),(.72,-.72,0),(.72,.72,0),(-.72,.72,0)],[],[(0,1,2,3)])
    base=bpy.data.objects.new('Display • ground',plane)
    base.location=(.08,0,-.00737)
    plane.materials.append(mat)
    stage.objects.link(base)
    def point(ob,to,roll):
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=(Vector(to)*.001-ob.location).to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(roll))
    def box(label,xyz,size,watts,rgb,target=(80,0,0),roll=0):
        lamp=bpy.data.lights.new(label,'AREA')
        lamp.shape='RECTANGLE'
        lamp.energy=watts
        lamp.color=rgb
        lamp.size= size[0]*.001
        lamp.size_y=size[1]*.001
        light=bpy.data.objects.new(label,lamp)
        light.location=Vector(xyz)*.001
        stage.objects.link(light)
        point(light,target,roll)
    box('Key • porcelain',(55,-49,104),(252,43),.215,(1,.943,.853))
    box('Rim • narrow',(91,81,63),(232,12),.174,(.86,.925,1))
    box('Edge • dark side',(80,-80,8),(187,4.7),.059,(1,.829,.601))
    box('Bounce • tip',(-53,13,34),(73,47),.066,(.9,.96,1),(7,0,.25))
    box('Bounce • finial',(207,21,35),(61,37),.058,(1,.957,.88),(152,0,2))
    def camera(label,target,offset,span,roll=0):
        lens=bpy.data.cameras.new(label)
        lens.type='ORTHO'
        lens.ortho_scale=span*.001
        lens.clip_start=.0001
        lens.clip_end=2.
        view=bpy.data.objects.new(label,lens)
        views.objects.link(view)
        view.location=(Vector(target)+Vector(offset))*.001
        point(view,target,roll)
        return view
    rig.camera=camera('01 • Stationery',(83.4,0,0),(0,-44,134),174,-22)
    camera('02 • Nib',(10,0,1),(-11,-45,103),24,23)
    camera('03 • Clip',(138,0,4.7),(0,-66,98),62,-17)
    camera('04 • Finial',(158,0,0),(107,-17,49),24,-12)
    camera('05 • Laminate',(77,0,0),(0,-33,125),79,-16)
    camera('06 • Shoulder',(10,0,.1),(-3,-133,17),22,-17)
    bpy.data.texts['START HERE'].write(
        '\n切换到 Ultra • 02 Lightbox 可渲染一套独立布光的经典装配。网格与工程场景关联。\n'
        '在该场景中更换物体级材质即可切换至 Ivory cream / Moss glass。相机按编号排列。\n'
        '此场景用于检查外形与高光。运行时合成的刻字、印章、笔舌补托和图案以客户端为准。\n')
