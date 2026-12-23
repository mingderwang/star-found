# End-to-end demo — M51 field, DSS1 vs DSS2 (real data)

Date: 2026-12-23. Field centre RA 202.4685, Dec +47.1953 (NGC 5194).
Nothing here is claimed as a discovery; counts below are pipeline outputs
on two different photographic surveys, dominated by plate differences.

## Inputs (real, public)

- `DSS2 Red` (second epoch, ~1990s) and `DSS1 Red` (first epoch, ~1950s),
  300x300 px cutouts from SkyView, FITS, 371,520 bytes each.
- Both headers validate with celestial `RA---TAN`/`DEC--TAN` WCS; centres
  agree. SkyView embeds a non-standard multiline HISTORY card that breaks
  `astropy.wcs.WCS` on the raw header dict, so the demo sanitises headers
  first — `workers/common/fits_io.py` should learn this (open item).

## Pipeline (repo code, scipy fallback — SEP/photutils absent here)

- `extract_sources`: 23 sources in DSS1, 17 in DSS2.
- `detect_new_sources` / `detect_missing_sources` / `detect_transients`:
  3 new, 8 missing, 6 transients. Top transient scores 0.65–0.87; one is
  the galaxy core shredded by the extractor (FWHM 4354 px), one sits at
  chip edge (1.4, 227.9) — both textbook artefacts, see review.
- `compare_epochs`: integer shift [0, 0], 89,907 of 90,000 pixels over
  threshold. This confirms finding 2 in the review: unscaled subtraction
  across surveys is not a transient signal.
- `analyze_cutout` on the brightest source: anomaly score 0.32, flags
  `asymmetric, extended` — correct for a galaxy core, and this run caught
  and fixed its numpy-input crash.
- `cone_search` (repo worker, live MAST): 2,906 real HST/JWST rows for the
  field (`stub: false`), nearest 1.4 arcsec, including NGC 5194 pointings.

## Reproduce

```bash
python3 -m venv /tmp/e2e-venv
/tmp/e2e-venv/bin/pip install numpy astropy scipy requests sep photutils
# fetch epochs (SkyView direct-FITS cutouts)
/tmp/e2e-venv/bin/python workers/detection/self_test.py
/tmp/e2e-venv/bin/python workers/analysis/selftest.py
# full demo script kept outside the repo; evidence: e2e-evidence-m51.json
```

## Limitations

- `archive.stsci.edu` is unreachable from this sandbox (proxy certificate
  policy), so DSS direct download was replaced by SkyView cutouts; Arp 192
  regression was not attempted for the same reason.
- No Gaia catalogue cross-match was run (no TAP client in the tree yet).
- Coordinates in this run are pixel passthrough; WCS registration of
  detections is still open (review finding 1).
