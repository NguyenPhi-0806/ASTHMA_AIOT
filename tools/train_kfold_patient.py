#!/usr/bin/env python3
"""K-fold phan tang theo BENH NHAN tren ICBHI (chi cua so sach 1x).

Sua 2 loi cua ban cu:
  1. Bat buoc loai bo cua so tron nhieu (`is_noisy == True`) khoi ICBHI truoc khi
     xoay fold — tranh de val/test bi cham tren audio tron nhieu va dem 2x.
  2. Chia fold phan tang theo so cua so wheeze/normal cua tung benh nhan —
     tranh lech ty le wheeze 5% vs 48% lam meo precision.

Board/CoughVID giu nguyen split goc de so sanh duoc voi baseline.

Chay tren Colab:
    BASE=/content/retrain/trainNoise0/features.npz CODE=/content/kfold \
    FOLDS=5 python train_kfold_patient.py
"""
import json
import os
import sys
import types

import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/trainNoise0/features.npz")
CODE = os.environ.get("CODE", "/content/kfold")
FOLDS = int(os.environ.get("FOLDS", "5"))
EPOCHS = int(os.environ.get("EPOCHS", "40"))
PATIENCE = int(os.environ.get("PATIENCE", "8"))
SEED = 42

sys.path.insert(0, CODE)
os.environ.setdefault("V11_DROP_SPR", "1")
os.environ.setdefault("V10_BOARD_REPEAT", "2")


def stratified_patient_folds(pat_ic, y_ic, k):
    """Chia benh nhan ICBHI thanh k fold can bang ca wheeze lan normal."""
    stats = {}
    for p in sorted({str(x) for x in pat_ic}):
        m = pat_ic == p
        n_wz = int((y_ic[m] == 2).sum())
        n_nm = int((y_ic[m] == 0).sum())
        stats[p] = (n_wz, n_nm, int(m.sum()))

    # Phan nhom: benh nhan co wheeze truoc (sap giam dan theo so mau wheeze),
    # sau do den benh nhan chi co normal (sap giam dan theo so mau normal).
    has_wz = sorted([p for p, s in stats.items() if s[0] > 0],
                    key=lambda p: (-stats[p][0], -stats[p][2], p))
    only_nm = sorted([p for p, s in stats.items() if s[0] == 0],
                     key=lambda p: (-stats[p][1], p))

    folds = [[] for _ in range(k)]
    fold_wz = [0] * k
    fold_nm = [0] * k
    fold_n = [0] * k

    for p in has_wz:
        idx = min(range(k), key=lambda i: (fold_wz[i], fold_n[i], len(folds[i]), i))
        folds[idx].append(p)
        fold_wz[idx] += stats[p][0]
        fold_nm[idx] += stats[p][1]
        fold_n[idx] += stats[p][2]

    for p in only_nm:
        idx = min(range(k), key=lambda i: (fold_nm[i], len(folds[i]), fold_n[i], i))
        folds[idx].append(p)
        fold_wz[idx] += stats[p][0]
        fold_nm[idx] += stats[p][1]
        fold_n[idx] += stats[p][2]

    return folds, stats


def main():
    import train_v9_clean as T  # noqa: E402
    T.BOARD_REPEAT = 2
    d = np.load(BASE, allow_pickle=True)
    if "is_noisy" not in d.files:
        raise ValueError(
            f"{BASE} thieu mang 'is_noisy'. Khong duoc chay k-fold tren features.npz cu "
            "(co cua so tron nhieu 2x lan vao tap train goc). Hay build lai bang "
            "tools/train_v9_clean.py (V11_NOISE_ICBHI=0)."
        )
    X, y, sp0, src, pat, is_noisy = (
        d["X"], d["y"], d["split"], d["source"], d["patient"], d["is_noisy"].astype(bool)
    )

    # Giu 100% cua so sach cho ICBHI; board/coughvid giu nguyen
    drop_icbhi_noisy = (src == "icbhi") & is_noisy
    if drop_icbhi_noisy.any():
        keep = ~drop_icbhi_noisy
        print(f"Bo {int(drop_icbhi_noisy.sum())} cua so ICBHI tron nhieu, giu {int(keep.sum())} mau",
              flush=True)
        X, y, sp0, src, pat = X[keep], y[keep], sp0[keep], src[keep], pat[keep]

    ic = src == "icbhi"
    folds, stats = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    print(f"{len(stats)} benh nhan ICBHI sach -> {FOLDS} fold phan tang:", flush=True)
    for k, fp in enumerate(folds):
        n_wz = sum(stats[p][0] for p in fp)
        n_tot = sum(stats[p][2] for p in fp)
        print(f"  fold {k}: {len(fp)} bn | {n_tot} cua so | wheeze {n_wz} ({100*n_wz/max(n_tot,1):.1f}%)",
              flush=True)

    args = types.SimpleNamespace(epochs=EPOCHS, patience=PATIENCE)
    rows = []
    for k in range(FOLDS):
        test_p = set(folds[k])
        val_p = set(folds[(k + 1) % FOLDS])
        sp = sp0.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(test_p))] = "test"
        sp[ic & np.isin(pat, list(val_p))] = "val"

        out = os.path.join(CODE, f"out_fold{k}")
        os.makedirs(out, exist_ok=True)
        np.savez(os.path.join(out, "features.npz"),
                 X=X, y=y, split=sp, source=src, patient=pat)
        T.OUT, T.TAG = out, f"fold{k}"
        n_te_wz = sum(stats[p][0] for p in test_p)
        n_te_tot = sum(stats[p][2] for p in test_p)
        print(f"\n===== FOLD {k}: test={len(test_p)} bn ({n_te_tot} mau, wheeze {n_te_wz}) "
              f"val={len(val_p)} bn train={int((sp[ic] == 'train').sum())} mau =====", flush=True)
        T.train(args)

        m = json.load(open(os.path.join(out, f"fold{k}_metrics.json")))
        ti = m.get("test_icbhi", {})
        rows.append({
            "fold": k,
            "n_test_patient": len(test_p),
            "n_test_sample": ti.get("n"),
            "n_test_wheeze": n_te_wz,
            "wheeze_pct": round(100.0 * n_te_wz / max(n_te_tot, 1), 2),
            "wheeze_auc": ti.get("wheeze_auc"),
            "wheeze_recall": ti.get("wheeze_recall"),
            "normal_recall": ti.get("normal_recall"),
            "recall_T0.1665": ti.get("T0.1665", {}).get("recall"),
            "precision_T0.1665": ti.get("T0.1665", {}).get("precision"),
            "precision_T0.3132": ti.get("T0.3132", {}).get("precision"),
            "platt": m.get("platt"),
        })
        print(f"FOLD {k} RESULT {json.dumps(rows[-1])}", flush=True)

    def ms(key):
        v = np.array([r[key] for r in rows if isinstance(r[key], (int, float))], float)
        return {"mean": round(float(v.mean()), 4), "std": round(float(v.std(ddof=1)), 4),
                "min": round(float(v.min()), 4), "max": round(float(v.max()), 4)}

    summary = {"folds": FOLDS, "seed": SEED, "clean_icbhi_only": True, "stratified": True,
               "per_fold": rows,
               "aggregate": {k: ms(k) for k in
                             ("wheeze_auc", "wheeze_recall", "normal_recall",
                              "recall_T0.1665", "precision_T0.1665", "precision_T0.3132")}}
    path = os.path.join(CODE, "kfold_summary.json")
    json.dump(summary, open(path, "w"), indent=1)
    print("\n===== K-FOLD SUMMARY (CLEAN + STRATIFIED) =====", flush=True)
    print(json.dumps(summary["aggregate"], indent=1), flush=True)
    print(f"Saved {path}", flush=True)


if __name__ == "__main__":
    main()
