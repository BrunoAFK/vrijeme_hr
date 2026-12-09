"""Parser tests for the DHMZ CAP feed (custom_components/vrijeme_hr/dhmz.py)."""
from custom_components.vrijeme_hr.dhmz import parse_cap


def _info(lang, event, level, kind, area="Grad Zagreb"):
    return f"""<info><language>{lang}</language><event>{event}</event>
<onset>2026-12-10T00:00:00+01:00</onset><expires>2026-12-11T00:00:00+01:00</expires>
<description>x</description><instruction></instruction>
<parameter><valueName>awareness_level</valueName><value>{level}</value></parameter>
<parameter><valueName>awareness_type</valueName><value>{kind}</value></parameter>
<area><areaDesc>{area}</areaDesc></area></info>"""


def _cap(*infos):
    return '<?xml version="1.0" encoding="UTF-8"?><alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">' + "".join(infos) + "</alert>"


def test_green_entries_are_not_warnings():
    # since 2026-12-09 DHMZ lists every hazard for tomorrow at level green ("Nema upozorenja!")
    xml = _cap(
        _info("hr", "Zeleno upozorenje za vjetar", "1; green; Minor", "1; Wind"),
        _info("en-GB", "Green wind warning", "1; green; Minor", "1; Wind"),
        _info("hr", "Zeleno upozorenje za grmljavinsku oluju", "1; green; Minor", "3; Thunderstorm"),
    )
    assert parse_cap(xml, "Grad Zagreb") == {"hr": [], "en": []}


def test_real_warnings_stay_with_a_lower_case_type():
    xml = _cap(
        _info("hr", "Zeleno upozorenje za kišu", "1; green; Minor", "10; Rain"),
        _info("hr", "Narančasto upozorenje za vjetar", "3; orange; Severe", "1; Wind"),
        _info("hr", "Žuto upozorenje za snijeg/poledicu", "2; yellow; Moderate", "2; snow-ice"),
    )
    hr = parse_cap(xml, "Grad Zagreb")["hr"]
    assert [(w["level"], w["type"]) for w in hr] == [("orange", "wind"), ("yellow", "snow-ice")]
