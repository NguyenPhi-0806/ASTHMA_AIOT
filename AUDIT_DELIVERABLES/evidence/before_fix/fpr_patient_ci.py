"""Khoang tin cay FPR/recall theo BENH NHAN (cluster bootstrap), thay cho CI nam sai.

Vì sao: các cửa sổ 5s của cùng một bệnh nhân KHÔNG độc lập (cùng mic, cùng tiếng nền,
cùng vị trí đặt ống nghe). Binomial CI trên 1482 cửa sổ giả định 1482 quan sát độc lập
-> báo CI hẹp giả tạo. Ở đây resample THEO BỆNH NHÂN (cluster bootstrap).

Đồng thời in: (a) FPR theo từng patient, (b) share của top-5 patient trong tổng FP,
(c) FPR nếu loại từng patient nặng nhất (leave-one-patient-out) -> cho thấy con số
tổng hợp bị một vài bệnh nhân chi phối đến mức nào.

Cách chạy:
    /home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py

Ghi: bin/fpr_patient_ci.json
"""
import collections
import json

import numpy as np

try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:
    from tensorflow.lite.python.interpreter import Interpreter

ROOT = "/home/nht/Downloads/AI_Train"
MODEL = f"{ROOT}/trainV9/asthma_v9_f32.tflite"
FEATURES = f"{ROOT}/trainV9/features.npz"
PLATT_A, PLATT_B = 0.7010284662246704, 0.23787225782871246
THRESHOLDS = {"T_ALERT(0.3400)": 0.3400, "T_CONFIRM(0.4650)": 0.4650}
N_BOOT = 20000
SEED = 20261106


def plat(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(PLATT_A * np.log(p / (1 - p)) + PLATT_B)))


def infer_pw():
    d = np.load(FEATURES, allow_pickle=True)
    X, y, split, src = d["X"], d["y"], d["split"], d["source"]
    pat = np.array([str(p) for p in d["patient"]])
    it = Interpreter(model_path=MODEL)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    outs = it.get_output_details()
    o1 = next(o for o in outs if o["shape"][-1] == 1)
    pw = np.zeros(len(y), dtype=np.float32)
    for i in range(len(y)):
        it.set_tensor(inp["index"], X[i][None, ..., None].astype(np.float32))
        it.invoke()
        pw[i] = float(it.get_tensor(o1["index"]).ravel()[0])
    return pat, y, split, src, plat(pw)


def cluster_boot(mask_pos, mask_neg, pat, rng, n_boot=N_BOOT):
    """Bootstrap theo patient: resample patient (có hoàn lại), gộp cửa sổ của họ."""
    ids = np.array(sorted(set(pat.tolist())))
    idx_of = {p: i for i, p in enumerate(ids)}
    pi = np.array([idx_of[p] for p in pat])
    # đếm sẵn (pos, neg) mỗi patient để bootstrap bằng chỉ số
    n = len(ids)
    pos = np.zeros(n)
    neg = np.zeros(n)
    np.add.at(pos, pi[mask_pos], 1)
    np.add.at(neg, pi[mask_neg], 1)
    acc = np.empty(n_boot)
    for b in range(n_boot):
        s = rng.integers(0, n, n)
        p = pos[s].sum()
        q = neg[s].sum()
        acc[b] = p / (p + q) if (p + q) > 0 else np.nan
    acc = acc[~np.isnan(acc)]
    return float(np.nanpercentile(acc, 2.5)), float(np.nanpercentile(acc, 97.5))


def main():
    pat, y, split, src, pc = infer_pw()
    rng = np.random.default_rng(SEED)
    out = {"method": "cluster bootstrap theo patient", "n_boot": N_BOOT, "seed": SEED,
           "note": "Cua so 5s cung patient KHONG doc lap -> bootstrap theo patient, khong theo cua so.",
           "sets": {}}

    for tname, thr in THRESHOLDS.items():
        rec = {"T": thr}
        for setname, sm, pos_val, neg_val in (
            ("test_icbhi", split == "test", 2, 0),
            ("val_icbhi", split == "val", 2, 0),
        ):
            m = sm & (src == "icbhi")
            if not m.any():
                continue
            flag = pc >= thr
            pos = m & (y == pos_val)
            neg = m & (y == neg_val)
            if neg.sum() == 0 or pos.sum() == 0:
                continue
            # FPR
            fpr_pt = flag[neg].mean()
            lo, hi = cluster_boot(flag & True, ~flag & True, pat, rng) if False else (None, None)
            # FPR = P(flag | neg). bootstrap trên tập neg của các patient
            fpr_lo, fpr_hi = cluster_boot(flag & neg, neg & ~flag, pat, rng)
            # recall = P(flag | pos)
            rec_lo, rec_hi = cluster_boot(flag & pos, pos & ~flag, pat, rng)
            # CI nhầm (binomial trên cửa sổ) để so sánh
            nneg = int(neg.sum())
            se = np.sqrt(max(fpr_pt * (1 - fpr_pt), 1e-12) / nneg)
            naive = (max(fpr_pt - 1.96 * se, 0), min(fpr_pt + 1.96 * se, 1))

            # per-patient FPR
            pp = {}
            for p in sorted(set(pat[neg].tolist())):
                sel = neg & (pat == p)
                pp[p] = {"n_normal": int(sel.sum()), "n_fp": int((sel & flag).sum()),
                         "fpr": round(float(flag[sel].mean()), 4)}
            tot_fp = int(flag[neg].sum())
            top = sorted(pp.items(), key=lambda kv: -kv[1]["n_fp"])[:5]
            top_share = (sum(v["n_fp"] for _, v in top) / tot_fp) if tot_fp else 0.0

            # leave-one-patient-out
            loo = {}
            for p, _ in top:
                keep = neg & (pat != p)
                loo[p] = round(float(flag[keep].mean()), 4)

            rec[setname] = {
                "n_pos": int(pos.sum()), "n_neg": nneg,
                "n_patients_neg": len(pp),
                "recall": round(float(flag[pos].mean()), 4),
                "recall_ci95_cluster": [round(rec_lo, 4), round(rec_hi, 4)],
                "fpr": round(float(fpr_pt), 4),
                "fpr_ci95_cluster": [round(fpr_lo, 4), round(fpr_hi, 4)],
                "fpr_ci95_naive_windows": [round(naive[0], 4), round(naive[1], 4)],
                "ci_width_cluster": round(fpr_hi - fpr_lo, 4),
                "ci_width_naive": round(naive[1] - naive[0], 4),
                "per_patient_worst5": {k: v for k, v in top},
                "top5_share_of_all_fp": round(top_share, 4),
                "fpr_if_that_patient_removed": loo,
            }
        out["sets"][tname] = rec

    print(json.dumps(out, indent=1, ensure_ascii=False))
    with open(f"{ROOT}/bin/fpr_patient_ci.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
