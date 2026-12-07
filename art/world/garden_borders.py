"""Street and rear boundary planting, the paired timber gate and the bin passage."""

import math
import random

import geometry as g
from forecourt import grasses
from plot_layout import GATE_POST_X, LEFT, RIGHT
from terrace import stone_course
from tree_details import between, leaf, offset, shoot

OLIVE = ('576C39','697F42','7A914E','8B9B55','94A35F')
SILVER = ('687C64','839477','8B9C86','A3AF91')
COPPER = ('69753D','7F8145','858B48','966F46','927D46')


def border_shrub(x, y, base, radius, height, rng, palette, flowering=False):
    """Arching stems carry paired leaves, with flower spikes on some outer tips."""
    crown = (x,y,base)
    count = round(18 + 24*radius)
    for i in range(count):
        a = i*2.39996 + rng.uniform(-.27,.27)
        reach = radius*math.sqrt(rng.random())
        dx,dy = math.cos(a),math.sin(a)
        h = height*(1-.42*reach/radius)*rng.uniform(.77,1.10)
        elbow = offset(crown,dx*reach*.46,dy*reach*.46,h*.76)
        tip = offset(crown,dx*reach,dy*reach,h)
        shoot(crown,elbow,.0055,.0035,'736747',4)
        shoot(elbow,tip,.0035,.0014,'7E8054',4)
        for k in range(3):
            start = between(crown,elbow,.48+k*.23)
            yaw = a + (-1 if k%2 else 1)*rng.uniform(.42,1.05)
            end = offset(start,math.cos(yaw)*reach*.63,math.sin(yaw)*reach*.63,h*.28)
            shoot(start,end,.0029,.001,'7F8659',4)
            for j in range(4):
                p = between(start,end,.2+.24*j)
                for side in (-1,1):
                    size=rng.uniform(.041,.078)*(1+radius*.42)
                    leaf(p,yaw+side*1.04,size,size*.24,rng.uniform(.008,.04),rng.choice(palette))
        for j in range(5):
            p=between(elbow,tip,.10+j*.20)
            for side in (-1,1):
                size=rng.uniform(.043,.082)
                leaf(p,a+side*1.06,size,size*.23,rng.uniform(.009,.037),rng.choice(palette))
        if flowering and i%3==0:
            end=offset(tip,dx*.044,dy*.044,rng.uniform(.065,.106))
            for j in range(5):
                p=between(tip,end,j*.23)
                size=.014*(1-.14*j)
                g.oval(*p,size,size,.019,rng.choice(('947D96','AB91A7','826B88')),4,5,3)


def planting_bed(name, outer, inner, start, end, soil, rim, rng):
    """Set a narrow, jointed stone edge between the bed and its walking surface."""
    g.group(name)
    g.box(min(outer,inner),start,.010,max(outer,inner),end,soil,'50483A',5)
    courses=math.ceil((end-start)/.94)
    for i in range(courses):
        y=start+(end-start)*i/courses
        next_y=start+(end-start)*(i+1)/courses
        g.box(inner-.035,y+.004,.010,inner+.035,next_y-.004,rim,
              rng.choice(('747A72','84877C','777E77')),6)


def garage_gate():
    # Keep the fixture on the street face. Each leaf hangs from its own jamb.
    g.groups.pop('gate',None)
    g.group('gate')
    y=g.gy+.065
    left,right=GATE_POST_X,g.gx-.072
    for x in (left,right):
        g.box(x-.052,y-.057,.012,x+.052,y+.057,1.88,'535853')
        g.box(x-.055,y-.059,1.88,x+.055,y+.059,1.898,'737870')
    g.box(left,y+.035,1.86,right,y+.075,1.90,'616660')
    g.box(left-.086,y-.122,1.22,left+.086,y-.056,1.48,'45504B')
    g.box(left-.063,y-.127,1.265,left+.063,y-.122,1.447,'E9DAB5',9)
    mid=(left+right)*.5
    rng=random.Random(5434)
    for side,(a,b,hinge) in enumerate(((left+.061,mid-.014,left),(mid+.014,right-.061,right))):
        g.group(('Timber gate, left leaf','Timber gate, right leaf')[side])
        for z in (.19,1.42):
            g.box(a,y+.010,z,b,y+.066,z+.083,'575B50',2)
        n=8
        for i in range(n):
            x0=a+(b-a)*i/n+.0035
            x1=a+(b-a)*(i+1)/n-.0035
            top=rng.uniform(1.698,1.718)
            g.box(x0,y-.045,.062,x1,y+.001,top,
                  rng.choice(('918474','90816E','A0927D','9A8B77','887B68')),2)
        # Strap hinges show which edge each leaf pivots around.
        direction=1 if side==0 else -1
        for z in (.30,1.40):
            tip=hinge+direction*.29
            g.box(min(hinge,tip),y+.070,z,max(hinge,tip),y+.082,z+.040,'4F554F')
            g.beam((hinge,y+.060,z-.030),(hinge,y+.060,z+.071),.020,'666C63',0,8)
    g.group('Timber gate, right leaf')
    g.box(mid+.035,y-.061,.91,mid+.103,y-.045,1.10,'525751')
    g.beam((mid+.068,y-.05,1.047),(mid+.068,y-.096,1.047),.013,'61645B',0,8)
    g.beam((mid+.068,y-.096,1.047),(mid+.185,y-.096,1.047),.012,'6A6E63',0,8)


def make_garden_borders():
    rng=random.Random(4105)
    garage_gate()
    bed_edge=LEFT+.61
    end=10.35
    planting_bed('Driveway planting bed',LEFT+.10,bed_edge,-4.82,end,.067,.084,rng)
    g.group('Side passage gravel')
    g.box(bed_edge,g.gy-.02,-.04,g.gx+.005,10.00,.020,'817D73',6)
    g.group('Gate threshold and bin paving')
    for j in range(2):
        y=g.gy-.13+j*.55
        stone_course(bed_edge+.042,g.gx-.026,y,y+.55,.010,.038,.62,bed_edge+.042,
                     ('C0C0B5','B6BAB0','B5B8B1'),rng)
    for j in range(4):
        y=g.gy+.97+j*.60
        stone_course(bed_edge+.042,-8.705,y,y+.60,.012,.037,.75,bed_edge+.042,
                     ('ADB3AD','B0B5AA','B5B7AF'),rng)

    g.group('Driveway border foliage')
    count=round((end+4.82)/.32)
    for i in range(count):
        y=-4.66+i*.32
        x=LEFT+.35+rng.uniform(-.045,.045)
        if abs(y-g.gy)<.28:
            grasses(x-.06,y,.067,.13,.22,rng,38)
        elif y<g.gy:
            border_shrub(x,y,.067,rng.uniform(.16,.22),rng.uniform(.36,.51),rng,
                         COPPER if i%7 in (2,3) else OLIVE)
        else:
            tall=6.0<y<9.50
            border_shrub(x,y,.067,rng.uniform(.21,.32),rng.uniform(.55,.95) if tall else rng.uniform(.38,.60),
                         rng,OLIVE,flowering=tall and i%4 in (1,2))
    # Looking from the dock towards the house, the missing bed is along +X.
    # It joins the patio and the planting behind the timber retaining cap.
    inner,outer=RIGHT-.89,RIGHT-.12
    for name, fence_side, lawn_side, stone_rng in (
        ('Rear fence planting bed', outer, inner, rng),
        ('Espalier planting bed', LEFT+.12, LEFT+.89, random.Random(4813)),
    ):
        planting_bed(name, fence_side, lawn_side, 12.41, 20.28, .074, .115, stone_rng)
    g.group('Rear fence border foliage')
    for i in range(24):
        y=12.62+i*.32
        x=inner+.36+rng.uniform(-.06,.08)
        if i%9 in (0,1,6):
            grasses(x,y,.074,rng.uniform(.24,.31),rng.uniform(.32,.54),rng,76)
        else:
            border_shrub(x,y,.074,rng.uniform(.22,.31),rng.uniform(.29,.50),rng,
                         SILVER if i%9<6 else OLIVE,flowering=i%9 in (3,4,5))
