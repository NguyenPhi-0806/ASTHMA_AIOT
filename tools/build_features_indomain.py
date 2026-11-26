#!/usr/bin/env python3
"""Tron du lieu thu tai phong khanh (in-domain) vao features cache.

Them 2 loai cua so vao features_v8x.npz co san:
  1. normal/cough thu bang INMP441 (tools/wav_receiver/dataset/) -> nhan 0/1,
     moi file 1 group rieng (IND_<ten file>).
  2. wheeze ICBHI (Processed_Dataset/2_Wheeze) tron nhieu phong khanh o
     SNR 5..15 dB -> nhan 2, GIU NGUYEN group ICBHI_<benh nhan> de khong ro ri
     qua k-fold.

  --noise-all: them ban nhieu phong cho ca normal/cough (source "indomain_noisy").
  Chi tron nhieu vao wheeze thi model hoc "on => wheeze".

Khong sua file goc: ghi ra file moi.

Chay: ~/.venv-ai/bin/python tools/build_features_indomain.py
Ra : trainV8/features_v82_indomain.npz (mac dinh)
"""
import argparse
import glob
import hashlib
import os
import sys

import librosa
import numpy as np

sys.path.insert(0, "/home/nht/Downloads/AI_Train")
sys.path.insert(0, "/home/nht/retrain_work/retrain")
import build_dataset_v8 as B  # mel/augment/linspace_windows/SR/NS: mot nguon su that

ROOT = "/home/nht/Downloads/AI_Train"
DATASET = f"{ROOT}/ASTHMA_AIOT/tools/wav_receiver/dataset"
WHEEZE = f"{ROOT}/.colab_local/Asthma_AI_Workspace/Processed_Dataset/2_Wheeze"
BASE = f"{ROOT}/trainV8/features_v82.npz"
OUT = f"{ROOT}/trainV8/features_v82_indomain.npz"


def load(path):
    try:
        y, _ = librosa.load(path, sr=B.SR)
        return y
    except Exception as e:  # file hong thi bo qua, khong lam hong ca cache
        print(f"  [skip] {os.path.basename(path)}: {e}")
        return None


def mix_noise(y, noise, rng, snr_db):
    """Tron noise vao y o SNR cho truoc; noise ngan thi lap lai."""
    if len(noise) < len(y):
        noise = np.tile(noise, int(np.ceil(len(y) / max(len(noise), 1))))
    off = int(rng.integers(0, len(noise) - len(y) + 1))
    n = noise[off:off + len(y)]
    pn = float(np.mean(n ** 2))
    if pn <= 1e-12:
        return y
    a = np.sqrt(float(np.mean(y ** 2)) / (pn * 10 ** (snr_db / 10)))
    return y * rng.uniform(0.6, 1.4) + a * n


def inband_fraction(y):
    """Ti le nang luong nam trong dai firmware (100-2000 Hz).

    Ban ghi bi thu qua gain (tieng rum duoi 100 Hz lan at) se co ti le nay rat
    thap: do tren 109 clip that, buoi thu 2026-10-11 roi vao 0.003-0.029 trong
    khi buoi 2026-11-02 o 0.13-0.30. Sau khi loc bo dai thap, phan con lai chi
    la nhieu nen cua mach -> khong phai mau "phong yen tinh" hop le.
    """
    e = float(np.mean(np.asarray(y, np.float64) ** 2))
    if e <= 1e-12:
        return 0.0
    yb = B.D.apply_bandpass_filter(y).astype(np.float64)
    return float(np.mean(yb ** 2)) / e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--dataset", default=DATASET)
    ap.add_argument("--wheeze", default=WHEEZE)
    ap.add_argument("--aug-per-win", type=int, default=B.AUG_PER_WIN)
    ap.add_argument("--wheeze-per-file", type=int, default=1)
    ap.add_argument("--noise-all", action="store_true",
                    help="them ban nhieu phong cho CA normal/cough (khong chi wheeze), "
                         "cung dai SNR 5..15 dB -> nhieu khong con la dau hieu cua wheeze")
    ap.add_argument("--noisy-per-win", type=int, default=2,
                    help="so ban nhieu sinh ra cho moi cua so in-room (khi co --noise-all)")
    ap.add_argument("--min-inband", type=float, default=0.0,
                    help="loai clip co ti le nang luong 100-2000 Hz duoi nguong nay "
                         "(ghi qua gain / rum lan at). Khuyen nghi 0.05")
    a = ap.parse_args()

    d = np.load(a.base, allow_pickle=True)
    X, Y = list(d["X"]), list(d["y"].astype(np.int8))
    G, S = list(d["groups"]), list(d["source"])
    n0 = len(X)
    known_groups = set(G)
    print("base:", a.base, "| cua so:", n0,
          "| nhan:", np.bincount(np.array(Y), minlength=4), flush=True)

    # ---- 1. normal / cough thu tai phong khanh ----
    noise_pool = []
    inroom = []          # (wins, label, stem) de sinh ban nhieu o buoc 1b
    dropped = []         # clip bi loai vi nang luong dai 100-2000 Hz qua thap
    for label, sub in ((0, "normal"), (1, "cough")):
        files = sorted(glob.glob(f"{a.dataset}/{sub}/*.wav"))
        n_clip = 0
        for p in files:
            y = load(p)
            if y is None or len(y) < B.SR // 3:
                continue
            if a.min_inband > 0:
                fr = inband_fraction(y)
                if fr < a.min_inband:
                    dropped.append((os.path.basename(p), fr))
                    continue
            stem = os.path.splitext(os.path.basename(p))[0]
            # Seed tu ten file (dinh thay vi os.urandom(4) truoc day -> khong reproduce)
            rng = np.random.default_rng(
                20261108 + int.from_bytes(
                    hashlib.sha1(stem.encode("utf-8")).digest()[:4], "little"))
            wins = B.linspace_windows(y, rng, n=3)
            for w in wins:
                X.append(B.mel(w))
                Y.append(label)
                G.append("IND_" + stem)
                S.append("indomain")
                for _ in range(a.aug_per_win):
                    X.append(B.mel(B.augment(w, rng)))
                    Y.append(label)
                    G.append("IND_" + stem)
                    S.append("indomain")
            inroom.append((wins, label, stem))
            n_clip += 1
            if sub == "normal":
                noise_pool.append(y)
        print(f"  {sub}: {n_clip} file, +{len(X) - n0} cua so (tich luy)", flush=True)

    if dropped:
        print("  loai %d clip vi inband < %.3f (ghi qua gain / rum lan at):"
              % (len(dropped), a.min_inband), flush=True)
        for name, fr in dropped[:12]:
            print("    %-28s inband=%.3f" % (name, fr), flush=True)
        if len(dropped) > 12:
            print("    ... va %d clip nua" % (len(dropped) - 12), flush=True)

    if not noise_pool:
        sys.exit("Khong co file normal nao trong dataset -> khong co noise de tron wheeze.")

    # ---- 1b. ban nhieu phong cho normal/cough (--noise-all) ----
    # Chi tron nhieu vao wheeze thi model hoc "on => wheeze"; den luc gap normal on
    # that trong phong thi lai thanh "on => khong phai wheeze" va recall sup. Tron
    # cung dai SNR cho ca phan khong-phai-wheeze de nhieu khong mang thong tin nhan.
    n_noisy = 0
    if a.noise_all:
        n1 = len(X)
        for wins, label, stem in inroom:
            for w in wins:
                for _ in range(a.noisy_per_win):
                    rng = np.random.default_rng()
                    noise = noise_pool[int(rng.integers(len(noise_pool)))]
                    z = mix_noise(w, noise, rng, float(rng.uniform(5, 15)))
                    X.append(B.mel(z))
                    Y.append(label)
                    G.append("IND_" + stem)
                    S.append("indomain_noisy")
                    n_noisy += 1
        print(f"  nhieu cho normal/cough: +{n_noisy} cua so (SNR 5..15 dB, "
              f"{a.noisy_per_win} ban/cua so)", flush=True)
    else:
        print("  (bo qua ban nhieu cho normal/cough — them --noise-all de bat)", flush=True)

    # ---- 2. wheeze ICBHI + nhieu phong khanh ----
    wz_files = sorted(glob.glob(f"{a.wheeze}/rec_*.wav"))
    n_wz, n_skip = 0, 0
    for p in wz_files:
        y = load(p)
        if y is None or len(y) < B.NS // 2:
            continue
        rec = os.path.basename(p).split("_")[1]
        grp = f"ICBHI_{rec}"
        if grp not in known_groups:
            n_skip += 1
            continue
        rng = np.random.default_rng()
        noise = noise_pool[int(rng.integers(len(noise_pool)))]
        for _ in range(a.wheeze_per_file):
            z = mix_noise(y, noise, rng, float(rng.uniform(5, 15)))
            X.append(B.mel(z))
            Y.append(2)
            G.append(grp)
            S.append("indomain_wz")
            n_wz += 1
    print(f"  wheeze+noise: {n_wz} cua so, bo {n_skip} file (group khong co trong base)",
          flush=True)

    X = np.stack(X).astype(d["X"].dtype)
    Y = np.array(Y, np.int8)
    G, S = np.array(G), np.array(S)
    print("moi:", X.shape, "| nhan:", np.bincount(Y, minlength=4), flush=True)
    print("them:", len(X) - n0, "| indomain:", int((S == "indomain").sum()),
          "| indomain_noisy:", int((S == "indomain_noisy").sum()),
          "| indomain_wz:", int((S == "indomain_wz").sum()), flush=True)
    np.savez_compressed(a.out, X=X, y=Y, groups=G, source=S)
    print("luu:", a.out, "%.0f MB" % (os.path.getsize(a.out) / 1e6), flush=True)


if __name__ == "__main__":
    main()
