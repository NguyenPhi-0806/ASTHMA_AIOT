#!/usr/bin/env python3
"""Dong bang phep chia fold de so sanh paired giua cac lan train.

Van de: `GroupKFold` chia lai moi khi tap group thay doi. Khi them 59 group
in-domain, 79% cua so base doi fold -> khong the so sanh "truoc/sau" vi khac
ca tap test lan tap train.

Giai phap: tinh fold MOT LAN, luu `group -> fold`, roi dung chung cho moi arm
(base / +in-domain). Group moi (IND_*) duoc gan vao fold dang it cua so nhat.

Uu tien doc lai fold tu chinh ket qua v8.2 (`kfold_v82_fold*_probs.npz`) thay vi
tinh lai bang GroupKFold: ban sklearn tren Colab khac ban local, cung mot file
van ra phep chia khac nhau. Doc tu probs thi fold trung khop 100% voi baseline.

Chay:
  ~/.venv-ai/bin/python tools/make_folds.py \
      --base trainV8/features_v82.npz \
      --indomain trainV8/features_v83_indomain.npz \
      --out trainV8/folds_v82.json
"""
import argparse
import collections
import glob
import json
import os

import numpy as np
from sklearn.model_selection import GroupKFold


def folds_from_probs(prefix, n_folds):
    """Doc group -> fold tu ket qua mot lan chay that (mien nhiem phien ban sklearn)."""
    fold_of = {}
    files = sorted(glob.glob(prefix + "*_probs.npz"))
    if not files:
        return None
    for f in files:
        k = int(os.path.basename(f).split("_fold")[1].split("_")[0])
        d = np.load(f, allow_pickle=True)
        for grp in d["groups"]:
            grp = str(grp)
            if grp in fold_of and fold_of[grp] != k:
                raise SystemExit(f"group {grp} xuat hien o ca fold {fold_of[grp]} va {k}")
            fold_of[grp] = k
    return fold_of if len(set(fold_of.values())) == n_folds else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="trainV8/features_v82.npz")
    ap.add_argument("--indomain", default="trainV8/features_v83_indomain.npz")
    ap.add_argument("--out", default="trainV8/folds_v82.json")
    ap.add_argument("--n-folds", type=int, default=5)
    ap.add_argument("--probs-prefix", default="trainV8/kfold_v82_fold",
                    help="doc fold tu day neu co; rong = tinh lai bang GroupKFold")
    a = ap.parse_args()

    d = np.load(a.base, allow_pickle=True)
    y = d["y"].astype(int)
    g = d["groups"].astype(str)

    fold_of = folds_from_probs(a.probs_prefix, a.n_folds) if a.probs_prefix else None
    if fold_of:
        print("fold doc tu probs:", a.probs_prefix, "*_probs.npz (%d group)" % len(fold_of))
        how = "probs"
    else:
        print("fold tinh lai bang GroupKFold (khong thay probs)")
        fid = np.full(len(g), -1, int)
        for k, (_, te) in enumerate(GroupKFold(n_splits=a.n_folds).split(d["X"], y, g)):
            fid[te] = k
        fold_of = {}
        for grp in np.unique(g):
            folds = set(fid[g == grp])
            assert len(folds) == 1, f"group {grp} nam o nhieu fold: {folds}"
            fold_of[str(grp)] = int(folds.pop())
        how = "groupkfold"

    missing = set(g.tolist()) - set(fold_of)
    assert not missing, f"{len(missing)} group base khong co fold, vd {sorted(missing)[:3]}"
    fid = np.array([fold_of[x] for x in g])

    sizes = collections.Counter(g)
    print("base: %d cua so, %d group" % (len(g), len(fold_of)))
    for k in range(a.n_folds):
        n = int((fid == k).sum())
        print("  fold %d: %6d cua so | %4d group" % (k, n, sum(1 for v in fold_of.values() if v == k)))

    # group moi (IND_*) chua co trong base -> gan de can bang so cua so
    di = np.load(a.indomain, allow_pickle=True)
    gi = di["groups"].astype(str)
    new = [x for x in np.unique(gi) if x not in fold_of]
    if new:
        load = [0] * a.n_folds
        for grp, v in fold_of.items():
            load[v] += sizes[grp]
        new.sort(key=lambda x: (-int((gi == x).sum()), x))
        for grp in new:
            k = int(np.argmin(load))
            fold_of[grp] = k
            load[k] += int((gi == grp).sum())
        print("group moi: %d (IND_*) -> gan can bang" % len(new))

    # kiem tra tren file indomain
    fi = np.array([fold_of[x] for x in gi])
    src = di["source"].astype(str)
    yi = di["y"].astype(int)
    print("\nSau khi gan (tren %s):" % a.indomain)
    print("  fold | test_n | ind_norm | ind_cough | ind_wz | icbhi_n | test_wheeze")
    for k in range(a.n_folds):
        m = fi == k
        print("  %d    | %6d | %8d | %9d | %6d | %7d | %11d" % (
            k, m.sum(),
            int((m & (src == "indomain") & (yi == 0)).sum()),
            int((m & (src == "indomain") & (yi == 1)).sum()),
            int((m & (src == "indomain_wz")).sum()),
            int((m & (src == "icbhi")).sum()),
            int((m & (yi == 2)).sum())))
    tot = collections.Counter(src)
    print("\n  tong theo source:", dict(tot))

    json.dump(fold_of, open(a.out, "w"), indent=0, sort_keys=True)
    print("\nluu:", a.out, "| %d group | nguon fold: %s" % (len(fold_of), how))


if __name__ == "__main__":
    main()
