#!/usr/bin/env python3
"""Chia fold theo BUOI THU (leave-one-session-out) de do kha nang khai quat.

Vi sao can: `folds_v82.json` chia theo tung file. Nhu vay trong moi fold, model
van thay cac clip cung buoi voi tap test -> khong phan biet duoc "hoc bo nhieu
phong" voi "hoc nhan ra phong nay". Muon tra loi phai giu lai NGUYEN mot buoi.

Quy tac:
  * buoi duoc xac dinh tu CLIP NORMAL (do la lop ta do false positive), tach
    khi hai clip cach nhau > --gap-minutes
  * clip cough gan vao buoi co normal gan nhat ve thoi gian (cung phong, cung
    luc -> cung phai bi giu lai), khong co normal nao gan thi rai deu vao train
  * du lieu base chia bang GroupKFold cung so fold

Chay:
  ~/.venv-ai/bin/python tools/make_session_folds.py \\
      --indomain trainV8/features_v84_indomain.npz \\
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


def collect(dataset):
    normals, others = [], []
    for sub in ("normal", "cough"):
        for p in sorted(glob.glob(os.path.join(dataset, sub, "*.wav"))):
            stem = os.path.splitext(os.path.basename(p))[0]
            (normals if sub == "normal" else others).append((os.path.getmtime(p), stem))
    normals.sort()
    others.sort()
    return normals, others


def build_sessions(dataset, gap_minutes):
    """Tra (sess_of: stem->key, first_seen: key->mtime)."""
    normals, others = collect(dataset)
    if not normals:
        raise SystemExit("khong co clip normal nao trong " + dataset)

    gap_s = max(1, gap_minutes) * 60
    clusters, cur = [], []
    for item in normals:
        if cur and item[0] - cur[-1][0] > gap_s:
            clusters.append(cur)
            cur = []
        cur.append(item)
    if cur:
        clusters.append(cur)

    keys = [time.strftime("%Y-%m-%d %H:%M", time.localtime(c[0][0])) for c in clusters]
    centers = [float(np.mean([m for m, _ in c])) for c in clusters]

    sess_of, first_seen = {}, {}
    for k, c in zip(keys, clusters):
        first_seen[k] = c[0][0]
        for m, stem in c:
            sess_of[stem] = k
    for m, stem in others:
        j = int(np.argmin([abs(m - cc) for cc in centers]))
        sess_of[stem] = keys[j]
    return sess_of, first_seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="ASTHMA_AIOT/tools/wav_receiver/dataset")
    ap.add_argument("--base", default="trainV8/features_v82.npz")
    ap.add_argument("--indomain", default="trainV8/features_v84_indomain.npz")
    ap.add_argument("--out", default="trainV8/folds_session.json")
    ap.add_argument("--sessions-out", default="trainV8/sessions.json")
    ap.add_argument("--gap-minutes", type=float, default=60,
                    help="tach buoi khi hai clip normal cach nhau qua lau (mac dinh 60)")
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

    per_sess = collections.defaultdict(lambda: collections.Counter())
    for g in ind_groups:
        s = sess_of[g[4:]]
        per_sess[s]["all"] += 1
        lab = int(np.unique(d["y"][g_ind == g])[0])
        per_sess[s]["normal" if lab == 0 else ("cough" if lab == 1 else "other")] += 1

    test_sessions = sorted([s for s in per_sess if per_sess[s]["normal"] >= a.min_normal],
                           key=lambda s: first_seen[s])
    n_folds = max(2, len(test_sessions))
    if len(test_sessions) < 2:
        print("[!] chi co %d buoi co clip normal -> chua chia cheo buoi duoc." % len(test_sessions))
        print("    Van ghi file de do duong ong, nhung ket qua khong co nghia.")

    fold_of = {}
    for g in ind_groups:
        s = sess_of[g[4:]]
        fold_of[g] = test_sessions.index(s) if s in test_sessions else None

    rest = [g for g in ind_groups if fold_of[g] is None]
    if rest:
        load = [0] * n_folds
        rest.sort(key=lambda g: (-int((g_ind == g).sum()), g))
        for g in rest:
            k = int(np.argmin(load))
            fold_of[g] = k
            load[k] += int((g_ind == g).sum())

    b = np.load(a.base, allow_pickle=True)
    yb = b["y"].astype(int)
    gb = np.array([str(x) for x in b["groups"]])
    if len(test_sessions) == 5 and os.path.exists("trainV8/folds_v82.json"):
        base_fold = json.load(open("trainV8/folds_v82.json"))
    else:
        fid = np.full(len(gb), -1, int)
        for k, (_, te) in enumerate(GroupKFold(n_splits=n_folds).split(b["X"], yb, gb)):
            fid[te] = k
        base_fold = {str(grp): int(fid[gb == grp][0]) for grp in np.unique(gb)}

    for grp in set(g_ind.tolist()) | set(gb.tolist()):
        if grp not in fold_of:            # setdefault van tinh gia tri -> KeyError
            fold_of[grp] = base_fold[grp]
    assert len(set(fold_of.values())) == n_folds, "so fold khong khop"

    print("buoi thu: %d | fold test: %d" % (len(per_sess), n_folds))
    print("  %-5s %-17s %6s %7s %6s" % ("fold", "buoi", "clip", "normal", "cough"))
    for i, s in enumerate(test_sessions):
        print("  %-5d %-17s %6d %7d %6d" % (i, s, per_sess[s]["all"],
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
