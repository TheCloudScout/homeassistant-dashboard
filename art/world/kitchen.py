"""Rear kitchen seen from the garden. Local u runs rightwards when looking inside."""

import math
import random

import geometry as g
from front_elevation import GLASS, SHADE
from seating import Frame, cushion


def parquet(wall):
    # Two perpendicular oak fingers form one repeat. Clip the angled parquet at
    # the room perimeter, including the edge under the glazed garden doors.
    rng=random.Random(321)
    colours=('A99D88','AD9F89','9D927F','B5A893','A49883','B0A18B','AB9E8B')
    width,length=.12,.60
    def clip(points,axis,limit,sign):
        result=[]
        for a,b in zip(points,points[1:]+points[:1]):
            inside_a=(a[axis]-limit)*sign>=0
            inside_b=(b[axis]-limit)*sign>=0
            if inside_a:
                result.append(a)
            if inside_a!=inside_b:
                t=(limit-a[axis])/(b[axis]-a[axis])
                result.append(tuple(a[i]+t*(b[i]-a[i]) for i in (0,1)))
        return result
    for band in range(-5,7):
        for step in range(-37,35):
            x,y=band*length+step*width,band*length-step*width
            for a,b,w,h in ((x,y,length,width),(x+length,y,width,length)):
                corners=[(a+.001,b+.001),(a+w-.001,b+.001),
                         (a+w-.001,b+h-.001),(a+.001,b+h-.001)]
                points=[((p-q)*.707107,(p+q)*.707107) for p,q in corners]
                for axis,edge,sign in ((0,-3.15,1),(0,3.15,-1),(1,.032,1),(1,4.94,-1)):
                    points=clip(points,axis,edge,sign)
                if len(points)<3:
                    continue
                wood=rng.choice(colours)
                for i in range(1,len(points)-1):
                    g.tri(*(wall.point(*p,.159) for p in (points[0],points[i],points[i+1])),0,wood)


def kitchen_island(wall):
    # The long worktop runs along the garden doors. Sink at the dining end, hob at the oven end.
    a,b,d,e=-1.04,1.59,1.05,2.08
    wall.box(a+.073,d+.07,.162,b-.073,e-.07,.265,'333532')
    wall.box(a,d,.265,b,e,1.037,'464944')
    for i in range(4):
        x=a+i*(b-a)/4
        wall.box(x+.006,d-.015,.272,x+(b-a)/4-.006,d,1.025,'525550')
    x0,x1,y0,y1=-.69,-.18,1.45,1.79
    for l,r,front,back in ((a-.04,x0,d-.035,e+.035),(x1,b+.04,d-.035,e+.035),
                            (x0,x1,d-.035,y0),(x0,x1,y1,e+.035)):
        wall.box(l,front,1.038,r,back,1.067,'C8C7BE')
    wall.box(x0+.018,y0+.018,.99,x1-.018,y1-.018,1.002,'464B49')
    for l,r,f,h in ((x0,x0+.018,y0,y1),(x1-.018,x1,y0,y1),
                    (x0,x1,y0,y0+.018),(x0,x1,y1-.018,y1)):
        wall.box(l,f,.997,r,h,1.061,'7D827E')
    wall.rail((-.45,1.85,1.063),(-.45,1.85,1.385),.018,'2B302E')
    wall.rail((-.45,1.85,1.385),(-.30,1.68,1.385),.016,'2B302E')
    wall.rail((-.30,1.68,1.385),(-.30,1.68,1.333),.017,'2B302E')
    wall.box(.66,1.24,1.067,1.39,1.77,1.075,'202423')
    wall.box(.94,1.44,2.013,1.15,1.62,2.61,'303432')
    wall.box(.60,1.21,1.989,1.49,1.83,2.028,'272B2A')
    # The pump bottle stands behind the sink, next to the tap.
    g.beam(wall.point(-.64,1.88,1.067),wall.point(-.64,1.88,1.196),.032,'B2B4A7',0,12)
    wall.rail((-.64,1.88,1.19),(-.64,1.88,1.217),.010,'343938')
    wall.rail((-.64,1.88,1.217),(-.60,1.88,1.217),.008,'343938')
    # A light glass vase and a few budding branches break the counter silhouette.
    u,d=-.81,1.31
    g.beam(wall.point(u,d,1.068),wall.point(u,d,1.315),.074,'A5B4A7',GLASS,16,.050)
    rng=random.Random(319)
    for j in range(6):
        tip=(u+rng.uniform(-.19,.19),d+rng.uniform(-.105,.105),rng.uniform(1.49,1.72))
        wall.rail((u,d,1.20),tip,.004,'615D43')
        for k in (.6,.78,.92):
            x=u+(tip[0]-u)*k
            y=d+(tip[1]-d)*k
            z=1.20+(tip[2]-1.20)*k
            offset=.048 if j%2 else -.048
            wall.rail((x,y,z),(x+offset,y,z+.033),.0026,'6D6C4D')
            g.oval(*wall.point(x+offset,y,z+.039),.015,.009,.015,'C5C4AA',0,7,4)


def cabinetry(wall):
    # The oven fronts face the island. The wine cooler on the opposite side
    # faces the dining table at the end of a return, clear of both patio windows.
    edge,front,start = 3.145,2.53,.33
    inset = front-.016
    wall.box(front,start,.164,edge,start+4*.60,2.52,'3D423E')
    for i in range(4):
        d=start+i*.60
        wall.box(inset,d+.005,.265,front,d+.595,2.507,'515550')
        if i in (1,2):
            x = front-.025
            lo,hi = 1.057,1.60
            wall.box(x,d+.018,lo,inset,d+.581,hi,'212725')
            wall.box(x-.006,d+.053,lo+.033,x,d+.547,hi-.079,'39413C')
            wall.rail((x-.019,d+.067,hi-.065),(x-.019,d+.530,hi-.065),
                      .011,'82827A')
            wall.box(x-.008,d+.23,hi-.047,x,d+.37,hi-.013,'272B28')

    # In IMG_0319 the flat side panels point toward the island, while the
    # glazed wine door is perpendicular to the side wall, nearest the window.
    left,right,end = -3.12,-2.505,1.065
    wall.box(left,.052,.164,right,end,2.505,'3D423E')
    for a,b in ((.056,.553),(.558,end-.009)):
        wall.box(right,a,.265,right+.014,b,2.50,'515550')
    wall.box(left+.004,end,.265,right-.004,end+.016,2.50,'515550')
    wall.box(left+.025,end+.017,.835,right-.025,end+.027,1.625,'242A28')
    wall.box(left+.045,end+.027,.867,right-.045,end+.030,1.589,'38403C')
    for z in (.985,1.183,1.38):
        wall.box(left+.058,end+.030,z,right-.058,end+.035,z+.014,'857965')
        for i in range(3):
            x=left+.12+i*.136
            g.beam(wall.point(x,end+.034,z+.047),wall.point(x,end+.039,z+.047),
                   .026,'555C47',0,12)


def dining(wall):
    a,b,d,e=-2.24,-1.18,2.36,4.60
    wall.box(a,d,.937,b,e,1.009,'706358')
    for x in (a+.06,b-.14):
        for y in (d+.07,e-.15):
            wall.box(x,y,.16,x+.075,y+.08,.939,'464540')
    for x,angle in ((a-.23,90),(b+.23,-90)):
        for y in (2.89,3.83):
            xx,yy,z=wall.point(x,y,.16)
            f=Frame(xx,yy,z,angle)
            cushion(f,(0,0,.43),(.46,.46,.095),'885D48')
            cushion(f,(0,-.201,.677),(.446,.113,.48),'835B47',upright=True,lean=.11)
            for s in (-.196,.196):
                f.beam((s,.159,.043),(s,.159,.39),.016,'393B37',0,8)
                f.beam((s,-.19,.032),(s,.17,.032),.016,'393B37',0,8)
                f.beam((s,-.19,.032),(s,-.19,.41),.016,'393B37',0,8)
    # A dark tray with tapered candles is the silhouette visible from the patio.
    g.beam(wall.point(-1.71,3.51,1.009),wall.point(-1.71,3.51,1.028),.21,'343C36',0,28)
    for x,y,h in ((-1.82,3.46,.29),(-1.71,3.53,.21),(-1.61,3.48,.33)):
        g.beam(wall.point(x,y,1.028),wall.point(x,y,1.063),.032,'5A6257',0,12)
        g.beam(wall.point(x,y,1.062),wall.point(x,y,1.06+h),.016,'617564',0,12,.011)
    # Four black oblong pendant cages above the table.
    for y in (2.62,3.17,3.72,4.27):
        x=-1.72
        wall.rail((x,y,2.59),(x,y,2.31),.007,'292E2C')
        for offset in (-.035,.035):
            pts=[]
            for z0,angles in ((2.196,range(0,181,15)),(1.93,range(180,361,15))):
                for deg in angles:
                    t=math.radians(deg)
                    pts.append(wall.point(x+.080*math.cos(t),y+offset,z0+.080*math.sin(t)))
            g.line(pts+[pts[0]],.009,'313532',0,7)
        g.beam(wall.point(x,y,1.953),wall.point(x,y,2.19),.022,'E3C999',SHADE,12)


def rear_kitchen(wall,side_wall,side_windows):
    g.group('Rear kitchen and dining room')
    wall.box(-3.15,.035,.09,3.15,4.94,.158,'827B6B')
    parquet(wall)
    wall.box(-3.15,.035,2.58,3.15,4.94,2.64,'E8E6DC')
    wall.box(-3.15,4.89,.158,3.15,4.94,2.60,'DEE0D6')
    wall.box(.44,4.82,.158,3.15,4.89,2.60,'4D5E57')
    wall.box(3.11,.035,.158,3.15,4.89,2.60,'DBDCD3')
    # Plastered reveals behind the two real dining-room side windows.
    edge=.035
    for a,b,lo,hi in sorted(side_windows):
        side_wall.box(edge,.035,.158,a,.055,2.58,'DBDCD3')
        side_wall.box(a,.035,hi,b,.055,2.58,'DBDCD3')
        edge=b
    side_wall.box(edge,.035,.158,4.94,.055,2.58,'DBDCD3')
    kitchen_island(wall)
    cabinetry(wall)
    dining(wall)
