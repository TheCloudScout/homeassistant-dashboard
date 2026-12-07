"""Apply a shared indexed palette per lighting setup and export crisp, unlabelled stills."""
from pathlib import Path
from sys import argv
import numpy as np
from PIL import Image
from PIL.Image import Resampling, Dither, Quantize

source, target = map(Path, argv[1:3])
target.mkdir(parents=True, exist_ok=True)
views = ['canal', 'driveway', 'pergola', 'garage-detail', 'driveway-empty']
frames = {}
for lighting in ['day', 'night']:
    graded = []
    for view in views:
        im = Image.open(source / f'{view}-{lighting}.ppm')
        colors = np.asarray(im.convert('RGB'), dtype=float) / 255
        lum = colors @ np.array([.27, .57, .16])
        # Make the shadows blue-violet, the midtones saturated, and the sky highlights warm.
        shadow = np.clip((.5-lum)/.46, 0, 1)[...,None]**1.08
        high = np.clip((lum-.52)/.46, 0, 1)[...,None]
        colors = lum[...,None] + (colors-lum[...,None]) * (1.22 if lighting=='day' else 1.07)
        colors = (colors-.41)*1.09+.41
        colors += shadow*np.array([.032,.008,.068]) + high*np.array([.019,.006,-.016])
        colors = np.clip(colors,0,1)
        graded.append(Image.fromarray(np.uint8(np.round(colors*255))))
    shared = Image.new('RGB',(376*len(views),320))
    for i, im in enumerate(graded):
        shared.paste(im,(i*376,0))
    palette = shared.quantize(colors=96,method=Quantize.MEDIANCUT,dither=Dither.NONE)
    # Restrict nearest-colour lookup to the colours actually in use.
    table=np.asarray(palette.getpalette(),dtype=float).reshape(-1,3)[:96]
    bayer=np.asarray([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]],dtype=float)
    for view,im in zip(views,graded):
        arr=np.asarray(im,dtype=float)+np.tile((bayer-7.5)*.32,(80,94))[...,None]
        indexes=np.empty((320,376),dtype=np.uint8)
        for y in range(0,320,16):
            delta=arr[y:y+16,:,None,:]-table
            indexes[y:y+16]=np.argmin((delta**2) @ np.asarray([.31,.50,.19]),axis=-1)
        art=Image.fromarray(indexes).convert('P')
        art.putpalette(palette.getpalette())
        large=art.resize((752,640),Resampling.NEAREST)
        large.save(target / f'{view}-{lighting}.png',optimize=True)
        frames[view,lighting]=art.convert('RGB')
# No margins, titles, labels, overlays or UI inside individual art. The overview uses a plain gutter.
sheet=Image.new('RGB',(376*3+8,320*2+4),'#293042')
for x,view in enumerate(views[:3]):
    for y,lighting in enumerate(('day','night')):
        sheet.paste(frames[view,lighting],(x*380,y*324))
sheet.save(target/'three-views.png',optimize=True)
