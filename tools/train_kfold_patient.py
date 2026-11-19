#!/usr/bin/env python3
"""K-fold theo BENH NHAN tren ICBHI, tai dung train() cua train_v9_clean.

Khong trich lai feature: dung features.npz co san, chi gan lai split theo fold.
Board/CoughVID giu nguyen split goc de so sanh duoc voi baseline.

Chay tren Colab:
    BASE=/content/calib/features.npz CODE=/content/kfold \
    FOLDS=5 python train_kfold_patient.py
"""
import json
import os
import sys
import types

import numpy as np

BASE = os.environ.get("BASE", "/content/calib/features.npz")
CODE = os.environ.get("CODE", "/content/kfold")
FOLDS = int(os.environ.get("FOLDS", "5"))
EPOCHS = int(os.environ.get("EPOCHS", "40"))
PATIENCE = int(os.environ.get("PATIENCE", "8"))
SEED = 42

sys.path.insert(0, CODE)
os.environ.setdefault("V11_DROP_SPR", "1")
os.environ.setdefault("V10_BOARD_REPEAT", "2")
import train_v9_clean as T  # noqa: E402

T.BOARD_REPEAT = 2


def main():
    d = np.load(BASE, allow_pickle=True)
    X, y, sp0, src, pat = d["X"], d["y"], d["split"], d["source"], d["patient"]
    ic = src == "icbhi"
    patients = np.array(sorted({str(p) for p in pat[ic]}))
    rng = np.random.default_rng(SEED)
    rng.shuffle(patients)
    folds = np.array_split(patients, FOLDS)
    print(f"{len(patients)} benh nhan ICBHI -> {FOLDS} fold "
          f"({[len(f) for f in folds]})", flush=True)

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
        print(f"\n===== FOLD {k}: test={len(test_p)} val={len(val_p)} "
              f"train={int((sp[ic] == 'train').sum())} cua so =====", flush=True)
        T.train(args)

        m = json.load(open(os.path.join(out, f"fold{k}_metrics.json")))
        ti = m.get("test_icbhi", {})
        rows.append({
            "fold": k,
            "n_test_patient": len(test_p),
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

    summary = {"folds": FOLDS, "seed": SEED, "per_fold": rows,
               "aggregate": {k: ms(k) for k in
                             ("wheeze_auc", "wheeze_recall", "normal_recall",
                              "recall_T0.1665", "precision_T0.1665", "precision_T0.3132")}}
    path = os.path.join(CODE, "kfold_summary.json")
    json.dump(summary, open(path, "w"), indent=1)
    print("\n===== K-FOLD SUMMARY =====", flush=True)
    print(json.dumps(summary["aggregate"], indent=1), flush=True)
    print(f"Saved {path}", flush=True)


if __name__ == "__main__":
    main()
