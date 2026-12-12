"""Huis Spotify: your top artists and recently played albums and artists, for buttons on the Huis dashboard.

Uses the Spotify login of Spotcast (its public Web API token, scopes user-top-read and user-read-recently-played)
and only the official Web API. The recently played list refreshes every 30 minutes, the top artists once a day
(at 04:00 and at start-up): they rotate through the top TOP_POOL, GRID per day. Service huis_spotify.refresh
fetches both now.
Websocket command huis_spotify/search {query, limit}: songs, artists and albums in one Spotify search, with covers.
Websocket command huis_spotify/now: what plays now and the track list of its album or playlist (or, when Spotify
won't list it, the queue). huis_spotify/play {uri, context_uri, source}: jump to that song.
huis_spotify/radio {uri}: the song radio playlist of a song (Spotify's "Go to song radio"). That one only exists in
Spotify's own (unofficial) API, reached with Spotcast's desktop token like Spotcast does itself; it may stop working.
"""

from __future__ import annotations

from datetime import date, timedelta
import logging

from urllib.parse import quote

from aiohttp import ClientTimeout
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import API, DOMAIN, GRID, TOP_POOL

LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]


async def _token(hass: HomeAssistant) -> str:
    """The public Web API token of Spotcast's default account."""
    from custom_components.spotcast.spotify import SpotifyAccount
    from custom_components.spotcast.utils import get_account_entry

    account = await SpotifyAccount.async_from_config_entry(hass, get_account_entry(hass))
    return await account.async_get_token("public")


def _image(images: list | None) -> str | None:
    """The smallest picture of at least 160 px (a 3x3 tile), else the biggest there is."""
    images = [i for i in images or [] if i.get("url")]
    if not images:
        return None
    images.sort(key=lambda i: i.get("width") or 0)
    return next((i["url"] for i in images if (i.get("width") or 0) >= 160), images[-1]["url"])


class SpotifyLists(DataUpdateCoordinator):
    """Fetches both lists. data = {"top": [...], "recent": [...]}, items {name, uri, type, image, detail}."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, LOGGER, name=DOMAIN, update_interval=timedelta(minutes=30))
        self.top_pool: list[dict] = []
        self.top_day: date | None = None
        self.artist_images: dict[str, str | None] = {}

    async def _get(self, token: str, path: str) -> dict:  # scrub:allow
        session = async_get_clientsession(self.hass)
        async with session.get(API + path, headers={"Authorization": "Bearer " + token}, timeout=ClientTimeout(total=20)) as response:
            if response.status != 200:
                raise UpdateFailed(f"Spotify {path.split('?')[0]} answered {response.status}")
            return await response.json()

    async def _async_update_data(self) -> dict:
        try:
            token = await _token(self.hass)
        except Exception as exc:  # Spotcast not loaded or its login failed
            raise UpdateFailed(f"No Spotify token from Spotcast: {exc}") from exc
        if self.top_day != date.today() or not self.top_pool:
            await self._fetch_top(token)
        top = self._top_today()
        recent = await self._fetch_recent(token)
        return {"top": top, "recent": recent}

    async def _fetch_top(self, token: str) -> None:  # scrub:allow
        """The last 4 weeks first, filled up from the last 6 months."""
        pool: list[dict] = []
        for time_range in ("short_term", "medium_term"):
            data = await self._get(token, f"/me/top/artists?time_range={time_range}&limit=50")
            for artist in data.get("items", []):
                if artist.get("uri") and all(a["uri"] != artist["uri"] for a in pool):
                    genres = artist.get("genres") or []
                    pool.append({"name": artist.get("name", ""), "uri": artist["uri"], "type": "artist",
                                 "image": _image(artist.get("images")), "detail": genres[0].title() if genres else "Artiest"})
                    self.artist_images[artist["uri"]] = pool[-1]["image"]
            if len(pool) >= TOP_POOL:
                break
        self.top_pool = pool[:TOP_POOL]
        self.top_day = date.today()

    def _top_today(self) -> list[dict]:
        """GRID of the pool, a different block every day (day 1: 1-9, day 2: 10-18, ...)."""
        pool = self.top_pool
        if len(pool) <= GRID:
            return list(pool)
        blocks = (len(pool) + GRID - 1) // GRID
        start = (date.today().toordinal() % blocks) * GRID
        chosen = pool[start:start + GRID]
        return chosen + pool[: GRID - len(chosen)] if len(chosen) < GRID else chosen

    async def _fetch_recent(self, token: str) -> list[dict]:  # scrub:allow
        """Albums and artists you played (as album or artist), newest first; filled up with the artists of the
        songs you heard (from playlists too) when that gives fewer than GRID."""
        data = await self._get(token, "/me/player/recently-played?limit=50")
        played, heard = [], []
        for item in data.get("items", []):
            track = item.get("track") or {}
            context = item.get("context") or {}
            album = track.get("album") or {}
            artists = track.get("artists") or []
            if context.get("type") == "album" and album.get("uri"):
                names = ", ".join(a.get("name", "") for a in album.get("artists", [])[:2])
                played.append({"name": album.get("name", ""), "uri": album["uri"], "type": "album",
                               "image": _image(album.get("images")), "detail": "Album · " + names if names else "Album"})
            elif context.get("type") == "artist":
                artist = next((a for a in artists if a.get("uri") == context.get("uri")), artists[0] if artists else {})
                if artist.get("uri"):
                    played.append({"name": artist.get("name", ""), "uri": artist["uri"], "type": "artist", "image": None, "detail": "Artiest"})
            for artist in artists[:1]:
                if artist.get("uri"):
                    heard.append({"name": artist.get("name", ""), "uri": artist["uri"], "type": "artist", "image": None, "detail": "Artiest"})
        chosen: list[dict] = []
        for entry in played + heard:
            if len(chosen) >= GRID:
                break
            if all(c["uri"] != entry["uri"] for c in chosen):
                chosen.append(entry)
        # Artist pictures: from the top list when there, else one call per artist (kept for later).
        for entry in chosen:
            if entry["type"] != "artist":
                continue
            if entry["uri"] not in self.artist_images:
                try:
                    artist = await self._get(token, "/artists/" + entry["uri"].rsplit(":", 1)[-1])
                    self.artist_images[entry["uri"]] = _image(artist.get("images"))
                except UpdateFailed as exc:
                    LOGGER.debug("No picture for %s: %s", entry["uri"], exc)
                    continue
            entry["image"] = self.artist_images.get(entry["uri"])
        return chosen

    async def async_refresh_all(self) -> None:
        self.top_day = None
        await self.async_refresh()


def _artists(item: dict) -> str:
    return ", ".join(a.get("name", "") for a in (item.get("artists") or [])[:2])


@websocket_api.websocket_command({
    vol.Required("type"): "huis_spotify/search",
    vol.Required("query"): str,
    vol.Optional("limit", default=6): vol.All(int, vol.Range(min=1, max=10)),
})
@websocket_api.async_response
async def ws_search(hass: HomeAssistant, connection, msg: dict) -> None:
    """One Spotify search for songs, artists and albums: {tracks, artists, albums}, items as in the sensors."""
    query = msg["query"].strip()
    result = {"query": query, "tracks": [], "artists": [], "albums": []}
    coordinator = next(iter(hass.data.get(DOMAIN, {}).values()), None)
    if coordinator is None or len(query) < 2:
        connection.send_result(msg["id"], result)
        return
    try:
        token = await _token(hass)
        data = await coordinator._get(token, f"/search?q={quote(query)}&type=track,artist,album&limit={msg['limit']}&market=from_token")
    except Exception as exc:  # no token, Spotify down or a refused request
        connection.send_error(msg["id"], "spotify_failed", str(exc))
        return
    for track in (data.get("tracks") or {}).get("items") or []:
        if track and track.get("uri"):
            result["tracks"].append({"name": track.get("name", ""), "uri": track["uri"], "type": "track",
                                     "image": _image((track.get("album") or {}).get("images")), "detail": _artists(track)})
    for artist in (data.get("artists") or {}).get("items") or []:
        if artist and artist.get("uri"):
            result["artists"].append({"name": artist.get("name", ""), "uri": artist["uri"], "type": "artist",
                                      "image": _image(artist.get("images")), "detail": "Artiest"})
    for album in (data.get("albums") or {}).get("items") or []:
        if album and album.get("uri"):
            year = (album.get("release_date") or "")[:4]
            detail = " · ".join(x for x in (_artists(album), year) if x)
            result["albums"].append({"name": album.get("name", ""), "uri": album["uri"], "type": "album",
                                     "image": _image(album.get("images")), "detail": detail})
    connection.send_result(msg["id"], result)


def _track(item: dict, image: str | None = None) -> dict | None:
    """A song as the cards show it; None for an episode, a local file or a removed song."""
    if not item or item.get("type") != "track" or not item.get("uri") or item.get("is_local"):
        return None
    return {"name": item.get("name", ""), "uri": item["uri"], "detail": _artists(item),
            "image": image or _image((item.get("album") or {}).get("images")), "ms": item.get("duration_ms")}


async def _request(hass: HomeAssistant, token: str, method: str, path: str, body: dict | None = None) -> tuple[int, dict | None]:  # scrub:allow
    session = async_get_clientsession(hass)
    async with session.request(method, API + path, json=body, headers={"Authorization": "Bearer " + token},
                               timeout=ClientTimeout(total=20)) as response:
        data = await response.json(content_type=None) if response.status == 200 else None
        return response.status, data


LIST_CACHE: dict[str, tuple[str, list]] = {}   # context uri --> (snapshot or "", tracks)
MAX_TRACKS = 500


async def _context_tracks(hass: HomeAssistant, token: str, context: dict) -> tuple[str, list] | None:  # scrub:allow
    """(name, tracks) of an album or playlist through the official API; None when Spotify won't list it."""
    kind, uri = context.get("type"), context.get("uri") or ""
    cid = uri.rsplit(":", 1)[-1]
    if kind == "album":
        if uri in LIST_CACHE:
            return LIST_CACHE[uri]
        status, album = await _request(hass, token, "GET", f"/albums/{cid}?market=from_token")
        if status != 200 or not album:
            return None
        image = _image(album.get("images"))
        tracks, page = [], album.get("tracks") or {}
        while True:
            for item in page.get("items") or []:
                item = {**item, "type": item.get("type", "track")}
                if (t := _track(item, image)):
                    tracks.append(t)
            nxt = page.get("next")
            if not nxt or len(tracks) >= MAX_TRACKS:
                break
            status, page = await _request(hass, token, "GET", nxt.replace(API, ""))
            if status != 200 or not page:
                break
        LIST_CACHE[uri] = (album.get("name", ""), tracks)
        return LIST_CACHE[uri]
    if kind == "playlist":
        status, meta = await _request(hass, token, "GET", f"/playlists/{cid}?fields=name,snapshot_id")
        if status != 200 or not meta:
            LOGGER.debug("Playlist %s: Spotify answered %s", cid, status)
            return None
        snapshot = meta.get("snapshot_id") or ""
        cached = LIST_CACHE.get(uri)
        if cached and cached[0] == snapshot:
            return meta.get("name", ""), cached[1]
        tracks, offset = [], 0
        while offset < MAX_TRACKS:
            # Spotify's February 2026 update: /tracks became /items, and an entry's `track` became `item`.
            status, page = await _request(hass, token, "GET", f"/playlists/{cid}/items?limit=100&offset={offset}&market=from_token")
            if status != 200 or not page:
                if offset == 0:
                    return None
                break
            for entry in page.get("items") or []:
                if (t := _track(entry.get("item") or entry.get("track"))):
                    tracks.append(t)
            if not page.get("next"):
                break
            offset += 100
        LIST_CACHE[uri] = (snapshot, tracks)
        return meta.get("name", ""), tracks
    return None


@websocket_api.websocket_command({vol.Required("type"): "huis_spotify/now", vol.Optional("context_uri"): str})
@websocket_api.async_response
async def ws_now(hass: HomeAssistant, connection, msg: dict) -> None:
    """{playing, current, context {type, uri, name}, source 'context' | 'queue', tracks}."""
    try:
        token = await _token(hass)
        status, player = await _request(hass, token, "GET", "/me/player?market=from_token")
    except Exception as exc:
        connection.send_error(msg["id"], "spotify_failed", str(exc))
        return
    if status != 200 or not player or not player.get("item"):
        # Nothing plays: with context_uri (a test, or a list to look at) only that list.
        listed = None
        if msg.get("context_uri"):
            kind = msg["context_uri"].split(":")[1] if msg["context_uri"].count(":") >= 2 else None
            listed = await _context_tracks(hass, token, {"type": kind, "uri": msg["context_uri"]})
        connection.send_result(msg["id"], {"playing": False, "current": None, "source": "context" if listed else None,
                                           "context": {"type": None, "uri": msg.get("context_uri"), "name": listed[0] if listed else None},
                                           "tracks": listed[1] if listed else []})
        return
    current = _track(player.get("item"))
    context = player.get("context") or {}
    result = {"playing": bool(player.get("is_playing")), "current": current, "shuffle": player.get("shuffle_state"),
              "context": {"type": context.get("type"), "uri": context.get("uri"), "name": None}, "source": "queue", "tracks": []}
    try:
        listed = await _context_tracks(hass, token, context) if context.get("uri") else None
        if listed:
            result["context"]["name"], result["tracks"], result["source"] = listed[0], listed[1], "context"
        else:
            status, queue = await _request(hass, token, "GET", "/me/player/queue")
            items = [t for t in ((_track(q) for q in (queue or {}).get("queue") or [])) if t]
            seen, upcoming = set(), []
            for t in items:   # Spotify repeats the queue to fill it up
                if t["uri"] in seen:
                    break
                seen.add(t["uri"])
                upcoming.append(t)
            result["tracks"] = ([current] if current else []) + upcoming
    except Exception as exc:
        LOGGER.debug("Track list failed: %s", exc)
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({
    vol.Required("type"): "huis_spotify/play",
    vol.Required("uri"): str,
    vol.Optional("context_uri"): vol.Any(str, None),
    vol.Optional("skip"): vol.All(int, vol.Range(min=0, max=50)),
})
@websocket_api.async_response
async def ws_play(hass: HomeAssistant, connection, msg: dict) -> None:
    """Jump to a song: inside its album or playlist (context_uri), or `skip` songs ahead in the queue."""
    try:
        token = await _token(hass)
        context = msg.get("context_uri") or ""
        if context and (":album:" in context or ":playlist:" in context):
            status, _ = await _request(hass, token, "PUT", "/me/player/play", {"context_uri": context, "offset": {"uri": msg["uri"]}})
        else:
            status = 204
            for _ in range(msg.get("skip") or 0):
                status, _ = await _request(hass, token, "POST", "/me/player/next")
                if status not in (200, 202, 204):
                    break
    except Exception as exc:
        connection.send_error(msg["id"], "spotify_failed", str(exc))
        return
    if status in (200, 202, 204):
        connection.send_result(msg["id"], {"ok": True})
    else:
        connection.send_error(msg["id"], "spotify_refused", f"Spotify answered {status}")


@websocket_api.websocket_command({vol.Required("type"): "huis_spotify/radio", vol.Required("uri"): str})
@websocket_api.async_response
async def ws_radio(hass: HomeAssistant, connection, msg: dict) -> None:
    """{uri: spotify:playlist:..., name} of the song radio of a track (unofficial endpoint, so it may fail)."""  # scrub:allow
    uri = msg["uri"]
    if not uri.startswith("spotify:track:"):
        connection.send_error(msg["id"], "not_a_track", "Song radio needs a spotify:track: uri")
        return
    try:
        from custom_components.spotcast.spotify import SpotifyAccount
        from custom_components.spotcast.utils import get_account_entry

        account = await SpotifyAccount.async_from_config_entry(hass, get_account_entry(hass))
        private = await account.async_get_token("private")
        session = async_get_clientsession(hass)
        async with session.get(f"https://spclient.wg.spotify.com/inspiredby-mix/v2/seed_to_playlist/{uri}?response-format=json",
                               headers={"Authorization": "Bearer " + private, "Accept": "application/json"},
                               timeout=ClientTimeout(total=15)) as response:
            data = await response.json(content_type=None) if response.status == 200 else None
            status = response.status
    except Exception as exc:
        connection.send_error(msg["id"], "radio_failed", str(exc))
        return
    items = (data or {}).get("mediaItems") or []
    radio = next((i.get("uri") for i in items if str(i.get("uri", "")).startswith("spotify:playlist:")), None)
    if not radio:
        connection.send_error(msg["id"], "radio_failed", f"Spotify answered {status} without a radio playlist")
        return
    connection.send_result(msg["id"], {"uri": radio})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not hass.data.get(DOMAIN + "_ws"):
        websocket_api.async_register_command(hass, ws_radio)
        websocket_api.async_register_command(hass, ws_search)
        websocket_api.async_register_command(hass, ws_now)
        websocket_api.async_register_command(hass, ws_play)
        hass.data[DOMAIN + "_ws"] = True
    coordinator = SpotifyLists(hass)
    await coordinator.async_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    async def nightly(_now) -> None:
        await coordinator.async_refresh_all()

    entry.async_on_unload(async_track_time_change(hass, nightly, hour=4, minute=0, second=0))

    async def refresh(_call: ServiceCall) -> None:
        await coordinator.async_refresh_all()

    if not hass.services.has_service(DOMAIN, "refresh"):
        hass.services.async_register(DOMAIN, "refresh", refresh)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, "refresh")
    return unloaded
