"""FITS I/O helpers plus small synthetic-image generators for tests."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping, Sequence

import numpy as np

try:
    from astropy.io import fits as _fits
except Exception:  # pragma: no cover
    _fits = None


def load_fits(path: str | Path) -> tuple[np.ndarray, dict]:
    """Load the first image HDU of a FITS file. Returns (data float64, header dict)."""
    if _fits is None:
        raise ImportError("astropy is required for load_fits")
    with _fits.open(path) as hdul:
        data = np.asarray(hdul[0].data, dtype=np.float64)
        header = dict(hdul[0].header)
    return data, header


def save_fits(data: np.ndarray, path: str | Path, header: Mapping | None = None) -> str:
    """Write a 2D array to a FITS file. Returns the path as str."""
    if _fits is None:
        raise ImportError("astropy is required for save_fits")
    hdu = _fits.PrimaryHDU(np.asarray(data, dtype=np.float64), header=None)
    if header:
        for k, v in dict(header).items():
            try:
                hdu.header[k] = v
            except Exception:
                continue
    hdu.writeto(path, overwrite=True)
    return str(path)


def add_star(image: np.ndarray, x: float, y: float, flux: float, fwhm: float = 3.0) -> None:
    """Add a 2D Gaussian star in place. x=column, y=row."""
    sigma = fwhm / 2.355
    r = int(np.ceil(4 * sigma)) + 1
    x0, y0 = int(round(x)), int(round(y))
    yy, xx = np.mgrid[max(0, y0 - r):y0 + r + 1, max(0, x0 - r):x0 + r + 1]
    stamp = flux * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2))
    sl = (slice(max(0, y0 - r), y0 + r + 1), slice(max(0, x0 - r), x0 + r + 1))
    image[sl] += stamp[: sl[0].stop - sl[0].start, : sl[1].stop - sl[1].start]


def make_synthetic(
    shape: Sequence[int] = (128, 128),
    sources: Iterable[Mapping] | None = None,
    background: float = 100.0,
    noise_std: float = 5.0,
    seed: int = 42,
) -> np.ndarray:
    """Build a FITS-like synthetic image.

    sources: iterable of {x, y, flux, fwhm?}.
    """
    rng = np.random.default_rng(seed)
    image = np.full(tuple(shape), background, dtype=np.float64)
    image += rng.normal(0.0, noise_std, size=tuple(shape))
    for s in sources or []:
        add_star(image, float(s["x"]), float(s["y"]), float(s["flux"]),
                 float(s.get("fwhm", 3.0)))
    return image


def xy_to_radec(x: float, y: float, wcs=None) -> tuple[float, float]:
    """WCS-agnostic x/y -> RA/Dec. Uses callable wcs(x, y) when given,
    else passes pixel coords through as floats."""
    if wcs is not None:
        try:
            ra, dec = wcs(x, y)
            return float(ra), float(dec)
        except Exception:
            pass
    return float(x), float(y)
