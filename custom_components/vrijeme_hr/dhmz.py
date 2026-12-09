"""Parsers for DHMZ (meteo.hr) warning and biometeorological feeds.

Pure functions without Home Assistant imports so they can be tested on their own.
"""
from __future__ import annotations

from typing import Any

import xmltodict

LEVELS = ("none", "yellow", "orange", "red")


def _as_list(value: Any) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _param(info: dict, name: str) -> str:
    for p in _as_list(info.get("parameter")):
        if isinstance(p, dict) and p.get("valueName") == name:
            return str(p.get("value") or "")
    return ""


def _clean(text: Any) -> str:
    return " ".join(str(text or "").split())


def cap_areas(xml_text: str) -> list[str]:
    """Return every area name (areaDesc) that appears in a CAP feed."""
    doc = xmltodict.parse(xml_text)
    names: set[str] = set()
    for info in _as_list((doc.get("alert") or {}).get("info")):
        for area in _as_list(info.get("area")):
            name = _clean(area.get("areaDesc")) if isinstance(area, dict) else ""
            if name:
                names.add(name)
    return sorted(names)


def parse_cap(xml_text: str, area: str) -> dict[str, list[dict]]:
    """Return the warnings for one area, split by language ("hr", "en")."""
    out: dict[str, list[dict]] = {"hr": [], "en": []}
    if not xml_text:
        return out
    doc = xmltodict.parse(xml_text)
    wanted = area.strip().lower()
    for info in _as_list((doc.get("alert") or {}).get("info")):
        areas = [_clean(a.get("areaDesc")).lower() for a in _as_list(info.get("area")) if isinstance(a, dict)]
        if wanted not in areas:
            continue
        lang = "en" if str(info.get("language", "")).lower().startswith("en") else "hr"
        level = _param(info, "awareness_level").split(";")
        kind = _param(info, "awareness_type").split(";")
        lvl = level[1].strip().lower() if len(level) > 1 else ""
        # DHMZ also lists every hazard at level green ("Nema upozorenja!", seen
        # since 2026-12-09): green means no warning, so it is not passed on
        if lvl == "green":
            continue
        out[lang].append({
            "event": _clean(info.get("event")),
            "level": lvl,
            "type": kind[1].strip().lower() if len(kind) > 1 else "",
            "onset": _clean(info.get("onset")),
            "expires": _clean(info.get("expires")),
            "description": _clean(info.get("description")),
            "instruction": _clean(info.get("instruction")),
        })
    return out


def highest_level(warnings: list[dict]) -> str:
    best = 0
    for w in warnings:
        lvl = w.get("level", "")
        if lvl in LEVELS:
            best = max(best, LEVELS.index(lvl))
    return LEVELS[best]


def parse_bio(xml_text: str, region: str) -> dict[str, Any]:
    """Return the DHMZ biometeorological forecast for one region.

    Each day has the text (same for the whole country) and the region's index.
    """
    out: dict[str, Any] = {"issued": "", "days": []}
    if not xml_text:
        return out
    doc = xmltodict.parse(xml_text).get("Bioprognoza") or {}
    out["issued"] = _clean(doc.get("Prognozirano"))
    for day in _as_list(doc.get("Podaci")):
        index = None
        for st in _as_list(day.get("station")):
            if isinstance(st, dict) and st.get("@name") == region:
                try:
                    index = int(str(st.get("#text")).strip())
                except (TypeError, ValueError):
                    index = None
        out["days"].append({"date": _clean(day.get("Datum")), "text": _clean(day.get("Tekst")), "index": index})
    return out
