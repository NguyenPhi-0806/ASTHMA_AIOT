#!/usr/bin/env python3
"""Phan chon du lieu cho k-fold v8.3 (numpy thuan, khong can TensorFlow).

Tach rieng de test duoc tren may local (khong co GPU/TF) va de ca base arm lan
indomain arm dung chung mot quy tac chia + mot phep lay mau.

Diem khac v8.2:
  * fold dong bang (`folds_v82.json`) -> 2 arm nhin dung cung mot tap test.
  * `choose_normals`: giu DU du lieu thu tai phong roi moi lap day bang normal
    cua base, thay vi boc ngau nhien 3000 tu pool (khi do 92 cua so in-domain
    bi pha loang con ~1%).
"""
import json
import os

import numpy as np

# Giua ban 3 lop co/chen wheeze tron nhieu hay khong (xem docs trong load_arm)
KEEP_WZ_NOISY = os.environ.get("KHOA_INROOM_WZ", "1") != "0"


def load_arm(path, folds_path):
    d = np.load(path, allow_pickle=True)
    X = d["X"]
    y = d["y"].astype(np.int64)
    groups = np.array([str(g) for g in d["groups"]])
    src = np.array([str(s) for s in d["source"]])
    foldmap = json.load(open(folds_path))
    missing = sorted(set(groups.tolist()) - set(foldmap))
    if missing:
        raise SystemExit(
            "thieu fold cho %d group, vd %s — chay lai tools/make_folds.py voi file nay"
            % (len(missing), missing[:3]))
    fold = np.array([foldmap[g] for g in groups], np.int64)
    # "in-domain" = moi thu sinh ra tu buoi thu tai phong. Phai dua vao `source`
    # chu KHONG phai group: ban wheeze tron nhieu mang group ICBHI_<benh nhan>
    # (de giu chong ro ri k-fold) nen neu chi xet group "IND_*" thi arm base se
    # van hoc 1012 cua so wheeze nhieu — hong mat phep so sanh.
    is_ind = np.array([s.startswith("indomain") for s in src])
    # `drop` = mau bi loai khoi TAP TRAIN cua arm ind. Mac dinh = moi thu in-domain.
    # KHOA_INROOM_WZ=0 chi loai normal/cough phong, giu wheeze tron nhieu o lai
    # (de do xem recall ICBHI sup la do kien truc hay do wheeze tong hop).
    drop = is_ind.copy()
    if not KEEP_WZ_NOISY:
        drop &= (src != "indomain_wz")
    return dict(path=path, X=X, y=y, groups=groups, src=src, fold=fold,
                is_ind=is_ind, drop=drop)


def split_fold(data, k, val_frac=0.125, seed=42):
    """Tra (tr, va, te) da tach theo group. te lay tu fold dong bang."""
    groups, fold = data["groups"], data["fold"]
    te = np.where(fold == k)[0]
    tr_pool = np.where(fold != k)[0]
    rng = np.random.RandomState(seed + k)
    gp = np.unique(groups[tr_pool])
    vg = rng.choice(gp, max(1, int(round(val_frac * len(gp)))), replace=False)
    va = tr_pool[np.isin(groups[tr_pool], vg)]
    tr = tr_pool[~np.isin(groups[tr_pool], vg)]
    assert not (set(groups[tr]) & set(groups[va]))
    assert not (set(groups[tr]) & set(groups[te]))
    assert not (set(groups[va]) & set(groups[te]))
    return tr, va, te, rng


def choose_normals(tr, data, rng, cap=3000, ind_repeat=8.0, ind_share_max=0.25):
    """Chon `cap` cua so normal: giu het in-domain (nhan ban neu can), roi moi
    lap day bang normal cua base.

    Chia 2 loai in-domain:
      * `indomain`       — ban sach thu that, duoc nhan ban `ind_repeat` lan
      * `indomain_noisy` — ban tron nhieu phong (build --noise-all), giu 1 lan,
        khong nhan ban: no la augmentation, khong phai mau that.

    ind_repeat=1  -> chi giu nguyen, khong nhan ban (de doi chieu).
    """
    y, is_ind, src = data["y"], data["drop"], data["src"]
    i0 = tr[(y[tr] == 0) & is_ind[tr]]
    ind_clean = i0[src[i0] == "indomain"]
    ind_noisy = i0[src[i0] != "indomain"]
    base_n = tr[(y[tr] == 0) & ~is_ind[tr]]
    if ind_repeat > 1 and len(ind_clean):
        target = min(int(round(len(ind_clean) * ind_repeat)), int(round(ind_share_max * cap)))
        target = max(target, len(ind_clean))
        pick_clean = (rng.choice(ind_clean, target, replace=True)
                      if target > len(ind_clean) else ind_clean)
    else:
        pick_clean = ind_clean
    pick_ind = np.concatenate([pick_clean, ind_noisy]).astype(np.int64)
    if len(pick_ind) > cap:                       # nhieu qua thi cat bot ngau nhien
        pick_ind = rng.choice(pick_ind, cap, replace=False)
    n_fill = max(0, cap - len(pick_ind))
    if n_fill > len(base_n):
        raise SystemExit("khong du normal base de lap day cap: can %d, co %d"
                         % (n_fill, len(base_n)))
    pick_base = (rng.choice(base_n, n_fill, replace=False)
                 if n_fill else np.empty(0, np.int64))
    keep = np.concatenate([pick_ind, pick_base]).astype(np.int64)
    n_used = max(len(pick_ind) + len(pick_base), 1)
    stats = dict(ind_norm_pool=int(len(ind_clean)), ind_noisy_pool=int(len(ind_noisy)),
                 ind_norm_used=int(len(pick_ind)),
                 base_norm_used=int(len(pick_base)),
                 ind_norm_share=float(100.0 * len(pick_ind) / n_used))
    return keep, stats


def oversample_to(idx, y, rng, cls, target):
    pool = idx[y[idx] == cls]
    if len(pool) >= target or len(pool) == 0:   # lop khong ton tai (vd arm 3 lop: khong co cls 3)
        return idx
    return np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])


def build_train_set(data, k, cap=3000, ind_repeat=8.0, seed=42, include_ind=True):
    """Tra ve (tr, va, te, stats) da cap + oversample, dung protocol v8.2.

    include_ind=False -> arm base: bo TOAN BO cua so in-domain khoi tap train
    (nhung van giu trong `te` de cham diem). Nho vay 2 arm co cung tap test,
    chi khac nhau dung o viec co hoc du lieu thu tai phong hay khong.

    `va` luon chi gom du lieu base o ca 2 arm: nguong T_new phai duoc chon tren
    cung mot tap de so sanh con y nghia.
    """
    tr, va, te, rng = split_fold(data, k, seed=seed)
    is_ind = data["drop"]
    va = va[~is_ind[va]]
    if not include_ind:
        tr = tr[~is_ind[tr]]
    keep, st = choose_normals(tr, data, rng, cap=cap, ind_repeat=ind_repeat)
    y = data["y"]
    tr = np.sort(np.concatenate([tr[y[tr] != 0], keep]))
    tr = oversample_to(tr, y, rng, 2, int(1.3 * cap))
    tr = oversample_to(tr, y, rng, 1, int(0.35 * cap))
    tr = oversample_to(tr, y, rng, 3, int(0.5 * cap))
    tr = np.sort(tr)
    st["include_ind"] = bool(include_ind)
    st.update(dist=np.bincount(y[tr], minlength=4).tolist(),
              n_train=int(len(tr)), n_val=int(len(va)), n_test=int(len(te)))
    # ti le in-domain thuc su nam trong tap train, theo tung lop
    src = data["src"]
    for lab, name in ((0, "normal"), (1, "cough"), (2, "wheeze")):
        m = tr[y[tr] == lab]
        if len(m) == 0:
            continue
        st["ind_%s" % name] = int((src[m] == "indomain").sum())
        st["ind_noisy_%s" % name] = int((src[m] == "indomain_noisy").sum())
        st["ind_wz_%s" % name] = int((src[m] == "indomain_wz").sum())
    return tr, va, te, st
