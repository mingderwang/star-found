"""MAST Portal API client: JWST + HST archival cone search.

Uses only the standard library (urllib). Queries the MAST Portal
Mashup API (Mast.Caom.Cone) and normalizes rows to ArchivalMatch dicts::

    {"mission": str, "obs_id": str, "target": str,
     "separation_arcsec": float | None, "url": str | None,
     "filters": str, "stub": bool}

On any network failure (or ``offline=True``) the client falls back to a
deterministic offline stub so pipelines and tests keep working.

Public API:
    cone_search(ra_deg, dec_deg, radius_arcmin=5.0, ...) -> list[dict]
    crossmatch(ra_deg, dec_deg, ...) -> list[dict]  (alias)
"""

from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request

MAST_URL = "https://mast.stsci.edu/api/v0/invoke"
TIMEOUT_S = 30

MISSION_URL = {
    "JWST": "https://mast.stsci.edu/portal/Mashup/Clients/Mast/Portal.html",
    "HST": "https://mast.stsci.edu/portal/Mashup/Clients/Mast/Portal.html",
}


def _angular_sep_arcsec(ra1, dec1, ra2, dec2):
    r1, d1, r2, d2 = (math.radians(v) for v in (ra1, dec1, ra2, dec2))
    cos_c = (math.sin(d1) * math.sin(d2)
             + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2))
    cos_c = max(-1.0, min(1.0, cos_c))
    return math.degrees(math.acos(cos_c)) * 3600.0


def stub_matches(ra_deg, dec_deg, missions=("JWST", "HST")):
    """Deterministic offline stub: one placeholder record per mission."""
    out = []
    for i, mission in enumerate(missions):
        out.append({
            "mission": mission,
            "obs_id": f"STUB-{mission}-000{i + 1}",
            "target": "offline-stub",
            "separation_arcsec": 0.0,
            "url": MISSION_URL.get(mission),
            "filters": "",
            "stub": True,
        })
    return out


def _mast_request(payload, timeout=TIMEOUT_S):
    data = urllib.parse.urlencode({
        "request": json.dumps(payload),
    }).encode("utf-8")
    req = urllib.request.Request(
        MAST_URL, data=data,
        headers={"User-Agent": "star-found-analysis/0.1"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_row(row, ra_deg, dec_deg):
    """Normalize one MAST Caom.Cone row to an ArchivalMatch dict."""
    obs_id = str(row.get("obs_id") or row.get("obsid") or "")
    mission = str(row.get("obs_collection") or row.get("mission") or "UNKNOWN")
    target = str(row.get("target_name") or row.get("target") or "")
    ra = row.get("s_ra")
    dec = row.get("s_dec")
    try:
        sep = (_angular_sep_arcsec(ra_deg, dec_deg, float(ra), float(dec))
               if ra is not None and dec is not None else None)
    except (TypeError, ValueError):
        sep = None
    data_uri = row.get("dataURI") or row.get("dataURL")
    return {
        "mission": mission,
        "obs_id": obs_id,
        "target": target,
        "separation_arcsec": sep,
        "url": ("https://mast.stsci.edu" + data_uri) if data_uri
        and str(data_uri).startswith("/") else data_uri,
        "filters": str(row.get("filters") or ""),
        "stub": False,
    }


def cone_search(ra_deg, dec_deg, radius_arcmin=5.0, missions=("JWST", "HST"),
                timeout=TIMEOUT_S, offline=False):
    """Cone search MAST Caom.Cone for JWST+HST; stub fallback, never raises.

    Returns (matches, meta) where meta has ``stub`` and ``error`` keys.
    """
    ra, dec = float(ra_deg), float(dec_deg)
    if not (0.0 <= ra < 360.0):
        raise ValueError("ra_deg must be in [0, 360)")
    if not (-90.0 <= dec <= 90.0):
        raise ValueError("dec_deg must be in [-90, 90]")
    if radius_arcmin <= 0:
        raise ValueError("radius_arcmin must be positive")
    missions = tuple(missions)
    if offline:
        return stub_matches(ra, dec, missions), {"stub": True, "error": None}
    payload = {
        "service": "Mast.Caom.Cone",
        "params": {"ra": ra, "dec": dec, "radius": float(radius_arcmin) / 60.0},
        "format": "json",
    }
    try:
        resp = _mast_request(payload, timeout=timeout)
    except Exception as exc:  # network down, DNS, HTTP error, bad JSON...
        return (stub_matches(ra, dec, missions),
                {"stub": True, "error": f"{type(exc).__name__}: {exc}"})
    rows = resp.get("data") if isinstance(resp, dict) else None
    if not isinstance(rows, list):
        return (stub_matches(ra, dec, missions),
                {"stub": True, "error": "unexpected MAST response shape"})
    matches = [normalize_row(r, ra, dec) for r in rows if isinstance(r, dict)]
    if missions:
        wanted = {m.upper() for m in missions}
        matches = [m for m in matches if m["mission"].upper() in wanted]
    matches.sort(key=lambda m: (m["separation_arcsec"] is None,
                                m["separation_arcsec"] or 0.0))
    return matches, {"stub": False, "error": None}


def crossmatch(ra_deg, dec_deg, **kwargs):
    """Alias for cone_search (same signature)."""
    return cone_search(ra_deg, dec_deg, **kwargs)
