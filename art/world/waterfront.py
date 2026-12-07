"""Canal landing from the overhead and waterside photos. Z=0 is the lawn."""

import math
import random

import geometry as g
from plot_layout import LEFT, RIGHT
from seating import waterside_furniture
from terrace import stone_course

BAY = 2.48
LANDING, BANK, EDGE = 18.18, 20.40, 21.38
DECK, WATER = -.55, -1.25


def cut_out_legacy_deck():
    # Replace the whole old waterfront as one assembly, including its supports and steps.
    def keep(row):
        ys = row[1:9:3]
        rear_lawn_slab = min(ys) >= 12.58 and max(ys) == 20.03
        return max(ys) < 19.94 and not rear_lawn_slab

    g.groups['ground and hardscape'] = [r for r in g.groups['ground and hardscape'] if keep(r)]
    g.groups['veranda'] = [r for r in g.groups['veranda'] if max(r[1:9:3]) < 19.94]



def make_waterfront():
    rng = random.Random(5816)
    cut_out_legacy_deck()
    g.group('Bank and lawn')
    # A U-shaped bank makes room for the recessed lounge and its wide stone steps.
    for x1,x2,front in ((LEFT,-BAY,BANK),(-BAY,BAY,LANDING),(BAY,RIGHT,BANK)):
        g.box(x1,12.54,-1.42,x2,front,-.085,'544C42',6)
        g.box(x1,12.54,-.085,x2,front,0,'648443',15)
    # Low timber retaining faces flank the bay. The front edge stays at one elevation.
    for x1,x2 in ((LEFT,-BAY),(BAY,RIGHT)):
        g.group('Timber retaining boards')
        count = math.ceil((x2-x1)/.14)
        for i in range(count):
            x = x1+i*(x2-x1)/count
            g.box(x,BANK-.065,DECK-.08,x+(x2-x1)/count-.003,BANK+.015,-.026,
                  rng.choice(['9B806A','A88D73','AA907D']),16)
        g.group('Timber retaining caps')
        g.box(x1,BANK-.12,-.041,x2,BANK+.038,.012,'AD9681',16)
        g.box(x1,BANK+.016,-.118,x2,BANK+.034,-.046,'AB896D',16)
        g.group('Retaining cap bolts')
        for i in range(math.floor((x2-x1)/.34)):
            x=x1+.13+i*.34
            g.beam((x,BANK+.032,-.078),(x,BANK+.040,-.078),.011,'B5B5AA',0,10)
    for x in (-BAY,BAY):
        g.group('Timber retaining boards')
        count=round((BANK-LANDING)/.14)
        for i in range(count):
            y=LANDING+i*(BANK-LANDING)/count
            g.box(x-.026,y,DECK-.03,x+.026,y+(BANK-LANDING)/count-.003,-.02,
                  rng.choice(['9B806A','A88D73','AA907D']),16)
        g.group('Timber retaining caps')
        g.box(x-.065,LANDING,-.048,x+.065,BANK,.018,'AD9681',16)
    g.group('Stone steps from lawn')
    for i in range(3):
        top = -(i+1)*.138
        stone_course(-BAY+.065,BAY-.065,LANDING+i*.27,LANDING+(i+1)*.27,DECK-.04,top,
                     .966,-BAY+.065+(i%2)*.483,('ABB0B2','A7ACAF','A2A7AA'),rng)
    g.group('Continuous timber landing')
    # The same board pitch crosses the whole frontage. In the central bay each board
    # reaches the foot of the steps. On either wing it ends at the timber retaining cap.
    for x1,x2,inner in ((LEFT,-BAY,BANK+.015),(-BAY,BAY,LANDING+.81),(BAY,RIGHT,BANK+.015)):
        n = round((x2-x1)/.144)
        w = (x2-x1)/n
        for i in range(n):
            x = x1+i*w
            g.box(x,inner,DECK-.047,x+w-.004,EDGE,DECK,
                  rng.choice(['E7DED4','EADFD3','F2E9DF','E5DED9','E9DDD1']),16)
    g.group('Dock structure')
    g.box(LEFT,EDGE-.10,DECK-.14,RIGHT,EDGE-.018,DECK-.048,'6D6457',2)
    for x in [LEFT+.12+i*.96 for i in range(1+math.floor((RIGHT-LEFT-.24)/.96))]:
        g.box(x-.047,EDGE-.19,WATER-.20,x+.047,EDGE-.092,DECK-.048,'665F50',2)
    g.box(LEFT,EDGE-.11,WATER-.09,RIGHT,EDGE-.055,WATER+.16,'746D5C',2)
    g.group('Deck marker lights')
    for x in (-7.6,-4.8,-1.1,2.1,4.9):
        g.beam((x,EDGE-.12,DECK-.002),(x,EDGE-.12,DECK+.006),.033,'93948C',0,12)
        g.beam((x,EDGE-.12,DECK+.006),(x,EDGE-.12,DECK+.008),.021,'FFDEA0',9,12)
    g.group('Canal water surface')
    g.box(LEFT,BANK-.02,-1.48,RIGHT,23.22,WATER,'274846',8)
    waterside_furniture(DECK, EDGE)


def board_uvs(triangles, u, v):
    # Each plank is a twelve-triangle box. Keep both cap triangles on one of the
    # four photographed wood strips and vary the starting point along its grain.
    rng = random.Random(4812)
    for start in range(0,len(triangles),12):
        faces = slice(start,start+12)
        coords = triangles[faces].transpose(2,0,1)
        thin,wide,long = sorted(coords,key=lambda axis:axis.max()-axis.min())
        across = (wide-wide.min())/(wide.max()-wide.min())
        strip = rng.randrange(4)
        u[faces] = (strip+.025+.95*across)/4
        v[faces] = rng.uniform(0,2) + rng.choice((-1,1)) * (long-long.min()+thin-thin.min())/1.65
