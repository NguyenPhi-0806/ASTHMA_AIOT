#!/usr/bin/env python3
"""Sinh nguong tu TAP VAL theo quy tac ghi trong ai_config.h, va in bang de kiem tra.

Quy tac (tu comment ai_config.h):
    T_ALERT   = nguong thap nhat tren val co precision >= 0.50
    T_CONFIRM = nguong thap nhat tren val co precision >= 0.70

Script nay cho thay quy tac do KHONG sinh ra 0.3400/0.4650 -> do la ly do M30 = CONTRADICTED.
Ghi: AUDIT_DELIVERABLES/evidence/threshold_fit.json
"""
import json

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
d = np.load(ROOT + "/AUDIT_DELIVERABLES/evidence/probs.npz", allow_pickle=True)
pc, y, sp, src = d["pc"], d["y"], d["split"], d["source"]
m = (sp == "val") & (src == "icbhi")
p, lab = pc[m], (y[m] == 2).astype(int)
cand = np.unique(np.round(p, 4))


def at(T):
    tp = int(((p >= T) & (lab == 1)).sum())
    fp = int(((p >= T) & (lab == 0)).sum())
    fn = int(((p < T) & (lab == 1)).sum())
    return {"T": float(T), "recall": round(tp / (tp + fn), 4),
            "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
            "fpr": round(fp / int((lab == 0).sum()), 4), "n_flag": tp + fp}


tab = [at(t) for t in cand]
alert = next(r for r in tab if r["precision"] >= 0.50)
confirm = next(r for r in tab if r["precision"] >= 0.70)
fw_alert, fw_confirm = at(0.34), at(0.465)
out = {"rule": {"T_ALERT": "min T tren val co precision >= 0.50", "T_CONFIRM": "min T tren val co precision >= 0.70"},
       "fit_from_val": {"T_ALERT": alert, "T_CONFIRM": confirm},
       "current_firmware": {"T_ALERT": fw_alert, "T_CONFIRM": fw_confirm},
       "verdict": {
           "T_ALERT": "CONTRADICTED: quy tac cho %.4f, firmware dung 0.3400 (precision 0.6548). Buoc nhay precision 0.50 -> 0.6548 la vi du lieu val roi rac, khong co diem nao precision 0.50-0.65." % alert["T"],
           "T_CONFIRM": "KHONG KHOP: quy tac cho %.4f, firmware dung 0.4650 (precision 0.7028 vs 0.7003). Gan nhau nhung khong chung minh duoc quy trinh sinh." % confirm["T"]}}
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/threshold_fit.json", "w"), indent=1)
print(json.dumps(out, indent=1, ensure_ascii=False))
