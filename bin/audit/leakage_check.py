#!/usr/bin/env python3
"""Kiem tra ro ri du lieu tren trainV9/features.npz (doc lap, khong dung ket qua cu)."""
import collections, hashlib
import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
d = np.load(ROOT + "/trainV9/features.npz", allow_pickle=True)
X, y, sp, src, pat = d["X"], d["y"], d["split"], d["source"], d["patient"]
ok = True

# 1) trung benh nhan ICBHI giua cac split
ic = src == "icbhi"
S = {s: set(pat[ic & (sp == s)].tolist()) for s in ["train", "val", "test"]}
print("label counts:", {k: len(v) for k, v in S.items()})
for a, b in [("train", "val"), ("train", "test"), ("val", "test")]:
    inter = S[a] & S[b]
    print(f"{a}∩{b} = {len(inter)} {sorted(inter)[:5]}")
    ok &= not inter

# 2) trung cua so giua cac split
def h(i):
    return hashlib.sha1(X[i].tobytes()).hexdigest()
seen = {}
dups = 0
for i in range(len(X)):
    k = h(i)
    if k in seen:
        dups += 1
        if sp[seen[k]] != sp[i]:
            ok = False
            print("CROSS-SPLIT DUP", seen[k], i, sp[seen[k]], sp[i])
        else:
            print("within-split dup", seen[k], i, sp[i])
    else:
        seen[k] = i
print("duplicate windows:", dups)

# 3) board file overlap
btr = set(pat[(sp == "train") & (src == "board")].tolist())
bte = set(pat[(sp == "test") & (src == "board")].tolist())
print(f"board files train={len(btr)} test={len(bte)} overlap={len(btr & bte)}")
ok &= not (btr & bte)

# 4) benh nhan chua ca 2 lop trong val/test
for s in ["val", "test"]:
    m = ic & (sp == s)
    cls = collections.defaultdict(set)
    for p, yy in zip(pat[m], y[m]):
        cls[p].add(int(yy))
    both = [p for p, c in cls.items() if len(c) > 1]
    print(f"{s}: {len(both)}/{len(cls)} labels co ca normal & wheeze")

print("LEAKAGE CHECK:", "PASS" if ok else "FAIL")
