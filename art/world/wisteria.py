"""A trained wisteria on the picnic pergola, built in metres."""

import math
import random

import geometry as g
from tree_details import between, offset, shoot

WOOD = 'Wisteria branches'
LEAVES = 'Wisteria compound leaves'
FLOWERS = 'Wisteria hanging flowers'
GREENS = ('5C814B', '789955', '68894E', '547A45', '87A65B', '91A96C')
LILACS = ('CCB6E3', 'C1AADF', 'BF9ED9', 'D6C1E7', 'BDA9DA')
WINGS = ('9D78C0', 'AB89CC', 'B097CB', '9576BC')


def stem(points, start, end, color, slot=2):
    for i, (a, b) in enumerate(zip(points, points[1:])):
        step = (end-start)/(len(points)-1)
        shoot(a, b, start+i*step, start+(i+1)*step, color, material=slot)


def leaflet(root, yaw, length, half_width, slope, bank, color):
    co, si = math.cos(yaw), math.sin(yaw)

    def point(t, across, crease=0):
        return offset(root, co*length*t-si*across, si*length*t+co*across,
                      slope*t + length*.13*math.sin(math.pi*t) + across*bank + crease)

    tip = point(1, 0)
    previous = None
    for t, width in ((.13, .52), (.28, .84), (.46, 1), (.64, .89), (.82, .58)):
        w = width*half_width
        left, mid, right = point(t, w), point(t, 0, w*.19), point(t, -w)
        if previous is None:
            g.tri(root, right, mid, 4, color)
            g.tri(root, mid, left, 4, color)
        else:
            l, m, r = previous
            g.quad(r, right, mid, m, 4, color)
            g.quad(m, mid, left, l, 4, color)
        previous = left, mid, right
    l, m, r = previous
    g.tri(r, tip, m, 4, color)
    g.tri(m, tip, l, 4, color)


def compound_leaf(root, yaw, rng, scale):
    g.group(LEAVES)
    co, si = math.cos(yaw), math.sin(yaw)
    length = rng.uniform(.21, .32)*scale
    drop = length*rng.uniform(.22, .67)
    axis = [offset(root, length*co*t, length*si*t, .025*t-drop*t*t)
            for t in (0, .24, .49, .74, 1)]
    stem(axis, .0024*scale, .0008*scale, '869956', 4)
    tint = rng.choice(GREENS)
    for i in range(5):
        t = .16 + .165*i
        p = offset(root, length*t*co, length*t*si, .025*t-drop*t*t)
        size = length*(.25+.095*math.sin(math.pi*t))
        for sign in (-1, 1):
            angle = yaw + sign*rng.uniform(.80, 1.21)
            leaflet(p, angle, size*rng.uniform(.92, 1.10), size*.20,
                    -size*rng.uniform(.1, .52), rng.uniform(-.7, .7), tint)
    leaflet(axis[-1], yaw, length*.29, length*.058, -length*.14, .2, tint)


def pea_flower(p, yaw, size, banner, wing):
    """The upright standard, two folded wings and keel of a pea flower."""
    co, si = math.cos(yaw), math.sin(yaw)

    def v(out, across, up):
        return offset(p, size*(co*out-si*across), size*(si*out+co*across), size*up)

    throat = v(.38, 0, .04)
    # Rounded, curled margins cast a thin shadow on the lower, darker keel.
    left_half = [(.56, -.37, -.01), (.48, -.68, .15), (.41, -.80, .39),
                 (.36, -.78, .65), (.31, -.62, .83), (.25, -.39, .92),
                 (.21, -.18, .91)]
    outline = left_half + [(.21, 0, .83)] + [(o, -w, h) for o,w,h in reversed(left_half)]
    inner = [v(.50+(o-.5)*.57, w*.57, h*.52) for o,w,h in outline]
    rim = [v(o,w,h) for o,w,h in outline]
    for i in range(len(rim)-1):
        g.quad(inner[i],rim[i],rim[i+1],inner[i+1],0,banner)
        g.tri(throat,inner[i],inner[i+1],0,banner)
    for sign in (-1, 1):
        hub = v(.65,sign*.29,-.18)
        edge = [p,v(.40,sign*.38,.10),v(.65,sign*.48,.04),v(.84,sign*.43,-.13),
                v(.95,sign*.28,-.35),v(.87,sign*.13,-.51),v(.60,sign*.10,-.42)]
        for a,b in zip(edge,edge[1:]+edge[:1]):
            g.tri(hub,a,b,0,wing)
    g.tri(v(.41,-.14,.11),v(.41,.14,.11),v(.43,0,.40),0,'F2E4C8')


def bud(p, yaw, size, tint):
    rings = []
    for z,rad in ((0,.17),(-.28,.44),(-.72,.47),(-1.03,.22),(-1.12,.025)):
        rings.append([offset(p,size*(rad*math.cos(a)+.21*(-z)*math.cos(yaw)),
                             size*(rad*math.sin(a)+.21*(-z)*math.sin(yaw)),size*z)
                      for a in (i*math.tau/7 for i in range(7))])
    for upper,lower in zip(rings,rings[1:]):
        for i in range(7):
            j=(i+1)%7
            g.quad(upper[i],lower[i],lower[j],upper[j],0,tint)


def raceme(anchor, rng):
    g.group(FLOWERS)
    length = rng.uniform(.25, .46)
    bend = rng.uniform(-.048, .048), rng.uniform(-.055, .055)

    def axis(t):
        return offset(anchor, bend[0]*t*t, bend[1]*t*t, -length*t)

    stem([axis(i/5) for i in range(6)], .0028, .0011, '879760', 4)
    phase = rng.random()*math.tau
    banner, wing = rng.choice(LILACS), rng.choice(WINGS)
    count = int(153*length)
    for i in range(count):
        t = .065+.90*i/(count-1)
        a = phase+i*2.39996+rng.uniform(-.22, .22)
        reach = (.004+.025*(1-t)**.82)*rng.uniform(.8, 1.1)
        start = axis(t)
        p = offset(start, reach*math.cos(a), reach*math.sin(a), -.013)
        shoot(start, p, .00125, .0008, '938797', sides=4, material=4)
        size = (.011+.025*(1-t)**.67)*rng.uniform(.87, 1.13)
        if t > .77:
            bud(p, a, size, wing)
        else:
            pea_flower(p, a, size, banner, wing)


def add_wisteria():
    rng = random.Random(7632)
    g.group(WOOD)
    # A small planting pocket against the fence opens around the feet of both leaders.
    soil = [(5.75+.151*math.cos(i*math.tau/14),7.74+.183*math.sin(i*math.tau/14),
             .064+.003*math.sin(i*2.7)) for i in range(14)]
    for i,edge in enumerate(soil):
        g.tri((5.75,7.74,.073),edge,soil[(i+1)%len(soil)],5,'655442')
    # Two intertwined leaders climb the garden-side upright.
    for strand in range(2):
        trunk = []
        for i in range(26):
            t = i/25
            a = strand*math.pi+t*math.tau*1.6
            trunk.append((5.75+.066*math.cos(a), 7.545+.068*math.sin(a)+.21*(1-t)**5,
                          .045+2.52*t))
        stem(trunk, .032-strand*.007, .023-strand*.005, ('6B604B', '7B7058')[strand])

    # The main cordon follows the long rail. Laterals wind over the actual rafter centres.
    rail = []
    for i in range(50):
        t = i/49
        rail.append((5.75+.06*math.sin(21*t), 7.545-6.46*t, 2.57+.040*math.sin(24*t)))
    stem(rail, .037, .007, '71644C')

    for i in range(9):
        y = 7.33-i*(7.33-1.14)/8
        t = (7.545-y)/6.46
        start = (5.75+.06*math.sin(21*t), y, 2.57+.04*math.sin(24*t))
        reach = rng.uniform(1.03, 1.62) if i in (0, 3, 6, 8) else rng.uniform(1.85, 2.38)
        phase = rng.uniform(-math.pi, math.pi)
        runner = [start]
        for j in range(1, 16):
            u = j/15
            runner.append((start[0]-reach*u, y+.10*math.sin(u*11+phase)*min(3*u, 1),
                           2.59+.040*math.sin(8*u+phase)))
        g.group(WOOD)
        stem(runner, .020, .0035, '807052')
        for j in range(1, 15, 2):
            base = runner[j]
            side = (-1)**((j-1)//2+i)
            extension = rng.uniform(.26, .56)
            tip = offset(base, rng.uniform(-.32, .03), side*extension, rng.uniform(-.02, .10))
            mid = offset(between(base, tip, .53), -.035, 0, .070)
            g.group(WOOD)
            stem([base, mid, tip], .0065, .0018, '82905D')
            angle = math.atan2(tip[1]-base[1], tip[0]-base[0])
            for k, p in enumerate((base, between(base, mid, .58), mid, between(mid, tip, .55), tip)):
                compound_leaf(p, angle+(-1)**k*rng.uniform(.5, 1.02), rng, rng.uniform(.74, 1.12))
            if rng.random() < .80:
                raceme(between(mid, tip, rng.uniform(.2, .95)), rng)
            if j in (3, 9) and i not in (0, 8):
                raceme(between(base, mid, .40), rng)

    for i in range(4):
        t = .49+.115*i
        a = t*math.tau*1.6
        base = (5.75+.066*math.cos(a),7.545+.068*math.sin(a)+.21*(1-t)**5,.045+2.52*t)
        tip = offset(base,-.14-.035*i,(-1)**i*.19,.14)
        mid = offset(between(base,tip,.45),0,-.013,.06)
        g.group(WOOD)
        stem([base,mid,tip],.006,.002,'7B7953')
        compound_leaf(mid, 2.45+i*.31, rng, .87)
        compound_leaf(tip, 2.60-i*.73, rng, .88)
