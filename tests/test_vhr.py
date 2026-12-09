from pathlib import Path
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.vrijeme_hr.const import CROATIA_URL, CAP_TODAY_URL, CAP_TOMORROW_URL, BIO_URL

W = Path(__file__).parent / "fixtures"
def rd(n): return (W / n).read_text(encoding="utf-8")
def st(hass, key):
    eid = er.async_get(hass).async_get_entity_id("sensor", "vrijeme_hr", f"vrijeme_hr_Zagreb-Maksimir_{key}")
    return hass.states.get(eid) if eid else None

async def _setup(hass, aioclient_mock, options=None, old_ids=True, cap_ok=True):
    aioclient_mock.get(CROATIA_URL, text=rd("hrvatska_n.xml"))
    if cap_ok:
        aioclient_mock.get(CAP_TODAY_URL, text=rd("cap_hr_today.xml"))
    else:
        aioclient_mock.get(CAP_TODAY_URL, status=500)
    aioclient_mock.get(CAP_TOMORROW_URL, text=rd("cap_sutra.xml"))
    aioclient_mock.get(BIO_URL, text=rd("bio_novo.xml"))
    entry = MockConfigEntry(domain="vrijeme_hr", title="Vrijeme.hr Zagreb-Maksimir",
        data={"city": "Zagreb-Maksimir", "integration_type": "both", "update_interval": 3600,
              "sensor_options": ["temperature", "pressure", "pressure_tendency"]}, options=options or {})
    entry.add_to_hass(hass)
    reg = er.async_get(hass)
    if old_ids:
        reg.async_get_or_create("sensor", "vrijeme_hr", "vrijeme_Zagreb-Maksimir_pressure", config_entry=entry, suggested_object_id="zagreb_maksimir_pressure")
        reg.async_get_or_create("weather", "vrijeme_hr", "vrijeme_weather_Zagreb-Maksimir", config_entry=entry, suggested_object_id="vrijeme_hr_zagreb_maksimir")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, reg

async def test_migration_and_alerts(hass, aioclient_mock):
    entry, reg = await _setup(hass, aioclient_mock)
    ents = sorted(e.entity_id + "=" + e.unique_id for e in er.async_entries_for_config_entry(reg, entry.entry_id))
    print("\n".join(ents))
    assert reg.async_get("sensor.zagreb_maksimir_pressure").unique_id == "vrijeme_hr_Zagreb-Maksimir_pressure"
    assert reg.async_get("weather.vrijeme_hr_zagreb_maksimir").unique_id == "vrijeme_hr_Zagreb-Maksimir"
    assert not any(e.entity_id.endswith("_2") for e in er.async_entries_for_config_entry(reg, entry.entry_id))
    assert float(hass.states.get("sensor.zagreb_maksimir_pressure").state) > 900
    w = st(hass,"warnings")
    print(w.state, w.attributes["highest_level"], w.attributes["today_en"][0]["event"])
    assert w.state == "1"
    assert st(hass,"warning_level").state == "yellow"
    b = st(hass,"biometeo")
    print(b.state, b.attributes["region_name"])
    assert b.state == "2"
    assert hass.states.get("weather.vrijeme_hr_zagreb_maksimir") is not None

async def test_alerts_off(hass, aioclient_mock):
    entry, reg = await _setup(hass, aioclient_mock, options={"warning_area": "", "bio_region": ""}, old_ids=False)
    assert st(hass,"warnings") is None
    assert st(hass,"temperature") is not None

async def test_cap_down_keeps_weather(hass, aioclient_mock):
    entry, reg = await _setup(hass, aioclient_mock, old_ids=False, cap_ok=False)
    assert st(hass,"pressure") is not None
    assert st(hass,"biometeo").state == "2"
    assert st(hass,"warnings").state == "0"

async def test_options_flow(hass, aioclient_mock):
    entry, reg = await _setup(hass, aioclient_mock, old_ids=False)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    print(r["data_schema"].schema.keys())
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"update_interval": 3600, "warning_area": "Zagrebačka", "bio_region": "off"})
    assert r["type"] == "create_entry", r
    await hass.async_block_till_done()
    assert entry.options == {"update_interval": 3600, "warning_area": "Zagrebačka", "bio_region": ""}
    assert st(hass,"warnings").attributes["area"] == "Zagrebačka"

async def test_city_missing_keeps_last_data(hass, aioclient_mock):
    """DHMZ sometimes publishes an hour file without the station: keep the last values."""
    entry, reg = await _setup(hass, aioclient_mock, old_ids=False)
    before = st(hass, "temperature").state
    assert before not in ("unavailable", "unknown")
    aioclient_mock.clear_requests()
    aioclient_mock.get(CROATIA_URL, text=rd("hrvatska_n.xml").replace("Zagreb-Maksimir", "Zagreb-Nema"))
    from custom_components.vrijeme_hr.coordinator import VrijemeHrvatskaDataUpdateCoordinator
    coords = [c for c in _find_coords(hass, entry) if isinstance(c, VrijemeHrvatskaDataUpdateCoordinator)]
    assert coords
    await coords[0].async_refresh()
    await hass.async_block_till_done()
    assert st(hass, "temperature").state == before

def _find_coords(hass, entry):
    out = []
    stack = [hass.data.get("vrijeme_hr", {})]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            stack.extend(o.values())
        elif isinstance(o, (list, tuple)):
            stack.extend(o)
        elif hasattr(o, "async_refresh"):
            out.append(o)
    rd_ = getattr(entry, "runtime_data", None)
    if rd_ is not None:
        stack = [rd_]
        while stack:
            o = stack.pop()
            if hasattr(o, "async_refresh"):
                out.append(o)
            elif isinstance(o, dict):
                stack.extend(o.values())
            elif isinstance(o, (list, tuple)):
                stack.extend(o)
            elif hasattr(o, "__dict__"):
                stack.extend(v for v in vars(o).values() if hasattr(v, "async_refresh") or isinstance(v, (dict, list, tuple)))
    return out
