#!/usr/bin/env python3
"""So sanh mo hinh v9 voi cac baseline don gian (cung split, cung tap test ICBHI).

Baseline:
  B0 tien nghiem hoc tu train (du doan xac suat hang so)
  B1 nguong tren p_wheeze (softmax head) -> chi de tham chieu, KHONG phai baseline doc lap
  B2 logistic regression tren 3 xac suat softmax (dau log)
  B3 logistic regression tren 8 dac trung thong ke cua anh mel (dB)
Ket qua ghi ra AUDIT_DELIVERABLES/evidence/baselines.json
"""
import json
import warnings

import numpy as np
import sklearn.metrics as sk
from scipy.stats import kurtosis
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")
ROOT = "/home/nht/Downloads/AI_Train"
fw = json.load(open(ROOT + "/bin/firmware_equiv_metrics.json"))
out = {}

d = np.load(ROOT + "/trainV9/features.npz", allow_pickle=True)
X, y, sp, src = d["X"].astype(np.float32), d["y"], d["split"], d["source"]
ic = src == "icbhi"
tr, va, te = ic & (sp == "train"), ic & (sp == "val"), ic & (sp == "test")
ytr1, yte1 = (y[tr] == 2).astype(int), (y[te] == 2).astype(int)

# B0
prior = float(ytr1.mean())
out["B0_prior"] = {"val_auc": 0.5, "test_auc": 0.5, "note": f"hang so {prior:.4f} = ti le wheeze trong train"}

# B1: softmax p_wheeze (cung mo hinh)
dp = np.load(ROOT + "/AUDIT_DELIVERABLES/evidence/probs.npz", allow_pickle=True)
pw, psp, psrc = dp["pw"], dp["split"], dp["source"]
mm = (psp == "test") & (psrc == "icbhi")
out["B1_model_softmax_pw"] = {"test_auc": round(float(sk.roc_auc_score(yte1, pw[mm])), 4),
                              "note": "khong phai baseline doc lap, chi la dau ra mo hinh"}

# B2: LR tren log softmax
P3 = dp["P3"].astype(np.float64)
lr2 = LogisticRegression(max_iter=3000).fit(np.log(P3[tr] + 1e-6), ytr1)
for nm, mk in (("val_auc", va), ("test_auc", te)):
    pr = lr2.predict_proba(np.log(P3[mk] + 1e-6))[:, 1]
    out.setdefault("B2_lr_log_softmax", {})[nm] = round(float(sk.roc_auc_score((y[mk] == 2).astype(int), pr)), 4)

# B3: LR tren 8 dac trung thong ke
f = np.arange(64)[None, :, None].astype(np.float32)


def feats(A):
    db = A * 80 - 80
    ec = np.clip(db + 80, 0, None)
    cen = (ec * f).sum(2) / np.maximum(ec.sum(2), 1e-6)
    kur = np.nan_to_num(kurtosis(db, axis=2), nan=0.0, posinf=0.0, neginf=0.0).mean(1)
    return np.column_stack([
        db.mean(axis=(1, 2)), db.std(axis=(1, 2)), np.abs(np.diff(db, axis=1)).mean(axis=(1, 2)),
        cen.mean(1), cen.std(1), kur,
        (db > db.max(axis=(1, 2), keepdims=True) - 6).mean(axis=(1, 2)),
        db[:, :20, :].mean(axis=(1, 2)) - db[:, 40:, :].mean(axis=(1, 2)),
    ])


Ftr, Fva, Fte = feats(X[tr]), feats(X[va]), feats(X[te])
mu, sd = Ftr.mean(0), Ftr.std(0) + 1e-9
lr3 = LogisticRegression(max_iter=3000).fit((Ftr - mu) / sd, ytr1)
res3 = {}
for nm, F, mk in (("val_auc", Fva, va), ("test_auc", Fte, te)):
    pr = lr3.predict_proba((F - mu) / sd)[:, 1]
    res3[nm] = round(float(sk.roc_auc_score((y[mk] == 2).astype(int), pr)), 4)
pr_te = lr3.predict_proba((Fte - mu) / sd)[:, 1]
tp = int(((pr_te >= 0.5) & (y[te] == 2)).sum()); fp = int(((pr_te >= 0.5) & (y[te] == 0)).sum())
res3.update({"test_recall_at_0.5": round(tp / 1146, 4), "test_fpr_at_0.5": round(fp / 1482, 4)})
out["B3_lr_mel_stats"] = res3

out["v9_firmware"] = {"val_auc": 0.8784, "test_auc": 0.7849,
                      **{k: fw["sets"]["test_icbhi"]["firmware_mix"][k]
                         for k in ("wheeze_recall_confirmed", "normal_kept_normal", "normal_flagged_wheeze")}}
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/baselines.json", "w"), indent=1)
print(json.dumps(out, indent=1))
