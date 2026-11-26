#!/usr/bin/env python3
"""Phan tich loi FP wheeze cua kfold v8.1 (cua so, T=0.50 head-rule nhu summary).

Cau hoi: 65% FP den tu ICBHI/SPRSound — chung giong TP o dau, khac o dau?
Dac trung lay tu mel window (64x129, [0,1]):
  e_lo  = nang luong mel bin 0..15  (thap  ~100-550 Hz)
  e_mid = nang luong mel bin 16..39 (~550-1250 Hz — vung wheeze dien hinh)
  e_hi  = nang luong mel bin 40..63 (~1250-2000 Hz — nhieu/ren)
  sp    = do lap bang sftproxy = std(db) giua cac bin (y = nang luong tap trung)
Sinh vien so sanh FP vs TP vs TN(xau) — tim quy tac loc kh thi nho.

Chay: ~/.venv-ai/bin/python tools/error_analysis_v81.py
Ra:   trainV8/error_analysis_v81.json + in bang.
"""
import glob
import json
import os

import numpy as np
from sklearn.model_selection import GroupKFold

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = np.load(f"{BASE}/trainV8/features_v8.npz", allow_pickle=True)
X, y, groups, src = d["X"], d["y"].astype(np.int64), d["groups"], d["source"]
T = 0.50

# features theo dung thu tu test cua tung fold (GroupKFold khac dinh)
mel_e = X.astype(np.float32)
e_lo = mel_e[:, :16].mean(axis=(1, 2))
e_mid = mel_e[:, 16:40].mean(axis=(1, 2))
e_hi = mel_e[:, 40:].mean(axis=(1, 2))
sp = mel_e.std(axis=1).mean(axis=1)

rows = []
for k, (_, te) in enumerate(GroupKFold(n_splits=5).split(np.zeros(len(y)), y, groups)):
    p = np.load(sorted(glob.glob(f"{BASE}/trainV8/kfold_v81_fold*_probs.npz"))[k], allow_pickle=True)
    assert (p["y"] == y[te]).all(), "fold split khac — kiem tra lai"
    wz = p["wz"]
    soft = p["cls"].argmax(1)
    yhat = np.where(wz >= T, 2, soft)
    for j, i in enumerate(te):
        rows.append(dict(idx=int(i), fold=k, y=int(y[i]), yhat=int(yhat[j]),
                         wz=float(wz[j]), src=str(src[i]),
                         e_lo=float(e_lo[i]), e_mid=float(e_mid[i]),
                         e_hi=float(e_hi[i]), sp=float(sp[i])))

def grp(r):
    if r["yhat"] == 2 and r["y"] == 2:
        return "TP"
    if r["yhat"] == 2 and r["y"] != 2:
        return "FP"
    if r["yhat"] == 0 and r["y"] == 0:
        return "TN_normal"
    return "khac"

for r in rows:
    r["grp"] = grp(r)

out = {}
print(f"{'nhom':>10} {'n':>6} {'e_lo':>7} {'e_mid':>7} {'e_hi':>7} {'sp':>7} | {'%ICBHI':>7} {'%SPR':>6}")
for g in ("TP", "FP", "TN_normal"):
    rs = [r for r in rows if r["grp"] == g]
    if not rs:
        continue
    def m(k):
        return float(np.mean([r[k] for r in rs]))
    n_icb = sum(r["src"] == "icbhi" for r in rs) / len(rs)
    n_spr = sum(r["src"] == "sprsound" for r in rs) / len(rs)
    print(f"{g:>10} {len(rs):>6} {m('e_lo'):>7.4f} {m('e_mid'):>7.4f} {m('e_hi'):>7.4f} "
          f"{m('sp'):>7.4f} | {n_icb:>7.1%} {n_spr:>6.1%}")
    out[g] = dict(n=len(rs), e_lo=m("e_lo"), e_mid=m("e_mid"), e_hi=m("e_hi"), sp=m("sp"),
                  pct_icbhi=n_icb, pct_sprsound=n_spr)

# Quy tac loc tiem nang: dang xet nguong tren dac trung don le
print("\n=== Quy tac loc kiem dinh (muc tieu: bot FP, giu duoi 2% TP) ===")
FP = [r for r in rows if r["grp"] == "FP"]
TP = [r for r in rows if r["grp"] == "TP"]
for name, key, thr_dir in (("e_hi cao (nhieu ren)", "e_hi", ">"),
                           ("e_lo cao (ram thap)", "e_lo", ">"),
                           ("sp thap (phang)", "sp", "<"),
                           ("sp cao (tap trung)", "sp", ">")):
    best = None
    for q in np.quantile([r[key] for r in rows], np.arange(0.3, 0.95, 0.05)):
        thr = float(q)
        if thr_dir == ">":
            fp_cut = sum(r[key] > thr for r in FP) / len(FP)
            tp_cut = sum(r[key] > thr for r in TP) / len(TP)
        else:
            fp_cut = sum(r[key] < thr for r in FP) / len(FP)
            tp_cut = sum(r[key] < thr for r in TP) / len(TP)
        # uu tien: bot FP nhieu, mat TP it
        score = fp_cut - 3 * tp_cut
        if best is None or score > best[0]:
            best = (score, thr, fp_cut, tp_cut)
    _, thr, fp_cut, tp_cut = best
    print(f"  {name:24s}: nguong {thr_dir} {thr:.4f} -> bot {fp_cut:.1%} FP, mat {tp_cut:.1%} TP")

# Phan bo FP theo source chi tiet
print("\n=== FP theo source ===")
cnt = {}
for r in FP:
    cnt[r["src"]] = cnt.get(r["src"], 0) + 1
tot = {s: sum(1 for r in rows if r["src"] == s) for s in cnt}
for s in sorted(cnt, key=lambda s: -cnt[s]):
    print(f"  {s:9s}: {cnt[s]:5d} FP / {tot[s]:5d} cua so ({cnt[s]/tot[s]:.1%} cua so source nay la FP)")

out["fp_by_source"] = {s: dict(fp=cnt[s], total=tot[s], rate=cnt[s] / tot[s]) for s in cnt}
out["note"] = "T=0.50 head-rule window-level, probs kfold v8.1, dac trung tu mel [0,1]"
json.dump(out, open(f"{BASE}/trainV8/error_analysis_v81.json", "w"), indent=1)
print("\nluu:", f"{BASE}/trainV8/error_analysis_v81.json")
