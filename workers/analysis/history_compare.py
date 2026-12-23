"""Historical image comparison: align epoch1 vs epoch2, subtract, significance map.

Pure standard library. Images are 2D sequences of floats with optional
per-pixel variance maps (same shape). Alignment is an integer-pixel shift
found by centroid matching (fallback: brute-force search minimizing SAD).

Public API:
    compare_epochs(epoch1, epoch2, var1=None, var2=None,
                   max_shift=5, nsig=5.0) -> dict with:
        shift, diff, significance, changed_mask, n_changed,
        max_significance, changed_fraction
"""

from __future__ import annotations

import math


def _size(img):
    return len(img), len(img[0])


def _centroid(img):
    h, w = _size(img)
    tot = cx = cy = 0.0
    for y in range(h):
        for x in range(w):
            v = max(float(img[y][x]), 0.0)
            tot += v
            cx += v * x
            cy += v * y
    if tot <= 0:
        return (w - 1) / 2.0, (h - 1) / 2.0
    return cx / tot, cy / tot


def _shift_image(img, dx, dy, fill=0.0):
    h, w = _size(img)
    out = [[fill] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            sx, sy = x - dx, y - dy
            if 0 <= sx < w and 0 <= sy < h:
                out[y][x] = float(img[sy][sx])
    return out


def _sad(a, b):
    return sum(abs(float(av) - float(bv)) for ra, rb in zip(a, b)
               for av, bv in zip(ra, rb))


def find_shift(epoch1, epoch2, max_shift=5):
    """Integer (dx, dy) to apply to epoch2 so it best matches epoch1."""
    c1x, c1y = _centroid(epoch1)
    c2x, c2y = _centroid(epoch2)
    guess = (int(round(c1x - c2x)), int(round(c1y - c2y)))
    gx = max(-max_shift, min(max_shift, guess[0]))
    gy = max(-max_shift, min(max_shift, guess[1]))
    best, best_sad = (gx, gy), math.inf
    for dy in range(gy - 2, gy + 3):
        for dx in range(gx - 2, gx + 3):
            if abs(dx) > max_shift or abs(dy) > max_shift:
                continue
            s = _sad(epoch1, _shift_image(epoch2, dx, dy))
            if s < best_sad:
                best_sad, best = s, (dx, dy)
    return best


def _check_shapes(epoch1, epoch2, var1=None, var2=None):
    h, w = _size(epoch1)
    if _size(epoch2) != (h, w):
        raise ValueError("epoch1 and epoch2 must have the same shape")
    for name, v in (("var1", var1), ("var2", var2)):
        if v is not None and _size(v) != (h, w):
            raise ValueError(f"{name} must match image shape")
    return h, w


def compare_epochs(epoch1, epoch2, var1=None, var2=None,
                   max_shift=5, nsig=5.0):
    """Align epoch2 to epoch1, subtract, and build a significance map.

    Significance per pixel: |diff| / sqrt(var1 + var2); without variance
    maps a Poisson-like noise of max(pixel, 0) + 1 is assumed.
    """
    h, w = _check_shapes(epoch1, epoch2, var1, var2)
    dx, dy = find_shift(epoch1, epoch2, max_shift=max_shift)
    e2 = _shift_image(epoch2, dx, dy)
    v2 = _shift_image(var2, dx, dy) if var2 is not None else None

    diff, significance, mask = [], [], []
    n_changed = 0
    max_sig = 0.0
    for y in range(h):
        drow, srow, mrow = [], [], []
        for x in range(w):
            a = float(epoch1[y][x])
            b = float(e2[y][x])
            d = b - a
            if var1 is not None:
                va = max(float(var1[y][x]), 0.0)
            else:
                va = max(a, 0.0) + 1.0
            if v2 is not None:
                vb = max(float(v2[y][x]), 0.0)
            else:
                vb = max(b, 0.0) + 1.0
            sig = abs(d) / math.sqrt(va + vb + 1e-12)
            changed = sig >= nsig
            n_changed += 1 if changed else 0
            max_sig = max(max_sig, sig)
            drow.append(d)
            srow.append(sig)
            mrow.append(changed)
        diff.append(drow)
        significance.append(srow)
        mask.append(mrow)
    return {
        "shift": [dx, dy],
        "diff": diff,
        "significance": significance,
        "changed_mask": mask,
        "n_changed": n_changed,
        "changed_fraction": n_changed / float(h * w),
        "max_significance": max_sig,
    }
