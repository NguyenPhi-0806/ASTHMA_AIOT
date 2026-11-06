#!/usr/bin/env python3
"""Tuong quan giua dong sigmoid p_wheeze va head softmax class 2 (wheeze)."""
import json
import numpy as np
from scipy.stats import spearmanr, pearsonr

ROOT = "/home/nht/Downloads/AI_Train"
d = np.load(ROOT + "/AUDIT_DELIVERABLES/evidence/probs.npz", allow_pickle=True)
pw, P3, y, sp, src = d["pw"], d["P3"].astype(np.float64), d["y"], d["split"], d["source"]
sm2 = P3[:, 2]
out = {}
for c, m in (("val_icbhi", (sp == "val") & (src == "icbhi")), ("test_icbhi", (sp == "test") & (src == "icbhi")),
             ("test_board", (sp == "test") & (src == "board"))):
    r_p = float(pearsonr(pw[m], sm2[m])[0])
    r_s = float(spearmanr(pw[m], sm2[m])[0])
    dis = float(np.mean((pw[m] >= 0.5) != (sm2[m] >= 0.5)))
    out[c] = {"pearson": round(r_p, 4), "spearman": round(r_s, 4),
              "argmax_disagree_frac_at_0.5": round(dis, 4), "n": int(m.sum())}
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/head_correlation.json", "w"), indent=1)
print(json.dumps(out, indent=1))
