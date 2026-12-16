'use strict';

const stage = document.querySelector('.stage');
const buttons = Array.from(document.querySelectorAll('nav [data-view]'));
const viewNames = Object.fromEntries(buttons.map(button => [button.dataset.view, button.textContent]));
const shadeControls = Array.from(document.querySelectorAll('#shades select'));
const baseline = {links: 'open', rechts: 'open', cube: 'closed'};
const validShades = ['open', 'part', 'closed'];
const mediaVersion = '?v=10';
const moveVersion = '&moves=30fps-2x';
const stateVersion = '?v=12';
// Raise when a theme's pictures or moves are rendered again.
const themeVersion = '?v=1';
// Raise when a decoration (overlays/<name>/<view>/<variant>.png, listed in overlays/overlays.json) changes.
const overlayVersion = '?v=1';
const shades = {...baseline};
const light = document.querySelector('#light');
const live = document.querySelector('#live');
const connection = document.querySelector('#connection');
const problem = document.querySelector('#problem');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const query = new URLSearchParams(location.search);
const embedded = window.parent !== window;
document.documentElement.classList.toggle('embedded', embedded);
// A dashboard that drives the cameras itself hides the player's own buttons.
const bare = query.get('controls') === 'none';
document.documentElement.classList.toggle('bare', bare);
// Embedded in a card that owns these settings: ask the card instead of changing them here.
const follow = new Set(embedded ? (query.get('follow') || '').split(',') : []);
// daynight=0 (lighting follows the sun only, no pill) is a class that index.html sets before the first paint.

let view = Object.hasOwn(viewNames, query.get('view')) ? query.get('view') : 'main-overview';
let lighting = query.get('lighting') === 'day' ? 'day' : 'evening';
for (const control of shadeControls) {
  if (validShades.includes(query.get(control.name))) shades[control.name] = query.get(control.name);
}
let livePositions;
let followLive = true;
let shown;
let cancel;
let pending = false;
let retry;
// A theme (winter, later others) is a subfolder with the same day/ and evening/ layout and its own
// states.js and moves.js. Anything else, or 'none', means the normal house.
const themeName = value => (typeof value === 'string' && /^[a-z0-9-]{1,32}$/.test(value) && value !== 'none' ? value : '');
let theme = themeName(query.get('theme'));
let base;
// Read lazily: if moves.js or states.js did not load (a network blip), the stills still show.
function basePack() {
  base ??= {root: '', layers: typeof houseStateLayers === 'object' ? houseStateLayers : {},
            moves: typeof recordedMoves === 'object' ? recordedMoves : new Set()};
  return base;
}
const packs = new Map();
let themeRetry;
function loadPack(name) {
  if (!name) return Promise.resolve(basePack());
  if (!packs.has(name)) {
    // A stalled download must not hold the picture forever.
    const options = typeof AbortSignal.timeout === 'function' ? {signal: AbortSignal.timeout(15000)} : {};
    const read = file => fetch(name + '/' + file + themeVersion, options).then(r => {
      if (!r.ok) throw new Error(name + '/' + file);
      return r.text();
    });
    // Both files are plain scripts for the theme's own preview page; read their data without running them.
    const pack = Promise.all([read('states.js'), read('moves.js')]).then(([states, moves]) => ({
      root: name + '/',
      layers: JSON.parse(states.slice(states.indexOf('{'), states.lastIndexOf('}') + 1)),
      moves: new Set(moves.includes('[') ? JSON.parse(moves.slice(moves.indexOf('['), moves.lastIndexOf(']') + 1)) : []),
    }));
    // A missing or broken theme shows the normal house; the next change tries again.
    packs.set(name, pack.catch(() => { packs.delete(name); return basePack(); }));
  }
  return packs.get(name);
}
// Decorations (Sinterklaas, ...) are top layers on the views that have one, on any theme.
const decorationList = value => [...new Set(String(value ?? '').split(',').filter(n => /^[a-z0-9-]{1,32}$/.test(n) && n !== 'none'))].sort();
let decorations = decorationList(query.get('decorations'));
let overlayIndex;
let overlayRetry;
function loadOverlays() {
  if (!decorations.length) return Promise.resolve({});
  if (!overlayIndex) {
    const options = typeof AbortSignal.timeout === 'function' ? {signal: AbortSignal.timeout(15000)} : {};
    overlayIndex = fetch('overlays/overlays.json' + overlayVersion, options)
      .then(r => { if (!r.ok) throw new Error('overlays.json'); return r.json(); })
      .catch(() => { overlayIndex = null; return null; });
  }
  return overlayIndex;
}
const allowedStates = {
  car: ['home','away'], plugged: ['off','on'], bin: ['stored','blue','orange','green'],
  flag: ['off','on'], tricolour: ['off','on'], garage: ['open','closed'], mower: ['off','on']
};
const sceneStates = Object.fromEntries(Object.entries(allowedStates).map(([key, allowed]) =>
  [key, allowed.includes(query.get(key)) ? query.get(key) : allowed[0]]));
const stateControls = [...document.querySelectorAll('#scene-states [name]')];

// Swap just the transparent layer. The garden still and its other layers stay mounted.
// mower_every: seconds between poses, or 'visit' for one new pose each time the mower shows up.
const mowerPoses = 5;
const validEvery = value => value === 'visit' || (/^\d+$/.test(value ?? '') && value >= 1 && value <= 3600);
let mowerEvery = validEvery(query.get('mower_every')) ? query.get('mower_every') : '3';
const mower = document.querySelector('#mower');
const mowerPictures = [];
// Kept across visits, so the next visit (or the next tick) never repeats the pose you saw last.
let mowerPose = Math.floor(Math.random() * mowerPoses);
let mowerTimer, mowerOn = false, mowerTiming;
function mowerPicture(pose) {
  if (!mowerPictures[pose]) {
    const picture = new Image();
    picture.src = 'overlays/mower/back-yard/' + (pose + 1) + '.png' + overlayVersion;
    // A failed load is forgotten, so the next turn of that pose tries again.
    mowerPictures[pose] = picture.decode().then(() => picture.src, () => { mowerPictures[pose] = undefined; return null; });
  }
  return mowerPictures[pose];
}
function nextMowerPose() {
  mowerPose = (mowerPose + 1) % mowerPoses;
  const pose = mowerPose;
  // Swap only once the picture is decoded, so the lawn never flashes empty in between.
  mowerPicture(pose).then(src => {
    if (src && mowerOn && pose === mowerPose) {
      mower.src = src;
      mower.hidden = false;
    }
  });
}
function syncMower() {
  const winter = theme === 'winter' || shown?.root === 'winter/';
  if (winter || sceneStates.mower !== 'on' || view !== 'back-yard' || shown?.view !== view || document.hidden) {
    mower.hidden = true;
    mowerOn = false;
    clearInterval(mowerTimer);
    mowerTimer = undefined;
    return;
  }
  mower.classList.toggle('evening', shown.mode === 'evening');
  if (cancel) return;
  if (!mowerOn) {
    mowerOn = true;
    // All poses at once (about 5 kB each): fetched one at a time, they queue behind the moves
    // the player preloads on arrival, and the first swaps would wait seconds for them.
    for (let pose = 0; pose < mowerPoses; pose++) mowerPicture(pose);
    nextMowerPose();
  }
  if (mowerTiming === mowerEvery && (mowerTimer || mowerEvery === 'visit')) return;
  clearInterval(mowerTimer);
  mowerTimer = undefined;
  mowerTiming = mowerEvery;
  if (mowerEvery !== 'visit') mowerTimer = setInterval(nextMowerPose, mowerEvery * 1000);
}
document.addEventListener('visibilitychange', syncMower);

function setControls() {
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.view === view));
  for (const control of stateControls) {
    if (control.type === 'checkbox') {
      control.checked = sceneStates[control.name] === (control.name === 'garage' ? 'open' : 'on');
      if (control.name === 'plugged') {
        control.disabled = sceneStates.car === 'away';
        control.checked = !control.disabled && sceneStates.plugged === 'on';
      }
    } else control.value = control.name === 'mower_every' ? mowerEvery : sceneStates[control.name];
  }
  light.setAttribute('aria-pressed', String(lighting === 'evening'));
  light.title = lighting === 'evening' ? 'Evening' : 'Daylight';
  document.querySelector('#shades').hidden = view !== 'sun-shades';
  for (const control of shadeControls) {
    control.value = shades[control.name];
    control.disabled = followLive && livePositions && Object.hasOwn(livePositions, control.name);
  }
  live.hidden = !livePositions;
  live.textContent = followLive ? 'Preview positions' : 'Use live positions';
  const missing = Object.keys(livePositions || {}).filter(key => livePositions[key] === null);
  connection.hidden = view !== 'sun-shades' || !followLive || missing.length === 0;
  connection.textContent = 'Position unavailable: ' + missing.map(key => key[0].toUpperCase() + key.slice(1)).join(', ');
}

function stillAssets(stop, mode, pack, extras = {}) {
  const dir = pack.root + mode;
  const viewPath = dir + '/views/' + stop + '.png';
  const base = Object.keys(baseline).some(key => shades[key] !== baseline[key]) && stop === 'sun-shades'
    ? dir + '/shades/' + Object.keys(baseline).map(k => k + '-' + shades[k]).join('_') + '.png'
    : viewPath;
  const street = sceneStates.bin + (sceneStates.tricolour === 'on' ? '-tricolour' : '');
  const keys = ['parked-detail', sceneStates.car + '-' + street];
  if (sceneStates.car === 'home' && sceneStates.plugged === 'on') keys.push('cable-' + street);
  if (stop !== 'sun-shades') {
    for (const key of Object.keys(baseline)) {
      if (shades[key] !== baseline[key]) keys.push(key + '-' + shades[key]);
    }
  }
  if (sceneStates.flag === 'on') keys.push('flag');
  const available = pack.layers[mode]?.[stop] ?? {};
  const cutaway = stop === 'energy' && sceneStates.garage === 'open';
  if (cutaway) keys.push('garage-open');
  // Several states can share one image; a semi-transparent layer drawn twice turns darker.
  const layers = new Set(keys.filter(key => available[key]).map(key =>
    dir + '/states/' + stop + '/' + available[key] + '.png'));
  // A themed variant (winter-day) when the decoration has one, else the plain lighting.
  for (const name of decorations) {
    const variants = extras[name]?.[stop] ?? [];
    const themed = pack.root ? pack.root.slice(0, -1) + '-' + mode : null;
    const pick = themed && variants.includes(themed) ? themed : variants.includes(mode) ? mode : null;
    if (pick) layers.add('overlays/' + name + '/' + stop + '/' + pick + '.png');
  }
  return [base, ...layers];
}

async function loadStill(assets, stop, mode, pack) {
  const title = viewNames[stop] + (mode === 'day' ? ' in daylight' : ' in the evening');
  const images = await Promise.all(assets.map(async path => {
    const image = new Image(752, 640);
    image.alt = '';
    image.dataset.asset = path;
    image.src = path + (path.startsWith('overlays/') ? overlayVersion : pack.root ? themeVersion : path.includes('/views/') ? mediaVersion : stateVersion);
    await image.decode();
    return image;
  }));
  if (images.length === 1) {
    images[0].alt = title;
    return images[0];
  }
  const group = document.createElement('div');
  group.className = 'still-frame';
  group.setAttribute('role','img');
  group.setAttribute('aria-label',title);
  group.append(...images);
  return group;
}

async function fadeIn(layer, signal, duration = 180) {
  signal.throwIfAborted();
  if (reducedMotion.matches || typeof layer.animate !== 'function') return;
  const animation = layer.animate([{opacity: 0}, {opacity: 1}], {duration, easing: 'ease-out'});
  const stop = () => animation.cancel();
  signal.addEventListener('abort', stop, {once: true});
  try { await animation.finished; }
  finally {
    signal.removeEventListener('abort', stop);
    animation.cancel();
  }
}

function waitForVideo(video, event, signal) {
  return new Promise((resolve, reject) => {
    let timer;
    const cleanup = () => {
      clearTimeout(timer);
      video.removeEventListener(event, success);
      video.removeEventListener('timeupdate', watchdog);
      video.removeEventListener('error', fail);
      signal.removeEventListener('abort', fail);
    };
    const success = () => { cleanup(); resolve(); };
    const fail = () => { cleanup(); reject(new Error('Video interrupted')); };
    const watchdog = () => { clearTimeout(timer); timer = setTimeout(fail, 6000); };
    signal.throwIfAborted();
    video.addEventListener(event, success, {once: true});
    video.addEventListener('timeupdate', watchdog);
    video.addEventListener('error', fail, {once: true});
    signal.addEventListener('abort', fail, {once: true});
    watchdog();
  });
}

function removeVideo(video) {
  if (!video) return;
  video.pause();
  video.removeAttribute('src');
  video.load();
  video.remove();
}

// Safari, the Home Assistant app and Android draw video on a separate layer. Tearing that layer
// down in the same frame the still first paints can flash, so the still reaches the screen first.
function retireVideo(video) {
  if (!video) return;
  requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => removeVideo(video), 40)));
}

async function playTrip(from, to, mode, signal, pack) {
  const clip = document.createElement('video');
  clip.muted = true;
  clip.playsInline = true;
  clip.preload = 'auto';
  clip.style.opacity = '0';
  clip.setAttribute('aria-hidden', 'true');
  // Android's WebView paints a big play button on a video without a poster until its first frame
  // is on screen. A transparent poster keeps the still underneath visible instead.
  clip.poster = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
  stage.append(clip);
  try {
    const name = from.view + '--' + to;
    if (!pack.moves.has(name)) throw new Error('Missing camera path');
    const loaded = waitForVideo(clip, 'loadeddata', signal);
    clip.src = pack.root + mode + '/moves/' + name + '.mp4' + (pack.root ? themeVersion : mediaVersion) + moveVersion;
    await loaded;
    clip.style.opacity = '1';
    if (from.variant) await fadeIn(clip, signal);
    const ended = waitForVideo(clip, 'ended', signal);
    const started = clip.play();
    // The card switches the page only once the move is on screen.
    started.then(() => { if (embedded) window.parent.postMessage({type: 'house-camera-moving', view: to}, location.origin); }).catch(() => {});
    await Promise.all([ended, started]);
    return clip;
  } catch {
    removeVideo(clip);
    signal.throwIfAborted();
    return null;
  }
}

// Warm the cache with the moves that leave this viewpoint, so the next move starts at once. The way back to the
// overview goes first (the wall panel returns there by itself). A new move stops the warming, so the movie that is
// needed now doesn't share the network with ones that might be; the next arrival here picks it up again.
const preloaded = new Set();
let warming = null;
function preloadMoves(from, mode, pack) {
  const key = pack.root + mode + ':' + from;
  if (preloaded.has(key)) return;
  stopWarming();
  const control = new AbortController();
  warming = control;
  setTimeout(async () => {
    if (control.signal.aborted) return;
    const targets = Object.keys(viewNames).filter(to => to !== from && pack.moves.has(from + '--' + to))
      .sort((a, b) => (b === 'main-overview') - (a === 'main-overview'));
    try {
      // One at a time and read to the end: an unread download keeps its connection busy, and a
      // browser has only six per server, so the next still would wait forever.
      for (const to of targets) {
        const url = pack.root + mode + '/moves/' + from + '--' + to + '.mp4' + (pack.root ? themeVersion : mediaVersion) + moveVersion;
        const response = await fetch(url, {cache: 'force-cache', signal: control.signal});
        if (response.ok) await response.arrayBuffer();
      }
      preloaded.add(key);
    } catch { /* Stopped by a move or a network blip: tried again on the next arrival here. */ }
    if (warming === control) warming = null;
  }, 1500);
}

function stopWarming() {
  warming?.abort();
  warming = null;
}

async function showSelection(signal) {
  const stop = view;
  const mode = lighting;
  const pack = await loadPack(theme);
  signal.throwIfAborted();
  // The theme could not load: show the normal house and try the theme again in a minute.
  clearTimeout(themeRetry);
  if (theme && !pack.root) themeRetry = setTimeout(() => refresh(), 60000);
  const loadedOverlays = await loadOverlays();
  signal.throwIfAborted();
  // The decoration list could not load: the house without decorations, and try again in a minute.
  clearTimeout(overlayRetry);
  if (decorations.length && !loadedOverlays) overlayRetry = setTimeout(() => refresh(), 60000);
  const extras = loadedOverlays ?? {};
  let assets = stillAssets(stop, mode, pack, extras);
  let path = assets.join('|');
  problem.hidden = true;
  if (shown && shown.path === path) return;
  let stopImage = loadStill(assets, stop, mode, pack).catch(() => null);
  let clip;
  let image;
  // A move only exists within one theme; a theme change fades over instead.
  const sameTheme = shown?.root === pack.root;
  try {
    if (shown && shown.view !== stop && shown.mode === mode && sameTheme && !reducedMotion.matches) {
      stopWarming();
      clip = await playTrip(shown, stop, mode, signal, pack);
    }
    // Live positions can change while the camera is moving.
    const latestAssets = stillAssets(stop, mode, pack, extras);
    const latestPath = latestAssets.join('|');
    if (latestPath !== path) {
      path = latestPath;
      assets = latestAssets;
      stopImage = loadStill(assets, stop, mode, pack).catch(() => null);
    }
    image = await stopImage;
    signal.throwIfAborted();
    if (!image) throw new Error('Could not load ' + viewNames[stop] + (bare ? '. Trying again.' : '. Select the view to retry.'));
    stage.append(image);
    const variant = assets.length > 1 || assets[0].includes('/shades/');
    if (shown && !sameTheme) await fadeIn(image, signal, 600);
    else if ((clip && variant) || (shown?.view === stop && shown.mode === mode)) await fadeIn(image, signal);
    signal.throwIfAborted();
    shown?.image.remove();
    shown = {view: stop, mode, root: pack.root, path, variant, image};
    // Tell the card where the camera is, for the tap controls on the picture.
    if (embedded) window.parent.postMessage({type: 'house-camera-shown', view: stop}, location.origin);
    preloadMoves(stop, mode, pack);
    document.querySelector('[role=status]').textContent = image.alt || image.getAttribute('aria-label');
  } finally {
    retireVideo(clip);
    if (image && shown?.image !== image) image.remove();
  }
}

async function refresh(interrupt = false) {
  setControls();
  syncMower();
  pending = true;
  if (cancel) {
    if (interrupt) cancel.abort();
    return;
  }
  while (pending) {
    pending = false;
    cancel = new AbortController();
    try { await showSelection(cancel.signal); }
    catch (error) {
      if (!cancel.signal.aborted) {
        problem.textContent = error.message;
        problem.hidden = false;
        // Without buttons nobody can retry, so try again by ourselves.
        if (bare) {
          clearTimeout(retry);
          retry = setTimeout(() => refresh(), 5000);
        }
      }
    }
    cancel = null;
  }
  syncMower();
}

function syncAddress() {
  const address = new URL(location.href);
  address.searchParams.set('view', view);
  address.searchParams.set('lighting', lighting);
  if (theme) address.searchParams.set('theme', theme);
  else address.searchParams.delete('theme');
  if (decorations.length) address.searchParams.set('decorations', decorations.join(','));
  else address.searchParams.delete('decorations');
  for (const [key, value] of Object.entries(sceneStates)) {
    if (value === allowedStates[key][0]) address.searchParams.delete(key);
    else address.searchParams.set(key, value);
  }
  if (mowerEvery === '3') address.searchParams.delete('mower_every');
  else address.searchParams.set('mower_every', mowerEvery);
  for (const key of Object.keys(shades)) {
    if (shades[key] === baseline[key]) address.searchParams.delete(key);
    else address.searchParams.set(key, shades[key]);
  }
  try { history.replaceState(null, '', address); } catch { /* Local file URLs can be read-only. */ }
}

for (const button of buttons) button.onclick = () => {
  view = button.dataset.view;
  syncAddress();
  refresh();
};
light.onclick = () => {
  const next = lighting === 'evening' ? 'day' : 'evening';
  if (follow.has('lighting')) {
    window.parent.postMessage({type: 'house-camera-request', lighting: next}, location.origin);
    return;
  }
  lighting = next;
  syncAddress();
  refresh(true);
};
for (const control of stateControls) control.onchange = () => {
  const key = control.name;
  let value = control.value;
  if (control.type === 'checkbox') {
    value = key === 'garage' ? (control.checked ? 'open' : 'closed') : (control.checked ? 'on' : 'off');
  }
  select({[key]: value});
};
for (const control of shadeControls) control.onchange = () => {
  shades[control.name] = control.value;
  syncAddress();
  refresh();
};
reducedMotion.addEventListener('change', () => { if (reducedMotion.matches) refresh(true); });

function applyLive() {
  for (const key of Object.keys(livePositions)) {
    if (livePositions[key] !== null) shades[key] = livePositions[key];
  }
}
live.onclick = () => {
  followLive = !followLive;
  if (followLive) applyLive();
  refresh();
};
// The parent card selects a viewpoint, lighting, theme or scene states; same path as tapping a button.
function select({view: next, lighting: light, theme: look, decorations: shownDecorations, ...states}) {
  let changed = false;
  if (shownDecorations !== undefined && decorationList(shownDecorations).join() !== decorations.join()) {
    decorations = decorationList(shownDecorations);
    changed = true;
  }
  if (look !== undefined && themeName(look) !== theme) {
    theme = themeName(look);
    changed = true;
  }
  for (const [key, values] of Object.entries(allowedStates)) {
    if (values.includes(states[key]) && states[key] !== sceneStates[key]) {
      sceneStates[key] = states[key];
      changed = true;
    }
  }
  // A new rhythm for the mower needs no new picture of the house.
  const every = states.mower_every === undefined ? undefined : String(states.mower_every);
  if (validEvery(every) && every !== mowerEvery) {
    mowerEvery = every;
    syncAddress();
    setControls();
    syncMower();
  }
  const viewChanged = Object.hasOwn(viewNames, next) && next !== view;
  const lightChanged = (light === 'day' || light === 'evening') && light !== lighting;
  if (!viewChanged && !lightChanged && !changed) return;
  if (viewChanged) view = next;
  if (lightChanged) lighting = light;
  syncAddress();
  refresh(lightChanged);
}

window.addEventListener('message', event => {
  if (!embedded || event.source !== window.parent || event.origin !== location.origin) return;
  if (event.data?.type === 'house-camera-select') {
    select(event.data);
    return;
  }
  if (event.data?.type !== 'house-camera-positions') return;
  const positions = event.data.positions;
  if (!positions || typeof positions !== 'object') return;
  livePositions = Object.fromEntries(Object.keys(baseline)
    .filter(key => Object.hasOwn(positions, key) && (positions[key] === null || validShades.includes(positions[key])))
    .map(key => [key, positions[key]]));
  if (Object.keys(livePositions).length === 0) livePositions = null;
  else if (followLive) applyLive();
  refresh();
});

refresh();
