"""Performance trim fitted to the Highland in car-local metres (nose along -Y)."""

import math

import bmesh
import bpy
from mathutils.bvhtree import BVHTree


WHEELS = ((-1.482,.913), (1.391,.922))
AXLE_HEIGHT = .345


def finish(name, rgb, metal, roughness):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb,1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb,1)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = roughness
    return mat


class Parts:
    def __init__(self, name, materials):
        self.name, self.materials = name, materials
        self.vertices, self.faces, self.finishes = [], [], []

    def ring_surface(self, rings, mat, closed=False):
        """A sheet of quads between successive sections, optionally wrapped around."""
        count = len(rings[0])
        base = len(self.vertices)
        for ring in rings:
            self.vertices.extend(ring)
        for i in range(len(rings)-1):
            a = base+i*count
            for k in range(count if closed else count-1):
                j = (k+1)%count
                self.faces.append((a+k,a+j,a+count+j,a+count+k))
                self.finishes.append(mat)

    def mesh(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices,[],self.faces)
        for mat in self.materials:
            mesh.materials.append(mat)
        for face,index in zip(mesh.polygons,self.finishes):
            face.material_index = index
            face.use_smooth = True
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def replace_wheel_faces(car):
    mesh = car.data
    edit = bmesh.new()
    edit.from_mesh(mesh)
    dark = mesh.materials.find('Georimblurlfsub01Mtl')
    alloy = mesh.materials.find('Georimblurlfsub021Mtl')
    old = []
    for face in edit.faces:
        if face.material_index == alloy:
            old.append(face)
        elif face.material_index == dark:
            x,y,z = face.calc_center_median()
            if abs(x)>.868 and any(math.hypot(y-axle,z-AXLE_HEIGHT)<.277 for axle,_ in WHEELS):
                old.append(face)
    bmesh.ops.delete(edit,geom=old,context='FACES')
    # bmesh round trips can flatten authored split normals on the curved body.
    # Call this on the dark/wheel mesh parts before they are joined to the body.
    edit.to_mesh(mesh)
    edit.free()


def wheels(part):
    """Turned barrels, brushed rotors, split forged spokes and red brake calipers."""
    for side in (-1,1):
        for axle,outer in WHEELS:
            def wheel(radius, angle, depth):
                return (side*(outer+depth),axle+radius*math.sin(angle),
                        AXLE_HEIGHT+radius*math.cos(angle))

            def lathe(profile, mat, n=64):
                rings = [[wheel(r,2*math.pi*i/n,d) for i in range(n)] for r,d in profile]
                part.ring_surface(rings,mat,closed=True)

            lathe([(.252,-.15),(.262,-.15),(.266,.003),(.265,.009),
                   (.259,.013),(.253,.008),(.249,-.006),(.252,-.15)],0)
            lathe([(.062,-.045),(.210,-.045),(.210,-.056),(.062,-.056)],1)
            for r in (.185,.199):
                lathe([(r,-.0445),(r+.0012,-.0445)],0)
            # Curved caliper straddles the rotor on the trailing side of each front wheel.
            caliper = []
            for i in range(13):
                t = i/12
                angle = 1.02+t*.98
                taper = .85+.15*math.sin(math.pi*t)
                caliper.append([wheel(r,angle,d) for r,d in
                                [(.164, -.064),(.165,-.031),(.176,-.022*taper),
                                 (.209,-.020*taper),(.224,-.029),(.222,-.074)]])
            part.ring_surface(caliper,2,closed=True)
            for k in range(10):
                angle = k*math.tau/10
                for branch in (-1,1):
                    sections = []
                    for radius,sweep,width,depth in [(.048,0,.135,.019),(.098,-.024,.108,.013),
                             (.153,-.066,.058,.001),(.209,-.135,.035,-.003),(.255,-.185,.028,.007)]:
                        spread = branch*.086*max(0,(radius-.112)/.143)
                        a = angle+sweep+spread
                        sections.append([wheel(radius,a-width,depth-.011),wheel(radius,a-width,depth),
                                         wheel(radius,a+.1*width,depth+.0045),
                                         wheel(radius,a+width,depth-.002),wheel(radius,a+width,depth-.014)])
                    part.ring_surface(sections,0,closed=True)
            lathe([(.001,.026),(.048,.026),(.06,.017),(.061,.004)],0)
            for k in range(5):
                a=k*math.tau/5
                centre=wheel(.039,a,.027)
                rings=[]
                for d,r in ((0,.006),(.003,.006),(.004,.0048)):
                    rings.append([(centre[0]+side*d,centre[1]+r*math.sin(j*math.tau/6),
                                   centre[2]+r*math.cos(j*math.tau/6)) for j in range(6)])
                part.ring_surface(rings,1,closed=True)


def skin(obj):
    return BVHTree.FromPolygons([v.co for v in obj.data.vertices],
                                [list(f.vertices) for f in obj.data.polygons])


def bumper_and_lip(part, body):
    for sign in (-1,1):
        def on_bumper(x,z,proud):
            point = body.ray_cast((sign*x,-3,z),(0,1,0),1.35)[0]
            if point is None:
                raise ValueError(f'Missing bumper surface at {(x,z)}')
            return (point.x,point.y-proud,point.z)

        # Each cheek has a narrow opening at the top and a tapered vertical return.
        sections=[]
        for z,inner,outer in [(.183,.760,.775),(.224,.790,.812),(.30,.800,.831),
                             (.371,.792,.845),(.414,.759,.845),(.442,.662,.835),(.451,.650,.823)]:
            sections.append([on_bumper(inner,z,.003),on_bumper(inner+.18*(outer-inner),z,.010),
                             on_bumper(outer-.15*(outer-inner),z,.012),on_bumper(outer,z,.024)])
        part.ring_surface(sections,3)
        # The chin spoiler follows the nose and turns upward beneath each corner intake.
        sections=[]
        for i in range(36):
            x=.844*i/35
            z=.206-.017*math.sin(math.pi*i/35)+.013*(i/35)**4
            top=on_bumper(x,z,.004)
            sections.append([(top[0],top[1]+.022,top[2]),top,
                             (top[0],top[1]-.058,top[2]-.035),(top[0],top[1]-.052,top[2]-.047),
                             (top[0],top[1]+.064,top[2]-.054)])
        part.ring_surface(sections,3)

    sections=[]
    for i in range(61):
        x=(i/30-1)*.693
        tip=abs(x/.693)
        y=2.255-.30*tip**2
        # Find the real trunk height at each side of the compound curve.
        point=body.ray_cast((x,y,1.5),(0,0,-1),.75)[0]
        if point is None:
            raise ValueError(f'Missing boot lid at {(x,y)}')
        lift=(1-tip**4)*.043+.009
        sections.append([(x,y-.085,point.z+.020),(x,y-.04,point.z+lift),
                         (x,y+.026,point.z+lift+.012),(x,y+.032,point.z+lift-.001),
                         (x,y-.026,point.z+.005)])
    part.ring_surface(sections,3,closed=True)


def headlamps(part, lens, clear):
    """Fit a tapering running-light strip to each existing swept lens surface."""
    polys=[f for f in lens.data.polygons if f.center.y < -1.7 and .55 < f.center.z < .74]
    mesh = lens.data
    mesh.materials.append(clear)
    for f in polys:
        f.material_index=len(mesh.materials)-1
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[list(f.vertices) for f in polys])
    for sign in (-1,1):
        sections=[]
        for i in range(51):
            u=i/50
            x=sign*(.465+.371*u)
            ys=[]
            for f in polys:
                if f.center.x*sign<0:
                    continue
                verts=[mesh.vertices[j].co for j in f.vertices]
                for a,b in zip(verts,verts[1:]+verts[:1]):
                    if min(a.x,b.x)<x<max(a.x,b.x):
                        ys.append(a.y+(b.y-a.y)*(x-a.x)/(b.x-a.x))
            if not ys:
                continue
            front,back=min(ys),max(ys)
            strip=[]
            for v in (.70,.70+.20*math.sin(math.pi*u)**.55):
                y=front+(back-front)*v
                point=tree.ray_cast((x,y,1),(0,0,-1),.5)[0]
                if point is not None:
                    strip.append((x,y,point.z+.0013))
            if len(strip)==2:
                sections.append(strip)
        part.ring_surface(sections,4)


def performance_trim(panels):
    by_finish={obj.data.materials[0].name:obj for obj in panels}
    for name in ('Georimblurlfsub01Mtl','Georimblurlfsub021Mtl'):
        for obj in panels:
            if obj.data.materials[0].name==name:
                replace_wheel_faces(obj)
    graphite=finish('Forged graphite alloy',(.063,.070,.079),.78,.27)
    rotor=finish('Brushed brake steel',(.23,.24,.25),.84,.35)
    caliper=finish('Red powder-coated calipers',(.48,.008,.008),.30,.26)
    trim=finish('Satin carbon and aero trim',(.018,.021,.024),.32,.32)
    diode=finish('Running-light diffuser',(.81,.90,.99),.14,.21)
    led=diode.node_tree.nodes['Principled BSDF'].inputs
    led['Emission Color'].default_value=(.78,.89,1,1)
    led['Emission Strength'].default_value=2.6
    clear=finish('Clear headlamp cover',(.62,.72,.8),.02,.075)
    clear.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.16
    part=Parts('Performance equipment',[graphite,rotor,caliper,trim,diode])
    wheels(part)
    bumper_and_lip(part,skin(by_finish['Geohoodsub00021Mtl']))
    headlamps(part,by_finish['Geodoorr2sub31Mtl'],clear)
    return part.mesh()
