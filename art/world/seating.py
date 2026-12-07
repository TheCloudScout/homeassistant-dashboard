"""Outdoor furniture modelled in metres from the canal and pergola artwork."""

import math
import random

import geometry as g


class Frame:
    """Furniture coordinates, with +Y pointing toward the front of a chair."""

    def __init__(self, x, y, z, angle=0):
        self.x, self.y, self.z = x, y, z
        self.c = math.cos(math.radians(angle))
        self.s = math.sin(math.radians(angle))

    def point(self, x, y, z):
        return self.x+x*self.c-y*self.s, self.y+x*self.s+y*self.c, self.z+z

    def beam(self, a, b, radius, colour, material=0, segments=6, tip=None):
        g.beam(self.point(*a), self.point(*b), radius, colour, material, segments, tip)

    def plate(self, corners, offset, colour, material=0):
        # Corners wind counterclockwise when looking down onto the exposed face.
        top = [self.point(*p) for p in corners]
        bottom = [self.point(*(v+d for v,d in zip(p,offset))) for p in corners]
        g.quad(*top, material, colour)
        g.quad(*reversed(bottom), material, colour)
        for i in range(4):
            j = (i+1) % 4
            g.quad(top[i],bottom[i],bottom[j],top[j], material, colour)

    def box(self, x1, y1, z1, x2, y2, z2, colour, material=0):
        self.plate([(x1,y1,z2),(x2,y1,z2),(x2,y2,z2),(x1,y2,z2)],
                   (0,0,z1-z2), colour, material)


def cushion(frame, center, size, colour, *, upright=False, lean=0, roll=0):
    """A padded, rounded rectangle. The welt traces the sewn face of each cushion."""
    w,d,h = size
    cx,cy,cz = center
    ax,ay,thick = (w/2,h/2,d/2) if upright else (w/2,d/2,h/2)
    cr,sr = math.cos(roll),math.sin(roll)

    def point(u,v,t):
        if upright:
            a,b = u*cr-v*sr,u*sr+v*cr
            return frame.point(cx+a, cy+t-lean*b, cz+b)
        return frame.point(cx+u,cy+v,cz+t)

    def ring(scale, face):
        points = []
        for i in range(32):
            a = i*math.tau/32
            def rounded(n):
                return math.copysign(abs(n)**.40, n)
            points.append(point(ax*scale*rounded(math.cos(a)),
                                ay*scale*rounded(math.sin(a)),thick*face))
        # The upright face is in the XZ plane and its winding flips.
        return points[::-1] if upright else points

    rings = [ring(s,t) for s,t in ((.82,-.96),(.94,-.85),(.99,-.54),
                                   (1,0),(.99,.54),(.94,.85),(.82,.96))]
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            j = (i+1)%len(a)
            g.quad(a[i],a[j],b[j],b[i],14,colour)
    for cap,t in ((rings[0],-1),(rings[-1],1)):
        for i,p in enumerate(cap):
            q = cap[(i+1)%len(cap)]
            g.tri(point(0,0,t*thick), q if t<0 else p, p if t<0 else q, 14, colour)
    welt = ring(.965,.76)
    g.line(welt+welt[:1],.0035,colour,14,5)


def planter(frame, x, y, z, radius, height, *, flowers=False, colour='847E6D'):
    rng = random.Random(319)
    profile = [(0,.57),(.09,.70),(.34,.92),(.68,1),(.95,.91),(1,.87)]
    for (a,r),(b,s) in zip(profile,profile[1:]):
        frame.beam((x,y,z+height*a),(x,y,z+height*b),radius*r,colour,0,28,radius*s)
    frame.beam((x,y,z+height),(x,y,z+height+.002),radius*.76,'504738',6,24)
    for i in range(52):
        a = i*2.39996
        reach = radius*rng.uniform(.26,1.23)
        h = height+radius*(1.13-.51*reach/radius+rng.uniform(-.23,.32))
        dx,dy = math.cos(a),math.sin(a)
        tip = (x+dx*reach,y+dy*reach,z+h)
        stem = (x+.28*dx*reach,y+.28*dy*reach,z+height-.015)
        frame.beam(stem,tip,radius*.012,'647247',4,4)
        for j in (1,2,3):
            t = j/3.25
            px,py = stem[0]+(tip[0]-stem[0])*t,stem[1]+(tip[1]-stem[1])*t
            pz = stem[2]+(tip[2]-stem[2])*t
            lx,ly = math.cos(a+j*1.7),math.sin(a+j*1.7)
            length = radius*rng.uniform(.31,.55)
            side = length*.33
            leaf = rng.choice(('647C36','50682C','869844','71873B'))
            g.quad(frame.point(px,py,pz),frame.point(px+length*lx*.5-side*ly,
                   py+length*ly*.5+side*lx,pz+length*.45),
                   frame.point(px+length*lx,py+length*ly,pz+length*.67),
                   frame.point(px+length*lx*.5+side*ly,py+length*ly*.5-side*lx,pz+length*.38),4,leaf)
        if flowers and i%2==0:
            for j in range(5):
                theta=j*math.tau/5
                px,py,pz=frame.point(tip[0]+radius*.061*math.cos(theta),
                                     tip[1]+radius*.061*math.sin(theta),tip[2])
                g.oval(px,py,pz,radius*.064,radius*.061,radius*.034,'E6DEBD',4,6,3)


def sofa(x, side, deck):
    f = Frame(x,20.02,deck,90*side)
    white = 'E7E5DD'
    g.group('Waterside furniture')
    for u in (-1.003,1.003):
        for v in (-.422,.422):
            f.box(u-.023,v-.023,.012,u+.023,v+.023,.784,white)
        for j in range(8):
            z = .134+.083*j
            f.box(u-.024,-.447,z,u+.024,.447,z+.054,white)
        f.box(u-.029,-.449,.761,u+.029,.449,.791,white)
    for v in (-.422,.422):
        f.box(-1.006,v-.024,.188,1.006,v+.024,.251,white)
    for j in range(8):
        z=.135+.083*j
        f.box(-1.004,-.445,z,1.004,-.396,z+.054,white)
    f.box(-1.024,-.45,.762,1.024,-.393,.795,white)
    f.box(-.978,-.414,.210,.978,.421,.245,'C8C7BB')
    g.group('Lounge cushions')
    for u in (-.644,0,.644):
        cushion(f,(u,.027,.319),(.638,.783,.156),'C5BDAB')
        cushion(f,(u,-.258,.567),(.637,.214,.464),'BDB29F',upright=True,lean=.24)
    for u,col,roll in ((-.68,'B9A992',-.13),(-.18,'8A8277',.10),(.52,'9D9384',-.16)):
        cushion(f,(u,-.081,.521),(.323,.159,.330),col,upright=True,lean=.39,roll=roll)


def dock_chair(deck):
    g.group('Adirondack chair')
    f = Frame(-7.45,20.91,deck,-92)
    tones = ('A38969','AE9474','B59A79','9F8669','AE9474','AC9173','B49B7B')
    for s in (-1,1):
        x=s*.273
        f.box(x-.026,.216,.007,x+.026,.272,.634,'90775C',2)
        # One continuous side rail carries the raked seat back to the rear foot.
        f.plate([(x-.026,-.435,.036),(x+.026,-.435,.036),
                 (x+.026,.314,.455),(x-.026,.314,.455)],(0,.027,-.048),'9E8264',2)
        f.plate([(x-.064,-.291,.570),(x+.064,-.291,.570),
                 (x+.064,.355,.633),(x-.064,.355,.633)],(0,0,-.034),'AD9272',2)
    for j in range(7):
        y=-.201+j*.077
        z=.327+(y+.201)*.24
        f.plate([(-.255,y,z),(.255,y,z),(.255,y+.068,z+.016),
                 (-.255,y+.068,z+.016)],(0,0,-.024),tones[j],2)
        u=(j-3)*.071
        v=(j-3)*.088
        top=1.05-.105*(abs(j-3)/3)**1.5
        f.plate([(u-.032,-.203,.337),(u+.032,-.203,.337),(v+.039,-.511,top),
                 (v-.039,-.511,top)],(0,-.030,0),tones[j],2)
    f.box(-.306,-.448,.732,.306,-.414,.790,'927759',2)


def dock_access(deck, edge):
    g.group('Timber steps to water')
    f = Frame(-7.69,edge+.36,deck)
    for j in range(6):
        x=.185*j
        z=-.101*(j+1)
        for y in (-.355,-.065):
            f.box(x,y,z-.047,x+.19,y+.276,z,'9A846C' if j%2 else 'AA9276',2)
    for y in (-.329,.168):
        f.plate([(0,y,0),(.040,y,0),(1.146,y,-.612),(1.106,y,-.612)],
                (0,.045,-.066),'7E6A53',2)
    f.box(-.25,-.358,-.047,.025,.216,.002,'A58C70',2)
    f.box(-.18,.153,-.79,-.11,.22,.02,'856E53',2)

    g.group('Canal lantern')
    f = Frame(-8.34,20.97,deck,8)
    bronze='564937'
    f.box(-.113,-.102,.008,.113,.102,.040,bronze)
    f.box(-.102,-.092,.040,.102,.092,.058,'887152')
    for x in (-.092,.092):
        for y in (-.082,.082):
            f.box(x-.008,y-.008,.046,x+.008,y+.008,.267,bronze)
    f.box(-.108,-.098,.259,.108,.098,.278,bronze)
    for a,b in zip([(-.113,-.101),(.113,-.101),(.113,.101),(-.113,.101)],
                   [(.113,-.101),(.113,.101),(-.113,.101),(-.113,-.101)]):
        g.tri(f.point(*a,.277),f.point(*b,.277),f.point(0,0,.327),0,'726048')
    f.beam((0,0,.054),(0,0,.199),.047,'FFDC9D',9,16)
    f.beam((0,0,.321),(0,0,.344),.015,bronze,0,12)


def waterside_furniture(deck, edge):
    for x,side in ((-1.81,-1),(1.81,1)):
        sofa(x,side,deck)
    g.group('Waterside furniture')
    f=Frame(0,20.10,deck)
    white='E5E2D8'
    for x in (-.415,.415):
        for y in (-.33,.33):
            f.box(x-.023,y-.023,.008,x+.023,y+.023,.302,white)
        for z in (.075,.149,.223):
            f.box(x-.02,-.33,z,x+.02,.33,z+.039,white)
    for y in (-.333,.333):
        for z in (.075,.149,.223):
            f.box(-.414,y-.02,z,.414,y+.02,z+.039,white)
    for j in range(10):
        x=-.435+j*.087
        f.box(x,-.352,.266,x+.078,.352,.305,white)
    planter(f,0,0,.305,.103,.120)
    dock_chair(deck)
    dock_access(deck,edge)


def inside(row, x1, y1, z1, x2, y2, z2):
    xs,ys,zs=row[:9:3],row[1:9:3],row[2:9:3]
    tol=.00001
    return (min(xs)>=x1-tol and max(xs)<=x2+tol and min(ys)>=y1-tol
            and max(ys)<=y2+tol and min(zs)>=z1-tol and max(zs)<=z2+tol)


def cane_chair():
    g.group('Veranda lounge chair')
    f=Frame(1.36,11.39,.18,26)
    colours=('A38E71','AD987C','BAA789','A9977F')
    f.beam((0,0,.004),(0,0,.065),.291,'695A4B',0,36)
    for h,r,s in ((.058,.36,.94),(.115,.39,1),(.232,.38,1)):
        f.beam((0,0,h),(0,0,h+.098),r,'94806A',0,48,r*s)
    for i in range(12):
        z=.128+i*.016
        origin=[f.point(.402*math.sin(a*math.tau/48),.394*math.cos(a*math.tau/48),z)
                for a in range(48)]
        g.line(origin+origin[:1],.007,colours[i%4],0,5)

    def shell(a,t):
        # The armrest tips drop and open out at the front of the curved tub.
        b=(1-math.cos(a))/2
        r=.392+.059*t
        return r*math.sin(a),r*math.cos(a),.289+t*(.121+.431*b)
    angles=[math.radians(46+i*(360-92)/36) for i in range(37)]
    for i,(a,b) in enumerate(zip(angles,angles[1:])):
        g.quad(f.point(*shell(a,0)),f.point(*shell(a,1)),f.point(*shell(b,1)),
               f.point(*shell(b,0)),0,colours[i%4])
    for t in [i/14 for i in range(15)]:
        g.line([f.point(*shell(a,t)) for a in angles],.0065,colours[round(t*14)%4],0,5)
    for a in angles:
        f.beam(shell(a,0),shell(a,1),.006,'B6A18A',0,5)
    g.line([f.point(*shell(a,1)) for a in angles],.015,'AE9779',0,7)
    cushion(f,(0,.040,.357),(.778,.718,.164),'D0BFA5')
    cushion(f,(-.145,-.154,.551),(.42,.19,.41),'BAA58B',upright=True,lean=.40,roll=.16)
    cushion(f,(.156,-.12,.517),(.281,.157,.297),'A4947C',upright=True,lean=.43,roll=-.21)


def dining_chair(x,y,angle):
    f=Frame(x,y,.18,angle)
    for u in (-1,1):
        for v in (-1,1):
            f.beam((u*.185,v*.182,.008),(u*.139,v*.143,.420),.016,'534A40',0,8,.022)
    cushion(f,(0,0,.425),(.417,.406,.074),'A98561')
    for i in range(16):
        a,b=[math.radians(-72+j*144/16) for j in (i,i+1)]
        corners=[]
        for angle,height in ((b,.423),(a,.423),(a,.769),(b,.769)):
            hr=(height-.423)/.346
            xx=math.sin(angle)*(.219+.013*hr)
            yy=-math.cos(angle)*.186-.023-.055*hr
            zz=height-.057*hr*abs(math.sin(angle))**2
            corners.append((xx,yy,zz))
        f.plate(corners,(0,-.021,0),'A27E5B',0)


def veranda_furniture():
    # Replace only the original louvre slats and furniture inside the glazed room.
    old_louvres=g.rgb('5A6C6C')
    g.groups['veranda']=[r for r in g.groups['veranda'] if not (
        (r[9:12]==old_louvres and inside(r,-3,12.02,.23,3,12.14,2.32))
        or inside(r,-.91,10.94,.17,1.02,11.81,1.05))]
    old_colours={g.rgb(c) for c in ('BAA581','BDAC92','544939','8D734B','FBD99C')}
    g.groups['Veranda frame and glass']=[r for r in g.groups['Veranda frame and glass']
        if not (r[9:12] in old_colours and inside(r,-3.03,10.34,.17,-.99,11.26,1.65))]
    g.group('Sliding veranda louvres')
    # Park one 1.04 m panel against each corner post, leaving the centre open.
    for x in (-3.02,1.98):
        f=Frame(x,12.075,.183)
        for u in (0,.992):
            f.box(u,-.035,0,u+.048,.035,2.25,'343636')
        for z in (.012,2.178):
            f.box(0,-.035,z,1.04,.035,z+.063,'363B3A')
        for j in range(27):
            z=.069+j*.078
            f.plate([(.046,-.027,z+.037),(.995,-.027,z+.037),
                     (.995,.031,z),(.046,.031,z)],(0,0,-.018),'444745')

    cane_chair()
    g.group('Veranda reading table')
    f=Frame(2.50,10.52,.18)
    f.box(-.345,-.210,.633,.345,.210,.684,'99744F',2)
    for x in (-.303,.303):
        for y in (-.177,.177):
            f.box(x-.022,y-.022,0,x+.022,y+.022,.635,'796147',2)
    f.beam((0,0,.685),(0,0,.704),.093,'8A744E',0,20)
    f.beam((0,0,.703),(0,0,1.14),.014,'967E55',0,12)
    f.beam((0,0,1.044),(0,0,1.269),.136,'E5C490',9,28,.092)

    g.group('Veranda dining set')
    f=Frame(-1.73,11.00,.18)
    f.box(-.805,-.397,.700,.805,.397,.752,'B18C65',2)
    for x in (-.71,.71):
        for y in (-.309,.309):
            f.box(x-.029,y-.029,0,x+.029,y+.029,.707,'554B3D')
    for x in (-2.14,-1.32):
        dining_chair(x,10.448,0)
        dining_chair(x,11.552,180)
    dining_chair(-2.662,11.006,-86)
    dining_chair(-.798,11.007,87)
    planter(f,0,0,.752,.106,.129,flowers=True)


def pergola_furniture():
    wood_colours = {g.rgb(col) for col in ('D5A467','CA955F','DCAB70','AB7C4F','B98E62','A98059')}
    sprig_colours = {g.rgb(col) for col in ('B17C52','CF9B70','647248','759559')}

    def archived_furniture(r):
        if r[9:12] in sprig_colours:
            return inside(r,4.34,3.32,.915,4.78,3.76,1.42)
        if r[9:12]==g.rgb('A78059'):
            return all(abs(z-.9158)<.00001 for z in r[2:9:3])
        return r[12]==2 and r[9:12] in wood_colours and (
            inside(r,4.029,2.319,.829,4.950,5.311,.916)
            or inside(r,4.079,2.449,.071,4.906,5.186,.851)
            or inside(r,3.599,2.419,.073,3.934,5.191,.511)
            or inside(r,5.099,2.419,.073,5.434,5.191,.511))

    g.groups['side pergola']=[r for r in g.groups['side pergola'] if not archived_furniture(r)]
    g.groups['Pergola plants']=[r for r in g.groups['Pergola plants'] if not (
        inside(r,4.29,3.27,.85,4.84,3.82,1.44) or
        inside(r,3.14,2.19,.080,3.76,2.82,.71))]
    g.group('Pergola dining furniture')
    f=Frame(4.59,3.83,.076)
    # Five lengthwise planks finish against a full-width end cap above the square legs.
    for j,col in enumerate(('C29160','C79A69','BC8D5C','C49663','BB8B5A')):
        x=-.488+j*.196
        f.box(x,-1.406,.724,x+.191,1.406,.79,col,2)
    for y in (-1.50,1.406):
        f.box(-.489,y,.655,.489,y+.094,.790,'AD8055',2)
    for x in (-.489,.441):
        f.box(x,-1.407,.658,x+.048,1.406,.732,'9A704A',2)
    for x in (-.413,.413):
        for y in (-1.402,1.402):
            f.box(x-.071,y-.071,.003,x+.071,y+.071,.691,'A67B52',2)
    for side in (-1,1):
        x=.751*side
        for u,col in ((-.174,'BD9061'),(.004,'C19768')):
            f.box(x+u,-1.332,.396,x+u+.170,1.35,.476,col,2)
        for y in (-1.15,1.103):
            f.box(x-.091,y,.002,x+.091,y+.138,.404,'A77F56',2)
    # A short-backed bench closes the far end behind the head of the table.
    for y,col in ((-1.792,'BE9061'),(-1.643,'B98A5B')):
        f.box(-.764,y,.394,.764,y+.142,.462,col,2)
    for x in (-.685,.685):
        f.box(x-.054,-1.811,.002,x+.054,-1.705,.778,'A77A52',2)
        f.box(x-.052,-1.580,.002,x+.052,-1.508,.395,'A77A52',2)
    f.box(-.772,-1.823,.646,.772,-1.749,.791,'B58A5C',2)
    planter(f,0,-.253,.790,.162,.129,colour='837E6C')
    g.group('Pergola plants')
    planter(Frame(3.47,2.61,.076),0,0,0,.146,.217,flowers=True,colour='A79A84')


def furnished_terraces():
    veranda_furniture()
    pergola_furniture()
