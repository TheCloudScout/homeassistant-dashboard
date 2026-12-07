"""Street and canal tree architecture in metres, with individual leaves and flower clusters."""

import math
import random

import geometry as g

FOLIAGE = 4
PETALS = ('F8F3E8', 'FFFFF5', 'E9E5D9', 'FFF8EC')


def offset(p, x=0, y=0, z=0):
    return (p[0]+x, p[1]+y, p[2]+z)


def between(a, b, t):
    return tuple(lo+(hi-lo)*t for lo, hi in zip(a, b))


def shoot(a, b, r, tip, color, sides=6, material=2):
    """An open-ended tapered twig. Neighbouring forks close its ends."""
    dx, dy, dz = (q-p for p, q in zip(a, b))
    horizontal = math.hypot(dx, dy)
    length = math.sqrt(horizontal**2 + dz**2)
    ux, uy = (-dy/horizontal, dx/horizontal) if horizontal > .00001 else (1, 0)
    vx, vy, vz = -uy*dz/length, ux*dz/length, (uy*dx - ux*dy)/length
    ring = []
    for i in range(sides):
        co, si = math.cos(math.tau*i/sides), math.sin(math.tau*i/sides)
        x, y, z = co*ux + si*vx, co*uy + si*vy, si*vz
        ring.append((offset(a, x*r, y*r, z*r), offset(b, x*tip, y*tip, z*tip)))
    for i, (p, q) in enumerate(ring):
        s, t = ring[(i+1) % sides]
        g.quad(p, s, t, q, material, color)


def leaf(p, yaw, length, width, rise, color, ridge=.003):
    """Fold the blade along its midrib, so a clipped surface still catches the sky."""
    co, si = math.cos(yaw), math.sin(yaw)
    mid = offset(p, length*.52*co, length*.52*si, rise*.54)
    left = offset(mid, -si*width, co*width)
    right = offset(mid, si*width, -co*width)
    spine = offset(mid, z=ridge)
    end = offset(p, length*co, length*si, rise)
    g.tri(p, right, spine, FOLIAGE, color)
    g.tri(right, end, spine, FOLIAGE, color)
    g.tri(p, spine, left, FOLIAGE, color)
    g.tri(spine, end, left, FOLIAGE, color)


def blossom(p, rng):
    # Each pale five-petalled pear flower cups around a warm stamen disc.
    yaw = rng.uniform(0, math.tau)
    radius = rng.uniform(.025, .034)
    tilt = rng.uniform(-.91, .91)
    petals, center = rng.choice(PETALS), 'BFAA65'
    for i in range(5):
        a = yaw + math.tau*i/5
        co, si = math.cos(a), math.sin(a)
        def vertex(d, w, h):
            x, y = radius*(co*d-si*w), radius*(si*d+co*w)
            return offset(p, x, y, h*radius + tilt*y)
        root, end = vertex(.19, 0, 0), vertex(1, 0, .40)
        l, r = vertex(.71, .40, .27), vertex(.71, -.40, .27)
        g.quad(root, r, end, l, 0, petals)
        g.tri(p, vertex(.23, -.15, .02), vertex(.23, .15, .02), 0, center)



PEAR_GREEN = ('485F2B', '5D742E', '738736', '82933F', '8A9B49', 'A0AA50')
SUMMER_GREEN = ('486128', '586D2E', '6C8133', '819741', '94A447', '9FAB52')
COLUMN_GREEN = ('4E6428', '62782E', '748A35', '829840', '95A545', 'AFB352')
GOLDEN_ANGLE = math.pi*(3-math.sqrt(5))


def towards(p, heading, distance, height):
    return offset(p, math.cos(heading)*distance, math.sin(heading)*distance, height)


def stem(x, y, soil, height, rng):
    """A continuous tapering leader with two small changes of direction."""
    yaw = rng.uniform(0, math.tau)
    roots = (x, y, soil)
    levels = (0, .30, .56, .79, 1)
    lean = (0, .007, .043, .079, .058)
    thickness = (.013, .010, .0068, .0042, .0008)
    points = [towards(roots, yaw+i*.43, d*height, h*height)
              for i,(d,h) in enumerate(zip(lean,levels))]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        shoot(a, b, thickness[i]*height, thickness[i+1]*height,
              ('92846E','8D8168','8C7F63','8C825E')[i], 8)

    def attachment(t):
        for i, upper in enumerate(levels[1:]):
            if t <= upper:
                return between(points[i], points[i+1], (t-levels[i])/(upper-levels[i]))
        return points[-1]
    return attachment


def leafy_spray(root, tip, yaw, palette, rng, count, droop=False):
    """Alternate blades track the actual twig and open outwards from both sides."""
    shoot(root, tip, .0038, .0011, '888155', 3)
    hue = rng.choice(palette)
    for i in range(count):
        node = between(root, tip, (i+.48)/count)
        turn = (1 if i%2 else -1)*rng.uniform(.69, 1.49)
        length = rng.uniform(.053, .098) if droop else rng.uniform(.069, .123)
        rise = rng.uniform(-.054, .017) if droop else rng.uniform(-.011, .065)
        leaf(node, yaw+turn, length, length*rng.uniform(.21,.32), rise,
             hue if i%4 else rng.choice(palette), .005)


def flower_cluster(node, direction, rng):
    """Pear flowers open in short corymbs at the ends of leafy fruit spurs."""
    for i in range(rng.randint(5, 8)):
        a = direction+i*GOLDEN_ANGLE
        d = rng.uniform(.014, .059)
        blossom(towards(node, a, d, .026+.035*(1-d/.059)), rng)


def open_tree(x, y, soil, height, spread, seed, flowering=False):
    rng = random.Random(seed)
    attachment = stem(x, y, soil, height, rng)
    palette = PEAR_GREEN if flowering else SUMMER_GREEN
    count = 13 if flowering else 17
    lateral_count = 5 if flowering else 7
    phase = rng.uniform(0,math.tau)
    for i in range(count):
        fraction = i/(count-1)
        angle = phase+i*GOLDEN_ANGLE+rng.uniform(-.23,.23)
        start = attachment(.24+.66*fraction)
        # The young pear's lowest branches are visible between the tubs and
        # blossom. Rise through a bare fork before the first fruiting twigs.
        reach = spread*(.75+.37*math.sin(math.pi*fraction)-.47*fraction)
        reach *= rng.uniform(.80,1.08)
        lift = height*(.255-.135*fraction)*rng.uniform(.86,1.16)
        elbow = towards(start, angle-.12, reach*.50, lift*.36)
        end = towards(elbow, angle+.12, reach*.50, lift*.64)
        base_r = height*(.0054-.0031*fraction)
        shoot(start, elbow, base_r, base_r*.55, '887B5C', 6)
        shoot(elbow, end, base_r*.55, .0022, '928362', 5)
        for j in range(lateral_count):
            t = (j+.52)/lateral_count
            fork = between(elbow,end,t)
            fork_angle = angle+(-1 if j%2 else 1)*rng.uniform(.46,1.48)
            fork_reach = spread*rng.uniform(.13,.35)
            fork_rise = height*rng.uniform(.078,.152)*(1-.44*fraction)
            tip = towards(fork,fork_angle,fork_reach,fork_rise)
            shoot(fork,tip,.0057,.0019,'8D805B',4)
            for k in range(5):
                node = between(fork,tip,.16+k*.19)
                shoot_angle = fork_angle + (-1 if k%2 else 1)*rng.uniform(.53,1.54)
                distance = rng.uniform(.073,.17)
                bud = towards(node,shoot_angle,distance,rng.uniform(.049,.15))
                leafy_spray(node,bud,shoot_angle,palette,rng,8 if flowering else 12)
                if flowering and k>=2 and rng.random() < .82:
                    flower_cluster(bud,shoot_angle,rng)


def pillar_tree(x, y, height, radius, seed):
    """Fastigiate column with overlapping ascending laterals and hanging leaf tips."""
    rng = random.Random(seed)
    attachment = stem(x,y,.01,height,rng)
    phase = rng.uniform(0,math.tau)
    for i in range(116):
        t = i/115
        angle = phase+i*GOLDEN_ANGLE+rng.uniform(-.20,.20)
        root = attachment(.068+.851*t)
        # A shallow elliptical cap rounds the top of a close upright column.
        # Vary the rise independently so that foliage on adjacent arms overlaps.
        cap = math.sqrt(max(0, 1-max(0, (t-.925)/.075)**2))
        shape = min(1, .76+2.6*t, .24+.76*cap)
        reach = radius*shape*rng.uniform(.84,1.05)
        rise = height*rng.uniform(.06,.13)*(1-.48*t)
        bend = towards(root,angle,reach*.43,rise*.39)
        end = towards(bend,angle+.14,reach*.57,rise*.61)
        shoot(root,bend,.011*(1-.47*t),.0065,'7B7052',5)
        shoot(bend,end,.0065,.0028,'837A54',4)
        for j in range(7):
            fork = between(bend,end,.10+j*.14+rng.uniform(-.045,.045))
            yaw = angle+(-1 if j%2 else 1)*rng.uniform(.58,1.64)
            span = rng.uniform(.060,.153)
            tip = towards(fork,yaw,span,rng.uniform(-.081,.153))
            leafy_spray(fork,tip,yaw,COLUMN_GREEN,rng,10,droop=True)
            for k in range(2):
                node = between(fork,tip,.42+k*.46)
                turn = yaw+(-1 if k else 1)*rng.uniform(.49,1.19)
                bud = towards(node,turn,rng.uniform(.051,.123),rng.uniform(-.10,.064))
                leafy_spray(node,bud,turn,COLUMN_GREEN,rng,8,droop=True)
