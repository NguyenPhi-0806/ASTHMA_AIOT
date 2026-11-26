#!/usr/bin/env python3
"""Nang luong dai 100-2000 Hz (dai cua mo hinh) trong 40 clip replay so voi muc nen.

Muc dich: kiem tra gia thuyet 'loa khong truyen duoc dai wheeze' ma KHONG can board.
Neu clip co nang luong dai ro rang ma board van p~0.05 thi nguyen nhan khong phai 'clip be'.
"""
import glob
import json
import os

import numpy as np
from scipy.signal import welch

ROOT = "/home/nht/Downloads/AI_Train"
rows = []
for w in sorted(glob.glob(os.path.join(ROOT, "replay_clips/*.wav"))):
    import soundfile as sf
    y, sr = sf.read(w, dtype="float32")
    if y.ndim > 1:
        y = y.mean(1)
    f, P = welch(y, fs=sr, nperseg=4096)
    total = P[(f > 50) & (f < 8000)].sum()
    band = P[(f >= 100) & (f <= 2000)].sum()
    hi = P[(f >= 2000) & (f < 8000)].sum()
    rows.append(dict(file=os.path.basename(w), sr=sr, dur=round(len(y) / sr, 2),
                     band_frac_100_2000=round(float(band / total), 4),
                     hi_frac_2000_8000=round(float(hi / total), 4),
                     band_db_rel=round(float(10 * np.log10(band / hi + 1e-12)), 2)))
bands = [r["band_frac_100_2000"] for r in rows]
out = {"n": len(rows),
       "band_frac_100_2000_min": min(bands), "median": round(float(np.median(bands)), 4), "max": max(bands),
       "note": "ty le nang luong 100-2000 Hz tren tong 50-8000 Hz cua chinh file clip",
       "per_clip": rows}
json.dump(out, open(os.path.join(ROOT, "AUDIT_DELIVERABLES/evidence/inband_energy.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "per_clip"}, indent=1))
