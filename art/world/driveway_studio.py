"""Studio floor and soft reflections for the isometric driveway views."""

import bpy


def floor(collection):
    # The front plinth and the canal have different base elevations.
    profile = [(-150,-.355), (9.8,-.355), (17.8,-1.52), (150,-1.52)]
    vertices = [(x,y,z) for y,z in profile for x in (-150,150)]
    mesh = bpy.data.meshes.new('Sweep beneath the property')
    mesh.from_pydata(vertices,[],[(i,i+1,i+3,i+2) for i in (0,2,4)])
    obj = bpy.data.objects.new('Studio floor',mesh)
    collection.objects.link(obj)
    mat = bpy.data.materials.new('Black satin floor')
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (.001,.0012,.0014,1)
    shader.inputs['Roughness'].default_value = .29
    shader.inputs['Metallic'].default_value = .23
    shader.inputs['Specular IOR Level'].default_value = .14
    mesh.materials.append(mat)


def driveway_lights(studio, property_model, vehicle, rig, light):
    # The large studio lamps illuminate the miniature. Only the practical lamps
    # should leave visible pools of light on the surrounding black floor.
    receivers = bpy.data.collections.new('Studio light receivers')
    receivers.children.link(property_model)
    receivers.children.link(vehicle)
    fill = light(studio,rig,'Street bounce','AREA',(-14,-8,8),(1,.88,.78),
                 930,435,8,(-3,3,2.7))
    fill.specular_factor = .1
    flank = light(studio,rig,'Garage bounce','AREA',(-15,4.3,5.7),(1,.82,.72),
                  645,580,5.4,(-6,5,2.3))
    flank.specular_factor = .08
    for name in ('Late sun','Sky fill','Canal rim','Slate and foliage rim','Pergola skylight',
                 'Street bounce','Garage bounce','Canal reflected fill'):
        bpy.data.objects[name].light_linking.receiver_collection = receivers
    # Long sources reflect along the door and bonnet curvature in the dark diorama.
    # Link them to the vehicle so the practical garden lights retain their pools.
    for name,pos,day,evening,width,height,colour in [
        ('Car skylight',(-11.8,-.5,5.4),150,41,1.35,5.8,(.80,.89,1)),
        ('Car front bounce',(-6.25,-6.05,2.15),56,14,4.4,1.15,(.92,.95,1)),
    ]:
        data = light(studio,rig,name,'AREA',pos,colour,day,evening,width,(-5.95,-1.20,.65))
        data.shape = 'RECTANGLE'
        data.size_y = height
        bpy.data.objects[name].light_linking.receiver_collection = vehicle
    for i,x in enumerate((-.8,3.65)):
        pos = (x,-5.09,.14)
        data = light(studio,rig,f'Hedge grazer {i+1}','SPOT',pos,(1,.52,.19),0,45,.055,
                     (x,-4.59,.57))
        data.spot_size, data.spot_blend = 1.58, .78
