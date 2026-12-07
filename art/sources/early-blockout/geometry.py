"""Build the photo-based exterior study in metres. X runs rightward from the street."""
import math, random, struct, os, sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from numpy import array as A
from math import sin, cos, pi
rng=random.Random(91); groups=defaultdict(list); current='property'
def group(s):
    global current
    current=s
def rgb(s):
    return tuple(int(s[i:i+2],16)/255 for i in (0,2,4))
def tri(a,b,c,mat,col): groups[current].append((*a,*b,*c,*rgb(col),mat))
def quad(a,b,c,d,mat,col): tri(a,b,c,mat,col);tri(a,c,d,mat,col)
def box(x1,y1,z1,x2,y2,z2,col,mat=0):
    v=[(x1,y1,z1),(x2,y1,z1),(x2,y2,z1),(x1,y2,z1),(x1,y1,z2),(x2,y1,z2),(x2,y2,z2),(x1,y2,z2)]
    for a,b,c,d in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:quad(v[a],v[b],v[c],v[d],mat,col)
def beam(a,b,r,col,mat=0,n=7,r2=None):
    p,q=A(a),A(b);axis=q-p;axis=axis/np.linalg.norm(axis);v=np.cross(axis,[0,0,1] if abs(axis[2])<.85 else [1,0,0]);v/=np.linalg.norm(v);w=np.cross(axis,v)
    ring=[v*cos(i*2*pi/n)+w*sin(i*2*pi/n) for i in range(n)]
    for a,b in zip(ring,ring[1:]+ring[:1]):
        a1=p+a*r;b1=p+b*r;a2=q+a*(r if r2 is None else r2);b2=q+b*(r if r2 is None else r2)
        quad(a1,b1,b2,a2,mat,col);tri(p,b1,a1,mat,col);tri(q,a2,b2,mat,col)
def oval(x,y,z,rx,ry,rz,col,mat=0,n=10,rings=5,rough=0):
    rr=[]
    for j in range(1,rings):
        angle=pi*j/rings;row=[]
        for i in range(n):
            a=2*pi*(i+.38*(j%2))/n;v=1+rng.uniform(-rough,rough)
            row.append((x+rx*v*sin(angle)*cos(a),y+ry*v*sin(angle)*sin(a),z+rz*cos(angle)*v))
        rr.append(row)
    for i in range(n):
        k=(i+1)%n;tri((x,y,z+rz),rr[0][i],rr[0][k],mat,col);tri((x,y,z-rz),rr[-1][k],rr[-1][i],mat,col)
    for row,row2 in zip(rr,rr[1:]):
        for i in range(n):
            k=(i+1)%n;quad(row[i],row2[i],row2[k],row[k],mat,col)
def line(points,r,col,mat=0,n=5):
    for a,b in zip(points,points[1:]):beam(a,b,r,col,mat,n)
slate='46556B';trim='E9E3CD';metal='3D5159';black='253541'; brick='B46D55';glass='385963';wood='B88E5D';stone='ABA7A0';turf='779347'
def pane(x1,x2,y,z1,z2,front,split=1,rail=False):
    d=-1 if front else 1
    def rec(a,b,c,e,t,col,mat=0):box(a,y+d*t-.014,c,b,y+d*t+.014,e,col,mat)
    rec(x1-.055,x2+.055,z1-.07,z2+.07,.045,'493E3B');rec(x1,x2,z1,z2,.073,trim)
    gap=.085
    for i in range(split):
        a=x1+i*(x2-x1)/split;b=x1+(i+1)*(x2-x1)/split
        rec(a+gap,b-gap,z1+.11,z2-.1,.099,glass,7)
        if not rail:
            rec(a+gap+.025,a+gap+.06,z1+.17,z2-.13,.109,'93A7AC')
    rec(x1-.07,x2+.07,z1-.08,z1+.008,.14,'A6A69B')
    if rail:
        for xx in np.arange(x1+.04,x2,.15):rec(xx,xx+.033,z1+.02,z1+.85,.23,metal)
        rec(x1-.03,x2+.03,z1+.83,z1+.9,.23,'48585C')
def shell(cx,front,back,width,eave,peak,bc,rc,main=False):
    lo,hi=cx-width/2,cx+width/2
    box(lo,front,-.04,hi,back,eave,bc,1)
    for y in (front,back):tri((lo,y,eave),(hi,y,eave),(cx,y,peak),1,bc)
    for x in [lo-.18,hi+.18]:
        for y1,y2 in [(front-.19,back+.19)]:
            quad((x,y1,eave-.07),(cx,y1,peak+.14),(cx,y2,peak+.14),(x,y2,eave-.07),3,rc)
        for y in (front-.19,back+.19):
            quad((x,y,eave-.07),(cx,y,peak+.14),(cx,y,peak-.04),(x,y,eave-.26),0,trim if main else 'C8BAA6')
        beam((x,front-.21,eave-.12),(x,back+.2,eave-.12),.075,metal)
    beam((cx,front-.24,peak+.12),(cx,back+.24,peak+.12),.086,rc)
def wall_x_window(x,y1,y2,z1,z2,sign):
    box(x-.02,y1,z1,x+.02,y2,z2,trim);box(x+sign*.04-.012,y1+.095,z1+.095,x+sign*.04+.012,y2-.095,z2-.095,glass,7)
group('house')
shell(0,0,10,6.35,5.45,9.18,brick,slate,True)
for x in (-3.29,3.29):
    for y in (.06,9.94):beam((x,y,.05),(x,y,5.36),.05,'9A9D99')
for y,front in [(0,True),(10,False)]:
    pane(-.25,.35,y,6.45,7.8,front)
pane(-2.48,-1.66,0,2.92,4.79,True,rail=True);pane(.16,2.04,0,2.92,4.79,True,2,True)
pane(-2.5,-1.85,0,.10,2.23,True);pane(.03,2.32,0,.17,2.37,True)
for args in [(-2.1,-1.2),(-.32,1.47)]:pane(*args,10,3.55,4.98,False,2 if args[0]>-1 else 1)
for yy in (2.0,6.2):wall_x_window(-3.19,yy,yy+.51,3.6,5,-1)
for yy in (1.0,6.6,8.8):wall_x_window(3.19,yy,yy+.85,.16,2.30,1)
# The dense array faces the driveway. The opposite row sits back from the canal gable.
def panel(four_corners):
    corners = np.asarray(four_corners, dtype=float)
    def rect(u0, v0, u1, v1, lift, color, material):
        def point(u, v):
            edge1 = corners[0] * (1-u) + corners[1] * u
            edge2 = corners[3] * (1-u) + corners[2] * u
            return edge1 * (1-v) + edge2 * v + [0, 0, lift]
        quad(point(u0,v0), point(u1,v0), point(u1,v1), point(u0,v1), material, color)
    rect(0, 0, 1, 1, 0, '91A3AE', 0)
    rect(.018, .021, .982, .979, .008, '2D4257', 10)
    for v in (.25, .50, .75):
        rect(.025, v, .975, v+.006, .010, '546976', 10)
def pitched_panel(side, d0, d1, y0, y1):
    def on_roof(d,y):
        return (side*d, y, 9.38-d*3.94/3.355)
    panel([on_roof(d0,y0), on_roof(d1,y0), on_roof(d1,y1), on_roof(d0,y1)])
group('driveway roof PV')
for column in range(9):
    for row in range(3):
        d=.21+row*.96
        y=.12+column*1.085
        pitched_panel(-1, d, d+.934, y, y+1.053)
group('opposite roof PV')
for column in range(6):
    y=3.37+column*.88
    pitched_panel(1, .31, 1.10, y+.025, y+.855)
# Garage shell. Switchable facade and roof expose the battery equipment.
gy=2.15;gx=-7.59
group('garage permanent')
box(gx,gy,-.04,-3.18,10,.10,'8F9494',6)
box(gx,gy,.10,gx+.14,10,2.88,'AD9D85');box(gx,9.87,.10,-3.17,10,2.88,brick,1)
pane(-6.68,-5.92,10,.30,2.13,False)
group('garage closed')
box(gx-.02,gy,.08,-3.17,gy+.17,2.94,brick,1)
box(gx-.025,gy,.10,gx+.015,10,2.92,brick,1)
box(gx-.09,gy-.06,2.90,-3.12,10.08,3.05,'7D8083')
box(gx+.015,gy+.055,3.045,-3.16,9.99,3.08,'B0AAA0',6)
# Three transverse ridges, with a gravel gap between each tent.
garage_length = 10 - gy
tent_depth = garage_length * (.915 - .076 - 2 * .046) / 3
for tent in range(3):
    street_edge = gy + garage_length * .076 + tent * (tent_depth + garage_length * .046)
    canal_edge = street_edge + tent_depth
    ridge_y = (street_edge + canal_edge) / 2
    for x0,x1 in [(-7.27,-5.43),(-5.40,-3.56)]:
        for edge_y,seam_y in [(street_edge,ridge_y-.012),(canal_edge,ridge_y+.012)]:
            panel([(x0,edge_y,3.18),(x1,edge_y,3.18),
                   (x1,seam_y,3.34),(x0,seam_y,3.34)])
    for x in (-7.27,-5.415,-3.56):
        for y,z in [(street_edge,3.18),(ridge_y,3.34),(canal_edge,3.18)]:
            beam((x,y,3.08),(x,y,z),.025,'666870',n=6)
box(-7.05,gy-.045,.1,-4.78,gy+.01,2.36,'504941')
box(-6.98,gy-.065,.12,-4.86,gy-.04,2.29,'C7C4AE')
for zz in np.arange(.45,2.27,.35):box(-6.98,gy-.078,zz,-4.86,gy-.066,zz+.017,'999C91')
box(-4.34,gy-.09,.11,-3.48,gy+.006,2.30,trim);box(-4.24,gy-.11,.16,-3.59,gy-.09,2.21,'B8C0B7')
box(-4.16,gy-.13,.82,-3.89,gy-.11,2.05,glass,7)
group('cutaway interior')
box(gx+.04,gy+.12,.09,-3.21,gy+.2,.23,'E2B689');box(gx+.06,gy+.1,.1,gx+.2,gy+.23,2.90,'D8B184')
box(-3.38,gy+.08,.1,-3.23,gy+.22,2.84,'BD896D')
# Installation diagram as solid objects. Faces are slightly angled toward the opening for inspection.
# Cable tray and conduit along the equipment wall.
box(gx+.144,gy+.27,2.30,gx+.23,gy+3.18,2.39,'9DAAA9')
for j in range(3):
    yy=gy+.74+j*.87
    line([(gx+.239,yy,2.32),(gx+.239,yy,2.23),(gx+.32,yy,2.17)],.021,'677980',0)
for i in range(3):
    yy=gy+.48+i*.87
    box(gx+.14,yy,1.14,gx+.44,yy+.70,2.19,'307CA2')
    box(gx+.44,yy+.025,1.18,gx+.47,yy+.675,2.15,'419CCE')
    box(gx+.47,yy+.06,1.72,gx+.485,yy+.64,1.77,'EC9E54')
    box(gx+.47,yy+.19,1.34,gx+.48,yy+.50,1.49,'254B5F')
    box(gx+.16,yy-.04,.16,gx+.72,yy+.72,.92,'515E68')
    box(gx+.72,yy,.20,gx+.735,yy+.68,.85,'73828B')
    box(gx+.735,yy+.19,.67,gx+.75,yy+.49,.75,'2B4650')
    beam((gx+.32,yy+.34,.92),(gx+.32,yy+.34,1.15),.034,'414749')
# steel gate and an unlettered wall lamp, visible from the driveway
group('gate')
for i in range(10):
    xx=-8.81+i*.126;box(xx,gy+.03,.02,xx+.119,gy+.15,1.65+rng.uniform(-.025,.025),'927B67',2)
box(-8.86,gy+.02,.02,-8.73,gy+.15,1.9,metal)
box(-8.84,gy+.055,1.83,-7.58,gy+.11,1.90,'777866')
box(-8.77,gy-.093,1.25,-8.56,gy+.05,1.58,'3E4B4A');box(-8.75,gy-.101,1.31,-8.58,gy-.096,1.48,'F5D78A',9)
group('charger')
box(-7.39,gy-.13,.83,-7.12,gy+.003,1.20,'353D45')
cable=[(-7.34,gy-.17,.99),(-7.44,gy-.23,.77),(-7.38,gy-.25,.60),(-7.22,gy-.26,.60),(-7.12,gy-.23,.76),(-7.14,gy-.19,.96)]
line(cable,.025,'2F363E')
# Ground, driveway pavers and clipped front border.
group('ground and hardscape')
box(-120,-100,-1.5,120,20.03,-.08,'7C9655',5)
box(-42,-10,-.10,42,-6.75,-.035,'8A9295',6);box(-42,-6.70,-.075,42,-4.83,-.018,'BA9684',1)
box(-8.8,-4.9,-.035,-2.75,gy+.01,.015,'958F83',6)
for j in range(7):
    yy=-4.57+j*.98
    for i in range(2):
        xx=-7.9+i*2.12;box(xx,yy,.015,xx+1.89,yy+.60,.038,rng.choice(['C0BCAC','B2B3AB','C6C1B3']),6)
box(-2.75,-4.6,-.06,3.2,-.22,.01,'615B4E',6)
box(-8.7,10,-.01,5.87,12.18,.18,'A39F91',6)
for step in range(2):box(-3.4,12.09+step*.22,-.04,3.36,12.40+step*.22,.14-step*.08,'B5AE9D',6)
box(-8.8,12.58,-.12,5.88,20.03,.0,turf,5)
# Timber retaining edge, small recessed deck and canal.
for i in range(97):
    xx=-10+i*.18;box(xx,20.43,-1.08,xx+.17,20.60,.015 if xx<-2.5 or xx>2.5 else -.63,rng.choice(['7B7161','897B65','6B695E']),2)
for i in range(125):
    xx=-11+i*.18;box(xx,21.88,-.86,xx+.17,22.61,-.74,'9E8B70' if i%3 else 'A79476',2)
for i in range(31):
    xx=-2.52+i*.164;box(xx,20.03,-.76,xx+.158,21.88,-.645,rng.choice(['A99A80','AC9981','AC9A7F']),2)
for i in range(3):
    box(-1.05,19.94+i*.29,-.70,1.05,20.28+i*.29,-.10-i*.195,'9D9383',2)
for x in np.arange(-10,10,.98):beam((x,22.40,-1.52),(x,22.40,-.74),.074,'5A5048',2)
box(-100,20.62,-1.43,100,68,-1.42,'588387',8)
for yy in np.arange(12.68,19.98,1.05):
    for xx in [-8.68,5.84]:box(xx-.1,yy,-.02,xx+.1,yy+.96,.045,'A59C87',6)
# Rear glazed veranda. Furniture is visible between slim mullions.
group('veranda')
box(-3.14,10.04,2.44,3.14,12.12,2.64,'3F5154')
for i in range(6):
    xx=-3.07+i*1.04
    box(xx,10.03,2.641,xx+.96,12.04,2.664,'80969A',7)
for xx in (-3.09,-1.57,1.51,3.07):box(xx-.045,12,.16,xx+.045,12.1,2.52,metal)
box(-3.1,12.038,2.44,3.1,12.14,2.64,'3C4F53')
for xx in (-2.98,1.89):
    for i in range(17):
        zz=.25+i*.123
        box(xx,12.03,zz,xx+1.03,12.13,zz+.064,'5A6C6C')
for xx in (-2.93,2.94):
    for yy in (10.09,11.03):box(xx-.03,yy,.20,xx+.03,yy+.9,2.40,'709595',7)
pane(-1.75,.34,10,.17,2.3,False,2);pane(.7,2.5,10,.25,2.24,False)
box(-.79,10.95,.82,.85,11.66,.91,'AA835A',2)
for xx in [-.66,.71]:
    for yy in [11.03,11.56]:box(xx,yy,.19,xx+.065,yy+.07,.83,metal)
def chair(x,y,seat,frame='D6C9A9',ground=.18):
    box(x-.26,y-.25,ground+.36,x+.26,y+.25,ground+.42,seat,2)
    box(x-.26,y+.20,ground+.41,x+.26,y+.26,ground+.85,seat,2)
    for xx in [-.21,.18]:
        for yy in [-.21,.17]:box(x+xx,y+yy,ground,x+xx+.045,y+yy+.045,ground+.4,frame)
chair(-.64,11.51,'B19875');chair(.73,11.52,'B19875')
# Spa on the garage end of rear terrace.
box(-6.77,10.17,.17,-4.72,12.03,.97,'958A74',2)
for zz in [.28,.44,.60,.76]:box(-6.78,12.025,zz,-4.71,12.054,zz+.018,'6A6A60')
box(-6.82,10.12,.97,-4.67,12.08,1.08,'737975');box(-5.78,10.13,1.08,-5.75,12.07,1.09,metal)
# Two white slatted sofas facing each other at deck level.
def sofa(x,y,side):
    col='EAE3CC';box(x-.42,y-.73,-.63,x+.42,y+.73,-.31,col)
    box(x-.37,y-.67,-.31,x+.37,y+.67,-.215,'D4D2BD')
    for zz in np.arange(-.22,.22,.087):
        box(x+side*.40-.035,y-.74,zz,x+side*.4+.035,y+.74,zz+.048,col)
    for yy in [-.72,.67]:
        box(x-.42,y+yy,-.3,x+.42,y+yy+.07,.03,col)
sofa(-1.69,21.10,-1);sofa(1.7,21.10,1);box(-.48,20.96,-.62,.46,21.57,-.34,'E6DECC')
# Pergola occupies the strip opposite the garage. The camera stands near its garden end.
group('side pergola')
for j in range(13):
    for i in range(5):
        xx=3.19+i*.51;yy=1.05+j*.51
        box(xx,yy,.02,xx+.505,yy+.505,.075,rng.choice(['888D88','91958E','8A8E8E','868B8C']),6)
for j in range(15):
    yy=.5+j*.71;box(3.18,yy,.02,5.93,yy+.70,.045,'909184',6)
for j in range(14):
    z=.10+j*.133;box(5.88,.52,z,5.99,9.76,z+.117,rng.choice(['BA986D','BEA079','AA8B67','C2A47D']),2)
for i in range(14):
    xx=3.19+i*.20;box(xx,.70,.055,xx+.185,.80,2.01,'92775A',2)
for yy in (.73,2.05,4.78,7.55,9.30):
    box(5.78,yy-.055,.015,5.91,yy+.065,2.45 if yy<7.6 else 1.99,'4F5145',2)
box(5.76,1.02,2.29,5.94,7.58,2.54,'5C5548',2);box(3.20,1.02,2.34,3.33,7.58,2.54,'A17850',2)
for yy in np.linspace(1.14,7.33,9):box(3.24,yy-.07,2.37,5.88,yy+.07,2.54,'B98957',2)
# Main table and bench planks, softened hue differences keep the pixel clusters legible.
for k in range(6):
    xx=4.03+k*.154;box(xx,2.32,.83,xx+.147,5.31,.915,rng.choice(['D5A467','CA955F','DCAB70']),2)
for xx in (4.08,4.80):
    for yy in (2.45,5.07):box(xx,yy,.072,xx+.105,yy+.115,.85,'AB7C4F',2)
for xx in (3.60,5.10):
    for k in range(2):box(xx+k*.169,2.42,.43,xx+k*.169+.164,5.19,.51,'B98E62',2)
    for yy in (2.61,4.93):box(xx+.05,yy,.074,xx+.25,yy+.1,.45,'A98059',2)
# Firewood stacked in a tall metal rack.
box(5.08,1.00,.075,5.78,1.48,1.81,'685446',2)
for xx in (5.06,5.74):box(xx,.99,.074,xx+.048,1.55,1.86,'544E46')
box(5.05,.99,1.82,5.80,1.56,1.88,'5B544B')
for j in range(10):
    for i in range(4):
        xx=5.16+i*.148+rng.uniform(-.026,.026);zz=.17+j*.164+rng.uniform(-.018,.018)
        beam((xx,1.12,zz),(xx,1.52+rng.uniform(-.025,.025),zz+.01),rng.uniform(.07,.092),rng.choice(['C48F57','CEA16D','D4AE75','AC7C4D']),2,n=6)
# The red kamado sits at the closed end.
bx,by=3.92,1.40
for dx in [-.20,.20]:
    for dy in [-.18,.18]:beam((bx+dx*1.13,by+dy*1.13,.10),(bx+dx*.8,by+dy*.8,.65),.03,'363B3E')
oval(bx,by,.76,.34,.34,.38,'A33832',12,n=18,rings=8)
oval(bx,by,.97,.346,.346,.235,'C8493A',12,n=18,rings=8)
beam((bx,by,.937),(bx,by,.982),.35,'3A3A3C',0,20)
beam((bx,by,1.19),(bx,by,1.26),.082,'333C40',0,12)
box(bx-.48,by-.18,.84,bx-.27,by+.20,.89,'6A5347',2)
box(bx+.27,by-.18,.84,bx+.52,by+.20,.89,'6A5347',2)
beam((bx-.14,by+.33,.96),(bx+.14,by+.33,.96),.025,'CDA572',2)
# String lights drape in three runs. Near bulbs appear as warm clusters at night.
lamps=[(-8.64,gy-.24,1.41,1.8),(-6.3,gy+.68,2.54,2.4),(-4.11,gy+.83,2.47,1.8),(-2.57,11.72,2.32,1.3),(1.93,11.68,2.30,1.3)]
for k in range(3):
    pts=[]
    for i in range(33):
        yy=1.10+i/32*6.32;xx=3.47+.985*k+.12*sin(yy*.73+2*k)
        zz=2.337-.18*abs(sin((yy-1.1)/6.32*2*pi))
        pts.append((xx,yy,zz))
    line(pts,.014,'3A4141')
    for i in (3,9,15,21,27,32):
        xx,yy,zz=pts[i];beam((xx,yy,zz-.10),(xx,yy,zz),.023,'484641',n=7)
        oval(xx,yy,zz-.143,.039,.039,.062,'FFE4AA',9,n=8,rings=4)
        lamps.append((xx,yy,zz-.215,.24))
# A little ceramic pot and a sprig, as in the long-table reference.
beam((4.56,3.54,.916),(4.56,3.54,1.08),.101,'B17C52',2,14,.123)
beam((4.56,3.54,1.056),(4.56,3.54,1.09),.127,'CF9B70',2,14)
for ii in range(12):
    a=ii*2.399;sz=rng.uniform(.16,.27);end=(4.56+cos(a)*.094,3.54+sin(a)*.095,1.085+sz)
    beam((4.56,3.54,1.07),end,.008,'647248',4,4)
    for j in (1,2,3):
        tt=j/3;xx=4.56+(end[0]-4.56)*tt;yy=3.54+(end[1]-3.54)*tt;zz=1.07+sz*tt
        tri((xx,yy,zz),(xx+.04*cos(a+.9),yy+.04*sin(a+.9),zz+.04),(xx+.10*cos(a),yy+.10*sin(a),zz+.011),4,'759559')
# A few long wood-grain marks and round knots run along the tabletop.
for i in range(34):
    xx=4.045+rng.random()*.884;yy=2.36+rng.random()*2.8;ll=rng.uniform(.05,.34)
    tri((xx,yy,.9158),(xx+.005,yy+ll*.28,.9158),(xx-.002,yy+ll,.9158),2,'A78059')
# Red 2024 Model 3 Performance Highland, parked nose toward the street.
group('Tesla')
cx,cy=-5.95,-.36
stations=[(-2.25,.64,.43,.49),(-2.16,.83,.36,.61),(-1.77,.90,.31,.73),(-1.22,.94,.29,.78),(-.79,.93,.29,.83),(.58,.935,.29,.87),(1.28,.92,.30,.85),(1.92,.88,.34,.83),(2.13,.77,.42,.76)]
def bodyrow(y,w,bot,top):
    return [(cx-w*.82,cy+y,bot),(cx-w,cy+y,bot+.145),(cx-w*.987,cy+y,top-.085),(cx-w*.82,cy+y,top),(cx+w*.82,cy+y,top),(cx+w*.987,cy+y,top-.085),(cx+w,cy+y,bot+.145),(cx+w*.82,cy+y,bot)]
rows=[bodyrow(*s) for s in stations]
for a,b in zip(rows,rows[1:]):
    for k in range(8):quad(a[k],b[k],b[(k+1)%8],a[(k+1)%8],12,['812F3A','AE3841','C8464A','DA5551','D14D4B','B73B42','8F303E','532E3A'][k])
for row in (rows[0],rows[-1]):
    for i in range(1,7):tri(row[0],row[i],row[i+1],12,'B23D43')
canopy=[(-1.06,.79,.79,.81),(-.39,.69,.82,1.32),(.28,.65,.84,1.43),(.89,.68,.86,1.39),(1.68,.79,.84,.89)]
def cabin(y,w,low,high):
    return [(cx-.85,cy+y,low),(cx-w,cy+y,high),(cx,cy+y,high+.045),(cx+w,cy+y,high),(cx+.85,cy+y,low)]
cr=[cabin(*s) for s in canopy]
for j,(a,b) in enumerate(zip(cr,cr[1:])):
    for k in range(4):
        quad(a[k],b[k],b[k+1],a[k+1],11,'2B4351' if k in (1,2) else '3B5560')
for s in [-1,1]:
    line([(row[0 if s<0 else 4]) for row in cr],.023,'B93D48',12)
    line([(row[1 if s<0 else 3]) for row in cr],.034,'A43C45',12)
    beam((cx+s*.86,cy+.31,.85),(cx+s*.65,cy+.28,1.41),.035,'26363D')
    for yy in (-1.38,1.32):
        beam((cx+s*.79,cy+yy,.39),(cx+s*.946,cy+yy,.39),.325,'29313B',n=20)
        beam((cx+s*.95,cy+yy,.39),(cx+s*.953,cy+yy,.39),.231,'46505A',n=16)
        box(cx+s*.957-.004,cy+yy-.154,.32,cx+s*.957+.004,cy+yy-.076,.47,'B52C33')
        for i in range(10):
            a=i*2*pi/10
            beam((cx+s*.961,cy+yy,.39),(cx+s*.963,cy+yy+.209*cos(a),.39+.209*sin(a)),.018,'46515A',n=5)
    for yy in [-.14,.92]:box(cx+s*.928-.014,cy+yy,.77,cx+s*.928+.014,cy+yy+.15,.8,'373E44')
    oval(cx+s*.99,cy-.63,.92,.13,.18,.065,'BD4548',12)
    quad((cx+s*.78,cy-2.13,.624),(cx+s*.37,cy-2.236,.572),
         (cx+s*.43,cy-2.217,.598),(cx+s*.83,cy-2.04,.651),0,'D7E2D8')
    quad((cx+s*.78,cy-2.141,.52),(cx+s*.72,cy-2.18,.51),
         (cx+s*.73,cy-2.18,.366),(cx+s*.79,cy-2.14,.389),0,'26313B')
box(cx-.66,cy-2.27,.301,cx+.66,cy-2.18,.335,'303640')
box(cx-.72,cy+1.99,.805,cx+.72,cy+2.11,.847,'35383C')
box(cx-.19,cy-2.269,.384,cx+.19,cy-2.25,.476,'E4B04F')
box(cx-.53,cy-2.265,.325,cx+.53,cy-2.24,.367,'3D3C40')
# Nearby houses keep the views grounded in the neighbourhood.
group('neighbours')
for cc,ff,bb,ww,ee,pp in [(-13.8,.8,9.9,6.0,5.10,8.25),(11.65,1.6,10.5,6.5,5.58,8.95),(-23.1,2.1,11.3,6.0,5.2,8.7),(22.8,.3,9,6.1,5.25,8.76),(-9.3,-33,-25.7,5.2,4.65,7.82),(5.9,-34,-26.3,5.35,4.85,7.75),(17.1,-34,-25.0,5.35,4.85,7.75)]:
    shell(cc,ff,bb,ww,ee,pp,rng.choice(['AD806B','A57765','A77E6E']),'627078')
    for yy,fr in [(ff,True),(bb,False)]:
        pane(cc-1.6,cc-.6,yy,3.1,4.43,fr);pane(cc+.39,cc+1.57,yy,3.1,4.43,fr)
        pane(cc-.97,cc+1.22,yy,.21,1.96,fr,2)
    for wall,sign in [(cc-ww*.5-.013,-1),(cc+ww*.5+.013,1)]:
        for frac in (.27,.73):
            yy=ff+(bb-ff)*frac
            wall_x_window(wall,yy,yy+.68,.30,2.06,sign)
            wall_x_window(wall,yy+.19,yy+.57,3.24,4.56,sign)
        for yy in (ff+.06,bb-.06):beam((wall,yy,.03),(wall,yy,ee),.041,'87918A')
# Foliage is made from grouped leaf masses and small, irregular leaf sprays.
leafcols=['477754','527F50','62894B','779448','799A54','55844D','6F954B'];darkleaf=['436950','477657','64845A','558155']
# Store canopy envelopes so the Blender scene can substitute detailed foliage.
leaf_clusters = []
def leaves(x,y,z,rx,ry,rz,cols=leafcols,n=11):
    first_face = len(groups[current])
    oval(x,y,z,rx,ry,rz,rng.choice(cols),4,8,5,.15)
    for idx in range(n*5):
        a=rng.random()*2*pi; v=rng.uniform(-.96,.95); rr=math.sqrt(1-v*v);xx=x+rx*cos(a)*rr*.99;yy=y+ry*sin(a)*rr*.99;zz=z+rz*v; ww=min(rx,ry)*rng.uniform(.09,.21); hh=ww*rng.uniform(.7,1.65)
        col=rng.choice(cols+['839E59','769852'] if v>-.1 else cols);v1=(-sin(a)*ww,cos(a)*ww);quad((xx-v1[0],yy-v1[1],zz),(xx+.028*cos(a),yy+.028*sin(a),zz+hh),(xx+v1[0],yy+v1[1],zz+.013),(xx+.02*cos(a),yy+.02*sin(a),zz-hh*.39),4,col)
    for j in range(n):
        a=rng.random()*2*pi;vz=rng.uniform(-.78,.9);rr=math.sqrt(1-vz*vz)
        xx=x+rx*cos(a)*rr*.82;yy=y+ry*sin(a)*rr*.82;zz=z+rz*vz
        oval(xx,yy,zz,rx*rng.uniform(.18,.35),ry*rng.uniform(.18,.35),rz*rng.uniform(.14,.31),rng.choice(cols),4,6,4,.24)
    leaf_clusters.append((current, first_face, len(groups[current]), (x,y,z), (rx,ry,rz), cols))
def tree(x,y,h,w,column=False):
    beam((x,y,.03),(x+.055,y-.017,h*.87),max(.055,h*.024),'7B6750',2,7,.025)
    for j in range(7):
        a=j*2.398;v=j/7
        dx=cos(a)*w*(.52-.20*v);dy=sin(a)*w*(.52-.20*v)
        zz=h*(.32+.53*v) if column else h*(.58+.31*v)
        beam((x,y,zz-h*.23),(x+dx,y+dy,zz),h*.013,'74664E',2,n=5,r2=.014)
        leaves(x+dx,y+dy,zz,w*(.58 if column else .79),w*(.60 if column else .76),h*(.21 if column else .17),n=10)
    leaves(x+.01,y,h*.91,w*.43,w*.48,h*.15,n=8)
def hedge(x1,y1,x2,y2,z,w):
    d=math.hypot(x2-x1,y2-y1);n=max(2,round(d/.42))
    for i in range(n+1):
        t=i/n;xx=x1+(x2-x1)*t;yy=y1+(y2-y1)*t
        leaves(xx,yy,z*.56,w*rng.uniform(.87,1.05),w*rng.uniform(.86,1.07),z*rng.uniform(.46,.56),n=3)
group('planting')
hedge(-2.61,-4.61,3.45,-4.61,.66,.37);hedge(3.4,-4.61,3.44,-.21,.67,.36)
# Corten planters stand in a row parallel to the street; each has its own uplight.
pear_positions = (-1.77, .03, 1.84)
for x in pear_positions:
    y = -3.02
    box(x-.54,y-.54,.01,x+.54,y+.54,.58,'A65D3B')
    box(x-.51,y-.51,.578,x+.51,y+.51,.59,'504B38',5)
    tree(x, y, 3.18, .68)
    lens = (x+.22, y-.23, .64)
    beam((lens[0],lens[1],.585),lens,.052,'55524B')
    oval(*lens,.039,.039,.019,'FFDF9A',9)
    lamps.append((*lens,.82))
tree(3.08,-1.20,2.72,.72)
for j in range(32):
    xx=rng.uniform(-2.57,3.15);yy=rng.uniform(-4.2,-.48)
    if abs(yy+3.02)>.64 or all(abs(xx-x)>.64 for x in pear_positions):
        leaves(xx,yy,rng.uniform(.18,.34),.24,.27,rng.uniform(.16,.36),rng.choice([leafcols,darkleaf,['83956F','9DA777','8B9A74']]),n=4)
for xx in (-2.7,2.49):tree(xx,20.04,4.1,.64,True)
hedge(-8.35,10.25,-8.40,19.7,1.24,.42)
for yy in (11.5,14.6,17.3):tree(-8.39,yy,2.55,.59,True)
for yy in (9.06,12.6,16.4):leaves(5.76,yy,.62,.54,.62,.62)
for j in range(36):
    xx=rng.choice([rng.uniform(-8.3,-2.82),rng.uniform(2.88,5.5)]);yy=rng.uniform(19.83,20.35)
    leaves(xx,yy,.20,.21,.19,.19,rng.choice([darkleaf,leafcols]),n=1)
for yy in (1.82,4.92,7.10):
    for j in range(8):
        z=.4+j*.26;xx=5.72-.07*sin(j*1.9);y=yy+.12*sin(j*1.7)
        beam((xx,y,z-.22),(xx-.01,y+.03,z),.018,'697748',n=4)
        leaves(xx,y,z,.13,.19,.14,n=2)
for j in range(23):
    xx=rng.uniform(3.4,5.6);yy=rng.uniform(.77,1.18)
    leaves(xx,yy,1.72+rng.uniform(-.15,.16),.19,.22,.30,n=3)
for xx in [-18,-14,14,18,27,-27,30]:
    tree(xx,rng.uniform(9.5,17),rng.uniform(3.5,5.5),rng.uniform(1.4,2.3))
# Trees further down the street separate the houses from the horizon.
for j in range(38):
    xx=-53+j*2.9;yy=-37+rng.uniform(-2,2)
    leaves(xx,yy,2.0+rng.random(),1.8+rng.random(),1.7,1.5+rng.random(),darkleaf,n=3)
for side in [-1,1]:
    xx=side*22
    for j in range(17):
        yy=-24+j*2.5
        leaves(xx,yy,1.0+rng.random(),2,1.8,1.3+rng.random(),darkleaf,n=3)
# Timber fence and young trained trees along the garage side of the lawn.
for yy in np.arange(11.1,19.7,1.52):
    box(-8.57,yy,-.04,-8.47,yy+.10,1.75,'886C50',2)
for zz in (.54,1.12,1.62):beam((-8.5,11.2,zz),(-8.5,19.8,zz),.023,'898271',2,5)
# Garden flowers, grasses and reeds catch the rim light in small pixel clusters.
def tuft(x,y,z,h,col):
    for j in range(7):
        a=rng.uniform(0,2*pi);r=rng.uniform(.04,.19);xx=x+cos(a)*r;yy=y+sin(a)*r;sz=rng.uniform(.4,1)*h
        tri((x-.022,y,z),(x+.024,y+.012,z),(xx,yy,z+sz),4,col)
flowers=['D8B5CA','AF8EBC','DCCBA8','D3C58A','AB98BF']
for j in range(170):
    xx=rng.uniform(-2.5,3.12);yy=rng.uniform(-4.2,-.5);zz=rng.uniform(.35,.67)
    if j%3==0:tuft(xx,yy,.01,.60,'A5A26F')
    else:oval(xx,yy,zz,.044,.041,.064,rng.choice(flowers),4,5,3)
for j in range(75):
    xx=rng.choice([rng.uniform(-8.7,-2.82),rng.uniform(2.88,5.82)])
    tuft(xx,rng.uniform(20.13,20.43),.015,rng.uniform(.24,.52),rng.choice(['B2AF72','809151','989C5E']))
# Store reusable geometry; each view renders exactly the same property and cameras.
views={
'driveway':((-8.5,-16.65,4.45),(-1.66,1.41,3.53),46),
'canal':((1.85,37.4,4.02),(-.42,11.95,2.01),44),
'garage-detail':((-2.83,-5.35,3.48),(-6.80,4.35,1.19),31),
'pergola':((4.88,7.09,1.48),(4.40,1.99,1.20),71)}
def write_assets(dest):
    dest.mkdir(exist_ok=True,parents=True)
    for model,hidden in [('exterior', {'cutaway interior'}), ('empty-drive', {'cutaway interior','Tesla'}), ('cut', {'garage closed'})]:
        records=[t for k,v in groups.items() if k not in hidden for t in v]
        with (dest/(model+'.mesh')).open('wb') as f:
            f.write(struct.pack('<i',len(records)))
            for row in records:f.write(struct.pack('<12fi',*row))
    for name,(pos,look,field) in views.items():
        with (dest/(name+'.camera')).open('w') as f:
            print(*pos,*look,field,file=f)
            for l in lamps: print(*l,file=f)
if __name__=='__main__':write_assets(Path(sys.argv[1]))
