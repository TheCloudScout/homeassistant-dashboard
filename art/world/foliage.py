"""Build tapered sprigs from the study's planting envelopes for close camera passes."""

import math
import random

import geometry as g
from plot_layout import LEFT
from tree_details import open_tree, pillar_tree


DOCK_TREES = ((-2.82, 19.14), (2.82, 19.14))
FENCE_TREES = tuple((LEFT+.72, y) for y in (12.25, 15.30, 18.35))
GARDEN_TREES = ((5.25, 8.38), (3.93, 12.89))
OLD_TREES = ((-2.70, 20.04), (2.49, 20.04), (-8.39, 11.5),
             (-8.39, 14.6), (-8.39, 17.3))
OLD_BARK = {g.rgb('7B6750'), g.rgb('74664E')}


def sprigs(center, radii, palette, rng):
    x,y,z = center
    rx,ry,rz = radii
    count = max(15, round(205*(rx*ry + ry*rz + rx*rz)/3))
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        h = rng.uniform(-1, 1)
        ring = math.sqrt(1-h*h)
        reach = rng.uniform(.72, 1.12)
        dx,dy,dz = rx*ring*math.cos(a)*reach, ry*ring*math.sin(a)*reach, rz*h*reach
        tip = (x+dx, y+dy, z+dz)
        root = (x+dx*.21, y+dy*.21, z+dz*.21-.11*rz)
        # Slim two-sided twigs remain visible through small gaps in the canopy.
        g.quad((root[0]-.006,*root[1:]),(root[0]+.006,*root[1:]),
               (tip[0]+.002,*tip[1:]),(tip[0]-.002,*tip[1:]),2,'675438')
        tint = rng.choice(palette)
        for j in range(10):
            t = .28+.075*j
            bx = root[0]+(tip[0]-root[0])*t
            by = root[1]+(tip[1]-root[1])*t
            bz = root[2]+(tip[2]-root[2])*t
            yaw = a + (-1 if j%2 else 1)*rng.uniform(.67,1.5)
            length = rng.uniform(.065,.112)
            width = length*rng.uniform(.22,.37)
            lx,ly = math.cos(yaw)*length,math.sin(yaw)*length
            wx,wy = -math.sin(yaw)*width,math.cos(yaw)*width
            rise = rng.uniform(-.04,.065)
            mid = (bx+lx*.5,by+ly*.5,bz+rise*.5+.006)
            left = (mid[0]+wx,mid[1]+wy,mid[2]-.012)
            right = (mid[0]-wx,mid[1]-wy,mid[2]-.012)
            end = (bx+lx,by+ly,bz+rise)
            base = (bx,by,bz)
            g.quad(base,left,end,mid,4,tint)
            g.quad(base,mid,end,right,4,rng.choice(palette) if j%3==0 else tint)


def replace_canopies():
    rng = random.Random(3347)
    # Off-property envelopes belong to the old neighbourhood horizon.
    old = g.groups['planting']
    retained = []
    last = 0
    for group,start,end,center,radii,colours in g.leaf_clusters:
        if group != 'planting':
            continue
        retained.extend(old[last:start])
        last = end
        x,y,z = center
        if z > .73 and any(math.hypot(x-a, y-b) < .55 for a,b in OLD_TREES):
            continue
        if -8.95 <= x <= 6.13 and -4.97 <= y <= 20.62:
            g.group('Leaf sprays')
            if x < -8 and 10.2 <= y <= 19.8 and z < .73:
                # The garage-side border sits well below the three trained trees.
                center = (LEFT+(x+8.88),y,z*.38)
                radii = (radii[0]*.77,radii[1],radii[2]*.40)
            sprigs(center,radii,colours,rng)
    retained.extend(old[last:])
    training_frame = {g.rgb('886C50'), g.rgb('898271')}
    def old_tree_wood(row):
        if row[12] != 2:
            return False
        if row[9:12] in training_frame and -8.6 < row[0] < -8.4 and row[1] >= 11:
            return True
        return (row[9:12] in OLD_BARK and
                any(math.hypot(row[0]-x, row[1]-y) < .59 for x,y in OLD_TREES))
    g.groups['planting'] = [row for row in retained if not old_tree_wood(row)]

    for i,(x,y) in enumerate(DOCK_TREES):
        g.group(f'Dock hornbeam {i+1}')
        pillar_tree(x, y, 3.77+i*.07, .48, 7103+i*37)
    for i,(x,y) in enumerate(FENCE_TREES):
        g.group(f'Fence tree {i+1}')
        open_tree(x, y, .02, 3.37+.13*math.sin(i*2), .95, 7049+i*23)
    for i,(x,y) in enumerate(GARDEN_TREES):
        g.group(f'Garden hornbeam {i+1}')
        pillar_tree(x, y, 3.63+i*.13, .48, 7463+i*61)
