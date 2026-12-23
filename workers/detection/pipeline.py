"""Detection pipeline operating on FITS-like numpy arrays.

All detectors share one source extractor (SEP with photutils/scipy
fallbacks) and emit JSON-serializable Detection dicts with keys:
id, ra, dec, flux, snr, fwhm, ellipticity, kind, score.

Coordinates are WCS-agnostic: catalog entries may carry x/y pixel
positions and/or ra/dec sky positions. When ra/dec are present they
pass through to the Detection; otherwise pixel x/y pass through as
float ra/dec. An optional ``wcs`` callable ``wcs(x, y) -> (ra, dec)``
overrides the passthrough.
"""
from __future__ import annotations

import math
from typing import Callable, Mapping, Sequence

import numpy as np

from workers.common.config import DetectionConfig
from workers.common.fits_io import xy_to_radec
from workers.detection.classify import score_transient

WcsFn = Callable[[float, float], tuple[float, float]]

_KINDS = ("new", "missing", "transient", "sn_candidate", "moving")


# ----------------------------------------------------------------------------
# Source extraction
# ----------------------------------------------------------------------------

def _estimate_rms(image: np.ndarray, box: int = 64) -> float:
    img = np.asarray(image, dtype=np.float64)
    try:
        import sep  # type: ignore
        bkg = sep.Background(img, bw=box, bh=box)
        return float(bkg.globalrms) or 1.0
    except Exception:
        pass
    # MAD-based robust sigma fallback
    med = float(np.median(img))
    mad = float(np.median(np.abs(img - med)))
    return max(1e-6, 1.4826 * mad if mad > 0 else float(np.std(img)) or 1.0)


def _fwhm_ellip_from_moments(a: float, b: float) -> tuple[float, float]:
    a, b = max(1e-6, float(a)), max(1e-6, float(b))
    major, minor = max(a, b), min(a, b)
    fwhm = 2.355 * math.sqrt(major * minor)
    ellip = 1.0 - minor / major
    return fwhm, min(1.0, max(0.0, ellip))


def _extract_sep(image: np.ndarray, cfg: DetectionConfig) -> list[dict]:
    import sep  # type: ignore
    img = np.ascontiguousarray(np.asarray(image, dtype=np.float64))
    try:
        bkg = sep.Background(img, bw=cfg.bkg_box_size, bh=cfg.bkg_box_size)
        rms = float(bkg.globalrms) or cfg.background_rms_default
        sub = img - bkg.back()
    except Exception:
        rms = _estimate_rms(img)
        sub = img - np.median(img)
    objs, _ = sep.extract(sub, cfg.thresh, err=rms, minarea=cfg.min_area,
                          deblend_cont=cfg.deblend_cont, segmentation_map=False), None
    out = []
    for o in objs:
        area = float(o["tnpix"]) if "tnpix" in o.dtype.names else float(max(1, cfg.min_area))
        flux = float(o["flux"])
        snr = flux / (rms * math.sqrt(area)) if rms > 0 else 0.0
        fwhm, ellip = _fwhm_ellip_from_moments(float(o["a"]), float(o["b"]))
        out.append({"x": float(o["x"]), "y": float(o["y"]), "flux": flux,
                    "snr": float(snr), "fwhm": float(fwhm),
                    "ellipticity": float(ellip)})
    return out


def _extract_photutils(image: np.ndarray, cfg: DetectionConfig) -> list[dict]:
    from photutils.segmentation import detect_sources, SourceCatalog  # type: ignore
    img = np.asarray(image, dtype=np.float64)
    rms = _estimate_rms(img)
    threshold = np.median(img) + cfg.thresh * rms
    segm = detect_sources(img, threshold, npixels=cfg.min_area)
    if segm is None:
        return []
    cat = SourceCatalog(img - np.median(img), segm)
    out = []
    for s in cat:
        area = float(s.area) if s.area else 1.0
        flux = float(s.segment_flux) if s.segment_flux is not None else 0.0
        snr = flux / (rms * math.sqrt(area)) if rms > 0 else 0.0
        a = float(s.semimajor_sigma.value) if s.semimajor_sigma is not None else 1.0
        b = float(s.semiminor_sigma.value) if s.semiminor_sigma is not None else 1.0
        fwhm, ellip = _fwhm_ellip_from_moments(a, b)
        out.append({"x": float(s.xcentroid.value), "y": float(s.ycentroid.value),
                    "flux": flux, "snr": float(snr), "fwhm": float(fwhm),
                    "ellipticity": float(ellip)})
    return out


def _extract_scipy(image: np.ndarray, cfg: DetectionConfig) -> list[dict]:
    from scipy import ndimage as ndi
    img = np.asarray(image, dtype=np.float64)
    rms = _estimate_rms(img)
    mask = img > (np.median(img) + cfg.thresh * rms)
    lab, n = ndi.label(mask)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) < cfg.min_area:
            continue
        vals = img[ys, xs]
        flux = float(vals.sum() - np.median(img) * len(xs))
        snr = flux / (rms * math.sqrt(len(xs))) if rms > 0 else 0.0
        x, y = float(xs.mean()), float(ys.mean())
        cxx = float((((xs - x) ** 2) * vals).sum() / max(1e-9, vals.sum()))
        cyy = float((((ys - y) ** 2) * vals).sum() / max(1e-9, vals.sum()))
        major, minor = max(cxx, cyy), min(cxx, cyy)
        fwhm = 2.355 * math.sqrt(max(1e-9, major * minor if minor > 0 else major))
        ellip = 1.0 - math.sqrt(minor / major) if major > 0 and minor > 0 else 0.0
        out.append({"x": x, "y": y, "flux": flux, "snr": float(snr),
                    "fwhm": float(fwhm), "ellipticity": float(min(1.0, max(0.0, ellip)))})
    return out


def extract_sources(image: np.ndarray, config: DetectionConfig | None = None) -> list[dict]:
    """Extract raw sources; tries SEP, then photutils, then scipy."""
    cfg = config or DetectionConfig()
    img = np.asarray(image, dtype=np.float64)
    if img.ndim != 2:
        raise ValueError(f"expected 2D image, got shape {img.shape}")
    for fn in (_extract_sep, _extract_photutils, _extract_scipy):
        try:
            return fn(img, cfg)
        except Exception:
            continue
    return []


# ----------------------------------------------------------------------------
# Matching / Detection helpers
# ----------------------------------------------------------------------------

def _ref_xy(entry: Mapping) -> tuple[float, float] | None:
    if "x" in entry and "y" in entry:
        return float(entry["x"]), float(entry["y"])
    if "ra" in entry and "dec" in entry:
        return float(entry["ra"]), float(entry["dec"])
    return None


def _nearest(ref_xy: list[tuple[float, float]], x: float, y: float,
             radius: float) -> tuple[int, float] | None:
    best, bestd = -1, radius
    for i, (rx, ry) in enumerate(ref_xy):
        d = math.hypot(x - rx, y - ry)
        if d <= bestd:
            best, bestd = i, d
    return (best, bestd) if best >= 0 else None


def _as_detection(det_id: str, x: float, y: float, flux: float, snr: float,
                  fwhm: float, ellipticity: float, kind: str, score: float,
                  wcs: WcsFn | None = None, ra: float | None = None,
                  dec: float | None = None) -> dict:
    if ra is None or dec is None:
        ra_p, dec_p = xy_to_radec(x, y, wcs)
        ra = ra if ra is not None else ra_p
        dec = dec if dec is not None else dec_p
    return {"id": str(det_id), "ra": float(ra), "dec": float(dec),
            "flux": float(flux), "snr": float(snr), "fwhm": float(fwhm),
            "ellipticity": float(min(1.0, max(0.0, ellipticity))),
            "kind": kind, "score": float(min(1.0, max(0.0, score)))}


def _score(cfg: DetectionConfig, snr: float, fwhm: float,
           ellip: float, host_sep: float | None) -> float:
    return score_transient(snr, fwhm, ellip, host_sep,
                           fwhm_expected=cfg.fwhm_expected,
                           host_sep_scale=cfg.host_sep_scale,
                           w_snr=cfg.w_snr, w_fwhm=cfg.w_fwhm,
                           w_ellip=cfg.w_ellip, w_host=cfg.w_host)


def _host_sep(x: float, y: float, hosts: Sequence[Mapping] | None) -> float | None:
    if not hosts:
        return None
    best = None
    for h in hosts:
        p = _ref_xy(h)
        if p is None:
            continue
        d = math.hypot(x - p[0], y - p[1])
        best = d if best is None or d < best else best
    return best


# ----------------------------------------------------------------------------
# Public detectors
# ----------------------------------------------------------------------------

def detect_new_sources(image: np.ndarray, ref_catalog: Sequence[Mapping],
                       config: DetectionConfig | None = None,
                       wcs: WcsFn | None = None) -> list[dict]:
    """Sources in ``image`` with no counterpart in ``ref_catalog``."""
    cfg = config or DetectionConfig()
    found = extract_sources(image, cfg)
    refs = [p for e in (ref_catalog or []) for p in [_ref_xy(e)] if p is not None]
    dets = []
    n = 0
    for s in found:
        if s["snr"] < cfg.new_snr_min:
            continue
        if _nearest(refs, s["x"], s["y"], cfg.match_radius) is None:
            n += 1
            dets.append(_as_detection(f"new-{n}", s["x"], s["y"], s["flux"],
                                      s["snr"], s["fwhm"], s["ellipticity"],
                                      "new", _score(cfg, s["snr"], s["fwhm"],
                                                    s["ellipticity"], None), wcs))
    return dets


def detect_missing_sources(image: np.ndarray, ref_catalog: Sequence[Mapping],
                           config: DetectionConfig | None = None,
                           wcs: WcsFn | None = None) -> list[dict]:
    """Reference entries with no counterpart detected in ``image``."""
    cfg = config or DetectionConfig()
    found = extract_sources(image, cfg)
    fxy = [(s["x"], s["y"]) for s in found]
    dets = []
    n = 0
    for e in ref_catalog or []:
        p = _ref_xy(e)
        if p is None:
            continue
        exp_snr = float(e.get("snr", e.get("flux", 0.0) or 0.0))
        if _nearest(fxy, p[0], p[1], cfg.match_radius) is None:
            n += 1
            ra = float(e["ra"]) if "ra" in e else None
            dec = float(e["dec"]) if "dec" in e else None
            score = 0.9 if exp_snr >= cfg.missing_snr_min else 0.5
            dets.append(_as_detection(f"missing-{n}", p[0], p[1], 0.0, 0.0,
                                      0.0, 0.0, "missing", score, wcs, ra, dec))
    return dets


def _match_flux(s: Mapping, refs: list[dict], radius: float) -> tuple[dict | None, float]:
    best, bestd = None, radius
    for r in refs:
        d = math.hypot(s["x"] - r["x"], s["y"] - r["y"])
        if d <= bestd:
            best, bestd = r, d
    return best, bestd


def detect_transients(new_image: np.ndarray,
                      ref_image: np.ndarray | None = None,
                      ref_catalog: Sequence[Mapping] | None = None,
                      config: DetectionConfig | None = None,
                      wcs: WcsFn | None = None,
                      host_positions: Sequence[Mapping] | None = None) -> list[dict]:
    """Brightened/new point sources vs a reference image and/or catalog."""
    cfg = config or DetectionConfig()
    new = extract_sources(new_image, cfg)
    ref: list[dict] = list(extract_sources(ref_image, cfg)) if ref_image is not None else []
    if ref_catalog:
        for e in ref_catalog:
            p = _ref_xy(e)
            if p is not None:
                ref.append({"x": p[0], "y": p[1],
                            "flux": float(e.get("flux", 0.0)),
                            "snr": float(e.get("snr", 0.0)),
                            "fwhm": float(e.get("fwhm", cfg.fwhm_expected)),
                            "ellipticity": float(e.get("ellipticity", 0.0))})
    dets = []
    n = 0
    for s in new:
        if s["snr"] < cfg.transient_snr_min:
            continue
        m, _ = _match_flux(s, ref, cfg.match_radius)
        if m is None:
            frac = float("inf")
        else:
            denom = max(abs(float(m.get("flux", 0.0))), 1e-9)
            frac = abs(s["flux"] - float(m.get("flux", 0.0))) / denom
        if m is None or frac >= cfg.transient_frac_min:
            n += 1
            hs = _host_sep(s["x"], s["y"], host_positions)
            dets.append(_as_detection(f"transient-{n}", s["x"], s["y"], s["flux"],
                                      s["snr"], s["fwhm"], s["ellipticity"],
                                      "transient",
                                      _score(cfg, s["snr"], s["fwhm"],
                                             s["ellipticity"], hs), wcs))
    return dets


def detect_sn_candidates(new_image: np.ndarray,
                         ref_image: np.ndarray | None = None,
                         ref_catalog: Sequence[Mapping] | None = None,
                         host_positions: Sequence[Mapping] | None = None,
                         config: DetectionConfig | None = None,
                         wcs: WcsFn | None = None) -> list[dict]:
    """Transient subset consistent with supernovae: strong brightening,
    stellar PSF, and proximity to a host galaxy position."""
    cfg = config or DetectionConfig()
    if not host_positions:
        return []
    import dataclasses
    strict = dataclasses.replace(
        cfg, transient_frac_min=max(cfg.transient_frac_min, cfg.sn_frac_min))
    cands = detect_transients(new_image, ref_image, ref_catalog, strict, wcs,
                              host_positions)
    dets = []
    n = 0
    for t in cands:
        # Recover pixel-space host separation from ra/dec passthrough
        hx, hy = _host_xy(t, host_positions)
        hs = math.hypot(t["ra"] - hx, t["dec"] - hy)
        if not (cfg.sn_fwhm_min <= t["fwhm"] <= cfg.sn_fwhm_max):
            continue
        if t["ellipticity"] > cfg.sn_ellip_max:
            continue
        if t["snr"] < cfg.sn_snr_min:
            continue
        if hs > cfg.sn_host_sep_max:
            continue
        n += 1
        t = dict(t)
        t["id"] = f"sn-{n}"
        t["kind"] = "sn_candidate"
        dets.append(t)
    return dets


def _host_xy(t: Mapping, hosts: Sequence[Mapping]) -> tuple[float, float]:
    best = (t["ra"], t["dec"])
    bestd = float("inf")
    for h in hosts:
        p = _ref_xy(h)
        if p is None:
            continue
        d = math.hypot(float(t["ra"]) - p[0], float(t["dec"]) - p[1])
        if d < bestd:
            bestd, best = d, p
    return best


def detect_moving_objects(image1: np.ndarray, image2: np.ndarray,
                          config: DetectionConfig | None = None,
                          wcs: WcsFn | None = None) -> list[dict]:
    """Sources present in both epochs but shifted (asteroid-like).

    Position is reported at the epoch-2 centroid.
    """
    cfg = config or DetectionConfig()
    s1 = [s for s in extract_sources(image1, cfg) if s["snr"] >= cfg.moving_snr_min]
    s2 = [s for s in extract_sources(image2, cfg) if s["snr"] >= cfg.moving_snr_min]
    used = set()
    dets = []
    n = 0
    span = max(1e-9, cfg.moving_shift_max - cfg.moving_shift_min)
    for a in s1:
        best, bestd, bestj = None, float("inf"), -1
        for j, b in enumerate(s2):
            if j in used:
                continue
            d = math.hypot(a["x"] - b["x"], a["y"] - b["y"])
            if d < bestd:
                best, bestd, bestj = b, d, j
        if best is not None and cfg.moving_shift_min <= bestd <= cfg.moving_shift_max:
            used.add(bestj)
            n += 1
            motion = 1.0 - abs(bestd - (cfg.moving_shift_min + span / 2)) / (span / 2 + 1e-9)
            motion = min(1.0, max(0.0, motion))
            base = _score(cfg, best["snr"], best["fwhm"], best["ellipticity"], None)
            dets.append(_as_detection(f"moving-{n}", best["x"], best["y"],
                                      best["flux"], best["snr"], best["fwhm"],
                                      best["ellipticity"], "moving",
                                      0.5 * base + 0.5 * motion, wcs))
    return dets
