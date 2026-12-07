"""Architectural detail seen along the camera route and from the water."""

import math
import random

import geometry as g
from plot_layout import LEFT


def roof_tiles():
    rng = random.Random(109)
    g.group('Overlapping roof tiles')
    run = 3.355
    eave, ridge = 5.38, 9.32
    for side in (-1,1):
        # The overlap and curved channel catch rim light around and between the arrays.
        for row in range(14):
            d0,d1 = run*row/14,run*(row+1)/14
            for col in range(46):
                y0,y1 = -.19+10.38*col/46,-.19+10.38*(col+1)/46
                color = rng.choice(['384047','4D5054','414448','4E4C4A','494948'])
                prev = None
                for t,h in [(0,.006),(.17,.046),(.33,.034),(.49,.012),(.76,.004),(1,.003)]:
                    y = y0+(y1-y0)*t
                    edge = [(side*d, y, ridge-(ridge-eave)*d/run+h+lip)
                            for d,lip in [(d0,.006),(d1-.002,.018)]]
                    if prev:
                        g.quad(prev[0],prev[1],edge[1],edge[0],0,color)
                        lower = (edge[1][0],edge[1][1],edge[1][2]-.014)
                        previous_lower = (prev[1][0],prev[1][1],prev[1][2]-.014)
                        g.quad(prev[1],edge[1],lower,previous_lower,0,'2E3135')
                    prev = edge
    for i in range(35):
        y = -.24+i*.30
        g.beam((0,y,9.436),(0,y+.297,9.436),.101,'48494B',0,10,.089)


def veranda():
    # Replace the study's flat, opaque glass-roof block with a real framed canopy.
    g.groups['veranda'] = [r for r in g.groups['veranda']
                           if not (min(r[2:9:3]) >= 2.435 or
                                   (r[12]==7 and max(r[:9:3])-min(r[:9:3])<.08 and min(r[1:9:3])>10.05))]
    g.group('Veranda frame and glass')
    frame = '344043'
    for y in (10.08,12.075):
        g.box(-3.16,y-.07,2.44,3.16,y+.07,2.61,frame)
    for x in (-3.09,-2.07,-1.04,0,1.04,2.07,3.09):
        g.box(x-.034,10.09,2.485,x+.034,12.10,2.59,frame)
    for i in range(6):
        x=-3.08+i*1.027
        g.quad((x+.035,10.10,2.58),(x+.99,10.10,2.58),
               (x+.99,12.06,2.55),(x+.035,12.06,2.55),13,'839898')
    for x in (-3.09,3.09):
        g.quad((x,10.10,.21),(x,12.06,.21),(x,12.06,2.46),(x,10.10,2.46),13,'9CABA6')
    # Two seats and a lit reading lamp are visible through the glazing.
    for xx in (-2.18,-1.37):
        g.box(xx-.31,10.64,.34,xx+.31,11.22,.53,'BAA581',14)
        g.box(xx-.32,10.62,.47,xx+.32,10.78,.93,'BDAC92',14)
        for dx in (-.24,.24):
            for yy in (10.76,11.12):
                g.beam((xx+dx,yy,.18),(xx+dx,yy,.36),.028,'544939',n=6)
    g.beam((-2.75,10.65,.18),(-2.75,10.65,1.43),.022,'8D734B')
    g.beam((-2.75,10.65,1.37),(-2.75,10.65,1.63),.236,'FBD99C',9,18,.138)
    g.box(-3.08,10.04,.18,3.08,10.10,.25,frame)


def garden_detail():
    rng=random.Random(611)
    g.group('Lawn blades')
    for _ in range(15500):
        x,y=rng.uniform(LEFT+.13,5.85),rng.uniform(12.61,20.26)
        if abs(x)<2.53 and y>18.13:
            continue
        h=rng.uniform(.014,.051)
        g.tri((x-.005,y,.002),(x+.005,y,.002),(x+.008,y+.004,h),4,
              rng.choice(['688546','78964D','516D37','8A9D51']))
    g.group('Pergola plants')
    for x,y,z,r in [(4.56,3.54,1.09,.20),(3.45,2.50,.32,.24)]:
        g.beam((x,y,z-.23),(x,y,z),r*.73,'8C7762',2,18,r)
        for j in range(95):
            a=rng.random()*math.tau
            d=rng.random()**.5*r
            xx,yy=x+d*math.cos(a),y+d*math.sin(a)
            zz=z+r*.92*(1-d/r)+rng.uniform(.025,.09)
            g.oval(xx,yy,zz,.037,.026,.026,rng.choice(['587237','718B42','829447']),4,5,3)
