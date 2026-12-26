# Camera card reference

`custom:house-camera-card` lives in [www/house/world/camera-card.js](../www/house/world/camera-card.js). Register it as a JavaScript module resource, `/local/house/world/camera-card.js?v=1`, and bump the number after every change. The same file also registers a few helper cards, listed at the bottom.

My full, live configuration is in [huis.yaml](../home-assistant/dashboard/huis.yaml) (search for `house-camera-card`). A small starting point is [huis-camera-card.yaml](../home-assistant/examples/huis-camera-card.yaml).

## Choosing the view

| Option | What it does |
| --- | --- |
| `entity` | A Dropdown helper. Selecting a new option plays the move to the matching viewpoint, on every dashboard that follows the helper. |
| `views` | Maps each dropdown option to a viewpoint: `main-overview`, `car`, `energy`, `back-yard`, `side-yard` or `sun-shades`. Options without a viewpoint (Lampen, Muziek) leave the camera where it is. |
| `user_entities` | Gives one user its own helper, for example `{Wandpaneel: input_select.huis_gebied_paneel}`, so a phone never moves the wall panel. |
| `idle_return` | `{after: 30, area: Thuis, users: [Wandpaneel]}` goes back to that area after 30 seconds without a touch, key or scroll. Leave `users` out to do it for everyone. |
| `regions` | Tap areas on the picture: `{view, area, rect: [x, y, width, height]}` in percent of the image. Tapping one selects that area. |
| `view` | A fixed viewpoint, for a card without a helper. |
| `controls` | `none` hides the player's own buttons and shade dropdowns. |

Buttons anywhere on the dashboard can select an area with `tap_action: {action: fire-dom-event, huis_gebied: <option>}`. Area buttons in the card's own section get the attribute `huis-nav=on` or `off` the moment they're tapped, so a card_mod rule like `:host([huis-nav=on]) ha-card { ... }` can colour the active button.

## Lighting and themes

| Option | What it does |
| --- | --- |
| `lighting` | `day`, `evening` or `auto`. Auto follows `sun.sun`: daylight above the horizon, evening below it. |
| `daynight` | `false` hides the day/night switch. With the switch, a manual choice holds until the next sunrise or sunset. |
| `theme` | Swaps in a seasonal set of stills, layers and moves from a subfolder, such as `winter/`. A mapping like `{winter: binary_sensor.sneeuw_ligt}` (the first one that's on wins), or a dropdown whose option names the theme (Geen for none). |
| `decorations` | Top layers from `overlays/<name>/<view>/<lighting>.png` while an on/off entity is on, for example `{sinterklaas: binary_sensor.sinterklaas}`. List new files in `overlays/overlays.json`. |

## What the picture shows

| Option | What it does |
| --- | --- |
| `car` | On/off entity. Off leaves the driveway empty. |
| `plugged` | The charging cable. Stays visible after charging finishes, as long as the car is plugged in at home. |
| `bin` | `stored`, `blue`, `orange` or `green`, or the Dutch Geen, Blauw, Oranje or Groen. |
| `mower` | A lawn mower entity, or `{entity, every}`. While it's `mowing` (or `on` for a test toggle), Tuin shows one of five [Blender stills](../art/world/render_mower.py). The winter theme hides the mower. `every` is the time between poses in seconds (default 3), `visit` for one new pose each time you open Tuin, or a dropdown whose options say it (`1 seconde`, `6 seconden`, `Per bezoek`), so you can try them out from the dashboard. Preview with `index.html?view=back-yard&lighting=day&mower=on&mower_every=visit`. |
| `flag` | On/off entity or a calendar. |
| `tricolour` | On/off entity for the red, white and blue pear tree lights. |
| `shades` | `{links, rechts, cube}`, each a cover (0 closed, 100 open, anything in between is 'part'). Use `{entity: cover.x, invert: true}` for a cover that reports the other way round. For testing, a dropdown with Open, Iets dicht or Dicht (Iets open for the Cube) works too. |
| `garage` | Optional toggle for the garage roof cutaway. Without it, Energy always shows the cutaway. |

## Hotspots, bubbles and flows

`hotspots:` is a list of spots on one view (`view`, `x`, `y` in percent).

- A plain hotspot toggles its `entity`. A light hotspot turns yellow with its brightness while on.
- `action: cover` gives a cover its own control.
- `action: info` makes a reading bubble: the entity state as text, power in W or kW (`1,2 kW`), a percentage rounded. Add an optional `label` in front, `placeholder:` text such as `-- kW` while the sensor doesn't exist yet, and an optional `detail_entity` for a second line. It isn't tappable unless it has a `tap_action`.
- `humidity_entity:` shows a zone's soil moisture next to a watering valve.
- `action: mower` is a bubble for a `lawn_mower`. It reads like an info bubble (`label_line`, `state_text`, `placeholder`, `active_when`), and a tap sends the mower back to its station while it's out, or starts it when it's parked. Both ask first.
- Any hotspot can take a `tap_action:`, which HA runs the way it runs a tile's (so `confirmation:` asks first).
- `small: {x, y}` is its place on a phone (a picture narrower than 500 px), where the bubbles are large compared to the picture. Set `x`, `y` or both; the other one stays the same. One dashboard then fits every screen. A `move_when` that applies still wins.
- `active_when: {entity, state}` highlights it (state may be a list). `show_when: {entity, state}` hides it otherwise.

`flows:` draws a line on one view whose dashes move the way the power goes: `entity` (numeric, positive means from the first `path` point to the last), `color` and `reverse_color`, fastest at `full` (default 5).

## Layout

| Option | What it does |
| --- | --- |
| `pin` | `true` keeps the card's section pinned at the top while the page below scrolls. Only when at least 400 px stay free, so a phone just scrolls normally. |
| `overlay` | Any card config placed on top of the picture, for example a Mushroom chips card with status chips. |
| `weather` | `{entity, views, popup, icons, sun, animate, fps}`: the current weather as a small picture in a corner. A tap opens a pop-up. `icons` points to a folder of Meteocons. `sun: true` puts the next sunrise or sunset under it. `animate: true` lets the picture move; add `fps` (1 to 30) to move it in steps, which draws fewer frames. |
| `popups` | Named pop-ups with `title`, `icon`, `cards` and `close_after` (seconds). `sun: true` shows the next sunrise and sunset under the title. With `alert: true` and `open_when:` conditions it becomes an alarm that opens on every screen, with a `snooze` after closing it by hand. While a pop-up is open, the house behind it stands still. |
| `page_after_move` | `{users: [...]}`: the page below switches once the camera has arrived, not when the movie starts. |

## Wall panel performance

A Shelly Wall Display isn't a fast computer. These options keep it responsive.

| Option | What it does |
| --- | --- |
| `pause_hidden` | Stops sending state updates to sections that are hidden. Charts in a hidden section keep their last drawing. |
| `warm_hidden` | While nobody touches the screen, it draws the hidden sections with charts in the background, one at a time. `true` or `{after, every}` in seconds (10 or more). |
| `calm_updates` | `{every: 1, live: 5, users: [...]}` (needs `pause_hidden`). While the screen is left alone, the view gets new states once every `every` seconds instead of several times a second. A tap makes it live again for `live` seconds. |

Two more options are for finding out where the time goes. Both write to the Home Assistant log (logger `huis_camera.timing`), so switch them off again when you're done.

| Option | What it does |
| --- | --- |
| `timing_log` | After every area switch, one warning line: when each step happened on that device (tap, movie, page), how long the page was blocked, and the frame rate it reaches on the new page. The line is written 15 seconds after the last tap. |
| `popup_test` | `true` or `{users: [...]}`. Opening a pop-up starts a run of about 50 seconds: the pop-up as it is and with one thing left out at a time, then the same for the page. It logs the frame rate of every step in one line. The screen changes while it runs. |

What they taught me, measured on the panel itself in December 2026:

- **A desktop browser with a slowed-down CPU is no stand-in for the panel.** It predicted 42 to 56 frames per second for the weather pop-up. The panel did 5. The cost is in drawing, not in JavaScript.
- **CSS `filter` and `backdrop-filter` on or over anything that moves are what hurts.** A thin `drop-shadow` on 14 moving weather icons cost about 120 ms per frame. A 3 px blur behind the seven bubbles on the house took more than half of every frame, on every view. The card uses neither any more (the icon shadow is only there on a light theme), which took the main view from 21 to 41 frames per second and the pop-up from 5 to 30 or more once it's open (its first seconds are still choppy).
- **A moving weather icon is cheap** (about 4 ms per frame) and doesn't make taps wait. It only looked choppy because every frame was expensive.

## The other cards in the same file

- `custom:house-charge-limit-card`: a charge limit slider for a `number` entity. It moves in `step` (default 10) steps, sets the first `daily` (default 80) percent apart from the trip zone above it, and sends one `set_value` when you let go. Give it a `level_entity` (the car's battery level) and the track becomes the whole battery, from 0: the bright fill with the percentage at its tip is what's in the car now, the dim rest is what isn't charged yet, and only the thumb marks the limit. With a `charging_entity` (`charging`, `starting` or `on`) a bolt shows next to the number and a shimmer runs from the charge up to the limit while the car charges.
- `custom:house-weather-card`: current weather and an hourly and daily forecast, with Meteocons.
- `custom:house-rain-card`: the Buienradar two-hour rain graph, from the Scrape sensor, with the forecast text from `text_entity`.
- `custom:house-radar-card`: the animated Buienradar radar image, cropped and refreshed every `refresh` seconds.
- `custom:house-daylight-card`: wraps an ApexCharts chart (`card`) and sets its time window from sunrise to just after sunset, so a winter day isn't two thirds night. `margin` widens the window in minutes, `refresh` limits redraws to once per that many seconds.
- `custom:house-corner-card`: a chart (`card`) with a second figure in its top right corner, like 'Recorddag' in the solar chart. `corner` is a template that gives a dict with `label`, `value`, `unit`, `note` and `color`.
- `custom:house-trip-calendar-card`: this month and next month as calendars, Monday to Sunday, from the `entity` `sensor.lange_rit_agenda`. Long drives are filled blue with their towns and km (a '?' after the km when a leg looks too long, an orange dot when an address wasn't found). The button underneath runs `script.lange_rit_agenda_bijwerken`. Built for the `agenda` pop-up.

## The standalone player

Open `www/house/world/index.html` in a browser to try everything without Home Assistant. **Scene states** switches the car, cable, bin, flag, tree lights and garage cutaway. The URL takes the same states: `index.html?view=main-overview&lighting=day&car=away&bin=blue&flag=on&tricolour=on&plugged=on`. Reduced motion switches straight to the destination still.

[garage-equipment.json](../www/house/world/garage-equipment.json) gives the centres of the inverters and battery cabinets in the Energy view, as fractions of the image width and height from the top left. Use these to position live readings.
