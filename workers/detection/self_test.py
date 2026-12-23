"""Synthetic-image self-test for the detection pipeline.

Run from the workspace root with the project interpreter::

    python3 workers/detection/self_test.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from workers.common.config import DetectionConfig
from workers.common.fits_io import make_synthetic
from workers.detection import pipeline as P

KEYS = {"id", "ra", "dec", "flux", "snr", "fwhm", "ellipticity", "kind", "score"}


def check(dets, kind):
    assert isinstance(dets, list), f"{kind}: expected list"
    for d in dets:
        assert KEYS <= set(d), f"{kind}: bad keys {sorted(d)}"
        assert d["kind"] == kind, f"{kind}: bad kind {d['kind']}"
        json.dumps(d)  # serializable
        for k in ("ra", "dec", "flux", "snr", "fwhm", "ellipticity", "score"):
            assert isinstance(d[k], float), f"{kind}: {k} not float"
    return dets


def main() -> int:
    cfg = DetectionConfig()
    base = [{"x": 30.0, "y": 30.0, "flux": 2000.0},
            {"x": 80.0, "y": 40.0, "flux": 3000.0},
            {"x": 60.0, "y": 90.0, "flux": 2500.0}]
    ref_img = make_synthetic(sources=base)
    ref_cat = [{"x": s["x"], "y": s["y"], "flux": s["flux"], "snr": 20.0} for s in base]

    # 1. new source: extra star absent from ref catalog
    new_img = make_synthetic(sources=base + [{"x": 100.0, "y": 100.0, "flux": 4000.0}])
    news = check(P.detect_new_sources(new_img, ref_cat, cfg), "new")
    assert any(abs(d["ra"] - 100.0) < cfg.match_radius for d in news), \
        f"new source near (100,100) not found: {news}"

    # 2. missing source: drop one star from the image
    miss_img = make_synthetic(sources=base[:2])
    missing = check(P.detect_missing_sources(miss_img, ref_cat, cfg), "missing")
    assert any(abs(d["ra"] - 60.0) < cfg.match_radius for d in missing), \
        f"missing source near (60,90) not found: {missing}"
    assert not P.detect_missing_sources(ref_img, ref_cat, cfg), \
        "false missing on identical image"

    # 3. transient: brighten one star strongly
    bright = [dict(base[0], flux=9000.0)] + base[1:]
    tr_img = make_synthetic(sources=bright)
    trans = check(P.detect_transients(tr_img, ref_img, None, cfg), "transient")
    assert any(abs(d["ra"] - 30.0) < cfg.match_radius for d in trans), \
        f"transient near (30,30) not found: {trans}"

    # 4. SN candidate: transient adjacent to a host galaxy position
    hosts = [{"x": 33.0, "y": 33.0}]
    sns = check(P.detect_sn_candidates(tr_img, ref_img, None, hosts, cfg), "sn_candidate")
    assert any(abs(d["ra"] - 30.0) < cfg.match_radius for d in sns), \
        f"SN candidate near (30,30) not found: {sns}"
    assert P.detect_sn_candidates(tr_img, ref_img, None, None, cfg) == [], \
        "SN without hosts must be empty"

    # 5. moving object: same star shifted between epochs
    ep1 = make_synthetic(sources=[{"x": 40.0, "y": 60.0, "flux": 4000.0}])
    ep2 = make_synthetic(sources=[{"x": 50.0, "y": 60.0, "flux": 4000.0}])
    mov = check(P.detect_moving_objects(ep1, ep2, cfg), "moving")
    assert any(abs(d["ra"] - 50.0) < cfg.match_radius for d in mov), \
        f"moving object near (50,60) not found: {mov}"
    assert P.detect_moving_objects(ep1, ep1, cfg) == [], \
        "identical epochs must yield no movers"

    # 6. RA/Dec passthrough
    radec_cat = [{"ra": 10.0, "dec": -20.0, "flux": 5000.0, "snr": 20.0}]
    empty = np.full((64, 64), 100.0)
    mm = P.detect_missing_sources(empty, radec_cat, cfg)
    assert mm and mm[0]["ra"] == 10.0 and mm[0]["dec"] == -20.0, "radec passthrough broken"

    print(json.dumps({"new": len(news), "missing": len(missing),
                       "transient": len(trans), "sn_candidate": len(sns),
                       "moving": len(mov), "status": "SELF-TEST OK"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
