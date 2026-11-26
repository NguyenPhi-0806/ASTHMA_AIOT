#!/usr/bin/env python3
"""Phan tich nguong T tren probs 5-fold v8 co san (khong train lai).

Luu y trung thuc:
- Probs npz cua v8 la PROBS TEST (khong co val probs). Voi vay moi so lieu
  sweep tren test chi la INDICATIVE (nhin duong P-R), khong dung de "chon"
  nguong chinh thuc — nguong chinh thuc phai chon tren val (kfold v8.1 lam
  viec do). Cot T_old = nguong da ghi trong npz (chon tren val theo chinh
  sach v8: rec>=0.90 -> max spec).
- yhat dung dung quy tac head cua firmware: wz >= T -> WHEEZE, nguoc lai
  theo argmax softmax (mo phong override 1 lop).

Chay: ~/.venv-ai/bin/python tools/threshold_sweep_v8.py
Ra  : bang sweep theo fold + aggregate, JSON o trainV8/threshold_sweep_v8.json
"""
import glob
import json
import os

import numpy as np
from sklearn.metrics import f1_score

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBS = sorted(glob.glob(f"{BASE}/trainV8/kfold_v8_fold*_probs.npz"))
OUT_JSON = f"{BASE}/trainV8/threshold_sweep_v8.json"
assert PROBS, "khong thay kfold_v8_fold*_probs.npz"

folds = []
for p in PROBS:
    d = np.load(p, allow_pickle=True)
    folds.append(dict(k=int(p.split("fold")[-1].split("_")[0]), cls=d["cls"], wz=d["wz"],
                      y=d["y"], src=d["source"], T_old=float(d["T"])))


def metrics(wz, soft, yt, T):
    yhat = np.where(wz >= T, 2, soft)
    yt2 = (yt == 2)
    yh2 = (yhat == 2)
    tp = float((yh2 & yt2).sum())
    prec = tp / max(float(yh2.sum()), 1e-9)
    rec = tp / max(float(yt2.sum()), 1e-9)
    return dict(acc=float((yhat == yt).mean()),
                macro_f1=float(f1_score(yt, yhat, average="macro")),
                wz_prec=prec, wz_rec=rec)


def agg(vals):
    v = [x for x in vals if x is not None]
    if len(v) < 2:
        return None
    return dict(mean=float(np.mean(v)), sd=float(np.std(v, ddof=1)),
                min=float(np.min(v)), max=float(np.max(v)))


# ---- 1) Bang sweep aggregate theo T (window level, quy tac head) -----------
grid = np.arange(0.10, 0.91, 0.05)
rows = []
for T in grid:
    per = [metrics(f["wz"], f["cls"].argmax(1), f["y"], T) for f in folds]
    rows.append(dict(T=float(T),
                     acc=agg([m["acc"] for m in per]),
                     macro_f1=agg([m["macro_f1"] for m in per]),
                     wz_prec=agg([m["wz_prec"] for m in per]),
                     wz_rec=agg([m["wz_rec"] for m in per])))

print(f"{'T':>4s} | {'acc':>17s} | {'macro_f1':>17s} | {'wz_prec':>17s} | {'wz_rec':>17s}")
for r in rows:
    def s(a):
        return f"{a['mean']:.4f}±{a['sd']:.4f}" if a else "-"
    print(f"{r['T']:.2f} | {s(r['acc']):>17s} | {s(r['macro_f1']):>17s} | {s(r['wz_prec']):>17s} | {s(r['wz_rec']):>17s}")

# ---- 2) Cac "diem chot": T cu, T lon nhat dat rec>=0.85, F-beta tren test --
print("\n=== Per-fold: T_old (val-chon) vs diem indicative tren test ===")
points = []
for f in folds:
    soft = f["cls"].argmax(1)
    m_old = metrics(f["wz"], soft, f["y"], f["T_old"])
    best_fb, best = -1, None
    for T in np.arange(0.05, 0.91, 0.01):
        m = metrics(f["wz"], soft, f["y"], T)
        fb = 2.5 * m["wz_prec"] * m["wz_rec"] / max(1.5 * m["wz_prec"] + m["wz_rec"], 1e-9)
        if fb > best_fb:
            best_fb, best = fb, (T, m)
    points.append(dict(fold=f["k"], n_test=int(len(f["y"])), T_old=f["T_old"],
                       at_T_old=m_old, indicative_T=float(best[0]), at_indicative=best[1]))
    print(f"fold {f['k']}: T_old={f['T_old']:.2f} -> P={m_old['wz_prec']:.3f} R={m_old['wz_rec']:.3f} "
          f"acc={m_old['acc']:.3f} | indicative T={best[0]:.2f} -> P={best[1]['wz_prec']:.3f} "
          f"R={best[1]['wz_rec']:.3f} acc={best[1]['acc']:.3f} macro_f1={best[1]['macro_f1']:.3f}")

summary = dict(
    note="Sweep tren TEST chi la indicative; nguong chinh thuc chon tren val (kfold v8.1).",
    grid=rows, per_fold=points,
    at_T_old=dict(acc=agg([p["at_T_old"]["acc"] for p in points]),
                  macro_f1=agg([p["at_T_old"]["macro_f1"] for p in points]),
                  wz_prec=agg([p["at_T_old"]["wz_prec"] for p in points]),
                  wz_rec=agg([p["at_T_old"]["wz_rec"] for p in points])),
    at_indicative=dict(acc=agg([p["at_indicative"]["acc"] for p in points]),
                       macro_f1=agg([p["at_indicative"]["macro_f1"] for p in points]),
                       wz_prec=agg([p["at_indicative"]["wz_prec"] for p in points]),
                       wz_rec=agg([p["at_indicative"]["wz_rec"] for p in points])),
    indicative_T=agg([p["indicative_T"] for p in points]))
json.dump(summary, open(OUT_JSON, "w"), indent=1)
print(f"\nluu: {OUT_JSON}")

# ---- 3) Bao nhiêu % FP wheeze den tu dau (phan tich nguon FP) -------------
print("\n=== Nguon false-positive WHEEZE (tai T=0.50, tong 5 fold) ===")
for s_name in ("icbhi", "sprsound", "coughvid"):
    fp = tp_tot = 0
    for f in folds:
        m = (f["src"] == s_name)
        if not m.any():
            continue
        soft = f["cls"].argmax(1)
        yhat = np.where(f["wz"] >= 0.5, 2, soft)
        fp += int(((yhat == 2) & (f["y"] != 2) & m).sum())
        tp_tot += int(((yhat == 2) & (f["y"] == 2) & m).sum())
    tot = fp + tp_tot
    if tot:
        print(f"  {s_name:9s}: {tot:5d} canh bao WHEEZE, trong do {fp:5d} FP ({100 * fp / tot:.1f}%)")
