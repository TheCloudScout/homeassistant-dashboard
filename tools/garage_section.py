"""Illustrate the exposed PV laminate, roofing and reinforced slab in the Energy still."""

import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

NATIVE_WIDTH = 752
SAMPLES = 4


def fracture_curve(anchors):
    """Sample a closed spline and chip its edge at a fixed architectural scale."""
    knots = np.array(anchors)
    rng = random.Random(1027)
    curve = []
    for i, b in enumerate(knots):
        a, c, d = (knots[(i+k) % len(knots)] for k in (-1, 1, 2))
        steps = max(3, round(np.linalg.norm(c-b)/1.8))
        for t in np.arange(steps)/steps:
            point = .5*(2*b+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)
            curve.append(point + (rng.uniform(-.72,.72), rng.uniform(-.62,.62)))
    return np.array(curve)


def garage_section(interior, projection, evening, snow_plate=None):
    """Return one registered RGBA layer. Pixels beyond its outer cut line have zero alpha."""
    width, height = interior.size
    native = np.array([NATIVE_WIDTH, height*NATIVE_WIDTH/width])
    edge = fracture_curve(np.array(projection['outline'])*native)
    origin = np.floor(edge.min(axis=0))-4
    extent = np.ceil(edge.max(axis=0))+4
    edge -= origin
    size = tuple(np.asarray((extent-origin)*SAMPLES, dtype=int))
    tangent = np.roll(edge,-1,axis=0)-np.roll(edge,1,axis=0)
    normal = np.column_stack((-tangent[:,1],tangent[:,0]))
    normal /= np.linalg.norm(normal,axis=1)[:,None]

    def outline(points):
        return [tuple(np.round(p*SAMPLES).astype(int)) for p in points]

    def mask(points):
        im = Image.new('L',size)
        ImageDraw.Draw(im).polygon(outline(points),fill=255)
        return np.asarray(im)>0

    def inset(distance):
        return edge + normal*np.asarray(distance).reshape(-1,1)

    panel_mask = Image.new('L',size)
    panel_draw = ImageDraw.Draw(panel_mask)
    for triangle in projection['panels']:
        panel_draw.polygon(outline(np.array(triangle)*native-origin),fill=255)
    panels = np.asarray(panel_mask)>0
    outside = mask(edge)
    # The far cut face is more visible from the saved overhead camera.
    depth = 4.0 + 4.7*np.maximum(0,normal[:,1]) + .85*normal[:,0]
    concrete_top = 2.25
    opening = mask(inset(depth+concrete_top))
    shadow_source = Image.fromarray((~opening).astype('uint8')*255)
    shadow = np.asarray(shadow_source.filter(ImageFilter.GaussianBlur(2.4*SAMPLES)))/255
    ratio = width/NATIVE_WIDTH
    box = tuple(round(v*ratio) for v in (*origin,*extent))
    room = interior.convert('RGB').crop(box).resize(size,Image.Resampling.BICUBIC)
    rgb = np.asarray(room,dtype=float)*(1-.44*shadow[:,:,None])
    rng = np.random.default_rng(42)
    noise = rng.normal(0,8,size=(size[1],size[0]))
    light = .65 if evening else 1.0

    def tint(region, colour, variation=0):
        colour = np.array(colour, dtype=float)*light
        rgb[region] = np.clip(colour + (noise[region]*variation)[:,None],0,255)

    # Draw the cut in order from the roof surface down to the interior soffit.
    tint(outside & ~opening, (83,82,75), .7)
    face_image = Image.new('RGB',size)
    face_draw = ImageDraw.Draw(face_image)
    upper = inset(concrete_top)
    lower = inset(depth+concrete_top-.6)
    for i in range(len(edge)):
        j = (i+1) % len(edge)
        # Directional light across the slab fracture, including individual facets.
        level = 103+25*normal[i,0]+17*normal[i,1]+rng.normal(0,5)
        colour = tuple(int(max(0,(level+v)*light)) for v in (9,6,0))
        face_draw.polygon(outline([upper[i],upper[j],lower[j],lower[i]]),fill=colour)
    face = np.asarray(face_image,dtype=float)
    aggregate = mask(upper) & ~mask(lower)
    rgb[aggregate] = np.clip(face[aggregate]+noise[aggregate,None]*.85,0,255)
    # Several aggregate sizes are visible against the cement paste.
    specks = Image.fromarray(np.uint8(np.clip(rgb,0,255)))
    gravel = ImageDraw.Draw(specks)
    ys,xs=np.where(aggregate)
    for k in rng.choice(len(xs),size=round(len(xs)*.03),replace=False):
        x,y=int(xs[k]),int(ys[k])
        shade = tuple(int(v) for v in np.clip(face[y,x]+rng.uniform(-33,34)*light,0,255))
        radius=rng.uniform(.22,.78)*SAMPLES
        gravel.polygon([(x-radius,y),(x-.3*radius,y-.7*radius),
                        (x+.8*radius,y-.35*radius),(x+radius,y+.6*radius)],fill=shade)
    rgb[aggregate] = np.asarray(specks)[aggregate]
    # The bare roof exposes felt and ballast. A sliced module additionally shows
    # cover glass, blue silicon, an encapsulant/backsheet and its aluminium edge.
    a,b,c,d,e = [mask(inset(x)) for x in (.47,.91,1.43,1.81,2.20)]
    tint(outside & ~a & panels,(145,170,174),.38)
    tint(a & ~b & panels,(40,57,79),.35)
    tint(b & ~c & panels,(74,96,123),.6)
    # Tinned copper interconnects are visible at intervals inside the blue cell layer.
    py,px = np.indices(panels.shape)
    bus = ((px/SAMPLES + origin[0])%9.8 < .8) | ((py/SAMPLES + origin[1])%12.2 < .42)
    tint(b & ~c & panels & bus,(177,151,108),.18)
    tint(c & ~d & panels,(165,166,154),.2)
    tint(d & ~e & panels,(36,39,40),.35)
    tint(outside & ~b & ~panels,(125,119,102),1.6)
    tint(b & ~e & ~panels,(52,50,45),.8)
    paint = Image.fromarray(np.uint8(np.clip(rgb,0,255)))
    pens=ImageDraw.Draw(paint)

    def stroke(p,q,colour,thickness):
        pens.line(outline([p,q]),fill=tuple(round(v*light) for v in colour),
                  width=max(1,round(thickness*SAMPLES)))

    # Parallel rods run into opposite sides of the break on a regular reinforcing grid.
    # Their exposed portions have a dark underside, ribbing and a small circular end.
    for axis,spacing in ((0,19.5),(1,20.5)):
        for i,p in enumerate(edge):
            q=edge[(i+1)%len(edge)]
            if int((p[axis]+origin[axis])/spacing)==int((q[axis]+origin[axis])/spacing):
                continue
            n=normal[i]
            direction=np.zeros(2)
            direction[1-axis]=np.sign(n[1-axis])
            if abs(n[1-axis])<.57:
                continue
            start=p+n*(concrete_top+depth[i]*.54)
            length=rng.uniform(3.2,8.4)
            end=start+direction*length
            side=np.array([-direction[1],direction[0]])
            stroke(start+(.3,1.1),end+(.5,1.2),(50,49,43),1.55)
            stroke(start,end,(66,59,48),1.45)
            stroke(start+side*.31,end+side*.31,(146,138,116),.58)
            for along in np.arange(1,length-.55,1.3):
                rib=start+along*direction
                stroke(rib-side*.56,rib+side*.56+.38*direction,(112,107,94),.40)
            tip=np.asarray(outline([end])[0])
            r=.66*SAMPLES
            pens.ellipse((*tuple(tip-r),*tuple(tip+r)),fill=tuple(round(v*light) for v in (154,150,137)))
    if snow_plate is not None:
        # The snow sits above the fractured glass and concrete. Sample its actual
        # roof colour so the rim takes the same local light as the closed plate.
        thickness = 1.65 + .55 * np.sin(.23 * edge[:, 0] + .16 * edge[:, 1])
        perimeter = mask(inset(-thickness)) | outside
        rim = perimeter & ~outside
        close = snow_plate.convert('RGB').crop(box).resize(size, Image.Resampling.BICUBIC)
        sampled = np.asarray(close, dtype=float)
        underlip = mask(inset(-.55)) & rim
        finish = np.array(paint)
        finish[rim] = np.clip(sampled[rim] * .95 + noise[rim, None] * .25, 0, 255)
        finish[underlip] = np.clip(sampled[underlip] * (.78, .81, .84), 0, 255)
        paint = Image.fromarray(finish)
        outside = perimeter
    layer=paint.convert('RGBA')
    layer.putalpha(Image.fromarray(outside.astype('uint8')*255))
    result=Image.new('RGBA',interior.size)
    result.paste(layer.resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS),box[:2])
    return result
