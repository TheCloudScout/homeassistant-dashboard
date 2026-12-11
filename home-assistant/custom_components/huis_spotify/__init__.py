"""Huis Spotify: your top artists and recently played albums and artists, for buttons on the Huis dashboard.

Uses the Spotify login of Spotcast (its public Web API token, scopes user-top-read and user-read-recently-played)
and only the official Web API. The recently played list refreshes every 30 minutes, the top artists once a day
(at 04:00 and at start-up): they rotate through the top TOP_POOL, GRID per day. Service huis_spotify.refresh
fetches both now.
Websocket command huis_spotify/search {query, limit}: songs, artists and albums in one Spotify search, with covers.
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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not hass.data.get(DOMAIN + "_ws"):
        websocket_api.async_register_command(hass, ws_search)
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
