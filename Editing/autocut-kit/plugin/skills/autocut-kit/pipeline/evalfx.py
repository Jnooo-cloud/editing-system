#!/usr/bin/env python3
"""Effect eval: how close a rebuilt effect comes to its reference, measured on the motion, not the look.

It compares the reference window with the test window (each stretched to the same length) on:
  timing   when things move: the two motion curves (mean frame-to-frame change), best correlation within a small
           shift, and that shift in seconds (+ = yours is late)
  layout   where things move: a 9x16 heat map of the strong changes (graphics edges), overlap of the two maps
  light    the brightness over time (slabs, cards, flashes, dips), correlated at the same shift
The speaker is masked out first (MediaPipe pose segmentation, in the MediaPipe venv), so their own movement doesn't
count as the effect's; without MediaPipe it measures the whole frame and says so. Brightness counts in either
direction (light type on a dark room and ink on a bright wall are the same move).
Colours, fonts and the footage itself are left out on purpose: the rebuild is meant to wear the creator's pack and
play on their footage. Scores are 0-10; `overall` weighs timing 0.4, layout 0.35, light 0.25.
It also writes pairs.jpg: 8 matched moments, the reference on top, yours below (shift-corrected), for the judge.

Run: PY pipeline/evalfx.py <ref.mp4> <ref start> <ref end> <test.mp4> <test start> <test end> <out dir>
     (effect.py score <name> runs it on the windows of the last compare)
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

W, H, FPS, N = 270, 480, 15, 48          # analysis frame, sample rate, samples per window
GRID = (9, 16)                           # layout map: columns x rows
EDGE = 22                                # a pixel change at least this strong counts for the layout map (0-255)


def read(path, a, b, w=W, h=H, gray=True, need=3):
    """the window a..b of a video at FPS, letterboxed to w x h -> array [frames, h, w(, 3)]"""
    fit = f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    fmt, ch = ("gray", 1) if gray else ("rgb24", 3)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", path, "-t", f"{b - a:.3f}", "-vf", fit,
                          "-f", "rawvideo", "-pix_fmt", fmt, "-"], capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, np.uint8)
    n = arr.size // (w * h * ch)
    if n < need:
        sys.exit(f"too few frames in {path} {a}-{b}")
    return arr[:n * w * h * ch].reshape((n, h, w) if gray else (n, h, w, 3)).astype(np.float32)


def person_masks(path, a, b, n):
    """speaker masks [n, H, W] (1 = person, dilated), or None without MediaPipe"""
    try:
        import tempfile
        import models
        if not (models.have("pose_landmarker_full.task") and os.path.exists(os.path.join(models.VENV_MP, "bin", "python"))):
            return None
        out = os.path.join(tempfile.mkdtemp(), "m.npy")
        subprocess.run([os.path.join(models.VENV_MP, "bin", "python"), os.path.join(os.path.dirname(__file__), "evalfx_mask.py"),
                        path, str(a), str(b), str(FPS), str(W), str(H), out, models.path("pose_landmarker_full.task")],
                       check=True, capture_output=True)
        m = np.load(out)[:n].astype(bool)
    except Exception as e:                                                # noqa: BLE001
        print(f"note: no person mask ({e}); measuring the whole frame")
        return None
    r = 6                                                                 # grow the mask a little (hair, motion blur)
    g = m.copy()
    for dy in range(-r, r + 1, 3):
        for dx in range(-r, r + 1, 3):
            g |= np.roll(np.roll(m, dy, axis=1), dx, axis=2)
    return g


def resample(x, n=N):
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


def norm(x):
    x = x - x.mean()
    s = x.std()
    return x / s if s > 1e-6 else x * 0


def shifted_corr(a, b, k):
    """correlation of a and b with b moved k samples later (k > 0: b lags)"""
    if k > 0:
        a, b = a[:-k], b[k:]
    elif k < 0:
        a, b = a[-k:], b[:k]
    if len(a) < 8 or a.std() < 1e-6 or b.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def analyse(frames, masks=None):
    d = np.abs(np.diff(frames, axis=0))                                   # [n-1, h, w]
    keep = None
    if masks is not None and len(masks) >= len(frames):
        keep = ~(masks[1:len(frames)] | masks[:len(frames) - 1])         # not the speaker in either frame
        d = d * keep
    motion = d.mean(axis=(1, 2))
    strong = (d > EDGE).sum(axis=0).astype(np.float64)                    # where the strong changes are
    gh, gw = H // GRID[1], W // GRID[0]
    heat = strong[:gh * GRID[1], :gw * GRID[0]].reshape(GRID[1], gh, GRID[0], gw).sum(axis=(1, 3))
    heat = heat / heat.sum() if heat.sum() > 0 else heat
    if keep is not None:
        light = np.array([f[k].mean() if k.any() else f.mean() for f, k in zip(frames[1:], keep)])
    else:
        light = frames.mean(axis=(1, 2))[1:]
    return resample(motion), heat, resample(light)


def pairs_sheet(ref, rs, re_, test, ts, te, shift, out):
    """8 matched moments: reference above, yours below (yours shifted by the measured lag)"""
    pw, ph, n = 180, 320, 8
    sheet = Image.new("RGB", (n * pw, 2 * ph + 46), (18, 18, 18))
    dr = ImageDraw.Draw(sheet)
    for i in range(n):
        p = (i + 0.5) / n
        tr, tt = rs + p * (re_ - rs), min(te, max(ts, ts + p * (te - ts) + shift))
        for row, (path, t) in enumerate(((ref, tr), (test, tt))):
            fr = read(path, t, t + 0.2, pw, ph, gray=False, need=1)[0].astype(np.uint8)
            sheet.paste(Image.fromarray(fr), (i * pw, 22 + row * (ph + 2)))
        dr.text((i * pw + 4, 4), f"pair {i + 1}  {p * 100:.0f}%", fill=(230, 230, 230))
    dr.text((4, 2 * ph + 28), "top: reference   bottom: yours (shift-corrected)", fill=(170, 170, 170))
    sheet.save(out, quality=88)


def score_clips(ref, rs, re_, test, ts, te, outdir):
    os.makedirs(outdir, exist_ok=True)
    fr, ft = read(ref, rs, re_), read(test, ts, te)
    mr, hr, lr = analyse(fr, person_masks(ref, rs, re_, len(fr)))
    mt, ht, lt = analyse(ft, person_masks(test, ts, te, len(ft)))
    kmax = int(round(min(0.6, 0.4 * (te - ts)) / (te - ts) * (N - 1)))   # a shift of up to 0.6 s (40% of short windows)
    ks = range(-kmax, kmax + 1)
    corr = {k: shifted_corr(mr / (mr.max() or 1), mt / (mt.max() or 1), k) for k in ks}
    k = max(corr, key=lambda x: (round(corr[x], 3), -abs(x)))
    lag = k / (N - 1) * (te - ts)
    timing = 10 * max(0.0, corr[k]) - 4 * min(1.0, abs(lag) / 0.5)
    layout = 10 * float(np.minimum(hr, ht).sum())
    lcorr = shifted_corr(norm(lr), norm(lt), k)
    flat = lr.std() < 1.5 and lt.std() < 1.5                              # neither changes brightness: they agree
    light = 10.0 if flat else 10 * abs(lcorr)                            # either direction: light on dark = ink on light
    S = dict(timing=round(max(0.0, timing), 1), layout=round(layout, 1), light=round(light, 1))
    S["overall"] = round(0.4 * S["timing"] + 0.35 * S["layout"] + 0.25 * S["light"], 1)
    S["detail"] = dict(motion_corr=round(corr[k], 3), shift_s=round(lag, 3), light_corr=round(lcorr, 3),
                       light_flat=bool(flat), ref=[ref, rs, re_], test=[test, ts, te])
    pairs_sheet(ref, rs, re_, test, ts, te, lag, os.path.join(outdir, "pairs.jpg"))
    json.dump(S, open(os.path.join(outdir, "score.json"), "w"), indent=1)
    return S


def main():
    a = sys.argv[1:]
    if len(a) != 7:
        sys.exit(__doc__)
    S = score_clips(a[0], float(a[1]), float(a[2]), a[3], float(a[4]), float(a[5]), a[6])
    d = S["detail"]
    print(f"timing {S['timing']}  layout {S['layout']}  light {S['light']}  overall {S['overall']}  "
          f"(motion r {d['motion_corr']}, yours {d['shift_s']:+.2f}s, light r {d['light_corr']})")
    print(os.path.join(a[6], "pairs.jpg"))


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    main()
