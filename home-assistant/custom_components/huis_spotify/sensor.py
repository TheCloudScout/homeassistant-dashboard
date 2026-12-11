"""Two sensors: the state is the number of items, attribute `items` holds them (not recorded)."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

LISTS = {"top": ("Spotify top artiesten", "mdi:account-music"), "recent": ("Spotify onlangs gespeeld", "mdi:history")}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    add(SpotifyListSensor(coordinator, entry, key) for key in LISTS)


class SpotifyListSensor(CoordinatorEntity, SensorEntity):
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, coordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self.key = key
        self._attr_name, self._attr_icon = LISTS[key]
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def available(self) -> bool:
        # The last good list stays when a refresh fails.
        return bool(self.coordinator.data)

    @property
    def native_value(self) -> int | None:
        return len(self.coordinator.data.get(self.key, [])) if self.coordinator.data else None

    @property
    def extra_state_attributes(self) -> dict:
        items = self.coordinator.data.get(self.key, []) if self.coordinator.data else []
        return {"items": items, "last_ok": self.coordinator.last_update_success}
