"""Heuristic transient scoring: SNR, FWHM, ellipticity, host separation."""
from __future__ import annotations

import math


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def score_transient(
    snr: float,
    fwhm: float,
    ellipticity: float,
    host_sep: float | None = None,
    *,
    fwhm_expected: float = 3.0,
    host_sep_scale: float = 15.0,
    w_snr: float = 0.45,
    w_fwhm: float = 0.2,
    w_ellip: float = 0.15,
    w_host: float = 0.2,
) -> float:
    """Return a 0..1 real-vs-bogus style score (heuristic, not ML).

    - SNR term: sigmoid rising steeply around SNR~5.
    - FWHM term: Gaussian falloff around the expected PSF FWHM.
    - Ellipticity term: 1 at circular, 0 at e->1.
    - Host term: exp falloff with host separation; neutral 0.5 when unknown.
    """
    snr = max(0.0, float(snr))
    fwhm = max(0.0, float(fwhm))
    ellipticity = min(1.0, max(0.0, float(ellipticity)))

    s_snr = _sigmoid((snr - 5.0) / 1.5)
    sigma = max(0.5, 0.5 * fwhm_expected)
    s_fwhm = math.exp(-((fwhm - fwhm_expected) ** 2) / (2 * sigma ** 2)) if fwhm > 0 else 0.0
    s_ellip = 1.0 - ellipticity
    if host_sep is None:
        s_host = 0.5
    else:
        s_host = math.exp(-max(0.0, float(host_sep)) / max(1e-6, host_sep_scale))

    wsum = w_snr + w_fwhm + w_ellip + w_host
    if wsum <= 0:
        return 0.0
    score = (w_snr * s_snr + w_fwhm * s_fwhm + w_ellip * s_ellip + w_host * s_host) / wsum
    return min(1.0, max(0.0, score))


def classify_transient(
    snr: float,
    fwhm: float,
    ellipticity: float,
    host_sep: float | None = None,
    **kwargs,
) -> tuple[str, float]:
    """Return (label, score) with label in {likely_real, ambiguous, likely_bogus}."""
    score = score_transient(snr, fwhm, ellipticity, host_sep, **kwargs)
    if score >= 0.65:
        return "likely_real", score
    if score >= 0.4:
        return "ambiguous", score
    return "likely_bogus", score
