# Huis Spotify

A small custom integration behind the Spotify buttons on the Muziek page of the Huis dashboard. It borrows the Spotify login of [Spotcast](https://github.com/Mincka/spotcast) (its public Web API token) and only uses Spotify's official Web API.

- `sensor.spotify_top_artiesten`: your top artists of the last 4 weeks, filled up from the last 6 months. The dashboard shows 9 of the top 27, a different block every day (fetched at 04:00).
- `sensor.spotify_onlangs_gespeeld`: the albums and artists you played lately, newest first, filled up with the artists of songs you heard from playlists. Refreshed every 30 minutes.
- Both keep their list in the attribute `items` (`name`, `uri`, `type`, `image`, `detail`), which isn't recorded.
- Service `huis_spotify.refresh` fetches both lists right away.
- Websocket command `huis_spotify/search` (`query`, `limit` 1 to 10): songs, artists and albums in one Spotify search, with covers. The `custom:house-spotify-search-card` in [camera-card.js](../../../www/house/world/camera-card.js) uses it.
- Websocket command `huis_spotify/now`: what plays now and the songs of its album or playlist (up to 500, cached per playlist version). Spotify won't list its own editorial playlists to apps, so then you get the queue. `huis_spotify/play` (`uri` plus `context_uri`, or `skip` for the queue) jumps to a song. The `custom:house-spotify-queue-card` uses both; on Huis it opens from the album art.
- Websocket command `huis_spotify/radio` (`uri` of a song): the song's radio playlist, what Spotify's own apps call "Go to song radio". The official API has no way to do this, so it asks Spotify's internal API (the same way Spotcast itself reads playlist names), with Spotcast's desktop login. It can stop working when Spotify changes that API; the search card then plays the song on its own and lets Spotify's autoplay carry on.
- Spotify's February 2026 API update moved playlist songs from `/playlists/{id}/tracks` to `/playlists/{id}/items`, and each entry's `track` to `item`. This integration reads the new shape.

Why not Spotify's own "Your top mixes" and "Recommended Stations"? Those only exist in the private home feed of Spotify's apps, behind a query that changes with every web player update. Top artists and recently played are official, so this keeps working.

Install: copy this folder to `/config/custom_components/huis_spotify/`, restart Home Assistant and add "Huis Spotify" under Settings > Devices & services. Spotcast must be set up first; its login needs the scopes `user-top-read` and `user-read-recently-played` (Spotcast asks for both).
