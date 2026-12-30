// Home Assistant supplies a new hass object when entity states change.
const VIEWPOINTS = ['main-overview', 'car', 'energy', 'back-yard', 'side-yard', 'sun-shades'];
// Home Assistant serves /local with a 31-day browser cache. Raise this together with the
// player.js version in index.html and the resource URL whenever the player changes.
const PLAYER_VERSION = '25';
const ACTIVITY = ['pointerdown', 'keydown', 'wheel', 'input'];
const SVG = 'http://www.w3.org/2000/svg';
const ENTITY_ID = /^[a-z_]+\.[a-z0-9_]+$/;
// States where the mower control offers to send it back to the dock.
const MOWER_OUT = ['mowing', 'returning', 'on'];
// A picture narrower than this (a phone) uses the `small` positions of the bubbles.
const SMALL_WIDTH = 500;
// Write only what changed: even an equal text or flag makes the browser lay the card out again.
const setText = (el, text) => { if (el.textContent !== text) el.textContent = text; };
const setHidden = (el, hidden) => { if (el.hidden !== Boolean(hidden)) el.hidden = Boolean(hidden); };
// The cards (hui-card) of a section, not the cards inside cards: those get their state from their parent.
const topCards = section => {
  const found = [];
  const walk = node => {
    for (const el of node.children ?? []) {
      if (el.tagName === 'HUI-CARD') { found.push(el); continue; }
      walk(el);
      if (el.shadowRoot) walk(el.shadowRoot);
    }
  };
  walk(section);
  if (section.shadowRoot) walk(section.shadowRoot);
  return found;
};
// The property descriptor (getter/setter) of an element property, from its class chain.
const accessor = (el, name) => { for (let p = Object.getPrototypeOf(el); p; p = Object.getPrototypeOf(p)) { const d = Object.getOwnPropertyDescriptor(p, name); if (d) return d; } };
// pause_hidden: whether a section shows again without being handed the states. HA's server works out state conditions
// and pushes the answer; the user and the screen size need no states either. Conditions the browser works out from the
// states itself (an attribute, another entity as the wanted state, time, location) do, so such a section is left alone.
const pushedVisibility = conditions => [].concat(conditions ?? []).every(c => {
  if (!c || typeof c !== 'object') return false;
  const kind = c.condition ?? 'state';
  if (kind === 'and' || kind === 'or' || kind === 'not') return pushedVisibility(c.conditions);
  if (kind === 'user' || kind === 'screen') return true;
  if (kind !== 'state' && kind !== 'numeric_state') return false;
  if (c.attribute !== undefined) return false;
  return [c.state, c.state_not, c.above, c.below].flat().every(v => !(typeof v === 'string' && Number.isNaN(Number(v)) && ENTITY_ID.test(v)));
});
// pause_hidden, charts: ApexCharts (apexcharts-card) redraws a whole chart after every size change of its box. A hidden
// section has width 0, so each chart redrew when its section came back at the very same width: about 3 s per Energie
// switch on the wall panel. Now a chart keeps its drawing while hidden and redraws only at another width than it was
// drawn at (ApexCharts measures its own element the same way). If ApexCharts changes these internals, nothing is skipped.
const guardChartResize = () => {
  const proto = window.ApexCharts?.prototype;
  if (!proto || proto.huisResizeGuard || typeof proto._windowResize !== 'function') return;
  const original = proto._windowResize;
  const inner = node => {
    if (!node?.isConnected) return 0;
    const style = getComputedStyle(node);
    return node.clientWidth - (parseFloat(style.paddingLeft) || 0) - (parseFloat(style.paddingRight) || 0);
  };
  proto._windowResize = function (...args) {
    const width = inner(this.el);
    if (width <= 0) return;
    const drawn = this.w?.globals?.svgWidth;
    if (typeof drawn === 'number' && drawn > 0 && Math.abs(width - drawn) < 1) return;
    return original.apply(this, args);
  };
  proto.huisResizeGuard = true;
};

// Dutch names of HA's weather conditions.
const WEATHER_NAMES = {
  'clear-night': 'Helder', cloudy: 'Bewolkt', exceptional: 'Uitzonderlijk weer', fog: 'Mist', hail: 'Hagel',
  lightning: 'Onweer', 'lightning-rainy': 'Onweer met regen', partlycloudy: 'Half bewolkt', pouring: 'Zware regen',
  rainy: 'Regen', snowy: 'Sneeuw', 'snowy-rainy': 'Natte sneeuw', sunny: 'Zonnig', windy: 'Harde wind', 'windy-variant': 'Wind en wolken',
};
// The first `length` units along a list of [x, y] points.
function leadingPart(list, length) {
  const out = [list[0]];
  let left = length;
  for (let i = 1; i < list.length && left > 0; i++) {
    const [ax, ay] = list[i - 1], [bx, by] = list[i];
    const d = Math.hypot(bx - ax, by - ay);
    if (d >= left) { out.push([ax + (bx - ax) * left / d, ay + (by - ay) * left / d]); left = 0; }
    else { out.push([bx, by]); left -= d; }
  }
  return out;
}

// One period (31 units) of the flow's dash-dot (14 dash, 7 gap, 3 dot, 7 gap, round ends), as a mask for the running strips.
// The next dash's round start shows at the right edge, so the tiles join without a seam.
const DASH_TILE = 'url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2731%27 height=%273.5%27%3E' +
  '%3Cpath d=%27M0 1.75H14M21 1.75H24M31 1.75H45%27 stroke=%27%23000%27 stroke-width=%273.5%27 stroke-linecap=%27round%27/%3E%3C/svg%3E")';

// How far a line runs outside the 752x640 picture before its first segment enters it.
function outsideLength(list) {
  const [ax, ay] = list[0], [bx, by] = list[1];
  let t = 0;
  for (const [a, b, hi] of [[ax, bx, 752], [ay, by, 640]]) {
    if (a < 0 && b > a) t = Math.max(t, -a / (b - a));
    if (a > hi && b < a) t = Math.max(t, (a - hi) / (a - b));
  }
  return Math.min(1, t) * Math.hypot(bx - ax, by - ay);
}

// weather.icons: a folder with Meteocons (Bas Milius, MIT, see the LICENSE there). [day, night] or one name for both.
// /local is cached for 31 days: raise the version when the files in the folder change.
const WEATHER_ICONS_VERSION = '1';
const METEOCONS = {
  sunny: ['clear-day', 'clear-night'], 'clear-night': ['clear-day', 'clear-night'],
  partlycloudy: ['partly-cloudy-day', 'partly-cloudy-night'], cloudy: 'cloudy', fog: ['fog-day', 'fog-night'],
  rainy: 'drizzle', pouring: 'rain', lightning: ['thunderstorms-day', 'thunderstorms-night'],
  'lightning-rainy': ['thunderstorms-day-rain', 'thunderstorms-night-rain'], snowy: 'snow', 'snowy-rainy': 'sleet',
  hail: 'hail', windy: 'wind', 'windy-variant': 'dust-wind', exceptional: 'hurricane',
};

// popup_test of the camera card: its steps, each with what is left out (see popupTestLook).
const POPUP_TEST = {
  popup: [['as it is', {}], ['page behind hidden', {page: true}], ['no radar', {radar: true}], ['still pictures', {motion: true}],
          ['none of these', {page: true, radar: true, motion: true}]],
  page: [['as it is', {}], ['no pulses and dashes', {pulse: true}], ['camera hidden', {camera: true}], ['still picture', {iconMotion: true}],
         ['none of these', {pulse: true, camera: true, iconMotion: true}]],
};

function meteocon(condition, night) {
  const name = Object.hasOwn(METEOCONS, condition) ? METEOCONS[condition] : undefined;
  return Array.isArray(name) ? name[night ? 1 : 0] : name;
}

// Without an icon folder (or when a file can't be loaded): HA's own weather icons.
const MDI_WEATHER = {
  sunny: ['weather-sunny', 'weather-night'], 'clear-night': ['weather-sunny', 'weather-night'],
  partlycloudy: ['weather-partly-cloudy', 'weather-night-partly-cloudy'], cloudy: 'weather-cloudy', fog: 'weather-fog',
  rainy: 'weather-rainy', pouring: 'weather-pouring', lightning: 'weather-lightning', 'lightning-rainy': 'weather-lightning-rainy',
  snowy: 'weather-snowy', 'snowy-rainy': 'weather-snowy-rainy', hail: 'weather-hail', windy: 'weather-windy',
  'windy-variant': 'weather-windy-variant', exceptional: 'alert-circle-outline',
};

function weatherIcon(condition, night) {
  const name = Object.hasOwn(MDI_WEATHER, condition) ? MDI_WEATHER[condition] : 'weather-cloudy';
  const icon = document.createElement('ha-icon');
  icon.setAttribute('icon', 'mdi:' + (Array.isArray(name) ? name[night ? 1 : 0] : name));
  return icon;
}

// The Meteocons move (SMIL). An animated picture makes the browser draw a new frame 60 times a second, which on
// the wall panel costs as much as everything else on an idle screen together. On the house it stands still:
// the same file without its <animate...> parts, as a blob URL (one per file).
const STILL_ICONS = new Map();
function stillIcon(url) {
  if (!STILL_ICONS.has(url)) {
    const made = fetch(url).then(r => (r.ok ? r.text() : Promise.reject(new Error(url))))
      .then(svg => URL.createObjectURL(new Blob([svg.replace(/<(animate|animateTransform|animateMotion|set)\b[^>]*?(\/>|>[\s\S]*?<\/\1>)/g, '')],
                                                {type: 'image/svg+xml'})));
    made.catch(() => STILL_ICONS.delete(url));
    STILL_ICONS.set(url, made);
  }
  return STILL_ICONS.get(url);
}

// weather.fps: the moving icon, drawn only that many times a second. The file goes into the page itself (not an
// <img>), stands still, and a timer moves its clock on step by step: each step is one redraw instead of 60 a second.
function steppedIcon(url) {
  return fetch(url).then(r => (r.ok ? r.text() : Promise.reject(new Error(url)))).then(text => {
    const svg = new DOMParser().parseFromString(text, 'image/svg+xml').documentElement;
    if (svg.localName !== 'svg' || typeof svg.pauseAnimations !== 'function') throw new Error(url);
    for (const el of svg.querySelectorAll('script, foreignObject')) el.remove();
    return document.importNode(svg, true);
  });
}

// Pop-ups live in their own shadow root in HA's root element, so the theme's variables still apply.
// sun.sun's next sunrise and sunset, soonest first, as HH:MM in HA's time zone (weather.sun and a pop-up's sun).
const SUN_EVENTS = {up: {icon: 'mdi:weather-sunset-up', name: 'Zon op'}, down: {icon: 'mdi:weather-sunset-down', name: 'Zon onder'}};
function sunEvents(sun, zone) {
  const fmt = d => d.toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit', ...(zone ? {timeZone: zone} : {})});
  return [['up', sun?.next_rising], ['down', sun?.next_setting]].map(([kind, iso]) => ({kind, at: new Date(iso)}))
    .filter(e => !isNaN(e.at)).sort((a, b) => a.at - b.at).map(e => ({...e, text: fmt(e.at)}));
}

const POPUP_CSS =
  ':host{all:initial}[hidden]{display:none!important}' +
  // top: true keeps a pop-up at the top of the screen (its first line stays put while its content grows; room for the keyboard).
  '.backdrop.top{align-items:flex-start}' +
  '.backdrop{position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;padding:16px;box-sizing:border-box;' +
  'background:rgba(0,0,0,.72);font-family:var(--ha-font-family-body,Roboto,system-ui,sans-serif)}' +
  '.dialog{width:min(640px,100%);max-height:calc(100vh - 32px);overflow:auto;box-sizing:border-box;border-radius:24px;padding:12px 12px 16px;' +
  'background:var(--primary-background-color,#111);color:var(--primary-text-color,#fff);box-shadow:0 16px 48px rgba(0,0,0,.6);' +
  'display:flex;flex-direction:column;gap:12px;overscroll-behavior:contain}' +
  'header{display:flex;align-items:center;gap:10px;padding:4px 4px 0 10px}.head-icon{--mdc-icon-size:24px;color:var(--secondary-text-color)}' +
  '.title{flex:1;font-size:20px;font-weight:500;line-height:28px}' +
  '.close{flex:none;width:44px;height:44px;border:0;border-radius:50%;background:rgba(127,127,127,.2);color:inherit;cursor:pointer;' +
  'display:grid;place-items:center;-webkit-tap-highlight-color:transparent}.close ha-icon{--mdc-icon-size:24px}' +
  '.cards,.box{display:flex;flex-direction:column;gap:12px}.cards:empty{display:none}' +
  '.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:12px}.row>*{min-width:0}' +
  // sun: true, the next sunrise and sunset in one line right under the title.
  '.sunline{display:flex;flex-wrap:wrap;align-items:center;gap:6px 28px;padding:0 10px;font-size:16px;line-height:22px}' +
  '.sunline span{display:inline-flex;align-items:center;gap:8px}.sunline ha-icon{--mdc-icon-size:22px;color:#ffd54f}' +
  '.message{display:flex;flex-direction:column;align-items:center;gap:6px}.text{font-size:16px;line-height:22px}.since{font-size:14px;opacity:.85}' +
  '.big-icon{display:none}.dismiss{display:none}' +
  // The alarm: deep red and bright red, once a second (slow enough to be safe to look at).
  '.backdrop.alert{background:rgba(110,0,0,.7)}' +
  '.dialog.alert{width:min(560px,100%);align-items:center;text-align:center;padding:32px 24px 28px;gap:10px;color:#fff;' +
  'background:#b71c1c;animation:alarm 1s steps(1) infinite}' +
  '.dialog.alert .big-icon{display:block;--mdc-icon-size:104px;order:-2;animation:alarm-icon 1s steps(1) infinite}' +
  '.dialog.alert header{order:-1;padding:0;justify-content:center}.dialog.alert .title{flex:none;font-size:34px;font-weight:700;line-height:40px}' +
  '.dialog.alert .text{font-size:22px;line-height:30px;font-weight:500}.dialog.alert .since{font-size:18px}' +
  '.dialog.alert .dismiss{display:block;margin-top:14px;padding:14px 30px;border:2px solid #fff;border-radius:999px;background:rgba(0,0,0,.25);' +
  'color:#fff;font:600 18px/22px inherit;font-family:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}' +
  '@keyframes alarm{0%{background:#8e0000;box-shadow:0 0 0 0 rgba(255,23,68,0)}50%{background:#ff1744;box-shadow:0 0 70px 24px rgba(255,23,68,.75)}}' +
  '@keyframes alarm-icon{0%{transform:scale(1)}50%{transform:scale(1.08)}}';

class HouseCameraCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.frame = document.createElement('iframe');
    this.frame.title = 'House cameras';
    this.frame.style.cssText = 'display:block;width:100%;height:100%;border:0';
    this.frame.addEventListener('load', () => {
      this.watchFrame();
      this.lastMessage = undefined;
      this.lastSelection = undefined;
      this.sendPositions();
      this.sendSelection();
    });
    this.styles = document.createElement('style');
    // Any card can sit on top of the picture, e.g. status chips.
    this.overlayBox = document.createElement('div');
    this.overlayBox.className = 'overlay';
    // Tap controls placed on the picture of one viewpoint (irrigation zones, blinds).
    this.spotBox = document.createElement('div');
    this.spotBox.className = 'spots';
    // Invisible tap areas on the picture that lead to another area (the car, the roof panels, ...).
    this.regionBox = document.createElement('div');
    this.regionBox.className = 'regions';
    // Animated lines on the picture, e.g. power to or from the grid. Same 752x640 frame as the stills.
    this.flowBox = document.createElementNS(SVG, 'svg');
    this.flowBox.classList.add('flows');
    this.flowBox.setAttribute('viewBox', '0 0 752 640');
    this.flowBox.setAttribute('preserveAspectRatio', 'none');
    this.flowBox.setAttribute('aria-hidden', 'true');
    // The running dashes of those lines, on a 752x640 stage scaled to the card (like the SVG's viewBox).
    this.dashBox = document.createElement('div');
    this.dashBox.className = 'dashes';
    this.dashStage = document.createElement('div');
    this.dashStage.className = 'dash-stage';
    this.dashBox.append(this.dashStage);
    this.dashFit = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { this.fitDashes(); this.fitSmall(); }) : null;
    this.lastDirection = {};
    // The current weather as a small picture in a corner; a tap opens a pop-up (the forecast).
    this.weatherButton = document.createElement('button');
    this.weatherButton.type = 'button';
    this.weatherButton.className = 'weather';
    // weather.sun: the next sunrise or sunset (whichever comes first) under the picture.
    this.sunTimes = document.createElement('div');
    this.sunTimes.className = 'sun';
    this.weatherButton.addEventListener('click', event => {
      event.stopPropagation();
      if (this.weather?.popup) this.openPopup(this.weather.popup);
    });
    this.shadowRoot.append(this.styles, this.frame, this.regionBox, this.flowBox, this.dashBox, this.spotBox, this.weatherButton, this.overlayBox);
    // Buttons and chips anywhere on the dashboard select an area with a fire-dom-event action:
    // {action: fire-dom-event, huis_gebied: <option>}, or open a pop-up with huis_popup: <name>.
    // The helper depends on who is logged in.
    this.onArea = event => {
      const option = event.detail?.huis_gebied;
      // area_popups: a tap on the area that is already shown opens its pop-up instead (Muziek --> Zoeken). Still
      // inside the tap, so a text field in it may bring up the keyboard.
      const again = typeof option === 'string' ? this.areaPopups?.[option] : undefined;
      if (again && this.popups?.[again] && this.states?.[this.entityFor()]?.state === option) this.openPopup(again);
      else if (typeof option === 'string' && option) this.selectArea(option);
      const popup = event.detail?.huis_popup;
      if (typeof popup === 'string' && this.popups?.[popup]) this.openPopup(popup);
      // A card inside a pop-up closes it with {huis_popup_close: true} (an alarm stays).
      if (event.detail?.huis_popup_close === true && this.openName && !this.popups?.[this.openName]?.alert) this.closePopup();
    };
    this.onResize = () => { this.applyPin(); this.fitSmall(); this.renderSpots(); };
    this.onActivity = event => {
      // timing_log: the last touches, so a missing idle return can be explained.
      if (this.timingLog) {
        const touches = this.touches ?? (this.touches = []);
        touches.push([event.type + (event.type === 'keydown' ? '(' + event.key + ')' : '') + (event.isTrusted ? '' : '(synthetic)'), performance.now()]);
        if (touches.length > 6) touches.splice(0, touches.length - 6);
      }
      // The wall panel sends key events by itself while someone stands in front of it (its presence sensor, it seems):
      // only touches, clicks and the wheel count as somebody using the screen.
      if (event.type === 'keydown') return;
      this.lastTouch = performance.now();
      if (this.warming) this.endWarm();
      this.armIdle();
      this.armPopupClose();
    };
    // calm_updates: a tap on a control (or letting go of a slider) wants its answer at once. A finger that scrolls ends
    // in pointercancel, not pointerup, so scrolling stays calm. HA's cards swallow the click of a touch: hence pointerup.
    // A tap that changes the area is undone in selectArea: the camera move and the new page need the time more.
    this.onTap = () => { if (this.calmUpdates) this.liveUntil = performance.now() + this.calmUpdates.live; };
    this.onKey = event => { if (event.key === 'Escape' && this.openName && !this.popups?.[this.openName]?.alert) this.closePopup(); };
    // A card in the overlay that loads later (e.g. Mushroom) asks HA to rebuild it. Handle that here,
    // so HA doesn't rebuild the whole house card, and the chips don't stay hidden.
    this.overlayBox.addEventListener('ll-rebuild', event => {
      event.stopPropagation();
      this.buildOverlay(this.overlayConfig).catch(() => {});
    });
    // The pinned block and the header change size after the first frame (late cards, kiosk mode
    // hiding or showing the header), so the pin is re-checked whenever either does.
    this.pinWatch = typeof ResizeObserver === 'function' ? new ResizeObserver(() => this.applyPin()) : null;
    this.onMessage = event => {
      if (event.source !== this.frame.contentWindow || event.origin !== location.origin) return;
      if (event.data?.type === 'house-camera-request') this.request(event.data);
      // The move has started: now switch the page as well.
      if (event.data?.type === 'house-camera-moving') this.tmark('moving');
      if (event.data?.type === 'house-camera-moving' && this.pendingSend && !this.pendingAfterMove) this.releasePending();
      if (event.data?.type === 'house-camera-shown') {
        this.tmark('shown');
        this.shownView = event.data.view;
        this.renderSpots();
        if (this.timing) requestAnimationFrame(() => this.tmark('bubbles-frame'));
        // page_after_move: the camera and its bubbles are there, now the page may switch.
        const waiting = this.pendingAfterMove;
        if (this.pendingSend && waiting === event.data.view) requestAnimationFrame(() => { if (this.pendingAfterMove === waiting) this.releasePending(); });
      }
    };
  }

  setConfig(config) {
    const supplied = config.shades ?? {};
    if (typeof supplied !== 'object' || Array.isArray(supplied)) throw new Error('Expected a mapping under shades.');
    const shades = {};
    for (const [key, settings] of Object.entries(supplied)) {
      if (!['links', 'rechts', 'cube'].includes(key)) throw new Error('Unknown shade: ' + key);
      const entry = typeof settings === 'string' ? {entity: settings} : settings;
      // A cover, or a dropdown with Open / Iets dicht / Dicht style options for testing.
      if (!/^(cover|input_select|select)\.[a-z0-9_]+$/.test(entry?.entity)) throw new Error('Set a cover or dropdown entity for ' + key + '.');
      if (entry.invert !== undefined && typeof entry.invert !== 'boolean') throw new Error('invert must be true or false.');
      shades[key] = entry;
    }
    if (config.entity !== undefined && !/^[a-z_]+\.[a-z0-9_]+$/.test(config.entity)) {
      throw new Error('entity must be an entity ID, such as input_select.huis_gebied.');
    }
    const views = config.views ?? {};
    if (typeof views !== 'object' || Array.isArray(views)) throw new Error('Expected a mapping under views.');
    for (const [option, view] of Object.entries(views)) {
      if (!VIEWPOINTS.includes(view)) throw new Error('Unknown viewpoint for ' + option + ': ' + view);
    }
    if (config.view !== undefined && !VIEWPOINTS.includes(config.view)) throw new Error('Unknown view: ' + config.view);
    if (config.lighting !== undefined && !['auto', 'day', 'evening'].includes(config.lighting)) {
      throw new Error('lighting must be auto, day or evening.');
    }
    this.sceneEntities = {};
    for (const key of ['car','plugged','bin','flag','tricolour','garage','mower']) {
      if (config[key] === undefined) continue;
      const entity = key === 'mower' && typeof config.mower === 'object' ? config.mower?.entity : config[key];
      if (!/^[a-z_]+\.[a-z0-9_]+$/.test(entity)) throw new Error('Expected an entity ID for ' + key + '.');
      this.sceneEntities[key] = entity;
    }
    // mower.every: seconds between poses, 'visit' for a new pose per visit to the garden,
    // or an entity (a test dropdown) whose state holds one of those (6 seconden, Per bezoek).
    const every = typeof config.mower === 'object' ? config.mower?.every : undefined;
    if (every !== undefined && every !== 'visit' && !(typeof every === 'number' && every >= 1 && every <= 3600) && !ENTITY_ID.test(String(every))) {
      throw new Error('mower.every must be a number of seconds (1 to 3600), visit, or an entity ID.');
    }
    this.mowerEvery = every ?? 3;
    // A theme (winter, ...) from a dropdown whose option names it, or from on/off entities per theme.
    let theme;
    if (typeof config.theme === 'string') {
      if (!/^[a-z_]+\.[a-z0-9_]+$/.test(config.theme)) throw new Error('theme must be an entity ID, or a mapping from theme to an on/off entity.');
      // An on/off entity cannot name a theme; it belongs in the mapping form.
      if (/^(binary_sensor|input_boolean|switch|light)\./.test(config.theme)) {
        throw new Error('For an on/off entity, use theme: {winter: ' + config.theme + '}.');
      }
      theme = config.theme;
    } else if (config.theme !== undefined) {
      if (!config.theme || typeof config.theme !== 'object' || Array.isArray(config.theme) || !Object.keys(config.theme).length) {
        throw new Error('theme must be an entity ID, or a mapping from theme to an on/off entity.');
      }
      for (const [name, entity] of Object.entries(config.theme)) {
        if (!/^[a-z0-9-]{1,32}$/.test(name) || name === 'none') throw new Error('Unknown theme name: ' + name);
        if (typeof entity !== 'string' || !/^[a-z_]+\.[a-z0-9_]+$/.test(entity)) throw new Error('Expected an entity ID for theme ' + name + '.');
      }
      theme = {...config.theme};
    }
    this.theme = theme;
    // Decorations (Sinterklaas, ...): a top layer per name while its on/off entity is on.
    let decorations;
    if (config.decorations !== undefined) {
      if (!config.decorations || typeof config.decorations !== 'object' || Array.isArray(config.decorations) || !Object.keys(config.decorations).length) {
        throw new Error('decorations must be a mapping from decoration to an on/off entity.');
      }
      for (const [name, entity] of Object.entries(config.decorations)) {
        if (!/^[a-z0-9-]{1,32}$/.test(name) || name === 'none') throw new Error('Unknown decoration name: ' + name);
        if (typeof entity !== 'string' || !/^[a-z_]+\.[a-z0-9_]+$/.test(entity)) throw new Error('Expected an entity ID for decoration ' + name + '.');
      }
      decorations = {...config.decorations};
    }
    this.decorations = decorations;
    if (config.controls !== undefined && !['none', 'player'].includes(config.controls)) {
      throw new Error('controls must be none or player.');
    }
    const userEntities = config.user_entities ?? {};
    if (typeof userEntities !== 'object' || Array.isArray(userEntities)) throw new Error('Expected a mapping under user_entities.');
    for (const [user, entity] of Object.entries(userEntities)) {
      if (!/^[a-z_]+\.[a-z0-9_]+$/.test(entity)) throw new Error('Expected an entity ID for user ' + user + '.');
    }
    const idle = config.idle_return;
    if (idle !== undefined) {
      if (typeof idle !== 'object' || idle === null || Array.isArray(idle)) throw new Error('idle_return must be a mapping with after and area.');
      if (!(typeof idle.after === 'number' && idle.after > 0)) throw new Error('idle_return.after must be a number of seconds.');
      if (typeof idle.area !== 'string' || !idle.area) throw new Error('idle_return.area must name an area.');
      if (idle.users !== undefined && !(Array.isArray(idle.users) && idle.users.every(u => typeof u === 'string'))) {
        throw new Error('idle_return.users must be a list of user names.');
      }
    }
    const after = config.page_after_move;
    if (after !== undefined && typeof after !== 'boolean') {
      if (typeof after !== 'object' || after === null || Array.isArray(after)) throw new Error('page_after_move must be true or a mapping with users.');
      if (after.users !== undefined && !(Array.isArray(after.users) && after.users.every(u => typeof u === 'string'))) {
        throw new Error('page_after_move.users must be a list of user names.');
      }
    }
    const test = config.popup_test;
    if (test !== undefined && typeof test !== 'boolean') {
      if (typeof test !== 'object' || test === null || Array.isArray(test)) throw new Error('popup_test must be true or a mapping with users.');
      if (test.users !== undefined && !(Array.isArray(test.users) && test.users.every(u => typeof u === 'string'))) {
        throw new Error('popup_test.users must be a list of user names.');
      }
    }
    const areaPopups = config.area_popups;
    if (areaPopups !== undefined && !(areaPopups && typeof areaPopups === 'object' && !Array.isArray(areaPopups) &&
        Object.values(areaPopups).every(name => typeof name === 'string' && config.popups?.[name]))) {
      throw new Error('area_popups must map an area to the name of one of the pop-ups.');
    }
    const vstep = config.volume_step;
    if (vstep !== undefined && !(vstep && /^media_player\.[a-z0-9_]+$/.test(vstep.entity ?? '') && /^script\.[a-z0-9_]+$/.test(vstep.script ?? ''))) {
      throw new Error('volume_step needs entity (a media_player) and script.');
    }
    const warm = config.warm_hidden;
    if (warm !== undefined && typeof warm !== 'boolean') {
      if (typeof warm !== 'object' || warm === null || Array.isArray(warm)) throw new Error('warm_hidden must be true or a mapping with after and every.');
      for (const key of ['after', 'every']) {
        if (warm[key] !== undefined && !(typeof warm[key] === 'number' && warm[key] >= 10)) throw new Error('warm_hidden.' + key + ' must be a number of seconds (10 or more).');
      }
    }
    if (warm && config.pause_hidden !== true) throw new Error('warm_hidden needs pause_hidden: true.');
    const calm = config.calm_updates;
    if (calm !== undefined && typeof calm !== 'boolean') {
      if (typeof calm !== 'object' || calm === null || Array.isArray(calm)) throw new Error('calm_updates must be true or a mapping with every, live and users.');
      for (const key of ['every', 'live']) {
        if (calm[key] !== undefined && !(typeof calm[key] === 'number' && calm[key] > 0)) throw new Error('calm_updates.' + key + ' must be a number of seconds.');
      }
      if (calm.users !== undefined && !(Array.isArray(calm.users) && calm.users.every(u => typeof u === 'string'))) {
        throw new Error('calm_updates.users must be a list of user names.');
      }
    }
    if (calm && config.pause_hidden !== true) throw new Error('calm_updates needs pause_hidden: true.');
    for (const key of ['daynight', 'pin', 'timing_log', 'pause_hidden', 'layout_log']) {
      if (config[key] !== undefined && typeof config[key] !== 'boolean') throw new Error(key + ' must be true or false.');
    }
    if (config.overlay !== undefined && (typeof config.overlay !== 'object' || !config.overlay.type)) {
      throw new Error('overlay must be a card configuration with a type.');
    }
    const hotspots = config.hotspots ?? [];
    if (!Array.isArray(hotspots)) throw new Error('hotspots must be a list.');
    for (const spot of hotspots) {
      if (!VIEWPOINTS.includes(spot?.view)) throw new Error('Unknown viewpoint for a hotspot: ' + spot?.view);
      if (!/^[a-z_]+\.[a-z0-9_]+$/.test(spot.entity)) throw new Error('Expected an entity ID for a hotspot.');
      if (typeof spot.x !== 'number' || typeof spot.y !== 'number') throw new Error('A hotspot needs x and y in percent.');
      if (spot.action !== undefined && !['toggle', 'cover', 'info', 'mower'].includes(spot.action)) throw new Error('hotspot action must be toggle, cover, info or mower.');
      if (spot.action === 'mower' && !spot.entity.startsWith('lawn_mower.')) throw new Error('action: mower needs a lawn_mower entity.');
      if (spot.detail_entity !== undefined && !/^[a-z_]+\.[a-z0-9_]+$/.test(spot.detail_entity)) throw new Error('detail_entity must be an entity ID.');
      if (spot.show_when !== undefined && (typeof spot.show_when !== 'object' || !/^[a-z_]+\.[a-z0-9_]+$/.test(spot.show_when?.entity ?? ''))) {
        throw new Error('show_when needs an entity and a state.');
      }
      const move = spot.move_when;
      if (move !== undefined && (typeof move !== 'object' || !/^[a-z_]+\.[a-z0-9_]+$/.test(move?.entity ?? '') || move.state === undefined ||
          !['x', 'y'].some(k => typeof move[k] === 'number') || ['x', 'y'].some(k => move[k] !== undefined && typeof move[k] !== 'number'))) {
        throw new Error('move_when needs an entity, a state (or a list) and x and/or y in percent.');
      }
      const small = spot.small;
      if (small !== undefined && (typeof small !== 'object' || !['x', 'y'].some(k => typeof small?.[k] === 'number') ||
          ['x', 'y'].some(k => small[k] !== undefined && typeof small[k] !== 'number'))) {
        throw new Error('small needs x and/or y in percent, for a phone.');
      }
      if (spot.end_entity !== undefined && !/^[a-z_]+\.[a-z0-9_]+$/.test(spot.end_entity)) throw new Error('end_entity must be an entity ID.');
      if (spot.humidity_entity !== undefined && !/^[a-z_]+\.[a-z0-9_]+$/.test(spot.humidity_entity)) throw new Error('humidity_entity must be an entity ID.');
      if (spot.round !== undefined && typeof spot.round !== 'boolean') throw new Error('round must be true or false.');
      if (spot.lamp !== undefined && (typeof spot.lamp !== 'boolean' || (spot.lamp && (spot.action !== 'info' || !spot.active_when?.color))))
        throw new Error('lamp is for an info bubble with an active_when colour.');
      if (spot.state_text !== undefined && (typeof spot.state_text !== 'object' || spot.state_text === null || Array.isArray(spot.state_text)
          || Object.values(spot.state_text).some(v => typeof v !== 'string'))) throw new Error('state_text maps states to text, e.g. {on: actief}.');
      if (spot.placeholder !== undefined && typeof spot.placeholder !== 'string') throw new Error('placeholder must be text.');
      if (spot.watts !== undefined && (typeof spot.watts !== 'boolean' || (spot.watts && spot.action !== 'info')))
        throw new Error('watts is true or false, for an info bubble.');
      if (spot.fill !== undefined && typeof spot.fill !== 'boolean') throw new Error('fill must be true or false.');
      if (spot.center !== undefined && typeof spot.center !== 'boolean') throw new Error('center must be true or false.');
      if (spot.list !== undefined && (typeof spot.list !== 'boolean' || (spot.list && !spot.rows?.length))) throw new Error('list needs rows: the bubble shows only its rows.');
      if (spot.label_line !== undefined && (typeof spot.label_line !== 'boolean' || (spot.label_line && (!spot.label || spot.detail_entity)))) {
        throw new Error('label_line needs a label and no detail_entity: the label gets its own line above the reading.');
      }
      if (spot.rows !== undefined && (spot.action !== 'info' || !Array.isArray(spot.rows) || !spot.rows.every(row => typeof row === 'object' &&
          /^[a-z_]+\.[a-z0-9_]+$/.test(row?.entity ?? '') && typeof row.label === 'string' &&
          ['icon', 'negative_label', 'negative_icon'].every(k => row[k] === undefined || typeof row[k] === 'string')))) {
        throw new Error('rows (info bubbles only) is a list of {entity, label, icon, negative_label, negative_icon}.');
      }
      if (spot.tap_action !== undefined && (typeof spot.tap_action !== 'object' || typeof spot.tap_action?.action !== 'string')) {
        throw new Error('tap_action must be an action like on any card (action: perform-action, ...).');
      }
      const when = spot.active_when;
      const states = when?.state === undefined || typeof when.state === 'string' ||
        (Array.isArray(when.state) && when.state.length && when.state.every(v => typeof v === 'string'));
      const limits = ['above', 'below'].every(k => when?.[k] === undefined || typeof when[k] === 'number');
      if (when !== undefined && (typeof when !== 'object' || !ENTITY_ID.test(when?.entity ?? '') || !states || !limits ||
          (when.state === undefined) === (when.above === undefined && when.below === undefined) ||
          (when.color !== undefined && typeof when.color !== 'string'))) {
        throw new Error('active_when needs an entity and either a state (or a list of states) or above/below numbers; color is optional.');
      }
    }
    const flows = config.flows ?? [];
    if (!Array.isArray(flows)) throw new Error('flows must be a list.');
    for (const flow of flows) {
      if (!VIEWPOINTS.includes(flow?.view)) throw new Error('Unknown viewpoint for a flow: ' + flow?.view);
      if (!ENTITY_ID.test(flow.entity ?? '')) throw new Error('A flow needs a numeric entity.');
      if (!Array.isArray(flow.path) || flow.path.length < 2 || flow.path.some(p => !Array.isArray(p) || p.length !== 2 || p.some(n => typeof n !== 'number'))) {
        throw new Error('A flow needs path: two or more [x, y] points in percent.');
      }
      for (const key of ['color', 'reverse_color']) if (flow[key] !== undefined && typeof flow[key] !== 'string') throw new Error(key + ' must be a colour.');
      if (flow.full !== undefined && !(typeof flow.full === 'number' && flow.full > 0)) throw new Error('full must be a positive number.');
      if (flow.fade !== undefined && !(typeof flow.fade === 'number' && flow.fade > 0 && flow.fade < 1)) throw new Error('fade must be a share of the line between 0 and 1.');
      if (flow.idle !== undefined && !(typeof flow.idle === 'number' && flow.idle >= 0)) throw new Error('idle must be a number (below it the line stands still).');
      if (flow.idle_color !== undefined && typeof flow.idle_color !== 'string') throw new Error('idle_color must be a colour.');
      if (flow.cap !== undefined && !(typeof flow.cap === 'number' && flow.cap >= 0)) throw new Error('cap must be a length in picture pixels.');
      const under = flow.under === undefined ? [] : Array.isArray(flow.under?.[0]?.[0]) ? flow.under : [flow.under];
      if (under.some(poly => !Array.isArray(poly) || poly.length < 3 || poly.some(p => !Array.isArray(p) || p.length !== 2 || p.some(n => typeof n !== 'number')))) {
        throw new Error('under must be a polygon (three or more [x, y] points in percent), or a list of them.');
      }
    }
    const popups = config.popups ?? {};
    if (typeof popups !== 'object' || Array.isArray(popups)) throw new Error('popups must be a mapping from a name to a pop-up.');
    for (const [name, popup] of Object.entries(popups)) {
      if (!popup || typeof popup !== 'object' || Array.isArray(popup)) throw new Error('Pop-up ' + name + ' must be a mapping.');
      const isCard = c => c && typeof c === 'object' && !Array.isArray(c) && typeof c.type === 'string';
      if (popup.cards !== undefined && !(Array.isArray(popup.cards) && popup.cards.every(c => isCard(c) || (Array.isArray(c) && c.length && c.every(isCard))))) {
        throw new Error('cards of pop-up ' + name + ' must be a list of card configurations (a list inside it is one row, side by side).');
      }
      if (popup.width !== undefined && !(typeof popup.width === 'number' && popup.width >= 280 && popup.width <= 1600)) {
        throw new Error('width of pop-up ' + name + ' must be a number of pixels (280-1600).');
      }
      for (const key of ['title', 'icon', 'text', 'close_text']) {
        if (popup[key] !== undefined && typeof popup[key] !== 'string') throw new Error(key + ' of pop-up ' + name + ' must be text.');
      }
      if (popup.alert !== undefined && typeof popup.alert !== 'boolean') throw new Error('alert must be true or false.');
      if (popup.sun !== undefined && typeof popup.sun !== 'boolean') throw new Error('sun of pop-up ' + name + ' must be true or false.');
      if (popup.top !== undefined && typeof popup.top !== 'boolean') throw new Error('top of pop-up ' + name + ' must be true or false.');
      for (const key of ['close_after', 'snooze']) {
        if (popup[key] !== undefined && !(typeof popup[key] === 'number' && popup[key] > 0)) throw new Error(key + ' must be a number of seconds.');
      }
      const when = popup.open_when === undefined ? [] : [].concat(popup.open_when);
      for (const w of when) {
        if (typeof w !== 'object' || !ENTITY_ID.test(w?.entity ?? '') ||
            !(typeof w.state === 'string' || (Array.isArray(w.state) && w.state.length && w.state.every(v => typeof v === 'string')))) {
          throw new Error('open_when needs an entity and a state (or a list of them).');
        }
      }
    }
    const weather = config.weather;
    if (weather !== undefined) {
      const w = typeof weather === 'string' ? {entity: weather} : weather;
      if (!/^weather\.[a-z0-9_]+$/.test(w?.entity ?? '')) throw new Error('weather needs a weather entity, e.g. weather.buienradar.');
      if (w.views !== undefined && !(Array.isArray(w.views) && w.views.every(v => VIEWPOINTS.includes(v)))) throw new Error('weather.views must be a list of viewpoints.');
      if (w.popup !== undefined && !Object.hasOwn(popups, w.popup)) throw new Error('weather.popup names a pop-up that is not under popups.');
      if (w.icons !== undefined && !(typeof w.icons === 'string' && /^(\/|https?:\/\/)\S+$/.test(w.icons))) {
        throw new Error('weather.icons must be a folder URL, e.g. /local/house/world/weather/meteocons-line.');
      }
      if (w.animate !== undefined && typeof w.animate !== 'boolean') throw new Error('weather.animate must be true or false.');
      if (w.sun !== undefined && typeof w.sun !== 'boolean') throw new Error('weather.sun must be true or false.');
      if (w.fps !== undefined && !(typeof w.fps === 'number' && w.fps >= 1 && w.fps <= 30)) throw new Error('weather.fps must be a number from 1 to 30.');
      if (w.fps !== undefined && w.animate !== true) throw new Error('weather.fps needs weather.animate: true.');
    }
    const regions = config.regions ?? [];
    if (!Array.isArray(regions)) throw new Error('regions must be a list.');
    for (const region of regions) {
      if (!VIEWPOINTS.includes(region?.view)) throw new Error('Unknown viewpoint for a region: ' + region?.view);
      if (typeof region.area !== 'string' || !region.area) throw new Error('A region needs the area it leads to.');
      if (!Array.isArray(region.rect) || region.rect.length !== 4 || region.rect.some(n => typeof n !== 'number')) {
        throw new Error('A region needs rect: [x, y, width, height] in percent.');
      }
    }

    this.shades = shades;
    this.entity = config.entity;
    this.views = views;
    this.startView = config.view;
    this.lighting = config.lighting;
    this.controls = config.controls ?? 'player';
    this.userEntities = userEntities;
    this.idleReturn = idle;
    this.timingLog = config.timing_log === true;
    this.layoutLog = config.layout_log === true;
    this.volumeStep = config.volume_step;
    this.areaPopups = config.area_popups;
    this.pauseHidden = config.pause_hidden === true;
    this.pageAfterMove = after === true ? {} : after || undefined;
    this.popupTest = test === true ? {} : test || undefined;
    this.warmHidden = warm ? {after: warm.after ?? 60, every: warm.every ?? 300} : undefined;
    this.calmUpdates = calm ? {every: (calm.every ?? 1) * 1000, live: (calm.live ?? 5) * 1000, users: calm.users} : undefined;
    this.daynight = config.daynight;
    this.pin = config.pin === true;
    this.weather = weather === undefined ? undefined : typeof weather === 'string' ? {entity: weather} : {...weather};
    this.weatherKey = undefined;
    const popupsKey = JSON.stringify(popups);
    if (popupsKey !== this.popupsKey) {
      this.popupsKey = popupsKey;
      if (this.openName) this.closePopup();
      this.dropPopupCards();
      this.popups = popups;
      this.alertSnooze = {};
    }
    // The entities this card shows or follows. HA hands every card a new hass for any change in the house
    // (power meters tick every few seconds); when none of these changed, there is nothing to do.
    const watch = new Set(['sun.sun']);
    const add = entity => { if (typeof entity === 'string' && entity) watch.add(entity); };
    add(config.entity);
    Object.values(userEntities).forEach(add);
    Object.values(this.sceneEntities).forEach(add);
    if (typeof this.mowerEvery === 'string' && this.mowerEvery !== 'visit') add(this.mowerEvery);
    if (typeof theme === 'string') add(theme); else if (theme) Object.values(theme).forEach(add);
    if (decorations) Object.values(decorations).forEach(add);
    Object.values(shades).forEach(entry => add(entry.entity));
    for (const spot of hotspots) {
      [spot.entity, spot.detail_entity, spot.end_entity, spot.humidity_entity, spot.show_when?.entity, spot.move_when?.entity, spot.active_when?.entity].forEach(add);
      (spot.rows ?? []).forEach(row => add(row.entity));
    }
    flows.forEach(flow => add(flow.entity));
    add(this.weather?.entity);
    if (this.weather?.sun || Object.values(popups).some(popup => popup.sun === true)) add('sun.sun');
    for (const popup of Object.values(popups)) [].concat(popup.open_when ?? []).forEach(when => add(when.entity));
    this.watch = [...watch];
    this.seen = undefined;
    this.buildSpots(hotspots);
    this.buildRegions(regions);
    this.buildFlows(flows);
    const bare = this.controls === 'none';
    this.styles.textContent = ':host{display:block;position:relative;aspect-ratio:' + (bare ? '752/640' : '752/760') +
                              ';min-height:' + (bare ? 240 : 320) + 'px}' +
                              // Pinned on a wide screen, the house never takes more than about 60% of the height.
                              (this.pin ? ':host{max-width:calc(62vh * 752 / 640);margin-inline:auto}' : '') +
                              '.overlay{position:absolute;top:8px;right:8px;z-index:2}' +
                              // The weather picture in the dark sky top-left, no label.
                              '.weather{position:absolute;top:4%;left:4%;z-index:2;display:none;width:clamp(46px,9%,72px);aspect-ratio:1;' +
                              'padding:0;border:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent;' +
                              'filter:drop-shadow(0 2px 4px rgba(0,0,0,.5))}.weather.shown{display:block}' +
                              '.weather::before{content:"";position:absolute;inset:-8px}' +
                              '.weather img,.weather>svg{display:block;width:100%;height:100%;pointer-events:none;-webkit-user-drag:none}' +
                              '.weather ha-icon{display:flex;width:100%;height:100%;--mdc-icon-size:100%;color:#fff}' +
                              // weather.sun: one short line under the picture, the next sunrise or sunset.
                              '.weather .sun{position:absolute;top:100%;left:50%;transform:translateX(-50%);margin-top:2px;display:grid;' +
                              'grid-template-columns:auto auto;column-gap:4px;align-items:center;color:#fff;' +
                              'font:600 12px/17px system-ui,sans-serif;white-space:nowrap;text-shadow:0 1px 2px rgba(0,0,0,.8)}' +
                              '.weather .sun ha-icon{width:15px;height:15px;--mdc-icon-size:15px;color:#ffd54f}' +
                              '.spots{position:absolute;inset:0;z-index:1;pointer-events:none}' +
                              '.regions{position:absolute;inset:0;z-index:1;pointer-events:none}' +
                              '.flows{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none;overflow:hidden}' +
                              '.flow{display:none}.flow.shown{display:inline}.flow polyline{fill:none;stroke-linecap:round;stroke-linejoin:round}' +
                              // A dark edge and a dim cable, with glowing dashes running over it while power flows.
                              '.flow .halo{stroke:rgba(0,0,0,.55);stroke-width:9}.flow .cable{stroke:rgba(255,255,255,.3);stroke-width:3}' +
                              // The glow is one even tube; only the dash-dot core runs, so the ends don't flicker.
                              '.flow .line{stroke-dasharray:14 7 3 7;stroke-width:3.5}' +
                              '.flow .glow{display:none}.flow .glow.wide{stroke-width:14;stroke-opacity:.17}.flow .glow.mid{stroke-width:7;stroke-opacity:.33}' +
                              '.flow.still .line{stroke:rgba(255,255,255,.45)}' +
                              '.flow.moving .glow{display:inline}.flow.moving .line:not(.cap){visibility:hidden}' +
                              // While power flows, the running dash-dot is made of HTML strips that the graphics chip slides along
                              // (a transform animation). A moving SVG dash offset makes the browser redraw the page 60 times a second.
                              '.dashes{position:absolute;inset:0;z-index:1;pointer-events:none;overflow:hidden}' +
                              '.dash-stage{position:absolute;left:0;top:0;width:752px;height:640px;transform-origin:0 0}' +
                              '.dash-flow{position:absolute;inset:0;display:none}.dash-flow.shown{display:block}' +
                              '.dash-seg{position:absolute;height:3.5px;transform-origin:0 50%;overflow:hidden}' +
                              '.dash-run{position:absolute;top:0;height:3.5px;-webkit-mask:' + DASH_TILE + ' 0 0/31px 3.5px repeat-x;' +
                              'mask:' + DASH_TILE + ' 0 0/31px 3.5px repeat-x;animation:dash-run 1s linear infinite}' +
                              '@keyframes dash-run{from{transform:translateX(0)}to{transform:translateX(31px)}}' +
                              '@media (prefers-reduced-motion: reduce){.dash-run{animation:none}}' +
                              // Solid pieces at both ends: the dashes come out of them, so nothing blinks at the tips.
                              '.flow .line.cap{stroke-dasharray:none}' +
                              // Idle (a value inside the dead band): a calm line in its own colour with a soft glow, no movement.
                              '.flow.idle .glow.mid{display:inline;stroke-opacity:.2}' +
                              '.region{position:absolute;display:none;pointer-events:auto;cursor:pointer;background:transparent;' +
                              '-webkit-tap-highlight-color:transparent}.region.shown{display:block}' +
                              '.spot{position:absolute;transform:translate(-50%,-50%);pointer-events:auto;display:none;align-items:center;' +
                              'gap:4px;padding:4px 10px 4px 7px;border-radius:16px;border:1px solid rgba(255,255,255,.45);' +
                              'background:rgba(12,14,18,.8);color:#fff;font:600 12px/16px system-ui,sans-serif;white-space:nowrap;' +
                              'text-shadow:0 1px 2px rgba(0,0,0,.6);' +
                              // No blur of the picture behind a bubble: on the wall panel that took more than half of every frame.
                              'cursor:pointer;-webkit-tap-highlight-color:transparent}' +
                              '.spot::before{content:"";position:absolute;inset:-10px}' +
                              '.spot.shown{display:inline-flex}.spot.active{background:rgba(33,150,243,.85);border-color:#fff}' +
                              // The pulse is a halo drawn once; only its opacity animates, which the compositor does off the main thread.
                              // Blue for an active bubble (watering), its active_when colour for a glow (sun on a string, battery charging).
                              '.spot::after{content:"";position:absolute;inset:-1px;border-radius:inherit;pointer-events:none;opacity:0;' +
                              'box-shadow:0 0 0 2px var(--pulse,#2196f3),0 0 14px 3px var(--pulse,#2196f3)}' +
                              '.spot.active::after,.spot.glow::after{animation:spot-pulse 1.6s ease-in-out infinite}' +
                              '.spot.glow{border-color:var(--pulse)}' +
                              '@keyframes spot-pulse{0%,100%{opacity:0}50%{opacity:.85}}' +
                              '@media (prefers-reduced-motion: reduce){.spot.active::after,.spot.glow::after{animation:none;opacity:.6}}' +
                              // Behind an open pop-up (dark and blurred) nothing needs to move.
                              ':host(.covered) .dash-run,:host(.covered) .spot::after{animation-play-state:paused}' +
                              '.spot.off{border-style:dashed}.spot.off ha-icon{opacity:.55}.spot ha-icon{--mdc-icon-size:16px;display:inline-flex}' +
                              '.spot .state{font-weight:500}.spot .state:not(:empty){margin-left:4px}.spot.info{pointer-events:none;cursor:default}' +
                              '.spot.lit{background:rgba(255,193,7,.92);border-color:#fff;color:#1b1b1b;text-shadow:none}' +
                              '.spot .text{display:flex;flex-direction:column;align-items:flex-start;line-height:15px}' +
                              '.spot .until{font-weight:500;font-size:10.5px;line-height:13px}.spot .until[hidden]{display:none}' +
                              '.spot .moist{display:inline-flex;align-items:center;gap:1px;font-weight:500;font-size:10.5px;line-height:13px}' +
                              '.spot .moist ha-icon{--mdc-icon-size:12px}.spot .moist[hidden]{display:none}' +
                              '.spot.round{width:36px;height:36px;padding:0;justify-content:center;border-radius:50%}' +
                              '.spot.round .text{display:none}.spot.round ha-icon{--mdc-icon-size:18px}' +
                              // lamp: grey while idle; while on, the icon in its active_when colour with the halo (Gas: the boiler burns).
                              '.spot.lamp:not(.glow){color:#9e9e9e;border-color:rgba(255,255,255,.3)}.spot.lamp.glow ha-icon{color:var(--pulse)}' +
                              // fill: the bubble filled from the left up to the reading in percent (battery charge); dark green keeps white text readable
                              '.spot.fill{background:linear-gradient(90deg,rgba(46,125,50,.88) var(--fill,0%),rgba(12,14,18,.8) var(--fill,0%))}' +
                              // rows: icon | label | value, values right-aligned so the kW line up
                              '.spot .rows{display:grid;grid-template-columns:auto auto auto;column-gap:5px;row-gap:1px;align-items:center;' +
                              'margin-top:3px;font-weight:500;font-size:10.5px;line-height:13px}' +
                              '.spot .rows ha-icon{--mdc-icon-size:13px;opacity:.85}.spot .rows .v{text-align:right;padding-left:4px}' +
                              // buttons centre their text by default: the row labels line up on the left
                              '.spot .rows{text-align:left}' +
                              '.spot .rows.bare{grid-template-columns:auto}.spot .rows.bare .v{padding-left:0}' +
                              // center: the lines of the bubble centred on each other (battery: 27% over 8,6 van 32 kWh)
                              '.spot.center .text{align-items:center}' +
                              // list: only the rows, in the normal bubble font, each with its own icon (Zon / Naar huis / Uit batterij)
                              '.spot.list>ha-icon,.spot.list .main{display:none}.spot.list{padding:5px 11px 5px 9px}' +
                              '.spot.list .rows{margin-top:0;font-size:12px;line-height:17px;font-weight:600;column-gap:6px}' +
                              '.spot.list .rows ha-icon{--mdc-icon-size:15px;opacity:1}.spot.list .rows .v{padding-left:8px}';
    const overlayKey = JSON.stringify(config.overlay ?? null);
    if (overlayKey !== this.overlayKey) {
      this.overlayKey = overlayKey;
      this.overlayConfig = config.overlay;
      this.buildOverlay(config.overlay).catch(() => {});
    }
    // Reload the player only when the configuration changes; state changes travel as messages.
    const key = JSON.stringify([this.entity, views, this.startView, this.lighting, this.controls, this.sceneEntities,
                                userEntities, this.daynight, this.theme, this.decorations]);
    if (key !== this.configKey) {
      this.configKey = key;
      this.started = false;
    }
    this.lastMessage = undefined;
    this.ensureFrame();
    this.sendPositions();
  }

  connectedCallback() {
    window.addEventListener('message', this.onMessage);
    window.addEventListener('ll-custom', this.onArea);
    window.addEventListener('resize', this.onResize);
    for (const type of ACTIVITY) window.addEventListener(type, this.onActivity, {capture: true, passive: true});
    window.addEventListener('keydown', this.onKey);
    window.addEventListener('pointerup', this.onTap, {capture: true, passive: true});
    this.armIdle();
    this.lastTouch = performance.now();
    clearInterval(this.warmTimer);
    this.warmTimer = setInterval(() => this.warmTick(), 5000);
    this.renderAlerts();
    this.ensureFrame();
    this.dashFit?.observe(this);
    this.stepWeather();
    requestAnimationFrame(() => this.applyPin());
  }

  // A detached iframe reloads its first address when it comes back, so start again from the current area.
  disconnectedCallback() {
    window.removeEventListener('message', this.onMessage);
    window.removeEventListener('ll-custom', this.onArea);
    window.removeEventListener('resize', this.onResize);
    for (const type of ACTIVITY) window.removeEventListener(type, this.onActivity, {capture: true});
    window.removeEventListener('keydown', this.onKey);
    window.removeEventListener('pointerup', this.onTap, {capture: true});
    clearTimeout(this.calmTimer);
    this.calmTimer = null;
    clearInterval(this.weatherTimer);
    this.weatherTimer = null;
    this.calmFlush();
    clearTimeout(this.idleTimer);
    clearInterval(this.warmTimer);
    clearTimeout(this.timingFramesTimer);
    if (this.warming) this.endWarm();
    // A pop-up lives on the page body (above everything); it goes with the card.
    this.closePopup();
    this.popupTestStop();
    this.dropPopupCards();
    this.popupHost?.remove();
    this.popupHost = null;
    this.pinWatch?.disconnect();
    this.dashFit?.disconnect();
    this.pinTarget = null;
    this.started = false;
  }

  set hass(hass) {
    const sameUser = hass.user === this.hass_?.user;
    this.hass_ = hass;
    this.states = hass.states;
    if (this.timing && hass.states[this.entityFor()]?.state === this.timing.option) this.tmark('select-state');
    if (this.volumeStep) this.installVolumeStep();
    if (this.layoutLog) {
      const area = hass.states[this.entityFor()]?.state;
      if (area !== this.layoutArea) { this.layoutArea = area; clearTimeout(this.layoutTimer); this.layoutTimer = setTimeout(() => this.layoutReport(area), 5000); }
    }
    if (this.pauseHidden && !(Date.now() - (this.gateScan ?? 0) < 5000)) { this.gateScan = Date.now(); this.pauseHiddenSections(); }
    if (this.overlayCard) this.overlayCard.hass = hass;
    for (const card of this.popupCards ?? []) card.hass = hass;
    // HA keeps the state object of an entity that didn't change, so comparing them is enough.
    const seen = this.watch?.map(entity => hass.states[entity]);
    const unchanged = sameUser && seen && this.seen?.length === seen.length && seen.every((state, i) => state === this.seen[i]);
    this.seen = seen;
    if (unchanged) {
      if (this.pin && !this.pinTarget?.isConnected) this.applyPin();
      return;
    }
    this.renderAlerts();
    if (this.openName) this.renderPopupText();
    this.ensureFrame();
    this.sendPositions();
    this.sendSelection();
    this.renderSpots();
    // A new area starts its page from the top.
    const area = this.states?.[this.entityFor()]?.state;
    if (this.pin && this.lastArea !== undefined && area !== this.lastArea) window.scrollTo(0, 0);
    if (area !== this.lastArea) this.armIdle();
    this.lastArea = area;
    if (this.pin && !this.pinTarget?.isConnected) this.applyPin();
  }

  // The panel user can follow its own helper, so a phone never moves the wall panel.
  entityFor() { return this.userEntities?.[this.hass_?.user?.name] ?? this.entity; }

  viewFor(option) {
    if (Object.hasOwn(this.views, option)) return this.views[option];
    return VIEWPOINTS.includes(option) ? option : undefined;
  }

  // Back to the home area after a quiet spell: every touch, key or wheel and every area change starts the count again.
  // Only for the users listed (the wall panel), so a phone left on a page stays there.
  armIdle() {
    clearTimeout(this.idleTimer);
    const idle = this.idleReturn;
    if (!idle || !this.isConnected) return;
    this.idleArmed = performance.now();
    this.idleTimer = setTimeout(() => {
      if (!this.isConnected || (idle.users && !idle.users.includes(this.hass_?.user?.name))) return;
      const area = this.navPending?.option ?? this.states?.[this.entityFor()]?.state;
      if (area === undefined || area === idle.area) return;
      this.idleReturning = true;
      try { this.selectArea(idle.area); } finally { this.idleReturning = false; }
    }, idle.after * 1000);
  }

  // The camera moves first; the page (the helper) switches once the movie plays.
  selectArea(option) {
    const entity = this.entityFor();
    const domain = entity?.split('.')[0];
    if (!this.hass_ || (domain !== 'input_select' && domain !== 'select')) return;
    if (this.warming) this.endWarm();
    this.liveUntil = 0;
    this.timingStart(option);
    // page_after_move waits for the whole move, so HA hears of the change later: the guards below wait longer too.
    const late = this.afterMoveFor() ? 4000 : 0;
    // The tapped button lights up now, not once HA has caught up (slow on the wall panel).
    this.navPending = {option, until: Date.now() + 5000 + late};
    this.markNav(true);
    // If HA never takes the change, the highlight follows the helper again.
    setTimeout(() => this.markNav(), 5100 + late);
    const send = () => Promise.resolve(this.hass_.callService(domain, 'select_option', {entity_id: entity, option})).catch(() => {});
    const view = this.viewFor(option);
    // The camera has nothing to do when it already shows that view and was not sent elsewhere since: an area without a
    // view of its own (Muziek, Verwarming) leaves it where it is. No move reports back then, so the page switches at once.
    const there = view === this.shownView && (this.sentView ?? view) === view;
    if (!view || there || view === this.desired().view || !this.started || !this.frame.contentWindow) {
      // An earlier tap that still waits for its camera move must not switch the page after this one.
      clearTimeout(this.pendingTimer);
      this.pendingSend = null;
      this.pendingAfterMove = null;
      return send();
    }
    const pending = {view, option, until: Date.now() + 5000 + late};
    this.pendingView = pending;
    this.pendingSend = send;
    this.pendingAfterMove = late ? view : null;
    clearTimeout(this.pendingTimer);
    // If the player never reports a start (reduced motion, slow decoder) or an arrival, switch anyway.
    this.pendingTimer = setTimeout(() => this.releasePending(), late ? 5000 : 1500);
    // If HA never takes the change, the camera goes back to where the helper says.
    setTimeout(() => { if (this.pendingView === pending) { this.pendingView = null; this.sendSelection(); this.renderSpots(); } }, 5100 + late);
    this.sendSelection();
    // The controls of the old area go the moment another one is tapped, not when HA catches up.
    this.renderSpots();
  }

  // page_after_move: the page below switches once the camera has arrived (with its bubbles), not when the movie starts.
  // On a slow screen the new page (charts) can hold everything up for seconds; this way the house comes first.
  afterMoveFor() {
    const after = this.pageAfterMove;
    return Boolean(after) && (!after.users || after.users.includes(this.hass_?.user?.name));
  }

  releasePending() {
    clearTimeout(this.pendingTimer);
    const send = this.pendingSend;
    this.pendingSend = null;
    this.pendingAfterMove = null;
    if (send) this.tmark('select-sent');
    send?.();
  }

  // timing_log (temporary diagnosis): after an area switch, one warning line in the HA log (logger huis_camera.timing)
  // with when each step happened on this device, in ms after the tap, and how long the main thread was blocked.
  timingStart(option) {
    if (!this.timingLog) return;
    this.watchLongTasks();
    this.installAttribution();
    clearTimeout(this.timing?.timer);
    // What happened since the previous switch: how long, the touches since, and when the idle count last started.
    const now = performance.now();
    const last = this.timingLast ?? 0;
    const ago = t => Math.round((t - last) / 100) / 10 + ' s';
    const before = 'previous switch ' + ago(now) + ' ago; touches since: ' +
      ((this.touches ?? []).filter(([, t]) => t >= last && t < now - 50).map(([type, t]) => type + ' @' + ago(t)).join(' ') || 'none') +
      '; idle count started @' + (this.idleArmed !== undefined && this.idleArmed >= last ? ago(this.idleArmed) : '-');
    this.timingLast = now;
    const timing = this.timing = {t0: now, option: option + (this.idleReturning ? ' (idle return)' : ''), marks: [['tap', 0]], spent: {}, heap: this.heapMB(), before, updates: [...(this.calmCount ?? [0, 0])]};
    timing.timer = setTimeout(() => this.timingReport(timing), 15000);
    clearTimeout(this.timingFramesTimer);
    this.timingFramesTimer = setTimeout(() => this.timingFrames(timing), 7000);
  }

  // timing_log: 4 s of frames on the page as it stands then. A dot of 2 px moves on every frame, so the browser draws as
  // often as this device can.
  timingFrames(timing) {
    if (this.timing !== timing || !this.isConnected || this.popupRun) return;
    const dot = document.createElement('i');
    dot.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;z-index:2000;background:#888;will-change:transform;pointer-events:none';
    document.body.append(dot);
    const frames = [];
    let flip = false;
    const end = performance.now() + 4000;
    const frame = () => {
      const now = performance.now();
      frames.push(now);
      if (now >= end || this.timing !== timing) {
        dot.remove();
        if (frames.length < 3) return;
        const gaps = frames.slice(1).map((t, i) => t - frames[i]).sort((a, b) => a - b);
        const at = q => Math.round(gaps[Math.min(gaps.length - 1, Math.floor(gaps.length * q))]);
        timing.frames = ((frames.length - 1) / (frames[frames.length - 1] - frames[0]) * 1000).toFixed(1) + ' fps (gap ' + at(0.5) + '/' + at(0.95) + ' ms)';
        return;
      }
      dot.style.transform = (flip = !flip) ? 'translateX(1px)' : 'none';
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  // The main thread's long tasks (over 50 ms), for timing_log and popup_test.
  watchLongTasks() {
    if (this.longTasks) return;
    this.longTasks = [];
    try {
      new PerformanceObserver(list => {
        for (const e of list.getEntries()) this.longTasks.push([e.startTime, e.duration]);
        if (this.longTasks.length > 400) this.longTasks.splice(0, this.longTasks.length - 400);
      }).observe({type: 'longtask'});
    } catch { /* no long task timing in this browser */ }
  }

  // layout_log (temporary diagnosis): 5 s after an area switch, one warning line in the HA log (logger
  // huis_camera.timing) with the window size and where every shown section and its cards sit on this device (page px).
  layoutReport(area) {
    if (!this.isConnected || !this.hass_) return;
    const sections = [];
    const walk = root => {
      for (const el of root.querySelectorAll('*')) {
        if (el.localName === 'hui-section' && !el.hidden) sections.push(el);
        else if (el.shadowRoot) walk(el.shadowRoot);
      }
    };
    walk(document);
    const y = r => Math.round(r.top + scrollY);
    const cards = section => {
      const out = [];
      const find = root => { for (const el of root.querySelectorAll('*')) { if (el.localName === 'hui-card') out.push(el); else if (el.shadowRoot) find(el.shadowRoot); } };
      find(section.shadowRoot ?? section);
      if (!out.length) find(section);
      return out.map(c => c.getBoundingClientRect()).filter(r => r.height).map(r => Math.round(r.left) + ',' + y(r) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
    };
    const message = 'huis-camera layout ' + area + ': window ' + innerWidth + 'x' + innerHeight + ', scroll ' + Math.round(scrollY) + ', page ' +
      document.scrollingElement.scrollHeight + ' | ' + sections.map(s => { const r = s.getBoundingClientRect(); return 'section ' + Math.round(r.left) + ',' + y(r) + ' ' +
      Math.round(r.width) + 'x' + Math.round(r.height) + ' [' + cards(s).join('; ') + ']'; }).join(' | ');
    Promise.resolve(this.hass_.callService('system_log', 'write', {message: message.slice(0, 6000), level: 'warning', logger: 'huis_camera.timing'})).catch(() => {});
  }

  // volume_step: {entity, script}. Every volume up/down for that media player, from any card on the page (the Mushroom
  // volume buttons too), runs the script instead with {richting: 'omhoog' | 'omlaag'}. The Onkyo's own step is half a
  // dB; the script does a whole one. Done in HA's callService, which every new hass object copies from the previous.
  installVolumeStep() {
    const root = document.querySelector('home-assistant');
    const hass = root?.hass;
    if (!hass?.callService || hass.callService.huisVolumeStep || typeof root._updateHass !== 'function') return;
    const original = hass.callService;
    const card = this;
    const patched = function (domain, service, data, target, ...rest) {
      const conf = card.volumeStep;
      const ids = [].concat(data?.entity_id ?? target?.entity_id ?? []);
      if (conf && domain === 'media_player' && (service === 'volume_up' || service === 'volume_down') && ids.length === 1 && ids[0] === conf.entity) {
        const [scriptDomain, scriptName] = conf.script.split('.');
        return original.call(this, scriptDomain, scriptName, {richting: service === 'volume_up' ? 'omhoog' : 'omlaag'});
      }
      return original.call(this, domain, service, data, target, ...rest);
    };
    patched.huisVolumeStep = true;
    root._updateHass({callService: patched});
  }

  heapMB() {
    const m = performance.memory;
    return m ? Math.round(m.usedJSHeapSize / 1048576) + '/' + Math.round(m.totalJSHeapSize / 1048576) + '/' + Math.round(m.jsHeapSizeLimit / 1048576) : '?';
  }

  // timing_log: where the blocked time goes. Every Lit element's render step (HA, Mushroom and apexcharts-card each
  // bring their own Lit) and the chart steps are timed by name while a switch is measured; outside that, one check.
  installAttribution() {
    if (this.attributed) return;
    this.attributed = true;
    const card = this;
    const timeIt = (proto, name, label) => {
      const d = proto && Object.getOwnPropertyDescriptor(proto, name);
      if (!d || typeof d.value !== 'function' || d.value.huisTimed) return;
      const orig = d.value;
      const timed = function (...args) {
        const timing = card.timing;
        if (!timing || card.timingBusy) return orig.apply(this, args);
        card.timingBusy = true;
        const t = performance.now();
        try { return orig.apply(this, args); } finally {
          card.timingBusy = false;
          const key = typeof label === 'function' ? label(this) : label;
          timing.spent[key] = (timing.spent[key] ?? 0) + performance.now() - t;
        }
      };
      timed.huisTimed = true;
      Object.defineProperty(proto, name, {...d, value: timed});
    };
    const bases = new Set();
    for (const tag of ['hui-card', 'mushroom-template-card', 'apexcharts-card']) {
      for (let p = customElements.get(tag)?.prototype; p && p !== HTMLElement.prototype; p = Object.getPrototypeOf(p)) {
        if (Object.hasOwn(p, 'performUpdate')) { bases.add(p); break; }
      }
    }
    for (const p of bases) timeIt(p, 'performUpdate', el => el.localName);
    const apex = window.ApexCharts?.prototype;
    // Per chart: the first word of the card's title (Stroomprijs, Zonnepanelen, ...).
    const chartName = chart => String(chart.el?.getRootNode?.().host?._config?.header?.title ?? '?').split(' ')[0];
    for (const name of ['render', 'updateOptions', 'updateSeries', 'update', 'appendData', 'destroy', '_windowResizeHandler', '_parentResizeCallback']) {
      timeIt(apex, name, chart => 'ApexCharts.' + name + ' ' + chartName(chart));
    }
    const apexCard = customElements.get('apexcharts-card')?.prototype;
    for (const name of ['_updateData', '_firstDataLoad', '_initialLoad', 'updated']) timeIt(apexCard, name, 'apexcharts-card.' + name);
    const chart = customElements.get('ha-chart-base')?.prototype;
    for (const name of ['_setupChart', '_applyChartUpdate', '_applyDeferredWork', '_setChartOptions', '_resizeChartIfNeeded', 'updated']) timeIt(chart, name, 'ha-chart-base.' + name);
  }

  tmark(name) {
    const timing = this.timing;
    if (timing && !timing.marks.some(m => m[0] === name)) timing.marks.push([name, Math.round(performance.now() - timing.t0)]);
  }

  timingReport(timing) {
    if (this.timing !== timing) return;
    this.timing = null;
    const tasks = (this.longTasks ?? []).filter(([start]) => start >= timing.t0 && start < timing.t0 + 15000);
    const blocked = Math.round(tasks.reduce((sum, [, duration]) => sum + duration, 0));
    const spent = Object.entries(timing.spent).sort((a, b) => b[1] - a[1]);
    const js = Math.round(spent.reduce((sum, [, ms]) => sum + ms, 0));
    let message = 'huis-camera timing ' + timing.option + ': ' + timing.marks.map(([name, t]) => name + ' ' + t).join(', ') +
      ' | blocked ' + blocked + ' ms in ' + tasks.length + ' long tasks: ' + tasks.map(([start, duration]) => Math.round(start - timing.t0) + '+' + Math.round(duration)).join(' ') +
      ' | timed ' + js + ' ms: ' + spent.filter(([, ms]) => ms >= 20).slice(0, 14).map(([name, ms]) => name + ' ' + Math.round(ms)).join(', ') +
      (this.calmUpdates ? ' | state updates: ' + ((this.calmCount?.[0] ?? 0) - timing.updates[0]) + ' passed, ' + ((this.calmCount?.[1] ?? 0) - timing.updates[1]) + ' held' : '') +
      ' | frames 7-11 s after the tap: ' + (timing.frames ?? '?') +
      ' | heap MB used/total/limit ' + timing.heap + ' --> ' + this.heapMB() + ' | before: ' + timing.before;
    // Once per page load: what this browser is.
    if (!this.envLogged) {
      this.envLogged = true;
      const res = performance.getEntriesByType('resource');
      message += ' | env: ' + navigator.userAgent + '; build ' + (res.some(e => e.name.includes('/frontend_es5/')) ? 'es5' : 'latest') +
        '; dpr ' + devicePixelRatio + '; screen ' + screen.width + 'x' + screen.height + '; cores ' + navigator.hardwareConcurrency +
        '; deviceMemory ' + (navigator.deviceMemory ?? '?') + '; page age ' + Math.round(performance.now() / 1000) + ' s';
    }
    Promise.resolve(this.hass_?.callService('system_log', 'write', {message: message.slice(0, 4000), level: 'warning', logger: 'huis_camera.timing'})).catch(() => {});
  }

  // pause_hidden: HA hands every state update to every section and card on the page, also to the hidden ones (the other
  // areas: 30 sections and over 200 cards on Huis). On the wall panel that costs a quarter second per update. Each other
  // section, and each of its cards, keeps the newest state while the section is hidden and gets it the moment the
  // section shows again. If HA ever changes these elements, nothing is paused and the page simply works as before.
  pauseHiddenSections() {
    guardChartResize();
    let own = this;
    while (own && own.tagName !== 'HUI-SECTION') own = own.parentElement ?? own.getRootNode?.().host;
    const root = own?.getRootNode?.();
    if (!root?.querySelectorAll) return;
    this.calmView(own);
    for (const section of root.querySelectorAll('hui-section')) {
      if (section === own) continue;
      let gate = section.huisGate;
      if (!gate) {
        gate = section.huisGate = {cards: new Set()};
        // The newest state that waited goes in (shown again, or drawn in the background): the section first, it hands
        // the state on to its layout and its cards; then the cards that waited themselves.
        gate.flush = () => {
          if (section.huisPending !== undefined) {
            const hass = section.huisPending;
            section.huisPending = undefined;
            gate.set.call(section, hass);
          }
          for (const card of gate.cards) {
            if (card.huisPending === undefined) continue;
            const hass = card.huisPending;
            card.huisPending = undefined;
            accessor(card, 'hass').set.call(card, hass);
          }
        };
        gate.waiting = () => section.huisPending !== undefined || [...gate.cards].some(card => card.huisPending !== undefined);
        // Shown again: the newest state goes in before the next frame is painted. Shown or hidden, the charts are
        // drawn as of now (warm_hidden counts from here).
        new MutationObserver(() => {
          gate.warmedAt = Date.now();
          if (section.hidden) return;
          const warming = section.huisCard?.warming;
          if (warming?.section === section) section.huisCard.endWarm();
          gate.flush();
        }).observe(section, {attributes: true, attributeFilter: ['hidden']});
        // The section itself waits as well: its own redraw and that of its layout, 30 times per update, were the
        // largest part of what was left. Only where the section comes back without the states (pushedVisibility).
        const desc = accessor(section, 'hass');
        if (desc?.set && pushedVisibility(section.config?.visibility)) {
          gate.set = desc.set;
          Object.defineProperty(section, 'hass', {
            configurable: true,
            enumerable: true,
            get() { return desc.get.call(this); },
            set(hass) {
              if (this.hidden && !this.huisWarm) { this.huisPending = hass; return; }
              this.huisPending = undefined;
              desc.set.call(this, hass);
            },
          });
        }
      }
      section.huisCard = this;
      for (const card of gate.cards) if (!card.isConnected) gate.cards.delete(card);
      // The section hands the state to its cards (hui-card) itself: those wait too (a section that doesn't, and the
      // moment a section is drawn in the background).
      for (const card of topCards(section)) {
        if (gate.cards.has(card)) continue;
        const desc = accessor(card, 'hass');
        if (!desc?.set) continue;
        gate.cards.add(card);
        Object.defineProperty(card, 'hass', {
          configurable: true,
          enumerable: true,
          get() { return desc.get.call(this); },
          set(hass) {
            if (section.hidden && !section.huisWarm) { this.huisPending = hass; return; }
            this.huisPending = undefined;
            desc.set.call(this, hass);
          },
        });
      }
    }
  }

  // calm_updates: {every: 1, live: 5, users: [...]} (needs pause_hidden). Every state update in the house redraws the
  // page that shows, a few times per second; on the wall panel each one takes a tenth of a second or more, so the
  // screen is busy half the time with numbers nobody reads that fast. While the screen is left alone the view (and all
  // in it, this card too) gets the newest states once per `every` seconds. A tap on a control makes it live for `live`
  // seconds; an area change goes through at once. Only for the users listed; leave `users` out for everyone.
  calmView(own) {
    if (!this.calmUpdates) return;
    let view = own;
    while (view && view.tagName !== 'HUI-VIEW') view = view.parentElement ?? view.getRootNode?.().host;
    if (!view) return;
    this.calmEl = view;
    if (view.huisCalm) { view.huisCalm.card = this; return; }
    const desc = accessor(view, 'hass');
    if (!desc?.set) return;
    const gate = view.huisCalm = {card: this, set: desc.set};
    Object.defineProperty(view, 'hass', {
      configurable: true,
      enumerable: true,
      get() { return desc.get.call(this); },
      set(hass) {
        const card = gate.card;
        const count = card.calmCount ?? (card.calmCount = [0, 0]);
        if (card.calmHolds(this, hass)) {
          count[1]++;
          gate.pending = hass;
          if (!card.calmTimer) card.calmTimer = setTimeout(() => { card.calmTimer = null; card.calmFlush(); }, card.calmUpdates.every);
          return;
        }
        count[0]++;
        gate.pending = undefined;
        desc.set.call(this, hass);
      },
    });
  }

  calmHolds(view, hass) {
    const calm = this.calmUpdates;
    if (!calm || !this.isConnected || view.lovelace?.editMode) return false;
    if (calm.users && !calm.users.includes(hass?.user?.name)) return false;
    // Another area (a tap here, the idle return, another screen): that one goes through at once.
    const area = hass.states?.[this.entityFor()];
    if (area !== this.calmArea) { this.calmArea = area; return false; }
    return performance.now() >= (this.liveUntil ?? 0);
  }

  calmFlush() {
    const view = this.calmEl;
    const gate = view?.huisCalm;
    if (!gate || gate.pending === undefined) return;
    const hass = gate.pending;
    gate.pending = undefined;
    gate.set.call(view, hass);
  }

  // warm_hidden: while nobody touches the screen (after `after` seconds), the hidden sections with charts are drawn in
  // the background, one at a time: laid out at full width but invisible, behind the page, with the newest state. Their
  // charts then keep that drawing (pause_hidden), so showing the area later costs only what changed since. Sections
  // whose state changed are drawn again after `every` seconds. Any touch, area change or pop-up stops it at once.
  // The pop-ups with cards are built in the background too.
  warmTick() {
    const warm = this.warmHidden;
    if (!warm || !this.pauseHidden || this.warming || !this.isConnected) return;
    if (performance.now() - (this.lastTouch ?? 0) < warm.after * 1000) return;
    if (this.navPending || this.pendingView || this.openName || document.visibilityState === 'hidden') return;
    let own = this;
    while (own && own.tagName !== 'HUI-SECTION') own = own.parentElement ?? own.getRootNode?.().host;
    const root = own?.getRootNode?.();
    if (!root?.querySelectorAll) return;
    const now = Date.now();
    let due, stale;
    for (const section of root.querySelectorAll('hui-section')) {
      const gate = section.huisGate;
      if (section === own || !section.hidden || !gate || !this.hasCharts(section)) continue;
      if (!gate.warmedAt) { due = section; break; }
      if (!stale && now - gate.warmedAt >= warm.every * 1000 && gate.waiting()) stale = section;
    }
    const section = due ?? stale;
    if (section) this.warmSection(section, own);
    else this.prebuildPopups();
  }

  // Charts: ApexCharts, HA's history and statistics graphs, the rain graph. Remembered once found.
  hasCharts(section) {
    const gate = section.huisGate;
    if (gate.charts) return true;
    if (Date.now() - (gate.chartsChecked ?? 0) < 60000) return false;
    gate.chartsChecked = Date.now();
    const tags = new Set(['APEXCHARTS-CARD', 'HUI-HISTORY-GRAPH-CARD', 'HUI-STATISTICS-GRAPH-CARD', 'HA-CHART-BASE', 'HOUSE-RAIN-CARD']);
    const walk = node => {
      for (const el of node.children ?? []) {
        if (tags.has(el.tagName) || walk(el) || (el.shadowRoot && walk(el.shadowRoot))) return true;
      }
      return false;
    };
    gate.charts = walk(section) || Boolean(section.shadowRoot && walk(section.shadowRoot));
    return gate.charts;
  }

  warmSection(section, own) {
    const width = (own.parentElement ?? own).getBoundingClientRect().width;
    if (!(width > 0)) return;
    // HA hides the section and its container (display: none, not !important); undo that for a moment, only on those.
    const chain = [section];
    for (let el = section.parentElement; el && getComputedStyle(el).display === 'none'; el = el.parentElement) chain.push(el);
    const saved = chain.map(el => [el, el.style.cssText]);
    const top = chain[chain.length - 1];
    for (const el of chain) el.style.setProperty('display', 'block', 'important');
    top.style.cssText += ';position:fixed!important;left:0!important;top:0!important;width:' + width + 'px!important;' +
      'visibility:hidden!important;pointer-events:none!important;z-index:-1!important;contain:layout paint';
    section.huisWarm = true;
    this.warming = {section, saved, timer: setTimeout(() => this.endWarm(), 8000)};
    section.huisGate.flush();
  }

  endWarm() {
    const warming = this.warming;
    if (!warming) return;
    this.warming = null;
    clearTimeout(warming.timer);
    for (const [el, css] of warming.saved) el.style.cssText = css;
    warming.section.huisWarm = false;
    warming.section.huisGate.warmedAt = Date.now();
  }

  // The player is same-origin: its movie start/end and the still that follows are seen from here (timing_log only).
  watchFrame() {
    const doc = this.frame.contentDocument;
    if (!this.timingLog || !doc?.body) return;
    doc.addEventListener('play', () => this.tmark('video-play'), true);
    doc.addEventListener('ended', () => this.tmark('video-end'), true);
    new MutationObserver(list => {
      if (this.timing && list.some(m => [...m.addedNodes].some(n => n.nodeType === 1 && n.tagName !== 'VIDEO'))) this.tmark('still');
    }).observe(doc.body, {childList: true, subtree: true});
  }

  async buildOverlay(config) {
    this.overlayCard = null;
    this.overlayBox.replaceChildren();
    if (!config) return;
    const key = this.overlayKey;
    let helpers;
    try { helpers = await window.loadCardHelpers?.(); } catch { return; }
    if (!helpers || key !== this.overlayKey) return;
    this.overlayBox.replaceChildren();
    const card = helpers.createCardElement(config);
    if (this.hass_) card.hass = this.hass_;
    this.overlayCard = card;
    this.overlayBox.append(card);
  }

  buildSpots(hotspots) {
    const key = JSON.stringify(hotspots);
    if (key === this.spotsKey) return;
    this.spotsKey = key;
    this.spots = hotspots.map(config => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'spot';
      button.dataset.entity = config.entity;
      button.style.left = config.x + '%';
      button.style.top = config.y + '%';
      const icon = document.createElement('ha-icon');
      icon.setAttribute('icon', config.icon || 'mdi:gesture-tap');
      if (config.round) button.classList.add('round');
      if (config.lamp) button.classList.add('lamp');
      if (config.fill) button.classList.add('fill');
      if (config.center) button.classList.add('center');
      if (config.list) button.classList.add('list');
      // Info bubbles only show a reading; taps go through to the picture (and its tap areas).
      if (config.action === 'info' && !config.tap_action) button.classList.add('info');
      button.setAttribute('aria-label', config.label || config.entity);
      const text = document.createElement('span');
      text.className = 'text';
      const line = document.createElement('span');
      line.className = 'main';
      const label = document.createElement('span');
      label.textContent = config.round ? '' : (config.label || config.entity);
      const state = document.createElement('span');
      state.className = 'state';
      const until = document.createElement('span');
      until.className = 'until';
      until.hidden = true;
      // Soil moisture of the zone, from its soil sensor.
      const moist = document.createElement('span');
      moist.className = 'moist';
      moist.hidden = true;
      const drop = document.createElement('ha-icon');
      drop.setAttribute('icon', 'mdi:water-percent');
      const percent = document.createElement('span');
      moist.append(drop, percent);
      line.append(label, state);
      // Name, then the soil moisture, then the end time while watering: one line each.
      text.append(line, moist, until);
      // rows: a small table under the reading, one line per entity: icon, label, value (Victron flows on the roof).
      const rows = (config.rows ?? []).map(row => {
        const rowIcon = document.createElement('ha-icon');
        const rowLabel = document.createElement('span');
        const rowValue = document.createElement('span');
        rowValue.className = 'v';
        return {row, icon: rowIcon, label: rowLabel, value: rowValue};
      });
      if (rows.length) {
        const table = document.createElement('span');
        table.className = 'rows';
        // Rows with icon '' and no label are bare: only the value, one column (Jacuzzi usage on Energie).
        const bare = rows.every(({row}) => row.icon === '' && !row.label && !row.negative_label && !row.negative_icon);
        if (bare) table.classList.add('bare');
        rows.forEach(r => bare ? table.append(r.value) : table.append(r.icon, r.label, r.value));
        text.append(table);
      }
      button.append(icon, text);
      button.addEventListener('click', event => {
        event.stopPropagation();
        this.tapSpot(config);
      });
      return {config, button, label, state, until, moist, percent, rows};
    });
    this.spotBox.replaceChildren(...this.spots.map(s => s.button));
    this.renderSpots();
  }

  buildRegions(regions) {
    const key = JSON.stringify(regions);
    if (key === this.regionsKey) return;
    this.regionsKey = key;
    this.regions = regions.map(config => {
      const area = document.createElement('div');
      area.className = 'region';
      area.dataset.area = config.area;
      const [x, y, w, h] = config.rect;
      Object.assign(area.style, {left: x + '%', top: y + '%', width: w + '%', height: h + '%'});
      area.addEventListener('click', event => {
        event.stopPropagation();
        this.selectArea(config.area);
      });
      return {config, area};
    });
    this.regionBox.replaceChildren(...this.regions.map(r => r.area));
    this.renderSpots();
  }

  // Lines drawn over one viewpoint, with dashes that move the way the power flows.
  buildFlows(flows) {
    const key = JSON.stringify(flows);
    if (key === this.flowsKey) return;
    this.flowsKey = key;
    const defs = document.createElementNS(SVG, 'defs');
    const at = ([x, y]) => [x * 7.52, y * 6.4];
    const pts = list => list.map(p => at(p).map(n => n.toFixed(1)).join(',')).join(' ');
    this.flows = flows.map((config, index) => {
      const group = document.createElementNS(SVG, 'g');
      group.classList.add('flow');
      group.dataset.view = config.view;
      group.dataset.entity = config.entity;
      const points = pts(config.path);
      // under: the line runs below these shapes (a roof edge); fade: the first part dissolves into the dark.
      const under = config.under === undefined ? [] : Array.isArray(config.under[0][0]) ? config.under : [config.under];
      if (under.length || config.fade) {
        const id = 'flow-mask-' + index;
        const mask = document.createElementNS(SVG, 'mask');
        mask.id = id;
        for (const [k, v] of Object.entries({maskUnits: 'userSpaceOnUse', x: -100, y: -100, width: 952, height: 840})) mask.setAttribute(k, v);
        const area = document.createElementNS(SVG, 'rect');
        for (const [k, v] of Object.entries({x: -100, y: -100, width: 952, height: 840})) area.setAttribute(k, v);
        area.setAttribute('fill', '#fff');
        if (config.fade) {
          const [x1, y1] = at(config.path[0]), [bx, by] = at(config.path[1]);
          const gradient = document.createElementNS(SVG, 'linearGradient');
          gradient.id = id + '-fade';
          for (const [k, v] of Object.entries({gradientUnits: 'userSpaceOnUse', x1, y1, x2: x1 + (bx - x1) * config.fade, y2: y1 + (by - y1) * config.fade})) {
            gradient.setAttribute(k, v);
          }
          gradient.innerHTML = '<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/>';
          defs.append(gradient);
          area.setAttribute('fill', 'url(#' + gradient.id + ')');
        }
        mask.append(area);
        for (const poly of under) {
          const shape = document.createElementNS(SVG, 'polygon');
          shape.setAttribute('points', pts(poly));
          shape.setAttribute('fill', '#000');
          mask.append(shape);
        }
        defs.append(mask);
        group.setAttribute('mask', 'url(#' + id + ')');
      }
      const [halo, cable, wide, mid, line] = ['halo', 'cable', 'glow wide', 'glow mid', 'line'].map(name => {
        const el = document.createElementNS(SVG, 'polyline');
        el.setAttribute('class', name);
        el.setAttribute('points', points);
        return el;
      });
      // The first and last stretch of the core are solid. At a faded start the solid piece also covers the fade.
      const px = config.path.map(at);
      const capLength = config.cap ?? 16;
      const fadeLength = config.fade ? Math.hypot(px[1][0] - px[0][0], px[1][1] - px[0][1]) * config.fade : 0;
      // A line that starts outside the picture gets its solid piece from the picture edge on.
      const caps = [[px, capLength + fadeLength], [[...px].reverse(), capLength]].filter(([, length]) => length > 0).map(([list, length]) => {
        length += outsideLength(list);
        const el = document.createElementNS(SVG, 'polyline');
        el.setAttribute('class', 'line cap');
        el.setAttribute('points', leadingPart(list, length).map(p => p.map(n => n.toFixed(1)).join(',')).join(' '));
        return el;
      });
      group.append(halo, cable, wide, mid, line, ...caps);
      // The running dashes: one strip per straight piece between the solid ends, in phase with the SVG pattern
      // (so a line with a bend runs on without a jump). Under a roof (under) the strips are cut away as well.
      const dash = document.createElement('div');
      dash.className = 'dash-flow';
      if (under.length) {
        const ring = '-100px -100px,852px -100px,852px 740px,-100px 740px,-100px -100px';
        dash.style.clipPath = 'polygon(evenodd,' + ring + under.map(poly => {
          const corners = poly.map(at).map(([x, y]) => x.toFixed(1) + 'px ' + y.toFixed(1) + 'px');
          return ',' + corners.join(',') + ',' + corners[0] + ',-100px -100px';
        }).join('') + ')';
      }
      const lengths = px.slice(1).map(([bx, by], i) => Math.hypot(bx - px[i][0], by - px[i][1]));
      const total = lengths.reduce((a, b) => a + b, 0);
      const startCap = capLength + fadeLength > 0 ? capLength + fadeLength + outsideLength(px) : 0;
      const endCap = capLength > 0 ? capLength + outsideLength([...px].reverse()) : 0;
      const runs = [];
      let walked = 0;
      lengths.forEach((length, i) => {
        const from = Math.max(walked, startCap), to = Math.min(walked + length, total - endCap);
        if (to - from > 0.5) {
          const [ax, ay] = px[i], [bx, by] = px[i + 1], k = (from - walked) / length;
          const seg = document.createElement('div');
          seg.className = 'dash-seg';
          Object.assign(seg.style, {left: (ax + (bx - ax) * k).toFixed(2) + 'px', top: (ay + (by - ay) * k - 1.75).toFixed(2) + 'px',
                                    width: (to - from).toFixed(2) + 'px', transform: 'rotate(' + Math.atan2(by - ay, bx - ax).toFixed(5) + 'rad)'});
          // The strip starts a period early (room to slide) and at the pattern's phase for this distance along the line.
          const run = document.createElement('div');
          run.className = 'dash-run';
          const phase = from % 31;
          Object.assign(run.style, {left: (-phase - 31).toFixed(2) + 'px', width: (to - from + phase + 32).toFixed(2) + 'px'});
          seg.append(run);
          dash.append(seg);
          runs.push(run);
        }
        walked += length;
      });
      return {config, group, line, moving: [wide, mid, line, ...caps], dash, runs};
    });
    this.flowBox.replaceChildren(defs, ...this.flows.map(f => f.group));
    this.dashStage.replaceChildren(...this.flows.map(f => f.dash));
    this.fitDashes();
    this.renderSpots();
  }

  // The dash stage is 752x640 like the pictures; stretch it to the card, as the SVG's viewBox does.
  fitDashes() {
    const w = this.clientWidth, h = this.clientHeight;
    if (!w || !h) return;
    const transform = 'scale(' + (w / 752).toFixed(5) + ',' + (h / 640).toFixed(5) + ')';
    if (this.dashStage.style.transform !== transform) this.dashStage.style.transform = transform;
  }

  // A positive value flows from the first point to the last, a negative one back. The more power,
  // the faster the dashes (in steps, so a meter that updates every second doesn't make them jump).
  renderFlows(settled) {
    for (const flow of this.flows ?? []) {
      const {config, group, moving: parts, dash, runs} = flow;
      const shown = settled && config.view === this.shownView;
      group.classList.toggle('shown', shown);
      const value = Number.parseFloat(this.states?.[config.entity]?.state);
      const known = Number.isFinite(value);
      // Inside the dead band (idle) the line stands still; a little hysteresis keeps it from flapping at the edge.
      const band = config.idle ?? 0;
      const moving = known && value !== 0 && Math.abs(value) > (flow.active ? band * 0.6 : band);
      flow.active = moving;
      const idle = known && !moving && config.idle_color !== undefined;
      group.classList.toggle('moving', moving);
      group.classList.toggle('still', !moving);
      group.classList.toggle('idle', idle);
      dash.classList.toggle('shown', shown && moving);
      const share = Math.min(1, Math.abs(value) / (config.full ?? 5));
      const color = moving ? (value > 0 ? config.color ?? '#ff7043' : config.reverse_color ?? '#66bb6a') : idle ? config.idle_color : '';
      const duration = moving ? (2.4 - Math.round(share * 8) * .2).toFixed(1) + 's' : '';
      const direction = moving && value < 0 ? 'reverse' : 'normal';
      // Styles are only written when they change: every write makes the browser work out the styles again.
      const look = color + '|' + duration + '|' + direction;
      if (look === flow.look) continue;
      flow.look = look;
      for (const part of parts) part.style.stroke = color;
      for (const run of runs) Object.assign(run.style, {backgroundColor: color, animationDuration: duration || '1s', animationDirection: direction});
    }
  }

  // The weather picture: only on its viewpoints, and only once the camera stands still.
  renderWeather(settled) {
    const w = this.weather;
    const button = this.weatherButton;
    const entity = w ? this.states?.[w.entity] : undefined;
    const condition = entity?.state;
    const known = condition && condition !== 'unknown' && condition !== 'unavailable';
    const onView = !w?.views || w.views.includes(this.shownView);
    button.classList.toggle('shown', Boolean(w && known && settled && this.shownView && onView));
    if (!w || !known) return;
    const night = this.states?.['sun.sun']?.state === 'below_horizon';
    if (w.sun) this.renderSunTimes();
    const key = condition + '|' + night;
    if (key === this.weatherKey) return;
    this.weatherKey = key;
    const file = w.icons ? meteocon(condition, night) : undefined;
    if (file) {
      // An icon file from the folder; if it can't be loaded, HA's own icon takes its place.
      const img = document.createElement('img');
      img.alt = '';
      img.draggable = false;
      const fallback = () => { if (img.parentNode === button) button.replaceChildren(weatherIcon(condition, night), ...this.sunPart()); };
      img.addEventListener('error', fallback, {once: true});
      const url = w.icons.replace(/\/+$/, '') + '/' + file + '.svg?v=' + WEATHER_ICONS_VERSION;
      this.weatherSvg = null;
      this.weatherMoving = null;
      if (w.animate && w.fps) {
        // The still picture shows until the moving one is in; if that fails, the still one stays.
        stillIcon(url).then(still => { if (this.weatherKey === key && img.isConnected) img.src = still; }, fallback);
        steppedIcon(url).then(svg => {
          if (this.weatherKey !== key) return;
          button.replaceChildren(svg, ...this.sunPart());
          svg.pauseAnimations();
          this.weatherSvg = svg;
          this.stepWeather();
        }).catch(() => {});
      } else if (w.animate) {
        this.weatherMoving = {img, url};
        this.moveWeather();
      } else stillIcon(url).then(still => { if (this.weatherKey === key) img.src = still; }, fallback);
      button.replaceChildren(img, ...this.sunPart());
    } else {
      this.weatherSvg = null;
      this.weatherMoving = null;
      button.replaceChildren(weatherIcon(condition, night), ...this.sunPart());
    }
    button.setAttribute('aria-label', 'Weer: ' + (WEATHER_NAMES[condition] ?? condition));
    button.title = WEATHER_NAMES[condition] ?? condition;
  }

  // weather.animate without fps: the moving file. Behind an open pop-up the still one takes its place, so the pop-up's
  // own pictures get all the frames.
  moveWeather() {
    const moving = this.weatherMoving;
    if (!moving) return;
    const want = this.openName || this.testStill ? 'still' : 'moving';
    if (moving.shows === want) return;
    moving.shows = want;
    if (want === 'moving') moving.img.src = moving.url;
    else stillIcon(moving.url).then(still => { if (this.weatherMoving === moving && moving.shows === 'still') moving.img.src = still; }, () => {});
  }

  // An open pop-up covers the house: its dashes, pulses and weather picture wait until it closes.
  coverHouse() {
    this.classList.toggle('covered', Boolean(this.openName) || this.testCalm === true);
    this.moveWeather();
  }

  // weather.fps: moves the icon's clock on, only while the icon is on screen.
  stepWeather() {
    clearInterval(this.weatherTimer);
    this.weatherTimer = null;
    const svg = this.weatherSvg, fps = this.weather?.fps;
    if (!svg || !fps || !this.isConnected) return;
    this.weatherTimer = setInterval(() => {
      if (this.weatherSvg !== svg || !svg.isConnected) { this.stepWeather(); return; }
      if (document.visibilityState === 'hidden' || this.openName || !this.weatherButton.classList.contains('shown')) return;
      svg.setCurrentTime(svg.getCurrentTime() + 1 / fps);
    }, 1000 / fps);
  }

  sunPart() { return this.weather?.sun ? [this.sunTimes] : []; }

  // The next sunrise or sunset (whichever comes first) from sun.sun.
  renderSunTimes() {
    const next = sunEvents(this.states?.['sun.sun']?.attributes, this.hass_?.config?.time_zone)[0];
    const key = next ? next.kind + next.text : '';
    if (key === this.sunKey) return;
    this.sunKey = key;
    if (!next) { this.sunTimes.replaceChildren(); return; }
    const icon = document.createElement('ha-icon'), text = document.createElement('span');
    icon.setAttribute('icon', SUN_EVENTS[next.kind].icon);
    text.textContent = next.text;
    this.sunTimes.replaceChildren(icon, text);
    this.sunTimes.title = SUN_EVENTS[next.kind].name + ' ' + next.text;
  }

  // Pop-ups sit on the page body, over the whole dashboard (and over the pinned house).
  ensurePopupHost() {
    if (this.popupHost?.isConnected) return this.popupHost;
    this.dropPopupCards();
    const host = document.createElement('div');
    host.className = 'house-camera-popup';
    const root = host.attachShadow({mode: 'open'});
    root.innerHTML = '<style>' + POPUP_CSS + '</style><div class="backdrop" hidden><div class="dialog" role="dialog" aria-modal="true"><ha-icon class="big-icon"></ha-icon>' +
      '<header><ha-icon class="head-icon"></ha-icon><span class="title"></span>' +
      '<button type="button" class="close" aria-label="Sluiten"><ha-icon icon="mdi:close"></ha-icon></button></header>' +
      '<div class="sunline" hidden></div>' +
      '<div class="message"><div class="text"></div><div class="since"></div></div>' +
      '<div class="cards"></div><button type="button" class="dismiss"></button></div></div>';
    const $ = s => root.querySelector(s);
    this.popupEl = {backdrop: $('.backdrop'), dialog: $('.dialog'), headIcon: $('.head-icon'), title: $('.title'), close: $('.close'),
                    message: $('.message'), bigIcon: $('.big-icon'), text: $('.text'), since: $('.since'), cards: $('.cards'), dismiss: $('.dismiss'),
                    sunline: $('.sunline')};
    const shut = () => this.dismissPopup();
    this.popupEl.close.addEventListener('click', shut);
    this.popupEl.dismiss.addEventListener('click', shut);
    // A tap next to the dialog closes it; an alarm only closes with its own button.
    this.popupEl.backdrop.addEventListener('click', event => {
      if (event.target === this.popupEl.backdrop && !this.popups?.[this.openName]?.alert) shut();
    });
    // Cards inside a pop-up that load late ask for a rebuild: rebuild just that pop-up's cards.
    this.popupEl.cards.addEventListener('ll-rebuild', event => {
      event.stopPropagation();
      const path = event.composedPath();
      for (const [name, entry] of this.popupBoxes ?? []) {
        if (!path.includes(entry.box)) continue;
        entry.box.remove();
        this.popupBoxes.delete(name);
        if (this.openName === name) this.popupCards = [];
        this.buildPopupCards(name).catch(() => {});
      }
    });
    // Inside HA's own root (where its dialogs live): HA's cards read translations and formatting from
    // context that the app shell provides, so on the bare page body they stay empty.
    (document.querySelector('home-assistant')?.shadowRoot ?? document.body).append(host);
    this.popupHost = host;
    return host;
  }

  openPopup(name) {
    const popup = this.popups?.[name];
    if (!popup || !this.isConnected) return;
    // An alarm stays in front: another pop-up waits until it is gone.
    if (this.openName && this.openName !== name && this.popups[this.openName]?.alert && !popup.alert) return;
    this.ensurePopupHost();
    const el = this.popupEl;
    if (this.openName !== name) {
      this.openName = name;
      el.dialog.classList.toggle('alert', popup.alert === true);
      el.backdrop.classList.toggle('alert', popup.alert === true);
      el.headIcon.setAttribute('icon', popup.icon ?? (popup.alert ? 'mdi:alert' : 'mdi:information-outline'));
      el.headIcon.hidden = popup.alert === true || !popup.icon;
      el.title.textContent = popup.title ?? '';
      el.close.hidden = popup.alert === true;
      el.message.hidden = popup.alert !== true && popup.text === undefined;
      el.sunline.hidden = popup.sun !== true;
      this.popupSunKey = undefined;
      el.bigIcon.setAttribute('icon', popup.icon ?? 'mdi:alert');
      el.dismiss.hidden = !popup.alert;
      el.dismiss.textContent = popup.close_text ?? 'Sluiten';
      el.dialog.setAttribute('aria-label', popup.title ?? name);
      el.dialog.style.width = popup.width && !popup.alert ? 'min(' + popup.width + 'px,100%)' : '';
      el.backdrop.classList.toggle('top', popup.top === true);
      this.showPopupCards(name);
      this.renderPopupText();
      this.coverHouse();
      this.popupTestStart(name);
    }
    el.backdrop.hidden = false;
    this.armPopupClose();
    for (const card of this.popupCards ?? []) { try { card.popupOpened?.(); } catch { /* a card's own problem */ } }
  }

  // A pop-up's cards are built once (when it first opens, or in the background with warm_hidden) and kept: opening it
  // again only shows them, with the newest state. While closed they get no state, and the radar stands still.
  showPopupCards(name) {
    const boxes = this.popupBoxes ?? (this.popupBoxes = new Map());
    for (const [other, entry] of boxes) entry.box.hidden = other !== name;
    const entry = boxes.get(name);
    this.popupCards = entry?.cards ?? [];
    if (entry && this.hass_) for (const card of entry.cards) card.hass = this.hass_;
    if (!entry) this.buildPopupCards(name).catch(() => {});
  }

  prebuildPopups() {
    for (const [name, popup] of Object.entries(this.popups ?? {})) {
      if (!popup.cards?.length || popup.alert || this.popupBoxes?.has(name) || this.popupBuilding?.has(name)) continue;
      this.ensurePopupHost();
      this.buildPopupCards(name).catch(() => {});
      return;
    }
  }

  dropPopupCards() {
    for (const entry of this.popupBoxes?.values() ?? []) entry.box.remove();
    this.popupBoxes = new Map();
    this.popupBuilding = new Set();
    this.popupGen = (this.popupGen ?? 0) + 1;
    if (this.openName) this.popupCards = [];
  }

  async buildPopupCards(name) {
    const popup = this.popups?.[name];
    const configs = popup?.cards ?? [];
    if (!configs.length || this.popupBoxes?.has(name) || this.popupBuilding?.has(name)) return;
    const gen = this.popupGen;
    (this.popupBuilding ?? (this.popupBuilding = new Set())).add(name);
    let helpers;
    try { helpers = await window.loadCardHelpers?.(); } catch { helpers = undefined; }
    if (gen !== this.popupGen) return;
    this.popupBuilding.delete(name);
    if (!helpers || this.popups?.[name] !== popup || !this.popupEl) return;
    const cards = [];
    const make = config => {
      const card = helpers.createCardElement(config);
      if (this.hass_) card.hass = this.hass_;
      cards.push(card);
      return card;
    };
    // A list inside the list is one row of cards side by side (stacked again on a narrow screen).
    const nodes = configs.map(config => {
      if (!Array.isArray(config)) return make(config);
      const row = document.createElement('div');
      row.className = 'row';
      row.append(...config.map(make));
      return row;
    });
    const box = document.createElement('div');
    box.className = 'box';
    box.append(...nodes);
    box.hidden = this.openName !== name;
    (this.popupBoxes ?? (this.popupBoxes = new Map())).set(name, {box, cards});
    this.popupEl.cards.append(box);
    if (this.openName === name) {
      this.popupCards = cards;
      // Built while open (the first time): tell them now.
      requestAnimationFrame(() => { for (const card of cards) { try { if (this.openName === name) card.popupOpened?.(); } catch { /* ignore */ } } });
    }
  }

  // The alarm's text, and since when the first condition holds.
  renderPopupText() {
    const popup = this.popups?.[this.openName];
    if (!popup || !this.popupEl) return;
    this.popupEl.text.textContent = popup.text ?? '';
    if (popup.sun === true) {
      const events = sunEvents(this.states?.['sun.sun']?.attributes, this.hass_?.config?.time_zone);
      const key = events.map(e => e.kind + e.text).join('|');
      if (key !== this.popupSunKey) {
        this.popupSunKey = key;
        this.popupEl.sunline.replaceChildren(...events.map(e => {
          const span = document.createElement('span'), icon = document.createElement('ha-icon');
          icon.setAttribute('icon', SUN_EVENTS[e.kind].icon);
          span.append(icon, SUN_EVENTS[e.kind].name + ' ' + e.text);
          return span;
        }));
      }
    }
    let since = '';
    if (popup.alert) {
      const when = [].concat(popup.open_when ?? []).find(w => this.matches(w));
      const at = when ? new Date(this.states[when.entity].last_changed) : null;
      if (at && !isNaN(at)) since = 'Sinds ' + at.toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit'});
    }
    this.popupEl.since.textContent = since;
    this.popupEl.since.hidden = !since;
  }

  matches(when) { return [].concat(when.state).includes(this.states?.[when.entity]?.state); }

  // Closed by hand: an alarm comes back after its snooze while the condition still holds.
  dismissPopup() {
    const name = this.openName;
    const popup = this.popups?.[name];
    if (popup?.alert) {
      this.alertSnooze[name] = Date.now() + (popup.snooze ?? 60) * 1000;
      clearTimeout(this.snoozeTimer);
      this.snoozeTimer = setTimeout(() => this.renderAlerts(), (popup.snooze ?? 60) * 1000 + 50);
    }
    this.closePopup();
    this.renderAlerts();
  }

  closePopup() {
    clearTimeout(this.popupCloseTimer);
    if (!this.openName) return;
    this.openName = null;
    this.popupCards = [];
    if (this.popupEl) this.popupEl.backdrop.hidden = true;
    this.coverHouse();
    this.popupTestClosed();
  }

  // popup_test (temporary diagnosis): what a frame costs on this device. Opening a pop-up starts a run of short steps:
  // the pop-up as it is and with one thing left out at a time (see POPUP_TEST), then the run closes the pop-up and does
  // the same for the page. (11 Dec 2026 on the wall panel: shadows on moving pictures and blurs behind bubbles and
  // behind the pop-up took 85% of every frame; those are gone now.) In every step a dot of 2 px moves on each frame, so the browser draws as often as it can: the
  // count is the frame rate this device reaches. A timer that should fire every 50 ms shows how long a tap would wait.
  // At the end one warning line in the HA log (logger huis_camera.timing). The screen changes while it runs.
  popupTestStart(name) {
    const test = this.popupTest;
    this.popupTestStop();
    if (!test || this.popups?.[name]?.alert || (test.users && !test.users.includes(this.hass_?.user?.name))) return;
    this.watchLongTasks();
    const run = this.popupRun = {name, t0: performance.now(), steps: [], step: null, first: null, seen: 0, due: 0};
    run.dot = document.createElement('i');
    run.dot.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;z-index:2000;background:#888;will-change:transform;pointer-events:none';
    this.popupHost?.shadowRoot?.append(run.dot);
    const frame = () => {
      if (this.popupRun !== run) return;
      const now = performance.now();
      if (run.first === null && ++run.seen === 2) run.first = Math.round(now - run.t0);
      if (run.step && now >= run.step.from) run.step.frames.push(now);
      run.dot.style.transform = (run.flip = !run.flip) ? 'translateX(1px)' : 'none';
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
    run.tick = setInterval(() => {
      const now = performance.now();
      if (run.step && run.due && now >= run.step.from + 50) run.step.late.push(Math.max(0, now - run.due));
      run.due = now + 50;
    }, 50);
    this.popupTestRun(run).catch(() => {});
  }

  async popupTestRun(run) {
    const wait = ms => new Promise(resolve => { run.timer = setTimeout(resolve, ms); });
    const step = async (label, off) => {
      this.popupTestLook(run, off);
      const now = performance.now();
      const entry = run.step = {label, from: now + 1000, frames: [], late: []};
      run.steps.push(entry);
      await wait(4500);
      entry.to = performance.now();
      if (run.step === entry) run.step = null;
    };
    try {
      for (const [label, off] of POPUP_TEST.popup) {
        if (this.popupRun !== run || this.openName !== run.name) break;
        await step('pop-up, ' + label, off);
      }
      if (this.popupRun !== run) return;
      this.popupTestLook(run);
      if (this.openName === run.name) this.closePopup();
      await wait(1000);
      for (const [label, off] of POPUP_TEST.page) {
        if (this.popupRun !== run || this.openName) break;
        await step('page, ' + label, off);
      }
    } finally {
      if (this.popupRun === run) this.popupTestStop();
    }
  }

  // Sets every switch of the test: `off` names what is left out, everything else is as normal.
  popupTestLook(run, off = {}) {
    const cards = this.popupBoxes?.get(run.name)?.cards ?? [];
    for (const card of cards) {
      if (card.localName === 'house-radar-card') card.style.display = off.radar ? 'none' : '';
      if (card.localName !== 'house-weather-card') continue;
      for (const img of card.shadowRoot?.querySelectorAll('img') ?? []) {
        const moving = img.dataset.moving;
        if (off.motion && !moving) {
          img.dataset.moving = img.src;
          stillIcon(img.src).then(still => { if (img.dataset.moving) img.src = still; }, () => {});
        } else if (!off.motion && moving) {
          delete img.dataset.moving;
          img.src = moving;
        }
      }
    }
    const main = document.querySelector('home-assistant')?.shadowRoot?.querySelector('home-assistant-main');
    if (main) main.style.visibility = off.page ? 'hidden' : '';
    this.frame.style.visibility = off.camera ? 'hidden' : '';
    this.testStill = off.iconMotion === true;
    this.testCalm = off.pulse === true;
    this.coverHouse();
  }

  // The pop-up was closed by hand during its steps: the step it was in does not count.
  popupTestClosed() {
    const step = this.popupRun?.step;
    if (step && step.label.startsWith('pop-up')) step.cut = true;
  }

  // Ends a run where it is: everything back to normal, and the report of the steps that were measured.
  popupTestStop() {
    const run = this.popupRun;
    if (!run) return;
    this.popupRun = null;
    clearTimeout(run.timer);
    clearInterval(run.tick);
    run.dot.remove();
    try { this.popupTestLook(run); } catch { /* the page went away */ }
    const now = performance.now();
    const tasks = this.longTasks ?? [];
    const steps = run.steps.filter(step => !step.cut && step.frames.length > 2 && (step.to ?? now) - step.from > 1500).map(step => {
      const to = step.to ?? now;
      const sorted = list => [...list].sort((a, b) => a - b);
      const at = (list, q) => (list.length ? Math.round(list[Math.min(list.length - 1, Math.floor(list.length * q))]) : '?');
      const gaps = sorted(step.frames.slice(1).map((t, i) => t - step.frames[i])), late = sorted(step.late);
      const blocked = tasks.filter(([start]) => start >= step.from && start < to).reduce((sum, [, ms]) => sum + ms, 0);
      return step.label + ': ' + (step.frames.length / (to - step.from) * 1000).toFixed(1) + ' fps (gap ' + at(gaps, 0.5) + '/' + at(gaps, 0.95) +
        ', late ' + at(late, 0.5) + '/' + at(late, 0.95) + ' ms, blocked ' + Math.round(blocked / (to - step.from) * 100) + '%)';
    });
    if (!steps.length || !this.isConnected) return;
    let gl = '?';
    try {
      const context = document.createElement('canvas').getContext('webgl');
      const info = context?.getExtension('WEBGL_debug_renderer_info');
      gl = context ? String(context.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : context.RENDERER)) : 'none';
      context?.getExtension('WEBGL_lose_context')?.loseContext();
    } catch { /* no WebGL */ }
    const message = 'huis-camera popup test ' + run.name + ' (fps; gap and late: median/p95): first frame ' + run.first + ' ms | ' + steps.join(' | ') +
      ' | weather picture on the house: ' + (this.weatherSvg ? 'stepped' : this.weatherMoving ? 'moving' : 'still') + ' | gl: ' + gl +
      ' | ' + (this.hass_?.user?.name ?? '?') + '; screen ' + screen.width + 'x' + screen.height + '; dpr ' + devicePixelRatio + '; cores ' + navigator.hardwareConcurrency +
      (/\bwv\b/.test(navigator.userAgent) ? '; WebView' : '');
    Promise.resolve(this.hass_?.callService('system_log', 'write', {message: message.slice(0, 4000), level: 'warning', logger: 'huis_camera.timing'})).catch(() => {});
  }

  // A pop-up that is not an alarm closes by itself after close_after seconds without a touch.
  armPopupClose() {
    clearTimeout(this.popupCloseTimer);
    const popup = this.popups?.[this.openName];
    if (!popup || popup.alert || !popup.close_after) return;
    this.popupCloseTimer = setTimeout(() => { if (this.openName && !this.popups?.[this.openName]?.alert) this.closePopup(); },
                                      popup.close_after * 1000);
  }

  // Alarms (open_when) open on every screen that shows the card, and close when the condition clears.
  renderAlerts() {
    if (!this.popups || !this.states || !this.isConnected) return;
    this.alertWas = this.alertWas ?? {};
    let wanted = null;
    for (const [name, popup] of Object.entries(this.popups)) {
      if (!popup.open_when) continue;
      const active = [].concat(popup.open_when).some(w => this.matches(w));
      // A new alarm ignores an earlier snooze.
      if (active && !this.alertWas[name]) delete this.alertSnooze[name];
      this.alertWas[name] = active;
      if (active && !(this.alertSnooze[name] > Date.now()) && !wanted) wanted = name;
      if (!active && this.openName === name) this.closePopup();
    }
    if (wanted && this.openName !== wanted) this.openPopup(wanted);
  }

  // Controls show only on the still they belong to; while the camera moves they wait.
  renderSpots() {
    this.markNav();
    const target = this.desired().view;
    const settled = !target || target === this.shownView;
    for (const {config, area} of this.regions ?? []) area.classList.toggle('shown', settled && config.view === this.shownView);
    this.renderFlows(settled);
    this.renderWeather(settled);
    if (!this.spots?.length) return;
    for (const {config, button, label, state, until, moist, percent, rows} of this.spots) {
      // move_when: somewhere else while a state holds (e.g. next to the bin when it's on the driveway).
      const move = config.move_when;
      const moved = move && [].concat(move.state).map(String).includes(this.states?.[move.entity]?.state);
      // small: its own place on a phone, where the bubbles are large compared to the picture. A move still wins.
      const place = {x: config.x, y: config.y, ...(this.small ? config.small : null)};
      const left = (moved ? move.x ?? place.x : place.x) + '%', top = (moved ? move.y ?? place.y : place.y) + '%';
      if (button.style.left !== left) button.style.left = left;
      if (button.style.top !== top) button.style.top = top;
      const entity = this.states?.[config.entity];
      const now = entity?.state;
      // A mower bubble reads like an info bubble (state_text, label_line), but a tap starts or docks it.
      if (config.action === 'info' || config.action === 'mower') {
        const known = v => v !== undefined && v !== '' && v !== '-' && v !== 'unknown' && v !== 'unavailable';
        const allowed = this.showWhen(config);
        // state_text: the bubble's own words for a state (on: actief), else the reading.
        const text = known(now) ? config.state_text?.[now] ?? this.reading(entity, config.watts) : config.placeholder ?? '';
        button.classList.toggle('shown', settled && config.view === this.shownView && allowed && text !== '');
        if (config.label_line) {
          // The label on its own line, the reading under it (Jacuzzi / Pomp aan).
          setText(label, text ? config.label : '');
          setHidden(until, !text);
          setText(until, text);
        } else {
          setText(label, text && config.label ? config.label + ' ' + text : text);
          const detail = config.detail_entity ? this.states?.[config.detail_entity]?.state : undefined;
          setHidden(until, !known(detail));
          setText(until, known(detail) ? detail : '');
        }
        if (config.fill) {
          const percent = known(now) ? Math.min(100, Math.max(0, Number(now))) : 0;
          const fill = (Number.isFinite(percent) ? percent : 0).toFixed(1) + '%';
          if (button.style.getPropertyValue('--fill') !== fill) button.style.setProperty('--fill', fill);
        }
        for (const {row, icon: rowIcon, label: rowLabel, value} of rows) {
          // A negative reading (battery discharging) shows its size under negative_label / negative_icon.
          const rowEntity = this.states?.[row.entity];
          const number = Number.parseFloat(rowEntity?.state);
          const shown = known(rowEntity?.state) ? this.reading(Number.isFinite(number) ? {...rowEntity, state: String(Math.abs(number))} : rowEntity) : '--';
          const negative = number < 0 && row.negative_label !== undefined && /[1-9]/.test(shown);
          setText(rowLabel, negative ? row.negative_label : row.label);
          setText(value, negative || !(number < 0) ? shown : '-' + shown);
          const name = (negative ? row.negative_icon : undefined) ?? row.icon ?? 'mdi:circle-small';
          if (rowIcon.getAttribute('icon') !== name) rowIcon.setAttribute('icon', name);
        }
        this.markActive(button, config, this.activeWhen(config) === true);
        setHidden(moist, true);
        this.fitSpot(button);
        continue;
      }
      // A light that is on is a warm yellow bubble with its brightness.
      const lit = config.entity.startsWith('light.') && now === 'on';
      button.classList.toggle('lit', lit);
      if (now === 'opening') this.lastDirection[config.entity] = 'open';
      if (now === 'closing') this.lastDirection[config.entity] = 'close';
      button.classList.toggle('shown', settled && config.view === this.shownView && this.showWhen(config));
      button.classList.toggle('off', !entity || now === 'unavailable' || now === 'unknown');
      this.markActive(button, config, this.activeWhen(config) ?? (['open', 'opening', 'closing'].includes(now) && (config.action !== 'cover' || now !== 'open')));
      let text = '';
      if (config.round) text = '';
      else if (config.action === 'cover') {
        const position = entity?.attributes?.current_position;
        text = now === 'opening' ? 'gaat open' : now === 'closing' ? 'gaat dicht'
          : position === 100 ? 'open' : position === 0 || now === 'closed' ? 'dicht' : typeof position === 'number' ? position + '%' : '';
      } else if (lit && typeof entity.attributes?.brightness === 'number') {
        text = Math.round(entity.attributes.brightness / 2.55) + '%';
      }
      setText(state, text);
      // While a zone waters, its end time sits on a second line.
      const end = config.end_entity ? new Date(this.states?.[config.end_entity]?.state) : null;
      const showEnd = ['open', 'opening'].includes(now) && end && !isNaN(end) && end > Date.now();
      setHidden(until, !showEnd || Boolean(config.round));
      setText(until, showEnd ? 'tot ' + end.toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit'}) : '');
      const soil = config.humidity_entity ? Number.parseFloat(this.states?.[config.humidity_entity]?.state) : NaN;
      setHidden(moist, config.round || !Number.isFinite(soil));
      setText(percent, Number.isFinite(soil) ? Math.round(soil) + '%' : '');
      this.fitSpot(button);
    }
  }

  // show_when: {entity, state}, e.g. only while the car is on the driveway.
  showWhen(config) {
    const when = config.show_when;
    return !when || this.states?.[when.entity]?.state === String(when.state);
  }

  // true / false from active_when ({entity, state or list of states, or above/below numbers}), undefined without it.
  activeWhen(config) {
    const when = config.active_when;
    if (!when) return undefined;
    const now = this.states?.[when.entity]?.state;
    if (when.state !== undefined) return [].concat(when.state).includes(now);
    const value = Number.parseFloat(now);
    return Number.isFinite(value) && (when.above === undefined || value > when.above) && (when.below === undefined || value < when.below);
  }

  // Active without a colour: the blue bubble (watering). With active_when.color: a pulsing halo in that colour.
  markActive(button, config, active) {
    const color = config.active_when?.color;
    button.classList.toggle('active', Boolean(active) && !color);
    button.classList.toggle('glow', Boolean(active) && Boolean(color));
    if (color && button.style.getPropertyValue('--pulse') !== color) button.style.setProperty('--pulse', color);
  }

  // Text as it shows in a bubble: a sensor's own text, power in kW with a decimal comma (watts: whole W, for the PV strings),
  // a rounded percentage.
  reading(entity, watts = false) {
    const value = entity.state, unit = entity.attributes?.unit_of_measurement;
    const number = Number(value);
    if (value === '' || !Number.isFinite(number) || !unit) return value;
    if (watts && (unit === 'W' || unit === 'kW')) {
      const w = Math.round(unit === 'kW' ? number * 1000 : number);
      return (Object.is(w, -0) ? 0 : w) + ' W';
    }
    if (unit === 'W' || unit === 'kW') {
      const kw = (unit === 'W' ? number / 1000 : number).toFixed(1);
      return (kw === '-0.0' ? '0.0' : kw).replace('.', ',') + ' kW';
    }
    if (unit === '%') return Math.round(number) + '%';
    return value + ' ' + unit;
  }

  // Area buttons in this section (cards whose tap_action carries huis_gebied) get huis-nav="on" or "off",
  // so a static card_mod rule can colour them without waiting for a server-side template.
  markNav(rescan = false) {
    const state = this.states?.[this.entityFor()]?.state;
    const pending = this.navPending;
    if (pending && (state === pending.option || Date.now() > pending.until)) this.navPending = null;
    const active = this.navPending?.option ?? state;
    if (active === undefined) return;
    if (rescan || !this.navButtons?.length || this.navButtons.some(b => !b.isConnected) || Date.now() - (this.navScan ?? 0) > 3000) {
      this.navButtons = this.findNavButtons();
      this.navScan = Date.now();
    }
    for (const button of this.navButtons) {
      const value = (button.config ?? button._config)?.tap_action?.huis_gebied === active ? 'on' : 'off';
      if (button.getAttribute('huis-nav') !== value) button.setAttribute('huis-nav', value);
    }
  }

  findNavButtons() {
    let section = this;
    while (section && section.tagName !== 'HUI-SECTION') section = section.parentElement ?? section.getRootNode?.().host;
    if (!section) return [];
    const found = [];
    const walk = root => {
      for (const el of root.querySelectorAll('*')) {
        if (el !== this && el.localName.includes('-') && typeof (el.config ?? el._config)?.tap_action?.huis_gebied === 'string') found.push(el);
        if (el.shadowRoot && el !== this) walk(el.shadowRoot);
      }
    };
    walk(section);
    if (section.shadowRoot) walk(section.shadowRoot);
    return found;
  }

  // The bubbles keep their size on a narrow picture, so some move apart there (their `small` position). Goes by the
  // width of the picture, not the window: a phone on its side has a wide window and a small picture.
  fitSmall() {
    const width = this.clientWidth;
    if (!width || this.small === width < SMALL_WIDTH) return;
    this.small = width < SMALL_WIDTH;
    this.renderSpots();
  }

  // Keep a bubble inside the picture: a long name or an extra line can push one near the edge out.
  // Measured again only when what it shows or the picture width changes.
  fitSpot(button) {
    const shown = button.classList.contains('shown');
    const key = shown ? button.textContent + '|' + this.spotBox.clientWidth + '|' + button.style.left : '';
    if (key === button.dataset.fit) return;
    button.dataset.fit = key;
    button.style.marginLeft = '';
    if (!shown) return;
    const r = button.getBoundingClientRect(), b = this.spotBox.getBoundingClientRect();
    if (!b.width) return;
    const pad = 4;
    const dx = r.left < b.left + pad ? b.left + pad - r.left : r.right > b.right - pad ? b.right - pad - r.right : 0;
    if (dx) button.style.marginLeft = Math.round(dx) + 'px';
  }

  // Valves toggle. Blinds step through open, pause, close, pause, open.
  tapSpot(config) {
    if (config.tap_action) {
      this.dispatchEvent(new CustomEvent('hass-action', {bubbles: true, composed: true,
        detail: {config: {entity: config.entity, tap_action: config.tap_action}, action: 'tap'}}));
      return;
    }
    if (!this.hass_ || config.action === 'info') return;
    if (config.action === 'mower') return this.tapMower(config);
    const [domain] = config.entity.split('.');
    const call = (service, target = domain) => Promise.resolve(this.hass_.callService(target, service, {entity_id: config.entity})).catch(() => {});
    if (config.action !== 'cover') return call('toggle');
    const entity = this.states?.[config.entity];
    const now = entity?.state;
    const position = entity?.attributes?.current_position;
    if (now === 'opening' || now === 'closing') return call('stop_cover', 'cover');
    let direction;
    if (position === 100 || (position === undefined && now === 'open')) direction = 'close';
    else if (position === 0 || now === 'closed') direction = 'open';
    else direction = this.lastDirection[config.entity] === 'open' ? 'close' : 'open';
    this.lastDirection[config.entity] = direction;
    return call(direction === 'open' ? 'open_cover' : 'close_cover', 'cover');
  }

  // On the lawn: back to the station until its next scheduled session. Parked: start, after Home Assistant's own
  // confirmation dialog, so a brush against the wall panel doesn't send it out. Offline: nothing to do.
  tapMower(config) {
    const now = this.states?.[config.entity]?.state;
    if (!now || now === 'unavailable' || now === 'unknown') return;
    const out = MOWER_OUT.includes(now);
    const name = config.label || this.states[config.entity].attributes?.friendly_name || 'De maaier';
    const tap_action = {action: 'perform-action', perform_action: out ? 'lawn_mower.dock' : 'lawn_mower.start_mowing',
                        target: {entity_id: config.entity},
                        confirmation: {text: out ? name + ' terug naar het laadstation?' : name + ' laten maaien?'}};
    this.dispatchEvent(new CustomEvent('hass-action', {bubbles: true, composed: true,
      detail: {config: {entity: config.entity, tap_action}, action: 'tap'}}));
  }

  // Keep the section with the house and the buttons in place while the page below scrolls, but only
  // when at least 400 px of screen stays free under it (a phone in portrait just scrolls normally).
  applyPin() {
    if (!this.pin || !this.isConnected) return;
    let node = this, inSection = false, target = null;
    while (node) {
      const parent = node.parentElement || (node.getRootNode() instanceof ShadowRoot ? node.getRootNode().host : null);
      if (node.tagName === 'HUI-SECTION') inSection = true;
      else if (inSection && parent && getComputedStyle(parent).display === 'grid') { target = node; break; }
      node = parent;
    }
    if (!target) return;
    const header = document.querySelector('home-assistant')?.shadowRoot?.querySelector('home-assistant-main')?.shadowRoot
      ?.querySelector('ha-drawer partial-panel-resolver ha-panel-lovelace')?.shadowRoot?.querySelector('hui-root')?.shadowRoot
      ?.querySelector('.header');
    if (target !== this.pinTarget && this.pinWatch) {
      this.pinWatch.disconnect();
      this.pinWatch.observe(target);
      if (header) this.pinWatch.observe(header);
    }
    this.pinTarget = target;
    const style = target.style;
    // Measure where the block sits on its own, and stick it exactly there so it never shifts.
    Object.assign(style, {position: '', top: '', boxShadow: ''});
    const headerBottom = Math.max(0, header?.getBoundingClientRect().bottom ?? 0);
    const top = Math.max(headerBottom, target.getBoundingClientRect().top + window.scrollY);
    const free = window.innerHeight - top - target.getBoundingClientRect().height;
    if (free >= 400) {
      // The strip between the header and the block is filled, so nothing scrolls through it.
      const gap = Math.round(top - headerBottom);
      Object.assign(style, {position: 'sticky', top: top + 'px', zIndex: '4', background: 'var(--primary-background-color)',
                            boxShadow: gap > 0 ? '0 -' + gap + 'px 0 0 var(--primary-background-color)' : ''});
      this.pinned = target;
    } else {
      Object.assign(style, {zIndex: '', background: ''});
      this.pinned = null;
    }
  }

  // Follows the helper and the sun. Returns undefined for anything it cannot map.
  desired() {
    let view;
    if (this.entity) {
      const state = this.states?.[this.entityFor()]?.state;
      if (Object.hasOwn(this.views, state)) view = this.views[state];
      else if (VIEWPOINTS.includes(state)) view = state;
      // A tapped area leads until the helper has caught up (or a few seconds have passed).
      const pending = this.pendingView;
      if (pending && (state === pending.option || Date.now() > pending.until)) this.pendingView = null;
      else if (pending) view = pending.view;
    }
    const sun = this.states?.['sun.sun']?.state;
    let lighting = this.lighting;
    if (lighting === 'auto') {
      lighting = sun === 'above_horizon' ? 'day' : sun === 'below_horizon' ? 'evening' : undefined;
    }
    // The day/night toggle wins until the next sunrise or sunset.
    if (this.override && this.override.sun !== sun) this.override = undefined;
    if (this.override) lighting = this.override.lighting;
    // Home or away from a toggle, presence sensor or device tracker; unknown keeps the last state.
    const desired = {view, lighting};
    for (const [key, entity] of Object.entries(this.sceneEntities)) {
      const state = this.states?.[entity]?.state;
      if (key === 'mower') {
        // Pages without a viewpoint can leave the garden on screen after leaving Tuin.
        const garden = !this.entity || this.viewFor(this.states?.[this.entityFor()]?.state) === 'back-yard';
        const mowing = state === 'mowing' || (state === 'on' && !entity.startsWith('lawn_mower.'));
        desired.mower = garden && mowing ? 'on' : 'off';
        const every = this.mowerEveryValue();
        if (every) desired.mower_every = every;
      } else if (key === 'bin') {
        // English values, or the Dutch options of the test dropdown.
        const bin = {geen: 'stored', groen: 'green', oranje: 'orange', blauw: 'blue'}[String(state).toLowerCase()] ?? state;
        if (['stored','green','orange','blue'].includes(bin)) desired.bin = bin;
      } else if (key === 'car') {
        if (['on','home','true'].includes(state)) desired.car = 'home';
        else if (['off','not_home','away','false'].includes(state)) desired.car = 'away';
      } else if (state === 'on' || state === 'off') {
        desired[key] = key === 'garage' ? (state === 'on' ? 'open' : 'closed') : state;
      }
    }
    const theme = this.themeState();
    if (theme) desired.theme = theme;
    const decorations = this.decorationState();
    if (decorations) desired.decorations = decorations;
    return desired;
  }

  // '3' (seconds) or 'visit' for the player. From a dropdown: the first number in its option, or Per bezoek.
  mowerEveryValue() {
    let every = this.mowerEvery;
    if (typeof every === 'string' && every !== 'visit') {
      const state = String(this.states?.[every]?.state ?? '').toLowerCase();
      const seconds = Number(state.match(/\d+/)?.[0]);
      every = /bezoek|visit/.test(state) ? 'visit' : seconds >= 1 && seconds <= 3600 ? seconds : undefined;
    }
    return every === undefined ? undefined : String(every);
  }

  // The decorations that are on, as a sorted list ('none' when all are off); unknown keeps the picture.
  decorationState() {
    if (!this.decorations) return undefined;
    const on = [];
    for (const [name, entity] of Object.entries(this.decorations)) {
      const state = this.states?.[entity]?.state;
      if (state === 'on') on.push(name);
      else if (state !== 'off') return undefined;
    }
    return on.length ? on.sort().join(',') : 'none';
  }

  // The dropdown's option names the theme (Geen = none); a mapping picks the first theme whose entity is on.
  // Unknown or unavailable keeps the current picture.
  themeState() {
    if (typeof this.theme === 'string') {
      const state = this.states?.[this.theme]?.state;
      if (state === undefined || state === 'unknown' || state === 'unavailable') return undefined;
      const name = String(state).trim().toLowerCase().replace(/\s+/g, '-');
      if (['geen', 'none', 'normaal', 'off', ''].includes(name)) return 'none';
      return /^[a-z0-9-]{1,32}$/.test(name) ? name : undefined;
    }
    if (!this.theme) return undefined;
    // The normal house only when every theme is known to be off.
    let allOff = true;
    for (const [name, entity] of Object.entries(this.theme)) {
      const state = this.states?.[entity]?.state;
      if (state === 'on') return name;
      if (state !== 'off') allOff = false;
    }
    return allOff ? 'none' : undefined;
  }

  // Camera and lighting requests from the embedded player.
  request({view, lighting}) {
    if (view && this.entity && this.hass_) {
      const options = Object.keys(this.views);
      const option = options.length ? options.find(o => this.views[o] === view) : VIEWPOINTS.includes(view) ? view : undefined;
      // The move follows from the helper change, like a chip tap.
      if (option !== undefined) this.selectArea(option);
    }
    if (lighting === 'day' || lighting === 'evening') {
      this.override = {lighting, sun: this.states?.['sun.sun']?.state};
      this.sendSelection();
    }
  }

  follows() { return Boolean(this.entity) || this.lighting === 'auto' || Object.keys(this.sceneEntities).length > 0 || this.theme !== undefined || this.decorations !== undefined; }

  ensureFrame() {
    if (this.started || !this.configKey) return;
    // Wait for the first states, so the player opens on the current area without a move.
    if (this.follows() && !this.states) return;
    const {view, lighting, ...states} = this.desired();
    const url = new URL('/local/house/world/index.html', location.origin);
    if (view ?? this.startView) url.searchParams.set('view', view ?? this.startView);
    if (lighting) url.searchParams.set('lighting', lighting);
    if (this.controls === 'none') url.searchParams.set('controls', 'none');
    if (this.daynight === false) url.searchParams.set('daynight', '0');
    for (const [key,value] of Object.entries(states)) url.searchParams.set(key,value);
    if (this.follows()) url.searchParams.set('follow', (this.entity ? 'view,' : '') + 'lighting');
    url.searchParams.set('v', PLAYER_VERSION);
    this.started = true;
    this.lastSelection = undefined;
    this.sentView = view ?? this.startView;
    this.frame.src = url.href;
  }

  sendSelection() {
    if (!this.started || !this.follows() || !this.frame.contentWindow) return;
    const {view, lighting, ...states} = this.desired();
    const message = {type: 'house-camera-select'};
    if (view) message.view = this.sentView = view;
    if (lighting) message.lighting = lighting;
    Object.assign(message,states);
    const serialized = JSON.stringify(message);
    if (serialized === this.lastSelection) return;
    this.lastSelection = serialized;
    this.frame.contentWindow.postMessage(message, location.origin);
  }

  sendPositions() {
    if (!this.states || !this.shades || !this.frame.contentWindow) return;
    const positions = {};
    for (const [key, entry] of Object.entries(this.shades)) {
      positions[key] = this.position(this.states[entry.entity], entry.invert);
    }
    const serialized = JSON.stringify(positions);
    if (serialized === this.lastMessage) return;
    this.lastMessage = serialized;
    this.frame.contentWindow.postMessage({type: 'house-camera-positions', positions}, location.origin);
  }

  position(cover, invert) {
    if (!cover || ['unknown', 'unavailable'].includes(cover.state)) return null;
    if (!cover.entity_id?.startsWith('cover.') && cover.attributes?.current_position === undefined) {
      // Dropdown: Open, Dicht or Closed, and anything with 'iets' or 'part' in between.
      const text = String(cover.state).toLowerCase();
      const state = /iets|part|slightly/.test(text) ? 'part' : /dicht|closed/.test(text) ? 'closed' : text === 'open' ? 'open' : null;
      if (!state || !invert || state === 'part') return state;
      return state === 'open' ? 'closed' : 'open';
    }
    const value = cover.attributes?.current_position;
    let state;
    if (typeof value === 'number' && value >= 0 && value <= 100) {
      state = value === 0 ? 'closed' : value === 100 ? 'open' : 'part';
    } else if (cover.state === 'closed' || cover.state === 'open') {
      state = cover.state;
    } else {
      return null;
    }
    if (!invert || state === 'part') return state;
    return state === 'open' ? 'closed' : 'open';
  }

  getCardSize() { return this.controls === 'none' ? 7 : 8; }
}

if (!customElements.get('house-camera-card')) customElements.define('house-camera-card', HouseCameraCard);

// Charge limit in steps (10% by default), the daily range up to 80% and the trip range above it, like Tesla's app.
// The new limit is sent once, when the finger lets go. With level_entity the track is the whole battery: the bright
// fill is the charge in the car, the dim rest is what isn't charged yet, and only the thumb marks the limit.
class HouseChargeLimitCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}ha-card{padding:12px 16px 8px}' +
      '.head{display:flex;align-items:center;gap:10px;margin-bottom:10px}.head ha-icon{--mdc-icon-size:22px;color:var(--limit-color)}' +
      '.name{flex:1;font-weight:500;font-size:14px;color:var(--primary-text-color)}' +
      '.value{font-weight:600;font-size:16px;color:var(--primary-text-color)}.zone{min-width:64px;text-align:right;font-size:12px;color:var(--secondary-text-color)}' +
      '.track{position:relative;height:28px;border-radius:14px;background:rgba(127,127,127,.18);cursor:pointer;touch-action:none;outline:none;' +
      '-webkit-tap-highlight-color:transparent}.track.off{cursor:default;opacity:.5}' +
      '.trip{position:absolute;top:0;bottom:0;right:0;border-radius:0 14px 14px 0;' +
      'background:repeating-linear-gradient(135deg,rgba(255,167,38,.22) 0 6px,rgba(255,167,38,.08) 6px 12px)}' +
      '.fill{position:absolute;top:0;bottom:0}.fill.daily{left:0;border-radius:14px 0 0 14px;background:#43a047}' +
      '.fill.trip-fill{background:#ffa726}.fill.round{border-radius:14px}.fill.trip-fill.round{border-radius:0 14px 14px 0}' +
      '.split{position:absolute;top:-4px;bottom:-4px;width:2px;margin-left:-1px;background:var(--primary-text-color);opacity:.55}' +
      '.thumb{position:absolute;top:50%;width:6px;height:36px;border-radius:3px;background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.55);' +
      'transform:translate(-50%,-50%)}.track.off .thumb{display:none}' +
      '.scale{position:relative;height:18px;margin-top:5px}.tick{position:absolute;top:0;transform:translateX(-50%);font-size:11px;' +
      'line-height:13px;color:var(--secondary-text-color)}.tick::before{content:"";display:block;width:1px;height:4px;margin:0 auto 1px;background:currentColor}' +
      '.zones{display:flex;font-size:11px;color:var(--secondary-text-color);margin-top:2px}.zones span{text-align:center}' +
      '.bar{position:absolute;inset:0;border-radius:inherit;overflow:hidden}' +
      '.dim{position:absolute;top:0;bottom:0;left:0;background:#1b4020}.dim[hidden],.shine[hidden],.num[hidden],.num ha-icon[hidden]{display:none}' +
      '.track.lvl{height:32px;border-radius:16px}.track.lvl .trip{background:repeating-linear-gradient(135deg,#4d370d 0 6px,#3b2a0a 6px 12px)}' +
      '.track.lvl .thumb{height:40px}.fill.daily.low{background:#e53935}' +
      '.num{position:absolute;top:0;line-height:32px;font-size:13px;font-weight:600;color:#fff;white-space:nowrap;pointer-events:none}' +
      '.num ha-icon{--mdc-icon-size:14px;margin-right:1px}' +
      // The shimmer moves with transform only, so it costs the wall panel no layout or paint.
      '.shine{position:absolute;top:0;bottom:0;overflow:hidden}.shine::after{content:"";position:absolute;inset:0;' +
      'background:linear-gradient(110deg,transparent 10px,rgba(255,255,255,.22) 10px,rgba(255,255,255,.22) 36px,transparent 36px) 0 0/50px 100% no-repeat;' +
      'animation:shine 1.6s linear infinite}@keyframes shine{from{transform:translateX(-50px)}to{transform:translateX(100%)}}' +
      '@media (prefers-reduced-motion:reduce){.shine::after{animation:none;opacity:0}}' +
      '</style><ha-card><div class="head"><ha-icon icon="mdi:battery-charging-high"></ha-icon><span class="name"></span>' +
      '<span class="value"></span><span class="zone"></span></div>' +
      '<div class="track" role="slider" tabindex="0"><div class="bar"><div class="trip"></div><div class="dim" hidden></div>' +
      '<div class="shine" hidden></div><div class="fill daily"></div><div class="fill trip-fill"></div></div><div class="split"></div>' +
      '<div class="num" hidden><ha-icon class="bolt" icon="mdi:lightning-bolt" hidden></ha-icon><span class="pct"></span></div>' +
      '<div class="thumb"></div></div><div class="scale"></div>' +
      '<div class="zones"><span class="zone-daily">Dagelijks</span><span class="zone-trip">Reis</span></div></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.el = {name: $('.name'), value: $('.value'), zone: $('.zone'), track: $('.track'), trip: $('.trip'), daily: $('.fill.daily'),
               tripFill: $('.fill.trip-fill'), split: $('.split'), thumb: $('.thumb'), scale: $('.scale'), zDaily: $('.zone-daily'), zTrip: $('.zone-trip'),
               dim: $('.dim'), shine: $('.shine'), num: $('.num'), bolt: $('.bolt'), pct: $('.pct')};
    const track = this.el.track;
    track.addEventListener('pointerdown', e => {
      if (this.current() === null) return;
      this._dragging = true;
      try { track.setPointerCapture(e.pointerId); } catch {}
      this._preview = this.snap(e.clientX);
      this.render();
    });
    track.addEventListener('pointermove', e => {
      if (!this._dragging) return;
      this._preview = this.snap(e.clientX);
      this.render();
    });
    const release = () => {
      if (!this._dragging) return;
      this._dragging = false;
      const value = this._preview;
      this._preview = null;
      this.commit(value);
    };
    track.addEventListener('pointerup', release);
    track.addEventListener('pointercancel', release);
    track.addEventListener('keydown', e => {
      const now = this.current();
      if (now === null || !['ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp'].includes(e.key)) return;
      e.preventDefault();
      const {min, max} = this.range();
      const up = e.key === 'ArrowRight' || e.key === 'ArrowUp';
      this.commit(Math.min(max, Math.max(min, this.snapValue(now) + (up ? this.step : -this.step))));
    });
    // Where the charge's number goes depends on the track's width, which is only known once the card is laid out.
    this._sizes = typeof ResizeObserver === 'function' ? new ResizeObserver(entries => { this._trackWidth = entries[0].contentRect.width; this.render(); }) : null;
  }

  connectedCallback() { this._sizes?.observe(this.el.track); }

  disconnectedCallback() { this._sizes?.disconnect(); }

  setConfig(config) {
    if (!/^(number|input_number)\.[a-z0-9_]+$/.test(config?.entity ?? '')) throw new Error('Set a number entity, e.g. number.<car>_charge_limit.');
    for (const key of ['level_entity', 'charging_entity']) {
      if (config[key] !== undefined && !ENTITY_ID.test(config[key])) throw new Error(key + ' must be an entity, e.g. sensor.<car>_battery_level.');
    }
    for (const key of ['step', 'daily']) {
      if (config[key] !== undefined && !(typeof config[key] === 'number' && config[key] > 0)) throw new Error(key + ' must be a positive number.');
    }
    if (config.name !== undefined && typeof config.name !== 'string') throw new Error('name must be text.');
    this.config = config;
    this.step = config.step ?? 10;
    this.daily = config.daily ?? 80;
    this.render();
  }

  set hass(hass) {
    this.hass_ = hass;
    const state = Number.parseFloat(hass.states[this.config?.entity]?.state);
    if (this._pending && (state === this._pending.value || Date.now() > this._pending.until)) this._pending = null;
    this.render();
  }

  range() {
    const a = this.hass_?.states[this.config.entity]?.attributes ?? {};
    const min = Number.isFinite(+a.min) ? +a.min : 50, max = Number.isFinite(+a.max) ? +a.max : 100;
    return {min, max};
  }

  // The track's scale: the limit's own range, or the whole battery from 0 when the charge is drawn in it.
  scale() {
    const {min, max} = this.range();
    return {lo: this.config.level_entity ? 0 : min, hi: max};
  }

  // The charge in the car in percent, null when the car hasn't said.
  level() {
    const value = Number.parseFloat(this.hass_?.states[this.config?.level_entity]?.state);
    return Number.isFinite(value) ? Math.min(100, Math.max(0, value)) : null;
  }

  charging() {
    return ['charging', 'starting', 'on'].includes(this.hass_?.states[this.config?.charging_entity]?.state);
  }

  // The limit shown: while dragging the finger's position, then the value sent until the car confirms it.
  // Internal state is underscored: HA's card wrapper sets its own properties on every card (preview = false, layout, ...).
  current() {
    if (this._preview !== null && this._preview !== undefined) return this._preview;
    if (this._pending) return this._pending.value;
    const value = Number.parseFloat(this.hass_?.states[this.config?.entity]?.state);
    return Number.isFinite(value) ? value : null;
  }

  snapValue(value) {
    const {min, max} = this.range();
    return Math.min(max, Math.max(min, min + Math.round((value - min) / this.step) * this.step));
  }

  snap(clientX) {
    const {lo, hi} = this.scale(), r = this.el.track.getBoundingClientRect();
    const share = r.width ? Math.min(1, Math.max(0, (clientX - r.left) / r.width)) : 0;
    return this.snapValue(lo + share * (hi - lo));
  }

  commit(value) {
    const state = Number.parseFloat(this.hass_?.states[this.config.entity]?.state);
    if (value === null || value === undefined || value === state || !this.hass_) { this.render(); return; }
    this._pending = {value, until: Date.now() + 15000};
    this.render();
    const [domain] = this.config.entity.split('.');
    Promise.resolve(this.hass_.callService(domain, 'set_value', {entity_id: this.config.entity, value})).catch(() => { this._pending = null; this.render(); });
  }

  render() {
    if (!this.config) return;
    const {min, max} = this.range(), {lo, hi} = this.scale(), span = hi - lo || 1;
    const at = v => ((Math.min(hi, Math.max(lo, v)) - lo) / span * 100);
    const now = this.current();
    const split = at(this.daily);
    const trip = now !== null && now > this.daily;
    this.style.setProperty('--limit-color', trip ? '#ffa726' : '#43a047');
    this.el.name.textContent = this.config.name ?? 'Laadlimiet';
    this.el.value.textContent = now === null ? '--' : Math.round(now) + '%';
    this.el.zone.textContent = now === null ? '' : trip ? 'Reis' : 'Dagelijks';
    this.el.track.classList.toggle('off', now === null);
    this.el.track.setAttribute('aria-valuemin', min);
    this.el.track.setAttribute('aria-valuemax', max);
    this.el.track.setAttribute('aria-valuenow', now ?? '');
    this.el.track.setAttribute('aria-label', this.el.name.textContent);
    this.el.trip.style.width = (100 - split) + '%';
    this.el.split.style.left = split + '%';
    const pos = now === null ? 0 : at(now);
    // With a level entity the fills draw the charge in the car; without one they draw the limit, as before.
    const whole = Boolean(this.config.level_entity), level = whole ? this.level() : null;
    const fill = whole ? (level === null ? 0 : at(level)) : pos;
    this.el.track.classList.toggle('lvl', whole);
    this.el.dim.hidden = !whole;
    this.el.dim.style.width = split + '%';
    this.el.daily.style.width = Math.min(fill, split) + '%';
    this.el.daily.classList.toggle('round', fill >= 100);
    this.el.daily.classList.toggle('low', level !== null && level < 20);
    this.el.tripFill.style.left = split + '%';
    this.el.tripFill.style.width = Math.max(0, fill - split) + '%';
    this.el.tripFill.classList.toggle('round', fill >= 100);
    this.el.thumb.style.left = pos + '%';
    const charging = level !== null && this.charging();
    // The shimmer runs through what this charge still has to add.
    const adding = charging && now !== null && pos > fill;
    this.el.shine.hidden = !adding;
    if (adding) {
      this.el.shine.style.left = fill + '%';
      this.el.shine.style.width = (pos - fill) + '%';
    }
    this.el.num.hidden = level === null;
    if (level !== null) {
      setText(this.el.pct, Math.round(level) + '%');
      this.el.bolt.hidden = !charging;
      this.el.track.setAttribute('aria-valuetext', (now === null ? '' : Math.round(now) + '%, ') + 'accu ' + Math.round(level) + '%');
      const room = charging ? 62 : 46;
      if (fill < 15 || (this._trackWidth && fill / 100 * this._trackWidth < room + 8)) {
        // Too little charge to hold the number: it goes right after the fill.
        this.el.num.style.left = 'calc(' + fill + '% + 8px)';
        this.el.num.style.right = 'auto';
      } else {
        // The number ends at the tip of the charge. With the limit below the charge it ends left of the thumb,
        // and just above the daily line it ends left of that line, so neither runs through it.
        let end = now === null ? fill : Math.min(fill, pos);
        if (end > split && this._trackWidth && (end - split) / 100 * this._trackWidth < room) end = split;
        this.el.num.style.left = 'auto';
        this.el.num.style.right = 'calc(' + (100 - end) + '% + 8px)';
      }
    } else {
      this.el.track.removeAttribute('aria-valuetext');
    }
    this.el.zDaily.style.marginLeft = at(min) + '%';
    this.el.zDaily.style.width = (split - at(min)) + '%';
    this.el.zTrip.style.width = (100 - split) + '%';
    const key = lo + '|' + min + '|' + max + '|' + this.step;
    if (key !== this.scaleKey) {
      this.scaleKey = key;
      const values = lo < min ? [lo] : [];
      for (let v = min; v <= max + 1e-9; v += this.step) values.push(v);
      this.el.scale.replaceChildren(...values.map(v => {
        const tick = document.createElement('span');
        tick.className = 'tick';
        tick.style.left = at(v) + '%';
        tick.textContent = Math.round(v);
        return tick;
      }));
    }
  }

  getCardSize() { return 2; }
}

if (!customElements.get('house-charge-limit-card')) customElements.define('house-charge-limit-card', HouseChargeLimitCard);

// Rain for the next two hours from the Buienradar text (sensor state "HH:MM|v1,...,v24", 5-minute slots,
// v = 0-255 with mm/h = 10^((v - 109) / 32)), drawn like Buienradar's own graph.
class HouseRainCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      // In a row it fills the height of its neighbour (the chart grows).
      ':host{display:block}ha-card{padding:14px 16px 12px;height:100%;box-sizing:border-box;display:flex;flex-direction:column}' +
      '.body{flex:1;display:flex;flex-direction:column}' +
      '.head{display:flex;align-items:center;gap:10px;margin-bottom:8px}.head ha-icon{--mdc-icon-size:22px;color:#64b5f6}' +
      '.titles{display:flex;flex-direction:column;flex:1;min-width:0}.name{font-size:14px;color:var(--secondary-text-color)}' +
      '.summary{font-size:17px;font-weight:500;color:var(--primary-text-color)}' +
      '.chart{position:relative;flex:1;min-height:130px;margin:22px 46px 22px 0}svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}' +
      '.grid{stroke:rgba(127,127,127,.28);stroke-width:1;stroke-dasharray:3 4;vector-effect:non-scaling-stroke}' +
      '.base{stroke:rgba(127,127,127,.5);stroke-width:1;vector-effect:non-scaling-stroke}' +
      '.area{fill:url(#rain-fill)}.line{fill:none;stroke:#42a5f5;stroke-width:2.5;stroke-linejoin:round;vector-effect:non-scaling-stroke}' +
      '.now{stroke:var(--primary-text-color);stroke-width:1.5;stroke-dasharray:2 3;vector-effect:non-scaling-stroke;opacity:.7}' +
      '.lvl,.tm{position:absolute;font-size:11px;line-height:13px;color:var(--secondary-text-color);white-space:nowrap}' +
      '.lvl{left:calc(100% + 6px);transform:translateY(-50%)}.tm{top:calc(100% + 5px);transform:translateX(-50%)}' +
      '.tm.first{transform:none}.tm.last{transform:translateX(-100%)}' +
      '.nowlabel{position:absolute;top:-15px;transform:translateX(-50%);font-size:11px;font-weight:600;color:var(--primary-text-color)}' +
      '.foot{font-size:13px;color:var(--secondary-text-color)}.empty{padding:24px 0;text-align:center;color:var(--secondary-text-color)}' +
      '</style><ha-card><div class="head"><ha-icon icon="mdi:weather-pouring"></ha-icon><div class="titles">' +
      '<span class="name"></span><span class="summary"></span></div></div><div class="body"></div><div class="foot"></div></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.el = {name: $('.name'), summary: $('.summary'), body: $('.body'), foot: $('.foot')};
  }

  setConfig(config) {
    if (!ENTITY_ID.test(config?.entity ?? '')) throw new Error('Set the Buienradar text sensor, e.g. sensor.buienradar_2_uur.');
    if (config.text_entity !== undefined && !ENTITY_ID.test(config.text_entity)) throw new Error('text_entity must be an entity ID.');
    if (config.name !== undefined && typeof config.name !== 'string') throw new Error('name must be text.');
    this.config = config;
    this.key = undefined;
    this.render();
  }

  set hass(hass) {
    this.hass_ = hass;
    this.render();
  }

  static mmh(v) { return v > 0 ? 10 ** ((v - 109) / 32) : 0; }
  // Height on the chart: square root of the intensity, 10 mm/h at the top, so drizzle still shows.
  static level(mm) { return Math.min(1, Math.sqrt(mm / 10)); }

  render() {
    if (!this.config || !this.hass_) return;
    const state = this.hass_.states[this.config.entity]?.state ?? '';
    const text = this.config.text_entity ? this.hass_.states[this.config.text_entity]?.state : undefined;
    // Re-drawn when the data changes, and every minute for the 'now' line.
    const key = state + '|' + text + '|' + Math.floor(Date.now() / 60000);
    if (key === this.key) return;
    this.key = key;
    this.el.name.textContent = this.config.name ?? 'Buienradar, komende 2 uur';
    const fmt = d => d.toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit'});
    const [start, list] = state.split('|');
    const values = (list ?? '').split(',').map(v => Number.parseInt(v, 10)).filter(Number.isFinite);
    const match = /^(\d{1,2}):(\d{2})$/.exec(start ?? '');
    let t0 = null;
    if (match) {
      t0 = new Date();
      t0.setHours(+match[1], +match[2], 0, 0);
      const d = Date.now() - t0;
      if (d > 12 * 3600e3) t0 = new Date(+t0 + 864e5);
      if (d < -12 * 3600e3) t0 = new Date(+t0 - 864e5);
    }
    const fresh = t0 && values.length >= 2 && Date.now() - t0 < 40 * 60e3;
    this.el.summary.textContent = text && !['unknown', 'unavailable'].includes(text) ? text : '';
    if (!fresh) {
      this.el.body.innerHTML = '<div class="empty">Geen actuele radargegevens</div>';
      this.el.foot.textContent = '';
      return;
    }
    const n = values.length, span = (n - 1) * 5 * 60e3;
    const mm = values.map(HouseRainCard.mmh);
    const pts = mm.map((m, i) => [(i / (n - 1)) * 100, 100 - HouseRainCard.level(m) * 100]);
    const line = pts.map(([x, y]) => x.toFixed(2) + ',' + y.toFixed(2)).join(' ');
    const levels = [['zwaar', 5], ['matig', 1], ['licht', 0.1]];
    const nowX = Math.min(100, Math.max(0, (Date.now() - t0) / span * 100));
    let html = '<div class="chart"><svg viewBox="0 0 100 100" preserveAspectRatio="none">' +
      '<defs><linearGradient id="rain-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e88e5" stop-opacity=".85"/>' +
      '<stop offset="1" stop-color="#90caf9" stop-opacity=".25"/></linearGradient></defs>' +
      levels.map(([, m]) => { const y = (100 - HouseRainCard.level(m) * 100).toFixed(2); return '<line class="grid" x1="0" x2="100" y1="' + y + '" y2="' + y + '"/>'; }).join('') +
      '<polygon class="area" points="0,100 ' + line + ' 100,100"/><polyline class="line" points="' + line + '"/>' +
      '<line class="base" x1="0" x2="100" y1="100" y2="100"/>' +
      '<line class="now" x1="' + nowX.toFixed(2) + '" x2="' + nowX.toFixed(2) + '" y1="0" y2="100"/></svg>' +
      levels.map(([name, m]) => '<span class="lvl" style="top:' + (100 - HouseRainCard.level(m) * 100).toFixed(1) + '%">' + name + '</span>').join('') +
      '<span class="nowlabel" style="left:' + nowX.toFixed(1) + '%">nu</span>';
    for (let i = 0; i < n; i += 6) {
      const cls = i === 0 ? ' first' : '';
      html += '<span class="tm' + cls + '" style="left:' + (i / (n - 1) * 100).toFixed(1) + '%">' + fmt(new Date(+t0 + i * 5 * 60e3)) + '</span>';
    }
    html += '<span class="tm last" style="left:100%">' + fmt(new Date(+t0 + span)) + '</span></div>';
    this.el.body.innerHTML = html;
    // The heaviest rain still to come.
    let peak = -1;
    mm.forEach((m, i) => { if (+t0 + i * 5 * 60e3 >= Date.now() - 5 * 60e3 && (peak < 0 || m > mm[peak])) peak = i; });
    const dry = peak < 0 || mm[peak] < 0.05;
    this.el.foot.textContent = dry ? 'Droog tot ' + fmt(new Date(+t0 + span))
      : 'Max ' + mm[peak].toFixed(1).replace('.', ',') + ' mm/u om ' + fmt(new Date(+t0 + peak * 5 * 60e3));
  }

  getCardSize() { return 3; }
}

if (!customElements.get('house-rain-card')) customElements.define('house-rain-card', HouseRainCard);

// GIF frames in plain JS, so a radar loop can play at our own speed (a GIF's own timing can't be changed in an <img>).
// LZW per the GIF89a spec: codes are read least significant bit first, the code size grows when the table fills.
function gifLzw(data, minCodeSize, pixelCount) {
  const out = new Uint8Array(pixelCount);
  const clear = 1 << minCodeSize, end = clear + 1;
  const prefix = new Uint16Array(4096), suffix = new Uint8Array(4096), stack = new Uint8Array(4097);
  for (let i = 0; i < clear; i++) suffix[i] = i;
  let size = minCodeSize + 1, next = end + 1, old = -1, first = 0, datum = 0, bits = 0, pos = 0, op = 0;
  while (op < pixelCount) {
    while (bits < size) {
      if (pos >= data.length) return out;
      datum |= data[pos++] << bits;
      bits += 8;
    }
    let code = datum & ((1 << size) - 1);
    datum >>>= size;
    bits -= size;
    if (code === clear) { size = minCodeSize + 1; next = end + 1; old = -1; continue; }
    if (code === end) break;
    if (old === -1) { out[op++] = suffix[code]; old = first = code; continue; }
    const current = code;
    let sp = 0;
    if (code >= next) { stack[sp++] = first; code = old; }
    while (code >= clear) { stack[sp++] = suffix[code]; code = prefix[code]; }
    first = suffix[code];
    stack[sp++] = first;
    if (next < 4096) {
      prefix[next] = old;
      suffix[next] = first;
      next++;
      if (next === 1 << size && size < 12) size++;
    }
    old = current;
    while (sp && op < pixelCount) out[op++] = stack[--sp];
  }
  return out;
}

// All frames of a GIF as RGBA, after each frame's disposal, cut to crop ([x, y, w, h] in pixels).
// onFrame(index) is awaited between frames, so a long decode doesn't freeze the page.
async function gifFrames(bytes, crop, onFrame) {
  const u = bytes;
  const sig = String.fromCharCode(...u.subarray(0, 6));
  if (sig !== 'GIF89a' && sig !== 'GIF87a') throw new Error('Not a GIF');
  let p = 6;
  const u16 = () => { const v = u[p] | (u[p + 1] << 8); p += 2; return v; };
  const width = u16(), height = u16(), flags = u[p];
  p += 3;
  let globalTable = null;
  if (flags & 0x80) { const n = 3 << ((flags & 7) + 1); globalTable = u.subarray(p, p + n); p += n; }
  const [cx, cy, cw, ch] = crop ?? [0, 0, width, height];
  const screen = new Uint8ClampedArray(width * height * 4);
  const subBlocks = () => {
    const parts = [];
    let total = 0;
    for (let n = u[p++]; n; n = u[p++]) { parts.push(u.subarray(p, p + n)); total += n; p += n; }
    const all = new Uint8Array(total);
    let o = 0;
    for (const part of parts) { all.set(part, o); o += part.length; }
    return all;
  };
  const frames = [];
  let control = {disposal: 0, delay: 0, transparent: -1};
  while (p < u.length) {
    const block = u[p++];
    if (block === 0x3b) break;
    if (block === 0x21) {
      const label = u[p++];
      if (label === 0xf9) {
        const size = u[p], packed = u[p + 1];
        control = {disposal: (packed >> 2) & 7, delay: (u[p + 2] | (u[p + 3] << 8)) * 10, transparent: packed & 1 ? u[p + 4] : -1};
        p += size + 2;
      } else {
        subBlocks();
      }
      continue;
    }
    if (block !== 0x2c) throw new Error('Unexpected GIF block ' + block);
    const fx = u16(), fy = u16(), fw = u16(), fh = u16(), packed = u[p++];
    let table = globalTable;
    if (packed & 0x80) { const n = 3 << ((packed & 7) + 1); table = u.subarray(p, p + n); p += n; }
    if (!table) throw new Error('GIF without colours');
    const minCodeSize = u[p++];
    const pixels = gifLzw(subBlocks(), minCodeSize, fw * fh);
    // Interlaced rows come in four passes.
    const rows = [];
    if (packed & 0x40) for (const [start, step] of [[0, 8], [4, 8], [2, 4], [1, 2]]) for (let r = start; r < fh; r += step) rows.push(r);
    else for (let r = 0; r < fh; r++) rows.push(r);
    const saved = control.disposal === 3 ? screen.slice() : null;
    for (let i = 0; i < rows.length; i++) {
      const y = fy + rows[i];
      if (y >= height) continue;
      for (let x = 0; x < fw; x++) {
        const index = pixels[i * fw + x];
        if (index === control.transparent || fx + x >= width) continue;
        const o = (y * width + fx + x) * 4, c = index * 3;
        screen[o] = table[c]; screen[o + 1] = table[c + 1]; screen[o + 2] = table[c + 2]; screen[o + 3] = 255;
      }
    }
    const rgba = new Uint8ClampedArray(cw * ch * 4);
    for (let y = 0; y < ch; y++) rgba.set(screen.subarray(((cy + y) * width + cx) * 4, ((cy + y) * width + cx + cw) * 4), y * cw * 4);
    frames.push({rgba, delay: control.delay});
    if (control.disposal === 2) {
      for (let y = fy; y < Math.min(height, fy + fh); y++) screen.fill(0, (y * width + fx) * 4, (y * width + Math.min(width, fx + fw)) * 4);
    } else if (saved) {
      screen.set(saved);
    }
    control = {disposal: 0, delay: 0, transparent: -1};
    if (onFrame) await onFrame(frames.length - 1);
  }
  return {width, height, cw, ch, frames};
}

// A rain radar loop, from an image URL such as Buienradar's forecast for the next 3 hours.
// A GIF URL plays as a time-lapse: frame_ms per frame (default 150), hold_ms on the last frame (default 1500),
// optionally zoomed in with crop: [x, y, w, h] in percent of the picture; Buienradar's file name gives the times.
// Anything that goes wrong falls back to the plain GIF. The URL loads again every `refresh` seconds (default 300).
class HouseRadarCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}[hidden]{display:none!important}' +
      'ha-card{height:100%;box-sizing:border-box;display:flex;flex-direction:column;overflow:hidden}' +
      '.head{display:flex;align-items:center;gap:10px;padding:14px 16px 10px}.head ha-icon{--mdc-icon-size:22px;color:#64b5f6}' +
      '.titles{display:flex;flex-direction:column;flex:1;min-width:0}.name{font-size:14px;color:var(--secondary-text-color)}' +
      '.summary{font-size:17px;font-weight:500;color:var(--primary-text-color)}' +
      // Without a heading the map fills the card; in a row it covers the height of its neighbour.
      '.pic{flex:1 0 auto;position:relative;aspect-ratio:550/512;background:#0b0f14}' +
      'img,canvas{position:absolute;inset:0;display:block;width:100%;height:100%;object-fit:cover}' +
      '.time{position:absolute;top:10px;left:10px;padding:3px 9px;border-radius:999px;background:rgba(0,0,0,.55);color:#fff;' +
      'font:600 15px/20px var(--ha-font-family-body,Roboto,system-ui,sans-serif);font-variant-numeric:tabular-nums}' +
      '.bar{position:absolute;left:10px;right:10px;bottom:10px;height:4px;border-radius:2px;background:rgba(255,255,255,.3);overflow:hidden}' +
      // The progress fill grows with a transform: no layout work for every frame.
      '.bar i{display:block;height:100%;background:#fff;border-radius:2px;transform-origin:left;transform:scaleX(0)}' +
      '.empty{position:absolute;inset:0;display:grid;place-items:center;color:#9b9b9b}' +
      '</style><ha-card><div class="head" hidden><ha-icon icon="mdi:radar"></ha-icon><div class="titles">' +
      '<span class="name"></span><span class="summary"></span></div></div><div class="pic"><img alt="Neerslagradar" hidden>' +
      '<canvas hidden></canvas><span class="time" hidden></span><div class="bar" hidden><i></i></div>' +
      '<div class="empty" hidden>Geen radarbeeld</div></div></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.el = {head: $('.head'), name: $('.name'), summary: $('.summary'), pic: $('.pic'), img: $('img'), canvas: $('canvas'),
      time: $('.time'), bar: $('.bar'), fill: $('.bar i'), empty: $('.empty')};
    this.el.img.addEventListener('error', () => { if (!this.player) this.show('empty'); });
    this.el.img.addEventListener('load', () => {
      if (this.player) return;
      // Keep the picture's own shape (the card is as tall as the map when nothing next to it is taller).
      const {naturalWidth: w, naturalHeight: h} = this.el.img;
      if (w && h) this.el.pic.style.aspectRatio = w + ' / ' + h;
      this.show('img');
    });
  }

  setConfig(config) {
    if (!(typeof config?.url === 'string' && /^(\/|https?:\/\/)\S+$/.test(config.url))) throw new Error('Set url: the radar image (a GIF loop plays as a time-lapse).');
    if (config.refresh !== undefined && !(typeof config.refresh === 'number' && config.refresh >= 30)) throw new Error('refresh must be a number of seconds (30 or more).');
    for (const key of ['frame_ms', 'hold_ms']) {
      if (config[key] !== undefined && !(typeof config[key] === 'number' && config[key] >= 20 && config[key] <= 10000)) throw new Error(key + ' must be milliseconds (20-10000).');
    }
    if (config.crop !== undefined && !(Array.isArray(config.crop) && config.crop.length === 4 && config.crop.every(n => typeof n === 'number' && n >= 0 && n <= 100) &&
        config.crop[2] > 0 && config.crop[3] > 0 && config.crop[0] + config.crop[2] <= 100 && config.crop[1] + config.crop[3] <= 100)) {
      throw new Error('crop must be [x, y, width, height] in percent of the picture.');
    }
    for (const key of ['name', 'title']) {
      if (config[key] !== undefined && typeof config[key] !== 'string') throw new Error(key + ' must be text.');
    }
    this.config = config;
    // A heading only when there is a title (a rain map speaks for itself).
    this.el.head.hidden = config.title === undefined;
    this.el.name.textContent = config.name ?? '';
    this.el.name.hidden = config.name === undefined;
    this.el.summary.textContent = config.title ?? '';
    this.picture = undefined;
    this.stopPlayer();
    this.restartTimer();
    this.render();
  }

  connectedCallback() {
    this.restartTimer();
    this.picture = undefined;
    this.render();
  }

  disconnectedCallback() {
    clearInterval(this.timer);
    this.timer = undefined;
    this.stopPlayer();
    this.picture = undefined;
  }

  restartTimer() {
    clearInterval(this.timer);
    this.timer = undefined;
    if (!this.isConnected || !this.config) return;
    this.timer = setInterval(() => this.render(), 30e3);
  }

  show(what) {
    this.el.img.hidden = what !== 'img';
    this.el.canvas.hidden = what !== 'canvas';
    this.el.empty.hidden = what !== 'empty';
    if (what !== 'canvas') this.el.time.hidden = this.el.bar.hidden = true;
  }

  stopPlayer() {
    clearTimeout(this.playTimer);
    this.playTimer = undefined;
    this.player = undefined;
    this.loading = (this.loading ?? 0) + 1;
  }

  render() {
    if (!this.config) return;
    // The same URL within one refresh period, a new one after it (so the browser can't hand back an old loop).
    const period = Math.floor(Date.now() / ((this.config.refresh ?? 300) * 1000));
    const picture = this.config.url + (this.config.url.includes('?') ? '&' : '?') + '_=' + period;
    if (picture === this.picture || !this.isConnected) return;
    this.picture = picture;
    if (/[?&]extension=gif\b|\.gif(\?|$)/i.test(this.config.url)) this.loadPlayer(picture);
    else this.el.img.src = picture;
  }

  // Fetch and unpack the loop, then play it; the plain GIF stays (or comes) up if that fails.
  async loadPlayer(url) {
    const ticket = (this.loading = (this.loading ?? 0) + 1);
    try {
      const response = await fetch(url, {mode: 'cors', credentials: 'omit'});
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const bytes = new Uint8Array(await response.arrayBuffer());
      if (ticket !== this.loading) return;
      const width = bytes[6] | (bytes[7] << 8), height = bytes[8] | (bytes[9] << 8);
      const c = this.config.crop ?? [0, 0, 100, 100];
      const crop = [Math.round(c[0] / 100 * width), Math.round(c[1] / 100 * height), Math.round(c[2] / 100 * width), Math.round(c[3] / 100 * height)]
        .map((v, i) => Math.max(1, Math.min(v, i % 2 ? height : width)));
      crop[2] = Math.min(crop[2], width - crop[0]);
      crop[3] = Math.min(crop[3], height - crop[1]);
      // A breather after every few frames keeps the page smooth while the loop unpacks.
      const gif = await gifFrames(bytes, crop, i => (i % 4 === 3 ? new Promise(r => setTimeout(r)) : undefined));
      if (ticket !== this.loading || !gif.frames.length) return;
      // Buienradar's file name holds the first frame's time (UTC), e.g. .../202612030830__550x512_..._run....gif.
      const stamp = /\/(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})__/.exec(response.url);
      const params = new URL(url, location.href).searchParams;
      const step = 5 * (Number(params.get('skip') ?? 0) + 1) * 60e3;
      const start = stamp && !Number(params.get('history') ?? 0)
        ? Date.UTC(+stamp[1], +stamp[2] - 1, +stamp[3], +stamp[4], +stamp[5]) : undefined;
      this.startPlayer(gif, start, step, ticket);
    } catch (error) {
      if (ticket !== this.loading) return;
      this.player = undefined;
      this.el.img.src = url;
    }
  }

  startPlayer(gif, start, step, ticket) {
    clearTimeout(this.playTimer);
    const canvas = this.el.canvas;
    canvas.width = gif.cw;
    canvas.height = gif.ch;
    const context = canvas.getContext('2d');
    const images = gif.frames.map(f => new ImageData(f.rgba, gif.cw, gif.ch));
    this.player = {images, start, step};
    this.el.pic.style.aspectRatio = gif.cw + ' / ' + gif.ch;
    this.show('canvas');
    this.el.bar.hidden = false;
    this.el.time.hidden = start === undefined;
    const last = images.length - 1;
    const frameMs = this.config.frame_ms ?? 150, holdMs = this.config.hold_ms ?? 1500;
    const time = t => new Date(t).toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit'});
    let i = 0;
    const tick = () => {
      if (ticket !== this.loading || !this.isConnected) return;
      // Not on screen (a closed pop-up keeps its cards): look again in a second, draw nothing.
      if (!canvas.getClientRects().length) { this.playTimer = setTimeout(tick, 1000); return; }
      context.putImageData(images[i], 0, 0);
      if (start !== undefined) this.el.time.textContent = i === 0 ? 'Nu' : time(start + i * step);
      this.el.fill.style.transform = 'scaleX(' + (last ? i / last : 1).toFixed(3) + ')';
      const delay = i === last ? holdMs : i === 0 ? Math.max(frameMs, 700) : frameMs;
      i = i === last ? 0 : i + 1;
      this.playTimer = setTimeout(tick, delay);
    };
    tick();
  }

  getCardSize() { return 4; }
}

if (!customElements.get('house-radar-card')) customElements.define('house-radar-card', HouseRadarCard);

// Weather now and the forecast, always in Dutch: HA's own weather card speaks the language of the screen,
// and the wall panel's is English. Forecasts come from weather/subscribe_forecast.
const WIND_DIRECTIONS = ['N', 'NO', 'O', 'ZO', 'Z', 'ZW', 'W', 'NW'];
const TO_KMH = {'km/h': 1, 'm/s': 3.6, mph: 1.609344, kn: 1.852, 'ft/s': 1.09728};

class HouseWeatherCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.forecasts = {};
    this.subs = [];
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}ha-card{padding:14px 16px;height:100%;box-sizing:border-box}' +
      '.now{display:flex;align-items:center;gap:12px}.what{flex:1;min-width:0;display:flex;flex-direction:column}' +
      '.label{font-size:14px;color:var(--secondary-text-color)}.cond{font-size:21px;font-weight:500;line-height:27px}' +
      '.details{font-size:14px;color:var(--secondary-text-color)}.temp{font-size:32px;font-weight:400;white-space:nowrap}' +
      '.big{width:76px;height:76px;margin:-6px -4px;flex:none}.big.mdi{width:58px;height:58px;margin:3px 5px}' +
      '.section+.section,.now+.section{margin-top:12px;padding-top:12px;border-top:1px solid rgba(127,127,127,.22)}' +
      '.section .label{display:block;margin-bottom:4px}' +
      '.strip{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));text-align:center}' +
      '.slot{display:flex;flex-direction:column;align-items:center;min-width:0}' +
      '.when{font-size:14px;color:var(--secondary-text-color);white-space:nowrap}' +
      '.small{width:54px;height:54px;margin:-4px 0}.small.mdi{width:38px;height:38px;margin:4px 0}' +
      '.t{font-size:17px;font-weight:500}.low{font-size:15px;color:var(--secondary-text-color)}' +
      '.rain{font-size:13px;color:#64b5f6;min-height:17px;white-space:nowrap}' +
      'ha-icon.mdi{display:flex;--mdc-icon-size:100%}img{display:block}' +
      // The line icons are nearly white: on a light theme a thin dark edge keeps them visible. Not on a dark theme:
      // a shadow on a moving picture is drawn again for every frame (14 of them took 120 ms per frame on the wall panel).
      ':host(.light) img.big,:host(.light) img.small{filter:drop-shadow(0 0 .7px rgba(0,0,0,.75)) drop-shadow(0 1px 1.5px rgba(0,0,0,.3))}' +
      '.empty{padding:12px 0;text-align:center;color:var(--secondary-text-color)}' +
      '</style><ha-card></ha-card>';
    this.card = this.shadowRoot.querySelector('ha-card');
  }

  setConfig(config) {
    const weather = /^weather\.[a-z0-9_]+$/;
    if (!weather.test(config?.entity ?? '')) throw new Error('Set a weather entity, e.g. weather.buienradar.');
    if (config.forecast_entity !== undefined && !weather.test(config.forecast_entity)) throw new Error('forecast_entity must be a weather entity.');
    for (const [key, max] of [['hourly', 24], ['daily', 10]]) {
      if (config[key] !== undefined && !(Number.isInteger(config[key]) && config[key] >= 0 && config[key] <= max)) {
        throw new Error(key + ' must be a whole number from 0 to ' + max + '.');
      }
    }
    if (config.current !== undefined && typeof config.current !== 'boolean') throw new Error('current must be true or false.');
    if (config.name !== undefined && typeof config.name !== 'string') throw new Error('name must be text.');
    if (config.icons !== undefined && !(typeof config.icons === 'string' && /^(\/|https?:\/\/)\S+$/.test(config.icons))) {
      throw new Error('icons must be a folder URL, e.g. /local/house/world/weather/meteocons-line.');
    }
    this.config = config;
    this.forecasts = {};
    this.unsubscribe();
    this.subscribe();
    this.key = undefined;
    this.render();
  }

  set hass(hass) {
    this.hass_ = hass;
    this.classList.toggle('light', hass?.themes?.darkMode === false);
    this.subscribe();
    this.render();
  }

  connectedCallback() {
    this.subscribe();
    this.key = undefined;
    this.render();
  }

  disconnectedCallback() {
    this.unsubscribe();
  }

  subscribe() {
    const connection = this.hass_?.connection;
    if (!this.isConnected || !this.config || !connection || this.subs.length) return;
    const entity = this.config.forecast_entity ?? this.config.entity;
    for (const type of ['hourly', 'daily']) {
      if (!(this.config[type] > 0)) continue;
      const sub = connection.subscribeMessage(message => {
        this.forecasts[type] = Array.isArray(message?.forecast) ? message.forecast : [];
        this.key = undefined;
        this.render();
      }, {type: 'weather/subscribe_forecast', entity_id: entity, forecast_type: type});
      sub.catch(() => {
        this.forecasts[type] = null;
        this.key = undefined;
        this.render();
      });
      this.subs.push(sub);
    }
  }

  unsubscribe() {
    for (const sub of this.subs) sub.then(stop => stop()).catch(() => {});
    this.subs = [];
  }

  static esc(text) { return String(text).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'); }
  static num(n, digits = 0) {
    return new Intl.NumberFormat('nl-NL', {minimumFractionDigits: digits, maximumFractionDigits: digits}).format(digits ? n : Math.round(n) + 0);
  }

  // Night for a moment in the next day: between the coming sunset and sunrise (sun.sun gives the next of each).
  isNight(time) {
    const sun = this.hass_.states['sun.sun']?.attributes;
    const rise = Date.parse(sun?.next_rising ?? ''), set = Date.parse(sun?.next_setting ?? '');
    if (!Number.isFinite(rise) || !Number.isFinite(set)) return false;
    return set < rise ? time >= set && time < rise : time < rise || time >= set;
  }

  icon(condition, night, size) {
    const file = this.config.icons ? meteocon(condition, night) : undefined;
    if (file) {
      const src = this.config.icons.replace(/\/+$/, '') + '/' + file + '.svg?v=' + WEATHER_ICONS_VERSION;
      return '<img class="' + size + '" alt="" src="' + HouseWeatherCard.esc(src) + '" data-c="' + HouseWeatherCard.esc(condition) +
        '" data-n="' + (night ? 1 : 0) + '">';
    }
    const icon = weatherIcon(condition, night);
    icon.className = size + ' mdi';
    return icon.outerHTML;
  }

  rain(mm) {
    return Number.isFinite(mm) && mm >= 0.1 ? HouseWeatherCard.num(mm, 1) + ' mm' : '';
  }

  render() {
    if (!this.config || !this.hass_) return;
    const states = this.hass_.states;
    const now = states[this.config.entity];
    const sun = states['sun.sun'];
    // Re-drawn when the weather or the sun changes, when a forecast arrives, and every minute.
    const key = [now?.last_updated, sun?.state, sun?.attributes?.next_rising, Math.floor(Date.now() / 60000)].join('|');
    if (key === this.key) return;
    this.key = key;
    const esc = HouseWeatherCard.esc, num = HouseWeatherCard.num;
    let html = '';
    if (this.config.current !== false) {
      const condition = now?.state;
      if (!condition || condition === 'unknown' || condition === 'unavailable') {
        html += '<div class="empty">Geen weergegevens</div>';
      } else {
        const a = now.attributes ?? {};
        const details = [];
        if (Number.isFinite(a.apparent_temperature)) details.push('Voelt als ' + num(a.apparent_temperature) + '°');
        const kmh = Number.isFinite(a.wind_speed) ? a.wind_speed * (TO_KMH[a.wind_speed_unit] ?? 1) : NaN;
        if (Number.isFinite(kmh)) {
          const bft = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118].filter(limit => kmh >= limit).length;
          const direction = Number.isFinite(a.wind_bearing) ? ' ' + WIND_DIRECTIONS[Math.round(a.wind_bearing / 45) % 8] : '';
          details.push(bft ? 'Wind ' + bft + ' Bft' + direction : 'Windstil');
        }
        if (Number.isFinite(a.humidity)) details.push('Vocht ' + Math.round(a.humidity) + '%');
        const temp = Number.isFinite(a.temperature) ? num(a.temperature, 1) + ' ' + esc(a.temperature_unit ?? '°C') : '';
        html += '<div class="now">' + this.icon(condition, sun?.state === 'below_horizon', 'big') +
          '<div class="what"><span class="label">' + esc(this.config.name ?? 'Nu') + '</span>' +
          '<span class="cond">' + esc(WEATHER_NAMES[condition] ?? condition) + '</span>' +
          '<span class="details">' + details.join(' · ') + '</span></div><div class="temp">' + temp + '</div></div>';
      }
    }
    const time = d => d.toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit'});
    const today = new Date();
    const dayKey = d => d.getFullYear() + '-' + d.getMonth() + '-' + d.getDate();
    const tomorrow = new Date(+today + 864e5);
    const dayName = d => {
      if (dayKey(d) === dayKey(today)) return 'Vandaag';
      if (dayKey(d) === dayKey(tomorrow)) return 'Morgen';
      const name = d.toLocaleDateString('nl-NL', {weekday: 'short'});
      return name.charAt(0).toUpperCase() + name.slice(1);
    };
    for (const [type, label] of [['hourly', 'Komende uren'], ['daily', 'Komende dagen']]) {
      const count = this.config[type] ?? 0;
      if (!count) continue;
      html += '<div class="section"><span class="label">' + label + '</span>';
      const list = this.forecasts[type];
      if (list === undefined) html += '<div class="empty">Verwachting laden</div>';
      else if (!list?.length) html += '<div class="empty">Geen verwachting</div>';
      else {
        const startOfToday = new Date(today).setHours(0, 0, 0, 0);
        const items = list.filter(f => {
          const t = Date.parse(f.datetime);
          return type === 'hourly' ? t >= Date.now() - 30 * 60e3 : t >= startOfToday;
        }).slice(0, count);
        html += '<div class="strip" style="--n:' + count + '">' + items.map(f => {
          const t = new Date(f.datetime);
          const hourly = type === 'hourly';
          const night = hourly && (f.condition === 'clear-night' || this.isNight(+t));
          return '<div class="slot"><span class="when">' + (hourly ? time(t) : dayName(t)) + '</span>' +
            this.icon(f.condition, night, 'small') +
            '<span class="t">' + (Number.isFinite(f.temperature) ? num(f.temperature) + '°' : '') + '</span>' +
            (hourly ? '' : '<span class="low">' + (Number.isFinite(f.templow) ? num(f.templow) + '°' : '') + '</span>') +
            '<span class="rain">' + this.rain(f.precipitation) + '</span></div>';
        }).join('') + '</div>';
      }
      html += '</div>';
    }
    // Nothing new to show: the pictures stay as they are (new ones would start their movement again).
    if (html === this.html) return;
    this.html = html;
    this.card.innerHTML = html;
    // An icon that can't be loaded becomes HA's own one.
    for (const img of this.card.querySelectorAll('img[data-c]')) {
      img.addEventListener('error', () => {
        const icon = weatherIcon(img.dataset.c, img.dataset.n === '1');
        icon.className = img.className + ' mdi';
        img.replaceWith(icon);
      }, {once: true});
    }
  }

  getCardSize() { return 3; }
}

if (!customElements.get('house-weather-card')) customElements.define('house-weather-card', HouseWeatherCard);

// A chart of today's daylight only. apexcharts-card takes a fixed time window; this card wraps one and sets its window
// (span and graph_span) from sun.sun: from the hour of sunrise to the hour after sunset, so a winter day isn't two
// thirds night. `card` is the chart's own configuration, `margin` (minutes, default 0) widens the window.
// `refresh` (seconds): apexcharts-card redraws the whole chart on every state change of its entities, a few times per
// minute for a power sensor, also when it shows 5-minute figures that didn't change. With refresh the chart gets the
// states at most once per that many seconds, and only while HA hands them over (not while its page is hidden).
class HouseDaylightCard extends HTMLElement {
  constructor() {
    super();
    // A card that loads later (apexcharts-card) asks for a rebuild: do that here, not the whole section.
    this.addEventListener('ll-rebuild', event => {
      if (event.target === this) return;
      event.stopPropagation();
      this.windowKey = undefined;
      this.build();
    });
  }

  setConfig(config) {
    if (!config?.card || typeof config.card !== 'object' || !config.card.type) throw new Error('card must be a card configuration with a type.');
    if (config.margin !== undefined && !(typeof config.margin === 'number' && config.margin >= 0)) throw new Error('margin must be a number of minutes (0 or more).');
    if (config.refresh !== undefined && !(typeof config.refresh === 'number' && config.refresh > 0)) throw new Error('refresh must be a number of seconds.');
    this.config_ = config;
    this.windowKey = undefined;
    if (this.hass_) this.build();
  }

  connectedCallback() { this.style.display = 'block'; }

  set hass(hass) {
    this.hass_ = hass;
    const every = this.config_?.refresh;
    const now = Date.now();
    if (this.card_ && (!every || now - (this.fedAt ?? 0) >= every * 1000)) {
      this.fedAt = now;
      this.card_.hass = hass;
    }
    // The window moves when the sun rises or sets (sun.sun changes) and at midnight.
    const sun = hass.states['sun.sun'];
    const day = new Date().getDate();
    if (sun !== this.sun_ || day !== this.day_ || this.windowKey === undefined) {
      this.sun_ = sun;
      this.day_ = day;
      this.build();
    }
  }

  // Minutes after midnight, on whole hours. sun.sun only tells the next rise and set; those shift a minute or two per
  // day, so their time of day is today's, near enough.
  daylight() {
    const sun = this.hass_?.states['sun.sun']?.attributes;
    const minutes = iso => { const d = new Date(iso); return Number.isNaN(d.getTime()) ? undefined : d.getHours() * 60 + d.getMinutes(); };
    const rise = minutes(sun?.next_rising), set = minutes(sun?.next_setting), margin = this.config_.margin ?? 0;
    if (rise === undefined || set === undefined || set <= rise) return undefined;
    const from = Math.max(0, Math.floor((rise - margin) / 60) * 60);
    const to = Math.min(1440, Math.ceil((set + margin) / 60) * 60);
    return {from, span: to - from};
  }

  async build() {
    if (!this.config_ || !this.hass_) return;
    const day = this.daylight();
    const key = day ? day.from + '+' + day.span : 'card';
    if (key === this.windowKey) return;
    this.windowKey = key;
    const config = {...this.config_.card};
    if (day) {
      config.graph_span = day.span + 'min';
      config.span = day.from > 0 ? {start: 'day', offset: '+' + day.from + 'min'} : {start: 'day'};
    }
    let helpers;
    try { helpers = await window.loadCardHelpers?.(); } catch { helpers = undefined; }
    if (!helpers || key !== this.windowKey) return;
    const card = helpers.createCardElement(config);
    if (this.hass_) card.hass = this.hass_;
    this.fedAt = Date.now();
    this.card_ = card;
    this.replaceChildren(card);
  }

  getCardSize() { return this.card_?.getCardSize?.() ?? 4; }
  getGridOptions() { return this.card_?.getGridOptions?.() ?? {columns: 'full'}; }
}

if (!customElements.get('house-daylight-card')) customElements.define('house-daylight-card', HouseDaylightCard);

// A chart with a second figure in its top right corner, in the style of the chart's own header (label on the title's
// line, a big value, a small note). `card` is the chart's configuration (house-daylight-card is fine too), `corner` a
// Home Assistant template that gives a dict: {'label': .., 'value': .., 'unit': .., 'note': .., 'color': ..}.
// It draws the corner itself, over the chart. Styling the chart's own header with card-mod showed nothing whenever
// card-mod loaded after the chart, and depended on the chart card's internals.
class HouseCornerCard extends HTMLElement {
  constructor() {
    super();
    // A card that loads later (apexcharts-card) asks for a rebuild: do that here, not the whole section.
    this.addEventListener('ll-rebuild', event => {
      if (event.target === this) return;
      event.stopPropagation();
      this.build();
    });
  }

  setConfig(config) {
    if (!config?.card || typeof config.card !== 'object' || !config.card.type) throw new Error('card must be a card configuration with a type.');
    if (typeof config.corner !== 'string') throw new Error('corner must be a template.');
    this.config_ = config;
    this.unsubscribe();
    if (this.hass_) { this.build(); this.subscribe(); }
  }

  set hass(hass) {
    const first = !this.hass_;
    this.hass_ = hass;
    if (this.card_) this.card_.hass = hass;
    if (first && this.config_) this.build();
    this.subscribe();
  }

  set layout(layout) { this.layout_ = layout; if (this.card_) this.card_.layout = layout; }
  get layout() { return this.layout_; }

  connectedCallback() {
    this.style.cssText = 'display: block; position: relative; height: 100%;';
    this.subscribe();
  }

  disconnectedCallback() { this.unsubscribe(); }

  subscribe() {
    if (this.stop_ || !this.isConnected || !this.hass_ || !this.config_) return;
    const stop = this.stop_ = this.hass_.connection.subscribeMessage(
      message => { if (this.stop_ === stop && message.result && typeof message.result === 'object') this.draw(message.result); },
      {type: 'render_template', template: this.config_.corner});
    // A refused subscription is tried again with the next state update.
    stop.catch(() => { if (this.stop_ === stop) this.stop_ = undefined; });
  }

  unsubscribe() {
    const stop = this.stop_;
    this.stop_ = undefined;
    stop?.then(end => end()).catch(() => {});
  }

  draw({label, value, unit, note, color}) {
    if (!this.corner_) {
      this.corner_ = document.createElement('div');
      this.corner_.style.cssText = 'position: absolute; top: 9px; right: 17px; z-index: 1; text-align: right; pointer-events: none; white-space: nowrap;';
      const line = css => { const el = document.createElement('div'); el.style.cssText = css; this.corner_.append(el); return el; };
      this.label_ = line('font-size: var(--ha-heading-card-title-font-size, var(--ha-font-size-l, 16px)); font-weight: var(--ha-heading-card-title-font-weight, var(--ha-font-weight-normal, 400)); letter-spacing: 0.1px; line-height: var(--ha-heading-card-title-line-height, var(--ha-line-height-normal, 1.6)); padding-bottom: 5px; color: var(--ha-heading-card-title-color, var(--primary-text-color));');
      const row = line('color: var(--primary-text-color);');
      this.value_ = document.createElement('span');
      this.value_.style.cssText = 'font-size: 1.8em; font-weight: 500;';
      this.unit_ = document.createElement('span');
      this.unit_.style.cssText = 'opacity: 0.8;';
      row.append(this.value_, this.unit_);
      this.note_ = line('font-size: 0.8em; font-weight: 300; color: var(--primary-text-color);');
      this.append(this.corner_);
    }
    this.label_.textContent = label ?? '';
    this.value_.textContent = value ?? '';
    this.value_.style.color = color ?? '';
    this.unit_.textContent = unit ?? '';
    this.note_.textContent = note ?? '';
  }

  async build() {
    const config = this.config_;
    let helpers;
    try { helpers = await window.loadCardHelpers?.(); } catch { helpers = undefined; }
    if (!helpers || config !== this.config_) return;
    const card = helpers.createCardElement(config.card);
    if (this.layout_ !== undefined) card.layout = this.layout_;
    card.hass = this.hass_;
    if (this.card_) this.card_.replaceWith(card); else this.prepend(card);
    this.card_ = card;
  }

  getCardSize() { return this.card_?.getCardSize?.() ?? 4; }
  getGridOptions() { return this.card_?.getGridOptions?.() ?? {columns: 'full'}; }
}

if (!customElements.get('house-corner-card')) customElements.define('house-corner-card', HouseCornerCard);

// One room on the heating page: its climate devices side by side, each with an icon, a name, the state and big
// - and + buttons for the target (the wall panel is a touch screen). A tap on the name opens HA's own dialog.
// A device with `on_mode` (an air conditioner, an infrared panel) is switched with its icon: off, or on in that mode.
// Changing its target while it is off switches it on in that mode too. The target is sent 1 s after the last tap.
// A radiator (no on_mode) only lights up when it asks for heat. Evohome doesn't report that (no hvac_action) and calls
// every target above its 5° minimum 'heat', so the card compares the target with the room temperature itself.
// devices: [{entity: climate.x, name, icon, on_mode}]
// corner: a round button at the top right for one more sensor in the room, e.g. air quality:
//   {entity, icon, popup (a pop-up of the house camera card, else HA's dialog), levels: [{upto, rgb, badge}, ..., {rgb}],
//    alert: {entity, state (default 'on'), icon, rgb}}. The first level whose upto is above the value gives the colour
//    (and a small badge icon); while the alert entity has its state, its icon and colour take over.
// humidity: a humidity sensor in the room, as a round button with the whole percentage in it. Always the rightmost one, so it
//   lines up between rooms; the corner button moves to its left. A tap opens HA's own dialog with the history.
const CLIMATE_LOOK = {
  heat: {label: 'Verwarmen', rgb: '255,152,0'}, cool: {label: 'Koelen', rgb: '33,150,243'},
  heat_cool: {label: 'Auto', rgb: '76,175,80'}, auto: {label: 'Auto', rgb: '76,175,80'},
  dry: {label: 'Drogen', rgb: '255,193,7'}, fan_only: {label: 'Ventileren', rgb: '0,188,212'},
  off: {label: 'Uit', rgb: '158,158,158'}, idle: {label: 'Inactief', rgb: '158,158,158'},
};
const CLIMATE_MODES = Object.keys(CLIMATE_LOOK).filter(mode => mode !== 'idle');

class HouseClimateCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block;height:100%}' +
      'ha-card{height:100%;box-sizing:border-box;padding:8px;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:8px}' +
      '.dev{display:flex;flex-direction:column;gap:8px;min-width:0}' +
      'ha-card{position:relative}.corner{position:absolute;top:8px;right:8px;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;' +
      'background:rgba(var(--rgb),.2);color:rgb(var(--rgb))}.corner ha-icon{--mdc-icon-size:24px;display:flex}' +
      '.corner .badge{position:absolute;top:-4px;right:-4px;width:18px;height:18px;border-radius:50%;display:grid;place-items:center;' +
      'background:rgb(var(--rgb));color:#fff}.corner .badge[hidden]{display:none}.corner .badge ha-icon{--mdc-icon-size:12px}' +
      '.corner.alert{animation:busy 1s ease-in-out infinite}.has-corner .dev:last-of-type .top{padding-right:48px}' +
      '.corner.humidity{font-size:14px;font-weight:600;letter-spacing:-.2px;font-variant-numeric:tabular-nums;white-space:nowrap}.humidity small{font-size:10px}' +
      '.has-humidity .corner:not(.humidity){right:56px}.has-humidity .dev:last-of-type .top{padding-right:48px}' +
      '.has-corner.has-humidity .dev:last-of-type .top{padding-right:96px}' +
      '.dev+.dev{padding-left:8px;border-left:1px solid rgba(127,127,127,.22)}' +
      'button{font:inherit;color:inherit;border:0;margin:0;padding:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent}' +
      'button:disabled{cursor:default;opacity:.4}' +
      '.top{display:flex;align-items:center;gap:8px;min-width:0;height:40px}' +
      '.icon{flex:none;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;' +
      'background:rgba(var(--rgb),.2);color:rgb(var(--rgb));transition:background .2s,color .2s}' +
      '.off .icon,.idle .icon{background:rgba(127,127,127,.2);color:var(--secondary-text-color)}' +
      '.icon ha-icon{--mdc-icon-size:24px;display:flex}' +
      '.power .icon{box-shadow:inset 0 0 0 1.5px rgba(var(--rgb),.55)}.power.off .icon{box-shadow:inset 0 0 0 1.5px rgba(127,127,127,.45)}' +
      '.busy .icon{animation:busy 1s ease-in-out infinite}@keyframes busy{50%{opacity:.45}}' +
      '.info{flex:1;min-width:0;display:flex;flex-direction:column;align-items:flex-start;text-align:left}' +
      '.name,.state{max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.name{font-size:15px;font-weight:600;line-height:20px}.state{font-size:12px;line-height:16px;color:var(--secondary-text-color)}' +
      '.ctl{display:flex;align-items:center;gap:6px;height:48px}' +
      '.step{flex:none;width:48px;height:48px;border-radius:12px;background:rgba(127,127,127,.16);display:grid;place-items:center}' +
      '.step:active:not(:disabled){background:rgba(var(--rgb),.35)}' +
      '.step ha-icon{--mdc-icon-size:26px;display:flex}' +
      '.wide .step{width:72px}.dev:not(.wide) .ctl{gap:4px}.dev:not(.wide) .step{width:44px}' +
      '.target{flex:1;min-width:0;text-align:center;font-size:21px;font-weight:500;font-variant-numeric:tabular-nums;white-space:nowrap}' +
      '.dev:not(.wide) .target{font-size:19px}' +
      '.off .target{color:var(--secondary-text-color)}.pending .target{color:rgb(var(--rgb))}.off.pending .target,.idle.pending .target{color:var(--primary-text-color)}' +
      '</style><ha-card></ha-card>';
    this.card = this.shadowRoot.querySelector('ha-card');
    this.devices = [];
  }

  setConfig(config) {
    const list = config?.devices;
    if (!Array.isArray(list) || !list.length || list.length > 3) throw new Error('devices must be a list of 1 to 3 climate entities.');
    for (const d of list) {
      if (!/^climate\.[a-z0-9_]+$/.test(d?.entity ?? '')) throw new Error('Every device needs a climate entity, e.g. climate.woonkamer.');
      if (d.on_mode !== undefined && !CLIMATE_MODES.includes(d.on_mode)) throw new Error('on_mode must be one of ' + CLIMATE_MODES.join(', ') + '.');
      for (const key of ['name', 'icon']) if (d[key] !== undefined && typeof d[key] !== 'string') throw new Error(key + ' must be text.');
    }
    const corner = config.corner;
    if (corner !== undefined) {
      if (!/^[a-z_]+\.[a-z0-9_]+$/.test(corner?.entity ?? '')) throw new Error('corner needs an entity.');
      if (corner.levels !== undefined && !(Array.isArray(corner.levels) && corner.levels.every(l => typeof l?.rgb === 'string'))) {
        throw new Error('corner.levels must be a list of {upto, rgb, badge}.');
      }
      if (corner.alert !== undefined && !/^[a-z_]+\.[a-z0-9_]+$/.test(corner.alert?.entity ?? '')) throw new Error('corner.alert needs an entity.');
    }
    const humidity = config.humidity;
    if (humidity !== undefined && !/^sensor\.[a-z0-9_]+$/.test(humidity)) throw new Error('humidity must be a sensor, e.g. sensor.badkamer_humidity.');
    for (const d of this.devices) clearTimeout(d.timer);
    this.config = config;
    this.card.replaceChildren();
    this.devices = list.map(conf => this.build(conf, list.length === 1));
    this.corner = corner ? this.buildCorner(corner) : null;
    this.card.classList.toggle('has-corner', Boolean(corner));
    this.humidity = humidity ? this.buildHumidity(humidity) : null;
    this.card.classList.toggle('has-humidity', Boolean(humidity));
    if (this.hass_) this.render();
  }

  build(conf, wide) {
    const el = document.createElement('div');
    el.className = 'dev' + (wide ? ' wide' : '') + (conf.on_mode ? ' power' : '');
    el.innerHTML = '<div class="top"><button type="button" class="icon"><ha-icon></ha-icon></button>' +
      '<button type="button" class="info"><span class="name"></span><span class="state"></span></button></div>' +
      '<div class="ctl"><button type="button" class="step" aria-label="Lager"><ha-icon icon="mdi:minus"></ha-icon></button>' +
      '<span class="target"></span><button type="button" class="step" aria-label="Hoger"><ha-icon icon="mdi:plus"></ha-icon></button></div>';
    const $ = s => el.querySelector(s);
    const [minus, plus] = el.querySelectorAll('.step');
    const d = {conf, el, icon: $('.icon'), iconEl: $('.icon ha-icon'), info: $('.info'), name: $('.name'), state: $('.state'), target: $('.target'), minus, plus, key: undefined};
    d.iconEl.setAttribute('icon', conf.icon ?? 'mdi:thermostat');
    d.icon.setAttribute('aria-label', conf.on_mode ? 'Aan of uit' : 'Details');
    d.icon.addEventListener('click', () => (conf.on_mode ? this.toggle(d) : this.moreInfo(d)));
    d.info.addEventListener('click', () => this.moreInfo(d));
    minus.addEventListener('click', () => this.step(d, -1));
    plus.addEventListener('click', () => this.step(d, 1));
    this.card.append(el);
    return d;
  }

  set hass(hass) {
    this.hass_ = hass;
    this.render();
  }

  render() {
    if (!this.hass_) return;
    for (const d of this.devices) this.renderDevice(d);
    if (this.corner) this.renderCorner();
    if (this.humidity) this.renderHumidity();
  }

  buildHumidity(entity) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'corner humidity';
    button.innerHTML = '<span><span class="pct"></span><small>%</small></span>';
    button.addEventListener('click', () => {
      this.dispatchEvent(new CustomEvent('hass-more-info', {detail: {entityId: entity}, bubbles: true, composed: true}));
    });
    this.card.append(button);
    return {entity, button, value: button.querySelector('.pct'), unit: button.querySelector('small'), key: undefined};
  }

  renderHumidity() {
    const h = this.humidity;
    const value = Number(this.hass_.states[h.entity]?.state);
    const text = Number.isFinite(value) ? String(Math.round(value)) : '-';
    if (text === h.key) return;
    h.key = text;
    h.value.textContent = text;
    h.unit.hidden = text === '-';
    h.button.style.setProperty('--rgb', text === '-' ? '158,158,158' : '3,169,244');
    h.button.setAttribute('aria-label', 'Luchtvochtigheid ' + (text === '-' ? 'niet beschikbaar' : text + '%'));
  }

  buildCorner(conf) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'corner';
    button.innerHTML = '<ha-icon></ha-icon><span class="badge" hidden><ha-icon></ha-icon></span>';
    button.addEventListener('click', () => {
      // A pop-up of the house camera card opens through its fire-dom-event listener.
      if (conf.popup) this.dispatchEvent(new CustomEvent('ll-custom', {detail: {huis_popup: conf.popup}, bubbles: true, composed: true}));
      else this.dispatchEvent(new CustomEvent('hass-more-info', {detail: {entityId: conf.entity}, bubbles: true, composed: true}));
    });
    this.card.append(button);
    const [icon, badgeIcon] = button.querySelectorAll('ha-icon');
    return {conf, button, icon, badge: button.querySelector('.badge'), badgeIcon, key: undefined};
  }

  renderCorner() {
    const c = this.corner, conf = c.conf, states = this.hass_.states;
    const value = Number(states[conf.entity]?.state);
    const alertOn = conf.alert && states[conf.alert.entity]?.state === (conf.alert.state ?? 'on');
    const key = [value, alertOn].join('|');
    if (key === c.key) return;
    c.key = key;
    const levels = conf.levels ?? [];
    const level = Number.isFinite(value) ? levels.find(l => !Number.isFinite(l.upto) || value <= l.upto) : undefined;
    const rgb = alertOn ? conf.alert.rgb ?? '244,67,54' : level?.rgb ?? '158,158,158';
    c.button.style.setProperty('--rgb', rgb);
    c.button.classList.toggle('alert', Boolean(alertOn));
    c.icon.setAttribute('icon', alertOn ? conf.alert.icon ?? 'mdi:alert' : conf.icon ?? 'mdi:information-outline');
    const badge = alertOn ? undefined : level?.badge;
    c.badge.hidden = !badge;
    if (badge) c.badgeIcon.setAttribute('icon', badge);
    c.button.setAttribute('aria-label', (alertOn ? 'Alarm' : 'Details') + (Number.isFinite(value) ? ' (' + value + ')' : ''));
  }

  renderDevice(d) {
    const s = this.hass_.states[d.conf.entity];
    const a = s?.attributes ?? {};
    // A sent target counts as done once the entity shows it (or after 8 s).
    if (d.pending !== undefined && !d.timer && (a.temperature === d.pending || Date.now() - d.sentAt > 8000)) d.pending = undefined;
    if (d.busy && (s?.state !== d.busy.from || Date.now() - d.busy.at > 8000)) d.busy = undefined;
    const key = [s?.state, a.temperature, a.current_temperature, a.hvac_action, d.pending, Boolean(d.busy), a.friendly_name].join('|');
    if (key === d.key) return;
    d.key = key;
    const unavailable = !s || s.state === 'unavailable' || s.state === 'unknown';
    const target = d.pending ?? a.temperature;
    const idle = !unavailable && this.idle(d, s, target);
    const look = idle ? CLIMATE_LOOK.idle : CLIMATE_LOOK[s?.state] ?? CLIMATE_LOOK.heat;
    d.el.classList.toggle('off', unavailable || s.state === 'off');
    d.el.classList.toggle('idle', idle);
    d.el.classList.toggle('pending', d.pending !== undefined);
    d.el.classList.toggle('busy', Boolean(d.busy));
    d.el.style.setProperty('--rgb', look.rgb);
    d.name.textContent = d.conf.name ?? a.friendly_name ?? d.conf.entity;
    const current = Number.isFinite(a.current_temperature) ? ' · ' + this.format(a.current_temperature, 1) + '°' : '';
    d.state.textContent = unavailable ? 'Niet beschikbaar' : look.label + current;
    d.target.textContent = Number.isFinite(target) ? this.format(target, this.digits(a)) + '°' : '-';
    for (const button of [d.minus, d.plus]) button.disabled = unavailable || !Number.isFinite(target);
    d.icon.disabled = unavailable && Boolean(d.conf.on_mode);
  }

  // On, but not asking for heat. Without a target or a room temperature there is nothing to compare: then it counts as heating.
  idle(d, s, target) {
    if (d.conf.on_mode || s.state !== 'heat') return false;
    const {hvac_action, current_temperature: current} = s.attributes;
    if (hvac_action) return hvac_action !== 'heating' && hvac_action !== 'preheating';
    return Number.isFinite(target) && Number.isFinite(current) && target <= current;
  }

  digits(a) { return (a.target_temp_step ?? 0.5) < 1 ? 1 : 0; }
  format(n, digits) { return new Intl.NumberFormat('nl-NL', {minimumFractionDigits: digits, maximumFractionDigits: digits}).format(n); }

  step(d, direction) {
    const s = this.hass_?.states[d.conf.entity];
    const a = s?.attributes ?? {};
    const base = d.pending ?? a.temperature;
    if (!Number.isFinite(base)) return;
    const step = a.target_temp_step ?? 0.5;
    const min = a.min_temp ?? 5, max = a.max_temp ?? 35;
    const next = Math.min(max, Math.max(min, Math.round((base + direction * step) / step) * step));
    d.pending = Math.round(next * 10) / 10;
    clearTimeout(d.timer);
    d.timer = setTimeout(() => this.send(d), 1000);
    d.key = undefined;
    this.renderDevice(d);
  }

  send(d) {
    d.timer = undefined;
    const s = this.hass_?.states[d.conf.entity];
    if (d.pending === undefined || !s) return;
    const entity_id = d.conf.entity, temperature = d.pending;
    d.sentAt = Date.now();
    // Off with an on_mode: the new target switches it on in that mode. That goes as its own call first: hvac_mode
    // inside set_temperature is left to the integration, and some ignore it (the infrared panel does).
    const on = s.state === 'off' && d.conf.on_mode
      ? Promise.resolve(this.hass_.callService('climate', 'set_hvac_mode', {entity_id, hvac_mode: d.conf.on_mode})) : Promise.resolve();
    on.then(() => this.hass_.callService('climate', 'set_temperature', {entity_id, temperature}))
      .catch(() => { d.pending = undefined; d.key = undefined; this.render(); });
    d.key = undefined;
    this.renderDevice(d);
  }

  toggle(d) {
    const s = this.hass_?.states[d.conf.entity];
    if (!s || s.state === 'unavailable' || s.state === 'unknown') return;
    const mode = s.state === 'off' ? d.conf.on_mode : 'off';
    d.busy = {from: s.state, at: Date.now()};
    d.key = undefined;
    this.renderDevice(d);
    setTimeout(() => { d.key = undefined; this.render(); }, 8100);
    Promise.resolve(this.hass_.callService('climate', 'set_hvac_mode', {entity_id: d.conf.entity, hvac_mode: mode}))
      .catch(() => { d.busy = undefined; d.key = undefined; this.render(); });
  }

  moreInfo(d) {
    this.dispatchEvent(new CustomEvent('hass-more-info', {detail: {entityId: d.conf.entity}, bubbles: true, composed: true}));
  }

  disconnectedCallback() {
    // A target still waiting goes out now, not lost.
    for (const d of this.devices) if (d.timer) { clearTimeout(d.timer); this.send(d); }
  }

  getCardSize() { return 2; }
  getGridOptions() { return {columns: 12, rows: 'auto', min_columns: 6}; }
}

if (!customElements.get('house-climate-card')) customElements.define('house-climate-card', HouseClimateCard);


// Search Spotify for songs, artists and albums (through the Huis Spotify integration, websocket huis_spotify/search) and
// play a result in the living room (script.muziek_woonkamer: artists shuffled, albums in order, a song starts its song
// radio through huis_spotify/radio, or plays on its own when there is no radio). Meant for a pop-up of the house camera card: after a tap it closes that pop-up.
// Options: script (default script.muziek_woonkamer), limit (per kind, 1-10, default 6), placeholder.
class HouseSpotifySearchCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}ha-card{padding:12px;box-sizing:border-box}' +
      '.field{display:flex;align-items:center;gap:8px;height:52px;padding:0 6px 0 14px;border-radius:26px;background:rgba(127,127,127,.16)}' +
      '.field ha-icon{--mdc-icon-size:24px;color:var(--secondary-text-color);display:flex}' +
      'input{flex:1;min-width:0;height:100%;border:0;outline:0;background:none;color:var(--primary-text-color);font:400 18px/1 var(--ha-font-family-body,Roboto,sans-serif)}' +
      'input::placeholder{color:var(--secondary-text-color)}' +
      'input::-webkit-search-cancel-button,input::-webkit-search-decoration{-webkit-appearance:none;appearance:none;display:none}' +
      'button{font:inherit;color:inherit;border:0;margin:0;padding:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent}' +
      '.clear{width:40px;height:40px;border-radius:50%;display:grid;place-items:center}.clear[hidden]{display:none}' +
      '.status{padding:14px 4px 2px;color:var(--secondary-text-color);font-size:14px}.status:empty{display:none}' +
      '.kind{margin-top:14px}.kind[hidden]{display:none}.label{font-size:14px;font-weight:500;color:var(--secondary-text-color);margin:0 2px 6px}' +
      '.row{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}' +
      '.item{display:flex;flex-direction:column;gap:4px;text-align:left;min-width:0}' +
      '.pic{position:relative;width:100%;aspect-ratio:1;border-radius:8px;overflow:hidden;background:rgba(127,127,127,.2);display:grid;place-items:center}' +
      '.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.pic ha-icon{--mdc-icon-size:36px;color:var(--secondary-text-color)}' +
      '.artist .pic{border-radius:50%}' +
      '.item.playing .pic::after{content:"";position:absolute;inset:0;background:rgba(0,0,0,.55) url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 24 24%27%3E%3Cpath fill=%27%231db954%27 d=%27M8 5.14v14l11-7z%27/%3E%3C/svg%3E") center/44% no-repeat}' +
      '.name{font-size:13px;font-weight:500;line-height:16px;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}' +
      '.detail{font-size:12px;line-height:15px;color:var(--secondary-text-color);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '</style><ha-card><div class="field"><ha-icon icon="mdi:magnify"></ha-icon>' +
      '<input type="search" enterkeyhint="search" autocomplete="off" autocorrect="off" spellcheck="false">' +
      '<button type="button" class="clear" aria-label="Wissen" hidden><ha-icon icon="mdi:close"></ha-icon></button></div>' +
      '<div class="status"></div><div class="kinds"></div></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.input = $('input');
    this.clear = $('.clear');
    this.status = $('.status');
    this.kinds = $('.kinds');
    this.input.addEventListener('input', () => this.typed());
    this.input.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); this.search(true); this.input.blur(); } });
    this.clear.addEventListener('click', () => { this.input.value = ''; this.typed(); this.input.focus(); });
    this.sections = {};
    for (const [key, label] of [['tracks', 'Nummers'], ['artists', 'Artiesten'], ['albums', 'Albums']]) {
      const box = document.createElement('div');
      box.className = 'kind';
      box.hidden = true;
      box.innerHTML = '<div class="label"></div><div class="row"></div>';
      box.querySelector('.label').textContent = label;
      this.kinds.append(box);
      this.sections[key] = {box, row: box.querySelector('.row')};
    }
  }

  setConfig(config) {
    const limit = config?.limit ?? 6;
    if (!(Number.isInteger(limit) && limit >= 1 && limit <= 10)) throw new Error('limit must be a whole number from 1 to 10.');
    if (config.script !== undefined && !/^script\.[a-z0-9_]+$/.test(config.script)) throw new Error('script must be a script entity.');
    this.config = {...config, limit};
    this.input.placeholder = config.placeholder ?? 'Nummer, artiest of album';
  }

  set hass(hass) { this.hass_ = hass; }

  // The house camera card opened the pop-up: the cursor goes into the field, the old text selected (typing replaces it).
  popupOpened() {
    this.input.focus({preventScroll: true});
    this.input.select();
  }

  typed() {
    this.clear.hidden = !this.input.value;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.search(false), 600);
  }

  async search(now) {
    clearTimeout(this.timer);
    const query = this.input.value.trim();
    if (query === this.shown && !now) return;
    this.shown = query;
    const ticket = (this.ticket = (this.ticket ?? 0) + 1);
    if (query.length < 2) { this.render(null, ''); return; }
    this.status.textContent = 'Zoeken...';
    try {
      const result = await this.hass_.callWS({type: 'huis_spotify/search', query, limit: this.config.limit});
      if (ticket !== this.ticket) return;
      const count = result.tracks.length + result.artists.length + result.albums.length;
      this.render(result, count ? '' : 'Niets gevonden voor "' + query + '"');
    } catch (error) {
      if (ticket !== this.ticket) return;
      this.render(null, 'Zoeken lukt nu niet' + (error?.message ? ': ' + error.message : ''));
    }
  }

  render(result, status) {
    this.status.textContent = status;
    for (const [key, section] of Object.entries(this.sections)) {
      const items = result?.[key] ?? [];
      section.box.hidden = !items.length;
      section.row.replaceChildren(...items.map(item => this.tile(item)));
    }
  }

  tile(item) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'item ' + item.type;
    button.innerHTML = '<span class="pic"></span><span class="name"></span><span class="detail"></span>';
    const pic = button.querySelector('.pic');
    if (item.image) {
      const img = document.createElement('img');
      img.alt = '';
      img.loading = 'lazy';
      img.src = item.image;
      pic.append(img);
    } else {
      const icon = document.createElement('ha-icon');
      icon.setAttribute('icon', item.type === 'artist' ? 'mdi:account-music' : item.type === 'album' ? 'mdi:album' : 'mdi:music-note');
      pic.append(icon);
    }
    button.querySelector('.name').textContent = item.name;
    button.querySelector('.detail').textContent = item.detail ?? '';
    button.addEventListener('click', () => this.play(item, button));
    return button;
  }

  play(item, button) {
    for (const other of this.kinds.querySelectorAll('.playing')) other.classList.remove('playing');
    button.classList.add('playing');
    const [domain, service] = (this.config.script ?? 'script.muziek_woonkamer').split('.');
    // The script runs until the music plays (up to half a minute): no waiting here.
    // A song starts its song radio (Spotify's "Go to song radio": that song, then similar ones). When Spotify won't give
    // the radio, the song plays on its own and Spotify's autoplay can carry on after it.
    const start = async () => {
      let data = {playlist: item.uri, shuffle: item.type === 'artist', random: false};
      if (item.type === 'track') {
        try {
          const radio = await this.hass_.callWS({type: 'huis_spotify/radio', uri: item.uri});
          data = {playlist: radio.uri, shuffle: false, random: false};
        } catch {
          data.los = true;
        }
      }
      await this.hass_.callService(domain, service, data);
    };
    start().catch(() => {});
    setTimeout(() => {
      button.classList.remove('playing');
      this.dispatchEvent(new CustomEvent('ll-custom', {detail: {huis_popup_close: true}, bubbles: true, composed: true}));
    }, 900);
  }

  getCardSize() { return 6; }
}

if (!customElements.get('house-spotify-search-card')) customElements.define('house-spotify-search-card', HouseSpotifySearchCard);

// What plays now and the songs of its album or playlist (Huis Spotify: huis_spotify/now), the playing one marked and
// scrolled into view. A tap jumps to that song (huis_spotify/play), inside the album or playlist so it carries on from
// there. Spotify won't list its own playlists to apps: then it shows the queue, and a tap skips ahead to that song.
// Meant for a pop-up of the house camera card; it loads when the pop-up opens and when the song changes.
class HouseSpotifyQueueCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}ha-card{padding:8px 4px 8px 12px;box-sizing:border-box}' +
      '.head{display:flex;align-items:baseline;gap:8px;padding:2px 8px 8px 0}.what{font-size:13px;color:var(--secondary-text-color)}' +
      '.title{flex:1;min-width:0;font-size:17px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.status{padding:14px 4px;color:var(--secondary-text-color);font-size:14px}.status:empty{display:none}' +
      // Only the list scrolls: the pop-up's title and close button stay in view.
      '.list{max-height:calc(100vh - 190px);overflow-y:auto;overscroll-behavior:contain;padding-right:6px}' +
      'button{font:inherit;color:inherit;border:0;margin:0;padding:0;background:none;cursor:pointer;-webkit-tap-highlight-color:transparent;text-align:left}' +
      '.row{display:flex;align-items:center;gap:12px;width:100%;height:56px;padding:4px 8px 4px 4px;box-sizing:border-box;border-radius:10px;' +
      'content-visibility:auto;contain-intrinsic-size:auto 56px}' +
      '.row:active{background:rgba(127,127,127,.16)}.row.now{background:rgba(29,185,84,.14)}.row.pending{background:rgba(127,127,127,.22)}' +
      '.pic{flex:none;width:44px;height:44px;border-radius:6px;overflow:hidden;background:rgba(127,127,127,.2);display:grid;place-items:center}' +
      '.pic img{width:100%;height:100%;object-fit:cover}.pic ha-icon{--mdc-icon-size:22px;color:var(--secondary-text-color)}' +
      '.text{flex:1;min-width:0;display:flex;flex-direction:column}' +
      '.name,.detail{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.name{font-size:15px;font-weight:500;line-height:20px}' +
      '.detail{font-size:13px;line-height:17px;color:var(--secondary-text-color)}.now .name{color:#1db954}' +
      '.time{flex:none;font-size:13px;color:var(--secondary-text-color);font-variant-numeric:tabular-nums}' +
      '.now .time ha-icon{--mdc-icon-size:20px;color:#1db954;display:flex}' +
      '</style><ha-card><div class="head"><span class="title"></span><span class="what"></span></div><div class="status"></div><div class="list"></div></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.el = {title: $('.title'), what: $('.what'), status: $('.status'), list: $('.list')};
  }

  setConfig(config) { this.config = {...config}; }

  set hass(hass) {
    this.hass_ = hass;
    // A new song while it is open: load again (the list itself comes from the integration's cache).
    const song = hass.states[this.config.entity ?? 'media_player.onkyo']?.attributes?.media_title;
    if (song !== this.song) {
      const first = this.song === undefined;
      this.song = song;
      if (!first && this.isConnected && this.getClientRects().length) this.load(false);
    }
  }

  popupOpened() { this.load(true); }

  async load(scroll) {
    const ticket = (this.ticket = (this.ticket ?? 0) + 1);
    if (!this.data) this.el.status.textContent = 'Laden...';
    let data;
    try {
      data = await this.hass_.callWS({type: 'huis_spotify/now'});
    } catch (error) {
      if (ticket === this.ticket) this.el.status.textContent = 'Spotify geeft nu geen antwoord' + (error?.message ? ': ' + error.message : '');
      return;
    }
    if (ticket !== this.ticket) return;
    this.data = data;
    this.render(scroll);
  }

  render(scroll) {
    const data = this.data;
    const current = data.current?.uri;
    if (!data.current && !data.tracks.length) {
      this.el.title.textContent = '';
      this.el.what.textContent = '';
      this.el.status.textContent = 'Er speelt nu niets via Spotify';
      this.el.list.replaceChildren();
      return;
    }
    const kind = {album: 'Album', playlist: 'Playlist', artist: 'Artiest'}[data.context?.type] ?? '';
    this.el.title.textContent = data.source === 'context' ? data.context.name ?? '' : 'Wachtrij';
    this.el.what.textContent = data.source === 'context' ? kind + ' · ' + data.tracks.length + ' nummers' : 'wat hierna komt';
    this.el.status.textContent = '';
    const key = data.source + '|' + (data.context?.uri ?? '') + '|' + data.tracks.map(t => t.uri).join(',');
    if (key !== this.key) {
      this.key = key;
      this.el.list.replaceChildren(...data.tracks.map((track, i) => this.row(track, i)));
    }
    let now = null;
    for (const row of this.el.list.children) {
      const on = row.dataset.uri === current;
      row.classList.toggle('now', on);
      row.classList.remove('pending');
      row.querySelector('.time').replaceChildren(on ? Object.assign(document.createElement('ha-icon'), {icon: 'mdi:volume-high'}) : row.dataset.time);
      if (on && !now) now = row;
    }
    if (scroll && now) requestAnimationFrame(() => {
      const list = this.el.list;
      list.scrollTop = now.offsetTop - list.offsetTop - (list.clientHeight - now.offsetHeight) / 2;
    });
  }

  row(track, index) {
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'row';
    row.dataset.uri = track.uri;
    const ms = Number(track.ms);
    row.dataset.time = Number.isFinite(ms) ? Math.floor(ms / 60000) + ':' + String(Math.floor(ms / 1000) % 60).padStart(2, '0') : '';
    row.innerHTML = '<span class="pic"></span><span class="text"><span class="name"></span><span class="detail"></span></span><span class="time"></span>';
    const pic = row.querySelector('.pic');
    if (track.image) {
      const img = document.createElement('img');
      img.alt = '';
      img.loading = 'lazy';
      img.src = track.image;
      pic.append(img);
    } else pic.append(Object.assign(document.createElement('ha-icon'), {icon: 'mdi:music-note'}));
    row.querySelector('.name').textContent = track.name;
    row.querySelector('.detail').textContent = track.detail ?? '';
    row.addEventListener('click', () => this.jump(track, index, row));
    return row;
  }

  async jump(track, index, row) {
    const data = this.data;
    if (!data || track.uri === data.current?.uri) return;
    row.classList.add('pending');
    const message = {type: 'huis_spotify/play', uri: track.uri};
    if (data.source === 'context') message.context_uri = data.context.uri;
    else message.skip = index;   // the queue list starts with the song that plays now
    try {
      await this.hass_.callWS(message);
    } catch (error) {
      row.classList.remove('pending');
      this.el.status.textContent = 'Dat lukte niet' + (error?.message ? ': ' + error.message : '');
      return;
    }
    setTimeout(() => this.load(false), 1200);
  }

  getCardSize() { return 8; }
}

if (!customElements.get('house-spotify-queue-card')) customElements.define('house-spotify-queue-card', HouseSpotifyQueueCard);

// The song that plays: title, artist and how far it is ('1:23 / 4:05', counted on every second while it plays and the
// card is on screen). A tap opens a pop-up of the house camera card (popup, e.g. the track list), holding it opens HA's
// player. entity: a media_player (default media_player.onkyo).
class HouseNowPlayingCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block;height:100%}' +
      'ha-card{height:100%;box-sizing:border-box;padding:0 12px;display:flex;align-items:center;gap:12px;cursor:pointer;' +
      '-webkit-tap-highlight-color:transparent;user-select:none}' +
      '.text{flex:1;min-width:0;display:flex;flex-direction:column}' +
      '.title,.artist{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.title{font-size:var(--card-primary-font-size,14px);font-weight:var(--card-primary-font-weight,bold);line-height:var(--card-primary-line-height,20px);color:var(--primary-text-color)}' +
      '.artist{font-size:var(--card-secondary-font-size,12px);line-height:var(--card-secondary-line-height,16px);color:var(--secondary-text-color)}' +
      '.time{flex:none;font-size:13px;color:var(--secondary-text-color);font-variant-numeric:tabular-nums;white-space:nowrap}' +
      '</style><ha-card><div class="text"><span class="title"></span><span class="artist"></span></div><span class="time"></span></ha-card>';
    const $ = s => this.shadowRoot.querySelector(s);
    this.el = {card: $('ha-card'), title: $('.title'), artist: $('.artist'), time: $('.time')};
    // Tap and hold, like HA's own cards: held 500 ms is a hold.
    this.el.card.addEventListener('pointerdown', () => {
      this.held = false;
      clearTimeout(this.holdTimer);
      this.holdTimer = setTimeout(() => { this.held = true; this.more(); }, 500);
    });
    for (const type of ['pointerup', 'pointercancel', 'pointerleave']) this.el.card.addEventListener(type, () => clearTimeout(this.holdTimer));
    this.el.card.addEventListener('click', () => {
      if (this.held) return;
      if (this.config.popup) this.dispatchEvent(new CustomEvent('ll-custom', {detail: {huis_popup: this.config.popup}, bubbles: true, composed: true}));
      else this.more();
    });
  }

  setConfig(config) {
    if (config.entity !== undefined && !/^media_player\.[a-z0-9_]+$/.test(config.entity)) throw new Error('entity must be a media_player.');
    this.config = {entity: 'media_player.onkyo', ...config};
  }

  more() { this.dispatchEvent(new CustomEvent('hass-more-info', {detail: {entityId: this.config.entity}, bubbles: true, composed: true})); }

  set hass(hass) {
    this.hass_ = hass;
    const s = hass.states[this.config.entity];
    if (s === this.stateObj) return;
    this.stateObj = s;
    const a = s?.attributes ?? {};
    this.el.title.textContent = a.media_title || 'Muziek';
    this.el.artist.textContent = (a.media_artist || 'Spotify') + (s?.state === 'paused' ? ' (gepauzeerd)' : '');
    this.tick();
    this.arm();
  }

  connectedCallback() { this.arm(); }
  disconnectedCallback() { clearInterval(this.timer); this.timer = null; }

  // The clock only runs while it plays; tick() itself skips the work while the card isn't on screen.
  arm() {
    const playing = this.stateObj?.state === 'playing' && this.isConnected;
    if (playing && !this.timer) this.timer = setInterval(() => this.tick(), 1000);
    if (!playing && this.timer) { clearInterval(this.timer); this.timer = null; }
  }

  tick() {
    if (this.timer && !this.getClientRects().length) return;
    const s = this.stateObj, a = s?.attributes ?? {};
    const duration = Number(a.media_duration);
    let position = Number(a.media_position);
    if (s?.state === 'playing' && Number.isFinite(position)) {
      const at = Date.parse(a.media_position_updated_at ?? '');
      if (Number.isFinite(at)) position += (Date.now() - at) / 1000;
    }
    const fmt = sec => { sec = Math.max(0, Math.floor(sec)); return Math.floor(sec / 60) + ':' + String(sec % 60).padStart(2, '0'); };
    let text = '';
    if (Number.isFinite(duration) && duration > 0) text = fmt(Number.isFinite(position) ? Math.min(position, duration) : 0) + ' / ' + fmt(duration);
    if (text !== this.timeText) { this.timeText = text; this.el.time.textContent = text; }
  }

  getCardSize() { return 1; }
  getGridOptions() { return {columns: 12, rows: 1}; }
}

if (!customElements.get('house-now-playing-card')) customElements.define('house-now-playing-card', HouseNowPlayingCard);

// A button that asks first, without a dialog: the first tap arms it (red, with `armed_text`), a second tap within
// `timeout` seconds (default 4) runs `action` ("domain.service"), with `data`. Left alone it calms down again.
class HouseArmButtonCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block;height:100%}' +
      'ha-card{position:relative;height:100%;box-sizing:border-box;display:flex;align-items:center;justify-content:center;' +
      'cursor:pointer;-webkit-tap-highlight-color:transparent;user-select:none;transition:background-color .15s}' +
      'ha-icon{--mdc-icon-size:24px;color:rgb(var(--rgb));display:flex}' +
      '.text{position:absolute;left:0;right:0;top:calc(50% + 13px);text-align:center;font-size:11px;font-weight:600;line-height:13px;color:#fff;display:none}' +
      'ha-card.armed{background:rgb(var(--rgb))}ha-card.armed ha-icon{color:#fff}ha-card.armed .text{display:block}' +
      'ha-card.busy{opacity:.5}' +
      '</style><ha-card><ha-icon></ha-icon><span class="text"></span></ha-card>';
    this.card = this.shadowRoot.querySelector('ha-card');
    this.icon = this.shadowRoot.querySelector('ha-icon');
    this.text = this.shadowRoot.querySelector('.text');
    this.card.addEventListener('click', () => this.tap());
  }

  setConfig(config) {
    if (!/^[a-z_]+\.[a-z0-9_]+$/.test(config?.action ?? '')) throw new Error('action must be a service, e.g. script.muziek_uit.');
    this.config = {icon: 'mdi:power', armed_text: 'Zeker?', timeout: 4, rgb: '244,67,54', ...config};
    this.icon.setAttribute('icon', this.config.icon);
    this.text.textContent = this.config.armed_text;
    this.card.style.setProperty('--rgb', this.config.rgb);
  }

  set hass(hass) { this.hass_ = hass; }

  tap() {
    if (!this.armed) {
      this.armed = true;
      this.card.classList.add('armed');
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.calm(), this.config.timeout * 1000);
      return;
    }
    this.calm();
    this.card.classList.add('busy');
    const [domain, service] = this.config.action.split('.');
    Promise.resolve(this.hass_?.callService(domain, service, this.config.data ?? {}))
      .catch(() => {})
      .finally(() => setTimeout(() => this.card.classList.remove('busy'), 1500));
  }

  calm() {
    clearTimeout(this.timer);
    this.armed = false;
    this.card.classList.remove('armed');
  }

  disconnectedCallback() { this.calm(); }
  getCardSize() { return 1; }
  getGridOptions() { return {columns: 3, rows: 1}; }
}

if (!customElements.get('house-arm-button-card')) customElements.define('house-arm-button-card', HouseArmButtonCard);

// The long drives from sensor.lange_rit_agenda (script.lange_rit_agenda_bijwerken) as two month calendars: this month
// and next month, stacked, Monday to Sunday. A long-drive day is filled blue with its towns and km; days of the
// neighbouring months fill out the first and last week in grey, without trips. Built for the 'agenda' pop-up.
class HouseTripCalendarCard extends HTMLElement {
  static MONTHS = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september',
                   'oktober', 'november', 'december'];
  static DOW = ['M', 'D', 'W', 'D', 'V', 'Z', 'Z'];

  // Tests replace this to set the clock.
  static today() { return new Date(); }

  // The browser's local date, never toISOString(): that is yesterday between 00:00 and 01:00 in winter.
  static key(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }

  // Full Monday-to-Sunday weeks covering the month (month0: 0 = January).
  static weeks(year, month0) {
    const first = new Date(year, month0, 1, 12);
    const d = new Date(first);
    d.setDate(1 - (first.getDay() + 6) % 7);
    const weeks = [];
    while (weeks.length === 0 || (d.getMonth() === month0 && d.getFullYear() === year)) {
      const week = [];
      for (let i = 0; i < 7; i++) {
        week.push({key: HouseTripCalendarCard.key(d), day: d.getDate(), inMonth: d.getMonth() === month0});
        d.setDate(d.getDate() + 1);
      }
      weeks.push(week);
    }
    return weeks;
  }

  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.shadowRoot.innerHTML = '<style>' +
      ':host{display:block}ha-card{padding:12px 12px 10px;box-sizing:border-box}' +
      '.month+.month{margin-top:18px}' +
      '.title{font-size:17px;font-weight:500;text-align:center;margin:2px 0 8px;color:var(--primary-text-color)}' +
      '.grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px}' +
      '.dow{text-align:center;font-size:13px;font-weight:600;color:var(--primary-text-color);padding-bottom:2px}' +
      '.dow.we{color:var(--secondary-text-color)}' +
      '.cell{position:relative;min-height:62px;box-sizing:border-box;border-radius:8px;padding:4px 5px;display:flex;' +
      'flex-direction:column;overflow:hidden;border:1.5px solid transparent;color:var(--primary-text-color)}' +
      '.cell.we{background:rgba(127,127,127,.08)}' +
      '.cell.out{background:rgba(127,127,127,.16);color:var(--secondary-text-color)}' +
      '.cell.past{opacity:.55}' +
      '.cell.lang{background:rgba(66,165,245,.32);border-color:rgba(66,165,245,.75)}' +
      '.cell.today{border-color:var(--primary-text-color)}' +
      '.num{font-size:13px;font-weight:600;line-height:16px}' +
      '.towns{font-size:10.5px;line-height:13px;margin-top:2px;overflow:hidden;display:-webkit-box;-webkit-box-orient:vertical;' +
      '-webkit-line-clamp:2;overflow-wrap:anywhere}' +
      '.km{font-size:10.5px;line-height:13px;font-weight:600;margin-top:auto;white-space:nowrap}' +
      '.warn{position:absolute;top:6px;right:6px;width:7px;height:7px;border-radius:50%;background:#ff9800}' +
      '.foot{display:flex;align-items:center;justify-content:space-between;margin-top:10px;font-size:13px;color:var(--secondary-text-color)}' +
      'button.refresh{display:flex;align-items:center;gap:6px;background:none;border:1px solid rgba(127,127,127,.4);' +
      'border-radius:18px;padding:6px 12px;color:var(--primary-text-color);font:inherit;cursor:pointer}' +
      'button.refresh ha-icon{--mdc-icon-size:18px}button.refresh.busy{opacity:.5}' +
      '</style><ha-card><div class="months"></div><div class="foot"><span class="updated"></span>' +
      '<button class="refresh"><ha-icon icon="mdi:refresh"></ha-icon>Verversen</button></div></ha-card>';
    this.el = {months: this.shadowRoot.querySelector('.months'), updated: this.shadowRoot.querySelector('.updated'),
               refresh: this.shadowRoot.querySelector('button.refresh')};
    this.el.refresh.addEventListener('click', () => this.refresh());
  }

  setConfig(config) {
    if (!ENTITY_ID.test(config?.entity ?? '')) throw new Error('Set the sensor, e.g. sensor.lange_rit_agenda.');
    this.config = config;
    this.renderKey = undefined;
    this.render();
  }

  set hass(hass) {
    this.hass_ = hass;
    this.render();
  }

  refresh() {
    this.el.refresh.classList.add('busy');
    Promise.resolve(this.hass_?.callService('script', 'lange_rit_agenda_bijwerken', {}))
      .catch(() => {})
      .finally(() => setTimeout(() => this.el.refresh.classList.remove('busy'), 1500));
  }

  render() {
    if (!this.config || !this.hass_) return;
    const C = HouseTripCalendarCard;
    const now = C.today();
    const today = C.key(now);
    const state = this.hass_.states?.[this.config.entity];
    // Popup cards live for days: the date is part of the key, so 'today' and the months follow the clock.
    const renderKey = `${today}|${state?.last_updated ?? ''}`;
    if (renderKey === this.renderKey) return;
    this.renderKey = renderKey;
    const dagen = state?.attributes?.dagen ?? {};
    const esc = HouseWeatherCard.esc;
    let html = '';
    for (const offset of [0, 1]) {
      const m = new Date(now.getFullYear(), now.getMonth() + offset, 1, 12);
      html += `<div class="month"><div class="title">${C.MONTHS[m.getMonth()]} ${m.getFullYear()}</div><div class="grid">`;
      html += C.DOW.map((l, i) => `<div class="dow${i >= 5 ? ' we' : ''}">${l}</div>`).join('');
      for (const week of C.weeks(m.getFullYear(), m.getMonth())) {
        week.forEach((d, i) => {
          const v = d.inMonth ? dagen[d.key] : undefined;
          const cls = ['cell', i >= 5 && 'we', !d.inMonth && 'out', d.key < today && 'past', d.key === today && 'today', v?.lang && 'lang'];
          let inner = `<span class="num">${d.day}</span>`;
          if (v?.lang) {
            const towns = (v.plaatsen ?? []).join(', ');
            if (towns) inner += `<span class="towns">${esc(towns)}</span>`;
            inner += `<span class="km">${esc(v.km)} km${v.verdacht ? '?' : ''}</span>`;
          }
          if (v?.onbekend > 0) inner += '<span class="warn"></span>';
          html += `<div class="${cls.filter(Boolean).join(' ')}" data-date="${d.key}">${inner}</div>`;
        });
      }
      html += '</div></div>';
    }
    this.el.months.innerHTML = html;
    // Without a date an old update would look like today's: if the runs stop, the panel must show it.
    const t = state?.attributes?.bijgewerkt ? new Date(state.attributes.bijgewerkt) : null;
    const day = t && C.key(t) !== today ? `${t.getDate()} ${C.MONTHS[t.getMonth()].slice(0, 3).replace('maa', 'mrt')} ` : '';
    this.el.updated.textContent = t && !isNaN(t) && Object.keys(dagen).length
      ? `Bijgewerkt ${day}${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`
      : 'Nog niet bijgewerkt';
  }

  getCardSize() { return 12; }
}

if (!customElements.get('house-trip-calendar-card')) customElements.define('house-trip-calendar-card', HouseTripCalendarCard);
