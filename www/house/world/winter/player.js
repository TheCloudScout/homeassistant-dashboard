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
// Lighting can follow the sun only, without the day/night pill.
if (query.get('daynight') === '0') light.hidden = true;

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
const allowedStates = {
  car: ['home','away'], plugged: ['off','on'], bin: ['stored','blue','orange','green'],
  flag: ['off','on'], tricolour: ['off','on'], garage: ['open','closed']
};
const sceneStates = Object.fromEntries(Object.entries(allowedStates).map(([key, allowed]) =>
  [key, allowed.includes(query.get(key)) ? query.get(key) : allowed[0]]));
const stateControls = [...document.querySelectorAll('#scene-states [name]')];

function setControls() {
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.view === view));
  for (const control of stateControls) {
    if (control.type === 'checkbox') {
      control.checked = sceneStates[control.name] === (control.name === 'garage' ? 'open' : 'on');
      if (control.name === 'plugged') {
        control.disabled = sceneStates.car === 'away';
        control.checked = !control.disabled && sceneStates.plugged === 'on';
      }
    } else control.value = sceneStates[control.name];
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

function stillAssets(stop, mode) {
  const viewPath = mode + '/views/' + stop + '.png';
  const base = Object.keys(baseline).some(key => shades[key] !== baseline[key]) && stop === 'sun-shades'
    ? mode + '/shades/' + Object.keys(baseline).map(k => k + '-' + shades[k]).join('_') + '.png'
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
  const available = houseStateLayers[mode][stop];
  const cutaway = stop === 'energy' && sceneStates.garage === 'open';
  if (cutaway) keys.push('garage-open');
  // Several states can share one image; a semi-transparent layer drawn twice turns darker.
  const layers = new Set(keys.filter(key => available[key]).map(key =>
    mode + '/states/' + stop + '/' + available[key] + '.png'));
  return [base, ...layers];
}

async function loadStill(assets, stop, mode) {
  const title = viewNames[stop] + (mode === 'day' ? ' in daylight' : ' in the evening');
  const images = await Promise.all(assets.map(async path => {
    const image = new Image(752, 640);
    image.alt = '';
    image.dataset.asset = path;
    image.src = path + (path.includes('/views/') ? mediaVersion : stateVersion);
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

async function fadeIn(layer, signal) {
  signal.throwIfAborted();
  if (reducedMotion.matches || typeof layer.animate !== 'function') return;
  const animation = layer.animate([{opacity: 0}, {opacity: 1}], {duration: 180, easing: 'ease-out'});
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

async function playTrip(from, to, mode, signal) {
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
    if (!recordedMoves.has(name)) throw new Error('Missing camera path');
    const loaded = waitForVideo(clip, 'loadeddata', signal);
    clip.src = mode + '/moves/' + name + '.mp4' + mediaVersion + moveVersion;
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

// Warm the cache with the moves that leave this viewpoint, so the next move starts at once.
const preloaded = new Set();
function preloadMoves(from, mode) {
  // Local video files stream directly from disk when the preview opens from Finder.
  if (location.protocol === 'file:') return;
  const key = mode + ':' + from;
  if (preloaded.has(key)) return;
  preloaded.add(key);
  // One at a time and read to the end: an unread download keeps its connection busy, and a
  // browser has only six per server, so the next still would wait forever.
  setTimeout(() => {
    let chain = Promise.resolve();
    for (const to of Object.keys(viewNames)) {
      if (to === from || !recordedMoves.has(from + '--' + to)) continue;
      const url = mode + '/moves/' + from + '--' + to + '.mp4' + mediaVersion + moveVersion;
      chain = chain.then(() => fetch(url, {cache: 'force-cache'}).then(r => (r.ok ? r.arrayBuffer() : null))).catch(() => {});
    }
  }, 1500);
}

async function showSelection(signal) {
  const stop = view;
  const mode = lighting;
  let assets = stillAssets(stop, mode);
  let path = assets.join('|');
  problem.hidden = true;
  if (shown && shown.path === path) return;
  let stopImage = loadStill(assets, stop, mode).catch(() => null);
  let clip;
  let image;
  try {
    if (shown && shown.view !== stop && shown.mode === mode && recordedMoves.has(shown.view + '--' + stop) && !reducedMotion.matches) {
      clip = await playTrip(shown, stop, mode, signal);
    }
    // Live positions can change while the camera is moving.
    const latestAssets = stillAssets(stop, mode);
    const latestPath = latestAssets.join('|');
    if (latestPath !== path) {
      path = latestPath;
      assets = latestAssets;
      stopImage = loadStill(assets, stop, mode).catch(() => null);
    }
    image = await stopImage;
    signal.throwIfAborted();
    if (!image) throw new Error('Could not load ' + viewNames[stop] + (bare ? '. Trying again.' : '. Select the view to retry.'));
    stage.append(image);
    const variant = assets.length > 1 || assets[0].includes('/shades/');
    if ((clip && variant) || (shown?.view === stop && shown.mode === mode)) await fadeIn(image, signal);
    signal.throwIfAborted();
    shown?.image.remove();
    shown = {view: stop, mode, path, variant, image};
    // Tell the card where the camera is, for the tap controls on the picture.
    if (embedded) window.parent.postMessage({type: 'house-camera-shown', view: stop}, location.origin);
    preloadMoves(stop, mode);
    document.querySelector('[role=status]').textContent = image.alt || image.getAttribute('aria-label');
  } finally {
    retireVideo(clip);
    if (image && shown?.image !== image) image.remove();
  }
}

async function refresh(interrupt = false) {
  setControls();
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
}

function syncAddress() {
  const address = new URL(location.href);
  address.searchParams.set('view', view);
  address.searchParams.set('lighting', lighting);
  for (const [key, value] of Object.entries(sceneStates)) {
    if (value === allowedStates[key][0]) address.searchParams.delete(key);
    else address.searchParams.set(key, value);
  }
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
// The parent card selects a viewpoint or lighting; same path as tapping a button.
function select({view: next, lighting: light, ...states}) {
  let changed = false;
  for (const [key, values] of Object.entries(allowedStates)) {
    if (values.includes(states[key]) && states[key] !== sceneStates[key]) {
      sceneStates[key] = states[key];
      changed = true;
    }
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
