# Scientific Review — Autonomous Sky Discovery (Agent G)

Scope: `workers/detection/pipeline.py`, `workers/detection/classify.py`,
`workers/common/fits_io.py`, `workers/analysis/morphology.py`,
`workers/analysis/history_compare.py`, `workers/analysis/mast_crossmatch.py`.
Reviewed against the M51 two-epoch run in [e2e-demo-m51.md](./e2e-demo-m51.md).

## Verdict

The pipeline is a sound heuristic triage stage. It is not a discovery
instrument: no output here warrants calling anything a discovery, and the
code does not claim that. Ship it as candidate generation behind human and
catalogue verification.

## Findings (ordered by risk)

1. Coordinates are pixel positions unless the caller passes a `wcs`
   callable, but matches and scores treat them as sky positions.
   `detect_sn_candidates` compares host separation against
   `sn_host_sep_max` in whatever units the caller used. On the M51 run both
   epochs shared one pixel grid so this was benign; on real heterogeneous
   inputs it silently mixes units. Require a WCS (or a declared pixel
   frame) at every detector entry point before catalogue work.
2. `compare_epochs` subtracts raw pixel values with no photometric scaling
   or PSF matching, and aligns only integer shifts up to 5 px with no
   rotation or scale. On DSS1-vs-DSS2 it flagged 89,907 of 90,000 pixels.
   That number is an artefact-count, not a transient count. Gate any
   differencing claim on flux scaling plus PSF-matched subtraction
   (Alard–Lupton/HOTPANTS style) and report the changed fraction beside
   the detection list, as the demo does.
3. `detect_missing_sources` scores any unmatched reference entry 0.5–0.9
   with no depth, coverage, or saturation check. A missing match is not
   proof of disappearance; plate defects, saturation, and deblending
   differences dominate. Require a limiting-magnitude and footprint check
   per entry before the score leaves the worker.
4. FWHM comes from `2.355*sqrt(a*b)` on SEP shape parameters with no PSF
   calibration, and the scipy fallback uses raw second moments. On the M51
   run the galaxy core scored FWHM 4354 px with SNR 1078 and still passed
   as a transient. Clamp or flag non-physical FWHM before scoring, and
   treat high-flux extended blobs as deblending failures, not candidates.
5. No cosmic-ray, hot-pixel, satellite-trail, or diffraction-spike
   rejection exists anywhere (no Laplacian/LACosmic step, no trail mask).
   Single-epoch transients near chip edges — e.g. demo transient-4 at
   (1.4, 227.9) — must default to suspect until a second epoch confirms.
6. `score_transient` weights and the 0.65/0.40 labels are uncalibrated:
   no labelled set, no ROC, no measured false-positive rate. The labels
   `likely_real`/`likely_bogus` overstate what a four-term heuristic
   knows. Rename to score bands or calibrate on injected sources.
7. `detect_moving_objects` pairs nearest neighbours across epochs within
   an annulus. Misregistration and centroid noise on extended sources fake
   motion; nothing checks trailing, consistent vector fields, or orbit
   plausibility. Require three-epoch confirmation or trail morphology
   before ranking a mover above artefact.
8. Detection dicts carry no model version, config hash, or input
   provenance (which file, which calibration, which thresholds). The spec
   requires recorded model versions and preserved provenance; add them to
   the Detection payload, not just logs.
9. `mast_crossmatch.cone_search` is the strongest piece: validated input
   ranges, sorted real matches, explicit stub flag, never raises. Verified
   live: 2,906 real HST/JWST rows for the M51 field. Keep the
   never-raise contract and always surface `meta.stub` in the UI.
10. Fixed during review: `analyze_cutout` crashed on numpy input
    (`if not cutout` on an array). Guard now accepts arrays and lists;
    stdlib self-test still passes in both interpreters.

## False-positive risks to carry into operations

Plate defects and emulsion differences across surveys; saturated cores and
deblending shreds; cosmic rays and hot pixels; satellite trails; diffraction
spikes near bright stars; edge effects; unregistered pixel-vs-sky matching.

## Recommended corrections

- Plumb WCS (or explicit pixel frame) through every detector; never emit
  sky coordinates from pixel passthrough without marking them so.
- Photometric scaling + PSF-matched subtraction before differencing.
- Limiting-magnitude/coverage gate for missing-source scores.
- FWHM sanity clamp; artefact masks (cosmic-ray, trail, spike, edge).
- Provenance fields (code version, config hash, input IDs) on every
  Detection; UTC timestamps already used, keep them.
- Calibration set with injected sources; report precision/recall before
  any threshold or label change.

## Test scenarios to add

- Empty image and all-saturated image return no candidates without error.
- Shifted/rotated/rescaled epoch pair aligns or refuses with a reason.
- Injected cosmic-ray spikes and a synthetic trail never score above
  `ambiguous`.
- Offline MAST path returns clearly labelled stubs; live path returns
  `stub: false` with sorted separations.
- Catalogue cross-match in pixel frame refuses to run against a sky-frame
  catalogue (unit mismatch test).
