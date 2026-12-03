"""Support for Vrijeme HR sensors."""
import logging
from typing import Any, Optional

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfTemperature,
    PERCENTAGE,
    UnitOfPressure,
    UnitOfSpeed,
)
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    SENSOR_TYPES,
    CONF_INTEGRATION_TYPE,
    CONF_SENSOR_OPTIONS,  # Changed from CONF_SENSORS to CONF_SENSOR_OPTIONS
    BIO_REGIONS,
    WARNING_LEVELS,
    ATTRIBUTION,
)
from .dhmz import highest_level

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities):
    """Set up the Vrijeme HR sensor."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    
    try:
        # Determine which sensors to create based on integration type
        if entry.data[CONF_INTEGRATION_TYPE] == "weather":
            # Weather only: this platform is loaded just for the DHMZ warning sensors
            available_sensors = {}
        elif entry.data[CONF_INTEGRATION_TYPE] == "both":
            # If "both", only create selected sensors
            selected_sensors = entry.data.get(CONF_SENSOR_OPTIONS, [])
            available_sensors = {k: v for k, v in SENSOR_TYPES.items() if k in selected_sensors}
        else:
            # If "sensor", create all sensors
            available_sensors = SENSOR_TYPES

        entities = []
        for sensor_type, sensor_info in available_sensors.items():
            entities.append(
                VrijemeHrvatskaSensor(
                    coordinator,
                    sensor_type,
                    sensor_info,
                    entry.data["city"]
                )
            )

        alerts = hass.data[DOMAIN][entry.entry_id].get("alerts")
        if alerts is not None:
            city = entry.data["city"]
            if alerts.area:
                entities.append(VrijemeHrvatskaWarningsSensor(alerts, city))
                entities.append(VrijemeHrvatskaWarningLevelSensor(alerts, city))
            if alerts.region:
                entities.append(VrijemeHrvatskaBioSensor(alerts, city))

        if entities:
            async_add_entities(entities)
            _LOGGER.info("Successfully set up %d sensors for %s", len(entities), entry.data["city"])
        else:
            _LOGGER.warning("No sensors to set up for %s based on configuration", entry.data["city"])
        
    except Exception as err:
        _LOGGER.error("Error setting up Vrijeme HR sensors: %s", err, exc_info=True)
        raise

class VrijemeHrvatskaSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Vrijeme HR sensor."""

    def __init__(self, coordinator, sensor_type, sensor_info, city):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._sensor_type = sensor_type
        self._sensor_info = sensor_info
        self._city = city
        self._attr_unique_id = f"vrijeme_hr_{city}_{sensor_type}"
        self._attr_name = f"{city} {sensor_info['name']}"
        self._attr_native_unit_of_measurement = sensor_info["unit"]
        self._attr_device_class = sensor_info["device_class"]
        self._attr_state_class = sensor_info["state_class"]
        self._attr_icon = sensor_info["icon"]

        # Add attribution
        self._attr_attribution = "Data provided by DHMZ (Croatian Meteorological and Hydrological Service)"
        
        # Add device info
        self._attr_device_info = {
            "identifiers": {(DOMAIN, city)},
            "name": f"Vrijeme HR {city}",
            "manufacturer": "DHMZ",
            "model": "Weather Station",
            "configuration_url": "https://meteo.hr/",
        }

    @property
    def native_value(self):
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            _LOGGER.debug("%s: Coordinator data is None", self._attr_name)
            return None
            
        # Special handling for condition sensor - look for "vrijeme" key instead and convert it
        if self._sensor_type == "condition":
            vrijeme = self.coordinator.data.get("vrijeme")
            if vrijeme is None or vrijeme == '-':
                return None
            from .const import get_weather_condition
            value = get_weather_condition(vrijeme)
        else:
            value = self.coordinator.data.get(self._sensor_type)
        
        _LOGGER.debug("%s: Raw value from coordinator: %s", self._attr_name, value)
        
        # Return None if value is None or '-'
        if value is None or value == '-':
            return None
            
        # Special handling for different sensor types
        if self._sensor_type == "wind_direction":
            # Return wind direction as degrees
            direction_map = {
                "N": 0, "NNE": 22.5, "NE": 45, "ENE": 67.5,
                "E": 90, "ESE": 112.5, "SE": 135, "SSE": 157.5,
                "S": 180, "SSW": 202.5, "SW": 225, "WSW": 247.5,
                "W": 270, "WNW": 292.5, "NW": 315, "NNW": 337.5,
                "C": None  # Handle 'C' by returning None
            }
            converted_value = direction_map.get(value, None)
            _LOGGER.debug("%s: Converted wind direction from %s to %s", 
                        self._attr_name, value, converted_value)
            return converted_value
            
        elif self._sensor_type == "pressure_tendency":
            converted_value = self._process_pressure_trend(value)
            _LOGGER.debug("%s: Converted pressure tendency from %s to %s", 
                        self._attr_name, value, converted_value)
            return converted_value
        
        _LOGGER.debug("%s: Returning value: %s", self._attr_name, value)    
        return value

    def _process_pressure_trend(self, value: str) -> Optional[float]:
        """Process pressure trend value."""
        if value is None or value == "-" or value == "":
            return None
        try:
            trend = float(value)
            # Explicitly return 0.0 if the value is zero
            return 0.0 if trend == 0 else trend
        except (ValueError, TypeError):
            _LOGGER.warning("Invalid pressure trend value: %s", value)
            return None



def _device_info(city):
    return {
        "identifiers": {(DOMAIN, city)},
        "name": f"Vrijeme HR {city}",
        "manufacturer": "DHMZ",
        "model": "Weather Station",
        "configuration_url": "https://meteo.hr/",
    }


class _AlertsBase(CoordinatorEntity, SensorEntity):
    """Common bits of the DHMZ warning and biometeo sensors."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator, city, key, name, icon):
        super().__init__(coordinator)
        self._city = city
        self._attr_unique_id = f"vrijeme_hr_{city}_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_info = _device_info(city)

    @property
    def _d(self) -> dict:
        return self.coordinator.data or {}

    def _list(self, day: str, lang: str) -> list:
        return (self._d.get(day) or {}).get(lang) or []


class VrijemeHrvatskaWarningsSensor(_AlertsBase):
    """Number of DHMZ warnings for the area today; details in attributes."""

    def __init__(self, coordinator, city):
        super().__init__(coordinator, city, "warnings", "Warnings", "mdi:alert-outline")

    @property
    def native_value(self):
        return len(self._list("today", "hr") or self._list("today", "en"))

    @property
    def icon(self):
        return "mdi:alert" if self.native_value else "mdi:alert-outline"

    @property
    def extra_state_attributes(self):
        return {
            "area": self._d.get("area"),
            "highest_level": highest_level(self._list("today", "hr") or self._list("today", "en")),
            "highest_level_tomorrow": highest_level(self._list("tomorrow", "hr") or self._list("tomorrow", "en")),
            "today": self._list("today", "hr"),
            "tomorrow": self._list("tomorrow", "hr"),
            "today_en": self._list("today", "en"),
            "tomorrow_en": self._list("tomorrow", "en"),
            "source": "https://meteo.hr/upozorenja.php",
        }


class VrijemeHrvatskaWarningLevelSensor(_AlertsBase):
    """Highest DHMZ warning level for the area today: none, yellow, orange or red."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = WARNING_LEVELS

    def __init__(self, coordinator, city):
        super().__init__(coordinator, city, "warning_level", "Warning Level", "mdi:alert-octagon-outline")

    @property
    def native_value(self):
        return highest_level(self._list("today", "hr") or self._list("today", "en"))


class VrijemeHrvatskaBioSensor(_AlertsBase):
    """DHMZ biometeorological forecast: the region's index today, texts in attributes."""

    def __init__(self, coordinator, city):
        super().__init__(coordinator, city, "biometeo", "Biometeorological Forecast", "mdi:heart-pulse")

    @property
    def _days(self) -> list:
        return (self._d.get("bio") or {}).get("days") or []

    @property
    def native_value(self):
        days = self._days
        return days[0].get("index") if days else None

    @property
    def extra_state_attributes(self):
        days = self._days
        region = self._d.get("region")
        return {
            "region": region,
            "region_name": BIO_REGIONS.get(region, region),
            "issued": (self._d.get("bio") or {}).get("issued"),
            "date": days[0]["date"] if days else None,
            "text": days[0]["text"] if days else None,
            "tomorrow_index": days[1]["index"] if len(days) > 1 else None,
            "tomorrow_text": days[1]["text"] if len(days) > 1 else None,
            "days": days,
            "language": "hr",
        }
