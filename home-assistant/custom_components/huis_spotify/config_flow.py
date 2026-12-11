"""One entry, nothing to fill in: the Spotify login comes from Spotcast."""

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class HuisSpotifyFlow(ConfigFlow, domain=DOMAIN):
    """Adds the single Huis Spotify entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        return self.async_create_entry(title="Huis Spotify", data={})
