# Winter diorama

The Blender scenes, renders and movies are part of the media backup, not of this repo. Run `python3 tools/media.py pull` first; the links to them below only work after that.

Open `house-winter.blend` in Blender. The **Winter snowfall** collection contains the snow surfaces. Select **House settings** and toggle its **Evening** custom property to switch between the two lighting setups. The six saved cameras keep the same framing in both.

The full-size PNGs are in `previews/winter`. To render them again from the worktree root on a Mac with Metal, use the following command.

```sh
blender -b art/winter/house-winter.blend --python-exit-code 1 --python art/winter/render_winter.py -- --output previews/winter --metal
```

To rebuild the snow after changing the underlying house, use the separate source scene.

```sh
blender -b art/world/house.blend --python-exit-code 1 --python art/winter/build_winter.py -- --output art/winter/house-winter.blend
```

## Stationary dashboard states

Open [Winter house cameras](../../www/house/world/winter/index.html) to try the six views and switch between daylight and evening. The controls under **Scene states** switch the car, charging cable, collection bin, flag, pear lights and garage cutaway. **Sun shades** also has the three independent shade controls. The review images are in `previews/winter/automation-states`.

The seasonal asset root is `www/house/world/winter/`. Both `day/` and `evening/` contain registered 752 by 640 base plates, transparent state layers and 27 complete Sun shades combinations. Use `states.js` for the layer names available from each camera. The five equipment centres in `garage-equipment.json` are normalized to the Energy view. The preview plays direct camera moves and applies the selected overlays at the destination.

The sheltered paving shows where the parked car kept the snow off the driveway. The pickup bins retain snow on the back of their lids. The deployed cable rests on the snowy paving, and the Energy cutaway exposes the roof beneath its snow.

To regenerate the seasonal assets, run these commands from the worktree root. Use a fresh cache directory after editing the scene. The packing command needs Pillow and NumPy.

```sh
blender -b art/winter/house-winter.blend --python-exit-code 1 --python art/world/render_states.py -- --raw /tmp/house-winter-state-frames --output www/house/world/winter --metal
python3 tools/pack_world_states.py --raw /tmp/house-winter-state-frames --output www/house/world/winter --winter
```

## Camera transitions

The six viewpoints have 30 directed movies in each lighting mode. The daytime and nighttime videos are in `www/house/world/winter/day/moves` and `evening/moves`. Each file plays forwards at 30 fps, with the camera moving at twice the authored speed. Each pair uses one continuous camera path and a separate return file. Both directions use centred motion blur and start and finish on the published winter base plates. The player honours reduced motion by switching directly to the destination still.

To regenerate the moves from the worktree root, run the following command. The cache keeps finished frames between runs. The renderer uses the same winter stills that the overlays were registered against.

```sh
blender -b art/winter/house-winter.blend --python-exit-code 1 --python art/world/render_viewpoints.py -- --output www/house/world/winter --base-views www/house/world/winter --cache /tmp/house-winter-move-frames --metal
```
