#!/usr/bin/env python3
"""Sinh AUDIT_DELIVERABLES/evidence/fpr_by_recording.json: FPR/recall theo cum phien ghi."""
import json
import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
d = np.load(ROOT + "/AUDIT_DELIVERABLES/evidence/probs.npz", allow_pickle=True)
pc, y, sp, src, pat = d["pc"], d["y"], d["split"], d["source"], d["patient"]
m = (sp == "test") & (src == "icbhi")


def ratio_ci(num, den, seed=20261106, nb=20000):
    from collections import Counter
    n, dd = Counter(num), Counter(den)
    keys = sorted(k for k in dd if dd[k] > 0)
    rng = np.random.default_rng(seed)
    v = []
    for _ in range(nb):
        idx = rng.integers(0, len(keys), len(keys))
        a = sum(n[keys[i]] for i in idx); b = sum(dd[keys[i]] for i in idx)
        v.append(a / b)
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]


cls = {}
for p, yy in zip(pat[m], y[m]):
    cls.setdefault(p, set()).add(int(yy))
res = {"test_icbhi": {
    "n_windows": int(m.sum()), "n_normal": int((m & (y == 0)).sum()), "n_wheeze": int((m & (y == 2)).sum()),
    "n_recordings_normal": len({p for p, c in cls.items() if 0 in c}),
    "n_recordings_wheeze": len({p for p, c in cls.items() if 2 in c}),
    "n_recordings_having_both_classes": sum(1 for c in cls.values() if len(c) > 1)}}
for T, k in ((0.34, "at_0.34"), (0.465, "at_0.465")):
    neg, pos = m & (y == 0), m & (y == 2)
    tp = int((pc[pos] >= T).sum()); fp = int((pc[neg] >= T).sum())
    res["test_icbhi"][k] = {
        "fpr": round(fp / int(neg.sum()), 4), "n_fp": fp,
        "recall": round(tp / int(pos.sum()), 4), "n_tp": tp,
        "fpr_ci95_by_recording": ratio_ci(pat[neg & (pc >= T)].tolist(), pat[neg].tolist()),
        "recall_ci95_by_recording": ratio_ci(pat[pos & (pc >= T)].tolist(), pat[pos].tolist())}
# ---- per-recording FP list (de bao cao) ----
from collections import Counter
neg = m & (y == 0)
tot_fp = int((pc[neg] >= 0.465).sum())
fp_by = Counter(pat[neg & (pc >= 0.465)].tolist())
den_by = Counter(pat[neg].tolist())
top = [{"recording": r, "n_fp": k, "n_normal": den_by[r], "fpr": round(k / den_by[r], 4),
        "share_of_all_fp": round(k / tot_fp, 4)} for r, k in fp_by.most_common(8)]
loo = {}
for r, _ in fp_by.most_common(5):
    keep = [i for i in range(len(pc)) if not (neg[i] and pat[i] == r)]
    sel = [i for i in keep if m[i]]
    k2 = sum(1 for i in sel if y[i] == 0 and pc[i] >= 0.465)
    n2 = sum(1 for i in sel if y[i] == 0)
    loo[r] = {"fpr_without": round(k2 / n2, 4)}
out = {
    "purpose": "FPR/recall theo cum phien ghi; danh sach phien ghi gay FP nhieu nhat",
    "data": "AUDIT_DELIVERABLES/evidence/probs.npz key 'pc' = Platt(sigmoid), dung nhu bin/replay_v9_metrics.py",
    "script": "bin/audit/fpr_by_recording.py",
    "results": res,
    "at_0.465_top_fp_recordings": top,
    "at_0.465_top5_share_of_all_fp": round(sum(t["n_fp"] for t in top[:5]) / tot_fp, 4),
    "at_0.465_leave_one_out": loo,
    "notes": [
        "AUC giong het tren pw va pc (Platt don dieu tang) -> AUC khong phu thuoc hieu chuan.",
        "Recall/Precision/FPR PHU THUOC hieu chuan: tren pw raw tai 0.465: recall 0.5323 / prec 0.7635 / FPR 0.1275; tren pc (Platt): 0.5969 / 0.7371 / 0.1646. Firmware dung pc.",
        "board test: 0 mau wheeze -> AUC va recall wheeze tren board = KHONG XAC DINH (NOT MEASURED).",
        "KTC tinh bang bootstrap theo cum phien ghi (ratio sum(num)/sum(den)), 20000 lan, seed 20261106.",
    ]}
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/fpr_by_recording.json", "w"), indent=1)
json.dump({"data": "pc = Platt(pw)", "results": res}, open(ROOT + "/AUDIT_DELIVERABLES/evidence/fpr_by_recording_raw.json", "w"), indent=1)
print(json.dumps({"top": top, "share5": out["at_0.465_top5_share_of_all_fp"], "loo": loo}, indent=1))
