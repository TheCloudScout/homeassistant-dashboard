"""Bake wind-shaped snow onto the exposed surfaces of the saved house. Dimensions are metres."""

import argparse
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from winter_states import prepare

GROUND = ('Diorama foundation', 'Bank and lawn', 'ground and hardscape', 'Forecourt gravel',
          'Broad driveway slabs', 'Gate threshold and bin paving', 'Side passage gravel',
          'Street corner planting bed', 'Driveway planting bed', 'Rear fence planting bed',
          'Espalier planting bed', 'Garden terrace paving', 'Stone steps from lawn',
          'Continuous timber landing', 'Timber steps to water')
WOODWORK = ('Timber retaining caps','Patio boundary fence','Garage boundary fence',
            'Timber gate, left leaf','Timber gate, right leaf','gate','Woven reed screen',
            'side pergola','Pergola dining furniture','Kamado ceramic','Kamado stand and fittings',
            'Firewood rack','Weathering steel pear planters','Pear planter soil and uplights',
            'Canal lantern','veranda','Veranda frame and glass','Cube roof cassette and guide tracks',
            'Outdoor unit','Window sashes and brick reveals','Garden window frames and clear glazing',
            'Garage facade sconces','Driveway eave gutter','Pergola eave gutter','Garage scupper and downpipe')
ROOF = ('Overlapping roof tiles','driveway roof PV','opposite roof PV',
        'Garage roof and PV','Garage roof coping and ballast','Tiled verges and vent')
DOCK = ('Lounge cushions','Waterside furniture','Adirondack chair')
BINS = ('Kliko Blue','Kliko Orange','Kliko Green')
# These block snowfall to the interior and keep small lamps visible at the surface.
BLOCK = ('house','Street and driveway masonry','Garden and pergola-side masonry','garage permanent',
         'Garage doors and jambs','Deck marker lights','Canal water surface','Tesla',*DOCK,*BINS)
SHRUBS = ('Clipped street hedge','Jasmine vine and leaves','Driveway border foliage',
          'Rear fence border foliage','Front border grasses and lavender','Grasses beneath the pears',
          'Canal planting','Leaf sprays')
DOWN = (0,0,-1)


def noise(x,y,scale,seed):
    """Smooth, world-locked value noise independent of view and tessellation."""
    x,y = x*scale+.319*seed,y*scale+.713*seed
    ix,iy = np.floor(x),np.floor(y)
    u,v=x-ix,y-iy
    u,v=u*u*(3-2*u),v*v*(3-2*v)
    def sample(i,j):
        n=np.sin((ix+i)*127.1+(iy+j)*311.7+seed*79.7)*43758.5453
        return n-np.floor(n)
    return ((1-u)*sample(0,0)+u*sample(1,0))*(1-v)+((1-u)*sample(0,1)+u*sample(1,1))*v


def powder_material():
    mat=bpy.data.materials.new('Fresh snow, compressed grains')
    mat.diffuse_color=(.80,.87,.94,1)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    bs=nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(.82,.88,.94,1)
    bs.inputs['Roughness'].default_value=.79
    bs.inputs['Subsurface Weight'].default_value=.14
    bs.inputs['Subsurface Radius'].default_value=(.65,.83,1)
    bs.inputs['Subsurface Scale'].default_value=.042
    bs.inputs['IOR'].default_value=1.31
    coords=nodes.new('ShaderNodeNewGeometry')
    prev=None
    for scale,strength,distance in ((8,.19,.018),(240,.20,.0009)):
        grain=nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value=scale
        grain.inputs['Detail'].default_value=2.2
        links.new(coords.outputs['Position'],grain.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=strength
        bump.inputs['Distance'].default_value=distance
        links.new(grain.outputs['Fac'],bump.inputs['Height'])
        if prev:links.new(prev.outputs['Normal'],bump.inputs['Normal'])
        prev=bump
    links.new(prev.outputs['Normal'],bs.inputs['Normal'])
    # A thin skim transmits the underlying panel or glass colour at the snow line.
    attribute=nodes.new('ShaderNodeAttribute')
    attribute.attribute_name='Snow thickness'
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.0002
    ramp.color_ramp.elements[1].position=.013
    ramp.color_ramp.interpolation='EASE'
    links.new(attribute.outputs['Fac'],ramp.inputs['Fac'])
    dust=nodes.new('ShaderNodeBsdfTransparent')
    mix=nodes.new('ShaderNodeMixShader')
    links.new(ramp.outputs['Color'],mix.inputs[0])
    links.new(dust.outputs[0],mix.inputs[1])
    links.new(bs.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface'])
    tint=nodes.new('ShaderNodeValToRGB')
    tint.color_ramp.elements[0].color=(.68,.78,.88,1)
    tint.color_ramp.elements[1].color=(.90,.94,.98,1)
    snowfield=nodes.new('ShaderNodeTexNoise')
    snowfield.inputs['Scale'].default_value=2.7
    snowfield.inputs['Detail'].default_value=3.1
    links.new(coords.outputs['Position'],snowfield.inputs['Vector'])
    links.new(snowfield.outputs['Fac'],tint.inputs['Fac'])
    links.new(tint.outputs['Color'],bs.inputs['Base Color'])

    return mat


def grid(x0,x1,y0,y1,step):
    return np.meshgrid(np.arange(x0,x1+step*.5,step),np.arange(y0,y1+step*.5,step))


def top_surface(scene,names,x,y,finishes=None):
    """An orthographic precipitation pass. Only the highest hit receives snow."""
    height=np.full(x.shape,-100.0)
    slope=np.zeros_like(height)
    owner=np.full(x.shape,-1,dtype=np.int16)
    deps=bpy.context.evaluated_depsgraph_get()
    for i,name in enumerate(names):
        obj=scene.objects[name].evaluated_get(deps)
        if obj.hide_render: continue
        matrix=obj.matrix_world
        # The source mesh assemblies are in property space, with translations for movable items.
        if not matrix.to_3x3().is_identity: raise ValueError(f'Rotated snow receiver: {name}')
        dx,dy,dz=matrix.translation
        corners=np.array(obj.bound_box)
        xmin,ymin,zmin=corners.min(axis=0)
        xmax,ymax,zmax=corners.max(axis=0)
        cols=np.flatnonzero((x[0]>=xmin+dx)&(x[0]<=xmax+dx))
        rows=np.flatnonzero((y[:,0]>=ymin+dy)&(y[:,0]<=ymax+dy))
        cast=obj.ray_cast
        for row in rows:
            ly=y[row,0]-dy
            for col in cols:
                if height[row,col] > zmax+dz+.001:continue
                hit,pt,normal,face=cast((x[0,col]-dx,ly,zmax+.1),DOWN)
                if hit and pt.z+dz>=height[row,col]-.00005:
                    height[row,col]=pt.z+dz
                    slope[row,col]=abs(normal.z)
                    owner[row,col]=i
                    if finishes is not None:
                        finishes[row,col]=obj.data.polygons[face].material_index
    return height,slope,owner


def snow_mesh(collection,mat,name,x,y,height,depth,max_jump):
    """Join neighbouring snow samples, round their margins and close the exposed edges."""
    good=np.isfinite(depth) & (depth>.001)
    if not good.any():return None
    h=[height[:-1,:-1],height[:-1,1:],height[1:,1:],height[1:,:-1]]
    quads=(good[:-1,:-1]&good[:-1,1:]&good[1:,1:]&good[1:,:-1]
           &(np.maximum.reduce(h)-np.minimum.reduce(h)<max_jump))
    if not quads.any():return None
    row,col=np.nonzero(quads)
    base=row*x.shape[1]+col
    ids=np.column_stack([base,base+1,base+1+x.shape[1],base+x.shape[1]])
    points,indices=np.unique(ids,return_inverse=True)
    faces=indices.reshape(-1,4)
    # A feathered lip shows the thickness without a vertical edge all around the blanket.
    inset=quads.copy()
    softness=np.ones_like(quads,dtype=float)*.36
    for amount in (.29,.20,.15):
        pad=np.pad(inset,1)
        inset=(inset &pad[:-2,1:-1]&pad[2:,1:-1]&pad[1:-1,:-2]&pad[1:-1,2:])
        softness+=amount*inset
    edge_factor=np.zeros_like(depth)
    for rr,cc in ((0,0),(0,1),(1,0),(1,1)):
        edge_factor[rr:rr+quads.shape[0],cc:cc+quads.shape[1]]=np.maximum(
            edge_factor[rr:rr+quads.shape[0],cc:cc+quads.shape[1]],softness*quads)
    verts=np.column_stack([x.ravel()[points],y.ravel()[points],
                          (height+depth*edge_factor).ravel()[points]])
    # Find boundary edges in grid space (cell sides with no neighbouring cell).
    pad=np.pad(quads,1)
    edges=[]
    for a,b,neighbour in ((0,1,pad[:-2,1:-1]),(1,2,pad[1:-1,2:]),
                           (2,3,pad[2:,1:-1]),(3,0,pad[1:-1,:-2])):
        edges.append(faces[~neighbour[row,col]][:,[a,b]])
    edges=np.vstack(edges)
    boundary,lower=np.unique(edges,return_inverse=True)
    lower=lower.reshape(-1,2)+len(verts)
    skirt=verts[boundary].copy()
    skirt[:,2]=height.ravel()[points[boundary]]-.003
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(np.vstack([verts,skirt]).tolist(),[],
                     np.vstack([faces,np.column_stack([edges[:,1],edges[:,0],lower[:,0],lower[:,1]])]).tolist())
    mesh.materials.append(mat)
    thickness=(depth*edge_factor).ravel()[points].astype('f')
    mesh.attributes.new('Snow thickness','FLOAT','POINT').data.foreach_set(
        'value',np.concatenate([thickness,thickness[boundary]]))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),dtype=bool))
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    # Round the cut ends of sampled deposits, especially on thin window mouldings.
    relax=obj.modifiers.new('Soften drift margins','SMOOTH')
    relax.factor=.53
    relax.iterations=3 if name.startswith(('Snow on','Powder on')) else 2
    rounding=obj.modifiers.new('Rounded powder surface','SUBSURF')
    rounding.levels=rounding.render_levels=1
    return obj


def bare_branches(scene,collection,mat):
    for name in ('Wisteria hanging flowers','Wisteria compound leaves','Jasmine flowers','Lawn blades'):
        obj=scene.objects[name]
        obj.hide_render=obj.hide_viewport=True
    trees=[o for o in scene.objects if o.name.startswith(('Flowering pear ','Dock hornbeam ','Fence tree ','Garden hornbeam ')) or o.name=='Street corner tree']
    for obj in [*trees,scene.objects['Wisteria branches']]:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        if obj in trees:
            # The spring study keeps bark, leaves and blossom in separate material slots.
            bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index!=2],context='FACES')
        bm.to_mesh(obj.data)
        bm.free()
        # Real branches catch narrow, uninterrupted ridges even below the sample-grid spacing.
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.normal.z<.31],context='FACES')
        for v in bm.verts:
            p=v.co
            thickness=.008+.006*math.sin(1.7*p.x+2.2*p.y+.6*p.z)**2
            v.co+=Vector((v.normal.x*.005,v.normal.y*.005,thickness))
        data=bpy.data.meshes.new('Rime on '+obj.name)
        bm.to_mesh(data)
        bm.free()
        data.materials.append(mat)
        data.attributes.new('Snow thickness','FLOAT','POINT').data.foreach_set(
            'value',np.full(len(data.vertices),.018,dtype='f'))
        data.polygons.foreach_set('material_index',np.zeros(len(data.polygons),dtype=np.int32))
        for p in data.polygons:p.use_smooth=True
        ridge=bpy.data.objects.new(data.name,data)
        collection.objects.link(ridge)
        ridge.matrix_world=obj.matrix_world.copy()


def settle(scene,col,mat):
    names=(*GROUND,*WOODWORK,*ROOF,*BLOCK)
    step=.039
    x,y=grid(-10.10,6.04,-4.95,21.98,step)
    z,n,owner=top_surface(scene,names,x,y)
    index={name:i for i,name in enumerate(names)}
    def is_a(group):
        return np.isin(owner,[index[t] for t in group])
    big=noise(x,y,.70,3)
    small=noise(x,y,3.8,14)
    breeze=noise(x*.65+y*.55,y,.47,8)
    depth=np.where(is_a(GROUND),.038+.055*big+.023*breeze,.021+.032*big+.012*small)
    lawn=is_a(('Bank and lawn','ground and hardscape'))
    depth[lawn]+=.039
    # Snow builds into shallow drifts along the sheltered sides of the lawn.
    lee=(.070*np.exp(-((x+9.56)/.55)**2)+.052*np.exp(-((x-5.22)/.63)**2)
         +.045*np.exp(-((y-12.77)/.68)**2))
    ribbons=.027*noise(x*.74+y*.22, y*2.7,.73,41)+.016*noise(x*.6,y*2.9,1.1,29)
    depth[lawn]+=(lee+ribbons)[lawn]
    paved=is_a(('Broad driveway slabs','Forecourt gravel'))
    # Shallow, softened tyre impressions in the older snow below the fresh dusting.
    track=np.minimum(abs(x+6.85),abs(x+5.05))
    ruts=np.exp(-(track/.114)**2)*np.clip((-1.65-y)*3,0,1)
    depth[paved]*=(1-.84*ruts[paved])
    panels=is_a(('driveway roof PV','opposite roof PV'))
    main=is_a(('Overlapping roof tiles','driveway roof PV','opposite roof PV','Tiled verges and vent'))
    # Wind scours patches of smooth PV glass. Snow holds longer near the lower frame.
    ridge=noise(x*.65+y*.09,y*1.05,1.14,31)
    ridge2=noise(x,y,5.1,17)
    depth[main]=(.055+.055*big+.012*small)[main]
    glazed=np.clip((.68*ridge+.20*ridge2+.12*noise(x,y,15,51)-.415)/.27,0,1)
    depth[panels]*=glazed[panels]
    garage=is_a(('Garage roof and PV','Garage roof coping and ballast'))
    depth[garage]=(.044+.051*breeze+.022*small)[garage]
    depth[is_a(BLOCK) | (owner<0)]=0
    depth[(n<.39)&~main]=0
    # Raised solar cell traces share a roof with the panels and occasionally return
    # a vertical edge normal. The steep tiled roof itself has a consistent snow bed.
    snow_mesh(col,mat,'Settled snow on the grounds and architecture',x,y,z,depth,.115)
    for group,spacing in [(DOCK,.019),(('Tesla',),.010),*(( (name,),.023) for name in BINS)]:
        corners=[o.matrix_world@Vector(p) for name in group for o in [scene.objects[name]] for p in o.bound_box]
        x,y=grid(min(p.x for p in corners)-spacing,max(p.x for p in corners)+spacing,
                 min(p.y for p in corners)-spacing,max(p.y for p in corners)+spacing,spacing)
        finishes=np.full(x.shape,-1,dtype=np.int16) if group==('Tesla',) else None
        z,n,owner=top_surface(scene,group,x,y,finishes)
        mass=noise(x,y,1.35,5)
        grain=noise(x,y,5.1,62)
        if group==('Tesla',):
            # Thin at the margins of the bonnet and roof; gravity clears the side glazing.
            retention=np.clip((n-.51)/.39,0,1)
            depth=(.023+.048*mass+.012*grain)*retention
            cx,cy=x+5.95,y+1.20
            glass_slot=scene.objects['Tesla'].data.materials.find('Geoextwindow0021Mtl')
            windshield=(finishes==glass_slot)&(cy<-.12)
            # The film slides down to the actual cowl. Its receding edge follows
            # the glass and meets the A-pillars rather than leaving an isolated hole.
            snowline=-.69+.38*cx+.23*(mass-.5)+.22*(grain-.5)+.075*(noise(x,y,15,19)-.5)
            upper=np.clip((cy-snowline+.065)/.15,0,1)
            depth[windshield]*=upper[windshield]
            glazing_side=(abs(cx)>.64)&(abs(cx)<.91)&(cy>-1.10)&(cy<1.38)
            depth[glazing_side]*=np.clip((z-.88)/.17,0,1)[glazing_side]
            nose=(cy< -1.48)
            depth[nose]*=np.clip((n-.60)/.32,0,1)[nose]
            depth[(z<.55)|(owner<0)]=0
        else:
            depth=(.025+.047*mass+.011*grain)*np.clip((n-.40)/.42,0,1)
        depth[owner<0]=0
        obj=snow_mesh(col,mat,'Snow on '+group[0],x,y,z,depth,.070)
        if len(group)==1 and obj:
            parent=scene.objects[group[0]]
            obj.parent=parent
            obj.matrix_parent_inverse=parent.matrix_world.inverted()
            if group==('Tesla',):
                rig=scene.objects['House settings']
                for prop in ('hide_render','hide_viewport'):
                    d=obj.driver_add(prop).driver
                    v=d.variables.new()
                    v.name='home'
                    v.targets[0].id=rig
                    v.targets[0].data_path='["Tesla at home"]'
                    d.expression='not home'


def dormant_borders(scene):
    for name in SHRUBS:
        mesh=scene.objects[name].data
        paint=mesh.color_attributes.get('Paint')
        if not paint: continue
        colour=np.empty((len(paint.data),4),dtype='f')
        paint.data.foreach_get('color_srgb',colour.ravel())
        rgb=colour[:,:3]
        red,green,blue=rgb.T
        leaf=(green>red*.94)&(green>blue*1.14)
        # Evergreens stay green; dormant grasses have straw-coloured blades and seedheads.
        grass=name in ('Front border grasses and lavender','Grasses beneath the pears','Canal planting')
        multiplier=np.array((1.12,.99,.73) if grass else (.85,.91,.85))
        luminance=rgb[leaf]@np.array((.28,.56,.16))
        rgb[leaf]=np.clip((.46*rgb[leaf]+.54*luminance[:,None])*multiplier,0,1)
        if grass:
            seed=(blue>green*1.035)&(red>green*1.02)
            value=.24+.39*green[seed]
            rgb[seed]=value[:,None]*np.array((1.06,.96,.80))
        paint.data.foreach_set('color_srgb',colour.ravel())


def shrub_snow(scene,col,mat):
    # Snow bridges small gaps in the dense hedge and mixed border, while loose
    # grass plumes carry separate clumps. The canal water and lantern glass stay open.
    for name in SHRUBS:
        obj=scene.objects[name]
        corners=np.array(obj.bound_box)
        lo,hi=corners.min(axis=0),corners.max(axis=0)
        spacing=.052 if name=='Leaf sprays' else .034
        x,y=grid(lo[0]-.05,hi[0]+.05,lo[1]-.05,hi[1]+.05,spacing)
        z,n,owner=top_surface(scene,(name,),x,y)
        valid=owner>=0
        # Form a continuous, slightly overhanging pillow over dense foliage.
        # A high neighbourhood percentile ignores low leaves seen through pinholes.
        dense=name in ('Clipped street hedge','Jasmine vine and leaves')
        if name=='Clipped street hedge':
            valid &= z>.48
        z[~valid]=-100
        pad=np.pad(z,2,constant_values=-100.)
        nearby=np.stack([pad[2+dy:2+dy+z.shape[0],2+dx:2+dx+z.shape[1]]
                         for dx in range(-2,3) for dy in range(-2,3) if dx*dx+dy*dy<=5])
        count=(nearby>-50).sum(axis=0)
        envelope=np.sort(nearby,axis=0)[-3]
        valid=(valid|(count>=8)) & (count>=3)
        if name=='Clipped street hedge':valid &= envelope>.50
        z=np.where(valid,np.maximum(z-.015,envelope),0.)
        # Filter height only across the surface itself, never towards the soil below.
        for _ in range(4 if dense else 2):
            pad=np.pad(z,1,mode='edge')
            known=np.pad(valid,1)
            total=4*z.copy()
            weights=4*np.ones_like(z)
            for dx,dy in ((0,-1),(0,1),(-1,0),(1,0)):
                area=np.s_[1+dy:1+dy+z.shape[0],1+dx:1+dx+z.shape[1]]
                total+=pad[area]*known[area]
                weights+=known[area]
            z=total/weights
        depth=.046+.040*noise(x,y,2.4,27)+.013*noise(x,y,7.1,35)
        depth[~valid]=0
        snow_mesh(col,mat,'Powder on '+name,x,y,z,depth,.185)


def winter_light(scene):
    # A cool sky fills the shadows; the existing practical lamps provide warmth at night.
    for name,colour,day,night in (
            ('Late sun',(1,.90,.77),3380,140),('Sky fill',(.64,.79,1),2350,190),
            ('Canal rim',(.81,.88,1),1750,130),('Slate and foliage rim',(.72,.83,1),880,140),
            ('Street bounce',(.81,.88,1),630,175),('Garage bounce',(.82,.89,1),565,220)):
        data=scene.objects[name].data
        data.color=colour
        driver=data.animation_data.drivers.find('energy').driver
        driver.expression=f'{day}+value*({night}-{day})'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.output.resolve()==Path(bpy.data.filepath).resolve():
        parser.error('Choose a separate winter scene file.')
    scene=bpy.context.scene
    col=bpy.data.collections.new('Winter snowfall')
    scene.collection.children.link(col)
    # Include the snow in the same daylight and sky lighting as the property.
    if 'Studio light receivers' in bpy.data.collections:
        bpy.data.collections['Studio light receivers'].children.link(col)
    mat=powder_material()
    bare_branches(scene,col,mat)
    dormant_borders(scene)
    bpy.context.view_layer.update()
    settle(scene,col,mat)
    shrub_snow(scene,col,mat)
    winter_light(scene)
    prepare(scene)
    scene['Season']='Winter'
    rig=scene.objects['House settings']
    rig['Evening']=False
    rig.update_tag()
    scene.frame_set(scene.frame_start)
    scene.camera=next(c for c in scene.objects if c.get('Viewpoint')=='main-overview')
    bpy.context.preferences.filepaths.save_version=0
    args.output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
    print('Saved winter scene with',len(col.objects),'snow meshes',flush=True)

if __name__=='__main__':
    main()
