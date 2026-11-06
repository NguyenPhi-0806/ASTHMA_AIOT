#!/usr/bin/env python3
"""Sinh AUDIT_DELIVERABLES/audit/data_lineage.csv tu features.npz (so lieu do, khong suy dien)."""
import csv, collections
import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
d = np.load(ROOT + "/trainV9/features.npz", allow_pickle=True)
X, y, sp, src, pat = d["X"], d["y"], d["split"], d["source"], d["patient"]
rows = []
for s in ["train", "val", "test"]:
    for so in sorted(set(src.tolist())):
        m = (sp == s) & (src == so)
        if not m.any():
            continue
        lab = collections.Counter(y[m].tolist())
        Xm = X[m].astype(np.float32)
        rows.append(dict(
            split=s, source=so, n_windows=int(m.sum()),
            n_normal=lab.get(0, 0), n_cough=lab.get(1, 0), n_wheeze=lab.get(2, 0),
            n_patient_labels=len(set(pat[m].tolist())),
            zero_frac_pixels=round(float((Xm < 1e-6).mean()), 4),
            mean_signal_std=round(float(Xm.std()), 4),
            median_window_mean=round(float(np.median(Xm.mean(axis=(1, 2)))), 4),
            mean_signal=round(float(Xm.mean()), 4),
            shape="(64,129)",
            float_encoding="float16 in [0,1] = (mel_db+80)/80",
        ))
with open(ROOT + "/AUDIT_DELIVERABLES/audit/data_lineage.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
tot = sum(r["n_windows"] for r in rows)
print(f"{len(rows)} rows, total {tot} windows")
for r in rows:
    print(r["split"], r["source"], r["n_windows"], r["n_normal"], r["n_cough"], r["n_wheeze"],
          "labels", r["n_patient_labels"], "zeroPix", r["zero_frac_pixels"], "mean", r["mean_signal"])
