#!/usr/bin/env python3
"""Chuan bi clip wheeze de phat qua loa va thu lai bang mach (replay).

Vi sao can script nay, khong phat thang file goc:

  1. Clip ICBHI bi thien lech rat manh o dai <50 Hz (do offset/drift cua may do):
     do tren 3 clip mau, 59-99% nang luong nam duoi 50 Hz. Loa dien thoai khong
     phat duoc dai do, con mach thi loc bo tu 100 Hz -> phat thang la phat rumble.
  2. Bien do giua cac clip lech nhau vai chuc dB -> khong kiem soat duoc muc am.

  Script loc dung dai firmware (100-2000 Hz), chuan hoa dinh ve -1 dBFS, them
  0.5 s lang o dau/cuoi, va chon clip trai deu tren cac benh nhan.

Chay:
  ~/.venv-ai/bin/python tools/make_replay_clips.py --out replay_clips --n 40
"""
import argparse
import csv
import glob
import os
import sys

import librosa
import numpy as np
import soundfile as sf

sys.path.insert(0, "/home/nht/Downloads/AI_Train")
import dsp_utils as D

SRC = ("/home/nht/Downloads/AI_Train/.colab_local/Asthma_AI_Workspace/"
       "Processed_Dataset/2_Wheeze")


def band_energy(y):
    """Nang luong trong dai firmware (100-2000 Hz) — dung de xep hang clip."""
    z = D.apply_bandpass_filter(y)
    return float(np.sqrt(np.mean(z ** 2)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--out", default="replay_clips")
    ap.add_argument("--n", type=int, default=40, help="so clip xuat ra")
    ap.add_argument("--per-patient", type=int, default=2, help="toi da moi benh nhan")
    ap.add_argument("--pad", type=float, default=0.5, help="giay lang them moi dau")
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.src, "*.wav")))
    if not files:
        sys.exit("khong thay clip nao trong " + a.src)

    # 1. do nang luong trong dai, gom theo benh nhan
    rows = []
    for p in files:
        y, _ = librosa.load(p, sr=D.SAMPLE_RATE)
        rows.append((os.path.basename(p).split("_")[1], band_energy(y), p))
    by_pat = {}
    for pat, e, p in rows:
        by_pat.setdefault(pat, []).append((e, p))
    for v in by_pat.values():
        v.sort(reverse=True)          # clip ro nhat truoc

    # 2. lay xoay vong tung benh nhan den khi du n
    picked, round_i = [], 0
    while len(picked) < a.n and round_i < a.per_patient:
        for pat in sorted(by_pat):
            if round_i < len(by_pat[pat]) and len(picked) < a.n:
                picked.append((pat,) + by_pat[pat][round_i])
        round_i += 1

    # 3. loc dai + chuan hoa + pad, ghi ra wav 16-bit
    os.makedirs(a.out, exist_ok=True)
    pad = np.zeros(int(a.pad * D.SAMPLE_RATE), np.float32)
    man = []
    for i, (pat, e, p) in enumerate(sorted(picked)):
        y, _ = librosa.load(p, sr=D.SAMPLE_RATE)
        y = D.apply_bandpass_filter(y).astype(np.float32)
        peak = float(np.max(np.abs(y)))
        if peak < 1e-4:
            continue
        y = y / peak * 0.89                       # -1 dBFS
        out = np.concatenate([pad, y, pad])
        name = "%02d_pat%s_%s" % (i, pat, os.path.basename(p))
        sf.write(os.path.join(a.out, name), out, D.SAMPLE_RATE, subtype="PCM_16")
        man.append(dict(file=name, patient=pat, source=p,
                        rms_band=round(e, 5), seconds=round(len(out) / D.SAMPLE_RATE, 2)))

    with open(os.path.join(a.out, "manifest.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(man[0]))
        w.writeheader()
        w.writerows(man)

    print("ghi %d clip -> %s" % (len(man), a.out))
    print("  benh nhan:", len({m["patient"] for m in man}))
    print("  do dai moi clip: %.1f s (%.1f s lang + 5 s + %.1f s lang)"
          % (man[0]["seconds"], a.pad, a.pad))
    print("  dai tan giu lai: %d-%d Hz (giong firmware)" % (D.LOW_CUT, D.HIGH_CUT))
    print("  manifest:", os.path.join(a.out, "manifest.csv"))
    print("\nPhat theo thu tu 01..%02d, moi clip cach nhau ~5 s, ghi lai ten file dang thu."
          % len(man))


if __name__ == "__main__":
    main()
