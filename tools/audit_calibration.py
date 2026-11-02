#!/usr/bin/env python3
"""Kiem tra mot model truoc khi nap vao firmware.

Tra loi 4 cau, bang so lieu chu khong phai suy doan:
  1. AUC tung NGUON du lieu — AUC tong thap la do nguon nao?
  2. Calibration co dung tren tung nguon khong, hay chi dep tren tong?
  3. Tren cua so phong that (khong trung train), model co tin la wheeze khong?
  4. Tai nguong trien khai, sai o dau (bo sot wheeze nao, bao nham cai gi)?

Dung:
  ~/.venv-ai/bin/python tools/audit_calibration.py \
      --probs trainV8.3/val_v83_A_probs.npz \
      --calib trainV8.3/calibration_v83_A.json
  # doi chieu 2 ban:
  ~/.venv-ai/bin/python tools/audit_calibration.py --probs A.npz --calib A.json \
      --compare trainV8.3/val_v83_probs.npz trainV8.3/calibration_v83.json
"""
import argparse
import json
import math

import numpy as np
from sklearn.metrics import roc_auc_score


def logit(p, eps=1e-6):
    p = np.clip(p, eps, 1 - eps)
    return np.log(p / (1 - p))


def platt(p, a, b):
    return 1 / (1 + np.exp(-(a * logit(p) + b)))


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return p, max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def ece(p, y, bins=10):
    idx = np.clip((p * bins).astype(int), 0, bins - 1)
    return float(sum((idx == b).mean() * abs(p[idx == b].mean() - y[idx == b].mean())
                     for b in range(bins) if (idx == b).any()))


def audit(path, calib_path, label):
    d = np.load(path, allow_pickle=True)
    dd = d
    wz = d["wz"].astype(float)
    src = np.array([str(s) for s in d["src"]] if "src" in d.files
                   else [str(s) for s in d["source"]])
    y = (d["y"].astype(int) == 2).astype(int)      # 1 = wheeze
    c = json.load(open(calib_path))
    a, b = c["platt_a"], c["platt_b"]
    pcal = platt(wz, a, b)
    T = c["anchors"]["T_ALERT"]["calibrated"]

    print(f"\n{'=' * 72}\n{label}  |  n = {len(y)}  |  Platt a={a:.4f} b={b:.4f}")
    print(f"{'=' * 72}")

    print("\n[1] AUC theo NGUON (raw, truoc Platt — Platt khong doi thu hang)")
    groups = sorted(set(src.tolist()))
    for g in groups:
        m = src == g
        pos = int(y[m].sum())
        if pos == 0 or pos == int(m.sum()):
            print(f"  {g:16s} n={int(m.sum()):5d}  (chi 1 lop, khong tinh AUC)")
            continue
        auc = roc_auc_score(y[m], wz[m])
        print(f"  {g:16s} n={int(m.sum()):5d}  wheeze={pos:4d}  AUC={auc:.4f}")
    if 0 < y.sum() < len(y):
        print(f"  {'TONG':16s} n={len(y):5d}  wheeze={int(y.sum()):4d}  AUC={roc_auc_score(y, wz):.4f}")

    print("\n[2] Calibration theo nguon (ECE cang nho cang tot)")
    print(f"  {'nguon':16s} {'n':>5s} {'ECE raw':>9s} {'ECE cal':>9s} {'p50 raw':>8s} {'p50 cal':>8s}")
    for g in groups:
        m = src == g
        if len(set(y[m].tolist())) < 2:
            print(f"  {g:16s} {int(m.sum()):5d}  (chi 1 lop)")
            continue
        print(f"  {g:16s} {int(m.sum()):5d} {ece(wz[m], y[m]):9.3f} {ece(pcal[m], y[m]):9.3f} "
              f"{np.median(wz[m]):8.3f} {np.median(pcal[m]):8.3f}")
    print(f"  {'TONG':16s} {len(y):5d} {ece(wz, y):9.3f} {ece(pcal, y):9.3f}")

    print(f"\n[3] Tai nguong trien khai T_ALERT = {T:.4f}")
    print("  (tren nguon phong, T_ALERT la moc p_raw 0.40 da hieu chinh)")
    for g in ("indomain", "indomain_wz", "indomain_noisy"):
        m = src == g
        if not m.any():
            continue
        if g.startswith("indomain_") or g == "indomain":
            neg = m & (y == 0)
            pos = m & (y == 1)
            if neg.any():
                fp = int((pcal[neg] >= T).sum())
                print(f"  {g} normal : FP {fp}/{int(neg.sum())} = "
                      f"{100 * wilson(fp, int(neg.sum()))[0]:.1f}%  | max p = {pcal[neg].max():.4f}")
            if pos.any():
                tp = int((pcal[pos] >= T).sum())
                print(f"  {g} cough  : recall {100 * wilson(tp, int(pos.sum()))[0]:.1f}%")
        if g == "indomain_wz":
            # indomain_wz la wheeze CO nhan 2 trong features, not y==1
            pos = m & (dd["y"].astype(int) == 2)
            if pos.any():
                tp = int((pcal[pos] >= T).sum())
                print(f"  indomain_wz wheeze: recall {100 * wilson(tp, int(pos.sum()))[0]:.1f}% "
                      f"({tp}/{int(pos.sum())})")

    print("\n[4] Sai o dau tren nguon cong khai (ICBHI / SPRSound)")
    for g in ("icbhi", "sprsound", "coughvid"):
        m = src == g
        if not m.any():
            continue
        pos, neg = m & (y == 1), m & (y == 0)
        if pos.any() and neg.any():
            print(f"  {g:16s} recall {100 * (pcal[pos] >= T).mean():5.1f}% "
                  f"({int((pcal[pos] >= T).sum())}/{int(pos.sum())})  |  "
                  f"spec {100 * (pcal[neg] < T).mean():5.1f}%  |  "
                  f"bao nham {100 * (pcal[neg] >= T).mean():5.1f}%")
    return dict(path=path, auc=float(roc_auc_score(y, wz)) if 0 < y.sum() < len(y) else None,
                ece=ece(pcal, y), T=T)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probs", required=True)
    ap.add_argument("--calib", required=True)
    ap.add_argument("--compare", nargs=2, default=None,
                    metavar=("PROBS", "CALIB"), help="ban thu hai de doi chieu")
    a = ap.parse_args()
    r1 = audit(a.probs, a.calib, "BAN CHINH")
    if a.compare:
        r2 = audit(a.compare[0], a.compare[1], "BAN DOI CHIEU")
        print(f"\n{'=' * 72}\nSO SANH TONG")
        print(f"  AUC  : {r1['auc']:.4f}  vs  {r2['auc']:.4f}   (delta {r1['auc'] - r2['auc']:+.4f})")
        print(f"  ECE  : {r1['ece']:.4f}  vs  {r2['ece']:.4f}")
        print(f"  T_AL : {r1['T']:.4f}  vs  {r2['T']:.4f}")


if __name__ == "__main__":
    main()
