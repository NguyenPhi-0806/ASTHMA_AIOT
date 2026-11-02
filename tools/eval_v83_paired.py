#!/usr/bin/env python3
"""Danh gia paired: base (v8.2) vs +in-domain, tren cung mot phep chia fold.

Doc `kfold_v83_<tag>_fold{k}_probs.npz` cua tung arm, ap nguong T_new rieng cua
tung fold (dung nhu khi trien khai), roi bao:

  1. wheeze recall tren ICBHI sach           (muc tieu #1)
  2. false positive tren normal thu tai phong (muc tieu #2)
  3. wheeze recall tren indomain_wz           (muc tieu #3)
  + cough recall in-domain, macro-F1, acc

Vi fold da dong bang nen day la so sanh PAIRED: cung cua so, cung fold o ca
hai arm. Khoang tin cay la Wilson 95%.

Chay:
  ~/.venv-ai/bin/python tools/eval_v83_paired.py \
      --base trainV8/kfold_v83_base --indomain trainV8/kfold_v83_ind \
      --out trainV8/eval_v83_results
"""
import argparse
import glob
import json
import math
import os

import numpy as np


def wilson(k, n, z=1.96):
    """Wilson score interval cho ti le k/n."""
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def load_arm(prefix):
    """Gop moi fold thanh mang pooled + giu fold id de so sanh paired."""
    rows = []
    files = sorted(glob.glob(f"{prefix}_fold*_probs.npz"))
    if not files:
        raise SystemExit(f"khong thay {prefix}_fold*_probs.npz")
    for f in files:
        k = int(os.path.basename(f).split("_fold")[1].split("_")[0])
        d = np.load(f, allow_pickle=True)
        rows.append(dict(
            fold=np.full(len(d["y"]), k, int),
            y=d["y"].astype(int),
            src=d["source"].astype(str),
            wz=d["wz"].astype(float),
            cls=d["cls"].astype(float),
            T=np.full(len(d["y"]), float(d["T_new"])),
        ))
    out = {key: np.concatenate([r[key] for r in rows]) for key in rows[0]}
    # thu tu pooled phai giong nhau giua 2 arm (fold cung thu tu file)
    return out


def apply(th):
    """Nhan du doan cuoi cung: wheeze head de len softmax, nguong rieng tung fold."""
    soft = th["cls"].argmax(1)
    return np.where(th["wz"] >= th["T"], 2, soft)


def metrics(th):
    pred = apply(th)
    y, src = th["y"], th["src"]
    m = {}
    # 1. wheeze recall tren ICBHI sach
    s = (src == "icbhi") & (y == 2)
    m["icbhi_wz_recall"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    # 2. false positive tren normal thu tai phong (ban sach thu that)
    s = (src == "indomain") & (y == 0)
    m["indomain_fp"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    # 2b. ban tron nhieu phong (chi co khi build --noise-all) — augmentation,
    #     khong phai mau that, bao rieng de khong lam dep ti le FP
    s = (src == "indomain_noisy") & (y == 0)
    if s.any():
        m["indomain_noisy_fp"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    # 3. wheeze recall tren wheeze + nhieu phong
    s = (src == "indomain_wz") & (y == 2)
    m["indomain_wz_recall"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    # phu
    s = (src == "indomain") & (y == 1)
    m["indomain_cough_recall"] = wilson(int((pred[s] == 1).sum()), int(s.sum()))
    s = (y == 0) & ~np.isin(src, ["indomain", "indomain_noisy"])
    m["clean_normal_fp"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    s = y == 2
    m["all_wz_recall"] = wilson(int((pred[s] == 2).sum()), int(s.sum()))
    m["acc"] = wilson(int((pred == y).sum()), len(y))
    ncls = int(max(y.max(), pred.max())) + 1
    m["macro_f1"] = (macro_f1(y, pred, ncls), None, None)
    return m, pred


def macro_f1(y, pred, ncls=4):
    f1s = []
    for c in range(ncls):
        tp = int(((pred == c) & (y == c)).sum())
        fp = int(((pred == c) & (y != c)).sum())
        fn = int(((pred != c) & (y == c)).sum())
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * p * r / (p + r) if p + r else 0.0)
    return float(np.mean(f1s))


def per_fold(th):
    """Metric tren rieng tung fold — dung cho so sanh paired."""
    out = {}
    for k in np.unique(th["fold"]):
        m = th["fold"] == k
        sub = {key: th[key][m] for key in th}
        mm, _ = metrics(sub)
        out[int(k)] = mm
    return out


def fmt(t):
    p, lo, hi = t
    if p != p:
        return "   n/a      "
    if lo is None:
        return f"{p:.3f}       "
    return f"{p:.3f} [{lo:.2f},{hi:.2f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="trainV8/kfold_v83_base")
    ap.add_argument("--indomain", default="trainV8/kfold_v83_ind")
    ap.add_argument("--out", default="trainV8/eval_v83_results")
    a = ap.parse_args()

    B, I = load_arm(a.base), load_arm(a.indomain)
    assert np.array_equal(B["fold"], I["fold"]), "2 arm khong cung fold — kiem tra lai folds json"
    assert np.array_equal(B["y"], I["y"]) and np.array_equal(B["src"], I["src"]), \
        "2 arm khong cung mau test"

    mb, pb = metrics(B)
    mi, pi = metrics(I)
    fb, fi = per_fold(B), per_fold(I)

    keys = ["icbhi_wz_recall", "indomain_fp", "indomain_noisy_fp", "indomain_wz_recall",
            "indomain_cough_recall", "clean_normal_fp", "all_wz_recall", "acc", "macro_f1"]
    label = {
        "icbhi_wz_recall": "wheeze recall @ICBHI (sach)",
        "indomain_fp": "FALSE POSITIVE @normal phong khach",
        "indomain_noisy_fp": "FP @normal phong khach (tron nhieu)",
        "indomain_wz_recall": "wheeze recall @indomain_wz",
        "indomain_cough_recall": "cough recall @phong khach",
        "clean_normal_fp": "FP @normal ngoai (base)",
        "all_wz_recall": "wheeze recall (toan bo)",
        "acc": "accuracy",
        "macro_f1": "macro-F1",
    }

    lines = []
    lines.append("| metric | base v8.2 | +in-domain | delta |")
    lines.append("|---|---|---|---|")
    keys = [k for k in keys if k in mb and k in mi]
    for k in keys:
        d = mi[k][0] - mb[k][0] if (mi[k][0] == mi[k][0] and mb[k][0] == mb[k][0]) else float("nan")
        dstr = "n/a" if d != d else f"{d:+.3f}"
        lines.append(f"| {label[k]} | {fmt(mb[k])} | {fmt(mi[k])} | {dstr} |")

    # paired per-fold
    lines.append("")
    lines.append("Delta theo tung fold (paired, cung cua so):")
    lines.append("")
    hdr = "| metric | " + " | ".join(f"f{k}" for k in sorted(fb)) + " | mean±sd |"
    lines.append(hdr)
    lines.append("|" + "---|" * (len(fb) + 2))
    paired = {}
    for k in keys:
        ds = []
        cells = []
        for f in sorted(fb):
            vb, vi = fb[f][k][0], fi[f][k][0]
            d = (vi - vb) if (vb == vb and vi == vi) else float("nan")
            ds.append(d)
            cells.append("  n/a " if d != d else f"{d:+.3f}")
        arr = np.array([x for x in ds if x == x])
        mean = float(arr.mean()) if len(arr) else float("nan")
        sd = float(arr.std(ddof=1)) if len(arr) > 1 else float("nan")
        paired[k] = dict(per_fold=ds, mean=mean, sd=sd)
        lines.append(f"| {k} | " + " | ".join(cells) + f" | {mean:+.3f}±{sd:.3f} |")

    n_tab = []
    n_tab.append("")
    n_tab.append("n hieu luc (pooled, moi cua so test dung 1 lan):")
    n_tab.append("")
    for tag, th in (("base", B), ("indomain", I)):
        y, src = th["y"], th["src"]
        n_tab.append(
            f"- {tag}: icbhi_wz={(  (src=='icbhi')&(y==2)).sum()}, "
            f"ind_normal={(  (src=='indomain')&(y==0)).sum()}, "
            f"ind_cough={(  (src=='indomain')&(y==1)).sum()}, "
            f"ind_wz={(src=='indomain_wz').sum()}")

    report = "\n".join(lines) + "\n" + "\n".join(n_tab)
    print(report)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    open(a.out + ".md", "w").write(report + "\n")
    json.dump(dict(base={k: list(v) for k, v in mb.items()},
                   indomain={k: list(v) for k, v in mi.items()},
                   paired=paired), open(a.out + ".json", "w"), indent=1, default=float)
    print("\nluu:", a.out + ".md", "|", a.out + ".json")


if __name__ == "__main__":
    main()
