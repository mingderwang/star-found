"""Self-test on synthetic cutouts (stdlib only, no network).

Run:  python3 workers/analysis/selftest.py
"""

import math
import random
import sys

sys.path.insert(0, ".")

from workers.analysis import history_compare as hc
from workers.analysis import mast_crossmatch as mx
from workers.analysis import morphology as mp


def gaussian(size, sigma, amp=100.0, cx=None, cy=None):
    cx = cx if cx is not None else (size - 1) / 2.0
    cy = cy if cy is not None else (size - 1) / 2.0
    return [[amp * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * sigma ** 2))
             for x in range(size)] for y in range(size)]


def add_blob(img, cx, cy, amp, sigma=1.0):
    size = len(img)
    for y in range(size):
        for x in range(size):
            img[y][x] += amp * math.exp(
                -((x - cx) ** 2 + (y - cy) ** 2) / (2 * sigma ** 2))
    return img


def add_noise(img, sigma, seed=0):
    rng = random.Random(seed)
    return [[v + rng.gauss(0, sigma) for v in row] for row in img]


def main():
    # 1. Symmetric galaxy: low asymmetry, flags sane, score low.
    sym = add_noise(gaussian(32, 4.0), 0.5)
    r = mp.analyze_cutout(sym)
    assert r["features"]["asymmetry"] < 0.35, r["features"]
    assert "asymmetric" not in r["flags"], r["flags"]
    assert r["anomaly_score"] < 0.6, r
    print("symmetric  :", round(r["anomaly_score"], 3), r["flags"],
          {k: round(v, 3) for k, v in r["features"].items()
           if isinstance(v, float)})

    # 2. Asymmetric/clumpy galaxy: off-center blob triggers flags.
    asym = add_noise(gaussian(32, 4.0), 0.5)
    add_blob(asym, 22, 10, 120.0, 1.2)
    add_blob(asym, 9, 23, 90.0, 1.2)
    r2 = mp.analyze_cutout(asym)
    assert "asymmetric" in r2["flags"] or "clumpy" in r2["flags"], r2
    assert r2["anomaly_score"] > r["anomaly_score"], (r, r2)
    print("asymmetric :", round(r2["anomaly_score"], 3), r2["flags"])

    # 3. Extended vs compact concentration ordering.
    ext = mp.analyze_cutout(add_noise(gaussian(32, 8.0), 0.5))
    cmp_ = mp.analyze_cutout(add_noise(gaussian(32, 1.5), 0.5))
    assert cmp_["features"]["concentration"] > ext["features"]["concentration"]
    print("concentrations: extended=%.2f compact=%.2f"
          % (ext["features"]["concentration"], cmp_["features"]["concentration"]))

    # 4. Empty cutout raises nothing, flags 'empty'.
    r0 = mp.analyze_cutout([[0.0] * 8 for _ in range(8)])
    assert "empty" in r0["flags"], r0
    try:
        mp.analyze_cutout([])
        raise AssertionError("expected ValueError")
    except ValueError:
        pass

    # 5. Epoch comparison: identical -> no change; transient -> detection.
    e1 = add_noise(gaussian(32, 4.0), 1.0, seed=1)
    same = hc.compare_epochs(e1, [row[:] for row in e1])
    assert same["n_changed"] == 0, same
    e2 = [row[:] for row in e1]
    add_blob(e2, 20, 20, 400.0)
    chg = hc.compare_epochs(e1, e2)
    assert chg["n_changed"] > 0 and chg["max_significance"] > 5.0, chg
    print("epochs: same=%d changed=%d maxsig=%.1f shift=%s"
          % (same["n_changed"], chg["n_changed"],
             chg["max_significance"], chg["shift"]))

    # 6. Shifted epoch2 is re-aligned.
    shifted = hc._shift_image(e1, 2, -1)
    got = hc.compare_epochs(e1, shifted)
    assert got["shift"] == [-2, 1], got["shift"]
    assert got["n_changed"] == 0, got

    # 7. MAST offline stub + normalization (no network touched).
    matches, meta = mx.cone_search(150.1, 2.3, offline=True)
    assert meta["stub"] and len(matches) == 2, (matches, meta)
    assert all(m["stub"] and m["url"] for m in matches), matches
    row = {"obs_id": "jw123", "obs_collection": "JWST",
           "target_name": "T", "s_ra": 150.1, "s_dec": 2.3,
           "dataURI": "/x", "filters": "F200W"}
    norm = mx.normalize_row(row, 150.1, 2.3)
    assert norm["mission"] == "JWST" and norm["separation_arcsec"] < 1.0, norm
    try:
        mx.cone_search(400, 0, offline=True)
        raise AssertionError("expected ValueError for RA")
    except ValueError:
        pass
    print("mast stub  :", [m["obs_id"] for m in matches])

    print("SELFTEST OK")


if __name__ == "__main__":
    main()
