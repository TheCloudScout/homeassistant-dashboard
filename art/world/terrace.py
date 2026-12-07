"""Garden paving and the frameless sliding glass at the Cube."""

import math
import random

import geometry as g
from materials import CUBE_GLASS, TERRACE_STONE
from plot_layout import LEFT
from seating import inside


def stone_course(x0, x1, y0, y1, bottom, top, width, origin, colours, rng):
    """Lay cut ends, narrow recessed joints and a 2 mm eased edge on each slab."""
    g.box(x0+.006,y0+.006,bottom,x1-.006,y1-.006,top-.012,'5C5B55')
    for i in range(math.floor((x0-origin)/width),math.ceil((x1-origin)/width)):
        left=max(x0,origin+i*width)+.0018
        right=min(x1,origin+(i+1)*width)-.0018
        if right-left < .008:
            continue
        a,b=y0+.0018,y1-.0018
        rim=[(left,a),(right,a),(right,b),(left,b)]
        face=[(left+.002,a+.002),(right-.002,a+.002),(right-.002,b-.002),(left+.002,b-.002)]
        colour=rng.choice(colours)
        g.quad(*[(x,y,top) for x,y in face],TERRACE_STONE,colour)
        for j in range(4):
            k=(j+1)%4
            g.quad((*rim[j],bottom),(*rim[k],bottom),(*rim[k],top-.002),(*rim[j],top-.002),
                   TERRACE_STONE,colour)
            g.quad((*rim[j],top-.002),(*rim[k],top-.002),(*face[k],top),(*face[j],top),
                   TERRACE_STONE,colour)


def garden_paving():
    legacy={g.rgb('A39F91'),g.rgb('B5AE9D')}
    g.groups['ground and hardscape']=[r for r in g.groups['ground and hardscape'] if not
        (r[9:12] in legacy and inside(r,-8.71,9.99,-.05,5.88,12.63,.181))]
    g.group('Garden terrace paving')
    tones=('F0F0ED','E4E4E1','F4F3EF','EAE9E5','EAECE9')
    rng=random.Random(1751)
    # The last strip of the landing continues outside the glass track.
    for j in range(4):
        y=10+j*.60
        stone_course(LEFT+.18,5.87,y,y+.60,-.01,.18,.60,-3.30,tones,rng)
    for j in range(2):
        y=12.4+j*.30
        stone_course(-4.20,3.60,y,y+.30,-.04,.12-.06*j,.90,-4.20+.45*j,tones,rng)


def cube_front():
    # The intermediate uprights in the blockout were heavy posts. Here the centre
    # is closed by overlapping glass leaves running in one aluminium floor track.
    g.groups['veranda']=[r for r in g.groups['veranda'] if not any(
        inside(r,x-.046,11.999,.159,x+.046,12.101,2.521) for x in (-1.57,1.51))]
    g.group('Cube sliding glass')
    g.box(-3.035,11.963,.178,3.035,12.039,.204,'A3A4A1')
    g.box(-3.035,11.980,.204,3.035,12.027,.213,'555E60')
    for i in range(6):
        x=-3.025+i*1.008
        y=11.982+.009*(i%3)
        g.quad((x,y,.209),(x,y,2.438),(x+1.015,y,2.438),(x+1.015,y,.209),
               CUBE_GLASS,'DBE2DF')
        g.box(x,y-.002,.21,x+.005,y+.003,2.432,'83938E')
