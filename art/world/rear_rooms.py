"""Garden-facing openings, furnished room sets, and daylight entering through the glass."""

import random

import bpy

import geometry as g
from front_elevation import (FRONT, SIDE, Wall, plant, room,
                             surround, wall_with_openings)
from kitchen import rear_kitchen
from seating import inside
from sunshades import PATIO_WINDOWS


# Distances along each wall are measured left to right as seen from outside.
GARDEN = Wall(opposite=True)
PERGOLA_SIDE = Wall(side=True, opposite=True)
OLD_GARDEN_WINDOWS = ((-2.50,-.70,.25,2.24),(-.34,1.75,.17,2.30))
UPSTAIRS = ((-1.47,.32,3.55,4.98),(1.20,2.10,3.55,4.98),(-.35,.25,6.45,7.80))
GARDEN_DOORS = (-2.39,2.23,.17,2.35)
# Two sources approximate daylight across the fixed sidelights and the two doors.
DOOR_LIGHTS = ((-2.39,-.08,.17,2.35),(-.08,2.23,.17,2.35))
SIDE_WINDOWS = tuple((10-hi,10-lo,.16,2.30) for lo,hi in ((1.0,1.85),*PATIO_WINDOWS.values()))
UTILITY = (5.92,6.68,.30,2.13)


def remove_old_windows():
    # The archived panes include solid backing plates, trim and a painted curtain.
    # Match the old window envelopes without removing glazing or furniture in the Cube.
    def old_sash(row, spans):
        return any(inside(row,-b-.071,10.02,lo-.081,-a+.071,10.156,hi+.071)
                   for a,b,lo,hi in spans)
    def old_shell(row):
        xs,ys=row[:9:3],row[1:9:3]
        return (row[12]==1 and (all(abs(y-10)<1e-5 for y in ys)
                                or all(abs(x-3.175)<1e-5 for x in xs)))
    def side_sash(row):
        # These are the archived window positions, before the second patio
        # opening was placed against the brick pier in the construction photo.
        return any(inside(row,3.169,y-.001,.159,3.244,y+.851,2.301) for y in (1.0,6.6,8.8))
    g.groups['house'] = [r for r in g.groups['house'] if not (
        old_shell(r) or old_sash(r,UPSTAIRS) or side_sash(r))]
    g.groups['veranda'] = [r for r in g.groups['veranda'] if not old_sash(r,OLD_GARDEN_WINDOWS)]
    # The garage's rear wall is a solid 130 mm slab. Its floor and cutaway wall are separate.
    g.groups['garage permanent'] = [r for r in g.groups['garage permanent'] if not (
        old_sash(r,(UTILITY,)) or
        (r[9:12]==g.rgb(g.brick) and inside(r,g.gx,9.87,.10,-3.17,10,2.88)))]


def book_row(wall, start, depth, level, count):
    colours=('53675F','A76449','D0BDA0','4F6173','B48E58','77745F')
    for i in range(count):
        u=start+i*.046
        height=(.25,.29,.23,.31)[i%4]
        wall.box(u,depth,level,u+.040,depth+.15,level+height,colours[i%len(colours)])
        wall.box(u+.004,depth-.0015,level+.061,u+.036,depth,level+.068,'D9CBB0')


def garden_doors(rng):
    # White double doors, flanked by fixed full-height sidelights, share one opening.
    a,b,lo,hi=GARDEN_DOORS
    surround(GARDEN,a,b,lo,hi,rng)
    centre=(a+b)/2
    for u,width in ((centre-1.0,.103),(centre,.087),(centre+1.0,.103)):
        GARDEN.box(u-width/2,.072,lo+.045,u+width/2,.160,hi-.045,'E1E0D6')
        GARDEN.box(u-width/2-.008,.108,lo+.08,u-width/2,.145,hi-.08,'626963')
    for left,right in ((centre-.955,centre-.044),(centre+.044,centre+.955)):
        GARDEN.box(left,.076,lo+.059,right,.145,lo+.161,'D6D8CE')
        GARDEN.box(left,.075,hi-.124,right,.145,hi-.060,'DADDD3')
    u=centre-.077
    GARDEN.box(u-.015,.052,1.03,u+.015,.077,1.18,'8A8F88')
    GARDEN.rail((u,.055,1.145),(u,.013,1.145),.012,'B5B9AF')
    GARDEN.rail((u,.013,1.145),(u-.092,.013,1.145),.012,'B5B9AF')


def upstairs_rooms(rng):
    # The study, narrow landing and attic each have a separate sill and sightline.
    for span,index in zip(UPSTAIRS,(1,5,4)):
        room(GARDEN,span,index,rng)
    a,b,lo,hi = UPSTAIRS[0]
    GARDEN.box(a+.06,.62,lo+.26,a+.71,.93,lo+.32,'AA8862',2)
    book_row(GARDEN,a+.11,.71,lo+.32,8)
    for u in (a+.11,a+.65):
        GARDEN.box(u,.68,lo,u+.033,.72,lo+.26,'78634F',2)
    a,b,lo,hi = UPSTAIRS[1]
    GARDEN.box(a+.07,.54,lo+.38,b-.06,.91,lo+.42,'BFAC90',2)
    book_row(GARDEN,a+.10,.61,lo+.42,5)
    plant(GARDEN,b-.22,.71,lo+.42,.52,rng)


def build_rear_rooms():
    remove_old_windows()
    rng=random.Random(389)
    g.group('Garden and pergola-side masonry')
    wall_with_openings(GARDEN,-3.175,3.175,lambda u:9.18-abs(u)*3.73/3.175,(GARDEN_DOORS,)+UPSTAIRS,(0,))
    wall_with_openings(PERGOLA_SIDE,0,10,lambda u:5.45,SIDE_WINDOWS)
    a,b,lo,hi=UTILITY
    for u,v,z,h in ((3.17,a,.10,2.88),(b,-g.gx,.10,2.88),(a,b,.10,lo),(a,b,hi,2.88)):
        GARDEN.box(u,0,z,v,.13,h,g.brick,1)
    g.group('Garden window frames and clear glazing')
    garden_doors(rng)
    for span in UPSTAIRS:
        surround(GARDEN,*span,rng)
    for span in SIDE_WINDOWS:
        surround(PERGOLA_SIDE,*span,rng)
    surround(GARDEN,*UTILITY,rng)
    GARDEN.box(a+.065,.094,lo+.065,b-.065,.141,.86,'CDC9BB')
    rear_kitchen(GARDEN,PERGOLA_SIDE,SIDE_WINDOWS[1:])
    g.group('Garden rooms and furnishings')
    upstairs_rooms(rng)
    # The frontmost side opening and the garage door look into their own spaces.
    room(PERGOLA_SIDE,SIDE_WINDOWS[0],5,rng)
    g.group('Garage utility window set')
    room(GARDEN,UTILITY,5,rng)
    GARDEN.box(a+.02,.61,.96,b-.04,.94,1.0,'AC9C81',2)
    book_row(GARDEN,a+.07,.68,1.0,4)


def window_lighting(col, rig, light):
    # Only the room sets receive this bounced sky, preserving the exposure on the brick.
    receivers=bpy.data.collections.new('Window daylight receivers')
    for name in ('Street rooms and French balconies','Garden rooms and furnishings','Garage utility window set','Rear kitchen and dining room'):
        receivers.objects.link(bpy.data.objects[name])
    openings = ([(Wall(),s) for s in FRONT] + [(Wall(side=True),s) for s in SIDE]
                + [(GARDEN,s) for s in DOOR_LIGHTS+UPSTAIRS+(UTILITY,)]
                + [(PERGOLA_SIDE,s) for s in SIDE_WINDOWS])
    for i,(wall,span) in enumerate(openings):
        a,b,lo,hi=span
        width=b-a
        name=f'Daylight through window {i+1:02d}'
        source=wall.point(a+width*.60,.17,hi-.18)
        aim=wall.point(a+width*.40,1.55,lo+.43)
        kitchen = (wall is GARDEN and span in DOOR_LIGHTS) or (wall is PERGOLA_SIDE and span in SIDE_WINDOWS[1:])
        watts = (27 if kitchen else 56)*width
        lamp=light(col,rig,name,'AREA',source,(.85,.94,1),watts,0,
                   max(.36,width*.84),aim)
        lamp.shape, lamp.size_y='RECTANGLE',(hi-lo)*.61
        obj=bpy.data.objects[name]
        obj.visible_glossy=False
        obj.light_linking.receiver_collection=receivers

    for i,(span,watts) in enumerate(zip(DOOR_LIGHTS+UPSTAIRS+(UTILITY,),(26,30,33,19,18,12))):
        a,b,lo,hi=span
        source=GARDEN.point(a+(b-a)*.65,.61,hi-.19)
        aim=GARDEN.point(a+(b-a)*.38,1.39,lo+.53)
        light(col,rig,f'Garden room practical {i+1}','AREA',source,(1,.62,.34),0,watts,.46,aim)
