"""Galaxy morphological anomaly detection on image cutouts.

Pure standard library (no numpy): cutouts are 2D sequences of floats.
Heuristics approximate classic CAS + Gini/M20-style descriptors and map
them to an anomaly score in [0, 1] plus human-readable flags.

Public API:
    analyze_cutout(cutout) -> MorphologyResult (dict)
    anomaly_score(features) -> float
"""

from __future__ import annotations

import math

Flags = list  # list[str]


def _flatten(cutout):
    vals = []
    for row in cutout:
        vals.extend(row)
    return [float(v) for v in vals]


def _total_flux(cutout):
    return sum(_flatten(cutout))


def _centroid(cutout):
    h = len(cutout)
    w = len(cutout[0]) if h else 0
    tot = 0.0
    cx = cy = 0.0
    for y in range(h):
        for x in range(w):
            v = max(float(cutout[y][x]), 0.0)
            tot += v
            cx += v * x
            cy += v * y
    if tot <= 0:
        return (w - 1) / 2.0, (h - 1) / 2.0
    return cx / tot, cy / tot


def _radial_profile_sums(cutout, cx, cy, nbins=20):
    h = len(cutout)
    w = len(cutout[0])
    rmax = math.hypot(max(cx, w - 1 - cx), max(cy, h - 1 - cy))
    bins = [0.0] * nbins
    for y in range(h):
        for x in range(w):
            v = max(float(cutout[y][x]), 0.0)
            r = math.hypot(x - cx, y - cy)
            b = min(int(r / (rmax + 1e-12) * nbins), nbins - 1)
            bins[b] += v
    return bins, rmax


def half_light_radius(cutout):
    """Half-light (effective) radius in pixels from the centroid."""
    cx, cy = _centroid(cutout)
    bins, rmax = _radial_profile_sums(cutout, cx, cy)
    tot = sum(bins)
    if tot <= 0:
        return 0.0
    cum, nbins = 0.0, len(bins)
    for i, b in enumerate(bins):
        cum += b
        if cum >= tot / 2.0:
            return (i + 0.5) / nbins * rmax
    return rmax


def _growth_radius(cutout, cx, cy, frac):
    bins, rmax = _radial_profile_sums(cutout, cx, cy)
    tot = sum(bins)
    if tot <= 0:
        return 0.0
    cum, nbins = 0.0, len(bins)
    for i, b in enumerate(bins):
        cum += b
        if cum >= tot * frac:
            return (i + 0.5) / nbins * rmax
    return rmax


def concentration_index(cutout):
    """C = 5 * log10(r80 / r20); ~2-3 disks, ~4-5 ellipticals."""
    cx, cy = _centroid(cutout)
    r20 = _growth_radius(cutout, cx, cy, 0.2)
    r80 = _growth_radius(cutout, cx, cy, 0.8)
    if r20 <= 0 or r80 <= 0:
        return 0.0
    return 5.0 * math.log10(max(r80 / r20, 1e-6))


def background_level(cutout):
    """Median of border pixels as a robust sky-background estimate."""
    h = len(cutout)
    w = len(cutout[0])
    border = []
    for x in range(w):
        border.append(float(cutout[0][x]))
        border.append(float(cutout[h - 1][x]))
    for y in range(1, h - 1):
        border.append(float(cutout[y][0]))
        border.append(float(cutout[y][w - 1]))
    s = sorted(border)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def _bg_subtracted(cutout):
    bg = background_level(cutout)
    return [[max(float(v) - bg, 0.0) for v in row] for row in cutout]


def asymmetry_index(cutout):
    """A = sum |I - I_180| / sum |I| about the centroid pixel.

    A median border background is subtracted first so uncorrelated sky
    noise does not dominate the signal (classic CAS background correction).
    """
    cutout = _bg_subtracted(cutout)
    h = len(cutout)
    w = len(cutout[0])
    cx, cy = _centroid(cutout)
    px, py = int(round(cx)), int(round(cy))
    num = den = 0.0
    for y in range(h):
        for x in range(w):
            dx, dy = x - px, y - py
            mx, my = px - dx, py - dy
            if 0 <= mx < w and 0 <= my < h:
                mirror = float(cutout[my][mx])
            else:
                mirror = 0.0
            v = float(cutout[y][x])
            num += abs(v - mirror)
            den += abs(v)
    return num / den if den > 0 else 0.0


def _box_blur(cutout, k=3):
    h = len(cutout)
    w = len(cutout[0])
    r = k // 2
    out = [[0.0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            s = n = 0.0
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w:
                        s += float(cutout[yy][xx])
                        n += 1
            out[y][x] = s / max(n, 1)
    return out


def clumpiness_index(cutout):
    """S = sum |I - I_blurred| / sum |I|; high for clumpy/irregulars."""
    cutout = _bg_subtracted(cutout)
    blurred = _box_blur(cutout)
    num = den = 0.0
    for y in range(len(cutout)):
        for x in range(len(cutout[0])):
            num += abs(float(cutout[y][x]) - blurred[y][x])
            den += abs(float(cutout[y][x]))
    return num / den if den > 0 else 0.0


def gini_coefficient(cutout):
    """Gini of source-pixel fluxes, in [0, 1].

    Only pixels above the sky background participate (a crude
    segmentation map); including empty sky would push Gini toward 1
    for every cutout.
    """
    bg = background_level(cutout)
    vals = sorted(v - bg for v in _flatten(cutout) if v > bg)
    n = len(vals)
    tot = sum(vals)
    if n == 0 or tot <= 0:
        return 0.0
    cum = sum((i + 1) * v for i, v in enumerate(vals))
    return (2.0 * cum) / (n * tot) - (n + 1.0) / n


def sersic_estimate(concentration):
    """Rough n from C via linear map n ~= (C - 2.0) / 0.8, clamped [0.5, 6]."""
    return max(0.5, min(6.0, (concentration - 2.0) / 0.8))


def anomaly_score(features):
    """Weighted anomaly score in [0, 1] from a feature dict."""
    a = min(max(features.get("asymmetry", 0.0), 0.0), 2.0) / 2.0
    s = min(max(features.get("clumpiness", 0.0), 0.0), 1.0)
    g = min(max(features.get("gini", 0.0), 0.0), 1.0)
    c = features.get("concentration", 3.0)
    c_dev = min(abs(c - 3.2) / 2.5, 1.0)  # typical disk/spheroid mid ~3.2
    score = 0.45 * a + 0.35 * s + 0.1 * g + 0.1 * c_dev
    return max(0.0, min(1.0, score))


def flag_morphology(features):
    """Flag list such as asymmetric / clumpy / extended / compact."""
    flags = []
    if features.get("asymmetry", 0) > 0.35:
        flags.append("asymmetric")
    if features.get("clumpiness", 0) > 0.25:
        flags.append("clumpy")
    if features.get("concentration", 3) > 4.0:
        flags.append("compact")
    if features.get("concentration", 3) < 1.8:
        flags.append("extended")
    if features.get("gini", 0) > 0.8:
        flags.append("unequal-light")
    if features.get("half_light_radius", 0) == 0.0:
        flags.append("empty")
    return flags


def analyze_cutout(cutout):
    """Run all descriptors on a cutout; returns a JSON-serializable dict."""
    size = getattr(cutout, "size", None)
    if size is not None:
        if size == 0:
            raise ValueError("cutout must be a non-empty 2D sequence")
    elif not cutout or not cutout[0]:
        raise ValueError("cutout must be a non-empty 2D sequence")
    cx, cy = _centroid(cutout)
    conc = concentration_index(cutout)
    asym = asymmetry_index(cutout)
    clump = clumpiness_index(cutout)
    gini = gini_coefficient(cutout)
    reff = half_light_radius(cutout)
    features = {
        "concentration": conc,
        "asymmetry": asym,
        "clumpiness": clump,
        "gini": gini,
        "sersic_n_estimate": sersic_estimate(conc),
        "half_light_radius": reff,
        "centroid": [cx, cy],
        "total_flux": _total_flux(cutout),
    }
    score = anomaly_score(features)
    flags = flag_morphology(features)
    if score > 0.6 and "anomaly" not in flags:
        flags.append("anomaly")
    return {"features": features, "anomaly_score": score, "flags": flags}
