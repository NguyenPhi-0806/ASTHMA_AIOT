#!/usr/bin/env python3
"""Chia fold theo BUOI THU (leave-one-session-out) de do kha nang khai quat.

Vi sao can: `folds_v82.json` chia theo tung file. Nhu vay trong moi fold, model
van thay cac clip cung buoi voi tap test -> khong phan biet duoc "hoc bo nhieu
phong" voi "hoc nhan ra phong nay". Muon tra loi phai giu lai NGUYEN mot buoi.

Quy tac:
  * buoi = ngay thu (mac dinh), hoac tach tiep khi cach nhau > --gap-minutes
  * chi buoi co >= --min-normal clip normal moi duoc lam fold test (vi false
    positive do tren normal); clip in-room cua buoi khac duoc rai deu vao cac fold
  * du lieu base chia bang GroupKFold cung so fold

Chay:
  ~/.venv-ai/bin/python tools/make_session_folds.py \\
      --indomain trainV8/features_v83_indomain.npz \\
      --out trainV8/folds_session.json \\
      --sessions-out trainV8/sessions.json
"""
import argparse
import collections
import glob
import json
import os
import time

import numpy as np
from sklearn.model_selection import GroupKFold


def session_key(mtime, gap_s):
    t = time.localtime(mtime)
    if gap_s <= 0:
        return time.strftime("%Y-%m-%d", t)
    return time.strftime("%Y-%m-%d %H:%M", t)


def build_sessions(dataset, gap_minutes):
    rows = []
    for sub in ("normal", "cough"):
        for p in sorted(glob.glob(os.path.join(dataset, sub, "*.wav"))):
            stem = os.path.splitext(os.path.basename(p))[0]
            rows.append((os.path.getmtime(p), stem, sub))
    rows.sort()

    gap_s = gap_minutes * 60
    sess_of = {}
    if gap_s <= 0:
        for m, stem, sub in rows:
            sess_of[stem] = session_key(m, 0)
    else:
        cur, last = None, None
        for m, stem, sub in rows:
            if last is None or (m - last) > gap_s:
                cur = time.strftime("%Y-%m-%d %H:%M", time.localtime(m))
            sess_of[stem] = cur
            last = m

    order = {}
    for m, stem, sub in rows:
        order.setdefault(sess_of[stem], m)
    return sess_of, order


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="ASTHMA_AIOT/tools/wav_receiver/dataset")
    ap.add_argument("--base", default="trainV8/features_v82.npz")
    ap.add_argument("--indomain", default="trainV8/features_v83_indomain.npz")
    ap.add_argument("--out", default="trainV8/folds_session.json")
    ap.add_argument("--sessions-out", default="trainV8/sessions.json")
    ap.add_argument("--gap-minutes", type=float, default=0,
                    help="0 = gom theo ngay; >0 = tach khi im lang qua lau")
    ap.add_argument("--min-normal", type=int, default=1,
                    help="buoi phai co it nhat bao nhieu clip normal moi lam fold test")
    a = ap.parse_args()

    sess_of, first_seen = build_sessions(a.dataset, a.gap_minutes)
    d = np.load(a.indomain, allow_pickle=True)
    g_ind = np.array([str(x) for x in d["groups"]])
    src = np.array([str(x) for x in d["source"]])

    ind_groups = sorted({g for g in g_ind if g.startswith("IND_")})
    missing = [g for g in ind_groups if g[4:] not in sess_of]
    if missing:
        raise SystemExit("%d clip in-domain khong tim thay .wav goc, vd %s"
                         % (len(missing), missing[:3]))

    # buoi nao duoc lam fold test
    per_sess = collections.defaultdict(lambda: collections.Counter())
    for g in ind_groups:
        s = sess_of[g[4:]]
        per_sess[s]["all"] += 1
        lab = np.unique(d["y"][g_ind == g])[0]
        per_sess[s]["normal" if lab == 0 else ("cough" if lab == 1 else "other")] += 1

    test_sessions = sorted([s for s in per_sess if per_sess[s]["normal"] >= a.min_normal],
                           key=lambda s: first_seen[s])
    if len(test_sessions) < 2:
        print("[!] chi co %d buoi co normal -> chua chia cheo buoi duoc."
              % len(test_sessions))
        print("    Van ghi file de do duong ong, nhung ket qua khong co nghia.")
    n_folds = max(2, len(test_sessions))

    fold_of = {}
    for g in ind_groups:
        s = sess_of[g[4:]]
        fold_of[g] = test_sessions.index(s) if s in test_sessions else None

    # clip in-room cua buoi khong duoc chon -> rai deu theo so cua so
    rest = [g for g in ind_groups if fold_of[g] is None]
    if rest:
        load = [0] * n_folds
        rest.sort(key=lambda g: (-int((g_ind == g).sum()), g))
        for g in rest:
            k = int(np.argmin(load))
            fold_of[g] = k
            load[k] += int((g_ind == g).sum())

    # base: GroupKFold cung so fold
    b = np.load(a.base, allow_pickle=True)
    yb = b["y"].astype(int)
    gb = np.array([str(x) for x in b["groups"]])
    base_fold = {}
    if n_folds == 5 and os.path.exists("trainV8/folds_v82.json"):
        base_fold = json.load(open("trainV8/folds_v82.json"))
    else:
        fid = np.full(len(gb), -1, int)
        for k, (_, te) in enumerate(GroupKFold(n_splits=n_folds).split(b["X"], yb, gb)):
            fid[te] = k
        for grp in np.unique(gb):
            base_fold[str(grp)] = int(fid[gb == grp][0])

    all_groups = set(g_ind.tolist()) | set(gb.tolist())
    for grp in all_groups:
        if grp not in fold_of:
            fold_of[grp] = base_fold[grp]

    assert len(set(fold_of.values())) == n_folds, "so fold khong khop"

    print("buoi thu: %d | fold test: %d" % (len(per_sess), n_folds))
    print("  %-8s %-16s %6s %7s %6s" % ("fold", "buoi", "clip", "normal", "cough"))
    for i, s in enumerate(test_sessions):
        print("  %-8d %-16s %6d %7d %6d" % (i, s, per_sess[s]["all"],
                                            per_sess[s]["normal"], per_sess[s]["cough"]))
    for s in sorted(per_sess):
        if s not in test_sessions:
            print("  (rai vao train) %s: %d clip" % (s, per_sess[s]["all"]))

    fi = np.array([fold_of[g] for g in g_ind])
    print("\n  fold | test_n | ind_norm | ind_cough | icbhi_n")
    for k in range(n_folds):
        m = fi == k
        print("  %d    | %6d | %8d | %9d | %7d" % (
            k, m.sum(),
            int((m & (src == "indomain") & (d["y"] == 0)).sum()),
            int((m & (src == "indomain") & (d["y"] == 1)).sum()),
            int((m & (src == "icbhi")).sum())))

    json.dump(fold_of, open(a.out, "w"), indent=0, sort_keys=True)
    json.dump({str(i): dict(session=s, **per_sess[s]) for i, s in enumerate(test_sessions)},
              open(a.sessions_out, "w"), indent=1, default=int)
    print("\nluu:", a.out, "|", len(fold_of), "group")
    print("luu:", a.sessions_out)


if __name__ == "__main__":
    main()
