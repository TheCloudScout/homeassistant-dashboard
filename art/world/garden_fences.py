"""Timber neighbour fences and the jasmine growing from the jacuzzi to the dock."""

import math
import random

import geometry as g
from plot_layout import FENCE_LEFT, RIGHT
from tree_details import shoot
from waterfront import BANK

PATIO_FENCE = 'Patio boundary fence'
GARAGE_FENCE = 'Garage boundary fence'
VINE = 'Jasmine vine and leaves'
FLOWERS = 'Jasmine flowers'
PATIO_X = RIGHT - .085
PATIO_START = .52
GARAGE_START = g.gy+.065
DOCK_END = BANK-.08
JASMINE_START = 10.12
HEIGHT = 1.80
BOARD_TINTS = ('B2A38E','AFA18B','B8AD99','A79C86','B2A693','B7A58C')
LEAF_TINTS = ('55713E','617E46','769051','819959','5F8047','90A266')
PETALS = ('F6F2DB','F3F2DE','FFFBEA','E9EBD8')


def timber_run(name, x, start, inside, rng):
    """Nine face boards per bay, with boards on the reverse overlapping the joints."""
    g.group(name)
    count = math.ceil((DOCK_END-start)/1.82)
    width = (DOCK_END-start)/count
    for i in range(count+1):
        y=start+width*i
        g.box(x-.060,y-.055,-.05,x+.060,y+.055,HEIGHT+.045,'54564E',2)
        # A small bevel cut into the timber cap sheds water.
        lower=[(x+u*.061,y+v*.056,HEIGHT+.044) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        upper=[(x+u*.045,y+v*.040,HEIGHT+.071) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        for j in range(4):
            k=(j+1)%4
            g.quad(lower[j],lower[k],upper[k],upper[j],2,'66685E')
        g.quad(*upper,2,'707168')
        if i==count:
            break
        a,b=y+.050,y+width-.050
        g.box(x-.046,a,-.025,x+.046,b,.15,'55584F',2)
        # Back boards cover the slots, so the fence gives privacy from either side.
        pitch=(HEIGHT-.135)/9
        for sign,n,bottom in ((-inside,9,.110),(inside,9,.135)):
            face=x+sign*.029
            for row in range(n):
                z=bottom+row*pitch
                h=pitch-.012 if sign==inside else pitch-.006
                g.box(face-.011,a,z,face+.011,b,z+h,rng.choice(BOARD_TINTS),2)
        for yy in (a+.105,b-.105):
            g.box(x-.014,yy-.017,.12,x+.014,yy+.017,HEIGHT-.025,'827B68',2)
            for row in range(9):
                z=.135+(row+.51)*pitch
                front=x+inside*.041
                g.beam((front,yy,z),(front+inside*.0025,yy,z),.0042,'716F64',0,6)


def leaf_depth(y,z):
    return (.137+.034*math.sin(3.9*y+2*z)+.027*math.cos(6.7*y-3.5*z)
            +.020*math.sin(10*y+7.3*z))


def crest(y):
    return HEIGHT+.105+.057*math.sin(4.5*y)+.034*math.cos(7.3*y)


def jasmine_leaf(p, side, angle, length, width, rng):
    """A folded, pointed oval, with its face turned away from the support."""
    x,y,z=p
    dy,dz=math.cos(angle),math.sin(angle)
    tilt=rng.uniform(-.005,.023)
    curl=rng.uniform(-.006,.005)
    colour=rng.choice(LEAF_TINTS)
    previous=None
    for t,w in ((.14,.47),(.32,.85),(.53,1.0),(.72,.80),(.88,.41)):
        arch=math.sin(math.pi*t)
        cy=y+length*t*dy-width*curl*10*arch*dz
        cz=z+length*t*dz-.006*t*t
        cx=x+side*(tilt*t+.006*arch)
        edge=width*w
        left=(cx,cy-edge*dz,cz+edge*dy)
        ridge=(cx+side*.0025*arch,cy,cz)
        right=(cx-side*.0015*arch,cy+edge*dz,cz-edge*dy)
        if previous is None:
            g.tri(p,left,ridge,4,colour)
            g.tri(p,ridge,right,4,colour)
        else:
            l,rib,r=previous
            g.quad(l,left,ridge,rib,4,colour)
            g.quad(rib,ridge,right,r,4,colour)
        previous=left,ridge,right
    end=(x+side*tilt,y+length*dy,z+length*dz-.006)
    l,rib,r=previous
    g.tri(l,end,rib,4,colour)
    g.tri(rib,end,r,4,colour)


def jasmine_flower(x,y,z,side,rng):
    # Five rounded pinwheel petals around a warm throat. Diameter is about 25 mm.
    angle=rng.uniform(0,math.tau)
    reach=rng.uniform(.011,.015)
    centre=(x,y,z)
    for k in range(5):
        a=angle+k*math.tau/5
        dy,dz=math.cos(a),math.sin(a)
        def point(u,v,h):
            return (x+side*h,y+reach*(u*dy-v*dz),z+reach*(u*dz+v*dy))
        outline=[point(u,v,h) for u,v,h in ((.32,-.13,.002),(.66,-.13,.003),
                 (.92,.01,.004),(1,.19,.0036),(.87,.33,.003),(.55,.29,.0027))]
        col=rng.choice(PETALS)
        for l,r in zip(outline,outline[1:]):
            g.tri(centre,l,r,0,col)
        g.tri((x+side*.0027,y,z),point(.13,-.08,.0026),point(.13,.14,.0026),0,'E5CE87')


def climbing_jasmine():
    rng=random.Random(9217)
    a,b=JASMINE_START,DOCK_END+.025
    # A recessed, irregular layer of shaded foliage fills the space between the shoots.
    # Both faces and the crown are modelled because the orbit also sees the neighbour's side.
    g.group(VINE)
    sections=math.ceil((b-a)/.13)
    rings=[]
    for i in range(sections+1):
        y=a+i*(b-a)/sections
        column=[]
        for side in (-1,1):
            face=[]
            for j in range(13):
                z=.07+(crest(y)-.07)*j/12
                depth=leaf_depth(y,z)+rng.uniform(-.015,.009)
                face.append((FENCE_LEFT+side*depth,y,z))
            column.append(face)
        rings.append(column)
    shade=('344D31','405939','395537','496041')
    for left,right in zip(rings,rings[1:]):
        for face,reverse in ((0,True),(1,False)):
            l,r=left[face],right[face]
            for j in range(12):
                quad=(l[j],r[j],r[j+1],l[j+1])
                g.quad(*(quad[::-1] if reverse else quad),5,rng.choice(shade))
        g.quad(left[0][-1],left[1][-1],right[1][-1],right[0][-1],5,rng.choice(shade))
    for ring in (rings[0],rings[-1]):
        for j in range(12):
            g.quad(ring[0][j],ring[0][j+1],ring[1][j+1],ring[1][j],5,rng.choice(shade))

    for side in (-1,1):
        for i in range(round((b-a)*23)):
            start=a+rng.random()*(b-a)
            phase=rng.random()*math.tau
            bend=rng.uniform(.09,.27)
            bottom=rng.uniform(.06,.64)
            top=crest(start)+rng.uniform(-.12,.06)
            pieces=math.ceil((top-bottom)/.065)
            last=None
            for j in range(pieces+1):
                t=j/pieces
                z=bottom+(top-bottom)*t
                y=min(b+.018,max(a-.018,start+bend*math.sin(t*5+phase)))
                x=FENCE_LEFT+side*(leaf_depth(y,z)+.023+.015*math.sin(t*9+phase))
                p=(x,y,z)
                if last is not None:
                    shoot(last,p,.0021,.0013,'727753',4)
                for direction in (-1,1):
                    jasmine_leaf(p,side,(0 if direction>0 else math.pi)+rng.uniform(-.8,.8),
                                 rng.uniform(.048,.080),rng.uniform(.013,.023),rng)
                last=p
        # Shorter sprays close the spaces between the long stems and break the top silhouette.
        for i in range(2600):
            y=rng.uniform(a,b)
            z=rng.uniform(.07,crest(y)+.025)
            x=FENCE_LEFT+side*(leaf_depth(y,z)+rng.uniform(.012,.049))
            jasmine_leaf((x,y,z),side,rng.uniform(0,math.tau),rng.uniform(.048,.086),
                         rng.uniform(.013,.023),rng)
    for i in range(1200):
        y=rng.uniform(a,b)
        x=FENCE_LEFT+rng.uniform(-.13,.13)
        jasmine_leaf((x,y,crest(y)+rng.uniform(-.016,.031)),rng.choice((-1,1)),
                     rng.uniform(0,math.tau),rng.uniform(.04,.077),rng.uniform(.012,.022),rng)
    g.group(FLOWERS)
    for side in (-1,1):
        for i in range(190):
            y=rng.uniform(a+.045,b-.045)
            z=rng.uniform(.19,crest(y)-.055)
            stem=(FENCE_LEFT+side*(leaf_depth(y,z)+.032),y,z-.015)
            for j in range(rng.randint(3,7)):
                yy=y+rng.uniform(-.038,.038)
                zz=z+rng.uniform(-.043,.043)
                x=FENCE_LEFT+side*(leaf_depth(yy,zz)+.084+rng.uniform(0,.012))
                shoot(stem,(x,yy,zz),.0014,.0009,'73804E',4,4)
                jasmine_flower(x,yy,zz,side,rng)


def garden_fences():
    rng=random.Random(4812)
    timber_run(PATIO_FENCE,PATIO_X,PATIO_START,-1,rng)
    timber_run(GARAGE_FENCE,FENCE_LEFT,GARAGE_START,1,rng)
    climbing_jasmine()


def finish_fence(obj):
    import bpy
    if obj.name in (PATIO_FENCE,GARAGE_FENCE):
        mat=bpy.data.materials.get('Weathered fence timber')
        if mat is None:
            mat=obj.data.materials[2].copy()
            mat.name='Weathered fence timber'
            tree=mat.node_tree
            image=next(n for n in tree.nodes if n.type=='TEX_IMAGE')
            paint=next(n for n in tree.nodes if n.type=='VERTEX_COLOR')
            sun=tree.nodes.new('ShaderNodeHueSaturation')
            sun.inputs['Saturation'].default_value=.20
            tree.links.new(image.outputs['Color'],sun.inputs['Color'])
            stain=next(n for n in tree.nodes if n.type=='MIX_RGB')
            tree.links.new(paint.outputs['Color'],stain.inputs[1])
            tree.links.new(sun.outputs['Color'],stain.inputs[2])
            stain.inputs[0].default_value=.38
        obj.data.materials[2]=mat
        bevel=obj.modifiers.new('Eased board edges','BEVEL')
        bevel.width=.002
        bevel.segments=2
    elif obj.name==VINE:
        leaf_mat=bpy.data.materials['Fresh spring foliage'].copy()
        leaf_mat.name='Jasmine leaf'
        surface=leaf_mat.node_tree.nodes['Principled BSDF']
        surface.inputs['Roughness'].default_value=.43
        surface.inputs['Coat Weight'].default_value=.15
        obj.data.materials[4]=leaf_mat
        for face in obj.data.polygons:
            face.use_smooth=face.material_index==4
        obj.data.materials[5]=bpy.data.materials['Clipped hedge interior']
    elif obj.name==FLOWERS:
        obj.data.materials[0]=bpy.data.materials['Pear petals and pollen']
