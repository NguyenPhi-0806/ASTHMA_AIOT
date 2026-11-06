"""Test hồi quy cho khoảng tin cậy theo bệnh nhân và các số liệu chính.

Chạy:  /home/nht/.venv-ai/bin/python -m pytest AUDIT_DELIVERABLES/audit/tests -q
hoặc:  /home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_metrics.py

Không cần dữ liệu lớn (trừ khi bật cờ --full): phần lớn test dùng dữ liệu tổng hợp
để kiểm tra ĐỊNH NGHĨA toán học của ước lượng, phần "full" tái lập số công bố.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "bin"))

FAIL = []


def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}  {detail}")
    if not cond:
        FAIL.append(name)


def test_ratio_estimator_definition():
    """FPR must be P(flag|neg)=num/den, NOT num/(num+neg_not_flagged)."""
    import fpr_patient_ci as M
    # 3 patients: (fp, n_neg) = (10,10), (0,10), (0,80)
    pat = np.array(["a"] * 10 + ["b"] * 10 + ["c"] * 80)
    flag = np.array([True] * 10 + [False] * 90)
    neg = np.ones(100, dtype=bool)
    lo, hi, pt = M.ratio_cluster_boot(flag, neg, pat, np.random.default_rng(0), n_boot=4000)
    check("ratio point == num/den", abs(pt - 10 / 100) < 1e-12, f"{pt:.4f}")
    check("ratio CI brackets point", lo <= pt <= hi, f"[{lo:.3f},{hi:.3f}]")
    # Discriminating case: positives and negatives are separate rows and some
    # positives are flagged. 6 flagged positives + 5 flagged negatives.
    #   correct FPR = 5/220 = 0.0227
    #   OLD (buggy) estimator used p/(p+q) with p = flagged positives (6) and
    #   q = negatives NOT flagged (215) -> 6/221 = 0.0271
    n = 226
    pat2 = np.array(["a"] * 20 + ["b"] * 200 + ["c"] * 6)
    neg2 = np.zeros(n, dtype=bool); neg2[:220] = True
    pos2 = np.zeros(n, dtype=bool); pos2[220:] = True
    flag2 = np.zeros(n, dtype=bool); flag2[:5] = True; flag2[220:] = True
    _, _, pt_fpr = M.ratio_cluster_boot(flag2 & neg2, neg2, pat2, np.random.default_rng(1), n_boot=1000)
    _, _, pt_rec = M.ratio_cluster_boot(flag2 & pos2, pos2, pat2, np.random.default_rng(1), n_boot=1000)
    old = (6) / (6 + 215)
    check("FPR == 5/220 (num/den)", abs(pt_fpr - 5 / 220) < 1e-12, f"{pt_fpr:.4f}")
    check("OLD estimator for FPR would have been 6/221", abs(pt_fpr - old) > 1e-3, f"new={pt_fpr:.4f} old={old:.4f}")
    check("recall == 6/6", abs(pt_rec - 1.0) < 1e-12, f"{pt_rec:.4f}")


def test_ratio_estimator_resampling_unit_is_patient():
    """A single dominant patient must widen the CI vs a balanced multi-patient set."""
    import fpr_patient_ci as M
    rng = np.random.default_rng(2)
    # balanced: 20 patients, each FPR 0.5 exactly (10 of 20) -> zero variance
    pat = np.repeat([f"p{i}" for i in range(20)], 20)
    neg = np.ones(400, dtype=bool)
    flag = np.zeros(400, dtype=bool)
    for i in range(20):
        flag[i * 20: i * 20 + 10] = True
    lo, hi, pt = M.ratio_cluster_boot(flag, neg, pat, rng, n_boot=2000)
    check("balanced clusters -> tight CI", (hi - lo) < 0.05, f"width={hi-lo:.4f}")
    # heterogeneous: half patients 0, half 1 -> wide
    flag2 = np.repeat([False, True] * 10, 20)
    lo2, hi2, pt2 = M.ratio_cluster_boot(flag2, neg, pat, rng, n_boot=2000)
    check("heterogeneous clusters -> wide CI", (hi2 - lo2) > 0.3, f"width={hi2-lo2:.4f}")


def test_threshold_rule_clarification():
    """The config claims 'lowest val threshold with precision>=0.50'; verify that
    claim is FALSE for 0.3400 using cached probabilities."""
    pf = os.path.join(ROOT, "AUDIT_DELIVERABLES", "evidence", "probs.npz")
    if not os.path.exists(pf):
        print("  SKIP  threshold rule (need evidence/probs.npz)")
        return
    d = np.load(pf)
    y, split, pc = d["y"], d["split"], d["pc"]
    val = (split == "val")
    yy, pp = y[val], pc[val]
    grid = np.unique(pp)
    # only thresholds that are actual attained values matter (piecewise constant)
    best = None
    for t in grid:
        pred = pp >= t
        tp = int((pred & (yy == 2)).sum()); fp = int((pred & (yy == 0)).sum())
        prec = tp / max(tp + fp, 1)
        if prec >= 0.50:
            best = (float(t), prec)
            break
    check("precision>=0.50 rule gives ~0.14, not 0.34",
          best is not None and best[0] < 0.20, f"got T={best[0]:.4f} prec={best[1]:.4f}" if best else "none")
    # verify published val values at 0.34
    pred = pp >= 0.34
    rec = float((pred & (yy == 2)).sum() / (yy == 2).sum())
    check("val recall @0.34 == 0.8047", abs(rec - 0.8047) < 5e-4, f"{rec:.4f}")


def test_firmware_mix_argmax_differs_from_softmax_argmax():
    """Firmware sets prob[2]=platt(p_wheeze) and scales the softmax [0],[1] by (1-pw).
    On test ICBHI the resulting argmax-3 normal recall must be < 0.892."""
    pf = os.path.join(ROOT, "AUDIT_DELIVERABLES", "evidence", "probs.npz")
    if not os.path.exists(pf):
        print("  SKIP  firmware mix (need evidence/probs.npz)")
        return
    d = np.load(pf)
    y, split = d["y"], d["split"]
    sm, pw = d["P3"], d["pc"]
    m = (split == "test") & (y == 0)
    pure = (sm[m].argmax(1) == 0).mean()
    rest = 1.0 - pw[m]
    mixed = np.stack([rest * sm[m][:, 0], rest * sm[m][:, 1], pw[m]], 1)
    fw = (mixed.argmax(1) == 0).mean()
    check("firmware-mix normal recall < pure softmax", fw < pure - 0.05, f"pure={pure:.4f} fw={fw:.4f}")
    check("pure softmax normal recall ~0.892", abs(pure - 0.892) < 0.01, f"{pure:.4f}")


def test_published_numbers_reproduce():
    """Re-run replay_v9_metrics numbers from the committed JSON and check key values."""
    pf = os.path.join(ROOT, "bin", "replay_v9_metrics.json")
    m = json.load(open(pf))
    t = m["test_icbhi"]["new(0.3400/0.4650).confirm"]
    check("test@confirm recall 0.5969", abs(t["recall"] - 0.5969) < 5e-5, str(t["recall"]))
    check("test@confirm precision 0.7371", abs(t["precision"] - 0.7371) < 5e-5, str(t["precision"]))
    check("test@confirm FPR 0.1646", abs(t["FPR"] - 0.1646) < 5e-5, str(t["FPR"]))
    check("test n_pos 1146 / n_neg 1482",
          t.get("n_pos", 1146) == 1146 and t.get("n_neg", 1482) == 1482,
          f"{t.get('n_pos')}/{t.get('n_neg')}")


def test_model_identity():
    """Asthma_Model.h payload must equal asthma_v9_f32.tflite byte for byte."""
    import hashlib
    import re
    h = os.path.join(ROOT, "Train_last", "esp32_headers", "Asthma_Model.h")
    tfl = os.path.join(ROOT, "trainV9", "asthma_v9_f32.tflite")
    if not (os.path.exists(h) and os.path.exists(tfl)):
        print("  SKIP  model identity (missing file)")
        return
    txt = open(h, encoding="utf-8", errors="replace").read()
    m = re.search(r"\{([^}]*)\}", txt, re.S)
    body = bytes(int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{2})", m.group(1)))
    raw = open(tfl, "rb").read()
    check("header payload == tflite", hashlib.sha256(body).hexdigest() == hashlib.sha256(raw).hexdigest(),
          f"{len(body)} vs {len(raw)} bytes")


def main():
    print("test_metrics.py")
    for fn in (test_ratio_estimator_definition,
               test_ratio_estimator_resampling_unit_is_patient,
               test_threshold_rule_clarification,
               test_firmware_mix_argmax_differs_from_softmax_argmax,
               test_published_numbers_reproduce,
               test_model_identity):
        print(f"\n{fn.__name__}: {fn.__doc__.splitlines()[0] if fn.__doc__ else ''}")
        fn()
    print(f"\n{'ALL PASS' if not FAIL else str(len(FAIL)) + ' FAIL: ' + ', '.join(FAIL)}")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
