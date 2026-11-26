#!/usr/bin/env python3
"""Kiem chat luong clip thu truoc khi build feature.

Bug da gap that: 9 clip normal thu ngay 2026-10-11 bi ghi qua gain (97-99,6%
nang luong duoi 100 Hz, dinh mau 0,77-0,97). Sau khi loc bo dai thap, phan
100-2000 Hz ma model dung chi con 0,4-2,9% -> la nhieu nen cua mach. Cac clip
nay gay ra gan nhu toan bo ti le bao nham, va neu khong phat hien som thi ket
qua danh gia sai hoan toan.

Chay:
  ~/.venv-ai/bin/python tools/check_recordings.py \
      --dataset ASTHMA_AIOT/tools/wav_receiver/dataset
"""
import argparse
import glob
import os
import sys

import librosa
import numpy as np

sys.path.insert(0, "/home/nht/Downloads/AI_Train")
import dsp_utils as D

SR = D.SAMPLE_RATE


def stats(y):
    y = np.asarray(y, np.float64)
    e = float(np.mean(y ** 2))
    yb = D.apply_bandpass_filter(y.astype(np.float32)).astype(np.float64)
    inband = float(np.mean(yb ** 2)) / e if e > 0 else 0.0
    return dict(peak=float(np.max(np.abs(y))), rms=float(np.sqrt(e)), inband=inband,
                dur=len(y) / SR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="ASTHMA_AIOT/tools/wav_receiver/dataset")
    ap.add_argument("--min-inband", type=float, default=0.05)
    ap.add_argument("--peak-max", type=float, default=0.5)
    ap.add_argument("--quiet", action="store_true", help="chi in file co van de")
    a = ap.parse_args()

    files = []
    for sub in ("normal", "cough", "wheeze"):
        files += sorted(glob.glob(os.path.join(a.dataset, sub, "*.wav")))
    if not files:
        sys.exit("khong thay .wav nao trong " + a.dataset)

    bad, warn, ok = [], [], 0
    print("%-24s %6s %7s %7s %8s  %s" % ("file", "giay", "peak", "rms", "inband", "ket luan"))
    print("-" * 74)
    for p in files:
        try:
            y, _ = librosa.load(p, sr=SR)
        except Exception as e:
            print("%-24s  [loi doc] %s" % (os.path.basename(p), e))
            bad.append(p)
            continue
        s = stats(y)
        tag = "OK"
        if s["inband"] < a.min_inband:
            tag = "LOAI — rum lan at, phai thu lai"
            bad.append(p)
        elif s["peak"] > a.peak_max:
            tag = "CANH BAO — gan clip, ha gain / doi vi tri"
            warn.append(p)
        elif s["peak"] < 0.01:
            tag = "CANH BAO — qua nho"
            warn.append(p)
        else:
            ok += 1
        if not a.quiet or tag != "OK":
            print("%-24s %6.2f %7.3f %7.4f %8.3f  %s"
                  % (os.path.basename(p), s["dur"], s["peak"], s["rms"], s["inband"], tag))

    print("\nTong: %d file | OK %d | canh bao %d | loai %d" % (len(files), ok, len(warn), len(bad)))
    if bad:
        print("\nFile bi loai (build se bo qua neu dung --min-inband %.2f):" % a.min_inband)
        for p in bad[:20]:
            print("  " + os.path.relpath(p, a.dataset))
        if len(bad) > 20:
            print("  ... va %d file nua" % (len(bad) - 20))
        print("\n=> Thu lai truoc khi build. Dat may xa quat/may lanh, khong de tren mat ban rung,")
        print("   ha gain neu peak > %.1f." % a.peak_max)
    else:
        print("\nTat ca file dat. Build duoc.")


if __name__ == "__main__":
    main()
