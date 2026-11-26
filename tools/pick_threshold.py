#!/usr/bin/env python3
"""Chon nguong wheeze theo ngan sach false-positive, thay cho F-beta tu dong.

Ly do: `sweep_val` trong luc train chon T de toi da F1 tren tap val (gần như
toàn ICBHI sạch). Nhu vay khong noi duoc "neu cho phep 5% bao dong nham o phong
khach thi bat duoc bao nhieu wheeze". Script nay tra loi dung cau do.

Muc tieu: tim nguong T NHO NHAT (recall cao nhat) sao cho ti le false positive
tren normal thu tai phong <= --target-fpr.

Chay:
  ~/.venv-ai/bin/python tools/pick_threshold.py \
      --probs trainV8/kfold_v83_ind/kfold_v83_ind \
      --target-fpr 0.05

  # xem ca 2 arm canh nhau
  ~/.venv-ai/bin/python tools/pick_threshold.py --probs trainV8/kfold_v83_ind/kfold_v83_ind
  ~/.venv-ai/bin/python tools/pick_threshold.py --probs trainV8/kfold_v83_base/kfold_v83_base
"""
import argparse
import glob
import json
import math
import os

import numpy as np


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def load(prefix):
    files = sorted(glob.glob(prefix + "*_fold*_probs.npz"))
    if not files:
        raise SystemExit("khong thay %s*_fold*_probs.npz" % prefix)
    rows = []
    for f in files:
        k = int(os.path.basename(f).split("_fold")[1].split("_")[0])
        d = np.load(f, allow_pickle=True)
        rows.append(dict(fold=np.full(len(d["y"]), k, int),
                         y=d["y"].astype(int),
                         src=d["source"].astype(str),
                         wz=d["wz"].astype(float)))
    return {key: np.concatenate([r[key] for r in rows]) for key in rows[0]}


def stats_at(wz, y, src, T, fpr_source, recall_source):
    pw = wz >= T
    m = (src == fpr_source) & (y == 0)
    fp = int((pw & m).sum())
    n_fp = int(m.sum())
    r = (src == recall_source) & (y == 2)
    tp = int((pw & r).sum())
    n_r = int(r.sum())
    n_pred = int(pw.sum())
    return dict(T=float(T), fp=fp, n_fp=n_fp, fpr=fp / n_fp if n_fp else float("nan"),
                tp=tp, n_recall=n_r, recall=tp / n_r if n_r else float("nan"),
                precision=(tp / n_pred) if n_pred else float("nan"), n_pred=n_pred)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probs", required=True, help="tien to file, vd .../kfold_v83_ind")
    ap.add_argument("--fpr-source", default="indomain")
    ap.add_argument("--recall-source", default="icbhi")
    ap.add_argument("--target-fpr", type=float, default=0.05)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    th = load(a.probs)
    y, src, wz = th["y"], th["src"], th["wz"]

    have = sorted(set(src.tolist()))
    if a.fpr_source not in have:
        print("[canh bao] khong co source '%s' trong probs (co: %s)" % (a.fpr_source, have))
        print("           -> dung normal base lam dai dien cho FP")
        a.fpr_source = "sprsound" if "sprsound" in have else have[0]

    # bancuoi mong muon
    print("probs:", a.probs, "| n =", len(y))
    print("  FP do tren    : %s (n=%d)" % (a.fpr_source,
                                           int(((src == a.fpr_source) & (y == 0)).sum())))
    print("  recall do tren: %s (n=%d)" % (a.recall_source,
                                           int(((src == a.recall_source) & (y == 2)).sum())))

    # ---- quet tho de thay duong danh doi ----
    rows = [stats_at(wz, y, src, T, a.fpr_source, a.recall_source)
            for T in np.round(np.arange(0.05, 0.96, 0.05), 2)]
    print("\n%-5s %-18s %-18s %-9s %s" % ("T", "FPR", "recall", "prec", "pred"))
    print("-" * 66)
    for r in rows:
        print("%-5.2f %-18s %-18s %-9.3f %4d" % (
            r["T"], "%.3f [%.2f,%.2f]" % wilson(r["fp"], r["n_fp"]),
            "%.3f [%.2f,%.2f]" % wilson(r["tp"], r["n_recall"]),
            r["precision"], r["n_pred"]))

    # ---- chon T nho nhat thoa FPR <= target ----
    grid = np.round(np.arange(0.20, 0.951, 0.01), 2)
    chosen = None
    for T in grid:                      # T tang dan -> FPR giam dan
        s = stats_at(wz, y, src, T, a.fpr_source, a.recall_source)
        if s["fpr"] == s["fpr"] and s["fpr"] <= a.target_fpr:
            chosen = s
            break
    if chosen is None:
        print("\n[!] khong nguong nao dat FPR <= %.2f — can them du lieu am hoac sua model"
              % a.target_fpr)
        chosen = stats_at(wz, y, src, 0.95, a.fpr_source, a.recall_source)

    print("\n=== chon T = %.2f (nho nhat co FPR <= %.0f%%) ===" % (chosen["T"], 100 * a.target_fpr))
    print("  FP   : %d/%d = %.3f  CI95 [%.2f, %.2f]"
          % (chosen["fp"], chosen["n_fp"], chosen["fpr"], *wilson(chosen["fp"], chosen["n_fp"])[1:]))
    print("  recall: %.3f  CI95 [%.2f, %.2f]"
          % (chosen["recall"], *wilson(chosen["tp"], chosen["n_recall"])[1:]))
    print("  precision: %.3f | so lan bao wheeze: %d" % (chosen["precision"], chosen["n_pred"]))

    # ---- do on dinh: ap cung mot T cho tung fold ----
    print("\n  Ap cung T=%.2f cho tung fold (kiem tra do on dinh):" % chosen["T"])
    per = {}
    for k in np.unique(th["fold"]):
        m = th["fold"] == k
        s = stats_at(wz[m], y[m], src[m], chosen["T"], a.fpr_source, a.recall_source)
        per[int(k)] = s
        print("    fold %d: FP %d/%-3d | recall %.3f (%d/%d)"
              % (k, s["fp"], s["n_fp"], s["recall"], s["tp"], s["n_recall"]))
    if per:
        rs = [v["recall"] for v in per.values() if v["recall"] == v["recall"]]
        fs = [v["fpr"] for v in per.values() if v["fpr"] == v["fpr"]]
        if len(rs) > 1:
            print("    recall mean %.3f ± %.3f | FPR mean %.3f ± %.3f"
                  % (np.mean(rs), np.std(rs, ddof=1), np.mean(fs), np.std(fs, ddof=1)))

    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        json.dump(dict(probs=a.probs, target_fpr=a.target_fpr, chosen=chosen,
                       per_fold=per, sweep=rows),
                  open(a.out, "w"), indent=1, default=float)
        print("\nluu:", a.out)


if __name__ == "__main__":
    main()
