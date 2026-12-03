"""Constants for the Vrijeme HR integration."""
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfTemperature,
    PERCENTAGE,
    UnitOfPressure,
    UnitOfSpeed,
)

DOMAIN = "vrijeme_hr"
CONF_CITY = "city"
CONF_COUNTRY = "country"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_INTEGRATION_TYPE = "integration_type"
CONF_WEATHER_SENSORS = "weather_sensors"  # instead of sensor_options

DEFAULT_UPDATE_INTERVAL = 3600

# DHMZ warnings (CAP) and biometeorological forecast
CONF_WARNING_AREA = "warning_area"
CONF_BIO_REGION = "bio_region"
CAP_TODAY_URL = "https://meteo.hr/upozorenja/cap_hr_today.xml"
CAP_TOMORROW_URL = "https://meteo.hr/upozorenja/cap_hr_tomorrow.xml"
BIO_URL = "https://prognoza.hr/bio_novo.xml"
ALERTS_UPDATE_INTERVAL = 900
WARNING_LEVELS = ["none", "yellow", "orange", "red"]

# Areas as DHMZ names them in the CAP feed (counties, the city of Zagreb and sea areas).
WARNING_AREAS = [
    "Bjelovarsko-bilogorska", "Brodsko-posavska", "Dubrovačko-neretvanska", "Grad Zagreb",
    "Istarska", "Karlovačka", "Koprivničko-križevačka", "Krapinsko-zagorska", "Ličko-senjska",
    "Međimurska", "Osječko-baranjska", "Požeško-slavonska", "Primorsko-goranska",
    "Sisačko-moslavačka", "Splitsko-dalmatinska", "Šibensko-kninska", "Varaždinska",
    "Virovitičko-podravska", "Vukovarsko-srijemska", "Zadarska", "Zagrebačka",
    "Zapadna obala Istre", "Kvarner i Kvarnerić", "Velebitski kanal", "Sjeverna Dalmacija",
    "Srednja Dalmacija", "Južna Dalmacija",
]

# Regions of the DHMZ biometeorological forecast.
BIO_REGIONS = {
    "istocna": "Istočna Hrvatska",
    "sredisnja": "Središnja Hrvatska",
    "gorska": "Gorska Hrvatska",
    "sjevernijadran": "Sjeverni Jadran",
    "juznijadran": "Južni Jadran",
}

# Best guess from the station name; the user can change both in the options.
CITY_ALERT_DEFAULTS = [
    ("zagreb", "Grad Zagreb", "sredisnja"),
    ("split", "Splitsko-dalmatinska", "juznijadran"),
    ("makarska", "Splitsko-dalmatinska", "juznijadran"),
    ("hvar", "Splitsko-dalmatinska", "juznijadran"),
    ("dubrovnik", "Dubrovačko-neretvanska", "juznijadran"),
    ("ploče", "Dubrovačko-neretvanska", "juznijadran"),
    ("rijeka", "Primorsko-goranska", "sjevernijadran"),
    ("mali lošinj", "Primorsko-goranska", "sjevernijadran"),
    ("krk", "Primorsko-goranska", "sjevernijadran"),
    ("pula", "Istarska", "sjevernijadran"),
    ("pazin", "Istarska", "sjevernijadran"),
    ("poreč", "Istarska", "sjevernijadran"),
    ("zadar", "Zadarska", "sjevernijadran"),
    ("šibenik", "Šibensko-kninska", "juznijadran"),
    ("knin", "Šibensko-kninska", "juznijadran"),
    ("osijek", "Osječko-baranjska", "istocna"),
    ("vukovar", "Vukovarsko-srijemska", "istocna"),
    ("gradište", "Vukovarsko-srijemska", "istocna"),
    ("slavonski brod", "Brodsko-posavska", "istocna"),
    ("požega", "Požeško-slavonska", "istocna"),
    ("virovitica", "Virovitičko-podravska", "istocna"),
    ("daruvar", "Bjelovarsko-bilogorska", "sredisnja"),
    ("bjelovar", "Bjelovarsko-bilogorska", "sredisnja"),
    ("koprivnica", "Koprivničko-križevačka", "sredisnja"),
    ("križevci", "Koprivničko-križevačka", "sredisnja"),
    ("varaždin", "Varaždinska", "sredisnja"),
    ("čakovec", "Međimurska", "sredisnja"),
    ("krapina", "Krapinsko-zagorska", "sredisnja"),
    ("sisak", "Sisačko-moslavačka", "sredisnja"),
    ("karlovac", "Karlovačka", "sredisnja"),
    ("ogulin", "Karlovačka", "gorska"),
    ("gospić", "Ličko-senjska", "gorska"),
    ("senj", "Ličko-senjska", "sjevernijadran"),
    ("parg", "Primorsko-goranska", "gorska"),
    ("delnice", "Primorsko-goranska", "gorska"),
]


def default_alert_settings(city: str) -> tuple[str, str]:
    """Guess the warning area and biometeo region for a DHMZ station name."""
    name = (city or "").lower()
    for prefix, area, region in CITY_ALERT_DEFAULTS:
        if name.startswith(prefix) or prefix in name:
            return area, region
    return "", ""

CROATIA_URL = "https://vrijeme.hr/hrvatska_n.xml"
EUROPE_URL = "https://vrijeme.hr/europa_n.xml"

SUPPORTED_COUNTRIES = {
    "croatia": "Croatia (Hrvatska)"
}

INTEGRATION_TYPES = ["sensor", "weather", "both"]
CONF_SENSOR_OPTIONS = "sensor_options"

AVAILABLE_SENSORS = {
    "temperature": "Temperature",
    "humidity": "Humidity",
    "pressure": "Pressure",
    "pressure_tendency": "Pressure Tendency",
    "wind_speed": "Wind Speed",
    "wind_direction": "Wind Direction",
    "condition": "Weather Condition",
    "latitude": "Latitude",
    "longitude": "Longitude"
}

SENSOR_TYPES = {
    "temperature": {
        "name": AVAILABLE_SENSORS["temperature"],
        "unit": UnitOfTemperature.CELSIUS,
        "icon": "mdi:thermometer",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "state_class": SensorStateClass.MEASUREMENT,
    },
    "humidity": {
        "name": AVAILABLE_SENSORS["humidity"],
        "unit": PERCENTAGE,
        "icon": "mdi:water-percent",
        "device_class": SensorDeviceClass.HUMIDITY,
        "state_class": SensorStateClass.MEASUREMENT,
    },
    "pressure": {
        "name": AVAILABLE_SENSORS["pressure"],
        "unit": UnitOfPressure.HPA,
        "icon": "mdi:gauge",
        "device_class": SensorDeviceClass.PRESSURE,
        "state_class": SensorStateClass.MEASUREMENT,
    },
    "pressure_tendency": {
        "name": AVAILABLE_SENSORS["pressure_tendency"],
        "unit": UnitOfPressure.HPA,
        "icon": "mdi:trending-up",
        "device_class": SensorDeviceClass.PRESSURE,
        "state_class": SensorStateClass.MEASUREMENT,
    },
    "wind_speed": {
        "name": AVAILABLE_SENSORS["wind_speed"],
        "unit": UnitOfSpeed.KILOMETERS_PER_HOUR,
        "icon": "mdi:weather-windy",
        "device_class": None,
        "state_class": SensorStateClass.MEASUREMENT,
    },
    "wind_direction": {
        "name": AVAILABLE_SENSORS["wind_direction"],
        "unit": "°",
        "icon": "mdi:compass",
        "device_class": None,
        "state_class": None,  
    },
    "condition": {
        "name": AVAILABLE_SENSORS["condition"],
        "unit": None,
        "icon": "mdi:weather-partly-cloudy",
        "device_class": None,
        "state_class": None,
    },
    "latitude": {
        "name": AVAILABLE_SENSORS["latitude"],
        "unit": "°",
        "icon": "mdi:latitude",
        "device_class": None,
        "state_class": None,
    },
    "longitude": {
        "name": AVAILABLE_SENSORS["longitude"],
        "unit": "°",
        "icon": "mdi:longitude",
        "device_class": None,
        "state_class": None,
    }
}

ATTRIBUTION = "Data provided by DHMZ (Croatian Meteorological and Hydrological Service)"
MANUFACTURER = "DHMZ"

WEATHER_MAPPING = {
    # Clear & Sunny conditions
    "vedro": "clear-night",  # when it's clear at night
    "sunčano": "sunny",
    
    # Cloudy conditions
    "potpuno oblačno": "cloudy",
    "pretežno oblačno": "cloudy",
    
    # Partly cloudy conditions
    "pretežno vedro": "partlycloudy",
    "umjereno oblačno": "partlycloudy",
    
    # Foggy conditions
    "magla": "fog",
    "maglovito": "fog",
    
    # Rain conditions
    "slaba kiša": "rainy",
    "kiša": "rainy",
    "jaka kiša": "pouring",
    
    # Snow conditions
    "slab snijeg": "snowy",
    "snijeg": "snowy",
    
    # Lightning/Storm conditions
    "grmljavina": "lightning",
    "munja": "lightning",
    "grmljavina, kiša": "lightning-rainy",
    
    # Hail
    "tuča": "hail",
    
    # Wind conditions
    "povjetarac": "windy",
    "lahor": "windy",
    "jak vjetar": "windy",
    "vjetrovito": "windy",
    "slab vjetar": "windy",
    "umjeren vjetar": "windy",
    "umjereno jak vjetar": "windy",
}

def get_weather_condition(vrijeme: str) -> str:
    """Get the weather condition based on the vrijeme value."""
    # First check for exact matches
    if vrijeme in WEATHER_MAPPING:
        return WEATHER_MAPPING[vrijeme]
    
    # Check for combined conditions
    conditions = vrijeme.split(',')
    if len(conditions) > 1:
        # Check for wind + cloudy combinations
        wind_conditions = {"povjetarac", "lahor", "jak vjetar", "vjetrovito", "slab vjetar", "umjeren vjetar", "umjereno jak vjetar"}
        cloud_conditions = {"potpuno oblačno", "pretežno oblačno"}
        
        conditions = {cond.strip() for cond in conditions}
        if conditions & wind_conditions and conditions & cloud_conditions:
            return "windy-cloudy"
    
    # If no match found, return exceptional
    return "exceptional"
