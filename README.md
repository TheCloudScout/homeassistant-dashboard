# 'Huis': a 3D house dashboard for Home Assistant 🏡

It all started with a simple idea. We have a dynamic energy contract (Zonneplan), so the price of our electricity changes every quarter of an hour. My wife and I wanted one place, right in the middle of our home, where we could easily check if it's a good or a bad time to use some extra power. Start the washing machine now, or wait a bit? Charge the car now, or is it cheaper tonight?

That's still the heart of the dashboard. One tile says 'Stroom nu goedkoop' (power is cheap right now) in green, 'normaal' in orange or 'duur' (expensive) in red. It also tells you how long that lasts and when the cheapest moment is. No app to open, no phone to unlock; you just walk past it. The sensors behind it are in [ui-template.yaml](home-assistant/config/helpers/ui-template.yaml) (search for 'Stroomprijs').

Well... that simple idea got a 'little bit' out of hand. 😅

This is where it ended up: the dashboard that hangs on our living room wall. It's a Shelly Wall Display XL, mounted in portrait, running Home Assistant in kiosk mode.

The top of the screen shows a 3D model of our house, rendered in Blender. Tap an area button (Tuin, Energie, Auto...) and the camera flies over to that part of the house while the page below switches to the matching controls. And the house isn't just a pretty picture. It shows what's actually going on:

- the car on the driveway, with the charging cable plugged in when it's charging
- the right wheelie bin at the kerb on collection day
- the Dutch flag on official flag days
- the pear trees in red, white and blue when that scene is on
- the real position of the sun shades
- solar, battery and grid readings, with moving lines that show which way the power flows
- Sinterklaas on the roof on 4 and 5 December (my favourite 😎)

I'm sharing everything here so you can build your own. It also doubles as my 'last resort' backup. If my Home Assistant and all its backups ever go up in smoke, this repo plus my media folder should get me back.

> **Built with AI, and proud of it:** I'm not a 3D artist and I'm not a front-end developer. All the graphics, the Blender scene and the video rendering were done by **Codex** (Astra 6.2). All the Home Assistant work (the dashboard, the camera card, the helpers and the Shelly automations) was done by **Claude** (mostly Opus 5.5). I made the decisions, took the photos and did the nitpicking about pear trees. 🍐 Read [how we built it](#how-we-built-it-codex--claude) below. If this inspires you to try the same with your own house, that's exactly why I'm sharing it!

## Video tour

https://github.com/user-attachments/assets/d19e0350-151e-4513-8dee-f7b079f92123

<details>
<summary>📱 Or watch it in portrait, the way the wall panel shows it</summary>

https://github.com/user-attachments/assets/182ab45c-0312-4771-bf3b-2417e1aa27b0

</details>

## Screenshots

Each view is 752 x 640 pixels, the exact size the card uses on the panel. Lighting follows the sun, so you get a day and an evening version of every view.

| View | Day | Evening |
| --- | --- | --- |
| Main overview | ![Main overview by day](docs/screenshots/day/main-overview.jpg) | ![Main overview in the evening](docs/screenshots/evening/main-overview.jpg) |
| Car | ![Car by day](docs/screenshots/day/car.jpg) | ![Car in the evening](docs/screenshots/evening/car.jpg) |
| Energy | ![Energy by day](docs/screenshots/day/energy.jpg) | ![Energy in the evening](docs/screenshots/evening/energy.jpg) |
| Back yard | ![Back yard by day](docs/screenshots/day/back-yard.jpg) | ![Back yard in the evening](docs/screenshots/evening/back-yard.jpg) |
| Side yard (patio) | ![Side yard by day](docs/screenshots/day/side-yard.jpg) | ![Side yard in the evening](docs/screenshots/evening/side-yard.jpg) |
| Sun shades | ![Sun shades by day](docs/screenshots/day/sun-shades.jpg) | ![Sun shades in the evening](docs/screenshots/evening/sun-shades.jpg) |

A few of the states, as they appear on the picture:

| Flag day, bin out, red-white-blue trees | Car home and charging | Sinterklaas 🎁 | Snow ❄️ |
| --- | --- | --- | --- |
| ![Flag, orange bin at the kerb and tricolour pear trees](docs/screenshots/states/flag-bin-and-tricolour-lights.jpg) | ![The car plugged in on the driveway](docs/screenshots/states/car-plugged-in.jpg) | ![Sinterklaas and his horse on the garage roof](docs/screenshots/states/sinterklaas-evening.jpg) | ![The winter theme](docs/screenshots/states/winter-main-overview.jpg) |

The Energy view cuts the garage roof open so you can see the inverters and the home battery. [Here it is with the car plugged in](docs/screenshots/states/energy-cutaway-car-plugged-in.jpg).

## How it fits together

```
area button --> input_select.huis_gebied --> house-camera-card
                                               |
                  plays moves/<from>--<to>.mp4 +--> shows views/<to>.png
                                               |
                 live states --> transparent overlays on top (car, bin, flag, trees, shades)
                 live readings --> bubbles and flow lines (solar, battery, grid, car)
```

- The dashboard is a normal sections view. The first section holds the camera card and ten area buttons, and stays pinned at the top. Every other section has a visibility condition on the area helper, so only the page for the selected area shows.
- The camera card is a custom card: [www/house/world/camera-card.js](www/house/world/camera-card.js). It follows a Dropdown helper and plays the camera move whenever the option changes. All its options are in [docs/camera-card.md](docs/camera-card.md).
- The movies, stills and overlays are pre-rendered in Blender. Nothing 3D runs in the browser, which is why it's smooth on a wall panel.

## What's in this repo (and what isn't)

| Folder | What |
| --- | --- |
| [home-assistant/dashboard](home-assistant/dashboard) | The live 'Huis' dashboard and its resources, exported from my HA |
| [home-assistant/config](home-assistant/config) | `configuration.yaml`, automations, scripts, scenes, template files, rest commands and every UI helper |
| [home-assistant/examples](home-assistant/examples) | Small starter cards to try the camera card on its own |
| [home-assistant/esphome](home-assistant/esphome) | ESPHome configs for two ESP32 + CC1101 radio bridges (Duco ventilation and the garden room lights), with the wiring |
| [www/house](www/house) | The card, the standalone player and its JavaScript (plus the images of the original 2D card). Copy this to `/config/www/house/` |
| [stills](stills), [art/masters](art/masters) | The original 2D artwork the 3D house was built from |
| [art/world](art/world) | The Blender build and render scripts for the house |
| [art/winter](art/winter) | The snowy version |
| [tools](tools) | Packing, media backup, the config export, the privacy scrubber and the helper Claude signs in with |
| [docs](docs) | Screenshots, the card reference and the original 2D card |

What you won't find here are the rendered 3D videos, pictures and Blender scenes. That's about 1.2 GB of media of our actual house, and I'd rather not put that on GitHub. The original 2D artwork is the exception (about 20 MB), because everything else was built from it. They live in my OneDrive instead. [media-manifest.tsv](media-manifest.tsv) lists every file with its size and SHA-256, so I can always check the backup is complete. See [Media and backup](#media-and-backup) below.

Everything private in the exported config was replaced with placeholders: IP addresses (`<HA_HOST>`, `<WALL_PANEL_IP>`, `<PRIVATE_IP>`), coordinates (`<LAT>`, `<LON>`), our town, names and Spotify playlist IDs. If you copy something, put your own values back in.

## What you need

- A recent Home Assistant (I'm on 2026.12). The dashboard is a sections view.
- From HACS: [Mushroom](https://github.com/piitaya/lovelace-mushroom), [card-mod](https://github.com/thomasloven/lovelace-card-mod), [Kiosk Mode](https://github.com/NemesisRE/kiosk-mode) and [ApexCharts card](https://github.com/RomRider/apexcharts-card). See [resources.yaml](home-assistant/dashboard/resources.yaml).
- A wall panel is optional. Any browser works, but the layout is tuned for 752 x 1232 (a Shelly Wall Display XL turned upright).
- To render your own house: Blender 5.3, FFmpeg with libx264, and Python 3.9+ with Pillow and NumPy.
- To export your config: the File editor add-on, plus `pip install websocket-client pyyaml`.

## Installing

1. Get the media. For my own house that's `python3 tools/media.py pull` (see below). For yours, [render your own](#make-your-own-transitions).
2. Copy `www/house/` into your Home Assistant config folder, so you end up with `/config/www/house/world/camera-card.js`. If this is your first `www` folder, restart Home Assistant.
3. Add `/local/house/world/camera-card.js?v=1` as a JavaScript module resource (Settings > Dashboards > Resources). Bump the `?v=` number every time you change the card, otherwise the browser (and especially the wall panel) keeps the old one in memory.
4. Create the helpers and sensors from the table below. [home-assistant/config/helpers](home-assistant/config/helpers) has all of mine.
5. Make a new dashboard, open the three dots > Raw configuration editor, and paste [huis.yaml](home-assistant/dashboard/huis.yaml). Replace my entity IDs with yours. Or start small with [huis-camera-card.yaml](home-assistant/examples/huis-camera-card.yaml) in a manual card.

You can also try the player without Home Assistant at all: open `www/house/world/index.html` in a browser (after `media.py pull`). Add something like `?view=car&lighting=evening&plugged=on` to the URL to preview a state.

## Additional sensors and helpers

The card itself only reads entities. These are the ones that drive the picture, and how I made them. The template helpers were all made in the UI (Settings > Devices & services > Helpers > Template), and their templates are in [ui-template.yaml](home-assistant/config/helpers/ui-template.yaml).

| What you see | Entity | How it's made |
| --- | --- | --- |
| Which view is showing | `input_select.huis_gebied` | Dropdown helper with the ten areas. Shared by phones and laptops. |
| The wall panel's own view | `input_select.huis_gebied_paneel` | Same options. The card picks it for the 'Wandpaneel' user, so tapping on your phone never moves the panel (`user_entities:`). |
| Car on the driveway | `binary_sensor.ultraman_op_de_oprit` | Template: on when the cable is in and the car is home, or when the car is inside a small zone 'Oprit' drawn around the driveway. ('Ultraman' is our car. Don't ask.) |
| Charging cable | `binary_sensor.ultraman_charge_cable` | Straight from the Tesla integration. Only drawn while the car is home. |
| Bin at the kerb | `sensor.kliko_aan_straat` | Template on the Avri waste collection sensors. Geen, Groen, Oranje or Blauw, from 08:00 the day before a collection until 18:00 on the day. |
| Dutch flag | `input_boolean.vlag_uit` | Set by the automation 'Vlag uit op vlaggendagen' from `binary_sensor.vlag_uithangen`. That template knows the official Dutch flag days, from 08:00 (or sunrise) until sunset, and half-mast on 4 May. |
| Red, white and blue pear trees | `input_boolean.perenbomen_rood_wit_blauw` | On when `scene.voorzijde_rood_wit_blauw` is activated. Off again when none of the three tree spots shows a strong colour anymore. |
| Sun shades | `cover.links`, `cover.rechts`, `cover.cube` | The real covers. 0 is closed, 100 open, everything in between shows as 'part'. |
| Sinterklaas on the roof | `binary_sensor.sinterklaas` | Template: `{{ now().month == 12 and now().day in [4, 5] }}` |
| Snow | `binary_sensor.sneeuw_ligt` | [templates/sneeuw.yaml](home-assistant/config/templates/sneeuw.yaml): an Open-Meteo ensemble, the Buienradar rain radar and the temperature estimate how much snow is on the ground. Hook it up with `theme: {winter: binary_sensor.sneeuw_ligt}`. |
| Low battery chip | `sensor.batterijen_bijna_leeg` | Template that counts devices with the label 'batterij_bewaken' and a battery below its limit. |
| Kiosk lock chip | `input_boolean.wandpaneel_kiosk_pauze` | Toggle helper. Kiosk Mode reads it, and an automation switches kiosk back on after 15 minutes. |
| Reading bubbles on the picture | `sensor.huis_beeld_*` | Small templates that turn a value into short text, such as `2,4 kW` for solar, or battery and range for the car. |
| Grid flow lines | `sensor.stroomnet_vermogen` | Template: positive when buying from the grid, negative when selling. The dashes move the way the power goes. |
| Garden hotspots | `valve.*` and `sensor.*_soil_humidity` | Tap to water. The bubble shows the soil moisture of that border. |
| Weather popup | `weather.buienradar`, `sensor.buienradar_2_uur`, `input_text.regenverwachting` | Buienradar, a Scrape sensor on Buienradar's raintext for the next two hours, and an automation that writes a short forecast like 'Regen van 19:10 tot 19:50'. |
| Smoke alarm popup | `binary_sensor.frient_a_s_smszb_120` | Takes over the whole panel when the garage smoke detector goes off. `input_boolean.rookalarm_test` fakes it for testing. |

## The Shelly Wall Display XL

The panel is mounted in portrait with its four buttons below the screen. Home Assistant runs on it as a separate, non-admin user called 'Wandpaneel', in kiosk mode.

- **The four buttons** run four lighting scenes: Standaard, Helder, Eten and Game night (left to right). The automation 'Wandpaneel: fysieke knoppen' listens for `shelly.click` with `single_push`. One thing that took me way too long to figure out: the channel is the Shelly input number plus one, and input 0 is the wired SW terminal. In portrait, left to right is channel 5, 4, 3, 2. Set inputs 1 to 4 to 'Button' in the display's own web UI, and clear its default button actions (volume and relay), otherwise a press does two things.
- **Screen off when nobody's there:** the display can only switch itself off with automatic brightness. So brightness is fixed, and 'Wandpaneel: scherm uit zonder beweging' turns the screen off after 60 seconds without radar motion and back on when someone walks up.
- **Brightness** is set over the display's JSON-RPC API with a rest command ([wandpaneel.yaml](home-assistant/config/rest_commands/wandpaneel.yaml)): 100% in daylight, 70% once the sun is 4 degrees below the horizon.
- **Kiosk mode** hides the header and sidebar for the Wandpaneel user. The lock chip pauses it, and it switches back on after 15 minutes.
- **Card options just for the panel:** `idle_return` jumps back to the Thuis view after 30 seconds without a touch, and `calm_updates` slows down the live readings so the panel isn't redrawing all day.
- **Starting Home Assistant again after a restart:** when the display's own app restarts, it comes back on the Shelly screen and leaves the Home Assistant app closed. And a new version of the card needs exactly that restart. The display's RPC API has a `Ui.Tap` call (I found it on firmware 2.8.6), so [tools/panel_start_ha.py](tools/panel_start_ha.py) restarts the panel, taps the apps icon and then the Home Assistant tile, and checks the free memory to see if the app really came up. That saves a walk to the wall after every card update 😎 The tap positions are for my layout (800 x 1280, Home Assistant as the first app), so try `--dry-run` first:

  ```sh
  PANEL_HOST=<WALL_PANEL_IP> python3 tools/panel_start_ha.py --restart
  ```

All of these are in [automations.yaml](home-assistant/config/automations.yaml) and [scripts.yaml](home-assistant/config/scripts.yaml). Search for 'wandpaneel'.

## How we built it: Codex + Claude

All of this came together in about ten days (28 November to 7 December 2026), mostly in the evenings and a few nights 🌙. I used two AI tools, each for what it's best at, and they meet in this repo.

### Codex (Astra 6.2): the pictures

1. **It started with photos.** I walked around the house with my phone and gave Codex the photos, a numbered photo key (which photo shows what) and the layout of the solar panels on the roof.
2. **2D first.** Codex used its built-in image generation to turn those photos into isometric 'game art' stills, in the style of an early-2000s strategy game. Have a look at the prompts in [scene-prompts.txt](art/sources/scene-prompts.txt) and [solar-and-highland-prompts.txt](art/sources/solar-and-highland-prompts.txt). They are very specific ("EXACTLY THREE pear trees, each in its OWN square Corten planter", "no house number or legible license plate"). Small local edits then added the pear trees, the Highland and the garage cutaway. The solar panels were counted and drawn by a little C++ program ([solar-overlay.cpp](art/sources/solar-overlay.cpp)), so the number of panels matches the real roof.
3. **Then 3D.** A still can't fly a camera around, so Codex rebuilt the house as a blockout in metres. It even wrote its own tiny ray tracer ([render.cpp](art/sources/early-blockout/render.cpp)) to check the first stills. After that came the full Blender scene, written entirely in Python, with materials sampled from my photos and the Highland dressed up to match ours.
4. **Rendering.** We went back and forth on the camera positions until every view looked right on the panel. Codex then rendered everything in Cycles on my Mac's GPU and encoded the moves with FFmpeg. The state overlays, all 27 sun shade combinations and a complete winter version followed. (In the snow you can see the dry patch where the car was parked ❄️.)

![The original 2D artwork next to the 3D scene, in the evening and in daylight](docs/screenshots/2d/original-vs-3d.jpg)

*Left: the original 2D artwork. Middle and right: the 3D scene Codex built to match it, in the evening and in daylight.*

### Claude (mostly Opus 5.5): everything inside Home Assistant

- **Its own user.** Claude has its own admin user in my Home Assistant, called 'Claude', and works directly over the websocket API. The logbook shows exactly what it changed, and it's never my account. How it signs in is described [further down](#how-claude-signs-in).
- **Design first.** Every feature started with a short design doc and a plan before anything was touched. I have almost twenty of them by now. That's where you catch things like "wait, tapping on my phone shouldn't move the wall panel's view" (which is why `user_entities` exists).
- **A backup before every change.** It saved a copy of whatever it was about to change. That added up to 224 backup files in ten days, which is half the reason this repo exists. 😅
- **What it built:**
  - the camera card that plays the movies inside Home Assistant
  - the dashboard with the pinned house and ten area buttons
  - the template sensors behind every overlay
  - the Shelly Wall Display automations, including brightness over the display's JSON-RPC API
  - the energy, sun shade and garden pages
- **It checks its own work.** After a deploy it takes screenshots at the panel's 752 x 1232 viewport to see the result for itself.
- **And this repo:** moving the media to OneDrive, exporting and scrubbing the config, and helping me write this README.

### Where they meet

`www/house/world/` is the handover point. Codex renders views, moves and overlays into it, and Claude wires them into Home Assistant through the camera card. We agreed early on a fixed picture size (752 x 640), fixed view names and a fixed folder layout. That's what made it work without the two tools ever talking to each other.

### Try it yourself

- **Start with photos.** Lots of them, from every side, plus a numbered photo key so you can say "photo 12 shows the gate".
- **Settle the look in 2D first.** It's cheap to iterate on, and it becomes the target for the 3D scene.
- **Give your AI its own Home Assistant user**, and ask for a backup before every change. Trust me on this one. (And give that user a second factor, see [How Claude signs in](#how-claude-signs-in).)
- **Ask for a design before code.** Ten minutes of reading saves an evening of undoing.
- **Fork this repo.** Point Codex at [art/world](art/world) and your own photos, and Claude at [home-assistant](home-assistant) and [docs/camera-card.md](docs/camera-card.md). Swap the house, keep the plumbing.

## Make your own transitions

This is the fun part (and the part that eats your evenings). The idea is simple: pick a handful of camera positions around your house, and render a short movie for every trip between two of them. Six viewpoints means 6 x 5 = 30 movies per lighting mode. Each direction gets its own file, so the panel always plays forwards.

### 1. Build the Blender scene from scratch

There's no hand-made model here: the whole house is code. [build_world.py](art/world/build_world.py) starts from a rough blockout in metres ([geometry.py](art/sources/early-blockout/geometry.py): plot, walls and roof, with X running right from the street). On top of that come 30-odd detail scripts in [art/world](art/world), for example:

- `front_elevation.py`: the facade, windows and Juliet balconies
- `forecourt.py`: the driveway and its pavers
- `garden_borders.py`, `garden_fences.py`, `foliage.py`, `tree_details.py` and `wisteria.py`: the garden
- `pergola.py`, `seating.py`, `terrace.py` and `waterfront.py`: the patio and the deck at the canal
- `garage_energy.py`: the inverters and batteries behind the Energy cutaway
- `sunshades.py`, `wheelie_bins.py`, `ev_cable.py` and `highland.py`: everything the states switch on and off

The scripts load a handful of files from disk. Those aren't in git (they're part of my media backup), so on a fresh clone you need to supply them first:

| File | Used for | One copy covers |
| --- | --- | --- |
| `art/world/textures/brick.jpg` | Facade brick | 1.22 x 1.55 m |
| `art/world/textures/timber.jpg` | Fence and gate boards | 0.21 x 1.85 m |
| `art/world/textures/paving.jpg` | Driveway pavers | 0.32 x 0.55 m |
| `art/world/textures/lawn.jpg` | Grass | 3.6 x 5.3 m |
| `art/world/textures/deck.jpg` | Decking at the water | 1 x 1 m |
| `art/world/textures/terrace.jpg` | Patio stone | 0.29 x 0.29 m |
| `art/world/textures/firewood-endgrain.jpg` | Log ends in the firewood rack | |
| `art/world/vehicles/highland.glb` | The car | Download it from the links in [CREDITS.md](art/world/vehicles/CREDITS.md) (CC BY 4.0) |

The textures are just photos of our own house. A good sample is a straight-on shot of a flat patch on an overcast day (no hard shadows), cropped to exactly the real-world size in the table. They don't need to be big: mine are a few hundred pixels each. Blender mirrors them at the edges so the repeats line up, and packs them into the `.blend` file. Everything else (the roof tiles, every solar panel, the plants, the flag, the bins) is generated by the scripts.

For my house, `python3 tools/media.py pull` puts all of these in place. For yours, keep the file names, swap in your own photos and replace the blockout and detail scripts with your own house. Or model it by hand in Blender; the render scripts don't care how the scene was made. They only expect two things:

- an object called **House settings** with custom properties for every state you want to show (`Evening`, `Tesla at home`, `Dutch flag`, `Tricolour`, `Garage roof cutaway`, `Kerb bin`, `Links open (%)` and so on)
- the saved cameras (see the next step)

Then build the scene once and open it in Blender 5.3 to have a look around:

```sh
blender -b --factory-startup --python-exit-code 1 --python art/world/build_world.py -- --output /tmp/house.blend
```

The scene opens in Material Preview. Select **House settings** and play with its custom properties to see every state, and press F12 to render the active camera in Cycles.

### 2. Pick your viewpoints

The camera positions, lenses and focus distances are in [viewpoints.json](art/world/viewpoints.json). The names (`main-overview`, `car`, `energy`, `back-yard`, `side-yard`, `sun-shades`) are what the card and the dashboard use, so pick names you like before you render. The routes between them and their timing are in [camera_motion.py](art/world/camera_motion.py). You can also open the scene, tweak the keyframes of a transition camera by hand, save, and render from that file.

### 3. Render

Run these from the repository root, with the `/tmp/house.blend` from step 1. On a Mac, the Blender executable is usually `/Applications/Blender.app/Contents/MacOS/Blender`. Add `--metal` to use the Apple GPU.

```sh
# The steady views and all the moves
blender -b /tmp/house.blend --python-exit-code 1 --python art/world/render_viewpoints.py -- --output /tmp/house-player --cache /tmp/house-frames

# The state overlays (car, bins, flag, trees, shades), then pack them
blender -b /tmp/house.blend --python-exit-code 1 --python art/world/render_states.py -- --raw /tmp/house-states --output /tmp/house-player
python3 tools/pack_world_states.py --raw /tmp/house-states --output /tmp/house-player
```

What you get, for both `day` and `evening`:

- `views/<view>.png`: the steady shots, 752 x 640
- `moves/<from>--<to>.mp4`: silent H.264 at 30 fps. The camera moves at twice the authored speed, with a centred half-frame shutter for motion blur. The first and last frame match the stills exactly, so there's no jump when the movie ends.
- `states/`: transparent PNG overlays, the same size as the stills. List them in [states.js](www/house/world/states.js).
- `shades/`: all 27 combinations of the three sun shades

Some tips I learned the hard way:

- Use `--stills-only` while you're still fiddling with camera positions. Rendering 60 movies to find out one camera is 10 cm off is no fun.
- `--light day` or `--light evening` renders one lighting mode.
- The frame cache means an interrupted render picks up where it stopped. Use a fresh cache folder after you change the scene, or you'll get a mix of old and new frames.
- Rendering all of it takes a good while. Start it before dinner. 🍕

### 4. Seasons and decorations

A theme is a complete second set of views, moves and overlays in a subfolder with the same structure, like `www/house/world/winter/`. See [art/winter/README.md](art/winter/README.md) for the snowy version. Decorations such as Sinterklaas are just extra top layers in `overlays/<name>/<view>/<lighting>.png`, listed in [overlays.json](www/house/world/overlays/overlays.json), and work on top of any theme. They aren't part of the Blender scripts: any transparent PNG that lines up with the still will do, so make them however you like.

### 5. Deploy

Copy the output into `/config/www/house/world/` (the Samba or SSH add-on works fine), bump the resource version, and restart the wall panel's browser (`tools/panel_start_ha.py --restart` does that last part, see [the Shelly section](#the-shelly-wall-display-xl)).

## Media and backup

All rendered media lives in my OneDrive, in `~/Library/CloudStorage/OneDrive-Personal/Home Assistant`, with the same folder layout as this repo. Superseded files (old per-camera Blender saves and a Blender autosave) are parked under `_superseded/` there, just in case.

```sh
python3 tools/media.py pull      # copy everything back into the repo, to render, preview or deploy
python3 tools/media.py push      # after rendering: copy new media to OneDrive, verify, update the manifest
python3 tools/media.py verify    # check the OneDrive copy against media-manifest.tsv
python3 tools/media.py prune     # delete local copies that are safely in OneDrive
```

`push` never deletes anything. `prune` only removes a local file after it has checked the OneDrive copy is byte-for-byte the same. Set `HA_MEDIA_ROOT` to use another folder.

## How Claude signs in

Claude needs a way into Home Assistant, and for the first weeks that way was a bit sloppy. When I asked Claude to review it, it found 26 valid tokens for its own user (every login left one behind) and a token file that happily synced to iCloud. 😅 So we cleaned it up:

- **A dedicated user.** 'Claude' is an admin (dashboards and the File editor need that), but it's marked 'local only', so it's useless from outside my network.
- **A second factor.** The user has the authenticator app turned on. A password alone gets you nowhere.
- **No token file.** [tools/ha.py](tools/ha.py) keeps the token in the macOS Keychain. There's exactly one, every Claude session shares it, and a new login revokes the one it replaces.
- **I log in, Claude doesn't.** The password and the one-time code come straight from 1Password (with Touch ID), so Claude never sees either of them.

```sh
cp tools/ha.env.example tools/ha.env    # two 1Password references, no secrets. Fill in your vault and item
export HA_URL=http://<HA_HOST>:8123
op run --env-file tools/ha.env -- python3 tools/ha.py login
python3 tools/ha.py status              # who am I, where's the token, how many are there
```

No 1Password? Then `python3 tools/ha.py login` simply asks for the password and the code. `tokens` lists the logins of the user, `prune` removes the leftovers and `logout` revokes the current one (`status`, `tokens` and `prune` need `pip install websocket-client`). Scripts just `import ha` and call `ha.rest()` or `ha.WS()`.

It's not perfect. It only works on a Mac, the traffic on my own network is still plain HTTP, and Home Assistant has no role smaller than 'admin' for this kind of work. The helper does come with its own tests, in [tests/test_ha_auth.py](tests/test_ha_auth.py).

## Refreshing the config backup

The files in [home-assistant/dashboard](home-assistant/dashboard) and [home-assistant/config](home-assistant/config) are an export from my live Home Assistant. To refresh them:

```sh
pip install websocket-client pyyaml
HA_URL=http://<HA_HOST>:8123 python3 tools/export_ha.py
python3 tools/scrub.py --check .
```

The export takes a short-lived token from the Keychain, so log in first (see [How Claude signs in](#how-claude-signs-in)). Not on a Mac? Pass a long-lived token as `HA_TOKEN` instead.

The export is read-only. It reads the dashboard, the helpers and the YAML files (through the File editor add-on), and it never touches `secrets.yaml`, the auth store or the database. Everything passes through [tools/scrub.py](tools/scrub.py) first. Names and other personal values go in `tools/scrub.local.json`, which git ignores; copy [scrub.example.json](tools/scrub.example.json) to start. Both tools refuse to run without that file (unless you pass `--no-literals`), and the export refuses to write when anything they recognise is left. They can't know every private value though, so read the diff before you commit. I keep my own copy of the literals file in OneDrive, next to the media.

A hand edit skips the export, and with it the scrubbing. So there's a Claude Code 'hook' in [.claude/settings.json](.claude/settings.json): before every `git commit` and `git push` that Claude wants to run, [tools/scrub_hook.py](tools/scrub_hook.py) runs the same check, and the command is blocked while something private is still in the tree. It only watches Claude; a commit I type myself in a terminal doesn't pass through it.

The tests run with `python3 -m unittest discover -s tests -t .`

## The original 2D artwork

Before the 3D house there was a set of isometric 'game art' stills with a plain `picture-elements` card. They were the reference for everything in 3D, so they're all in this repo: the six stills in [stills](stills), the full-size masters in [art/masters](art/masters), the overlays and props in [art/overlays](art/overlays) and [art/sources](art/sources), and the ready-to-use card images in [www/house](www/house). That card and its build tool still work. See [docs/legacy-2d-card.md](docs/legacy-2d-card.md).

| Driveway | Canal | Pergola |
| --- | --- | --- |
| ![The driveway in 2D](stills/driveway.png) | ![The canal side in 2D](stills/canal.png) | ![The pergola in 2D](stills/pergola.png) |

## Credits

- The Highland is RBLXSupercars' 2024 Tesla Model 3, under CC BY 4.0, with custom wheels, brakes and trim. [Details and licence](art/world/vehicles/CREDITS.md). The model file itself is part of the media, so grab it from the links there.
- Weather icons: [Meteocons](https://github.com/basmilius/weather-icons) by Bas Milius, MIT licence.
- Rain radar and forecast: [Buienradar](https://www.buienradar.nl). Snow forecast: [Open-Meteo](https://open-meteo.com).

## License

[MIT](LICENSE), so go ahead and use whatever you like in your own setup. The weather icons keep their own MIT licence, and the Highland model (not in this repo) is CC BY 4.0.

If you build your own version, I'd love to see it! And if you have feedback, let me know.
