"""Shared configuration for astronomy worker pipelines."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DetectionConfig:
    """Tunable thresholds for the detection pipeline."""

    # Source extraction
    thresh: float = 3.0          # SEP/photutils detection threshold in sigma
    min_area: int = 5            # minimum connected pixels per source
    deblend_cont: float = 0.005  # SEP deblend contrast
    bkg_box_size: int = 64       # background mesh box size (pixels)

    # Cross-matching (pixels)
    match_radius: float = 5.0

    # New / missing
    new_snr_min: float = 5.0
    missing_snr_min: float = 5.0  # expected-source significance to report missing

    # Transient (AT) detection: fractional flux change vs reference
    transient_frac_min: float = 0.5   # |f_new - f_ref| / max(f_ref, eps)
    transient_snr_min: float = 5.0

    # SN candidates: transient + near a host galaxy
    sn_frac_min: float = 0.8
    sn_snr_min: float = 5.0
    sn_host_sep_max: float = 30.0    # pixels; host must be this close
    sn_ellip_max: float = 0.6        # reject very elongated (likely artifacts/cosmic)
    sn_fwhm_min: float = 1.5
    sn_fwhm_max: float = 8.0

    # Moving objects: matched pair across two epochs with shift in window
    moving_shift_min: float = 3.0    # pixels
    moving_shift_max: float = 50.0
    moving_snr_min: float = 3.0

    # Classifier weights (must sum ~1 but renormalized defensively)
    w_snr: float = 0.45
    w_fwhm: float = 0.2
    w_ellip: float = 0.15
    w_host: float = 0.2
    fwhm_expected: float = 3.0       # expected PSF FWHM in pixels
    host_sep_scale: float = 15.0     # exponential scale for host-separation term (pixels)

    background_rms_default: float = 1.0

    extra: dict = field(default_factory=dict)
