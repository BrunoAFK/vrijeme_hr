"""The Vrijeme HR integration."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .const import (
    DOMAIN,
    CONF_INTEGRATION_TYPE,
    CONF_WARNING_AREA,
    CONF_BIO_REGION,
    DEFAULT_UPDATE_INTERVAL,
    default_alert_settings,
)
from .coordinator import VrijemeHrvatskaAlertsCoordinator, VrijemeHrvatskaDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def _async_migrate_unique_ids(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Keep entities created by 1.0.0, whose unique IDs had no "hr_" part.

    1.0.0: sensor "vrijeme_<city>_<type>", weather "vrijeme_weather_<city>".
    1.0.1+: sensor "vrijeme_hr_<city>_<type>", weather "vrijeme_hr_<city>".
    """
    city = entry.data["city"]

    @callback
    def _migrate(entity_entry: er.RegistryEntry):
        uid = entity_entry.unique_id
        if uid.startswith("vrijeme_hr_"):
            return None
        if uid == f"vrijeme_weather_{city}":
            new = f"vrijeme_hr_{city}"
        elif uid.startswith(f"vrijeme_{city}_"):
            new = "vrijeme_hr_" + uid[len("vrijeme_"):]
        else:
            return None
        registry = er.async_get(hass)
        if registry.async_get_entity_id(entity_entry.domain, DOMAIN, new):
            _LOGGER.warning("Not migrating %s: %s already exists", entity_entry.entity_id, new)
            return None
        _LOGGER.info("Migrating %s unique_id %s -> %s", entity_entry.entity_id, uid, new)
        return {"new_unique_id": new}

    await er.async_migrate_entries(hass, entry.entry_id, _migrate)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Vrijeme HR from a config entry."""
    await _async_migrate_unique_ids(hass, entry)

    config = {**entry.data, **entry.options}
    integration_type = config.get(CONF_INTEGRATION_TYPE, "sensor")
    update_interval = int(
        config.get("update_interval", entry.data.get("update_interval", DEFAULT_UPDATE_INTERVAL))
    )

    coordinator = VrijemeHrvatskaDataUpdateCoordinator(
        hass=hass,
        city=entry.data["city"],
        update_interval=update_interval
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        raise ConfigEntryNotReady(f"Initial update failed: {err}") from err

    # DHMZ warnings and biometeorological forecast. Entries made before 1.1.0 have no
    # setting yet, so they get the guess for their station; an empty value turns it off.
    default_area, default_region = default_alert_settings(entry.data["city"])
    area = config.get(CONF_WARNING_AREA, default_area) or ""
    region = config.get(CONF_BIO_REGION, default_region) or ""
    alerts = None
    if area or region:
        alerts = VrijemeHrvatskaAlertsCoordinator(hass, entry.data["city"], area, region)
        # Warnings are extra: a DHMZ outage must not stop the weather entities.
        await alerts.async_refresh()

    platforms = []
    if integration_type in ["sensor", "both"] or alerts is not None:
        platforms.append("sensor")
    if integration_type in ["weather", "both"]:
        platforms.append("weather")

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "alerts": alerts,
        "platforms": platforms
    }

    await hass.config_entries.async_forward_entry_setups(entry, platforms)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(
        entry, hass.data[DOMAIN][entry.entry_id]["platforms"]
    ):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)
