# The original 2D card

This is where it all started, before the 3D house: isometric 'game art' stills, made with Codex image generation (see [how we built it](../README.md#how-we-built-it-codex--claude)), with a `picture-elements` card. They were the reference for the whole 3D scene. The card still works, and the build tool still makes the overlays. All the artwork is in this repo, so it works straight from a clone.

Evening isometric views of our house for the portrait Shelly Wall Display XL. Each dashboard still is 752 x 640 pixels. Home Assistant supplies the controls and labels.

The street camera looks down the driveway at the front gable, with three individually lit pear trees in square Corten planters. The canal camera looks back at the house from the water. The third camera is inside the dining pergola.

## Original artwork

The tag `isometric-baseline-v1` in my private archive history preserves the approved warm lighting. The six files in `stills/` include the front with and without the red 2024 Tesla Model 3 Performance Highland, plus both versions with the garage wall cut away. The open wall exposes the Victron three-phase inverter and 32 kWh battery installation.

| | With the Highland | Car away |
| --- | --- | --- |
| Driveway | ![Driveway with the car](../stills/driveway.png) | ![Driveway without the car](../stills/driveway-away.png) |
| Garage cutaway | ![Garage cutaway with the car](../stills/garage-cutaway.png) | ![Garage cutaway without the car](../stills/garage-cutaway-away.png) |

| Canal | Pergola |
| --- | --- |
| ![The house from the canal](../stills/canal.png) | ![Inside the dining pergola](../stills/pergola.png) |

`art/masters/` holds the full-size artwork. `art/sources/` holds the original art direction, the solar overlay source, and an early 3D camera and geometry study. The approved illustrations are raster plates. The [3D house](../README.md#make-your-own-transitions) uses a separate 3D scene for moving shots.

The driveway roof pitch carries the large solar array. The opposite pitch has six modules in a single high row, set back from the canal end. The garage carries three transverse tents, each with two modules on each face. The roof layout and the indexed house photos are in `art/references/`, in the media backup.

## Flag days and pear-tree lights

This is the driveway with the Dutch flag out and the three pear trees lit red, white and blue:

![Flag day with red, white and blue pear trees](screenshots/2d/flag-and-tricolour.jpg)

The Dutch flag hangs from the bracket to the right of the upstairs French doors. The three planter lights run red, white and blue from the driveway towards the side boundary. These are independent layers. The same flag works with the warm garden, and the same coloured lights work with the flag put away.

1. Copy the `www/house` folder into your Home Assistant configuration directory under `www/`. The card reads these files at `/local/house/`. If this creates your first `www` directory, restart Home Assistant. [Local file hosting](https://www.home-assistant.io/integrations/http/#hosting-files)
2. Add a manual dashboard card and paste [driveway-card.yaml](../home-assistant/examples/driveway-card.yaml) into its code editor. Add your own controls after the artwork so they sit on top. [Picture elements](https://www.home-assistant.io/dashboards/picture-elements/)
3. Create a Local calendar called 'Flag days'. Add an all-day event for each date you want to fly the flag, or use a timed event if you want to take it down in the evening. The card displays the flag while that calendar has an active event. [Local calendar](https://www.home-assistant.io/integrations/local_calendar/)
4. Create a Toggle helper called 'Pear tricolour'. Save it as on in the red, white and blue lighting scene, and off in the usual warm scene. You can also set it from the automation that selects the lighting. The artwork follows that helper. [Scenes](https://www.home-assistant.io/integrations/scene/)
5. Match the entity IDs in the card to your own. The Tesla example checks both vehicle presence and a connected cable, including when charging has finished. A separate Toggle helper called 'Show garage cutaway' controls the garage wall. The card reads the entities and leaves control of the equipment to your dashboard.

## Kliko collection days

The three black wheelie bins have green, orange and blue lids. In the stored view they stand in a single row behind the garage-side gate. On a collection day the matching bin moves to the street end of the driveway. Its place in the row stays empty. The Tesla and garage cutaway work with every bin position.

| Stored | Green | Orange | Blue |
| --- | --- | --- | --- |
| ![All bins stored](screenshots/2d/kliko-stored.jpg) | ![Green bin at the kerb](screenshots/2d/kliko-green.jpg) | ![Orange bin at the kerb](screenshots/2d/kliko-orange.jpg) | ![Blue bin at the kerb](screenshots/2d/kliko-blue.jpg) |

The individual transparent props are in `art/sources/kliko`. Edit the parking positions and kerb position in [tools/kliko.py](../tools/kliko.py), then run the build to publish the four new overlays.

The card reads one entity, `sensor.kliko_collection`. Its four values are `stored`, `green`, `orange` and `blue`. If you already have a waste schedule in Home Assistant, map its active pickup type to one of those values. To try it manually, use a Dropdown helper with those four options and put its `input_select` entity ID in the card instead.

For a calendar-driven example, create a Local calendar called 'Kliko'. Use one event per collection window, titled 'Groen', 'Oranje' or 'Blauw'. Start the event when you want the bin to appear at the kerb, including the evening before pickup if you prefer. Then create a Template sensor helper named 'Kliko collection' with the following state template. [Local calendar](https://www.home-assistant.io/integrations/local_calendar/) and [template sensors](https://www.home-assistant.io/integrations/template/).

```jinja
{% set colours = {'groen': 'green', 'oranje': 'orange', 'blauw': 'blue',
                 'green': 'green', 'orange': 'orange', 'blue': 'blue'} %}
{% set title = state_attr('calendar.kliko', 'message') | default('', true) | trim | lower %}
{{ colours.get(title, 'stored') if is_state('calendar.kliko', 'on') else 'stored' }}
```

## Adding the next occasion

Use `art/masters/driveway-away.png` as the alignment reference. Save each new effect as a 1354 x 1161 RGBA PNG in `art/overlays/`. Keep the camera fixed and leave unaffected areas transparent. The existing layers can be opened separately in an image editor. The larger flag sprite lives in `art/sources/flag-prop.png`.

Run these commands from the repository root with Python 3.9 or later and Pillow 10 or later installed.

```sh
python3 tools/build.py
python3 tools/build.py --preview /tmp/flag-day.png tesla dutch-flag pear-tricolour
python3 tools/build.py --preview /tmp/collection-day.png garage-cutaway tesla kliko-green
```

The first command publishes the ready-to-copy files in `www/house/`. The second also saves a preview using the named layers, in drawing order. Omit a name to turn that effect off. Add a conditional image to the card for each new occasion. A Christmas decoration can have its own calendar and share the same car, garage and lighting layers.

The original tagged design lives in my private archive history, not in this public repo.
