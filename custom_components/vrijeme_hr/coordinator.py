import asyncio
from datetime import timedelta
import logging
import re
import xmltodict
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from .const import (
    ALERTS_UPDATE_INTERVAL,
    BIO_URL,
    CAP_TODAY_URL,
    CAP_TOMORROW_URL,
    CROATIA_URL,
)
from .dhmz import parse_bio, parse_cap

_LOGGER = logging.getLogger(__name__)

# DHMZ sometimes publishes an hour file without some stations, or the feed
# times out for a moment. Keep the last good values this long before going
# unavailable, so one bad poll does not blank every entity.
STALE_GRACE = timedelta(hours=3)

class VrijemeHrvatskaDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching weather feed data."""

    def __init__(self, hass, city, update_interval):
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"vrijeme_hr_{city}",
            update_interval=timedelta(seconds=update_interval),
        )
        
        self.city = city
        self.url = CROATIA_URL
        self._last_ok = None

    def _clean_num(self, value) -> str:
        """Normalize numeric string from XML (remove ANSI/control chars and symbols)."""
        if value is None:
            return ""
        text = str(value).strip()
        # Strip ANSI escape sequences and keep numeric-relevant characters only.
        text = re.sub(r"\x1B\[[0-9;?]*[ -/]*[@-~]", "", text)
        text = re.sub(r"[^0-9+\-.,]", "", text)
        # XML sometimes contains commas as decimal separators.
        return text.replace(",", ".")

    def _to_float(self, value):
        """Convert XML numeric value to float safely."""
        text = self._clean_num(value)
        if not text or text == "-":
            return None
        try:
            return float(text)
        except (TypeError, ValueError):
            return None

    def _to_int(self, value):
        """Convert XML numeric value to int safely."""
        parsed = self._to_float(value)
        if parsed is None:
            return None
        try:
            return int(round(parsed))
        except (TypeError, ValueError):
            return None

    async def _async_update_data(self):
        """Fetch data from source feed."""
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(self.url, timeout=30) as response:
                if response.status != 200:
                    raise UpdateFailed(f"Error fetching data: {response.status}")

                xml_data = await response.text()
                data = xmltodict.parse(xml_data)

                # Find selected city in feed.
                city_data = None
                for grad in data["Hrvatska"]["Grad"]:
                    if grad["GradIme"] == self.city:
                        city_data = grad
                        break

                if city_data is None:
                    raise UpdateFailed(f"City {self.city} not found in data")

                pod = city_data.get("Podatci", {})
                previous = self.data if isinstance(self.data, dict) else {}
                wind_direction = str(pod.get("VjetarSmjer", "")).strip()
                if wind_direction in {"", "-"}:
                    wind_direction = None
                vrijeme_raw = str(pod.get("Vrijeme", "")).strip()
                pressure_tendency = self._to_float(pod.get("TlakTend"))
                if pressure_tendency is None:
                    pressure_tendency = previous.get("pressure_tendency")

                self._last_ok = dt_util.utcnow()
                return {
                    "temperature": self._to_float(pod.get("Temp")),
                    "humidity": self._to_int(pod.get("Vlaga")),
                    "pressure": self._to_float(pod.get("Tlak")),
                    "pressure_tendency": pressure_tendency,
                    "wind_speed": self._to_float(pod.get("VjetarBrzina")),
                    "wind_direction": wind_direction,
                    "vrijeme": vrijeme_raw.lower() if vrijeme_raw not in {"", "-"} else "",
                    "latitude": self._to_float(city_data.get("Lat")),
                    "longitude": self._to_float(city_data.get("Lon")),
                }

        except Exception as err:
            now = dt_util.utcnow()
            if isinstance(self.data, dict) and self._last_ok and now - self._last_ok < STALE_GRACE:
                _LOGGER.warning(
                    "DHMZ feed problem for %s (%s); keeping data from %s",
                    self.city, err, dt_util.as_local(self._last_ok).strftime("%H:%M"),
                )
                return self.data
            raise UpdateFailed(f"Error fetching data: {err}") from err


class VrijemeHrvatskaAlertsCoordinator(DataUpdateCoordinator):
    """Fetch DHMZ warnings (CAP, today and tomorrow) and the biometeorological forecast."""

    def __init__(self, hass, city, area, region):
        super().__init__(
            hass,
            _LOGGER,
            name=f"vrijeme_hr_alerts_{city}",
            update_interval=timedelta(seconds=ALERTS_UPDATE_INTERVAL),
        )
        self.area = area
        self.region = region

    async def _fetch(self, session, url):
        async with session.get(url, timeout=30) as response:
            if response.status != 200:
                raise UpdateFailed(f"{url}: HTTP {response.status}")
            return await response.text()

    async def _async_update_data(self):
        session = async_get_clientsession(self.hass)
        previous = self.data if isinstance(self.data, dict) else {}
        urls = []
        if self.area:
            urls += [CAP_TODAY_URL, CAP_TOMORROW_URL]
        if self.region:
            urls.append(BIO_URL)
        results = await asyncio.gather(*(self._fetch(session, u) for u in urls), return_exceptions=True)
        texts = dict(zip(urls, results))
        failed = [u for u, r in texts.items() if isinstance(r, Exception)]
        if urls and len(failed) == len(urls):
            raise UpdateFailed(f"All DHMZ feeds failed: {texts[failed[0]]}")
        for url in failed:
            _LOGGER.warning("DHMZ feed %s failed, keeping previous data: %s", url, texts[url])

        data = {"area": self.area, "region": self.region}
        try:
            for key, url in (("today", CAP_TODAY_URL), ("tomorrow", CAP_TOMORROW_URL)):
                if not self.area:
                    data[key] = {"hr": [], "en": []}
                elif url in failed:
                    data[key] = previous.get(key, {"hr": [], "en": []})
                else:
                    data[key] = await self.hass.async_add_executor_job(parse_cap, texts[url], self.area)
            if not self.region:
                data["bio"] = {"issued": "", "days": []}
            elif BIO_URL in failed:
                data["bio"] = previous.get("bio", {"issued": "", "days": []})
            else:
                data["bio"] = await self.hass.async_add_executor_job(parse_bio, texts[BIO_URL], self.region)
        except Exception as err:
            raise UpdateFailed(f"Error parsing DHMZ feeds: {err}") from err
        return data
